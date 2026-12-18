"""What the user wants, kept as data the CLI can check: brief constraints, pairwise reference
preferences, who chooses the direction, and how often the critic agreed with that choice."""
import colorsys
import re
from .design import fields, require
from .storage import get, put, stamp

CONSTRAINTS = "constraints.json"
PAIRS = "preference-pairs.json"
APPEARANCES = ("light", "dark")
MIN_PAIRS = 4
DOMAINS = ("direct", "adjacent", "outside")
MIN_OTHER = .3
HEX = re.compile(r"#[0-9a-fA-F]{6}")


def active(s):
    """Only runs started from this version; older runs keep their original workflow."""
    return bool(s.get("tastePolicy"))


def _hls(value):
    return colorsys.rgb_to_hls(*(int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)))


def near(a, b):
    (h1, l1, s1), (h2, l2, s2) = _hls(a), _hls(b)
    if s1 < .12 and s2 < .12:
        return abs(l1 - l2) < .06
    gap = abs(h1 - h2) * 360 % 360
    return min(gap, 360 - gap) < 15 and abs(l1 - l2) < .15 and abs(s1 - s2) < .25


def constraints(home, s, data):
    require("directions.json" not in s["artifacts"], "constraints are fixed once directions exist; rerun selection to change them")
    require(isinstance(data, dict) and "appearance" in data and set(data) <= {"avoidColors", "appearance", "notes"},
            "constraints need appearance, optional avoidColors and notes")
    appearance = data["appearance"]
    require(isinstance(appearance, list) and appearance and len(set(appearance)) == len(appearance)
            and set(appearance) <= set(APPEARANCES), "appearance lists light and/or dark")
    avoid = data.get("avoidColors", [])
    require(isinstance(avoid, list), "avoidColors is a list")
    for item in avoid:
        fields(item, "hex reason")
        require(set(item) == {"hex", "reason"} and HEX.fullmatch(item["hex"]), "avoidColors item is {hex: #RRGGBB, reason}")
    notes = data.get("notes", [])
    require(isinstance(notes, list) and all(isinstance(n, str) and n.strip() for n in notes), "notes are strings")
    put(home, s, CONSTRAINTS, dict(appearance=appearance, avoidColors=avoid, notes=notes, at=stamp()))
    s["constraints"] = dict(appearance=appearance, avoid=[x["hex"] for x in avoid])


def check_palette(s, palette, who):
    for value in palette.values():
        for bad in (s.get("constraints") or {}).get("avoid", []):
            require(not near(value, bad), f"{who}: {value} is too close to {bad}, which the brief rules out")


def appearances(s):
    return (s.get("constraints") or {}).get("appearance", list(APPEARANCES))


def check_theme(s, theme):
    require(theme in appearances(s), f"the brief excludes {theme} appearance")


def matrix(s, items):
    allowed = appearances(s)
    return [x for x in items if x not in APPEARANCES or x in allowed]


def prefer(home, s, data):
    require("directions.json" not in s["artifacts"], "record preferences before visual directions")
    if isinstance(data, dict) and set(data) == {"skipped"}:
        require(isinstance(data["skipped"], str) and data["skipped"].strip(), "say why the user skipped")
        put(home, s, PAIRS, dict(skipped=data["skipped"], at=stamp()))
        return
    refs = {r["id"] for r in get(home, s, "references.json")}
    pairs = data.get("pairs") if isinstance(data, dict) else None
    require(isinstance(pairs, list) and len(pairs) >= MIN_PAIRS, f"ask the user at least {MIN_PAIRS} pairs, or record skipped")
    score, seen, out = {}, set(), []
    for p in pairs:
        require(isinstance(p, dict) and set(p) <= {"a", "b", "choice", "note"} and {"a", "b", "choice"} <= set(p),
                "each pair is {a, b, choice, note?}")
        a, b = p["a"], p["b"]
        require(a in refs and b in refs and a != b, "pairs use two different reference IDs")
        require(frozenset((a, b)) not in seen, "duplicate pair")
        seen.add(frozenset((a, b)))
        # The skill asks for a | b | none; a reference ID is accepted too. Store the chosen ID.
        p = dict(p, choice={"a": a, "b": b}.get(p["choice"], p["choice"]))
        require(p["choice"] in (a, b, "none"), "choice is a, b or none")
        out.append(p)
        require(isinstance(p.get("note", ""), str), "note is text")
        if p["choice"] != "none":
            loser = b if p["choice"] == a else a
            score[p["choice"]] = score.get(p["choice"], 0) + 1
            score[loser] = score.get(loser, 0) - 1
    pairs = out
    put(home, s, PAIRS, dict(pairs=pairs, preferred=sorted(k for k, v in score.items() if v > 0),
                             rejected=sorted(k for k, v in score.items() if v < 0),
                             notes=[p["note"] for p in pairs if p.get("note", "").strip()], at=stamp()))


def gate_constraints(s):
    if active(s):
        require(CONSTRAINTS in s["artifacts"], "record the brief constraints with mdf constraints first")


def gate_visual(s):
    if active(s):
        gate_constraints(s)
        require(PAIRS in s["artifacts"], "ask the user pairwise reference preferences and record them with mdf prefer, "
                                         "or record the skip the user chose")


def user_decides(s):
    ex = s.get("exploration") or {}
    return s["options"]["mode"] == "guided" or (active(s) and len(ex.get("rendered", {})) > 1)


def _table(db):
    db.execute("CREATE TABLE IF NOT EXISTS calibration(project TEXT, run TEXT, critic TEXT, user TEXT, at TEXT)")


def record_choice(db, home, s, direction):
    """Log the critic's recommendation next to the user's choice, to measure agreement over time."""
    from . import selection
    name = selection.FINAL if selection.FINAL in s["artifacts"] else "direction-review.json"
    if db is None or name not in s["artifacts"]:
        return None
    critic = get(home, s, name).get("recommendation")
    if not critic:
        return None
    _table(db)
    db.execute("DELETE FROM calibration WHERE project=? AND run=?", (s["projectId"], s["runId"]))
    db.execute("INSERT INTO calibration VALUES(?,?,?,?,?)", (s["projectId"], s["runId"], critic, direction, stamp()))
    return critic


def calibration(db):
    _table(db)
    rows = db.execute("SELECT critic, user FROM calibration").fetchall()
    agree = sum(r[0] == r[1] for r in rows)
    return dict(decisions=len(rows), agreed=agree, rate=round(agree / len(rows), 3) if rows else None)


def domains(s, refs, mappings):
    """Runs from policy 2 tag each reference by domain. Outside Quick mode at least 30% come from other
    domains, one from an unrelated field, and one DNA mapping cites it, so concepts are not only the category's look."""
    if s.get("tastePolicy", 0) < 2:
        return
    for r in refs:
        require(r.get("domain") in DOMAINS, "label each reference domain: direct, adjacent or outside")
    if s["options"]["mode"] == "quick" or s.get("creativePolicy", 0) >= 1:
        return  # creative runs: labels only; the mix is a suggestion
    other = [r["id"] for r in refs if r["domain"] != "direct"]
    outside = {r["id"] for r in refs if r["domain"] == "outside"}
    require(len(other) >= MIN_OTHER * len(refs), "at least 30% of references must come from adjacent or outside domains")
    require(outside, "include at least one reference from an unrelated field, with the reason it fits")
    require(any(m["ref"] in outside for m in mappings), "map at least one DNA principle to an outside reference")
