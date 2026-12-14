"""Project-scoped recall. Free text remains evidence for the host, never executable."""
from datetime import datetime, timedelta, timezone
import re
from .storage import memory

RANGES={"space":(12,40),"row":(4,26),"radius":(0,28)}
KEY=re.compile(r"(?:layout|color|typography|component|reject|token):[a-zA-Z0-9_.-]{1,64}")


def validate(note,tags,kind):
    if not isinstance(note,str) or not isinstance(tags,str) or len(tags)>256 or kind not in ("explicit","inferred","temporary"):
        raise ValueError("invalid preference")
    if tags.startswith("token:"):
        k=tags[6:]
        if k not in RANGES or not re.fullmatch(r"[0-9]{1,2}",note) or not RANGES[k][0]<=int(note)<=RANGES[k][1]:
            raise ValueError("invalid numeric token preference")


def restore_notes(db,pid,scope,data,home=None):
    from . import taste
    def identity(n):
        return tuple(n.get(k) for k in ("tags","note","kind","context","component","verdict"))
    items=data.get("memory")
    if not isinstance(items,list) or len(items)>1000:
        raise ValueError("expected memory array with at most 1000 entries")
    existing={identity(n) for n in memory(db,pid,"export",scope)}
    count=0
    for item in reversed(items):
        if not isinstance(item,dict):
            raise ValueError("invalid memory item")
        note,tags,kind=item["note"],item["tags"],item["kind"]
        validate(note,tags,kind)
        if item.get("scope")!=("global" if scope=="global" else pid):
            raise ValueError("memory scope mismatch")
        values=None
        if any(item.get(k) is not None for k in ("screen","component","capture_sha","context","verdict")):
            state,ctx,_=taste.resolve(db,home,pid,item)
            if kind!="explicit" or tags.startswith("token:"):
                raise ValueError("invalid visual preference")
            values=taste.details(home,state,ctx["image"],item.get("component"),item.get("verdict"),ctx.get("pin"),ctx.get("rating"))
        if identity(item) in existing:
            continue
        created=datetime.fromisoformat(item["created"])
        if not created.tzinfo or created>datetime.now(timezone.utc):
            raise ValueError("invalid preference date")
        entry=memory(db,pid,"save",scope,note,tags,kind)
        db.execute("UPDATE memory SET created=? WHERE id=?",(created.astimezone(timezone.utc).isoformat(),entry["id"]))
        if values:
            taste.attach(db,entry["id"],values)
        existing.add(identity(item))
        count+=1
    return {"imported":count}


def recall(db,pid,project_only=False):
    if db.execute("SELECT 1 FROM optout WHERE project=?",(pid,)).fetchone():
        return []
    cutoff=(datetime.now(timezone.utc)-timedelta(days=180)).isoformat()
    notes=db.execute("""SELECT * FROM memory WHERE scope IN (?, 'global') AND kind!='temporary'
        ORDER BY (kind='explicit') DESC, (scope=?) DESC, created DESC, rowid DESC""",(pid,pid))
    result=[]
    seen=set()
    for row in notes:
        n=dict(row)
        k=n["tags"]
        if n["created"]<cutoff or (project_only and n["scope"]!=pid):
            continue
        if KEY.fullmatch(k) and not n["context"]:
            if k in seen:
                continue
            seen.add(k)
        result.append(n)
        if len(result)==32:
            break
    return result


def apply(notes,updates):
    if not isinstance(updates,dict):
        raise ValueError("expected token object")
    defaults={}
    for n in notes:
        if n["kind"]=="explicit" and n["tags"].startswith("token:"):
            try:
                validate(n["note"],n["tags"],n["kind"])
            except ValueError:
                continue
            defaults[n["tags"][6:]]=int(n["note"])
    return {**defaults,**updates}
