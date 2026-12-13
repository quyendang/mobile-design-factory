"""Assemble a release. Keep tested executables unchanged for documentation updates."""
import argparse
import hashlib
from pathlib import Path
import tempfile
import shutil
from desktop import prepare
import zipfile
from package import ROOT,VERSION,package

out=ROOT/"dist"
parser=argparse.ArgumentParser()
parser.add_argument("--keep-tested",action="store_true",help="Use existing CLI and plugins only if they match a clean build")
def contents(path):
    with zipfile.ZipFile(path) as z:
        if len(z.namelist())!=len(set(z.namelist())):
            raise ValueError("Duplicate archive entry")
        return {n:z.read(n) for n in z.namelist() if not n.endswith("/")}
if parser.parse_args().keep_tested:
    with tempfile.TemporaryDirectory() as tmp:
        clean=Path(tmp)
        package(clean)
        for item in ["mdf","codex.zip","claude.zip"]:
            if contents(clean/item)!=contents(out/item):
                raise ValueError("Build changed since validation: "+item)
else:
    package(out)
for host in ["codex","claude"]:
    catalog=out/host
    expected=contents(out/(host+".zip"))
    actual={p.relative_to(catalog).as_posix():p.read_bytes() for p in catalog.rglob("*") if p.is_file() and not p.is_symlink()}
    if actual!=expected:
        raise ValueError("Host catalog does not match plugin zip: "+host)
archive=out/f"MDF-{VERSION}.zip"
with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
    for name in [".gitignore","README.md","LICENSE","CHANGELOG.md","bin","mdf","docs","examples","roles",
                 "scripts","skills","tests","dist/mdf","dist/claude","dist/codex","dist/codex.zip","dist/claude.zip"]:
        entry=ROOT/name
        for path in sorted(entry.rglob("*")) if entry.is_dir() else [entry]:
            rel=path.relative_to(ROOT)
            if path.is_symlink() or not path.is_file() or set(rel.parts)&{"__pycache__","xcuserdata",".DS_Store","build",".gradle"}:
                continue
            if path.suffix in (".pyc",".xcuserstate",".p12",".env",".keystore") or path.name=="local.properties":
                continue
            z.write(path,"MDF/"+rel.as_posix())
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
with tempfile.TemporaryDirectory() as temp:
    starter=Path(temp)/f"MDF-Desktop-{VERSION}"
    prepare(starter)
    desktop=Path(shutil.make_archive(str(out/starter.name),"zip",temp,starter.name))
with zipfile.ZipFile(desktop) as z:
    assert z.testzip() is None
(out/"SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in [archive,desktop,out/"mdf",out/"claude.zip",out/"codex.zip"]))
print(archive)
