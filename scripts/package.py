"""Build two local catalogs and the shared executable without changing a host."""
import json
from pathlib import Path
import shutil
import tempfile
import zipapp
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mdf import VERSION


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2)+"\n")


def package(out):
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as temp:
        shutil.copytree(ROOT/"mdf",Path(temp)/"mdf",ignore=shutil.ignore_patterns("__pycache__","*.pyc",".DS_Store"))
        zipapp.create_archive(temp,out/"mdf",interpreter="/usr/bin/env python3",main="mdf.cli:main",compressed=True)
    for host,skill in [("claude","design"),("codex","mdf-design")]:
        catalog=out/host
        plugin=catalog/"plugins/mdf"
        target=plugin/"skills"/skill
        shutil.copytree(ROOT/"skills/mdf-design",target,dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns(".DS_Store","__pycache__","*.pyc"))
        (plugin/"assets").mkdir(exist_ok=True)
        shutil.copy(ROOT/"scripts/mdf-icon.svg",plugin/"assets/icon.svg")
        for filename,source in {"art-trails":"examples/route-study/art.json","art-ledger":"examples/ledger-study/art.json","evidence":"examples/route-study/evidence.json","concepts":"examples/route-study/concepts.json","critique":"examples/route-study/Trails-critique.json","audit":"examples/route-study/Trails-audit.json"}.items():
            shutil.copy(ROOT/source,target/"references"/(filename+".json"))
        desc="Native SwiftUI and Android Kotlin design workflows with Mobile Design Factory."
        meta=dict(name="mdf",description=desc,version=VERSION,author={"name":"Mobile Design Factory"})
        shutil.copy(ROOT/"LICENSE",plugin/"LICENSE")
        (plugin/"README.md").write_text("""# Mobile Design Factory

Use the shared MDF command line tool with Python 3.12 or newer. Install the CLI before opening a new host session. Request MDF for an iOS SwiftUI or Android Compose project. Start in guided mode and verify the product summary before proceeding. The tool writes design data to MDF_HOME, separately from your source tree. Native rendering needs the relevant SDK and permission to use a dedicated simulator or emulator. Verify Mobbin in the active host before research. Wait for explicit user consent to skip it and use other sources. No direct API calls.
""")
        listing=dict(name="mdf-local")
        if host=="claude":
            (plugin/"agents").mkdir(exist_ok=True)
            shutil.copy(ROOT/"roles/visual-critic.md",plugin/"agents")
            skillfile=target/"SKILL.md"
            skillfile.write_text(skillfile.read_text().replace("name: mdf-design","name: design",1))
            write(plugin/".claude-plugin/plugin.json",meta)
            write(catalog/".claude-plugin/marketplace.json",dict(**listing,owner={"name":"MDF"},description=desc,
                  plugins=[{"name":"mdf","source":"./plugins/mdf"}]))
        else:
            meta["$schema"]="https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
            write(plugin/"plugin.json",meta)
            write(catalog/".agents/plugins/marketplace.json",dict(**listing,
                interface={"displayName":"Mobile Design Factory"},
                plugins=[dict(name="mdf",source=dict(source="local",path="./plugins/mdf"),
                              policy=dict(installation="AVAILABLE",authentication="ON_INSTALL"),category="Productivity")]))
        shutil.make_archive(str(out/host),"zip",catalog)


if __name__=="__main__":
    package(ROOT/"dist")
