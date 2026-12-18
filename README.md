![Mobile Design Factory — native prototypes with SwiftUI and Jetpack Compose](docs/images/cover.png)

# Mobile Design Factory · 1.1.0-dev.27

**Explore several ways to solve a mobile UX problem, then run the strongest idea as a native app.** MDF connects Codex or Claude Code to a local CLI, an interactive review workspace and isolated SwiftUI and Jetpack Compose labs.

[Stable release 1.0.1](https://github.com/quyendang/mobile-design-factory/releases/tag/v1.0.1) · [User guide](docs/guide.md) · [Claude Desktop](docs/claude-desktop.md) · [Tiếng Việt](docs/vi.md) · [MIT license](LICENSE)

## Blind review winners

| **Khung phim** · S10.13 L · 8.75/10 | **Nhìn Chim** · S10.12 C · 9.00/10 | **Một Ly** · S10.11 X · 9.50/10 |
| --- | --- | --- |
| ![Khung phim](docs/images/winners/cinema.jpg) | ![Nhìn Chim](docs/images/winners/birds.jpg) | ![Một Ly](docs/images/winners/tea.jpg) |

Each pair shows two iOS screens from one concept. One reviewer scored each screen out of 10 before the labels were revealed. The mean excludes identity scores. These examples came from different rounds and versions.

[Explore 16 winning concepts, including ties](docs/winners.md) · [See what changed in dev.23](CHANGELOG.md)

In the cinema round, the reviewer preferred **Khung phim** for showtimes. All three seat maps tied. The shortlist had already dropped Khung phim, so the extra review could not recover it. The optional `--finalist-review` flow records the first and last decisions against the same screenshots. You can inspect both in Review Studio.

## A sample brief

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

For **1.1.0-dev.27**, build from this checkout with `python3 scripts/package.py`. The stable release linked above contains 1.0.1. Make sure each selected host CLI is on your PATH. For a first installation, run the following.

```sh
python3 scripts/install.py install --host codex
# Or use --host claude, --host both, or --host cli
export PATH="$HOME/.local/bin:$PATH"
mdf --version
mdf doctor
```

To upgrade an existing installation, use `python3 scripts/install.py update --host both` after packaging. Select just the host you installed if you use only one. Restart the host and start a fresh session. Ask Codex to use **mdf:mdf-design** or invoke **/mdf:design** in Claude Code.

For Claude Desktop, run `python3 scripts/desktop.py` and open **MDF-Desktop-1.1.0-dev.27** in a local Code session. Use **/mdf-design**. [Desktop setup](docs/claude-desktop.md)

The host supplies reasoning and vision. MDF has no separate AI key. Host plans, research services and their usage limits still apply.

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
