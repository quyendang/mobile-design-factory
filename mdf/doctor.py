import os
import platform
import shutil
import sqlite3
import subprocess
from pathlib import Path


def probe(*args):
    try:
        p=subprocess.run(args,capture_output=True,text=True,timeout=12,stdin=subprocess.DEVNULL)
        output=(p.stdout or p.stderr).strip()
        if p.returncode:
            return "permission_denied" if any(s in output.lower() for s in
                ("permission","not permitted","connection invalid","refused","sandbox")) else "failed"
        return output[:500]
    except FileNotFoundError:
        return "missing"
    except PermissionError:
        return "permission_denied"
    except subprocess.TimeoutExpired:
        return "timeout"


def report(root,active=False):
    sdk=Path(os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT") or Path.home()/"Library/Android/sdk")
    tools={t:shutil.which(t) for t in ("claude","codex","xcodebuild","xcrun","xcodegen","java","gradle","node","adb","emulator","sdkmanager")}
    for key,rel in {"adb":"platform-tools/adb","emulator":"emulator/emulator","sdkmanager":"cmdline-tools/latest/bin/sdkmanager"}.items():
        if not tools[key] and (sdk/rel).is_file():
            tools[key]=str(sdk/rel)
    db=sqlite3.connect(":memory:")
    try:
        db.execute("CREATE VIRTUAL TABLE tmp USING fts5(body)")
        fts=True
    except sqlite3.Error:
        fts=False
    db.close()
    data=dict(schemaVersion=1,system=platform.system(),arch=platform.machine(),python=platform.python_version(),
              freeGiB=round(shutil.disk_usage(root).free/2**30,1),sqlite=sqlite3.sqlite_version,fts5=fts,
              tools=tools,androidSDK=str(sdk) if sdk.is_dir() else None,wrapper=(root/"gradlew").is_file(),
              androidPlatforms=sorted(p.name for p in (sdk/"platforms").glob("android-*")),
              providers={"mobbin":"host_required","local":"available","browser":"host_required","official":"host_required"},
              runtime="unverified",advice=[])
    from .android_build import toolchain
    try:
        data["androidLab"]=toolchain()[3]
    except (ValueError,OSError) as exc:
        data["androidLab"]={"blocked":str(exc)}
    if not fts:
        data["advice"].append("Use Python with SQLite FTS5")
    if not tools["xcodegen"]:
        data["advice"].append("SwiftUI lab generation requires XcodeGen")
    if not tools["xcodebuild"] or platform.system()!="Darwin":
        data["advice"].append("iOS needs macOS with Xcode")
    if not tools["java"] or not tools["emulator"] or not data["androidPlatforms"]:
        data["advice"].append("Check JDK and ANDROID_HOME for Android")
    if active:
        checks={k:probe(tools[k],*args) for k,args in
                {"xcodebuild":["-version"],"codex":["--version"],"claude":["--version"],"java":["-version"],
                 "node":["--version"],"emulator":["-list-avds"],"adb":["version"]}.items() if tools[k]}
        if tools["xcrun"]:
            checks["simulator"]=probe("xcrun","simctl","list","runtimes")
        data["checks"]=checks
        for key,value in checks.items():
            if value in ("failed","permission_denied","timeout","missing",""):
                data["advice"].append(f"Verify {key} in a permitted terminal before rendering")
    return data
