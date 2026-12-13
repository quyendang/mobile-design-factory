# MDF in Claude Desktop

Use a local coding session that can open a folder, read project skills and run shell commands on your Mac. Python 3.12+ with SQLite FTS5 is required. A chat session without local tools cannot launch MDF.

## Prepare the folder

For the shortest path, extract [the desktop starter](https://github.com/quyendang/mobile-design-factory/releases/download/v1.0.1/MDF-Desktop-1.0.1.zip) and skip to **Open the starter**. From the source checkout or the extracted MDF release, run the following.

```sh
python3 scripts/package.py
python3 scripts/desktop.py
```

This creates a versioned folder such as `MDF-Desktop-1.0.1/` with a launcher, CLI, project skill, Trails and Tasks. It refuses to replace an existing folder. You can pass a fresh destination to `scripts/desktop.py`.

## Open the starter

Select the generated folder as your local working directory. Start a new coding session and try this prompt.

> Use the project skill mdf-design. Check ./mdf --version, then analyze the bundled Trails project in Guided mode. Give me the brief and your research plan in English. Wait for my decision before continuing.

The launcher defaults to Trails. To try Android, ask the host to include `--project samples/Tasks` on every command. To diagnose skill discovery, run the following in the starter folder.

```sh
./mdf --version
./mdf doctor
./mdf analyze --project samples/Tasks --mode guided --brief "Reschedule an overdue task"
./mdf next --project samples/Tasks --json
```

The starter stores its data in `.mdf-data/` in this folder. Do not share a used starter folder with anyone. Generate a clean one instead. Use an absolute path with `--project` only for a project you have authorized.

Desktop versions and workspace permissions vary. If your session cannot discover the skill, ask it to read `.claude/skills/mdf-design/SKILL.md` explicitly. If it has no shell access, use Claude Code locally. The starter does not install global plugins or change your shell configuration.
