"""The active host owns MCP access. Store only the result and a scoped decision."""
from .storage import stamp

PROMPTS = {
    "missing": "Mobbin MCP is missing or disabled. Install or enable it, or skip Mobbin for this research?",
    "login": "Mobbin needs authentication. Sign in or reconnect, or skip Mobbin for this research?",
    "plan": "This account lacks Mobbin access. Switch accounts and check again, or skip Mobbin and use other sources?",
    "credits": "Mobbin reports a usage limit. Wait or change accounts and check again, or skip Mobbin for this research?",
    "unavailable": "Could not verify Mobbin access. Check the connection again, or skip Mobbin for this research?",
    "no-results": "No suitable Mobbin screen was found. Try another query, or skip Mobbin for this research?",
}
RESULTS = ("ready", *PROMPTS)
ALTERNATIVES = ["official", "browser", "local"]


def access(s):
    return s.get("mobbin", {}).get("status", "unchecked")


def instructions(s):
    status = access(s)
    info = dict(status=status, scope="current research", alternatives=ALTERNATIVES,
                setup="https://mobbin.com/mcp")
    if status != "skipped":
        info["onExplicitSkip"] = "mdf mobbin skip --confirmed --run ID --revision N"
    if status == "unchecked":
        info["action"] = ("Discover Mobbin search_screens in the active host and check authentication. "
                          "Confirm any credit use before an actual search. Report the result with "
                          "mdf mobbin check --result RESULT --run ID --revision N. Never assume access or skip.")
        info["results"] = list(RESULTS)
    elif status in PROMPTS:
        info["question"] = PROMPTS[status]
        info["action"] = "Ask the user and wait. Recheck after setup. Only an explicit skip permits fallback."
    elif status == "ready":
        info["action"] = "Include at least one relevant Mobbin screen inspected in this research."
    else:
        info["action"] = "Use official, public or authorized local references without Mobbin."
    return info


def handle(a, s):
    if s["phase"] != "research" or "research-plan.json" not in s["artifacts"]:
        raise ValueError("Run research and complete any required brief approval first.")
    if a.operation == "check" and not a.result:
        if a.confirmed:
            raise ValueError("--confirmed is only for a user-requested skip")
        return
    if a.run != s["runId"] or a.revision != s["revision"]:
        raise ValueError("Mobbin decision needs the current --run and --revision from mdf next --json")
    previous = access(s)
    if previous == "skipped":
        raise ValueError("Mobbin was skipped for this research. Use rerun research to reconsider.")
    if a.operation == "skip":
        if not a.confirmed or a.result:
            raise ValueError("Only skip with --confirmed after an explicit decision to use other sources.")
        decision = dict(status="skipped", previous=previous, confirmed=True)
    else:
        if a.confirmed or a.result not in RESULTS:
            raise ValueError("Report only the observed Mobbin MCP result.")
        decision = dict(status=a.result, source="host")
    decision.update(at=stamp(), revision=s["revision"])
    question = PROMPTS.get(decision["status"])
    s.update(mobbin=decision, status="awaiting_input" if question else "pending",
             blockers=[question] if question else [])


def require_decision(s):
    status = access(s)
    if status not in ("ready", "skipped"):
        raise ValueError(PROMPTS.get(status, "Mobbin access unchecked. Run mdf next --json and verify Mobbin MCP before references."))


def verify_sources(s, refs):
    require_decision(s)
    has_mobbin = any(r["provider"] == "mobbin" for r in refs)
    if access(s) == "ready" and not has_mobbin:
        raise ValueError("Include an observed Mobbin screen or ask permission to skip Mobbin before using only other sources.")
    if access(s) == "skipped" and has_mobbin:
        raise ValueError("Mobbin was skipped. Use only the alternative sources.")
