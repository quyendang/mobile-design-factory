# Release notes

## 1.1.0-dev.24 · Development preview

- The visual critic treats a borrowed paper object (receipt, ticket, ledger, stamp card, notebook rules, or serif type on warm paper with one muted accent) as a model habit, credited only when it makes the task faster to read. Native system structure no longer counts as missing identity: identity comes from the product's own content, wording and data encoding.
- When recommending a direction, the critic ranks first by how fast each task screen answers its question, then by visual finish, with identity breaking ties.
- The agent presents directions in rendered order without a "recommended" label, and gives the critic's pick last as one reviewer's opinion, with the `mdf calibration` agreement rate.
- `research-plan.json` adds a `crafted` query: search Mobbin for screens solving a similar interaction in Fi, Gentler Streak, Withings Health Mate, Alan, Tiimo, Fiverr, Meetup, Corner, Future Pro, Structured, Brainly, Apple Books, Crumbl Cookies, WhatsApp, Bevel, Apple Maps, Luma and AllTrails. It is a suggestion, not a gate.

## 1.1.0-dev.23 · Development preview

- Each reference records `domain`: `direct` (the same kind of product), `adjacent` (another kind solving the same interaction) or `outside` (an unrelated field whose objects, rituals or materials suit the product, such as tickets, menus, field notes or games).
- Outside quick mode, at least 30% of references come from adjacent or outside domains, at least one is outside, and at least one DNA mapping cites an outside reference. Quick mode only needs the labels.
- `research-plan.json` suggests two or three distant fields to search, and `coverage.json` counts references by domain. "Chia hóa đơn" and "chia bill" briefs are recognised as expense splitting.
- These rules apply to new runs only.

## 1.1.0-dev.22 · Development preview

- `mdf prefer` accepts `choice` as `a`, `b` or `none`, as the skill describes, and still accepts a reference ID. The choice is stored as the reference ID.

## 1.1.0-dev.21 · Development preview

- `mdf constraints` records what the brief allows: light and/or dark appearance, colors ruled out and other hard requirements. Directions with a palette close to a ruled-out color are rejected, and renders and the test matrix use only the allowed appearances.
- `mdf prefer` records your choices between pairs of real reference screens (at least four pairs), or a skip you chose. Each direction explains in `basis.preference` how it follows them. The critic never sees this data.
- With several rendered directions you always choose, in auto mode too. The critic only recommends. `direction.json` keeps its recommendation and `mdf calibration` reports how often it matched your choice. The skill can ask a second critic from a different model family when the host has one.
- These rules apply to new runs only. Existing runs keep their workflow.

## 1.1.0-dev.20 · Development preview

- After final approval the skill reports the spec and project rule files, then asks whether to implement the design in the project now. It writes production code only after you agree. The CLI is unchanged.

## 1.1.0-dev.19 · Development preview

- Final review approval, from the CLI or Studio, now writes the implementation spec and a marked rule block pointing to it into the project's CLAUDE.md and AGENTS.md. Existing files are updated; when neither exists, both are created. A later approval replaces the block, and nothing else in those files changes.
- `mdf finish --handoff` also works on a run that is already finished.

## 1.1.0-dev.18 · Development preview

- `mdf finish --handoff` now writes `implementation-spec.md`: the selected concept, visual direction, product identity, consistency rules, tokens, controls, journey and absolute paths to the approved lab source and screenshots, with implementation rules and a side-by-side screenshot check. `handoff.json` keeps its existing fields and adds `spec`, `source`, `screenshots` and `files`.
- The skill gains an implementation section, so production code follows the approved design: read the spec and lab source first, map each lab control to a project component and compare real screens with approved captures before reporting a match.

## 1.1.0-dev.17 · Development preview

- Explore multiple SwiftUI and Jetpack Compose directions, check product identity across screens and review native runtime captures.
- Review one direction at a time with `--individual-review`. Use `--selection-review` to assess visual appeal, support for the task and product identity separately.
- Opt into `--finalist-review` to lock the initial selection and compare two candidates on the same screens. Guided mode leaves the choice to you.
- [Browse the blind review gallery](docs/winners.md) for examples and scoring context.

## 1.0.1 · Mobbin access

- Check the active host before accepting live references in Guided, Auto and Quick.
- Ask about setup, sign-in or alternative sources when access is unavailable. Preserve the pending question across restarts.
- Require an explicit skip for the current research or at least one inspected Mobbin screen. Preserve older completed research.

## 1.0.0 · First public release

- Explore native mobile workflows with one local CLI and plugins for Codex and Claude Code.
- Start with an English walkthrough, compare three ways to choose a walk and inspect the selected flow in Review Studio.
- Generate SwiftUI or Jetpack Compose prototypes in isolated labs. Record runtime screens, inspect changes and preserve decisions across sessions.
- Use project-scoped memory, optional global preferences, local backups and redacted report exports.
- Prepare an isolated project folder for compatible Claude Desktop coding sessions.

The source and release bundle are available under the MIT license. External reference pages and third-party services retain their own terms.
