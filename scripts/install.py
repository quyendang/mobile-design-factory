"""Explicit local installation. Never touches data or shell configuration."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument("action",choices=["install","update","uninstall"])
p.add_argument("--host",choices=["claude","codex","both","cli"],default="cli")
p.add_argument("--prefix",type=Path,default=Path.home()/".local")
a=p.parse_args()
if sys.version_info<(3,12):
    sys.exit("Python 3.12+ required")
prefix=a.prefix.expanduser().resolve()
root=prefix/"share/mobile-design-factory"
exe=prefix/"bin/mdf"
dest=root/"current"
hosts=["claude","codex"] if a.host=="both" else ([] if a.host=="cli" else [a.host])
if (exe.exists() or exe.is_symlink()) and (not exe.is_symlink() or exe.readlink()!=dest/"mdf"):
    sys.exit("Refusing to overwrite unrelated executable")
if root.is_symlink() or dest.is_symlink():
    sys.exit("Unexpected installation link")
def call(*args):
    subprocess.run(args,check=True)
if a.action=="uninstall":
    for host in hosts:
        call(host,"plugin","uninstall" if host=="claude" else "remove","mdf@mdf-local")
        call(host,"plugin","marketplace","remove","mdf-local")
        (root/host).unlink(missing_ok=True)
    if not any((root/h).exists() for h in ["claude","codex"]):
        if exe.is_symlink():
            exe.unlink()
        if (root/"managed").is_file():
            for name in ["current","previous"]:
                path=root/name
                if path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path)
            (root/"managed").unlink()
    sys.exit(0)
if root.exists() and any(root.iterdir()) and not (root/"managed").is_file():
    sys.exit("Not an MDF installation")
root.mkdir(parents=True,exist_ok=True)
(root/"managed").touch()
exe.parent.mkdir(parents=True,exist_ok=True)
if a.action=="update" and not dest.exists():
    sys.exit("Install before update")
with tempfile.TemporaryDirectory(dir=root) as temp:
    staging=Path(temp)/"current"
    staging.mkdir()
    shutil.copy2(ROOT/"dist/mdf",staging/"mdf")
    for catalog in ("claude","codex"):
        shutil.copytree(ROOT/"dist"/catalog,staging/catalog)
    call(str(staging/"mdf"),"--version")
    if dest.exists():
        prev=root/"previous"
        if prev.exists():
            shutil.rmtree(prev)
        dest.rename(prev)
    try:
        staging.rename(dest)
    except OSError:
        if (root/"previous").is_dir():
            (root/"previous").rename(dest)
        raise
if not exe.is_symlink():
    exe.symlink_to(dest/"mdf")
for host in hosts:
    if not (root/host).exists():
        call(host,"plugin","marketplace","add",str(dest/host))
    elif host=="codex":
        call(host,"plugin","remove","mdf@mdf-local")
    operation="add" if host=="codex" else ("update" if (root/host).exists() else "install")
    call(host,"plugin",operation,"mdf@mdf-local")
    (root/host).touch()
print(exe)
