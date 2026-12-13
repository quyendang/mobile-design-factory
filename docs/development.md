# Developing MDF

Use a clean checkout on macOS with Python 3.12 or newer, SQLite FTS5 and a shell that supports executable scripts. Set up an isolated environment for Pillow, used by pixel checks.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install Pillow
python3 scripts/package.py
python3 -m unittest discover -s tests -v
```

Some tests invoke the packaged CLI. Rebuild after editing the core or templates. Two HTTP tests require loopback permission. Check for skipped tests before treating a run as complete.

## Source map

| Location | Responsibility |
| --- | --- |
| [mdf/cli.py](../mdf/cli.py), [workflow.py](../mdf/workflow.py) | Command parsing, orchestration, budgets and revision checks |
| [discovery.py](../mdf/discovery.py), [research.py](../mdf/research.py), [design.py](../mdf/design.py) | Source inspection, research coverage and concept validation |
| [mdf/labs](../mdf/labs), [native.py](../mdf/native.py), [android.py](../mdf/android.py) | Native templates, generated test paths and runtime capture |
| [evidence.py](../mdf/evidence.py), [quality.py](../mdf/quality.py) | Image provenance, pixel probes, critique and audit |
| [studio.py](../mdf/studio.py), [studio.html](../mdf/studio.html) | Loopback server, feedback, local exports and review UI |
| [storage.py](../mdf/storage.py), [backup.py](../mdf/backup.py), [preferences.py](../mdf/preferences.py) | SQLite state, immutable artifacts, recovery and memory |
| [skills/mdf-design](../skills/mdf-design) and [roles](../roles) | Shared host instructions and visual critic |
| [examples](../examples) and [tests/fixtures](../tests/fixtures) | Sample projects, study inputs and captured regression evidence |

## Verify the distribution

Run the host checks only with both host CLIs installed. These scripts create temporary profiles and exercise plugin discovery, installation, updates, removal and data retention. They do not sign in to an AI service or run an inference request.

```sh
scripts/check-hosts.sh
scripts/test-install.sh
python3 scripts/studies.py
python3 scripts/release.py --keep-tested
(cd dist && shasum -a 256 -c SHA256SUMS)
```

The release script compares the existing CLI and catalogs with a fresh build and creates a full archive and a clean desktop starter. Package from a clean checkout only. Never use a starter that has already been opened for real project work as a distribution source.

Unit tests validate contracts and recorded sample captures. For a native change, run the [Trails walkthrough](guide.md#walk-through-trails) or a dedicated Android lab and check the actual device frames. Record platform, theme, locale and text size when reporting a defect. Share a minimal reproduction using sample data and a redacted summary. Keep personal projects, logs, full exports, device identifiers and authentication data private.
