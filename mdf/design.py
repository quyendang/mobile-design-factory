"""Host-supplied, observed evidence and declarative, non-executable flow graphs."""
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
import hashlib
import json
import re
import sys

from . import research as sources, mobbin
from .storage import put, get, stamp


def require(condition,why):
    if not condition:
        raise ValueError(why)


def fields(obj,names):
    require(isinstance(obj,dict),"expected object")
    for key in names.split():
        v=obj.get(key)
        require(isinstance(v,str) and 0<len(v.strip())<=4000,"missing or invalid "+key)


def identifier(name):
    require(isinstance(name,str) and re.fullmatch("[a-z][a-z0-9-]{0,48}",name),"unsafe id")
    return name


def payload():
    raw=sys.stdin.buffer.read(1_000_001)
    require(len(raw)<=1_000_000,"input over 1 MB")
    data=json.loads(raw)
    require(isinstance(data,dict),"expected a JSON object")
    return data


def plan(home,s):
    screens=get(home,s,"screen-inventory.json")["candidates"]
    opts=s["options"]
    return dict(referenceSchema=2,**sources.strategy(home,s),task=opts["brief"],screens=[opts["screen"]] if opts["screen"] else [x["value"] for x in screens],
                platforms=s["targets"],providers=["local","official","browser","mobbin"],disabled=[],
                mobbin={"access":"host_required","check":"mdf mobbin check","fallback":"explicit skip only","mode":"standard","storage":"screen links and observations only"},
                budget=opts.get("budget",5 if opts["mode"]=="quick" else 40),
                questions=["Which decision comes first?","What is hidden until selection?",
                           "How is the primary action reached at large font sizes?",
                           "Which adjacent product solves the same interaction problem?"])


def evidence(home,s,data):
    research=get(home,s,"research-plan.json")
    refs=data["references"]
    require(isinstance(refs,list) and 1<=len(refs)<=research["budget"],"reference budget or no evidence")
    seen=set()
    previews={}
    for r in refs:
        fields(r,"id app platform screen pattern provider source location observed reason restrictions kind")
        identifier(r["id"])
        sources.details(r)
        require("preview" not in r and ("storeLocal" not in r or
                (r["provider"]=="local" and type(r["storeLocal"]) is bool)),"local storage requires a local reference")
        require(r["kind"] in ("product","concept") and r["provider"] in research["providers"],"unsupported reference")
        require(r.get("viewed") is True and len(r["observed"])>=24,"must inspect actual image and describe visible structure")
        require(isinstance(r.get("relevance"),(float,int)) and .5<=r["relevance"]<=1,"low relevance")
        if r.get("captured"):
            age=(date.today()-date.fromisoformat(r["captured"])).days
            require(age>=0 and (age<730 or r.get("ageReason")),"explain dated evidence")
        if r["provider"]=="local":
            image=Path(r["source"]).expanduser()
            require(image.is_absolute() and image.resolve()==image and image.is_file() and image.stat().st_nlink==1 and not image.is_symlink()
                    and image.suffix.lower() in (".jpg",".jpeg",".png",".webp") and image.stat().st_size<=16_000_000,
                    "supply the authorized image by absolute path")
            raw=image.read_bytes()
            require(raw.startswith((b"\x89PNG\r\n\x1a\n",b"\xff\xd8\xff")) or raw[8:12]==b"WEBP","invalid image")
            key=hashlib.sha256(raw).hexdigest()
            r["sha256"]=key
            if r.get("storeLocal"):
                require(raw.startswith(b"\x89PNG\r\n\x1a\n") and raw[12:16]==b"IHDR" and raw[-8:-4]==b"IEND",
                        "Studio preview requires an authorized PNG")
                r["preview"]="reference-"+key+".png"
                previews[r["preview"]]=raw
        elif r["provider"]=="mobbin":
            # Host observes a screen. Never fetch or persist signed asset URLs.
            allowed={"id","app","platform","screen","pattern","provider","source","location","observed","domain",
                     "reason","restrictions","kind","viewed","relevance","captured","ageReason","observedOn","confidence","os"}
            annotations={"regions","components","typography","geometry"}
            require(r.keys()<=allowed|annotations and all(type(v) in (str,int,float,bool,type(None)) for k,v in r.items() if k not in annotations),
                    "only screen metadata is supported")
            require(r["platform"].casefold() in ("ios","web"),"label the original Mobbin platform")
            require(re.fullmatch(r"https://mobbin\.com/screens/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}",r["source"]),
                    "use the canonical Mobbin screen URL without tracking or signatures")
            require(not any(re.search(r"https?://|data:|[?&](?:token|signature)=",str(v),re.I)
                            for k,v in r.items() if k!="source"),"unexpected URL in screen metadata")
            key=("mobbin",r["source"])
        else:
            u=urlsplit(r["source"])
            require(u.scheme=="https" and u.hostname and not u.username and not u.password and not u.query and not u.fragment and not any(c.isspace() for c in r["source"]),
                    "use a canonical public HTTPS page without signed parameters")
            require(u.hostname.rstrip(".")!="mobbin.com" and not u.hostname.rstrip(".").endswith(".mobbin.com"),"use the mobbin provider")
            key=(u.hostname,u.path.rstrip("/"),r["location"].strip().casefold())
        require(key not in seen and r["id"] not in seen,"duplicate reference")
        seen.update([key,r["id"]])
        r.update(retrievedAt=stamp())
        if r.get("observedOn"):
            require(date.fromisoformat(r["observedOn"])<=date.today(),"future observation")
        r.setdefault("confidence","host observation, no measured metrics")
        r.setdefault("os",None)
        r.setdefault("captured",None)
    mobbin.verify_sources(s,refs)
    require(any(r["kind"]=="product" for r in refs),"real product evidence required")
    dna=data["dna"]
    fields(dna,"adopt avoid rationale platform unknown")
    sources.index(home,s,refs,dna)
    from .intent import domains
    domains(s,refs,dna.get("mapping") or [])
    for name,raw in previews.items():
        put(home,s,name,raw)
    put(home,s,"references.json",refs)
    put(home,s,"design-dna.json",dna)
    readable={k:v for k,v in dna.items() if k not in ("mapping","principles")}
    if dna.get("principles"):
        readable["Principles"]="\n".join(f"- {p['id']} · {p['statement']} → {', '.join(p['applyTo'])}" for p in dna["principles"])
    if dna.get("mapping"):
        readable["Mapping"]="\n".join(f"- {m['ref']} · {m['principle']} → {m['native']}" for m in dna["mapping"])
    put(home,s,"design-dna.md","# Design DNA\n\n"+"\n\n".join(f"## {k}\n\n{v}" for k,v in readable.items()))
    if s["options"]["mode"]=="guided":
        s.update(phase="board",status="awaiting_approval")
    else:
        s.update(phase="concepts",status="pending")


