import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
from datetime import datetime, timezone
from . import system, research
from importlib.resources import files
from .design import require
from .storage import put,get,folder,stamp,uid

LAB=files("mdf").joinpath("labs")
DEFAULT=system.DEFAULT


def color(value):
    require(re.fullmatch("#[0-9a-fA-F]{6}",value),"invalid sRGB color")
    return "Color("+", ".join(f"{k}: {int(value[i:i+2],16)/255:.5f}" for k,i in zip(["red","green","blue"],[1,3,5]))+")"


def prototype(home,s,changes,steps=None):
    require(s["phase"]=="prototype","select a concept before generating")
    target=s["options"]["framework"]
    if not target:
        require(len(s["targets"])==1,"choose one verified target with --framework")
        target={"SwiftUI":"swiftui","Jetpack Compose":"compose"}[s["targets"][0]]
    expected={"swiftui":"SwiftUI","compose":"Jetpack Compose"}[target]
    require(expected in s["targets"] or s["classification"]=="greenfield","framework mismatch")
    flow=next(c for c in get(home,s,"concepts.json") if c["id"]==s["selected"])
    v=s.get("version",0)+1
    prefix=f"v{v}-"
    fresh=s.pop("freshTokens",False)
    old=get(home,s,f"v{v-1}-tokens.json") if v>1 and not fresh else DEFAULT
    # No inherited house palette: the first build of a run needs colors chosen from the brief.
    require(v>1 and not fresh or {"light","dark"}<=changes.keys(),
            "no default palette: choose light and dark accent from the product, audience and chosen direction (--tokens)")
    changes=dict(changes)
    decisions=changes.pop("applications",[])
    tokens,system_spec=system.resolve(flow,old,changes)
    compact=json.dumps(flow,ensure_ascii=False,separators=(",",":")).encode()
    data=base64.b64encode(compact).decode()
    path=steps if steps is not None else flow["testPath"]
    graph={n["id"]:n for n in flow["screens"]}
    node=flow["screens"][0]
    expected_screens=[]
    for index in path:
        require(type(index)==int and 0<=index<len(node["actions"]),"invalid test path")
        node=graph[node["actions"][index]["to"]]
        expected_screens.append(node["id"])
    require(node["layout"]=="result","test must reach result")
    applied=research.applications(home,s,decisions,[flow["screens"][0]["id"],*expected_screens],tokens["components"])
    if target=="swiftui":
        payload={**flow,"style":tokens}
        data=base64.b64encode(json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()).decode()
        parts=["Flow","Landscape","Grove","BalanceChart","ActionGroup","Detail","Lab"]
        src="\n".join(LAB.joinpath(name+".swift").read_text() for name in parts)
        for key,pair in system_spec["primitives"]["colors"].items():
            for scheme,value in zip(("LIGHT","DARK"),pair):
                src=src.replace("MDF_"+key.upper()+"_"+scheme,color(value))
        src=src.replace("MDF_PAYLOAD",data)
        put(home,s,prefix+"system.json",system_spec)
        put(home,s,prefix+"test-path.json",dict(path=path,screens=[flow["screens"][0]["id"],*expected_screens]))
        test=LAB.joinpath("FlowTests.swift").read_text().replace("MDF_PATH",str(path)).replace("MDF_ROOT",flow["screens"][0]["id"])
        test=test.replace("MDF_TARGETS",json.dumps(expected_screens))
        titles=[tokens["components"].get(n["id"],{}).get("navigationTitle",n["title"])
                for n in [flow["screens"][0],*(graph[k] for k in expected_screens)]]
        encoded_titles=base64.b64encode(json.dumps(titles,ensure_ascii=False).encode()).decode()
        saved=tokens["components"].get(node["id"],{}).get("presentation")=="saved"
        parent=([flow["screens"][0]["id"]]+expected_screens)[-2] if saved else ""
        test=test.replace("MDF_TITLES",encoded_titles).replace("MDF_SAVED_ITEM",parent)
        put(home,s,prefix+"Lab.swift",src)
        put(home,s,prefix+"FlowTests.swift",test)
        mapping=dict(overrides=tokens["components"],navigation="NavigationStack + NavigationLink",type="Dynamic Type",minOS="18.0",comparison="List + Section",presentation="sheet(item:) + presentationDetents",chart="Swift Charts")
    else:
        src=LAB.joinpath("MainActivity.kt").read_text()
        category="schedule" if flow["id"]=="inbox" and flow["screens"][0]["id"]=="overdue" and tokens["brand"]=="Tasks" else "general"
        data=base64.b64encode(json.dumps({**flow,"category":category},ensure_ascii=False).encode()).decode()
        system_spec.update(platform="Jetpack Compose",typography=dict(heading="headlineLarge",text="bodyLarge",row="titleMedium"))
        put(home,s,prefix+"system.json",system_spec)
        for role,pair in system_spec["primitives"]["colors"].items():
            for scheme,value in zip(("LIGHT","DARK"),pair):
                src=src.replace("MDF_"+role.upper()+"_"+scheme,value[1:])
        for k,value in {"PAYLOAD":data,"RADIUS":tokens["radius"],
                        "SPACE":tokens["space"],"ROW":tokens["row"],"RESET":tokens["reset"]}.items():
            src=src.replace("MDF_"+k,str(value))
        put(home,s,prefix+"MainActivity.kt",src)
        lab=folder(home,"workspaces",s["runId"],uid())
        scaffold_android(lab,src)
        s["androidLab"]=str(lab.relative_to(home))
        put(home,s,prefix+"test-path.json",dict(path=path,screens=expected_screens))
        mapping=dict(navigation="BackHandler + rememberSaveable",type="Material 3",minSdk=26,comparison="ListItem",category=category)
    put(home,s,prefix+"tokens.json",tokens)
    put(home,s,prefix+"mapping.json",dict(framework=expected,components=mapping,applications=applied,screens=[
        {k:n[k] for k in ("id","refs","rationale","layout")} for n in flow["screens"]]))
    source=prefix+("Lab.swift" if target=="swiftui" else "MainActivity.kt")
    previous=f"v{v-1}-"+source[len(prefix):]
    changed=s["artifacts"][source]["sha256"]!=s["artifacts"].get(previous,{}).get("sha256")
    s["designRevision"]=s.get("designRevision",v-1)+int(changed)
    s.update(version=v,framework=expected,engine="structured",phase="render",status="pending",blockers=[])


