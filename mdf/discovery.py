"""Bounded, read-only native inventory. Never execute the project's build files."""
import hashlib
import json
import os
import re
from pathlib import Path

IGNORE = {"build","target","out","vendor","vendors","node_modules","pods","carthage",
          "deriveddata","archives","sourcepackages","dist","generated","dependencies",
          "checkouts","xcuserdata","coverage","third_party","thirdparty","fastlane"}
PRIVATE = re.compile(r"secret|credential|password|tokenstore|privatekey|apikey|api[_-]key|signing|keystore|google.?service|firebase|^env(ironment)?\.|^local\.|\.pem|\.p12",re.I)
CONFIG = {"project.pbxproj","info.plist","androidmanifest.xml","build.gradle","build.gradle.kts",
          "settings.gradle","settings.gradle.kts","libs.versions.toml","package.resolved"}
MAX_SIZE = 2_000_000
MAX_FILES = 8000
RULES = {
    "states":r"(@(?:StateObject|State|EnvironmentObject|Binding|Published|Observable)\b|\b(?:rememberSaveable|remember|mutableStateOf|collectAsStateWithLifecycle|StateFlow)\b)",
    "operations":r"\b(sorted|sortedBy|sortedByDescending|filter|groupBy|toggle|mapNotNull|onChange|onReceive|onAppear|LaunchedEffect|abs)\s*[({]",
    "components":r"\b(Form|List|LazyVGrid|ScrollView|Column|LazyColumn|Row|NavigationBar|Scaffold|LabeledContent|Text|Image|Button)\s*[({]",
    "navigation":r"\b(NavigationStack|NavigationSplitView|NavigationLink|TabView|NavHost|NavController|navigate|sheet|fullScreenCover)\b",
    "accessibility":r"\b(accessibility\w+|contentDescription|semantics|clearAndSetSemantics)\b",
    "auth":r"\b(SignInWithAppleButton|LAContext|BiometricPrompt|FirebaseAuth|Login\w*|SignIn\w*)\b",
    "permissions":r"\b(NS\w+UsageDescription|android\.permission\.[A-Z_]+|requestWhenInUseAuthorization)\b",
    "localization":r"\b(LocalizedStringKey|NSLocalizedString|stringResource|localizedStringResource)\b",
    "tokens":r"\b(?:enum|struct|object|class)\s+(\w*(?:Theme|Tokens|Palette|Spacing|Typography|Colors))\b",
    "logic":r"\b(?:class|struct|actor|interface|object)\s+(\w*(?:Service|UseCase|Store|ViewModel|Repository|Manager))\b",
    "actions":r"\b(Button|Menu|Toggle|Picker|Slider|TextField|Switch|onClick|onTapGesture|onSubmit)\b",
    "minimumOS":r"\b(?:IPHONEOS_DEPLOYMENT_TARGET|minSdk(?:Version)?)\s*[= (]+\s*['\"]?(\d[\d.]*)",
    "versions":r"\b((?:SWIFT_VERSION|compileSdk|targetSdk|kotlin|composeBom|agp)\s*=?\s*['\"]?\d[\d.]*)",
}
RULES = {key:re.compile(value) for key,value in RULES.items()}