def validate_flow(concept,allowed):
    fields(concept,"id name thesis audience task navigation interaction strengths tradeoffs constraints accessibility")
    identifier(concept["id"])
    nodes=concept["screens"]
    require(isinstance(nodes,list) and 2<=len(nodes)<=40,"need 2..40 screens")
    by_id={identifier(n["id"]):n for n in nodes}
    require(len(nodes)==len(by_id),"duplicate screen")
    done=set()
    edges={}
    for n in nodes:
        fields(n,"title rationale")
        require(isinstance(n["refs"],list) and n["refs"] and set(n["refs"])<=allowed,"unmapped screen")
        require(n["layout"] in ("list","choice","compare","detail","result"),"unknown layout")
        require(isinstance(n["actions"],list) and len(n["actions"])<=30,"invalid actions")
        if n["layout"]=="result":
            require(not n["actions"],"result is terminal")
            done.add(n["id"])
        edges[n["id"]]=[]
        for action in n["actions"]:
            fields(action,"label to")
            require(action["to"] in by_id,"dangling navigation")
            require(isinstance(action.get("detail",""),str),"invalid detail")
            edges[n["id"]].append(action["to"])
        require(isinstance(n.get("body",""),str),"invalid body")
    reached=set()
    queue=[(nodes[0]["id"],[])]
    path=None
    while queue:
        node,steps=queue.pop(0)
        if node in reached:
            continue
        reached.add(node)
        if node in done and path is None:
            path=steps
        queue.extend((dest,steps+[i]) for i,dest in enumerate(edges[node]))
    for _ in nodes:
        done.update(k for k,v in edges.items() if any(child in done for child in v))
    require(path and reached==done==set(by_id),"unreachable or incomplete journey")
    concept["testPath"]=path
    index={n["id"]:i for i,n in enumerate(nodes)}
    return [(n["layout"],[index[a["to"]] for a in n["actions"]]) for n in nodes]


def structure(nodes):
    """Order-independent signatures. Styling, names and node ids do not contribute."""
    by_id={node["id"]:node for node in nodes}
    labels={key:str(len(n["actions"])) for key,n in by_id.items()}
    for _ in range(len(nodes)):
        labels={key:hashlib.sha256("|".join(sorted(labels[a["to"]] for a in node["actions"])).encode()).hexdigest()
                for key,node in by_id.items()}
    return labels[nodes[0]["id"]],sorted(labels.values())


def compare(left,right):
    x,y=left["screens"],right["screens"]
    different=structure(x)!=structure(y)
    first=x[0]["layout"]!=y[0]["layout"]
    # Equal topology is acceptable for a comparison table vs a list only if
    # the first decision uses a different primary attribute.
    def choices(nodes):
        return {a["label"].strip().casefold() for a in nodes[0]["actions"]}
    distinct=first and "compare" in {x[0]["layout"],y[0]["layout"]} and choices(x).isdisjoint(choices(y))
    require(left["interaction"].strip().casefold()!=right["interaction"].strip().casefold()
            and (different or distinct),"duplicate UX or cosmetic-only variation")
    return dict(pair=[left["id"],right["id"]],structureDiffers=different,
                entryLayouts=[x[0]["layout"],y[0]["layout"]],steps=[len(c["testPath"]) for c in (left,right)],
                firstDecisions=[x[0]["title"],y[0]["title"]],interactions=[left["interaction"],right["interaction"]],
                needsHumanReview=True)