def creative(home,s,data,direction=None,calibrate=None):
    """Agent-written SwiftUI or Compose in the fixed lab. Reuses render, capture, critique and Studio unchanged."""
    from . import sandbox
    from . import explore as _explore
    require(s["phase"]=="prototype" or (s["phase"]=="direction" and direction and _explore.revisable(s,direction)),
            "select a concept before generating")
    require(isinstance(data,dict) and {"files","journey","controls"}<=data.keys()<={"files","journey","controls","notes","images","applications","consistency"},
            "creative payload is {files, journey, controls}")
    targets={"swiftui":"SwiftUI","compose":"Jetpack Compose"}
    from . import platforms
    target=platforms.framework(s,direction) or s["options"]["framework"] or next((k for k,v in targets.items() if s["targets"]==[v]),None)
    require(target in targets and (targets[target] in s["targets"] or s["classification"]=="greenfield"),
            "select a compatible SwiftUI or Compose target")
    platform=targets[target]
    android=target=="compose"
    filename="MainActivity.kt" if android else "Lab.swift"
    if android:
        from . import compose
        require("images" not in data,"embedded PNG helpers are SwiftUI only")
        src=compose.check(data["files"])
    else:
        src=sandbox.check(data["files"])
        if "images" in data:
            src="import UIKit\nimport Foundation\n"+src+"\n"+sandbox.artwork(data["images"])
    strict = bool(direction and (s.get("exploration") or {}).get("reviewPolicy"))
    screens,unverified=sandbox.journey(data["journey"],single=strict or bool(calibrate))
    if android:
        compose.validate_steps(data["journey"])
    if calibrate:
        require(not direction and not s.get("exploration") and not s.get("chosenDirection") and len(screens)==1,
                "calibration uses one screen before exploration")
        require(calibrate in {r["id"] for r in get(home,s,"references.json")},"unknown calibration reference")
    if direction:
        from . import explore
        expected = explore.target(home,s,direction)
        require(set(screens)==expected if strict else set(screens)<=expected,
                "capture the declared direction screens: "+", ".join(sorted(expected)))
    elif (s.get("exploration") or {}).get("reviewPolicy"):
        require(set(s["exploration"]["screens"]) <= set(screens),"full prototype misses reviewed task screens")
    control_source=compose.control_source(src) if android else src
    controls=sandbox.controls(data["controls"],control_source,{r["id"] for r in get(home,s,"references.json")})
    concept=s["selected"]
    if direction:  # creative runs: a direction may come from another concept
        concept=next((d.get("concept",concept) for d in get(home,s,"directions.json")["directions"]
                      if d["id"]==platforms.split(direction)[0]),concept)
    flow=next(c for c in get(home,s,"concepts.json") if c["id"]==concept)
    applied=research.applications(home,s,data.get("applications",[]),screens,{c["id"] for c in controls})
    if calibrate and applied:
        rules=get(home,s,"design-dna.json")["principles"]
        require(any(calibrate in p["refs"] and p["id"] in {a["principle"] for a in applied} for p in rules),
                "calibration must cite a principle grounded in its reference")
    known={n["id"] for n in flow["screens"]}
    v=s.get("version",0)+1
    prefix=f"v{v}-"
    old=get(home,s,f"v{v-1}-tokens.json") if v>1 and f"v{v-1}-tokens.json" in s["artifacts"] else DEFAULT
    from . import consistency
    if direction or calibrate:
        require("consistency" not in data, "apply consistency only to the full prototype")
    else:
        consistency.record(home,s,prefix,data.get("consistency"),screens,controls)
    put(home,s,prefix+filename,src)
    if android:
        lab=folder(home,"workspaces",s["runId"],uid())
        scaffold_android(lab,src)
        s["androidLab"]=str(lab.relative_to(home))
    else:
        put(home,s,prefix+"FlowTests.swift",sandbox.swift_test(data["journey"]))
    put(home,s,prefix+"test-path.json",dict(path=list(range(len(screens)-1)),screens=screens,journey="creative"))
    put(home,s,prefix+"journey.json",dict(steps=data["journey"],unverified=unverified))
    put(home,s,prefix+"controls.json",controls)
    put(home,s,prefix+"tokens.json",old)
    put(home,s,prefix+"system.json",dict(platform=platform,engine="creative",**({"minSdk":26} if android else {"minOS":"18.0"}),
                                          controls=[c["id"] for c in controls]))
    put(home,s,prefix+"mapping.json",dict(framework=platform,engine="creative",applications=applied,
        components={c["id"]:c["implementation"] for c in controls},
        screens=[{k:n[k] for k in ("id","refs","rationale","layout")} for n in flow["screens"]]))
    put(home,s,prefix+"creative.json",dict(engine="creative",policy=sandbox.VERSION,notes=str(data.get("notes",""))[:4000],
        files={k:hashlib.sha256(x.encode()).hexdigest() for k,x in data["files"].items()},
        offGraph=sorted(set(screens)-known),unverified=unverified,direction=direction))
    changed=s["artifacts"][prefix+filename]["sha256"]!=s["artifacts"].get(f"v{v-1}-"+filename,{}).get("sha256")
    s["designRevision"]=s.get("designRevision",v-1)+int(changed)
    s.update(version=v,framework=platform,engine="creative",phase="render",status="pending",blockers=[])
    if calibrate:
        s["calibrating"]=calibrate
        put(home,s,prefix+"calibration.json",dict(ref=calibrate,screen=screens[0]))
    if direction:
        s["drafting"]=direction


