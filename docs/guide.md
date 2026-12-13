# Using Mobile Design Factory

[Overview](../README.md) · [Desktop starter](claude-desktop.md) · [Development](development.md)

## Choose a setup

| Goal | What you need |
| --- | --- |
| Try the three sample studies | Python 3.12+, SQLite FTS5 and a browser |
| Start from a natural-language brief | The CLI and a configured Codex or Claude Code host with local tools |
| Use local images or a web reference | Permission to inspect the source and a host with vision |
| Build and capture a prototype | The corresponding [native toolchain](#native-labs) |
| Run pixel probes and the complete test suite | Pillow in the Python environment that runs MDF |

The reference environment is macOS. The CLI uses POSIX tools and paths. Windows and Linux have not been validated for the full workflow.

### Install from a release

Download `MDF-1.0.1.zip` and `SHA256SUMS` from [the same release](https://github.com/quyendang/mobile-design-factory/releases/tag/v1.0.1). In the download directory, verify the bundle before extracting to a fresh folder.

```sh
grep '  MDF-1.0.1.zip$' SHA256SUMS | shasum -a 256 -c -
unzip MDF-1.0.1.zip
cd MDF
python3 scripts/install.py install --host both
export PATH="$HOME/.local/bin:$PATH"
mdf --version
mdf doctor
```

Choose `codex` or `claude` instead of `both` if only one CLI is installed. The installer registers a local marketplace named `mdf-local`. Use `--host cli` to skip host registration. Add the PATH line to your shell profile if needed and restart your host. For source installations, first run `python3 scripts/package.py` in the checkout. The automatic GitHub source archives omit built files.

### Start in a host

Open the product folder in a new session. In Codex, ask it to use the **mdf-design** skill. In Claude Code, start with **/mdf:design**. Try a brief like this one.

> Use MDF in Guided mode. Redesign the overdue task flow for Jetpack Compose. Preserve scheduling behavior. Explore three ways to move a task to tomorrow. Use Material conventions and show the tradeoffs before generating code. Keep production read-only.

MDF scans source files and records supporting evidence. Ask the host to verify important assumptions. Static analysis can miss dynamic routes or generated UI. In a multi-module project, point `--project` at the module you want to study. For an empty directory, add `--framework swiftui` or `--framework compose`.

| Mode | Use it for | Decision points |
| --- | --- | --- |
| Guided | New concepts and substantial changes | Review the brief, select a concept, review a submitted art direction and approve the final revision |
| Auto | A first pass under a fixed budget | The host may recommend a concept. Final approval remains yours. |
| Quick | One screen or a focused change | Defaults to one concept and up to five references |

### Run the CLI directly

From the product directory, run the following to get a research plan.

```sh
mdf design --mode guided --count 3 --brief "Save a nearby walk in under 30 minutes"
mdf research
mdf next --json
```

The returned `workflow.next` identifies the next action. Use `workflow.inputs` to locate evidence and `workflow.remaining` to check the budget. Only approve a revision you have actually reviewed. Replace the placeholders in this example with the current values from `mdf status --json`.

```sh
mdf approve brief --run RUN_ID --revision NUMBER --reason "Time is the main constraint"
```

The CLI validates data, saves state and runs tools. The host supplies research observations, UX hypotheses, design choices and critique. Running `mdf research` alone creates a plan. For real work, ask the host to view authorized sources and submit observations through `mdf references`. Inspect the coverage report for gaps. See the [host workflow](../skills/mdf-design/references/workflow.md) for JSON inputs and approval commands.

Prefer official platform guidance, real product screens and authorized local material. With Mobbin MCP, use an authorized host session and generic queries. Confirm credit use first. MDF accepts observations and canonical screen links for supported iOS and web sources. It does not bundle restricted images. Check Android decisions against Material guidance separately.

## Check Mobbin before collecting references

Starting with 1.0.1, Guided, Auto and Quick pause before accepting references. In Guided mode, review the brief first. Codex or Claude Code checks for Mobbin MCP and verifies access in the active session. The local CLI cannot authenticate on behalf of the host. Tool discovery alone does not establish permission to search.

| What the host finds | Your choices |
| --- | --- |
| MCP missing or disabled | Install or enable it through [Mobbin setup](https://mobbin.com/mcp), or skip |
| Missing or expired sign-in | Sign in through the host or skip |
| Account, plan or usage restriction | Change accounts, wait for access or skip |
| Connection error or no useful screens | Recheck, change the query or skip |
| Relevant screen observed | Use the observed screen alongside other references |

You can say **Skip Mobbin for this research** at any time before submitting evidence. This allows official guidance, public product screens and authorized local images. MDF still requires viewed product evidence. There is no automatic change of plan or paid retry. The host asks before using credits. Reopen the same project and use `mdf resume` after setup. A new run or `mdf rerun research` requires a fresh decision.

### CLI integration

Read `mdf next --json` and inspect `workflow.mobbin`. The read-only `mdf mobbin check` returns host instructions and the last recorded status. The host reports a live result using `mdf mobbin check --result RESULT --run ID --revision N`. See [allowed results and questions](../skills/mdf-design/references/mobbin.md). When status is `awaiting_input`, present `workflow.decision` and wait. Only after an explicit opt-out, use `mdf mobbin skip --confirmed --run ID --revision N` with the current run and revision. The coverage report includes the decision and number of Mobbin screens. Never pass login credentials or raw error messages.

The bundled offline examples replay fixed sample decisions and do not contact Mobbin.

## Walk through Trails

Run this from the release folder or checkout after packaging. Use the same terminal for the steps below. Setting a dedicated home keeps the demo separate from your regular projects.

```sh
export MDF_HOME="$PWD/.build/demo"
export PATH="$PWD/dist:$PATH"
scripts/demo.sh
mdf next --project examples/Trails --json
mdf review --project examples/Trails
```

Open the printed loopback URL. The demo replays the English [sample inputs](../examples/quickstart), generates three clickable flows and recommends **Time first** in Auto mode. In **Wireframe**, choose **30 min**, **Orchard**, then **Save walk**. Explore the other flows or inspect the reference observations. Stop the server with Control-C.

To generate SwiftUI source, apply the sample direction and tokens. The three zero-based action indices follow the path above.

```sh
mdf direction --project examples/Trails < examples/quickstart/direction.json
mdf prototype --project examples/Trails --tokens --test-path 1 1 0 < examples/quickstart/tokens.json
mdf status --project examples/Trails --json
```

With the iOS toolchain available, run the UI test, verify the captures and open the gallery.

```sh
mdf render --project examples/Trails --os 18.6 --locale en_US
mdf check --project examples/Trails
mdf review --project examples/Trails
```

![Review Studio showing the captured Trails journey](images/studio.png)

The live server accepts feedback. An exported HTML file is read-only. Use **Captures** to filter by device or theme, pin a comment or compare two versions. Overlay requires matching pixel dimensions. **Source** and **Design system** show what generated the selected revision. Close the demo shell when finished or run `unset MDF_HOME` to return to the default data directory.

## Native labs

The renderers support a bounded set of layouts and actions. They use sample data and generated code in a separate lab. They do not build your production project. Define a test path reaching a terminal result. Verify all target states before treating a prototype as representative.

### SwiftUI

Install Xcode, XcodeGen and a supported Simulator runtime. The lab targets iOS 18+. The renderer accepts iOS 18.6 with iPhone 16 Pro by default, or 27.1 with iPhone Duo where available. It checks device compatibility, runs XCTest and shuts down the dedicated MDF simulator after capture. Allow several GB of free disk space.

After a successful capture, `mdf variant` followed by `mdf render --theme dark --font accessibility-large` tests another configuration of the same design. Use the same `--project` argument throughout. The iOS locale defaults to `en_US`. Use `--locale vi_VN` for Vietnamese system controls. Content strings come from the concept and tokens.

### Jetpack Compose

The offline lab uses JDK 17–25, cached Gradle 9.7.0, Android Gradle Plugin 9.5.3, Kotlin 2.5.0 and Android SDK platform 37.1. See [the build file](../mdf/labs/build.gradle.kts) for the complete dependency set. Provide Android Studio or `JAVA_HOME`, plus `ANDROID_HOME` for a nonstandard SDK path. Check `mdf doctor` before rendering. A missing dependency cache blocks the offline build.

Prepare a dedicated emulator named with an `MDF-` prefix in its own AVD directory. Keep its configuration and disk paths together. Use a free even port. The renderer controls the emulator settings, installs the debug APK, checks the requested screens and stops the emulator. For example, from the registered product directory after generating a Compose prototype, use the following with your actual AVD name and directory.

```sh
mdf render --avd-home "$HOME/mdf-avds" --avd MDF-Pixel7 --port 5588 --theme light --window compact
```

The renderer targets an emulator. Do not point it at a personal device. Android captures report the emulator locale. The Tasks study includes a sample-specific scheduling interaction with Vietnamese labels.

## Review and revise

Ask the host to inspect the runtime frames and source in a separate review pass. `mdf critique` requires a report tied to each frame. `mdf audit` evaluates seven categories against the evidence. The gate requires at least 85/100 overall, at least 7/10 per category, required checks and no major or blocking issues. Scores are review aids. Only a user decision approves the current revision.

For a change, pin feedback in Studio or submit `mdf feedback --kind revision --revision NUMBER --note "Increase the contrast of the save action"`. Use `mdf revise`, regenerate the prototype and capture it again. Automatic refinement is limited to three rounds per concept. After approval, use `mdf finish` to skip memory or `mdf finish --remember "Use a visible navigation title"` to save an agreed project preference.

## Daily operations

| Task | Command |
| --- | --- |
| Inspect the current run or its history | `mdf status --json` or `mdf history` |
| Suspend work and continue later | `mdf pause`, then `mdf resume` |
| Retry after fixing a failed prerequisite | `mdf retry`, then `mdf next --json` |
| Find a preference | `mdf memory find --note "navigation"` |
| Turn recall off or on for this project | `mdf memory disable` or `mdf memory enable` |
| Export metrics only | `mdf export --redact` |
| Inspect disk use | `mdf cache` |
| Back up all projects in the active home | `mdf backup` |

Memory defaults to the project. Only use `--scope global` for preferences you deliberately want to share across projects. Protect backups and full exports as private data. To restore, point `MDF_HOME` at a new directory that does not exist yet.

```sh
MDF_HOME="$HOME/mdf-restored" mdf restore /absolute/path/to/backup.zip
```

### Update or remove

Run `mdf backup` first. From the freshly extracted release, use `python3 scripts/install.py update --host both` with the host selection you installed. To remove, use `python3 scripts/install.py uninstall --host both`. The installer leaves your design home intact. Restart the host after changes.

### Troubleshooting

- **Command missing** — Check `command -v python3`, `python3 --version` and `command -v mdf`. Add the installation bin directory to PATH in the host environment.
- **Studio cannot open** — Permit loopback connections and use the complete URL printed by the current server. Stop the previous server before restarting.
- **Approval rejected** — Refresh status and inspect the new revision. A previous revision cannot authorize a different design.
- **Build failed** — Check `mdf doctor`, disk space, simulator availability and the stored build log. Resolve the underlying issue before retrying.
- **No visual evidence** — Provide authorized references and runtime frames. The sample reports illustrate input formats and cannot verify a new project.