def inspect(name, content):
    hits = []
    swift = name.endswith(".swift")
    kt = name.endswith(".kt")
    current = None
    composable = False
    compose_ui = False
    for n, line in enumerate(re.sub(r"/\*.*?\*/",lambda m:"\n"*m[0].count("\n"),content,flags=re.S).splitlines(),1):
        line = line.split("//")[0][:4096]
        if not line.strip():
            continue
        def add(kind, value):
            hits.append([kind, value[:140], n])
        if swift:
            for framework in re.findall(r"^\s*import\s+(SwiftUI|UIKit)\b",line):
                add("framework",framework)
            if m:=re.search(r"\bstruct\s+(\w+)(?:<[^>]+>)?\s*:\s*(?:SwiftUI\.)?View\b",line):
                current=m[1]
                add("view",current)
                add("framework","SwiftUI")
            elif m:=re.search(r"\bstruct\s+(\w+)\s*[:{]",line):
                if not re.search(r":\s*(?:App|Scene|ViewModifier)\b",line):
                    add("models",m[1])
            for dest in re.findall(r"(?:destination\s*:\s*|NavigationLink\s*\{\s*)(\w+)\(",line):
                if current:
                    add("edges",current+" → "+dest)
        if kt:
            if current:
                for dest in re.findall(r"\bnavigate\(\s*([A-Za-z_]\w*)",line):
                    add("edges",current+" → "+dest)
            if n==1:
                add("language","Kotlin")
            if re.match(r"\s*import\s+androidx\.compose\.",line):
                add("framework","Jetpack Compose")
                if not re.match(r"\s*import\s+androidx\.compose\.runtime\.",line):
                    compose_ui=True
            if re.search(r"@(?:androidx\.compose\.runtime\.)?Composable\b",line):
                composable=True
                compose_ui=True
            if m:=re.search(r"\bfun\s+(\w+)\s*\(",line):
                if composable:
                    current=m[1]
                    add("view",m[1])
                composable=False
            if m:=re.search(r"\bdata class\s+(\w+)",line):
                add("models",m[1])
        if name.endswith((".gradle",".gradle.kts")) and re.search(r'com\.android\.(application|library)',line):
            add("platform","Android")
        if name.endswith((".gradle",".gradle.kts")) and re.search(r'\bcompose\s*=?\s*true',line):
            add("framework","Jetpack Compose")
        if (swift or kt) and current:
            for condition in re.findall(r"\bif\s*\(?([A-Za-z_][.\w]*)",line):
                add("guards",current+" → "+condition)
            for callback in re.findall(r"\bonClick\s*=\s*([a-zA-Z_]\w*)",line):
                add("callbacks",current+" → "+callback)
        if line.lstrip().startswith("import "):
            continue
        for field,rule in RULES.items():
            for match in rule.finditer(line):
                add(field,match[1])
    if kt and not compose_ui:
        # Runtime state delegates are also used by non-UI libraries.
        for hit in hits:
            if hit[:2]==["framework","Jetpack Compose"]:
                hit[1]="Compose Runtime"
    return hits


def digests(db,project):
    return {path:digest for path,digest in db.execute(
        "SELECT path,digest FROM scan WHERE project=?",(project,))}


def preview_digests(db,project,fingerprint):
    if not db.execute("SELECT 1 FROM scan WHERE project=? AND stamp LIKE '3:%' LIMIT 1",(project,)).fetchone():
        return None
    old={}
    for path,stamp,digest,hits in db.execute("SELECT path,stamp,digest,hits FROM scan WHERE project=?",(project,)):
        if not stamp.startswith("3:"):
            return None
        try:
            old[path]=(digest,json.loads(hits))
        except (ValueError,TypeError):
            return None
    if hashlib.sha256(json.dumps(old,sort_keys=True).encode()).hexdigest()!=fingerprint:
        return None
    # Assets are indexed by metadata stamps, whose leading field is the scanner version.
    return {name:("4:"+digest[2:] if digest.startswith("3:") else digest)
            for name,(digest,_) in old.items()}


def scan(root, db, project):
    facts={}
    files={}
    skipped=[]
    reused=0
    total=0
    modules={root}
    def onerror(exc):
        skipped.append("permission_denied")
    for base, dirs, names in os.walk(root,onerror=onerror,followlinks=False):
        base=Path(base)
        dirs[:]=sorted(d for d in dirs if not d.startswith(".") and d.lower() not in IGNORE
                      and not PRIVATE.search(d) and not (base/d).is_symlink())
        if any(d.endswith(".xcodeproj") for d in dirs) or {"build.gradle","build.gradle.kts"} & set(names):
            modules.add(base)
        for name in sorted(names):
            p=base/name
            low=name.lower()
            if low.startswith(".") or PRIVATE.search(name) or p.is_symlink() or not p.is_file():
                continue
            kind=None
            if low.endswith((".xcstrings",".strings")) or low=="strings.xml":
                kind="localization"
            elif low.endswith((".png",".jpg",".webp",".pdf",".svg")):
                kind="screenshots" if "screenshot" in str(p.relative_to(root)).lower() else "assets"
            elif low.endswith(".xml") and base.name.startswith("layout"):
                kind="xmlLayout"
            elif not low.endswith((".kt",".swift")) and low not in CONFIG:
                continue
            rel=p.relative_to(root).as_posix()
            if len(files)>=MAX_FILES:
                raise ValueError("scan_limit: choose a smaller module")
            st=p.stat()
            if st.st_nlink!=1:
                continue
            stamp=f"4:{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}:{st.st_ino}"
            if kind:
                files[rel]=(stamp,stamp,[[kind,name,1]])
                continue
            if st.st_size>MAX_SIZE:
                skipped.append(rel)
                continue
            total+=st.st_size
            if total>96*1024*1024:
                raise ValueError("scan_limit: choose a smaller module")
            if low.endswith(".kt"):
                stamp+=":compose-ui-v2"
            cached=db.execute("SELECT digest,hits FROM scan WHERE project=? AND path=? AND stamp=?",
                              (project,rel,stamp)).fetchone()
            if cached:
                try:
                    hits=json.loads(cached[1])
                    if isinstance(hits,list) and all(isinstance(h,list) and len(h)==3 for h in hits):
                        files[rel]=(stamp,cached[0],hits)
                        reused+=1
                        continue
                except ValueError:
                    pass
            with os.fdopen(os.open(p,os.O_RDONLY | getattr(os,"O_NOFOLLOW",0)),"rb") as stream:
                data=stream.read(MAX_SIZE+1)
            if len(data)>MAX_SIZE or p.resolve().is_relative_to(root) is False:
                raise ValueError("source changed during scan")
            files[rel]=(stamp,hashlib.sha256(data).hexdigest(),inspect(low,data.decode("utf8","replace")))
    by_module={}
    for rel,(stamp,digest,hits) in files.items():
        module=next(parent for parent in (root/rel).parents if parent in modules)
        entry=by_module.setdefault(str(module.relative_to(root)),set())
        if rel.endswith(".kt"):
            entry.add("Kotlin")
        for field,value,line in hits:
            facts.setdefault(field,[]).append(dict(value=value,file=rel,line=line))
            if field in {"framework","platform","language"}:
                entry.add(value)
            if field=="xmlLayout":
                entry.add("Android XML")
    db.execute("DELETE FROM scan WHERE project=?",(project,))
    db.executemany("INSERT INTO scan VALUES(?,?,?,?,?)",
                   ((project,k,s,d,json.dumps(h)) for k,(s,d,h) in files.items()))
    fp=hashlib.sha256(json.dumps({k:v[1:] for k,v in files.items()},sort_keys=True).encode()).hexdigest()
    return facts,{k:sorted(v) for k,v in by_module.items()},dict(files=len(files),reused=reused,skipped=skipped),fp


