"""Visual exploration: several high-fidelity directions on the same task screens,
rendered natively before the full prototype. Each direction is one creative version."""
from .design import fields, identifier, require
from .storage import get, put, stamp
from . import surfaces, diversity, selection, platforms
from .intent import user_decides
import colorsys
import json
import re

AXES = ("composition", "typography", "density", "components", "imagery", "color")
STRUCTURAL = [a for a in AXES if a != "color"]  # color alone never makes a different direction
MIN_DIFF = 3


BASIS = "domain audience context personality color"
# Creative runs (1.1.0-dev.26): the idea and its fit, in a few sentences. The other fields stay optional.
CREATIVE_BASIS = "domain personality"
HEX = re.compile(r"#[0-9a-fA-F]{6}")
# ponytail: naive hue buckets for palettes models reach for without a brief. A warning, not a ban;
# upgrade to measured cross-model statistics if the benchmark shows other habits.
MODEL_DEFAULTS = (("teal or green", 140, 190, 0, 1), ("indigo or violet", 235, 290, 0, 1),
                  ("orange", 18, 40, .45, .7), ("earth brown", 15, 40, 0, .45))
COLOR_WORDS = re.compile(r"#[0-9a-f]{6}|\b(?:màu|colou?r|xanh|đỏ|cam|tím|vàng|hồng|nâu|đen|trắng|green|blue|red|orange|"
                         r"purple|violet|pink|brown|teal|yellow|black|white)\b", re.I)


