"""One route table for the CLI, host and Studio. Adjacent phases share atomic writes."""
import hashlib
import json
import time
from . import mobbin
from .design import fields,require,validate_flow,wireframe
from .storage import get,put,stamp

# The second column is both a completion condition and the next phase's input.
STAGES=[
    ("environment","doctor and SQLite available"),("discovery","framework-profile.json"),
    ("understanding","product-brief.md"),("research","research-plan.json"),
    ("references","references.json"),("dna","design-dna.json"),
    ("concepts","concepts.json"),("wireframes","diversity.json"),
    ("selection","selected concept"),("direction","visual intent"),
    ("system","tokens.json"),("prototype","native source"),
    ("render","capture.json and passed journey"),("critique","critique.json"),
    ("audit","audit.json"),("refine","issues addressed or no fixes required"),
    ("quality","technical gate and design gate both pass"),("studio","review available"),
    ("approval","approval at current revision"),("memory","save or skip"),("handoff","optional export")]
INDEX=dict(inspected=2,analysis=1,brief=2,research=3,board=5,concepts=6,selection=8,direction=9,prototype=10,
           render=12,critique=13,audit=14,refine=15,review=18,approved=19,done=21)
COMMAND=dict(inspected=None,analysis="resume",brief="approve brief",research="research",board="approve board",concepts="concepts",
             selection="approve selection",direction="approve direction",prototype="prototype",
             render="render",critique="critique",audit="audit",refine="revise",
             review="approve review",approved="finish",done=None)
INPUTS={2:["product-brief.md","framework-profile.json","design-constraints.json","research-plan.json"],3:["product-brief.md","screen-inventory.json"],5:["references.json","design-dna.json","coverage.json"],
        4:["research-plan.json"],6:["references.json","design-dna.json","user-journeys.json","coverage.json","preferences.json"],
        8:["concepts.json","diversity.json","comparison.json"],9:["direction.json"],10:["concepts.json","design-dna.json","direction.json"],
        12:["tokens.json","mapping.json","system.json","test-path.json"],13:["capture.json","screen.png","mapping.json","test-path.json","system.json"],
        14:["capture.json","screen.png","critique.json"],15:["critique.json","audit.json","tokens.json"],
        18:["audit.json","screen.png","critique.json"],19:["audit.json"]}

# One source of mode defaults. Flags (--budget --count --rounds --seconds) override.
# matrix and tests are instructions for the host; the CLI renders one config per call.
MODES=dict(
    guided=dict(references=40,concepts=3,directions=3,rounds=3,seconds=1800,
                checkpoints=["brief","board","selection","direction","review"],
                render="every journey screen",matrix=["light","dark","accessibility-large"],
                tests="full journey",reuseReferences=False,memory="project and global"),
    auto=dict(references=40,concepts=3,directions=3,rounds=3,seconds=1800,checkpoints=["review"],
              render="every journey screen",matrix=["light","dark","accessibility-large"],
              tests="full journey",reuseReferences=False,memory="project and global"),
    quick=dict(references=5,concepts=1,directions=1,rounds=1,seconds=1800,checkpoints=["review"],
               render="affected screens only",matrix=["light"],tests="affected journey only",
               reuseReferences=True,memory="project"))


def mode(s):
    o=s["options"]
    d=MODES[o["mode"]]
    if o.get("directions"):
        d=dict(d,directions=o["directions"])
    from .intent import matrix
    d=dict(d,matrix=matrix(s,d["matrix"]))
    return dict(name=o["mode"],workflow=o.get("intent","design"),**d,
                overrides={k:o[k] for k in ("budget","count","rounds","seconds") if o.get(k) is not None})


def digest(s):
    data=[s["runId"],s["revision"],s.get("selected"),s["artifacts"]]
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()


def limits(s):
    o=s["options"]
    d=MODES[o["mode"]]
    return dict(references=o.get("budget") or d["references"],
                refinements=max(0,o.get("rounds",d["rounds"])-s.get("rounds",{}).get(s.get("selected"),0)),
                seconds=max(0,o.get("seconds",1800)-s.get("activeSeconds",0)))