def profiles(root, facts, modules, options):
    values=sorted({v for group in modules.values() for v in group})
    targets=[v for v in ("SwiftUI","Jetpack Compose") if v in values]
    classification="native" if targets else "unknown" if modules else "greenfield"
    screens=[h for h in facts.get("view",[]) if re.search(r"(View|Screen|Page|Route|Sheet|Dialog)$",h["value"])]
    constraints={k:facts.get(k,[]) for k in ("minimumOS","versions","permissions","localization","accessibility","auth","assets","screenshots")}
    brief=options.get("brief") or "unknown"
    groups={}
    for view in facts.get("view",[]):
        group=groups.setdefault(view["file"],[])
        group.append(dict(view=view,signals=[]))
    for key in ("actions","states","components","guards","operations","callbacks","navigation"):
        for event in facts.get(key,[]):
            parent=next((row for row in reversed(groups.get(event["file"],[])) if row["view"]["line"]<=event["line"]),None)
            if parent:
                parent["signals"].append(dict(kind=key,**event))
    result={
        "framework-profile.json":dict(classification=classification,modules=modules,targets=targets,
            evidence=facts.get("framework",[])+facts.get("platform",[]),versions=constraints["versions"]),
        "product-profile.json":dict(name=root.name,request=options,signals=values,
            inference=[s["value"] for s in screens],assumptions=[],unknown=["audience","confirmed journeys","business rules"]),
        "screen-inventory.json":dict(candidateGroups=groups,grouping="inferred by declaration order",candidates=screens,views=facts.get("view",[]),navigation=facts.get("navigation",[])),
        "user-journeys.json":dict(candidateTransitions=facts.get("edges",[]),confirmed=[]),
        "feature-map.json":{k:facts.get(k,[]) for k in ("actions","models","logic","tokens","xmlLayout","states","guards","operations","callbacks","components")},
        "design-constraints.json":constraints,
    }
    names=", ".join(s["value"] for s in screens) or "unknown"
    result["product-brief.md"]=f"# {root.name}\n\nRequest: {brief}\n\nTarget signals: {', '.join(values) or classification}\n\nInferred screens: {names}\n\nAudience and end-to-end journeys require confirmation.\n"
    result["existing-design-audit.md"]=("# Static inventory\n\nNo runtime or visual claims. Confirm every candidate against source.\n\n"+
        "\n".join(f"- {k}: {len(v)} signals" for k,v in facts.items())+"\n\n"+
        ("Rebrand: preserve behavior only unless the user requested specific brand elements." if options["intent"]=="rebrand" else "Check existing brand and platform conventions.")+"\n")
    if classification=="greenfield":
        result["product-profile.json"]["assumptions"].append("Requested platform is a design target only")
    for key in ("edges","guards","callbacks","operations","states"):
        for hit in facts.get(key,[])[:25]:
            result["product-brief.md"]+=f"\n- {key} · {hit['value']} ({hit['file']} L{hit['line']})"
    return result
