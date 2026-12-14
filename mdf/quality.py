from . import evidence
from .design import fields,require,payload
from .storage import put,get,stamp,uid

import re

# Design gate, scored by the independent critic from runtime images. 10 is best on every
# dimension (templateRepetition 10 = no repeated template). Never averaged with technical checks.
DESIGN=("sophistication","nativeAuthenticity","interaction","identity","templateRepetition",
        "webLeakage","customization","noise","referenceAlignment","consistency")
THRESHOLD=7
GENERIC=re.compile(r"chưa đẹp|không đẹp|xấu|chưa (?:đủ )?premium|không premium|chưa tinh tế|cần đẹp hơn|"
                   r"(?:trông|nhìn) (?:giống|như) ai(?: làm)?|ai[- ]generated|looks? (?:like )?ai|not premium|"
                   r"looks? generic|generic|ugly|not (?:beautiful|pretty|nice)|needs? polish",re.I)
# Hints for the critic, counted from source. Not verdicts: a pattern can be right for the product.
SIGNALS=dict(
    fullWidthControls=r"maxWidth:\s*\.infinity|fillMaxWidth\(\)",
    roundedContainers=r"RoundedRectangle|cornerRadius|\.rect\(cornerRadius|RoundedCornerShape|clipShape\(\.capsule|Capsule\(\)",
    backgrounds=r"\.background\(|Surface\(|Card\(",
    gradients=r"LinearGradient|RadialGradient|AngularGradient|Brush\.\w*Gradient",
    accentUses=r"\.tint\b|accentColor|\.foregroundStyle\(\.tint|colorScheme\.primary|colors\.primary",
    chipsAndBadges=r"\.badge\(|Chip\(|Badge\(",
    customDrawing=r"Canvas\s*[({]|Path\s*[{(]|drawLine|drawCircle",
    handDrawnNavigation=r"chevron\.left|ArrowBack|\"[‹›←→]\"",
    systemControls=r"\b(?:Toggle|Stepper|Picker|Slider|DatePicker|Menu|TextField|TabView|Switch|Checkbox|RadioButton|"
                   r"SegmentedButton|TopAppBar|NavigationBar|ModalBottomSheet)\b|\.(?:searchable|swipeActions|contextMenu|sheet|confirmationDialog)\b")


def signals(source):
    text=source.decode(errors="replace") if isinstance(source,bytes) else source
    return {k:len(re.findall(v,text)) for k,v in SIGNALS.items()}


def source_of(home,s,prefix):
    name="Lab.swift" if s["framework"]=="SwiftUI" else "MainActivity.kt"
    return get(home,s,prefix+name)


