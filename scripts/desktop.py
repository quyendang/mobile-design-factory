"""Prepare a self-contained Claude Desktop local project. No profile installation."""
from pathlib import Path
import shutil
import tempfile
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mdf import VERSION

def prepare(destination):
    if destination.exists():
        raise FileExistsError("Choose a fresh folder to preserve any existing lab data.")
    skill=ROOT/"dist/claude/plugins/mdf/skills/design"
    source=(skill/"SKILL.md").read_text()
    if "name: design\n" not in source or not (ROOT/"dist/mdf").is_file():
        raise ValueError("Run scripts/package.py first.")
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage=Path(temp)/"project"
        target=stage/".claude/skills/mdf-design"
        shutil.copytree(skill,target,ignore=shutil.ignore_patterns(".DS_Store","__pycache__"))
        source=source.replace("name: design\n","name: mdf-design\n",1)
        source=source.replace("Use the local MDF CLI in the target directory.", """This is the local desktop starter for MDF. Work from the folder containing ./mdf. Use ./mdf for all mdf commands, never a globally installed copy. The launcher defaults to the included Trails sample. For Tasks use --project samples/Tasks on every command. For other projects only use a directory the user has selected and explicitly authorized, passing its path via --project. Do not analyze the starter folder itself. Keep project data private. The bundled demo uses an isolated MDF_HOME and does not include prior personal projects or decisions.""",1)
        (target/"SKILL.md").write_text(source)
        (stage/"bin").mkdir()
        shutil.copy2(ROOT/"dist/mdf",stage/"bin/mdf")
        for sample in ("Trails","Tasks"):
            shutil.copytree(ROOT/"examples"/sample,stage/"samples"/sample,
                    ignore=shutil.ignore_patterns(".DS_Store",".git",".gradle","build","xcuserdata","*.xcuserstate","local.properties",".idea",".kotlin"))
        launcher=stage/"mdf"
        launcher.write_text("""#!/bin/sh
set -eu
base=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
export MDF_HOME="$base/.mdf-data"
cd "$base"
case "${1:-}" in
  ''|--version|--help|-h) exec "$base/bin/mdf" "$@" ;;
esac
for arg in "$@"; do
  case "$arg" in
    --project|--project=*) exec "$base/bin/mdf" "$@" ;;
  esac
done
exec "$base/bin/mdf" "$@" --project "$base/samples/Trails"
""")
        launcher.chmod(0o755)
        shutil.copy2(ROOT/"docs/claude-desktop.md",stage/"README.md")
        shutil.copy2(ROOT/"LICENSE",stage/"LICENSE")
        (stage/".gitignore").write_text(".mdf-data/\n")
        stage.rename(destination)

if __name__=="__main__":
    dest=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT/("MDF-Desktop-"+VERSION)
    prepare(dest)
    print(dest)