def variant(home,s):
    """Start another native capture with the exact same generated code and flow."""
    require(s["phase"] in ("critique","audit","review","approved") and s.get("framework") in ("SwiftUI","Jetpack Compose"),
            "need an existing native capture")
    v=s["version"]
    before=f"v{v}-"
    capture=get(home,s,before+"capture.json")
    fileset=("Lab.swift","FlowTests.swift") if s["framework"]=="SwiftUI" else ("MainActivity.kt",)
    require(capture["flow"]=="passed" and capture["source"]==s["artifacts"][before+fileset[0]]["sha256"],
            "unverified source")
    extra=[x for x in ("journey.json","controls.json","creative.json","consistency.json") if before+x in s["artifacts"]]
    for suffix in (*fileset,"tokens.json","mapping.json","system.json","test-path.json",*extra):
        put(home,s,f"v{v+1}-"+suffix,get(home,s,before+suffix))
    s.update(version=v+1,phase="render",status="pending",blockers=[])
    s.pop("score",None)


def read_shots(base,manifest,route,device):
    entries=[item for group in manifest for item in group["attachments"]]
    shots=[]
    for position,screen in enumerate(route):
        pattern=r"MDFShot-"+str(position)+"-"+re.escape(screen)+r"(?:[_. ].*)?"
        matches=[item for item in entries if re.fullmatch(pattern,item["suggestedHumanReadableName"])]
        require(len(matches)==1,"expected one screenshot for "+screen)
        item=matches[0]
        require(item["deviceId"]==device and not item["isAssociatedWithFailure"],"capture from another device or failed test")
        path=base/item["exportedFileName"]
        require(path.parent==base and not path.is_symlink(),"invalid attachment path")
        png=path.read_bytes()
        require(png.startswith(b"\x89PNG\r\n\x1a\n") and png[12:16]==b"IHDR" and len(png)>12000
                and min(struct.unpack(">II",png[16:24]))>300 and png[-8:-4]==b"IEND","invalid capture")
        shots.append((screen,png,item))
    return shots