def concepts(home,s,data,expected=None):
    options=s["options"]
    items=data["concepts"]
    require(isinstance(items,list) and len(items)==(expected or options["count"]),"wrong concept count")
    allowed={r["id"] for r in get(home,s,"references.json")}
    models={}
    for c in items:
        model=validate_flow(c,allowed)
        require(c["id"] not in models and model not in models.values(),"duplicate UX graph")
        models[c["id"]]=model
    pairs=[compare(left,right) for i,left in enumerate(items) for right in items[i+1:]]
    put(home,s,"comparison.json",pairs)
    put(home,s,"concepts.json",items)
    put(home,s,"diversity.json",models)
    for c in items:
        put(home,s,c["id"]+".html",wireframe(c))
    s.update(phase="selection",status="awaiting_approval" if options["mode"]=="guided" else "pending",concepts=list(models))


def wireframe(c):
    sections=[]
    for i,n in enumerate(c["screens"]):
        buttons="".join('<a href="#'+a["to"]+'"><b>'+escape(a["label"])+'</b><small>'+
                        escape(a.get("detail",""))+'</small></a>' for a in n["actions"])
        back='<a class="back" href="#'+c["screens"][0]["id"]+'">↶ '+escape(c["screens"][0]["title"])+'</a>' if i else ""
        sections.append('<section id="'+n["id"]+'">'+back+'<h1>'+escape(n["title"])+'</h1><p>'+
                        escape(n.get("body",""))+'</p><main class="'+n["layout"]+'">'+buttons+'</main></section>')
    return """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <style>*{box-sizing:border-box}body{max-width:393px;margin:auto;font:16px system-ui;color:#232323;padding:28px 20px}
    section{display:none}section:target,body:not(:has(:target)) section:first-of-type{display:block}h1{font-size:27px}
    a{display:block;text-decoration:none;color:inherit;padding:18px 0;border-bottom:1px solid #bbb;overflow-wrap:anywhere}
    a:hover,a:focus{background:#eee}p,small{color:#555;white-space:pre-line;line-height:1.55}small{display:block;margin-top:5px}
    .choice a,.detail a{border:1px solid #888;padding:16px;margin-top:12px}.choice b{font-size:22px}
    .compare{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}.compare a{border-top:3px solid;padding-top:12px}
    .back{font-size:14px;color:#555}.detail a{background:#242424;color:white}.detail small{color:#eee}
    </style>"""+"".join(sections)


def handle(a,home,s):
    if a.cmd=="research":
        require(s["phase"] in ("brief","research"),"not at research")
        put(home,s,"research-plan.json",plan(home,s))
    elif a.cmd=="references":
        require(s["phase"]=="research","confirm brief before research")
        mobbin.require_decision(s)
        evidence(home,s,payload())
    elif a.cmd=="concepts":
        require(s["phase"]=="concepts","research gate incomplete")
        from .intent import gate_constraints
        gate_constraints(s)
        concepts(home,s,payload())
    elif a.cmd=="combine":
        require(s["phase"]=="selection","review concepts before combining")
        data=payload()
        sources=data["sources"]
        require(isinstance(sources,list) and len(set(sources))>=2 and set(sources)<=set(s["concepts"]),"choose two existing concepts")
        fields(data,"reason")
        hybrid=data["concept"]
        require(hybrid["id"] not in s["concepts"] and len(s["concepts"])<8,"need a new id within comparison budget")
        hybrid["combinedFrom"]=dict(ids=sources,reason=data["reason"],revision=s["revision"],
                                    digest=s["artifacts"]["concepts.json"]["sha256"])
        items=get(home,s,"concepts.json")+[hybrid]
        concepts(home,s,{"concepts":items},expected=len(items))
    elif a.cmd=="select" or (a.cmd=="approve" and a.phase=="selection"):
        require(s["phase"]=="selection" and a.concept in s["concepts"],"unknown concept")
        if a.cmd=="select":
            require(s["options"]["mode"]!="guided" and a.reason.strip(),"guided needs explicit approval")
            s["recommendation"]=a.reason
        s["selection"]=dict(concept=a.concept,revision=s["revision"],reason=a.reason,method=a.cmd,
                            digest=s["artifacts"]["concepts.json"]["sha256"])
        s.update(selected=a.concept,phase="prototype",status="pending")
        if s["options"]["mode"]=="guided":
            s["directionApproved"]=False
    else:
        raise ValueError("invalid design phase")
