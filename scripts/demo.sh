#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export MDF_HOME="${MDF_HOME:-$PWD/.build/demo}"
bin/mdf design --project examples/Trails --new --mode auto --brief "Choose and save a walk before work in 30 minutes" --screen TrailListView >/dev/null
bin/mdf research --project examples/Trails >/dev/null
bin/mdf references --project examples/Trails < examples/quickstart/evidence.json >/dev/null
bin/mdf concepts --project examples/Trails < examples/quickstart/concepts.json >/dev/null
bin/mdf select --concept time --reason "Filter walks by the available 30 minutes first." --project examples/Trails