def describe(s):
    phase=s["phase"]
    idx=INDEX[phase]
    action=COMMAND[phase]
    status=s["status"]
    a=s["artifacts"]
    decision=COMMAND[phase] if status=="awaiting_approval" else None
    provider={}
    if phase=="brief" and "research-plan.json" not in a:
        action="research"
    if idx==3 and "research-plan.json" in a:
        idx,action=4,"references"
        provider["mobbin"]=mobbin.instructions(s)
        if mobbin.access(s)=="unchecked":
            action="mobbin check"
        elif mobbin.access(s) in mobbin.PROMPTS:
            action=None
            if status=="awaiting_input":
                decision=mobbin.PROMPTS[mobbin.access(s)]
    if idx==8 and s["options"]["mode"]!="guided":
        action="select"
    from . import identity
    exploring=s.get("exploration")
    if phase=="prototype" and (not s.get("version") or s.get("freshTokens")) and not exploring and "chosenDirection" not in s and \
            s.get("directionApproved") is not True and (s["options"].get("directions") or MODES[s["options"]["mode"]]["directions"])>1:
        action="directions"
    elif phase=="prototype" and s.get("directionApproved") is False and not exploring:
        action="direction"
    if phase=="prototype" and exploring and exploring["pending"]:
        action="prototype --engine creative --direction "+exploring["pending"][0]
    if phase=="direction" and exploring and s["options"]["mode"]!="guided":
        action="direction --choose"
    if phase=="direction" and exploring and exploring.get("reviewPolicy") and not exploring.get("reviewed"):
        action="compare"
    if identity.pending(s):
        action="identity"
    from . import intent
    if intent.active(s) and status not in ("paused","cancelled","failed"):
        if phase=="concepts" and intent.CONSTRAINTS not in s["artifacts"]:
            action="constraints"
        elif action in ("identity","directions") and intent.PAIRS not in s["artifacts"]:
            action="prefer"
        if action=="direction --choose" and intent.user_decides(s):
            action="approve direction"
    if status in ("paused","cancelled","failed"):
        action={"paused":"resume","cancelled":"design --new","failed":"retry"}[status]
    budget=limits(s)
    blocked=list(s["blockers"])
    if status in ("pending","blocked") and (not budget["seconds"] or (idx==15 and not budget["refinements"])):
        blocked.append("budget exhausted")
        action=None
    prefix=f"v{s.get('version',0)}-"
    inputs=[key for key in a if key in INPUTS.get(idx,[]) or
            (key.startswith(prefix) and key[len(prefix):] in INPUTS.get(idx,[]))]
    if "consistency.json" in a:
        inputs.append("consistency.json")
    if identity.FILE in a:
        inputs.append(identity.FILE)
    if idx in (13,14,18):
        inputs.extend(k for k in a if k.startswith(prefix+"step") and k.endswith(("-capture.json","-screen.png")))
    if phase=="direction" and exploring and exploring.get("reviewPolicy"):
        inputs += [k for k in a if k in ("directions.json","direction-review.json","direction-selection.json","direction-final.json") or
                   (k.endswith("-screen.png") and any(k.startswith(f"v{v}-") for v in exploring["rendered"].values()))]
    stages=[]
    for i,(key,output) in enumerate(STAGES):
        stage="completed" if i<idx else status if i==idx else "pending"
        if i==19 and idx==19:
            stage="optional"
        if i==20 and not s.get("handoff"):
            stage="skipped"
        if i==19 and s.get("memoryDecision")=="skip":
            stage="skipped"
        if i==15 and idx>15 and not s.get("rounds",{}).get(s.get("selected")):
            stage="skipped"
        if phase=="inspected" and i>2:
            stage="skipped"
        stages.append(dict(id=i,name=key,dependsOn=[i-1] if i else [],output=output,status=stage))
    return dict(next=action,phaseIndex=idx,inputs=inputs,decision=decision,mode=mode(s),**provider,
                remaining=budget,issues=blocked,stages=stages,checkpoint=digest(s))


