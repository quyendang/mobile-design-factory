"""Capture an MDF-built Compose lab on a dedicated disposable emulator, never a connected phone."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import struct
import xml.etree.ElementTree as ET

def main():
    p=argparse.ArgumentParser()
    p.add_argument("lab",type=Path)
    p.add_argument("--avd-home",type=Path,required=True)
    p.add_argument("--avd",required=True)
    p.add_argument("--port",type=int,default=5588)
    p.add_argument("--tap",action="append",default=[])
    args=p.parse_args()
    capture(args)


def perform(step,nodes,adb):
    """Route validated actions by Compose testTag, never by agent-supplied shell commands."""
    from .design import require
    kind=step["do"]
    def matches(tag):
        return [n for n in nodes if n.get("resource-id")==tag]
    def bounds(tag):
        found=matches(tag)
        require(len(found)==1 and found[0].get("enabled")=="true","missing, ambiguous or disabled tag "+tag)
        rect=found[0].get("bounds","")
        require(re.fullmatch(r"\[\d+,\d+\]\[\d+,\d+\]",rect),"invalid bounds")
        l,t,r,b=map(int,re.findall(r"\d+",rect))
        require(r>l and b>t,"empty bounds")
        return l,t,r,b
    def send(*args):
        adb("shell","input",*map(str,args))
    if kind=="screenshot":
        require(len(matches("screen."+step["screen"]))==1,"unexpected Compose screen "+step["screen"])
        return
    if kind=="expect":
        found=matches(step["id"])
        require(len(found)==int(step.get("exists",True)),"unexpected node count for "+step["id"])
        if "label" in step:
            require(found and step["label"] in (found[0].get("text"),found[0].get("content-desc")),"wrong label for "+step["id"])
        return
    if kind=="keyboard":
        match=re.search(rb"mInputShown=(true|false)",adb("shell","dumpsys","input_method"))
        require(match and (match[1]==b"true")==step.get("visible",True),"keyboard state not verified")
        return
    if kind=="back":
        send("keyevent","KEYCODE_BACK")
        return
    l,t,r,b=bounds(step["id"])
    x,y=(l+r)//2,(t+b)//2
    if kind in ("tap","type"):
        send("tap",x,y)
        if kind=="type":
            time.sleep(.5)
            send("text",step["text"].replace(" ","%s"))
        return
    if kind=="adjust":
        send("tap",min(r-1,l+int((r-l)*step["value"])),y)
        return
    dx,dy=x,y
    if kind=="drag":
        a,c,e,f=bounds(step["to"])
        dx,dy=(a+e)//2,(c+f)//2
    elif kind=="swipe":
        u,v={"left":(-1,0),"right":(1,0),"up":(0,-1),"down":(0,1)}[step["direction"]]
        dx,dy=x+u*(r-l)//3,y+v*(b-t)//3
        x,y=2*x-dx,2*y-dy
    else:
        require(kind=="longPress","unknown Android action")
    send("draganddrop" if kind=="drag" else "swipe",x,y,dx,dy,int(step.get("duration",.85 if kind=="longPress" else .35)*1000))


def capture(args):
    lab=args.lab.resolve()
    avds=args.avd_home.resolve()
    if not re.fullmatch("MDF-[A-Za-z0-9-]{1,48}",args.avd) or not (avds/(args.avd+".ini")).is_file():
        raise ValueError("Choose a dedicated MDF AVD")
    config=avds/(args.avd+".avd")/"config.ini"
    if (config.resolve()!=config or not config.is_file() or (avds/(args.avd+".ini")).is_symlink()
            or "path="+str(config.parent) not in (avds/(args.avd+".ini")).read_text().splitlines()):
        raise ValueError("AVD must belong to the selected MDF folder")
    if not 5554<=args.port<=5682 or args.port%2:
        raise ValueError("invalid emulator port")
    apk=lab/"build/outputs/apk/debug/MDFAndroid-debug.apk"
    source=lab/"src/main/java/MainActivity.kt"
    if not apk.is_file() or not source.is_file() or source.stat().st_mtime>apk.stat().st_mtime:
        raise ValueError("assembleDebug required")
    sdk=Path(os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT") or Path.home()/"Library/Android/sdk")
    serial="emulator-"+str(args.port)
    adbpath=str(sdk/"platform-tools/adb")
    def adb(*args,timeout=20):
        return subprocess.check_output([adbpath,"-s",serial,*args],timeout=timeout,stderr=subprocess.PIPE)
    if serial in subprocess.check_output([adbpath,"devices"]).decode():
        raise ValueError("port already in use")
    dest=lab/"captures"/str(time.time_ns())
    dest.mkdir(parents=True)
    env=dict(os.environ,ANDROID_AVD_HOME=str(avds))
    emulator=subprocess.Popen([str(sdk/"emulator/emulator"),"-avd",args.avd,"-port",str(args.port),"-no-window",
       "-no-snapshot","-no-audio","-gpu","swiftshader_indirect","-no-boot-anim","-no-metrics"],
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env)
    try:
        for _ in range(120):
            if emulator.poll() is not None:
                raise RuntimeError("emulator exited")
            time.sleep(1)
            if serial in subprocess.check_output([adbpath,"devices"]).decode():
                try:
                    if adb("shell","getprop","sys.boot_completed").strip()==b"1":
                        break
                except subprocess.CalledProcessError:
                    continue
        else:
            raise RuntimeError("emulator did not boot")
        if adb("emu","avd","name").decode().splitlines()[0].strip()!=args.avd:
            raise RuntimeError("unexpected AVD")
        adb("shell","input","keyevent","KEYCODE_WAKEUP")
        adb("shell","wm","dismiss-keyguard")
        font={"large":"1.0","extra-extra-large":"1.3","accessibility-large":"1.6"}.get(getattr(args,"font","large"),getattr(args,"font","large"))
        if font not in ("1.0","1.3","1.6"):
            raise ValueError("unsupported font scale")
        window=getattr(args,"window","default")
        size={"default":"reset","compact":"940x2020","expanded":"1760x2300"}[window]
        adb("shell","wm","size",size)
        adb("shell","settings","put","system","font_scale",font)
        adb("shell","cmd","uimode","night","yes" if getattr(args,"theme","light")=="dark" else "no")
        adb("install","-r",str(apk),timeout=90)
        adb("shell","am","start","-W","-n","local.mdf.lab/.MainActivity")
        def visible():
            time.sleep(2)
            adb("shell","uiautomator","dump","/sdcard/mdf.xml")
            tree=ET.fromstring(adb("exec-out","cat","/sdcard/mdf.xml"))
            nodes=[el for el in tree.iter() if el.get("package")=="local.mdf.lab"]
            if not nodes:
                raise RuntimeError("lab not visible")
            return nodes
        steps=getattr(args,"steps",None)
        if steps:
            from .compose import validate_steps
            from .sandbox import journey
            journey(steps,single=True)
            validate_steps(steps)
        i=0
        for step in steps or [{"label":label} for label in [*args.tap,None]]:
            if step.get("do")=="unverified":
                continue
            nodes=visible()
            if steps:
                perform(step,nodes,adb)
                if step["do"]!="screenshot":
                    continue
            label=None if steps else step["label"]
            png=adb("exec-out","screencap","-p")
            if not png.startswith(b"\x89PNG\r\n\x1a\n") or len(png)<5000:
                raise RuntimeError("invalid capture")
            (dest/f"{i}.png").write_bytes(png)
            meta=dict(framework="Jetpack Compose",device=args.avd,os=adb("shell","getprop","ro.build.version.release").decode().strip(),
                window=window,image=next((line.split("=",1)[1] for line in config.read_text().splitlines() if line.startswith("image.sysdir.1=")),"unknown"),
                method="native-runtime",at=time.time(),state=i,
                viewportPx=list(struct.unpack(">II",png[16:24])),
                locale=adb("shell","getprop","persist.sys.locale").decode().strip() or adb("shell","getprop","ro.product.locale").decode().strip(),
                fontScale=adb("shell","settings","get","system","font_scale").decode().strip(),
                theme="dark" if "yes" in adb("shell","cmd","uimode","night").decode() else "light",source=hashlib.sha256(source.read_bytes()).hexdigest(),
                build=hashlib.sha256(apk.read_bytes()).hexdigest(),sha256=hashlib.sha256(png).hexdigest(),
                texts=[n.get("text") for n in nodes if n.get("text")])
            if meta["fontScale"]!=font or meta["theme"]!=getattr(args,"theme","light") or (size!="reset" and "x".join(map(str,meta["viewportPx"]))!=size):
                raise RuntimeError("emulator configuration not applied")
            (dest/f"{i}.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2))
            if getattr(args,"verbose",True):
                print(dest,i,meta["texts"],flush=True)
            i+=1
            if label:
                matches=[el for el in nodes if el.get("text")==label and el.get("enabled")=="true"]
                if len(matches)!=1:
                    raise ValueError("missing or ambiguous button")
                target=matches[0]
                x,y,r,b=map(int,re.findall(r"\d+",target.get("bounds")))
                adb("shell","input","tap",str((x+r)//2),str((y+b)//2))
        if getattr(args,"verifySchedule",False):
            adb("shell","input","keyevent","KEYCODE_BACK")
            labels=[el.get("text") for el in visible() if el.get("text")]
            if not ("1 việc cần xử lý" in labels and "Ngày mai" in labels and
                    args.tap[0] in labels and labels.index("Ngày mai")<labels.index(args.tap[0])):
                raise RuntimeError("rescheduled task did not move to tomorrow")
            (dest/"return.png").write_bytes(adb("exec-out","screencap","-p"))
            (dest/"return.json").write_text(json.dumps(labels,ensure_ascii=False))
        return dest
    finally:
        emulator.terminate()
        try:
            emulator.wait(timeout=20)
        except subprocess.TimeoutExpired:
            emulator.kill()
            emulator.wait()

if __name__=="__main__":
    main()


def render(home,state,args):
    from .storage import get,put
    from .design import require
    from datetime import datetime, timezone
    require(state["phase"]=="render" and args.avd_home and args.avd,
            "Supply --avd-home and --avd")
    from .android_build import assemble
    prefix=f'v{state["version"]}-'
    plan=get(home,state,prefix+"test-path.json")
    flow=next(c for c in get(home,state,"concepts.json") if c["id"]==state["selected"])
    graph={n["id"]:n for n in flow["screens"]}
    creative=plan.get("journey")=="creative"
    args.steps=get(home,state,prefix+"journey.json")["steps"] if creative else None
    route=plan["screens"] if creative else [flow["screens"][0]["id"],*plan["screens"]]
    args.tap=[] if creative else [graph[key]["actions"][idx]["label"] for key,idx in zip(route,plan["path"])]
    args.verbose=False
    args.verifySchedule=not creative and get(home,state,prefix+"mapping.json")["components"].get("category")=="schedule"
    try:
        args.lab=assemble(home,state,prefix,getattr(args,"apk_sha256",None),getattr(args,"gradle_workflow",None))
        dest=capture(args)
        for i,key in enumerate(route):
            meta=json.loads((dest/f"{i}.json").read_text())
            if creative:
                meta.update(journeySha=state["artifacts"][prefix+"journey.json"]["sha256"],
                            stepsPassed=sum(x["do"]!="unverified" for x in args.steps))
            else:
                require(graph[key]["title"] in meta["texts"],"unexpected Android screen")
            filename=prefix+(f"step{i}-" if i else "")
            meta.update(project=state["projectId"],run=state["runId"],concept=state["selected"],screen=key,
                        uiState=key,variant=prefix,flow="passed",step=i,designRevision=state["designRevision"],
                        capturedAt=datetime.fromtimestamp(meta["at"],tz=timezone.utc).isoformat())
            put(home,state,filename+"screen.png",(dest/f"{i}.png").read_bytes())
            put(home,state,filename+"capture.json",meta)
        if args.verifySchedule:
            put(home,state,prefix+"return.png",(dest/"return.png").read_bytes())
            put(home,state,prefix+"return.json",json.loads((dest/"return.json").read_text()))
        state.update(phase="critique",status="pending",blockers=[])
    except (subprocess.SubprocessError,OSError,RuntimeError,ET.ParseError,ValueError,KeyError,TypeError) as exc:
        state.update(status="failed",blockers=[str(exc)])
