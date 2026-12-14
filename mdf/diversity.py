"""Separate each first impression from the comparative decision."""
from itertools import combinations
from . import selection, surfaces
from .design import fields, require
from .storage import get, put

AXES = ("composition", "typography", "density", "components", "imagery", "material", "data")
FILE = "direction-observations.json"


def validate_plan(d):
    require("background" in d["palette"], "individual review needs palette.background")
    fields(d["basis"], "surface environment alternative material data")


def pale(colors):
    return len(colors)>1 and all(min(surfaces.rgb(c))>=225 for c in colors)


def measured_hints(frames):
    groups={}
    for frame in frames.values():
        groups.setdefault(frame["screen"],[]).append(frame.get("marginColor",{}))
    return [screen for screen,samples in groups.items()
            if all(x.get("share",0)>=.60 for x in samples) and pale([x["hex"] for x in samples])]


def hints(items):
    """Hints never enforce a lightness quota or override the brief."""
    colors = [d["palette"]["background"] for d in items]
    out = []
    if pale(colors):
        out.append(dict(kind="all-pale", colors=colors,
                        note="Check whether each pale canvas suits the viewing conditions and content."))
    for a,b in combinations(items, 2):
        def words(d, axis):
            return " ".join(d["basis"][axis].casefold().split())
        same = [k for k in ("surface","material","data") if words(a,k)==words(b,k)]
        if same:
            out.append(dict(kind="shared-treatment", directions=[a["id"],b["id"]], axes=same,
                            note="Check these shared treatments against the actual tasks."))
    return out


def observations(home, s):
    return get(home,s,FILE) if FILE in s["artifacts"] else {}


def individual(home, s):
    """Include only the next unreviewed direction. Never send earlier reports here."""
    ex = s["exploration"]
    done = observations(home,s)
    for key,version in surfaces.order(s["runId"],ex["rendered"]):
        if key not in done:
            return key,version
    return None


def save(home,s,packet,report):
    key = packet["direction"]
    scored = "rubric" in packet
    expected={"run","direction","reviewer","frames","axes","surface"}
    if scored:
        expected.add("identity")
        selection.rating(report.get("identity"))
    require(set(report)==expected,"individual review needs exactly "+", ".join(sorted(expected)))
    require(report["direction"]==key, "wrong individual direction")
    fields(report,"surface")
    fields(report["axes"]," ".join(AXES))
    require(set(report["axes"])==set(AXES), "unexpected observation axis")
    for row in report["frames"].values():
        keys={"sha256","observed","tradeoff"}
        if scored:
            for axis in ("visual","task"):
                selection.rating(row.get(axis))
                keys.add(axis)
        require(set(row)==keys, "unexpected individual frame fields")
    done = observations(home,s)
    require(key not in done,"individual review already recorded")
    done[key] = report
    put(home,s,FILE,done)


def comparison(home,s,frames):
    """Measure the same task across alternatives. Changes in text also move edges."""
    done = observations(home,s)
    groups = {}
    for name,m in frames.items():
        groups.setdefault(m["direction"],{})[name]=m["sha256"]
    require(done.keys()==groups.keys(),"missing individual observations")
    for key,hashes in groups.items():
        require({k:f["sha256"] for k,f in done[key]["frames"].items()}==hashes,
                "individual observations no longer match the captures")
    return dict(stage="comparison",observations=done,allPaleScreens=measured_hints(frames),
                pairs=visual_pairs(frames,lambda name:get(home,s,name)))


def visual_pairs(frames, load):
    from . import consistency
    pairs=[]
    by_screen={}
    for name,m in frames.items():
        by_screen.setdefault(m["screen"],[]).append(name)
    for screen,names in by_screen.items():
        grids={k:consistency.edge_grid(load(k)) for k in names}
        for a,b in combinations(names,2):
            pair=dict(screen=screen,images=[a,b])
            if any(grids[a] or b"") and any(grids[b] or b""):
                similarity=consistency.similarity(grids[a],grids[b])
                pair.update(edgeSimilarity=round(similarity,4),checkLayout=similarity>=.96)
            pairs.append(pair)
    return pairs


def validate_pairs(packet,report):
    expected={tuple(x["images"]) for x in packet["pairs"]}
    rows=report.get("pairs")
    require(isinstance(rows,list) and len(rows)==len(expected),"review every same-screen pair")
    for row in rows:
        fields(row,"evidence")
        names=row.get("images")
        require(isinstance(names,list) and all(isinstance(k,str) for k in names)
                and tuple(names) in expected,"unknown or repeated image pair")
        expected.remove(tuple(names))
        axes=row.get("differences")
        require(isinstance(axes,list) and all(k in AXES for k in axes) and len(set(axes))==len(axes),
                "list distinct visible differences beyond color, or [] for a near duplicate")
    fields(report,"surfaceDecision runnerUp")
