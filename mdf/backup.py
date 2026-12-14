"""Snapshot all registered runs. Only restore into a new home."""
import json
import hashlib
import re
from pathlib import Path
import sqlite3
import tempfile
import zipfile
from .storage import get,folder,uid


def verify(db,home):
    if db.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
        raise ValueError("database integrity check failed")
    if db.execute("PRAGMA user_version").fetchone()[0] not in (1,2,3) or db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("invalid backup schema or foreign key")
    if db.execute("SELECT 1 FROM projects p LEFT JOIN runs r ON p.current_run=r.id AND p.id=r.project WHERE r.id IS NULL").fetchone():
        raise ValueError("orphan project")
    for pid,rid,raw in db.execute("SELECT project,id,state FROM runs UNION ALL SELECT r.project,e.run,e.state FROM events e JOIN runs r ON e.run=r.id"):
        state=json.loads(raw)
        if not all(re.fullmatch("[0-9a-f]{32}",key) for key in (pid,rid)):
            raise ValueError("invalid stored id")
        if (state["projectId"],state["runId"])!=(pid,rid) or state["revision"]<1:
            raise ValueError("state identity mismatch")
    paths=set()
    for row in db.execute("SELECT state FROM events UNION SELECT state FROM runs"):
        state=json.loads(row[0])
        for name,ref in state["artifacts"].items():
            if ref["path"] != "/".join(("artifacts",state["projectId"],state["runId"],ref["sha256"],name)):
                raise ValueError("unexpected artifact reference")
            if ref["path"] not in paths:
                get(home,state,name)
                paths.add(ref["path"])
    return paths


def backup(home,db,prefix=""):
    path=folder(home,"backups")/(prefix+uid()+".zip")
    with tempfile.TemporaryDirectory(dir=home) as temp:
        local=Path(temp)/"mdf.sqlite3"
        copy=sqlite3.connect(local)
        try:
            db.backup(copy)
            paths=verify(copy,home)
        finally:
            copy.close()
        stage=Path(temp)/"snapshot.zip"
        if local.stat().st_size+sum((home/key).stat().st_size for key in paths)>4*1024**3:
            raise ValueError("archive exceeds restore limit")
        with zipfile.ZipFile(stage,"x",zipfile.ZIP_DEFLATED) as f:
            f.write(local,"mdf.sqlite3")
            for key in sorted(paths):
                f.write(home/key,key)
        with zipfile.ZipFile(stage) as check:
            if check.testzip():
                raise ValueError("snapshot checksum failed")
        stage.replace(path)
    with path.open("rb") as stream:
        return dict(path=str(path),files=len(paths),sha256=hashlib.file_digest(stream,"sha256").hexdigest())


def restore(path,home):
    if home.exists():
        raise ValueError("restore only to a new MDF_HOME")
    home.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home.parent) as tmp,zipfile.ZipFile(path) as archive:
        if sum(item.file_size for item in archive.infolist())>4*1024**3:
            raise ValueError("archive exceeds limit")
        if len(set(archive.namelist()))!=len(archive.namelist()) or len(archive.namelist())>100000:
            raise ValueError("duplicate or oversized archive")
        for key in archive.namelist():
            if key=="mdf.sqlite3" or (key.startswith("artifacts/") and ".." not in Path(key).parts and len(Path(key).parts)==5):
                archive.extract(key,tmp)
            else:
                raise ValueError("unexpected backup path")
        if not (Path(tmp)/"mdf.sqlite3").is_file():
            raise ValueError("missing database")
        db=sqlite3.connect(Path(tmp)/"mdf.sqlite3")
        try:
            db.execute("PRAGMA trusted_schema=OFF")
            expected=verify(db,Path(tmp).resolve())|{"mdf.sqlite3"}
            if expected!=set(archive.namelist()):
                raise ValueError("archive content mismatch")
        finally:
            db.close()
        Path(tmp).rename(home)
    return dict(home=str(home),status="restored")
