"""Trusted offline Android lab. Never execute Gradle files from a scanned project."""
from pathlib import Path
import hashlib
import os
import re
import subprocess
import sys
import json
from .storage import folder,uid,get,put
from .design import require
from .native import scaffold_android

def toolchain():
    sdk=Path(os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT") or Path.home()/"Library/Android/sdk")
    candidates=[Path("/Applications/Android Studio.app/Contents/jbr/Contents/Home")]
    if os.getenv("JAVA_HOME"):
        candidates.append(Path(os.environ["JAVA_HOME"]))
    java=None
    version=None
    for path in candidates:
        if not (path/"bin/java").is_file() or not (path/"release").is_file():
            continue
        m=re.search(r'JAVA_VERSION="(\d+)[."]',(path/"release").read_text())
        if m and 17<=int(m[1])<=25:
            java,version=path,int(m[1])
            break
    base=Path(os.getenv("GRADLE_USER_HOME") or Path.home()/".gradle")
    gradle=next((p for p in sorted(base.glob("wrapper/dists/gradle-9.7.0-*/*/gradle-9.7.0/bin/gradle")) if os.access(p,os.X_OK)),None)
    require(java and gradle and (sdk/"platforms/android-37.1/android.jar").is_file(),
            "need local JDK 17–25, Gradle 9.7.0 and Android platform 37.1")
    return sdk,java,gradle,dict(jdk=version,gradle="9.7.0",agp="9.5.3",kotlin="2.5.0",compileSdk="37.1")

def build_command(gradle,workflow):
    command=[gradle,"--offline","--no-daemon","--no-scan","--console=plain","assembleDebug"]
    if workflow is None:
        return command
    runner=Path.home()/".agents/skills/gradle-run/scripts/gradle_run.py"
    require(re.fullmatch("[a-f0-9]{32}",workflow) and runner.is_file(),"invalid gradle-run workflow or missing skill")
    return [sys.executable,runner,"run","--workflow",workflow,"--scope","targeted",
            "--question","MDF tự build được APK sau khi sửa giao diện không?","--",*command]


def assemble(home,state,prefix,prebuilt,workflow=None):
    sdk,java,gradle,versions=toolchain()
    source=get(home,state,prefix+"MainActivity.kt")
    lab=home/state["androidLab"]
    require(lab.resolve()==lab and lab.parent==home/"workspaces"/state["runId"],"invalid lab path")
    if not prebuilt:
        lab=folder(home,"workspaces",state["runId"],uid())
        scaffold_android(lab,source.decode())
        state["androidLab"]=str(lab.relative_to(home))
        env=dict(os.environ,JAVA_HOME=str(java),ANDROID_HOME=str(sdk),ANDROID_SDK_ROOT=str(sdk))
        command=build_command(gradle,workflow)
        result=subprocess.run(command,cwd=lab,env=env,capture_output=True,timeout=300)
        if workflow is not None:
            try:
                summary=json.loads(result.stdout)
            except ValueError:
                raise RuntimeError("no gradle-run summary, verify workflow") from None
            if not isinstance(summary,dict) or summary.get("exit_status")!=0:
                raise RuntimeError("gradle-run failed, check the workflow diagnostics")
            versions["managedBuild"]={key:summary.get(key) for key in ("exit_status","elapsed_seconds","failed_tasks")}
        if result.returncode:
            put(home,state,prefix+"build.log","Offline assembleDebug failed, exit "+str(result.returncode))
            raise RuntimeError("offline assembleDebug failed, check cached dependencies")
    apk=lab/"build/outputs/apk/debug/MDFAndroid-debug.apk"
    src=lab/"src/main/java/MainActivity.kt"
    require(src.resolve()==src and src.read_bytes()==source and apk.resolve()==apk and apk.is_file()
            and apk.stat().st_mtime>=src.stat().st_mtime,"missing, changed or stale Android build")
    digest=hashlib.sha256(apk.read_bytes()).hexdigest()
    if prebuilt:
        require(re.fullmatch("[a-f0-9]{64}",prebuilt) and digest==prebuilt,"wrong prebuilt SHA-256")
    put(home,state,prefix+"build.log",dict(**versions,method="external" if prebuilt else "offline assembleDebug",
                                          source=hashlib.sha256(source).hexdigest(),apk=digest))
    return lab
