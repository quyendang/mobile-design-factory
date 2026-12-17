"""Plan generic queries locally. Only the host opens external references."""
from .storage import get,put,stamp

DOMAINS=[
    ({"chia chi phí","chia tiền","chia các khoản chi","chia hóa đơn","chia bill","split expenses","expense splitting","split bills","split the bill"},"group expenses","multi-currency split and settlement","currency converter amount entry"),
    ({"chăm cây","chăm sóc cây","trồng cây","plant care","houseplant"},"plant care","due tasks and watering details","habit reminders and snooze"),
    ({"scoreinput","scorekeeper","scorecard","nhập điểm","ghi điểm","cộng điểm"},"multiplayer scorekeeper","round score entry and ranking","split expense amount entry"),
    ({"workout","fitness","buổi tập","bài tập","cardio"},"workout","exercise selection and session setup","timer presets and quick start"),
    ({"route","trail","hike","walk","tuyến","đi bộ"},"walking routes","trip duration filters","public transport options"),
    ({"portfolio","holding","ledger","danh mục","impact"},"portfolio","ranked contributions","activity summaries"),
    ({"task","reminder","quá hạn","deadline","công việc"},"task manager","reschedule overdue item","calendar agenda")
]

# Well-crafted apps the user asked to consult on Mobbin, whatever the product category.
CRAFTED=("Fi","Gentler Streak","Withings Health Mate","Alan","Tiimo","Fiverr","Meetup","Corner","Future Pro","Structured",
         "Brainly","Apple Books","Crumbl Cookies","WhatsApp","Bevel","Apple Maps","Luma","AllTrails")


def strategy(home,s):
    opts=s["options"]
    product=get(home,s,"product-profile.json")
    signal=" ".join([*product["inference"],opts["brief"],opts["screen"]]).casefold()
    kind,pattern,adjacent=next(((kind,p,a) for terms,kind,p,a in DOMAINS if any(term in signal for term in terms)),
                                  ("mobile app","primary action and detail flow","settings and forms"))
    target=opts.get("framework")
    platform=("Android" if target=="compose" else "iOS" if target=="swiftui" else
              "Android" if s["targets"]==["Jetpack Compose"] else "iOS" if s["targets"]==["SwiftUI"] else "mobile")
    return dict(audience=opts.get("audience") or "confirm with host",queries=[
        dict(domain="direct",query=f"{platform} {kind} {pattern} screenshots"),
        dict(domain="adjacent",query=f"{platform} {adjacent} interaction screenshots"),
        dict(domain="platform",query=f"{platform} accessibility {pattern} design guidance"),
        dict(domain="outside",query="Choose two or three fields unrelated to "+kind+" whose objects, rituals or materials suit this product, "
             "then search their screens. Record why each fits."),
        dict(domain="crafted",apps=list(CRAFTED),query="Also search these apps on Mobbin for screens that solve a similar interaction, "
             "and keep those that fit. Label each kept reference direct, adjacent or outside like any other.")],
        vision=["layout","type hierarchy","color and contrast","spacing","action","uncertainty"],
        targetRange=[1,5] if opts["mode"]=="quick" else [20,40],
        privacy="Generic queries only. Do not upload source, local screenshots, or private brief.")


def index(home,s,refs,dna):
    from .design import require,fields
    mappings=dna.get("mapping",[])
    ids={r["id"] for r in refs}
    require(isinstance(mappings,list),"invalid mapping")
    for m in mappings:
        fields(m,"ref principle native")
        require(m["ref"] in ids,"missing reference for mapping")
    if s["options"]["mode"]!="quick" and get(home,s,"research-plan.json").get("referenceSchema")==2:
        require(mappings,"Guided and Auto require dna.mapping")
    rules=principles(dna,ids,mappings)
    apps=sorted({r["app"] for r in refs if r["kind"]=="product"})
    warnings=[]
    if len(apps)<2:
        warnings.append("single product")
    if s["options"]["mode"]!="quick" and len(refs)<20:
        warnings.append("focused sample under 20 references")
    if not mappings:
        warnings.append("no explicit component mappings")
    elif not rules:
        warnings.append("legacy mapping without principle IDs; runtime trace unavailable")
    put(home,s,"coverage.json",dict(products=apps,images=len(refs),principles=sorted(rules),mapped=sorted({m["ref"] for m in mappings}),
                                   limitations=warnings,verification="host-observed",
                                   mobbinDecision=s["mobbin"],
                                   mobbin=sum(r["provider"]=="mobbin" for r in refs),
                                   domains={d:sum(r.get("domain")==d for r in refs) for d in ("direct","adjacent","outside")}))


def rate(home,s,identifier,vote,note):
    from .design import require
    require(identifier in {r["id"] for r in get(home,s,"references.json")},"unknown reference")
    require(note.strip() and len(note)<=1000,"explain the preference")
    votes=get(home,s,"preferences.json") if "preferences.json" in s["artifacts"] else {}
    votes[identifier]=dict(vote=vote,note=note,at=stamp())
    put(home,s,"preferences.json",votes)


