"""Local user decisions. Resolve images only from the owning project's registered runs."""
import json
import re
from .storage import get, memory


def enabled(db, pid):
    return not db.execute("SELECT 1 FROM optout WHERE project=?", (pid,)).fetchone()


def capture(home, state, image):
    if not isinstance(image, str) or not re.fullmatch(r"v[1-9]\d*-(step\d+-)?screen\.png", image):
        raise ValueError("invalid runtime image")
    meta = get(home, state, image.removesuffix("screen.png")+"capture.json")
    get(home, state, image)
    ref = state["artifacts"][image]
    if (meta["run"], meta["project"], meta["sha256"]) != (state["runId"], state["projectId"], ref["sha256"]):
        raise ValueError("wrong capture")
    return meta["screen"], ref["sha256"], str(home/ref["path"])


def details(home, state, image, component=None, verdict=None, pin=None, rating=None):
    if component is not None and (not isinstance(component, str) or not 1 <= len(component.strip()) <= 100):
        raise ValueError("invalid component")
    if verdict not in (None, "approved", "rejected"):
        raise ValueError("invalid verdict")
    if pin is not None and not (isinstance(pin, list) and len(pin)==2 and
                               all(type(n) in (int,float) and 0<=n<=1 for n in pin)):
        raise ValueError("invalid pin")
    if rating is not None and not (type(rating) in (int,float) and 0<=rating<=10):
        raise ValueError("rating must be between 0 and 10")
    screen, sha, _ = capture(home, state, image)
    context = dict(run=state["runId"], image=image, pin=pin, rating=rating)
    return screen, component, sha, verdict, json.dumps(context, sort_keys=True)


def attach(db, identifier, values):
    db.execute("UPDATE memory SET screen=?,component=?,capture_sha=?,verdict=?,context=? WHERE id=?",
               (*values, identifier))


def save(db, home, state, note, image, component=None, verdict=None, pin=None, rating=None, tags=""):
    pid = state["projectId"]
    if not enabled(db, pid) or tags.startswith("token:"):
        raise ValueError("visual memory disabled or invalid tag")
    values = details(home, state, image, component, verdict, pin, rating)
    entry = memory(db, pid, "save", "project", note, tags)
    attach(db, entry["id"], values)
    return entry


def resolve(db, home, pid, item):
    ctx = json.loads(item["context"])
    if not isinstance(ctx, dict) or item["scope"] != pid:
        raise ValueError("invalid visual context")
    row = db.execute("SELECT state FROM runs WHERE project=? AND id=?", (pid,ctx["run"])).fetchone()
    if not row:
        raise ValueError("unknown source run")
    state = json.loads(row[0])
    screen, sha, path = capture(home, state, ctx["image"])
    if screen != item["screen"] or sha != item["capture_sha"]:
        raise ValueError("capture mismatch")
    return state, ctx, path


def promote(db, pid, identifier, confirmed):
    row = db.execute("SELECT * FROM memory WHERE id=? AND scope=?", (identifier,pid)).fetchone()
    if not confirmed or not row or row["kind"] != "explicit" or not enabled(db, pid):
        raise ValueError("promote requires an explicit project note and --confirm")
    # Keep project evidence private, including the original screen name and rating.
    entry = memory(db, pid, "save", "global", row["note"], row["tags"])
    db.execute("UPDATE memory SET verdict=? WHERE id=?", (row["verdict"],entry["id"]))
    return entry


def guidance(db, home, state):
    from .preferences import recall
    pid = state["projectId"]
    notes = recall(db, pid, project_only=state["options"]["mode"]=="quick")
    for n in notes:
        if n["context"]:
            try:
                _, ctx, path = resolve(db, home, pid, n)
                n.update(context=ctx, imagePath=path)
            except (OSError, ValueError, KeyError, TypeError):
                n.update(context=None, imageUnavailable=True)
    return notes


