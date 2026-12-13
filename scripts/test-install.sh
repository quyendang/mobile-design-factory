#!/bin/sh
set -eu
base=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
export HOME="$work" CLAUDE_CONFIG_DIR="$work/claude" CODEX_HOME="$work/codex" MDF_HOME="$work/data"
mkdir -p "$CLAUDE_CONFIG_DIR" "$CODEX_HOME"
export PATH="$HOME/.local/bin:$PATH"
cd "$work"
python3 "$base/scripts/install.py" install --host both
mdf analyze --project "$base/examples/Trails" > before.json
python3 "$base/scripts/install.py" update --host both
mdf resume --project "$base/examples/Trails" > after.json
python3 -c 'import json; a,b=[json.load(open(f)) for f in ("before.json","after.json")];assert (a["runId"],a["revision"])==(b["runId"],b["revision"])'
python3 "$base/scripts/install.py" uninstall --host claude
mdf --version
python3 "$base/scripts/install.py" uninstall --host codex
test -f "$work/data/mdf.sqlite3"
test ! -e "$work/.local/bin/mdf"
python3 "$base/scripts/install.py" install --host both
mdf resume --project "$base/examples/Trails" > reinstalled.json
python3 -c 'import json; a,b=[json.load(open(f)) for f in ("before.json","reinstalled.json")];assert (a["runId"],a["revision"])==(b["runId"],b["revision"])'
python3 "$base/scripts/install.py" uninstall --host both
echo 'MDF data retained after reinstall'