def hls(value):
    h, l, sat = colorsys.rgb_to_hls(*(int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    return h * 360, l, sat


def hue_gap(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def similar(a, b):
    (h1, l1, s1), (h2, l2, s2) = hls(a), hls(b)
    return hue_gap(h1, h2) < 12 and abs(l1 - l2) < .12 and abs(s1 - s2) < .2


def fingerprints(db):
    db.execute("""CREATE TABLE IF NOT EXISTS identity(project TEXT, run TEXT, direction TEXT, name TEXT,
                  accent TEXT, data TEXT, at TEXT)""")
    return db.execute("SELECT identity.*, projects.path FROM identity LEFT JOIN projects ON projects.id=identity.project")


def neutrality(db, s, items):
    """Habits of the model and repetition across the user's projects. Reported, never random-fixed."""
    from pathlib import Path
    warnings = []
    brief = s["options"].get("brief", "")
    brief = re.sub(r"\b(?:chưa có|không có|không chỉ định|chưa chọn|không quy định)\s+(?:bảng )?màu\b|\bno (?:specified )?colou?r(?: palette)?\b", "", brief, flags=re.I)
    if not COLOR_WORDS.search(brief):
        for d in items:
            h, l, sat = hls(d["palette"]["accent"])
            for family, lo, hi, lmin, lmax in MODEL_DEFAULTS:
                if lo <= h <= hi and lmin <= l <= lmax and sat > .25:
                    warnings.append(dict(kind="model-default", direction=d["id"],
                        note=f"{family} accent without a color request in the brief: keep it when the product itself explains it "
                             "(a plant app may be green); otherwise it is a model habit"))
    accents = [d["palette"]["accent"] for d in items]
    if len(items) > 1 and all(hue_gap(hls(a)[0], hls(accents[0])[0]) < 25 for a in accents):
        warnings.append(dict(kind="same-hue", note="every direction uses one hue family; explore color from the brief too"))
    backgrounds = [(d["id"], surfaces.declared(d["palette"])) for d in items]
    for i,(key,color) in enumerate(backgrounds):
        if not color:
            continue
        for earlier,base in backgrounds[:i]:
            if base and surfaces.repeated(base,color):
                warnings.append(dict(kind="similar-background", directions=[earlier,key], colors=[base,color],
                    note="Check the page backgrounds against the task. A shared brand or native surface may be intentional."))
    for row in fingerprints(db).fetchall():
        if row["project"] == s["projectId"]:
            continue
        other = json.loads(row["data"])
        where = f'{Path(row["path"] or "?").name} · {row["name"]}'
        base = surfaces.declared(other.get("palette", {}))
        if base:
            for key,color in backgrounds:
                if color and surfaces.repeated(base,color):
                    warnings.append(dict(kind="cross-project-background", direction=key, colors=[base,color],
                        note="A previous project used a similar page background. Check the product reason."))
        for d in items:
            if similar(d["palette"]["accent"], row["accent"]):
                warnings.append(dict(kind="cross-project", direction=d["id"], note="accent nearly identical to " + where))
            same = [k for k in ("composition", "typography", "components") if d["axes"][k].strip().casefold() == other.get(k, "").strip().casefold()]
            if len(same) >= 2:
                warnings.append(dict(kind="cross-project", direction=d["id"], note=f"same {', '.join(same)} as {where}"))
    return warnings


def remember(db, s, d):
    """Fingerprint of the chosen direction, so later projects can see repetition. Honors memory opt-out."""
    fingerprints(db)
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='optout'").fetchone() and \
            db.execute("SELECT 1 FROM optout WHERE project=?", (s["projectId"],)).fetchone():
        return
    data = {k: d["axes"][k] for k in ("composition", "typography", "components", "density")}
    data["palette"] = d["palette"]
    db.execute("DELETE FROM identity WHERE project=? AND run=?", (s["projectId"], s["runId"]))
    db.execute("INSERT INTO identity VALUES(?,?,?,?,?,?,?)", (s["projectId"], s["runId"], d["id"], d["name"],
               d["palette"]["accent"], json.dumps(data, ensure_ascii=False), stamp()))


def submit(home, s, data, expected, db=None, traits=frozenset()):
    require(s["phase"] == "prototype" and "chosenDirection" not in s and not (s.get("exploration") or {}).get("rendered"),
            "explore directions after selecting a concept and before the full prototype")
    from . import intent
    intent.gate_visual(s)
    items = data.get("directions") if isinstance(data, dict) else None
    require(isinstance(items, list) and len(items) == expected, f"submit {expected} directions for this mode")
    concepts = {c["id"]: c for c in get(home, s, "concepts.json")}
    from . import identity
    refs = {r["id"] for r in get(home, s, "references.json")}
    seen = set()
    individual = expected > 1 and s["options"].get("individual_review")
    for d in items:
        fields(d, "id name thesis")
        identifier(d["id"])
        require(d["id"] not in seen, "duplicate direction id")
        seen.add(d["id"])
        require(isinstance(d.get("axes"), dict) and d["axes"].keys() == set(AXES), "describe every axis: " + ", ".join(AXES))
        fields(d["axes"], " ".join(AXES))
        creative = s.get("creativePolicy", 0) >= 1
        require(isinstance(d.get("basis"), dict), d["id"] + ": basis explains the direction from " + (CREATIVE_BASIS if creative else BASIS))
        fields(d["basis"], CREATIVE_BASIS if creative else BASIS)
        require(isinstance(d.get("refs"), list) and d["refs"] and set(d["refs"]) <= refs,
                d["id"] + ": cite the references from the same domain that ground it")
        pal = d.get("palette")
        require(isinstance(pal, dict) and "accent" in pal and 1 <= len(pal) <= 8 and
                all(isinstance(v, str) and HEX.fullmatch(v) for v in pal.values()),
                d["id"] + ": palette is role -> #RRGGBB with an accent")
        if individual:
            diversity.validate_plan(d)
        if platforms.dual(s):
            platforms.validate(d)
        if intent.active(s):
            fields(d["basis"], "preference")
            intent.check_palette(s, pal, d["id"])
        concept = d.get("concept", s["selected"])
        require(concept == s["selected"] or (s.get("creativePolicy", 0) >= 1 and concept in concepts),
                d["id"] + ": concept is one of the generated concepts")
        known, required, minimum = identity.task_screens(concepts[concept])
        screens = d.get("screens")
        require(isinstance(screens, list) and all(isinstance(x, str) for x in screens)
                and len(screens) >= minimum and len(set(screens)) == len(screens)
                and set(required) <= set(screens) <= known and set(screens) == set(items[0]["screens"]),
                "use the same distinct task screens for every direction, including " + ", ".join(sorted(required)))
    # Taste is a source of ideas, never a quota (1.1.0-dev.26). A direction that cites a trait says what it does for the task.
    for d in items:
        choice = d.get("taste")
        if choice is None:
            continue
        require(isinstance(choice, dict) and isinstance(choice.get("follows"), list) and choice["follows"]
                and set(choice["follows"]) <= traits,
                d["id"] + ": taste is {follows: [confirmed trait ids], how}; confirmed: " + (", ".join(sorted(traits)) or "none"))
        fields(choice, "how")
    identity.match(home, s, items)
    pairs = []
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            differ = [k for k in STRUCTURAL if a["axes"][k].strip().casefold() != b["axes"][k].strip().casefold()]
            require(len(differ) >= MIN_DIFF, f'{a["id"]} and {b["id"]} differ on {len(differ)} structural axes; '
                    f"need {MIN_DIFF} beyond color, padding and radius")
            pairs.append(dict(pair=[a["id"], b["id"]], differ=differ, needsVisualCheck=True))
    warnings = neutrality(db, s, items) if db is not None else []
    if individual:
        warnings.extend(diversity.hints(items))
    s["artifacts"].pop(diversity.FILE,None)
    s["artifacts"].pop(selection.FILE,None)
    s["artifacts"].pop(selection.FINAL,None)
    put(home, s, "directions.json", dict(directions=items, pairs=pairs, neutrality=warnings, at=stamp()))
    s["exploration"] = dict(pending=platforms.pending(items, s), rendered={}, platformRendered={}, reviewPolicy=2 if individual else 1, screens=items[0]["screens"])


def target(home, s, direction):
    """Called by the creative engine: returns the screens this direction may capture."""
    ex = s.get("exploration")
    require(ex and (direction in ex["pending"] or revisable(s, direction)), "unknown or already rendered direction")
    base, _ = platforms.split(direction)
    d = next(x for x in get(home, s, "directions.json")["directions"] if x["id"] == base)
    return set(d["screens"])


def revisable(s, key):
    """Creative runs: after seeing its render, each direction may be rebuilt once before the comparison."""
    ex = s.get("exploration") or {}
    base, platform = platforms.split(key)
    done = (ex.get("platformRendered", {}).get(base, {}).get(platform) if platform else ex.get("rendered", {}).get(key))
    return (s.get("creativePolicy", 0) >= 1 and done is not None and not ex.get("reviewed")
            and not ex.get("pending") and ex.get("revised", {}).get(key, 0) < 1)


def after_render(s, home):
    """A direction render ends at the comparison, not at critique of a full prototype."""
    ex = s.get("exploration")
    if not ex or not s.get("drafting") or s["status"] == "failed":
        return
    if ex.get("reviewPolicy"):
        try:
            frames = captures(home, s, s["version"])
            signature = sorted(f["pixels"] for f in frames.values())
            others = [v for k, v in ex.get("signatures", {}).items() if k != s["drafting"]]
            require(signature not in others, "identical direction already rendered")
        except ValueError as error:
            s.update(phase="prototype", status="failed", blockers=[str(error)])
            s.pop("drafting")
            return
        ex.setdefault("signatures", {})[s["drafting"]] = signature
    base, platform = platforms.split(s["drafting"])
    if platforms.dual(s):
        d = next(x for x in get(home, s, "directions.json")["directions"] if x["id"] == base)
        prefix = f'v{s["version"]}-'
        source = prefix + ("MainActivity.kt" if platform else "Lab.swift")
        try:
            platforms.check_source(d, platform or "ios", get(home, s, source).decode())
        except ValueError as error:
            s.update(phase="prototype", status="failed", blockers=[str(error)])
            s.pop("drafting")
            return
    direction = s.pop("drafting")
    if direction in ex["pending"]:
        ex["pending"].remove(direction)
    else:
        ex.setdefault("revised", {})[direction] = ex.get("revised", {}).get(direction, 0) + 1
    if platform:
        ex.setdefault("platformRendered", {}).setdefault(base, {})[platform] = s["version"]
    else:
        ex["rendered"][direction] = s["version"]
    done = not ex["pending"]
    s.update(phase="direction" if done else "prototype",
             status="awaiting_approval" if done and not ex.get("reviewPolicy") and user_decides(s) else "pending", blockers=[])


def choose(home, s, direction, reason, method, db=None):
    ex = s.get("exploration")
    require(s["phase"] == "direction" and ex and not ex["pending"], "render every direction first")
    require(direction in ex["rendered"] and reason and reason.strip(), "choose a rendered direction with a reason")
    if ex.get("reviewPolicy"):
        require(ex.get("reviewed"), "compare directions before choosing")
        decision = validate_review(home, s, get(home, s, "direction-review.json"))
        if decision:
            require(get(home,s,selection.FILE)==decision, "selection changed since review")
            if s["options"].get("finalist_review"):
                final=get(home,s,selection.FINAL)
                validate_review(home,s,final,final=True)
                if not user_decides(s):
                    require(direction==final["recommendation"],"choose the locked final recommendation")
            elif not user_decides(s):
                require(direction in decision["finalists"],"choose a retained finalist or request a new comparison")
    d = next(x for x in get(home, s, "directions.json")["directions"] if x["id"] == direction)
    if db is not None:
        remember(db, s, d)
    from .intent import record_choice
    critic = record_choice(db, home, s, direction) if method == "approve" else None
    put(home, s, "direction.json", dict(**{k: d[k] for k in ("id", "name", "thesis", "axes", "screens", "basis", "palette")},
                                        version=ex["rendered"][direction], reason=reason, method=method,
                                        **({k: d[k] for k in ("platforms", "components") if k in d}),
                                        **({"androidVersion": v} if (v := (ex.get("platformRendered") or {}).get(direction, {}).get("android")) else {}),
                                        **({"criticRecommendation": critic} if critic else {}),
                                        revision=s["revision"]))
    s["chosenDirection"] = dict(id=direction, version=ex["rendered"][direction], method=method)
    if d.get("concept") and d["concept"] != s["selected"]:
        s["selected"] = d["concept"]  # the direction came from another concept: build that one
    s.update(phase="prototype", status="pending", blockers=[], directionApproved=True)


def pixel_hash(data):
    """Ignore PNG metadata and compression. Without Pillow still detect identical PNGs."""
    import hashlib
    import io
    try:
        from PIL import Image
    except ImportError:
        return hashlib.sha256(data).hexdigest()
    try:
        with Image.open(io.BytesIO(data)) as image:
            require(image.format == "PNG" and image.width * image.height <= 20_000_000, "invalid capture")
            return hashlib.sha256(str(image.size).encode() + image.convert("RGB").tobytes()).hexdigest()
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("invalid PNG capture") from exc


def captures(home, s, version, *, check_pixels=True):
    prefix = f"v{version}-"
    android = get(home, s, prefix+"system.json").get("platform") == "Jetpack Compose"
    route = get(home, s, prefix+"test-path.json")["screens"]
    require(set(route) == set(s["exploration"]["screens"]), "missing task screen")
    frames = {}
    seen = set()
    for step, screen in enumerate(route):
        stem = prefix + (f"step{step}-" if step else "")
        name = stem+"screen.png"
        image = get(home, s, name)
        meta = get(home, s, stem+"capture.json")
        digest = s["artifacts"][name]["sha256"]
        expected = dict(screen=screen, step=step, run=s["runId"], project=s["projectId"], concept=s["selected"],
                        variant=prefix, flow="passed", method="native-runtime", sha256=digest,
                        source=s["artifacts"][prefix+("MainActivity.kt" if android else "Lab.swift")]["sha256"])
        require(all(meta.get(k) == value for k,value in expected.items()), "wrong direction capture "+name)
        if android:
            from .evidence import verify_compose
            verify_compose(home,s,prefix,meta,get(home,s,prefix+"build.log"))
        frames[name] = dict(screen=screen, sha256=digest, path=str(home/s["artifacts"][name]["path"]))
        if check_pixels:
            pixels = pixel_hash(image)
            require(pixels not in seen, "duplicate screenshot "+name+"; capture a different task state")
            seen.add(pixels)
            frames[name]["pixels"] = pixels
    return frames


def packet(home, s, *, initial=False):
    ex = s.get("exploration") or {}
    require(s["phase"] == "direction" and ex.get("reviewPolicy") and not ex["pending"], "render all directions first")
    frames = {}
    staged = ex["reviewPolicy"] == 2
    pending = diversity.individual(home,s) if staged else None
    for direction, version in ([pending] if pending else surfaces.order(s["runId"], ex["rendered"])):
        # after_render checked pixels. get() still verifies every byte against its digest.
        checked = direction in ex.get("signatures", {})
        for name, frame in captures(home, s, version, check_pixels=not checked).items():
            frame.pop("pixels", None)
            frames[name] = dict(direction=direction, **frame)
    surfaces.measure(frames, lambda name: get(home,s,name))
    p = dict(run=s["runId"], brief=s["options"].get("brief",""), platform=s["framework"], frames=frames)
    if pending:
        p.update(stage="individual", direction=pending[0], axes=list(diversity.AXES))
    elif staged:
        p.update(diversity.comparison(home,s,frames))
    if staged and s["options"].get("selection_review"):
        p["rubric"]=selection.RUBRIC
        if not pending:
            p["ratings"]=selection.scores(frames,p["observations"])
            p["visualLeaders"]=selection.leaders(p["ratings"],"visual")
    if not initial and s["options"].get("finalist_review") and selection.FILE in s["artifacts"]:
        first=get(home,s,"direction-review.json")
        locked=get(home,s,selection.FILE)
        require(selection.decision(p,first)==locked,"initial decision changed")
        return selection.duel(p,locked,first["runnerUp"])
    if platforms.dual(s) and not pending:
        with_android(home, s, p)
    return p


def with_android(home, s, p):
    """Android frames join the comparison after the iOS-only staging, tagged by platform."""
    for frame in p["frames"].values():
        frame["platform"] = "ios"
    for direction, versions in sorted(s["exploration"].get("platformRendered", {}).items()):
        for name, frame in captures(home, s, versions["android"], check_pixels=False).items():
            frame.pop("pixels", None)
            p["frames"][name] = dict(direction=direction, platform="android", **frame)
    p["platforms"] = platforms.active(s)


def validate_review(home, s, report, *, allow_individual=False, final=False):
    p = packet(home, s, initial=not (allow_individual or final))
    fields(report, "reviewer run")
    require(report["reviewer"] in ("independent","human"), "independent critic or human required")
    require(report["run"] == p["run"],"wrong run")
    observations = report.get("frames")
    require(isinstance(observations,dict) and observations.keys() == p["frames"].keys(), "review every direction frame")
    for name, frame in p["frames"].items():
        item = observations[name]
        fields(item, "sha256 observed tradeoff")
        require(item["sha256"] == frame["sha256"], "stale review for "+name)
    if p.get("stage")=="finalists":
        return selection.verdict(p,report)
    if p.get("stage")=="individual":
        require(allow_individual,"finish individual reviews first")
        return p
    fields(report,"recommendation reason")
    require(report["recommendation"] in s["exploration"]["rendered"],"unknown recommendation")
    platforms.review(s, p, report)
    if p.get("stage")=="comparison":
        diversity.validate_pairs(p,report)
    comparisons = report.get("comparisons")
    require(isinstance(comparisons,dict) and comparisons.keys() == set(s["exploration"]["screens"]),
            "compare every task across directions")
    for item in comparisons.values():
        fields(item, "preferred reason")
        require(item["preferred"] in s["exploration"]["rendered"], "unknown preferred direction")

    if "ratings" in p:
        return selection.decision(p,report)
    return {}


def review(home, s, report):
    duel=s["options"].get("finalist_review")
    if duel:
        require(selection.FINAL not in s["artifacts"], "final verdict already locked")
    decision = validate_review(home, s, report, allow_individual=True)
    if decision.get("stage")=="individual":
        diversity.save(home,s,decision,report)
        return
    if duel and selection.FILE in s["artifacts"]:
        put(home,s,selection.FINAL,report)
    elif decision:
        if duel:
            selection.duel(packet(home,s),decision,report["runnerUp"])
        put(home,s,selection.FILE,decision)
        s["exploration"]["finalists"]=decision["finalists"]
    if selection.FINAL not in s["artifacts"]:
        put(home, s, "direction-review.json", report)
        if duel:
            return
    s["exploration"]["reviewed"] = True
    if user_decides(s):
        s["status"] = "awaiting_approval"