def examples(db, home, state, packet):
    screens = {frame.get("screen") for frame in packet.values()}
    matches = []
    for n in guidance(db, home, state):
        if n["kind"] != "explicit" or n["screen"] not in screens or not n.get("imagePath"):
            continue
        # Never reveal old ratings, author notes or reviewer rationale in a critic packet.
        if any(item["capture_sha"]==n["capture_sha"] and item["component"]==n["component"] for item in matches):
            continue
        matches.append({key:n[key] for key in ("screen","component","verdict","capture_sha","imagePath")})
        if len(matches)==6:
            break
    return matches


def profile(root, notes):
    """App names are local suggestions, never observed screens or confirmed design rules."""
    import os
    from pathlib import Path
    configured = os.environ.get("MDF_TASTE_FILE")
    path = Path(configured).expanduser() if configured else root/".mdf"/"taste.json"
    apps = []
    data = {}
    if configured or path.exists():
        if (not path.is_absolute() or path.is_symlink() or not path.is_file() or
                (not configured and path.resolve().parent != root/".mdf") or path.stat().st_size>16384):
            raise ValueError("invalid local taste file")
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data,dict) or data.get("schemaVersion")!=1 or not isinstance(data.get("likedApps"),list):
            raise ValueError("expected taste schemaVersion 1 and likedApps")
        seen = set()
        for name in data["likedApps"]:
            if not isinstance(name,str) or not 1<=len(name.strip())<=80 or not name.isprintable():
                raise ValueError("invalid app name")
            if name.strip().casefold() not in seen:
                apps.append(name.strip())
                seen.add(apps[-1].casefold())
    groups = {}
    for n in notes:
        if n["kind"]!="explicit" or not n.get("imagePath"):
            continue
        key = (n["screen"], n["component"])
        samples = groups.setdefault(key,{})
        samples.setdefault(n["capture_sha"],n)
    patterns = []
    for (screen,component),samples in groups.items():
        rows = list(samples.values())
        scores = [n["context"]["rating"] for n in rows if n["context"].get("rating") is not None]
        approved = sum(n["verdict"]=="approved" for n in rows)
        rejected = sum(n["verdict"]=="rejected" for n in rows)
        patterns.append(dict(screen=screen,component=component,examples=len(rows),approved=approved,
                             rejected=rejected,mixed=bool(approved and rejected),ratings=len(scores),
                             mean=round(sum(scores)/len(scores),2) if scores else None))
    return dict(likedApps=apps,visualFeedback=patterns,
                hypotheses=visual_patterns(data.get("visualPatterns",[]),apps))


def observed_matches(home, state, apps):
    if not apps or "references.json" not in state["artifacts"]:
        return []
    liked = {name.casefold() for name in apps}
    return [dict(app=r["app"],ref=r["id"]) for r in get(home,state,"references.json")
            if r.get("kind")=="product" and r.get("viewed") is True
            and str(r.get("app","")).strip().casefold() in liked]


def visual_patterns(items, apps):
    """Count each liked app once per hypothesis, even across repeated states."""
    if not isinstance(items, list):
        raise ValueError("expected visualPatterns list")
    liked = {name.casefold(): name for name in apps}
    result = []
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("sources"), list):
            raise ValueError("invalid visual pattern")
        task, idea = item.get("task"), item.get("idea")
        if not (isinstance(task,str) and re.fullmatch("[a-z][a-z-]{0,39}",task)
                and isinstance(idea,str) and 1 <= len(idea.strip()) <= 500):
            raise ValueError("invalid visual hypothesis")
        sources = {}
        urls = set()
        for source in item["sources"]:
            if not isinstance(source,dict) or not isinstance(source.get("app"),str):
                raise ValueError("invalid source app")
            app = liked.get(source["app"].casefold())
            if not app:
                continue
            url = source.get("url")
            if not isinstance(url,str) or not re.fullmatch(
                    r"https://mobbin\.com/(screens|flows)/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?:\?[a-zA-Z0-9_=&-]+)?", url):
                raise ValueError("expected Mobbin screen or flow link")
            key = url.partition("?")[0]
            if key not in urls and app not in sources:
                sources[app] = url
                urls.add(key)
        if len(sources)>=3:
            result.append(dict(task=task,idea=idea,status="hypothesis",sources=sources))
    return result