def release(device):
    """Shut down and delete one dedicated MDF simulator. Returns False if it is still there."""
    for op in ("shutdown","delete"):
        try:
            subprocess.run(["/usr/bin/xcrun","simctl",op,device],capture_output=True,timeout=60,stdin=subprocess.DEVNULL)
        except (OSError,subprocess.TimeoutExpired):
            return False
    return device not in mdf_simulators("")


def mdf_simulators(run):
    """UDIDs of simulators MDF created for this run (all MDF simulators when run is empty)."""
    try:
        out=subprocess.run(["/usr/bin/xcrun","simctl","list","devices","--json"],capture_output=True,timeout=60,
                           stdin=subprocess.DEVNULL).stdout
        devices=json.loads(out or b"{}").get("devices",{})
    except (OSError,subprocess.TimeoutExpired,ValueError):
        return []
    prefix="MDF-"+run[:12]+"-" if run else "MDF-"
    return [d["udid"] for group in devices.values() for d in group
            if d.get("name","").startswith(prefix) and re.fullmatch("[A-F0-9-]{36}",d.get("udid",""))]


def cleanup(run):
    """Remove every simulator left by a run, including ones from a render that was interrupted."""
    require(re.fullmatch("[A-Za-z0-9-]{12,}",run or ""),"invalid run")
    return [d for d in mdf_simulators(run) if release(d)]


