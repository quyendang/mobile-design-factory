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


TRAIT_AXES = ("typography", "color", "density", "imagery", "surface", "iconography", "spacing", "motion")
MOBBIN = r"https://mobbin\.com/(screens|flows)/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?:\?[a-zA-Z0-9_=&-]+)?"


def taste_path(root, home=None):
    """MDF_TASTE_FILE, else the project's .mdf/taste.json, else the user's taste in MDF_HOME for every project."""
    import os
    from pathlib import Path
    configured = os.environ.get("MDF_TASTE_FILE")
    if configured:
        return Path(configured).expanduser(), None
    local = root/".mdf"/"taste.json"
    if local.exists() or home is None:
        return local, root/".mdf"
    return home/"taste.json", home


def read(root, home=None):
    path, parent = taste_path(root, home)
    if not path.exists() and parent is not None:
        return path, {}
    if (not path.is_absolute() or path.is_symlink() or not path.is_file() or
            (parent is not None and path.resolve().parent != parent.resolve()) or path.stat().st_size > 65536):
        raise ValueError("invalid local taste file")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data,dict) or data.get("schemaVersion")!=1 or not isinstance(data.get("likedApps"),list):
        raise ValueError("expected taste schemaVersion 1 and likedApps")
    return path, data


def liked(data):
    apps, seen = [], set()
    for name in data.get("likedApps", []):
        if not isinstance(name,str) or not 1<=len(name.strip())<=80 or not name.isprintable():
            raise ValueError("invalid app name")
        if name.strip().casefold() not in seen:
            apps.append(name.strip())
            seen.add(apps[-1].casefold())
    return apps


def traits(items, apps):
    """Visual traits the user's liked apps share. Each needs Mobbin evidence from at least three of them."""
    if not isinstance(items, list):
        raise ValueError("expected traits list")
    known = {name.casefold(): name for name in apps}
    result, ids = [], set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("invalid trait")
        tid, axis, text = item.get("id"), item.get("axis"), item.get("trait")
        if not (isinstance(tid,str) and re.fullmatch("[a-z][a-z0-9-]{0,39}",tid) and tid not in ids):
            raise ValueError("trait id: lowercase, unique")
        if axis not in TRAIT_AXES:
            raise ValueError("trait axis: " + ", ".join(TRAIT_AXES))
        if not (isinstance(text,str) and 1 <= len(text.strip()) <= 400):
            raise ValueError("describe each trait in 1 to 400 characters")
        if item.get("status", "proposed") not in ("proposed", "confirmed"):
            raise ValueError("trait status is proposed or confirmed")
        sources = {}
        for source in item.get("sources", []):
            if not (isinstance(source,dict) and isinstance(source.get("url"),str) and re.fullmatch(MOBBIN, source["url"])):
                raise ValueError("trait sources need Mobbin screen or flow links")
            app = known.get(str(source.get("app","")).casefold())
            if app and app not in sources:
                sources[app] = source["url"]
        if len(sources) < 3:
            raise ValueError(f"trait {tid} needs evidence from at least three liked apps")
        ids.add(tid)
        result.append(dict(id=tid, axis=axis, trait=text.strip(), status=item.get("status","proposed"),
                           sources=[dict(app=k, url=v) for k, v in sources.items()]))
    return result


def confirmed(root, home):
    """Ids of the user's confirmed traits, or an empty set when there is no valid taste file."""
    try:
        _, data = read(root, home)
        return {t["id"] for t in traits(data.get("traits", []), liked(data)) if t["status"] == "confirmed"}
    except (ValueError, OSError):
        return set()


def save_traits(root, home, data):
    """Write the user's taste: likedApps and proposed traits. Confirmed traits stay confirmed when unchanged."""
    path, _ = taste_path(root, home)
    old = {}
    if path.exists():
        _, old = read(root, home)
    apps = liked(data)
    if not apps:
        raise ValueError("list likedApps")
    kept = {t["id"]: t for t in traits(old.get("traits", []), liked(old))} if old else {}
    new = traits(data.get("traits", []), apps)
    for t in new:
        prior = kept.get(t["id"])
        t["status"] = "confirmed" if prior and prior["status"] == "confirmed" and prior["trait"] == t["trait"] else "proposed"
    out = dict(old, schemaVersion=1, likedApps=apps, traits=new)
    write(path, out)
    return dict(path=str(path), likedApps=len(apps), traits=[dict(id=t["id"], status=t["status"]) for t in new])


def confirm_traits(root, home, ids):
    """Only the user's own approval confirms traits."""
    path, data = read(root, home)
    items = traits(data.get("traits", []), liked(data))
    known = {t["id"] for t in items}
    wanted = known if ids == ["all"] else set(ids)
    if not wanted or not wanted <= known:
        raise ValueError("unknown trait ids")
    for t in items:
        if t["id"] in wanted:
            t["status"] = "confirmed"
    write(path, dict(data, traits=items))
    return dict(path=str(path), confirmed=sorted(t["id"] for t in items if t["status"] == "confirmed"))


def write(path, data):
    import os
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def profile(root, notes, home=None):
    """App names and traits are the user's stated taste. Traits count only once the user confirms them."""
    path, data = read(root, home)
    apps = liked(data) if data else []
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
    found = traits(data.get("traits", []), apps) if data else []
    return dict(likedApps=apps,visualFeedback=patterns,
                hypotheses=visual_patterns(data.get("visualPatterns",[]),apps) if data else [],
                traits=[t for t in found if t["status"]=="confirmed"],
                proposedTraits=[t["id"] for t in found if t["status"]=="proposed"])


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
            if not isinstance(url,str) or not re.fullmatch(MOBBIN, url):
                raise ValueError("expected Mobbin screen or flow link")
            key = url.partition("?")[0]
            if key not in urls and app not in sources:
                sources[app] = url
                urls.add(key)
        if len(sources)>=3:
            result.append(dict(task=task,idea=idea,status="hypothesis",sources=sources))
    return result