def quality(a,home,s):
    v=s.get("version",0)
    prefix=f"v{v}-"
    require(v and s["phase"] in {"critique","audit","review","refine","approved"},"runtime verification required")
    frames=evidence.batch(home,s)
    capture=frames[prefix+"screen.png"]
    hashes={key:m["sha256"] for key,m in frames.items()}
    if a.cmd=="critique":
        require(s["phase"]=="critique","not at critique")
        report=payload()
        fields(report,"reviewer observed capture")
        require(report["capture"]==capture["sha256"] and report["reviewer"] in {"independent","human","separate-pass"},"wrong evidence")
        if (s.get("exploration") or {}).get("reviewPolicy"):
            require(report["reviewer"] in {"independent","human"},"independent final critic required for reviewed directions")
        observations=report.get("frames",{})
        if isinstance(observations,list):  # critics often return frames as a list; key them by hash
            names={m:k for k,m in hashes.items()}
            observations={names.get(f.get("sha256") if isinstance(f,dict) else None,"?"):f for f in observations}
            report["frames"]=observations
        require(isinstance(observations,dict) and observations.keys()==frames.keys(),"review all runtime screens")
        for key,item in observations.items():
            fields(item,"observed")
            require(item.get("sha256")==hashes[key],"wrong screen evidence")
        refs={r["id"]:r for r in get(home,s,"references.json")} if "references.json" in s["artifacts"] else {}
        report["comparison"]=evidence.compare(home,s,frames)
        report["probes"]=[evidence.probe(home,frames,s,x["image"],x["rect"]) for x in report.get("probes",[])]
        for pair in report["comparison"]:
            report["probes"].extend(x["after"] for x in pair["measurements"])
        require(isinstance(report["issues"],list),"invalid issues")
        for issue in report["issues"]:
            require(issue.get("image") in frames,"unknown issue image")
            fields(issue,"location severity issue rootCause reason fix principle")
            require(issue["severity"] in ("minor","major","blocking") and 0<=issue["confidence"]<=1,"invalid severity/confidence")
            require(issue.get("gate") in ("technical","design"),"issue gate is technical or design")
            w,h=frames[issue["image"]]["viewportPx"]
            r=issue.get("rect")
            require(isinstance(r,list) and len(r)==4 and all(type(x)==int for x in r) and 0<=r[0]<r[2]<=w and 0<=r[1]<r[3]<=h,
                    "issue needs rect [left,top,right,bottom] in image pixels")
            require(len(GENERIC.sub("",issue["issue"]).strip())>=15,"be specific: name what is wrong in the region, not a general impression")
            require(issue.get("ref") is None or issue["ref"] in refs,"unknown reference in issue")
        from . import consistency
        consistency.validate(home,s,frames,report)
        design=report.get("design")
        require(isinstance(design,dict) and design.keys()==set(DESIGN),"score every design dimension: "+", ".join(DESIGN))
        for key,item in design.items():
            fields(item,"reason")
            require(type(item.get("score")) in (int,float) and 0<=item["score"]<=10,"invalid design score "+key)
            require(isinstance(item.get("images"),list) and item["images"] and set(item["images"])<=frames.keys(),
                    key+": cite the runtime images it is based on")
        comparisons=report.get("comparisons",[])
        require(isinstance(comparisons,list),"invalid comparisons")
        if any(r["kind"]=="product" for r in refs.values()):
            require(comparisons,"compare the runtime screens side by side with at least one product reference")
        for c in comparisons:
            fields(c,"aspect observation")
            require(c.get("image") in frames and c.get("ref") in refs,"comparison needs a runtime image and a reference id")
        from .research import check_comparisons
        check_comparisons(home,s,prefix,frames,comparisons)
        report["signals"]=signals(source_of(home,s,prefix))
        for x in report["probes"]:
            if not x["passed"]:
                report["issues"].append(dict(image=x["image"],location=str(x["rect"]),severity="blocking",gate="technical",
                    issue="Low text contrast",rootCause="foreground and background too close",reason=str(x["ratio"]),
                    fix="Restore semantic label foreground",principle="text contrast",confidence=.95,rect=x["rect"]))
        order={"blocking":0,"major":1,"minor":2}
        report["issues"].sort(key=lambda i:(order[i["severity"]],-i["confidence"]))
        put(home,s,prefix+"critique.json",report)
        s.update(phase="audit")
    elif a.cmd=="audit":
        require(s["phase"]=="audit","critique before auditing")
        report=payload()
        fields(report,"source capture intentToCode codeToRender")
        require(report["capture"]==capture["sha256"] and report["source"]==capture["source"],"wrong revision")
        critique=get(home,s,prefix+"critique.json")
        require({k:v["sha256"] for k,v in critique["frames"].items()}==hashes,"outdated critique")
        require("design" in critique,"critique predates the design gate, run critique again")
        for key in ("scores","total"):  # the author never scores design
            report.pop(key,None)
        serious=[i for i in critique["issues"] if i["severity"] in ("major","blocking")]
        technical=[i["issue"] for i in serious if i["gate"]=="technical"]
        for key in ("accessibility","noClipping","matchesBrief","researchValid"):
            if report.get(key) is not True:
                technical.append(key+" not verified")
        if s.get("engine")=="creative" and prefix+"controls.json" not in s["artifacts"]:
            technical.append("control audit missing")
        design=[i["issue"] for i in serious if i["gate"]=="design"]
        scores={k:x["score"] for k,x in critique["design"].items()}
        design+=[k+" below "+str(THRESHOLD) for k,x in scores.items() if x<THRESHOLD]
        blockers=technical+design
        report.update(captures=hashes,blockers=blockers,heuristic=True,
                      gates=dict(technical=dict(passed=not technical,failures=technical),
                                 design=dict(passed=not design,failures=design,scores=scores,reviewer=critique["reviewer"])))
        put(home,s,prefix+"audit.json",report)
        s.update(score=round(sum(scores.values())/len(scores),1),phase="refine" if blockers else "review",
                 status="blocked" if blockers else "awaiting_approval",blockers=blockers)
    elif a.cmd=="approve":
        audit=get(home,s,prefix+"audit.json")
        require(s["phase"]=="review" and s["status"]=="awaiting_approval" and a.phase=="review"
                and not audit["blockers"] and audit.get("captures")==hashes,"quality gate blocked")
        s.update(phase="approved",status="completed")
    elif a.cmd=="feedback":
        feedback(s,a.note,a.kind,a.revision)
    elif a.cmd=="revise":
        require(any(item["version"]==v for item in s.get("feedback",[])) or s["phase"]=="refine","need feedback or a failed gate")
        counts=s.setdefault("rounds",{})
        count=counts.get(s["selected"],0)
        require(count<s["options"].get("rounds",3) or a.manual,"refinement budget exhausted")
        if not a.manual:
            counts[s["selected"]]=count+1
        prior=get(home,s,prefix+"critique.json") if prefix+"critique.json" in s["artifacts"] else {}
        s["refinementBase"]=dict(images=list(frames),probes=prior.get("probes",[]))
        s.update(phase="prototype",status="pending",blockers=[])
        s.pop("score",None)
    else:
        raise ValueError("unknown operation")