def render(home,s,args):
    require(s["phase"]=="render" and s["framework"]=="SwiftUI","generate a SwiftUI lab first")
    require(f'v{s["version"]}-test-path.json' in s["artifacts"],"regenerate legacy lab with rerun prototype")
    require(shutil.disk_usage(home).free>3*1024**3,"insufficient free space")
    prefix=f'v{s["version"]}-'
    run=s["runId"]
    lab=folder(home,"workspaces",run,uid())
    log=[]
    def call(*argv,timeout=150):
        result=subprocess.run(argv,cwd=lab,capture_output=True,timeout=timeout,stdin=subprocess.DEVNULL,
            env={k:v for k,v in os.environ.items() if k in {"PATH","HOME","TMPDIR","USER","DEVELOPER_DIR","LANG","LOGNAME"}})
        out=result.stdout.decode(errors="replace")
        log.append(Path(argv[0]).name+" "+str(result.returncode)+"\n"+(out+result.stderr.decode(errors="replace"))[-2500:])
        if result.returncode:
            raise ValueError(Path(argv[0]).name+" failed. Inspect the build log.")
        return out.strip()
    def sim(*values):
        return call("/usr/bin/xcrun","simctl",*values)
    model=args.device or ("iPhone-Duo" if args.os=="27.1" else "iPhone-16-Pro")
    name="MDF-"+run[:12]+"-"+model
    device=None
    try:
        for key in ("Lab.swift","FlowTests.swift"):
            content=get(home,s,prefix+key)
            if key=="FlowTests.swift":
                content=content.replace(b"MDF_LANGUAGE",args.locale.split("_")[0].encode()).replace(b"MDF_LOCALE",args.locale.encode())
            (lab/key).write_bytes(content)
        for locale in ("vi","en"):
            localized=lab/"Resources"/(locale+".lproj")
            localized.mkdir(parents=True)
            (localized/"Localizable.strings").write_text("/* System navigation language */\n")
        (lab/"project.yml").write_text(LAB.joinpath("project.yml").read_text())
        call("xcodegen","generate")
        devices=json.loads(sim("list","devices","available","--json"))["devices"]
        runtime="com.apple.CoreSimulator.SimRuntime.iOS-"+args.os.replace(".","-")
        require(runtime in devices,"missing simulator runtime")
        runtimes=json.loads(sim("list","runtimes","--json"))["runtimes"]
        runtime_info=next((r for r in runtimes if r["identifier"]==runtime),{})
        supported={device["identifier"].split(".")[-1] for device in runtime_info.get("supportedDeviceTypes",[])}
        require(model in supported,"device "+model+" unsupported on iOS "+args.os)
        existing=next((d for d in devices[runtime] if d["name"]==name),None)
        if existing:
            require(existing["deviceTypeIdentifier"].endswith("."+model),"device differs from lab")
            device=existing["udid"]
        else:
            device=sim("create",name,"com.apple.CoreSimulator.SimDeviceType."+model,runtime)
        require(re.fullmatch("[A-F0-9-]{36}",device),"invalid simulator ID")
        build=["/usr/bin/xcodebuild","-project","MDFLab.xcodeproj","-scheme","MDFLab","-derivedDataPath",
               str(lab/"Derived"),"-destination","platform=iOS Simulator,id="+device,
               "-parallel-testing-enabled","NO","-quiet"]
        call(*build,"build-for-testing",timeout=300)
        sim("bootstatus",device,"-b")
        sim("ui",device,"appearance",args.theme)
        sim("ui",device,"content_size",args.font)
        app=lab/"Derived/Build/Products/Debug-iphonesimulator/MDFLab.app"
        build_hash=hashlib.sha256((app/"MDFLab").read_bytes()).hexdigest()
        call(*build,"test-without-building",timeout=240)
        test_result=next((lab/"Derived/Logs/Test").glob("*.xcresult"),None)
        require(test_result,"missing xcresult")
        summary=json.loads(call("/usr/bin/xcrun","xcresulttool","get","test-results","summary","--path",str(test_result)))
        require(summary["passedTests"]>=1 and summary["failedTests"]==0 and summary["result"]=="Passed","no successful UI test")
        attachments=lab/"attachments"
        call("/usr/bin/xcrun","xcresulttool","export","attachments","--path",str(test_result),"--output-path",str(attachments))
        route=get(home,s,prefix+"test-path.json")["screens"]
        manifest=json.loads((attachments/"manifest.json").read_text())
        shots=read_shots(attachments,manifest,route,device)
        for index,(screen,png,attachment) in enumerate(shots):
            filename=prefix+(f"step{index}-" if index else "")
            put(home,s,filename+"screen.png",png)
            meta=dict(project=s["projectId"],run=run,concept=s["selected"],screen=screen,
                      step=index,variant=prefix,designRevision=s.get("designRevision",s["version"]),
                      framework=s["framework"],device=model,os=args.os,
                      viewportPx=list(struct.unpack(">II",png[16:24])),theme=args.theme,
                      locale=args.locale,fontScale=args.font,uiState=screen,
                      capturedAt=datetime.fromtimestamp(attachment["timestamp"],tz=timezone.utc).isoformat(),
                      build=build_hash,source=s["artifacts"][prefix+"Lab.swift"]["sha256"],
                      sha256=s["artifacts"][filename+"screen.png"]["sha256"],method="native-runtime",
                      flow="passed",passedTests=summary["passedTests"],captureMethod="XCUIScreen",
                      testSource=hashlib.sha256((lab/"FlowTests.swift").read_bytes()).hexdigest())
            put(home,s,filename+"capture.json",meta)
        s.update(phase="critique",status="pending",blockers=[])
    except (OSError,subprocess.TimeoutExpired,ValueError,KeyError,TypeError) as exc:
        s.update(status="failed",blockers=[str(exc)])
    finally:
        if device and re.fullmatch("[A-F0-9-]{36}",device) and not release(device):
            log.append("Check dedicated simulator removal")
        put(home,s,prefix+"build.log","\n".join(log).replace(str(Path.home()),"~"))


def scaffold_android(lab,source):
    main=lab/"src/main"
    (main/"java").mkdir(parents=True)
    for f in ("build.gradle.kts","settings.gradle.kts"):
        (lab/f).write_text(LAB.joinpath(f).read_text())
    sdk=Path(os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT") or Path.home()/"Library/Android/sdk")
    if sdk.is_dir() and "\n" not in str(sdk):
        (lab/"local.properties").write_text("sdk.dir="+str(sdk)+"\n")
    (lab/"gradle.properties").write_text("android.useAndroidX=true\norg.gradle.jvmargs=-Xmx2048m\n")
    (main/"AndroidManifest.xml").write_text(LAB.joinpath("AndroidManifest.xml").read_text())
    (main/"java/MainActivity.kt").write_text(source)
