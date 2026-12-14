import contextlib
import datetime
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import uuid
import unicodedata


def uid():
    return uuid.uuid4().hex


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD",s.casefold().replace("đ","d"))
                   if not unicodedata.combining(c))


SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, path TEXT UNIQUE, current_run TEXT);
CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,project TEXT REFERENCES projects(id),state TEXT);
CREATE TABLE IF NOT EXISTS events(run TEXT REFERENCES runs(id),at TEXT,action TEXT,state TEXT);
CREATE TABLE IF NOT EXISTS scan(project TEXT,path TEXT,stamp TEXT,digest TEXT,hits TEXT,PRIMARY KEY(project,path));
CREATE TABLE IF NOT EXISTS memory(id TEXT PRIMARY KEY,scope TEXT,note TEXT,kind TEXT,tags TEXT,created TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(id UNINDEXED, terms);
PRAGMA user_version=1;
COMMIT;
"""


def connect(home):
    home.mkdir(parents=True,exist_ok=True,mode=0o700)
    database=home/"mdf.sqlite3"
    if any(Path(str(database)+suffix).is_symlink() for suffix in ("","-wal","-shm","-journal")) or (database.exists() and database.stat().st_nlink!=1):
        raise ValueError("unsafe database path")
    db=sqlite3.connect(database,timeout=10,isolation_level=None)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    version=db.execute("PRAGMA user_version").fetchone()[0]
    if version>3:
        db.close()
        raise ValueError("newer database, upgrade MDF")
    if not version:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
    try:
        with transaction(db):
            old=db.execute("PRAGMA user_version").fetchone()[0]
            if old<3:
                if version:
                    from .backup import backup
                    with contextlib.closing(sqlite3.connect(database)) as reader:
                        backup(home,reader,"preview-" if old==1 else "v2-")
            if old==1:
                db.execute("CREATE TABLE IF NOT EXISTS optout(project TEXT PRIMARY KEY)")
                db.execute("CREATE INDEX IF NOT EXISTS event_run ON events(run,at)")
                db.execute("CREATE INDEX IF NOT EXISTS project_runs ON runs(project)")
                db.execute("CREATE INDEX IF NOT EXISTS memory_scope ON memory(scope,created)")
            if old<3:
                columns={row[1] for row in db.execute("PRAGMA table_info(memory)")}
                for name in ("screen","component","capture_sha","verdict","context"):
                    if name not in columns:
                        db.execute("ALTER TABLE memory ADD COLUMN "+name+" TEXT")
                db.execute("PRAGMA user_version=3")
    except BaseException:
        db.close()
        raise
    return db


def folder(home,*parts):
    path=home
    for part in parts:
        if Path(part).name!=part or part in ("",".","..") or (path/part).is_symlink():
            raise ValueError("unsafe artifact path")
        path=path/part
        path.mkdir(exist_ok=True,mode=0o700)
    return path


def put(home,state,name,content):
    if not isinstance(content,bytes):
        if not isinstance(content,str):
            content=json.dumps(content,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
        content=content.encode()
    digest=hashlib.sha256(content).hexdigest()
    root=folder(home,"artifacts",state["projectId"],state["runId"],digest)
    dest=root/name
    if dest.parent!=root or dest.is_symlink() or not name:
        raise ValueError("unsafe artifact name")
    if not dest.exists() or hashlib.sha256(dest.read_bytes()).hexdigest()!=digest:
        tmp=root/uid()
        f=tmp.open("xb")
        try:
            with f:
                f.write(content)
                f.flush()
                os.fsync(f.fileno())
            tmp.replace(dest)
        finally:
            tmp.unlink(missing_ok=True)
    state["artifacts"][name]={"sha256":digest,"path":str(dest.relative_to(home))}
    return name


def get(home,state,name):
    ref=state["artifacts"].get(name)
    if not ref:
        raise ValueError("missing artifact: "+name)
    p=home/ref["path"]
    expected=home/"artifacts"/state["projectId"]/state["runId"]/ref["sha256"]/name
    if (p!=expected or p.resolve()!=p or not p.is_relative_to(home/"artifacts")
            or len(p.relative_to(home).parts)!=5 or p.stat().st_nlink!=1):
        raise ValueError("artifact path invalid")
    data=p.read_bytes()
    if hashlib.sha256(data).hexdigest()!=ref["sha256"]:
        raise ValueError("corrupt artifact: "+name)
    return json.loads(data) if name.endswith(".json") else data


def new(project,options):
    return dict(schemaVersion=1,projectId=project,runId=uid(),phase="analysis",status="pending",
                options=options,artifacts={},approvals=[],blockers=[],revision=0)


def save(db,state,action):
    state["revision"]+=1
    raw=json.dumps(state,ensure_ascii=False,allow_nan=False)
    db.execute("INSERT INTO runs VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET state=excluded.state",
               (state["runId"],state["projectId"],raw))
    db.execute("UPDATE projects SET current_run=? WHERE id=?",(state["runId"],state["projectId"]))
    db.execute("INSERT INTO events VALUES(?,?,?,?)",(state["runId"],stamp(),action,raw))


@contextlib.contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def current(db,root,create=False):
    row=db.execute("SELECT id,current_run FROM projects WHERE path=?",(str(root),)).fetchone()
    if row:
        return row[0],json.loads(db.execute("SELECT state FROM runs WHERE id=?",(row[1],)).fetchone()[0])
    if not create:
        raise ValueError("unregistered project, run mdf init or mdf analyze")
    project=uid()
    db.execute("INSERT INTO projects VALUES(?,?,NULL)",(project,str(root)))
    return project,None


def memory(db,project,op,scope,note="",tags="",kind="explicit",identifier=None):
    key="global" if scope=="global" else project
    if op in {"save","edit","delete"}:
        previous=None
        if op=="edit":
            previous=db.execute("SELECT screen,component,capture_sha,verdict,context FROM memory WHERE scope=? AND id=?",(key,identifier)).fetchone()
        if op!="save":
            if not db.execute("DELETE FROM memory WHERE scope=? AND id=?",(key,identifier)).rowcount:
                raise ValueError("preference not found in scope")
            db.execute("DELETE FROM search WHERE id=?",(identifier,))
        else:
            identifier=uid()
        if op!="delete":
            if not note.strip() or len(note)>4000 or (key=="global" and kind!="explicit"):
                raise ValueError("global memory requires an explicit preference, note 1..4000")
            db.execute("INSERT INTO memory(id,scope,note,kind,tags,created) VALUES(?,?,?,?,?,?)",(identifier,key,note,kind,tags,stamp()))
            if previous:
                db.execute("UPDATE memory SET screen=?,component=?,capture_sha=?,verdict=?,context=? WHERE id=?",(*previous,identifier))
            db.execute("INSERT INTO search VALUES(?,?)",(identifier,fold(tags+" "+note)))
        return {"id":identifier,"operation":op}
    if op=="find":
        words=['"'+w.replace('"','""')+'"' for w in fold(note).split()[:15]]
        if not words:
            return []
        rows=db.execute("""SELECT memory.* FROM search JOIN memory USING(id)
            WHERE search MATCH ? AND scope IN (?, 'global') ORDER BY rank LIMIT 8""",(" OR ".join(words),project))
    else:
        rows=db.execute("SELECT * FROM memory WHERE scope=? ORDER BY created DESC",(key,))
    return list(map(dict,rows))
