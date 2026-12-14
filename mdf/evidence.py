"""Verify every screen and configuration belonging to one design revision."""
import hashlib
import io
import struct
from .storage import get
from .system import contrast
from .design import require

CONFIG=("device","os","locale","theme","fontScale","viewportPx")


def verify_compose(home,s,p,meta,build):
    import json
    receipt=json.loads(build)
    source=s["artifacts"][p+"MainActivity.kt"]["sha256"]
    require(receipt["apk"]==meta["build"] and receipt["source"]==source,"build mismatch")
    if p+"journey.json" in s["artifacts"]:
        journey=get(home,s,p+"journey.json")
        require(meta.get("journeySha")==s["artifacts"][p+"journey.json"]["sha256"]
                and meta.get("stepsPassed")==sum(x["do"]!="unverified" for x in journey["steps"]),
                "unverified Compose journey")


def batch(home,s):
    version=s["version"]
    swift=s["framework"]=="SwiftUI"
    source="Lab.swift" if swift else "MainActivity.kt"
    latest=s["artifacts"][f"v{version}-"+source]["sha256"]
    frames={}
    for v in range(version,0,-1):
        p=f"v{v}-"
        if s["artifacts"].get(p+"consistency.json",{}).get("sha256") != s["artifacts"].get(f"v{version}-consistency.json",{}).get("sha256"):
            break
        if p+"calibration.json" in s["artifacts"]:
            break
        if s["artifacts"].get(p+source,{}).get("sha256")!=latest:
            break
        if p+"capture.json" not in s["artifacts"]:
            require(v!=version,"missing current capture")
            continue
        get(home,s,p+source)
        plan=get(home,s,p+"test-path.json")
        route=plan["screens"]
        creative=plan.get("journey")=="creative"
        if not swift and not creative:
            flow=next(c for c in get(home,s,"concepts.json") if c["id"]==s["selected"])
            route=[flow["screens"][0]["id"],*route]
        single = (swift or creative) and len(route)==1 and v in (s.get("exploration") or {}).get("rendered",{}).values()
        require(len(route)==len(plan["path"])+1 and (single or bool(plan["path"])),"invalid tested journey")
        get(home,s,p+"system.json")
        build=get(home,s,p+"build.log")
        if swift:
            tests=get(home,s,p+"FlowTests.swift")
        for i,screen in enumerate(route):
            stem=p+(f"step{i}-" if i else "")
            key=stem+"screen.png"
            meta=get(home,s,stem+"capture.json")
            image=get(home,s,key)
            require(image.startswith(b"\x89PNG\r\n\x1a\n") and len(image)>100 and image[-8:-4]==b"IEND" and
                    list(struct.unpack(">II",image[16:24]))==meta["viewportPx"],"invalid runtime image")
            match=dict(run=s["runId"],project=s["projectId"],source=latest,concept=s["selected"],
                       framework=s["framework"],method="native-runtime",flow="passed",screen=screen,uiState=screen,
                       variant=p,sha256=s["artifacts"][key]["sha256"],step=i,designRevision=s["designRevision"])
            require(all(meta.get(k)==x for k,x in match.items()) and all(meta.get(k) for k in CONFIG)
                    and meta.get("build") and meta.get("capturedAt"),"invalid render provenance "+key)
            if not swift:
                verify_compose(home,s,p,meta,build)
            if not i:
                first=meta
            require(all(first[k]==meta[k] for k in (*CONFIG,"build")),"mixed configuration")
            if swift:
                compiled=tests.replace(b"MDF_LANGUAGE",meta["locale"].split("_")[0].encode()).replace(b"MDF_LOCALE",meta["locale"].encode())
                require(meta["passedTests"]>=1 and meta["testSource"]==hashlib.sha256(compiled).hexdigest(),"unverified UI test")
            frames[key]=meta
    require(frames,"no verified runtime evidence")
    return frames


def sample(image,rect):
    """Two dominant colors in a critic-selected, flat label crop only."""
    try:
        from PIL import Image
    except ImportError:
        raise ValueError("Pillow required for pixel sampling") from None
    with Image.open(io.BytesIO(image)) as im:
        require(isinstance(rect,list) and len(rect)==4 and all(type(x)==int for x in rect)
                and 0<=rect[0]<rect[2]<=im.width and 0<=rect[1]<rect[3]<=im.height
                and (rect[2]-rect[0])*(rect[3]-rect[1])<=500000,"invalid label crop")
        crop=im.crop(rect).convert("RGB")
        colors=sorted(crop.getcolors(500000),reverse=True)
        require(len(colors)>=2 and colors[1][0]>=max(10,crop.width*crop.height*.01),"no reliable second color")
        bg,fg=["#%02X%02X%02X"%c for _,c in colors[:2]]
        ratio=contrast(fg,bg)
        return dict(rect=rect,foreground=fg,background=bg,ratio=round(ratio,3),passed=ratio>=4.5)


def probe(home,frames,s,key,rect):
    require(key in frames,"select an image in the current revision")
    return dict(image=key,sha256=frames[key]["sha256"],**sample(get(home,s,key),rect))


def compare(home,s,frames):
    baseline=s.get("refinementBase")
    if not baseline:
        return []
    result=[]
    for old_key in baseline["images"]:
        old=get(home,s,old_key.removesuffix("screen.png")+"capture.json")
        get(home,s,old_key)
        key=next((k for k,m in frames.items() if all(m[t]==old[t] for t in (*CONFIG,"screen","step"))),None)
        require(key,"recapture missing configuration for "+old_key)
        new=frames[key]
        require(new["source"]!=old["source"] and new["designRevision"]>old["designRevision"]
                and new["capturedAt"]>old["capturedAt"],"need updated source and fresh evidence")
        item=dict(before=old_key,after=key,changed=old["sha256"]!=new["sha256"])
        item["measurements"]=[dict(before=x,after=probe(home,frames,s,key,x["rect"]))
                              for x in baseline["probes"] if x["image"]==old_key]
        result.append(item)
    return result
