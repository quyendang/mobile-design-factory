#!/bin/sh
set -eu
base=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
export HOME="$work" CLAUDE_CONFIG_DIR="$work/claude" CODEX_HOME="$work/codex" MDF_HOME="$work/data"
export PATH="$base/dist:$PATH"
mkdir -p "$CLAUDE_CONFIG_DIR" "$CODEX_HOME"
cd "$work"
case "${1:-both}" in
claude|both)
claude plugin validate "$base/dist/claude/plugins/mdf"
claude plugin validate "$base/dist/claude"
claude plugin marketplace add "$base/dist/claude"
claude plugin install mdf@mdf-local
claude plugin details mdf@mdf-local
claude plugin uninstall mdf@mdf-local
;;
esac
case "${1:-both}" in
codex|both)
codex plugin marketplace add "$base/dist/codex"
codex plugin add mdf@mdf-local
codex plugin list --marketplace mdf-local
python3 "$base/scripts/check-codex.py"
codex plugin remove mdf@mdf-local
;;
esac
