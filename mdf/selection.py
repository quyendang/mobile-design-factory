"""Separate visual preference from task fitness. Never infer an approval from a score."""
from .design import fields, require

FILE = "direction-selection.json"
RUBRIC = {
    "visual": "0–10 for the hierarchy, typography, finish and legibility of this frame.",
    "task": "0–10 for visible support for the screen's task. Do not infer untested interaction.",
    "identity": "0–10 once per direction for a distinctive cue that serves the task across screens.",
}


def rating(row):
    fields(row, "reason")
    value = row.get("score")
    require(set(row) == {"score", "reason"} and type(value) in (int, float) and 0 <= value <= 10,
            "each rating needs a numeric score from 0 to 10 and a reason")
    return value


def scores(frames, observations):
    """Equal weight per task screen, even if one screen has more states."""
    result = {}
    for key, note in observations.items():
        groups = {}
        for name, row in note["frames"].items():
            screen = frames[name]["screen"]
            groups.setdefault(screen, []).append(row)
        per_screen = {screen: {axis: sum(rating(row[axis]) for row in rows)/len(rows)
                               for axis in ("visual", "task")} for screen, rows in groups.items()}
        result[key] = dict(screens=per_screen, identity=rating(note["identity"]),
                           **{axis: round(sum(x[axis] for x in per_screen.values())/len(groups), 4)
                              for axis in ("visual", "task")})
    return result


def leaders(rows, axis):
    best = max(row[axis] for row in rows.values())
    return sorted(key for key,row in rows.items() if row[axis] == best)


def finalists(picks, recommendation, visual=()):
    """Keep all conflicting task winners, including a third winner if necessary."""
    return sorted(set(picks.values()) | {recommendation} | set(visual))


def decision(packet, report):
    rows = packet["ratings"]
    picks = {screen: item["preferred"] for screen,item in report["comparisons"].items()}
    visual = leaders(rows, "visual")
    recommendation = report["recommendation"]
    retained = finalists(picks, recommendation, visual)
    fields(report, "selectionReason")
    require(recommendation in visual or recommendation in picks.values(),
            "recommend a visual leader or a screen winner")
    if len(retained) > 1:
        costs = report.get("tradeoffs")
        require(isinstance(costs,dict) and set(costs) == set(retained),
                "explain the visual and task tradeoffs for every finalist: " + ", ".join(retained))
        for item in costs.values():
            fields(item,"visual task")
    return dict(scores=rows, screenChoices=picks, recommendation=recommendation, finalists=retained,
                split=len(set(picks.values()))>1, visualLeaders=visual, taskLeaders=leaders(rows,"task"),
                identityLeaders=leaders(rows,"identity"), reason=report["selectionReason"],
                tradeoffs=report.get("tradeoffs",{}) if len(retained)>1 else {},
                evidence={k:m["sha256"] for k,m in packet["frames"].items()})

FINAL = "direction-final.json"


def duel(packet, initial, runner):
    """Hide earlier scores and rank. Keep the earlier choice plus one challenger."""
    import hashlib
    import json
    first = initial["recommendation"]
    others = set(initial["finalists"]) - {first}
    if len(others) == 1:
        runner = next(iter(others))
    require(runner != first and runner in (others or initial["scores"]),
            "runnerUp must identify a distinct eligible challenger")
    ids = sorted([first, runner])
    frames = {k:v for k,v in packet["frames"].items() if v["direction"] in ids}
    for k,v in frames.items():
        require(v["sha256"] == initial["evidence"].get(k), "changed finalist evidence")
    body = json.dumps([packet["run"],initial,ids], sort_keys=True, separators=(",",":"))
    return dict(stage="finalists", run=packet["run"], platform=packet["platform"],
                brief=packet["brief"], candidates=ids, frames=frames,
                lock=hashlib.sha256(body.encode()).hexdigest())


def verdict(packet, report):
    fields(report,"lock recommendation reason")
    require(report["lock"] == packet["lock"], "wrong finalist lock")
    ids = packet["candidates"]
    require(report["recommendation"] in ids, "choose one finalist")
    screens = {m["screen"] for m in packet["frames"].values()}
    by_screen = report.get("comparisons")
    require(isinstance(by_screen,dict) and set(by_screen)==screens, "compare each screen")
    def preference(item):
        fields(item,"preferred reason")
        require(item["preferred"] in ids, "unknown finalist preference")
    for row in by_screen.values():
        require(isinstance(row,dict) and set(row)=={"visual","task"}, "separate visual and task")
        for item in row.values():
            preference(item)
    preference(report.get("identity"))
    return report
