from . import evidence
from .design import fields,require,payload
from .storage import put,get,stamp,uid

WEIGHTS={"visual":20,"platform":20,"ux":20,"consistency":10,"originality":10,"feasibility":10,"accessibility":10}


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
        require(report["capture"]==capture["sha256"] and report["reviewer"] in {"independent","separate-pass"},"wrong evidence")
        observations=report.get("frames",{})
        require(isinstance(observations,dict) and observations.keys()==frames.keys(),"review all runtime screens")
        for key,item in observations.items():
            fields(item,"observed")
            require(item.get("sha256")==hashes[key],"wrong screen evidence")
        report["comparison"]=evidence.compare(home,s,frames)
        report["probes"]=[evidence.probe(home,frames,s,x["image"],x["rect"]) for x in report.get("probes",[])]
        for pair in report["comparison"]:
            report["probes"].extend(x["after"] for x in pair["measurements"])
        require(isinstance(report["issues"],list),"invalid issues")
        for issue in report["issues"]:
            require(issue.get("image") in frames,"unknown issue image")
            fields(issue,"location severity issue reason fix principle")
            require(issue["severity"] in ("minor","major","blocking") and 0<=issue["confidence"]<=1,"invalid severity/confidence")
        for x in report["probes"]:
            if not x["passed"]:
                report["issues"].append(dict(image=x["image"],location=str(x["rect"]),severity="blocking",
                    issue="Low text contrast",reason=str(x["ratio"]),fix="Restore semantic label foreground",
                    principle="text contrast",confidence=.95))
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
        issues=critique["issues"]
        blockers=[i["issue"] for i in issues if i["severity"] in ("major","blocking")]
        for key in ("accessibility","noClipping","matchesBrief","researchValid"):
            if report.get(key) is not True:
                blockers.append(key+" not verified")
        fields(report,"alignment hierarchy platform usability contrast")
        report["captures"]=hashes
        total=0
        for key,weight in WEIGHTS.items():
            item=report["scores"][key]
            fields(item,"reason evidence")
            score=item["score"]
            require(type(score) in (int,float) and 0<=score<=10,"invalid score")
            total+=score*weight/10
            if score<7:
                blockers.append(key+" below 7")
        if total<85:
            blockers.append("score below 85")
        report.update(total=round(total,2),blockers=blockers,heuristic=True)
        put(home,s,prefix+"audit.json",report)
        s.update(score=report["total"],phase="refine" if blockers else "review",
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
        require(s["phase"]=="refine" and s["status"]=="blocked" and s["revision"]==a.revision
                and s["runId"]==a.run,"need current failed gate or revision request")
        require(discovery.scan(root,db,pid)[3]==s["fingerprint"],"inputs changed")
        frames=evidence.batch(home,s)
        configs=[m for m in frames.values() if m["step"]==0]
        paths=[get(home,s,m["variant"]+"test-path.json")["path"] for m in configs]
        require(all(x==paths[0] for x in paths),"use manual revision for multiple journeys")
        quality(Namespace(cmd="revise",manual=False),home,s)
        old=s["designRevision"]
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
