"""Plan generic queries locally. Only the host opens external references."""
from .storage import get,put,stamp

DOMAINS=[
    ({"scoreinput","scorekeeper","scorecard","nhập điểm","ghi điểm","cộng điểm"},"multiplayer scorekeeper","round score entry and ranking","split expense amount entry"),
    ({"workout","fitness","buổi tập","bài tập","cardio"},"workout","exercise selection and session setup","timer presets and quick start"),
    ({"route","trail","hike","walk","tuyến","đi bộ"},"walking routes","trip duration filters","public transport options"),
    ({"portfolio","holding","ledger","danh mục","impact"},"portfolio","ranked contributions","activity summaries"),
    ({"task","reminder","quá hạn","deadline","công việc"},"task manager","reschedule overdue item","calendar agenda")
]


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
        dict(domain="platform",query=f"{platform} accessibility {pattern} design guidance")],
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
    apps=sorted({r["app"] for r in refs if r["kind"]=="product"})
    warnings=[]
    if len(apps)<2:
        warnings.append("single product")
    if s["options"]["mode"]!="quick" and len(refs)<20:
        warnings.append("focused sample under 20 references")
    if not mappings:
        warnings.append("no explicit component mappings")
    put(home,s,"coverage.json",dict(products=apps,images=len(refs),mapped=sorted({m["ref"] for m in mappings}),
                                   limitations=warnings,verification="host-observed",
                                   mobbinDecision=s["mobbin"],
                                   mobbin=sum(r["provider"]=="mobbin" for r in refs)))


def rate(home,s,identifier,vote,note):
    from .design import require
    require(identifier in {r["id"] for r in get(home,s,"references.json")},"unknown reference")
    require(note.strip() and len(note)<=1000,"explain the preference")
    votes=get(home,s,"preferences.json") if "preferences.json" in s["artifacts"] else {}
    votes[identifier]=dict(vote=vote,note=note,at=stamp())
    put(home,s,"preferences.json",votes)
