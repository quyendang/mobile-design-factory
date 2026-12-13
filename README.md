![Mobile Design Factory — native prototypes with SwiftUI and Jetpack Compose](docs/images/cover.png)

# Mobile Design Factory

**Explore several ways to solve a mobile UX problem, then run the strongest idea as a native app.** MDF connects Codex or Claude Code to a local CLI, an interactive review workspace and isolated SwiftUI and Jetpack Compose labs.

[Download v1.0.1](https://github.com/quyendang/mobile-design-factory/releases/tag/v1.0.1) · [User guide](docs/guide.md) · [Claude Desktop](docs/claude-desktop.md) · [Tiếng Việt](docs/vi.md) · [MIT license](LICENSE)

> Use MDF in Guided mode. Help a walker find and save a route before work in 30 minutes. Show me three different ways to choose a walk. Keep the app native, warm and minimal. Ask me before building a prototype.

For this brief, one flow starts with the time available, another opens a list of familiar routes, and a third compares elevation and duration. Try all three before deciding which one to build.

![Three interactive Trails concepts with time filters, route names and a metric comparison](docs/images/concepts.png)

## Try the sample

Use Python 3.12 or newer with SQLite FTS5. The offline walkthrough uses bundled observations and sample data. It needs no AI account, SDK or API key.

```sh
git clone https://github.com/quyendang/mobile-design-factory.git
cd mobile-design-factory
python3 scripts/package.py
python3 scripts/studies.py
open reports/Concepts.html
```

On systems without the macOS `open` command, open `reports/Concepts.html` in a browser. Select **30 min → Orchard → Save walk** in the first column. Use **Back** to explore alternatives. The board keeps notes only until the page closes.

## Install for your AI host

From the checkout after packaging, or from the extracted `MDF/` directory in [MDF-1.0.1.zip](https://github.com/quyendang/mobile-design-factory/releases/download/v1.0.1/MDF-1.0.1.zip), run one install command. The corresponding host CLI must already be on your PATH.

```sh
python3 scripts/install.py install --host codex
# Or use --host claude, --host both, or --host cli
export PATH="$HOME/.local/bin:$PATH"
mdf --version
mdf doctor
```

Open a new host session in a project you want to analyze. Ask Codex to use **mdf-design**, or invoke **/mdf:design** in Claude Code. For Claude Desktop, [download the standalone starter](https://github.com/quyendang/mobile-design-factory/releases/download/v1.0.1/MDF-Desktop-1.0.1.zip) and follow the [folder setup](docs/claude-desktop.md). The host supplies reasoning and vision. MDF has no separate AI key. Host plans, research services and their usage limits still apply.

## From a brief to a decision

| Stage | What you can inspect |
| --- | --- |
| Understand the app | Source evidence, inferred screens, navigation, constraints and unanswered questions |
| Research | Observations from authorized images, public product pages, platform guidance or optional Mobbin MCP |
| Compare | Clickable wireframes with different decision paths, benefits and tradeoffs |
| Prototype | A separate native lab with component tokens, sample data and a test route |
| Review | Runtime screenshots, source, capture metadata, critique, pinned feedback and revision history |
| Decide | Approval for a specific revision and optional project preferences for the next run |

![Review Studio displaying a real SwiftUI runtime capture from Trails](docs/images/studio.png)

### Native samples

| Trails · SwiftUI | Ledger · SwiftUI | Tasks · Jetpack Compose |
| --- | --- | --- |
| ![Walk selection with a time limit](docs/images/trails.png) | ![Ranked portfolio changes in dark mode](docs/images/ledger.png) | ![Overdue tasks on an Android emulator](docs/images/tasks.png) |
| Choose a walk and save it. | Inspect positive and negative contributions. | Reschedule an overdue task. |

These are simulator and emulator captures. Ledger and Tasks retain Vietnamese sample content. The [native setup guide](docs/guide.md#native-labs) lists the supported runtimes, SDKs and limitations.

### Mobbin access

From 1.0.1, MDF checks Mobbin MCP in the current AI host before collecting references. If setup, login or plan access is missing, choose whether to resolve it or **skip Mobbin for this research**. MDF waits for your decision in all three modes. [See the access flow](docs/guide.md#check-mobbin-before-collecting-references).

## Work locally

- MDF reads your project and builds generated code in a separate workspace. Approval records a design decision. It does not merge code into your app.
- SQLite, captures, logs and preferences live under `~/.mobile-design-factory` by default. Set `MDF_HOME` to another directory outside your source tree to isolate a workspace.
- Review Studio runs on loopback. Keep its session URL and full HTML exports private. Use `mdf export --redact` for a metrics-only summary.
- Your host can send context to its provider. Review its permissions before sharing project data. Mobbin is optional and requires an authorized connection. No restricted reference images are bundled.

[Run a full walkthrough](docs/guide.md#walk-through-trails) · [Develop and test](docs/development.md) · [Release notes](CHANGELOG.md)
