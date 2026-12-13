"""Validate declarative component overrides before passing them as data to SwiftUI."""
import re
from .design import fields,require

DEFAULT=dict(light="#195F55",dark="#86E4C5",space=22,row=14,symbol="circle",reset="Start over",
             brand="",typeface="default",radius=16,components={},
             surface=["#FFFFFF","#131516"],ink=["#192324","#F4F8F7"],secondary=["#485958","#BDD0CC"],
             negative=["#AA3846","#FF9D9A"])
ROLES=("surface","ink","secondary","accent","negative")


def luminance(hex_value):
    rgb=[int(hex_value[i:i+2],16)/255 for i in (1,3,5)]
    linear=[x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in rgb]
    return sum(x*w for x,w in zip(linear,(.2126,.7152,.0722)))


def contrast(foreground,background):
    a,b=sorted(map(luminance,(foreground,background)))
    return (b+.05)/(a+.05)


def resolve(flow,previous,updates):
    require(isinstance(updates,dict) and updates.keys()<=DEFAULT.keys(),"unsupported token")
    t={**DEFAULT,**previous,**updates}
    for key,lo,hi in (("space",12,40),("row",4,26),("radius",0,28)):
        require(type(t[key]) is int and lo<=t[key]<=hi,"invalid "+key)
    require(re.fullmatch("[a-z0-9.]{1,60}",t["symbol"]) and re.fullmatch(r"[\w .-]{1,50}",t["reset"]),"invalid label or symbol")
    require(isinstance(t["brand"],str) and len(t["brand"])<=45,"invalid brand")
    require(t["typeface"] in ("default","rounded","serif"),"invalid typeface")
    colors={k:(t["light"],t["dark"]) if k=="accent" else t[k] for k in ROLES}
    for pair in colors.values():
        require(isinstance(pair,(list,tuple)) and len(pair)==2 and
                all(re.fullmatch("#[a-fA-F0-9]{6}",item) for item in pair),"expected light/dark sRGB pair")
    ratios={k:[round(contrast(c,b),2) for c,b in zip(v,t["surface"])] for k,v in colors.items() if k!="surface"}
    require(all(min(pair)>=4.5 for pair in ratios.values()),"text contrast below 4.5 against surface")
    nodes={n["id"]:n for n in flow["screens"]}
    overrides=t["components"]
    require(isinstance(overrides,dict) and overrides.keys()<=nodes.keys(),"unknown screen override")
    require(all(isinstance(component,dict) for component in overrides.values()),"invalid screen specification")
    for key,spec in overrides.items():
        require(isinstance(spec,dict) and spec.keys()<={"header","row","values","unit","caption","symbol","metrics","sectionTitle","navigationTitle","presentation"},"unknown component")
        h=spec.get("header","none")
        row=spec.get("row","standard")
        require(h in ("none","landscape","balance","grove","value") and row in ("standard","rank","duration","compare","primary"),"unsupported component")
        mode=spec.get("presentation")
        if mode is not None:
            require(nodes[key]["layout"]=="result" and mode in ("saved","inspection"),"unsupported presentation")
            parents=[n for n in nodes.values() if any(a["to"]==key for a in n["actions"])]
            require(parents and "navigationTitle" not in spec,"invalid sheet target")
            if mode=="saved":
                require(all(overrides.get(n["id"],{}).get("row")=="primary"
                        and overrides.get(n["id"],{}).get("metrics") for n in parents),"missing route detail")
            else:
                require(h=="value" and all(n==flow["screens"][0] and overrides.get(n["id"],{}).get("row")!="primary" for n in parents),"expected value detail from root")
        if row=="primary":
            require(len(nodes[key]["actions"])==1,"expected one primary action")
        if "metrics" in spec:
            require(isinstance(spec["metrics"],list) and 1<=len(spec["metrics"])<=3,"one to three metrics required")
            for metric in spec["metrics"]:
                fields(metric,"icon label value")
                require(re.fullmatch("[a-z0-9.]{1,60}",metric["icon"]) and
                        metric["value"] in nodes[key].get("body",""),"unverified metric")
            require(len({m["label"] for m in spec["metrics"]})==len(spec["metrics"]),"duplicate metric")
        if h=="value":
            require("\n" in nodes[key].get("body",""),"expected value and explanation")
        if "symbol" in spec:
            require(re.fullmatch("[a-z0-9.]{1,60}",spec["symbol"]),"invalid override icon")
        for field in ("unit","caption","sectionTitle","navigationTitle"):
            if field in spec:
                fields(spec,field)
        if h=="balance" or row in ("duration","rank"):
            values=spec.get("values")
            require(isinstance(values,list) and len(values)==len(nodes[key]["actions"]) and
                    all(type(v)==int and abs(v)<=1000000 for v in values),"one integer per action required")
            if row=="duration":
                require(all(0<v<=60 for v in values),"duration range is 1..60")
            if h=="balance":
                require(1<=len(values)<=6,"signed chart supports 1..6 actions")
                fields(spec,"unit")
                require(len({a["label"] for a in nodes[key]["actions"]})==len(values),"duplicate category in chart")
            for a,v in zip(nodes[key]["actions"],values):
                literal=a["label"] if row=="duration" else a.get("detail","")
                require(literal.split() and literal.split()[0].replace("−","-").lstrip("+")==str(v),
                        "metric does not match its visible label")
    spec=dict(primitives=dict(colors=colors,space=t["space"],row=t["row"],radius=t["radius"]),
              semantic=dict(background="surface",text="ink",supporting="secondary",action="accent",loss="negative"),
              typography=dict(heading=t["typeface"]+" largeTitle",text="body",metric="monospacedDigit"),
              components=overrides,contrastOnSurface=ratios,
              states=["normal","pressed","destination","result"],platform="SwiftUI")
    return t,spec
