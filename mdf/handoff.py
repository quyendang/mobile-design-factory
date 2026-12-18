"""Implementation package for an approved design: what production code must reproduce."""
import json
from pathlib import Path
from .storage import get, put

SPEC = "implementation-spec.md"
SHARED = ("concepts.json", "direction.json", "product-identity.json", "consistency.json",
          "design-dna.json", "references.json")


def _load(home, s, name):
    return get(home, s, name) if name in s["artifacts"] else None


def _block(title, data):
    if not data:
        return ""
    return f"## {title}\n\n```json\n{json.dumps(data, ensure_ascii=False, indent=2)}\n```\n\n"


def build(home, s):
    v = s["version"]
    prefix = f"v{v}-"
    names = sorted(k for k in s["artifacts"] if k.startswith(prefix)) + [k for k in SHARED if k in s["artifacts"]]
    files = {k: str(home / s["artifacts"][k]["path"]) for k in names}
    source = next((k for k in (prefix + "Lab.swift", prefix + "MainActivity.kt") if k in files), None)
    shots = [k for k in names if k.endswith("screen.png")]
    flow = next((c for c in _load(home, s, "concepts.json") or [] if c.get("id") == s.get("selected")), None)
    direction = _load(home, s, "direction.json")
    identity = _load(home, s, "product-identity.json")
    if identity and direction:
        identity = dict(identity, routes=[r for r in identity.get("routes", []) if r.get("id") == direction.get("id")]
                        or identity.get("routes"))
    controls = _load(home, s, prefix + "controls.json")
    lines = [
        f"# Implementation spec · run {s['runId']} · v{v}\n",
        f"Approved: {json.dumps(s['approvals'][-1], ensure_ascii=False)}\n",
        f"Framework: {s.get('framework')} · engine: {s.get('engine', 'structured')}\n",
        "## Rules\n",
        "1. The approved lab source and screenshots are the visual contract. Read the source before writing code.",
        "2. Reproduce layout, hierarchy, spacing, typography, colors, controls and copy exactly. "
        "Change only data sources, navigation wiring and architecture glue to fit the project.",
        "3. Replace fixed lab data with real data. Remove lab-only test identifiers unless the project uses them.",
        "4. Map every lab control to a project component in a table (lab control → project component). "
        "Use an existing component only when it renders the same; otherwise port the lab version.",
        "5. Any deviation from the lab needs a written reason in the mapping table. Silent changes are defects.",
        "6. After implementing, capture each screen below from the real app in the same theme, font and locale, "
        "and compare side by side with the approved screenshot. Fix or list every visible difference.\n",
        "## Files\n",
        f"- Lab source: `{files[source]}`" if source else "- Lab source: missing",
        *[f"- Approved screenshot `{k}`: `{files[k]}`" for k in shots],
        *[f"- `{k}`: `{files[k]}`" for k in names if k != source and k not in shots],
        "",
        _block("Selected concept (screens and actions)", flow),
        _block("Chosen visual direction", direction),
        _block("Product identity", identity),
        _block("Cross-screen consistency rules", _load(home, s, prefix + "consistency.json")
               or _load(home, s, "consistency.json")),
        _block("Tokens", _load(home, s, prefix + "tokens.json")),
        _block("Controls (lab id → implementation)", controls),
        _block("Journey", _load(home, s, prefix + "journey.json") or _load(home, s, prefix + "test-path.json")),
        _block("Principle applications", (_load(home, s, prefix + "mapping.json") or {}).get("applications")),
        *android(home, s, direction, files),
    ]
    put(home, s, SPEC, "\n".join(lines))
    files[SPEC] = str(home / s["artifacts"][SPEC]["path"])
    put(home, s, "handoff.json", dict(approval=s["approvals"][-1], framework=s.get("framework"), version=v,
                                      assets={k: s["artifacts"][k]["sha256"] for k in names if k.startswith(prefix)},
                                      spec=files[SPEC], source=files.get(source), screenshots=[files[k] for k in shots],
                                      files=files))
    return files[SPEC]


def android(home, s, direction, files):
    """Two-platform runs: the Android render of the chosen direction is the Android contract.
    The iOS sections above stay the iOS contract; shared content, data encoding, copy and palette apply to both."""
    # ponytail: Android is checked at the direction render, not by a full Android prototype QA loop; add one if
    # Android drifts from the approved screens in practice.
    v = (direction or {}).get("androidVersion")
    if not v:
        return []
    prefix = f"v{v}-"
    names = sorted(k for k in s["artifacts"] if k.startswith(prefix))
    files.update({k: str(home / s["artifacts"][k]["path"]) for k in names})
    rows = [f"| {r['role']} | {r['ios']} | {r['android']} | {r['reason']} |" for r in direction.get("components", [])]
    return ["## Android (Jetpack Compose)\n",
            "Implement Android from these files, not by porting the iOS screens. Keep the shared layer "
            "(content, information structure, data encoding, copy, brand palette) and use the Android choices below.\n",
            *[f"- `{k}`: `{files[k]}`" for k in names], "",
            _block("Platform idiom", direction.get("platforms")),
            "| Role | iOS | Android | Reason |\n|---|---|---|---|\n" + "\n".join(rows) + "\n" if rows else ""]


START, END = "<!-- mdf:handoff start -->", "<!-- mdf:handoff end -->"
RULE_FILES = ("CLAUDE.md", "AGENTS.md")


def rules(s, spec):
    a = s["approvals"][-1]
    return f"""{START}
## Approved MDF design

An MDF design for this project was approved (run {s['runId']}, revision {a.get('revision')}, concept {s.get('selected')}).
Whenever you implement or change the screens it covers, follow `{spec}`:
1. Read the spec in full, then the lab source and every approved screenshot it lists. Re-read them after context compaction. For Android code use the spec's Android section and its Compose source; for iOS code use the rest. Never port one platform's screens to the other.
2. Keep layout, hierarchy, spacing, typography, colors, controls and copy. Adapt only data, navigation and architecture.
3. Before coding, show a table mapping each lab control to a project component, with the reason for any deviation.
4. After coding, capture the real screens in the same theme, font and locale, compare them side by side with the approved screenshots, fix differences and report the remaining ones.

Written by MDF. A later approval replaces this block.
{END}
"""


def write_rules(root, s, spec):
    """Update existing CLAUDE.md / AGENTS.md, or create both. Only the MDF block is touched."""
    # ponytail: one block per project, the latest approval wins; key blocks by run if parallel features need it.
    spec = spec.replace(str(Path.home()), "~", 1)
    targets = [root / n for n in RULE_FILES if (root / n).is_file()] or [root / n for n in RULE_FILES]
    written = []
    for path in targets:
        if path.is_symlink() or (path.exists() and not path.is_file()):
            continue
        text = path.read_text() if path.exists() else ""
        block = rules(s, spec)
        if START in text and END in text:
            head, rest = text.split(START, 1)
            text = head + block + rest.split(END, 1)[1].lstrip("\n")
        else:
            text = text + ("\n" if text and not text.endswith("\n") else "") + ("\n" if text else "") + block
        path.write_text(text)
        written.append(str(path))
    return written


def approved(home, s, root):
    spec = build(home, s)
    s["handoff"] = True
    return dict(implementationSpec=spec, projectRules=write_rules(root, s, spec))
