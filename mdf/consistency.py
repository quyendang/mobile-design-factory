"""Cross-screen design rules and comparisons for an opted-in creative journey."""
from collections import defaultdict
from io import BytesIO
from math import sqrt
from .design import fields, require, identifier
from .storage import get, put
from .explore import pixel_hash

FILE = "consistency.json"
AXES = ("color", "typography", "spacing", "components", "identity", "layout")


def enabled(s):
    return s["options"].get("consistency") or FILE in s["artifacts"]


def record(home, s, prefix, plan, screens, controls):
    """Keep the original rules through refinements, permitting new screens."""
    if plan is None and not enabled(s):
        return
    require(isinstance(plan, dict), "supply consistency in the full creative prototype")
    require(set(plan) == {"rules", "screens", "anchor"}, "consistency needs rules, screens and anchor")
    rules, rows, anchor = plan["rules"], plan["screens"], plan["anchor"]
    fields(rules, " ".join(AXES[:-1]))
    require(set(rules) == set(AXES[:-1]), "unexpected consistency rule")
    require(isinstance(rows, dict) and len(rows) >= 2 and rows.keys() == set(screens),
            "consistency must cover every distinct journey screen")
    require(isinstance(anchor, str) and anchor in rows, "choose a captured anchor screen")
    implementations = {c["id"]: c["implementation"] for c in controls}
    for name, row in rows.items():
        fields(row, "task layout cue")
        identifier(row["layout"])
        require(set(row) == {"task", "layout", "cue", "controls"}, "unexpected screen fields")
        ids = row["controls"]
        require(isinstance(ids, list) and all(isinstance(k, str) and k in implementations for k in ids)
                and len(set(ids)) == len(ids), "use declared control IDs for " + name)
    baseline = get(home, s, FILE) if FILE in s["artifacts"] else None
    if baseline:
        require(baseline["rules"] == rules and baseline["anchor"] == anchor,
                "shared rules or anchor changed, rerun selection for a new baseline")
        require(baseline["screens"].keys() <= rows.keys(), "keep regression coverage for prior screens")
    data = dict(plan, implementations=implementations, direction=s.get("chosenDirection", {}).get("id"))
    put(home, s, prefix + FILE, data)
    if not baseline:
        put(home, s, FILE, data)
    else:
        # Preserve the first specification for each screen, including later additions.
        for name in rows.keys() - baseline["screens"].keys():
            baseline["screens"][name] = rows[name]
        for k, value in implementations.items():
            baseline["implementations"].setdefault(k, value)
        put(home, s, FILE, baseline)


def edge_grid(raw):
    """Spatial density of edges, ignoring status and home bars. Optional Pillow."""
    try:
        from PIL import Image, ImageFilter
    except ImportError:
        return None
    with Image.open(BytesIO(raw)) as im:
        gray = im.convert("L")
    edges = gray.filter(ImageFilter.FIND_EDGES)
    w, h = edges.size
    if w < 96 or h < 160:
        return None
    return edges.crop((2, h//16, w-2, h-h//24)).resize((12, 24), Image.Resampling.BOX).tobytes()


def similarity(a, b):
    if not a or not b:
        return 0
    scale = sqrt(sum(x*x for x in a) * sum(y*y for y in b))
    return sum(x*y for x,y in zip(a,b)) / scale if scale else 0


def comparisons(home, s, frames):
    """Compare only frames from one render at a time. Hints are not visual verdicts."""
    key = f"v{s['version']}-" + FILE
    if key not in s["artifacts"]:
        return None
    data, baseline = get(home, s, key), get(home, s, FILE)
    rows = data["screens"]
    groups, hints, pairs = defaultdict(list), [], {}
    for name, row in rows.items():
        first = baseline["screens"][name]
        for axis in ("cue", "layout", "controls"):
            if first[axis] != row[axis]:
                hints.append(dict(screen=name, changed=axis, before=first[axis], after=row[axis]))
    for k, impl in data["implementations"].items():
        old = baseline["implementations"][k]
        if impl != old:
            hints.append(dict(control=k, changed="implementation", before=old, after=impl))
    layouts = defaultdict(list)
    for name, row in rows.items():
        layouts[row["layout"]].append(name)
    for layout, names in layouts.items():
        if len({rows[n]["task"].casefold().strip() for n in names}) > 1:
            hints.append(dict(sharedLayout=layout, screens=names))
    for image, meta in frames.items():
        groups[meta["variant"]].append(image)
    for names in groups.values():
        require({frames[k]["screen"] for k in names} == rows.keys(), "incomplete consistency evidence")
        anchor = next(k for k in names if frames[k]["screen"] == data["anchor"])
        other = next(k for k in names if frames[k]["screen"] != data["anchor"])
        seen, grids = {}, {}
        for image in names:
            pairs[image] = other if frames[image]["screen"] == data["anchor"] else anchor
            raw = get(home, s, image)
            digest = pixel_hash(raw)
            prior = seen.setdefault(digest, image)
            if frames[prior]["screen"] != frames[image]["screen"]:
                hints.append(dict(identicalPixels=[prior, image]))
                continue
            grid = edge_grid(raw)
            for previous, other_grid in grids.items():
                if frames[previous]["screen"] == frames[image]["screen"]:
                    continue
                score = similarity(grid, other_grid)
                if score >= 0.96:
                    hints.append(dict(similarStructure=[previous, image], edgeSimilarity=round(score, 3)))
            grids[image] = grid
    return dict(**data, hints=hints, compareTo=pairs, axes=list(AXES))


def validate(home, s, frames, report):
    packet = comparisons(home, s, frames)
    if packet is None:
        return
    require(report["reviewer"] in ("independent", "human"), "independent consistency review required")
    for key, target in packet["compareTo"].items():
        item = report["frames"][key].get("consistency")
        fields(item, "comparedTo observation")
        require(item["comparedTo"] == target, "compare with the assigned frame in this variant")
        drift = item.get("drift")
        require(isinstance(drift, list) and all(a in AXES for a in drift),
                "list only known drift axes")
        if drift:
            require(any(x["image"] == key and x["gate"] == "design" for x in report["issues"]),
                    "document visible drift with a localized design issue on " + key)
    report["consistency"] = dict(compareTo=packet["compareTo"], hints=packet["hints"],
                                 contract=s["artifacts"][f"v{s['version']}-"+FILE]["sha256"])