def check(s):
    require(limits(s)["seconds"]>0,"active CLI budget exhausted, extend explicitly")


def elapsed(s,start):
    s["activeSeconds"]=round(s.get("activeSeconds",0)+time.monotonic()-start,4)


def reset(s,target):
    """Invalidate only descendants. Previous immutable states remain in events."""
    require(target in ("research","concepts","selection","prototype","render","critique","audit"),"invalid phase")
    idx=INDEX[target]
    require(idx<=INDEX[s["phase"]],"cannot skip prerequisites")
    if idx<=10:
        s.pop("calibrating",None)
    if idx<=8:
        s.pop("refinementBase",None)
        s["freshTokens"]=True
        s.pop("selected",None)
        s.pop("selection",None)
        s.pop("recommendation",None)
        s.pop("directionApproved",None)
        for key in ("exploration","chosenDirection","drafting"):
            s.pop(key,None)
        s["artifacts"].pop("consistency.json",None)
        s["artifacts"].pop("product-identity.json",None)
        s["artifacts"].pop("direction-observations.json",None)
        s["artifacts"].pop("direction-review.json",None)
        s["artifacts"].pop("direction-selection.json",None)
        s["artifacts"].pop("direction-final.json",None)
        s["artifacts"].pop("directions.json",None)
        s["artifacts"].pop("direction.json",None)
    if idx<=6:
        for key in [*map(lambda x:x+".html",s.pop("concepts",[])),"concepts.json","diversity.json","comparison.json"]:
            s["artifacts"].pop(key,None)
    if idx==3:
        s.pop("mobbin",None)
        for name in list(s["artifacts"]):
            if name.startswith("reference-") and name.endswith(".png"):
                s["artifacts"].pop(name)
        for key in ("research-plan.json","references.json","design-dna.json","design-dna.md","coverage.json","preferences.json"):
            s["artifacts"].pop(key,None)
    if idx==12 and "v%d-capture.json"%s.get("version",0) in s["artifacts"]:
        raise ValueError("capture exists, use rerun prototype for a new variant")
    prefix=f"v{s.get('version',0)}-"
    if idx>=13:
        for item in (["critique.json","audit.json"] if idx==13 else ["audit.json"]):
            s["artifacts"].pop(prefix+item,None)
    for key in ("score","memoryDecision","handoff"):
        s.pop(key,None)
    s.update(phase=target,status="awaiting_approval" if target=="selection" and s["options"]["mode"]=="guided" else "pending",blockers=[])


def edit(home,s,patch):
    """Content-only edits preserve reviewed structure and all research inputs."""
    require("selected" in s and INDEX[s["phase"]]>=10,"select a concept first")
    flows=get(home,s,"concepts.json")
    flow=next(f for f in flows if f["id"]==s["selected"])
    node=next((n for n in flow["screens"] if n["id"]==patch.get("screen")),None)
    require(node and set(patch)<={"screen","title","body","action","label","detail"},"unknown screen or edit")
    fields(patch,"screen")
    if "action" in patch:
        index=patch["action"]
        require(type(index)==int and 0<=index<len(node["actions"]),"invalid action")
        dest=node["actions"][index]
        keys={"label","detail"}
    else:
        dest=node
        keys={"title","body"}
    changes={k:v for k,v in patch.items() if k not in {"action","screen"}}
    require(changes and changes.keys()<=keys,"edit text or action separately")
    fields(changes," ".join(changes))
    dest.update(changes)
    validate_flow(flow,{r["id"] for r in get(home,s,"references.json")})
    put(home,s,"concepts.json",flows)
    put(home,s,flow["id"]+".html",wireframe(flow))
    s["lastEdit"]=dict(screen=node["id"],fields=sorted(changes),at=stamp())
    reset(s,"prototype")