def details(ref):
    """Bounded metadata only. Coordinates are normalized x, y, width, height."""
    from .design import fields, require
    def strings(values):
        return isinstance(values,list) and 0<len(values)<=32 and all(
            isinstance(v,str) and 0<len(v.strip())<=1000 for v in values)

    for key in ("regions","components","typography"):
        items=ref.get(key,[])
        require(isinstance(items,list) and len(items)<=64,"invalid "+key)
        for item in items:
            if key=="regions":
                fields(item,"role")
                rect=item.get("rect")
                require(isinstance(rect,list) and len(rect)==4 and
                        all(type(x) in (int,float) and 0<=x<=1 for x in rect) and
                        min(rect[2:])>0 and rect[0]+rect[2]<=1 and rect[1]+rect[3]<=1,
                        "region rect must fit normalized [x,y,width,height]")
                require(item.keys() <= {"role","rect","observed","inferred"} and strings(item.get("observed"))
                        and (item.get("inferred",[])==[] or strings(item["inferred"])),"invalid region observations")
            elif key=="components":
                fields(item,"name anatomy")
                require(item.keys()=={"name","anatomy","states","observed"} and
                        strings(item["states"]) and type(item["observed"]) is bool,"invalid component")
            else:
                fields(item,"level observed")
                require(item.keys()<={"level","observed","inferred"},"invalid typography")
                if "inferred" in item:
                    fields(item,"inferred")
    if "geometry" in ref:
        geo=ref["geometry"]
        require(isinstance(geo,dict) and type(geo.get("estimated")) is bool and
                2<=len(geo)<=20,"geometry needs estimated and measurements")
        for k,v in geo.items():
            if k!="estimated":
                require(k in ("margins","spacing","radius","padding","alignment","grid","size")
                        and isinstance(v,str) and 0<len(v.strip())<=500,"invalid geometry")


def principles(dna,ids,mappings):
    from .design import fields,identifier,require
    result={}
    items=dna.get("principles",[])
    require(isinstance(items,list) and len(items)<=100,"invalid principles")
    for p in items:
        fields(p,"id statement")
        key=identifier(p["id"])
        require(key not in result,"duplicate principle")
        for field in ("refs","applyTo"):
            values=p.get(field)
            require(isinstance(values,list) and values and all(isinstance(v,str) and v.strip() for v in values)
                    and len(values)==len(set(values)),"invalid principle "+field)
        require(set(p["refs"])<=ids,"unknown principle reference")
        result[key]=p
    if result:
        for m in mappings:
            key=m["principle"]
            require(key in result and m["ref"] in result[key]["refs"],"mapping must cite a matching principle and reference")
        require({m["principle"] for m in mappings}==set(result),"map every principle to a native decision")
    return result


def applications(home,s,items,screens,components=()):
    """Bind declared decisions to the tested route, never infer a verdict from code."""
    from .design import fields,require
    dna=get(home,s,"design-dna.json") if "design-dna.json" in s["artifacts"] else {}
    rules={p["id"]:p for p in dna.get("principles",[])}
    require(isinstance(items,list) and (items or not rules),"prototype needs principle applications")
    for item in items:
        fields(item,"principle screen decision")
        key,screen=item["principle"],item["screen"]
        require(key in rules and screen in screens,"unknown principle or untested screen")
        targets=rules[key]["applyTo"]
        if "component" in item:
            fields(item,"component")
            require(item["component"] in components and ("component" in targets or item["component"] in targets),
                    "unmapped component")
        else:
            require("screen" in targets or screen in targets,"principle does not apply to screen")
    return items


def reviewer_context(home,s):
    """Keep source observations separate from the author's rationale and scores."""
    refs=[]
    for ref in get(home,s,"references.json") if "references.json" in s["artifacts"] else []:
        safe={k:ref[k] for k in ("id","app","platform","screen","observed","regions","components","typography","geometry") if k in ref}
        if ref.get("provider")!="local":
            safe["source"]=ref.get("source")
        elif ref.get("preview") in s["artifacts"]:
            get(home,s,ref["preview"])
            safe["image"]=str(home/s["artifacts"][ref["preview"]]["path"])
        refs.append(safe)
    dna=get(home,s,"design-dna.json") if "design-dna.json" in s["artifacts"] else {}
    return dict(references=refs,principles=[{k:p[k] for k in ("id","statement","refs","applyTo")}
                                           for p in dna.get("principles",[])])


def check_comparisons(home,s,prefix,frames,comparisons):
    from .design import require
    if prefix+"mapping.json" not in s["artifacts"]:
        return
    applied=get(home,s,prefix+"mapping.json").get("applications",[])
    if not applied:
        return
    rules={p["id"]:p for p in get(home,s,"design-dna.json")["principles"]}
    needed={(x["principle"],x["screen"],x.get("component")) for x in applied}
    seen=set()
    for c in comparisons:
        key=c.get("principle")
        target=(key,frames[c["image"]]["screen"],c.get("component"))
        require(isinstance(key,str) and isinstance(c.get("component",""),str) and target in needed
                and c["ref"] in rules[key]["refs"],"comparison must cite the applied principle, screen and reference")
        seen.add(target)
    require(seen==needed,"review every applied principle on its runtime screen")