def feedback(s,note,kind,revision,pin=None):
    require(s["revision"]==revision and s.get("version") and s["phase"] in {"critique","audit","review","approved","refine"},
            "stale revision or missing capture")
    require(isinstance(note,str) and 0<len(note.strip())<=4000 and kind in ("comment","reject","revision"),"invalid feedback")
    if pin is not None:
        require(isinstance(pin,list) and len(pin)==2 and all(type(v) in (float,int) and 0<=v<=1 for v in pin),"invalid pin")
    s.setdefault("feedback",[]).append(dict(image=f'v{s["version"]}-screen.png',id=uid(),version=s["version"],concept=s["selected"],kind=kind,note=note,
        at=stamp(),pin=pin,capture=s["artifacts"][f'v{s["version"]}-screen.png']["sha256"]))
    if kind in {"reject","revision"}:
        s.update(status="blocked",phase="refine",blockers=[kind])


def refine(a,db,home,root):
    """Apply only declarative token changes. Native rendering holds its own project lease."""
    from argparse import Namespace
    from . import native,workflow,discovery
    from .maintenance import render_unlocked
    from .storage import current,transaction,save
    changes=payload() if a.tokens else {}
    with transaction(db):
        pid,s=current(db,root)
        workflow.check(s)
        require(s.get("engine")!="creative","creative lab: submit revised source with mdf prototype --engine creative")
        require(s["phase"]=="refine" and s["status"]=="blocked" and s["revision"]==a.revision
                and s["runId"]==a.run,"need current failed gate or revision request")
        require(discovery.scan(root,db,pid)[3]==s["fingerprint"],"inputs changed")
        frames=evidence.batch(home,s)
        configs=[m for m in frames.values() if m["step"]==0]
        paths=[get(home,s,m["variant"]+"test-path.json")["path"] for m in configs]
        require(all(x==paths[0] for x in paths),"use manual revision for multiple journeys")
        quality(Namespace(cmd="revise",manual=False),home,s)
        old=s["designRevision"]
        mapping=f"v{s['version']}-mapping.json"
        if mapping in s["artifacts"]:
            changes.setdefault("applications",get(home,s,mapping).get("applications",[]))
        native.prototype(home,s,changes,paths[0])
        require(s["designRevision"]>old,"no source change, supply revised tokens")
        save(db,s,"refine")
    for i,meta in enumerate(reversed(configs)):
        with transaction(db):
            _,latest=current(db,root)
            require((latest["runId"],latest["revision"])==(s["runId"],s["revision"]),"run changed")
            if i:
                native.variant(home,s)
                save(db,s,"variant")
        options=Namespace(gradle_workflow=getattr(a,"gradle_workflow",None),os=meta["os"],device=meta["device"],theme=meta["theme"],font=meta["fontScale"],
                          locale=meta["locale"],window=meta.get("window","default"),avd=a.avd,avd_home=a.avd_home,port=a.port,
                          expected=(s["runId"],s["revision"]))
        s=render_unlocked(options,db,home,root)
        if s["status"]=="failed":
            return s
    with transaction(db):
        _,latest=current(db,root)
        require((latest["runId"],latest["revision"])==(s["runId"],s["revision"]),"run changed")
        pairs=evidence.compare(home,s,evidence.batch(home,s))
        put(home,s,f'v{s["version"]}-comparison.json',pairs)
        save(db,s,"compare")
    return s
