"""Product decisions authored by the host from a brief and a selected task."""
from .design import fields, identifier, require
from .storage import get, put

FILE = "product-identity.json"


def pending(s):
    return (s["options"].get("identity") and s["phase"] == "prototype"
            and FILE not in s["artifacts"])


def task_screens(flow):
    known = {n["id"] for n in flow["screens"]}
    main = {n["id"] for n in flow["screens"] if n["layout"] != "result"}
    required = flow.get("requiredScreens")
    if required is not None:
        require(isinstance(required, list) and all(isinstance(x, str) for x in required)
                and required and set(required) <= known, "invalid concept requiredScreens")
    required = set(required or []) | (main if len(main) <= 2 else {flow["screens"][0]["id"]})
    return known, required, min(2, max(1, len(main)))


def context(home, s, count):
    flow = next(c for c in get(home, s, "concepts.json") if c["id"] == s["selected"])
    _, required, minimum = task_screens(flow)
    return dict(concept=flow["id"], task=flow["task"], proposedAudience=flow["audience"],
                requestedAudience=s["options"].get("audience"), routeCount=count,
                screens={n["id"]: n["title"] for n in flow["screens"]},
                requiredScreens=sorted(required), minimumScreens=max(minimum, len(required)))


def submit(home, s, data, count, hypotheses):
    require(pending(s), "identity requires a newly selected concept with --identity")
    from .intent import gate_visual
    gate_visual(s)
    flow = next(c for c in get(home, s, "concepts.json") if c["id"] == s["selected"])
    known, required, minimum = task_screens(flow)
    fields(data, "audience moment need promise avoid")
    assumptions = data.get("assumptions")
    require(isinstance(assumptions, list) and all(isinstance(a, str) and 0 < len(a.strip()) <= 500
            for a in assumptions), "list inferred assumptions separately")
    routes = data.get("routes")
    require(isinstance(routes, list) and len(routes) == count, f"expected {count} identity routes")
    seen = set()
    screens = None
    plans = []
    for route in routes:
        fields(route, "id personality signature rationale composition typography imagery color")
        identifier(route["id"])
        for key in ("id", "signature", "composition"):
            value = key, " ".join(route[key].casefold().split())
            require(value not in seen, "duplicate identity " + key)
            seen.add(value)
        cues = route.get("cues")
        require(isinstance(cues, dict) and required <= cues.keys() <= known
                and len(cues) >= minimum
                and (screens is None or screens == cues.keys()), "map cues to the same task screens")
        screens = cues.keys()
        for cue in cues.values():
            require(isinstance(cue, str) and 0 < len(cue.strip()) <= 500, "describe a visible cue per screen")
        plan = {k: route[k] for k in "id personality signature rationale composition typography imagery color cues".split()}
        if "taste" in route:
            t = route["taste"]
            fields(t, "task adaptation")
            require(t["task"] in hypotheses, "unknown or disabled taste hypothesis")
            plan["taste"] = dict(task=t["task"], adaptation=t["adaptation"])
        plans.append(plan)
    applied = {p["taste"]["task"] for p in plans if "taste" in p}
    require(len(applied) <= 2 and (count == 1 or any("taste" not in p for p in plans)),
            "use at most two taste hypotheses and preserve an independent alternative")
    product = {k: data[k] for k in "audience moment need promise avoid assumptions".split()}
    put(home, s, FILE, dict(product, concept=s["selected"], routes=plans, schema=1))


def match(home, s, items):
    if FILE not in s["artifacts"]:
        return
    plans = get(home, s, FILE)["routes"]
    require({p["id"] for p in plans} == {d["id"] for d in items}, "use the identity route IDs")
    for d in items:
        if s.get("creativePolicy", 0) >= 1:
            continue  # the route is a starting point; renders may move it
        plan = next(p for p in plans if p["id"] == d["id"])
        for axis in ("composition", "typography", "imagery"):
            require(d["axes"][axis] == plan[axis], f"keep identity {axis} for {d['id']}")
        require(d["basis"]["personality"] == plan["personality"], "keep identity personality")
    require(set(plans[0]["cues"]) == set(items[0]["screens"]), "render the identity task screens")


def review(home, s, packet):
    """Expose observable targets only, without personal sources or rejected routes."""
    if FILE in s["artifacts"]:
        product = get(home, s, FILE)
        chosen = packet.get("direction") or s.get("chosenDirection", {}).get("id")
        packet["identity"] = dict(promise=product["promise"], avoid=product["avoid"],
            routes=[{k: p[k] for k in ("id", "signature", "cues")}
                    for p in product["routes"] if not chosen or p["id"] == chosen])
