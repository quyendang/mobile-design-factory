import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from . import workflow, preferences, mobbin, taste, identity, consistency
import zipfile
from .backup import backup,restore

from . import VERSION, discovery, doctor, design, native, quality, studio
from .storage import connect, current, get, memory, new, put, save, stamp, transaction

START=("init","analyze","design","feature","rebrand","redesign","improve","inspect")


def parser():
    p=argparse.ArgumentParser(prog="mdf")
    p.add_argument("--version",action="version",version=VERSION)
    sub=p.add_subparsers(dest="cmd",required=True)
    def command(name):
        q=sub.add_parser(name)
        q.add_argument("--project",type=Path,default=Path.cwd())
        return q
    command("doctor").add_argument("--active",action="store_true")
    for name in START:
        q=command(name)
        q.add_argument("--mode",choices=["auto","guided","quick"])
        q.add_argument("--brief")
        q.add_argument("--audience")
        q.add_argument("--screen")
        q.add_argument("--count",type=int,choices=range(1,7))
        q.add_argument("--framework",choices=["swiftui","compose"])
        q.add_argument("--platforms",nargs="+",choices=["ios","android"],help="default: both for a new app or a project with both")
        q.add_argument("--budget",type=int)
        q.add_argument("--rounds",type=int,choices=range(4))
        q.add_argument("--consistency",action="store_true",default=None,help="require cross-screen creative review")
        q.add_argument("--finalist-review",action="store_true",default=None,help="lock the initial selection and compare two finalists separately")
        q.add_argument("--selection-review",action="store_true",default=None,help="separate visual and task scores and retain conflicting finalists")
        q.add_argument("--individual-review", action="store_true", default=None, help="review each creative direction before comparing")
        q.add_argument("--identity",action="store_true",default=None,help="plan product identity after UX selection")
        q.add_argument("--directions",type=int,choices=range(1,5))
        q.add_argument("--seconds",type=int)
        q.add_argument("--new",action="store_true")
    for name in ("status","next","pause","resume","cancel","retry","history","edit"):
        command(name).add_argument("--json",action="store_true")
    q=command("direction")
    q.add_argument("--json",action="store_true")
    q.add_argument("--choose",help="auto or quick: pick a rendered direction")
    q.add_argument("--reason")
    command("identity")
    command("directions")
    command("compare").add_argument("--packet",action="store_true")
    command("rerun").add_argument("target")
    command("extend").add_argument("--seconds",type=int,required=True)
    q=command("finish")
    q.add_argument("--remember")
    q.add_argument("--handoff",action="store_true")
    for name in ("research","references","concepts","combine","constraints","prefer"):
        command(name)
    command("calibration")
    q=command("taste")
    q.add_argument("op",choices=["show","save","confirm"],help="save reads {likedApps, traits} on stdin; confirm only on the user's approval")
    q.add_argument("--ids",nargs="+",help="trait ids, or all")
    q=command("mobbin")
    q.add_argument("operation",choices=["check","skip"],help="Check via the active MCP host, or explicitly skip this research")
    q.add_argument("--result",choices=mobbin.RESULTS,help="Observed MCP result from the active host")
    q.add_argument("--run")
    q.add_argument("--revision",type=int)
    q.add_argument("--confirmed",action="store_true",help="The user explicitly chose other sources")
    q=command("rate")
    q.add_argument("reference")
    q.add_argument("vote",choices=("like","dislike","neutral"))
    q.add_argument("--note",required=True)
    q=command("prototype")
    q.add_argument("--test-path",type=int,nargs="+")
    q.add_argument("--tokens",action="store_true",help="read JSON on stdin")
    q.add_argument("--calibrate",metavar="REF",help="one Creative screen for Studio comparison")
    q.add_argument("--direction",help="render one explored direction (creative only)")
    q.add_argument("--engine",choices=["structured","creative"],default="structured",
                   help="creative reads {files, journey, controls} JSON on stdin")
    q=command("check")
    q.add_argument("--packet",action="store_true")
    q.add_argument("--image")
    q.add_argument("--rect",nargs=4,type=int)
    q=command("refine")
    q.add_argument("--gradle-workflow")
    q.add_argument("--run",required=True)
    q.add_argument("--revision",type=int,required=True)
    q.add_argument("--tokens",action="store_true")
    q.add_argument("--avd-home",type=Path)
    q.add_argument("--avd")
    q.add_argument("--port",type=int,default=5588)
    command("variant")
    q=command("render")
    build=q.add_mutually_exclusive_group()
    build.add_argument("--apk-sha256")
    build.add_argument("--gradle-workflow")
    q.add_argument("--window",choices=["default","compact","expanded"],default="default")
    q.add_argument("--avd-home",type=Path)
    q.add_argument("--avd")
    q.add_argument("--port",type=int,default=5588)
    q.add_argument("--os",choices=["18.6","27.0","27.1"],default="18.6")
    q.add_argument("--device",choices=["iPhone-16-Pro","iPhone-16e","iPhone-Duo"])
    q.add_argument("--theme",choices=["light","dark"],default="light")
    q.add_argument("--locale",choices=["vi_VN","en_US"],default="vi_VN")
    q.add_argument("--font",choices=["large","extra-extra-large","accessibility-large"],default="large")
    for name in ("critique","audit"):
        command(name)
    command("revise").add_argument("--manual",action="store_true")
    q=command("feedback")
    q.add_argument("--revision",type=int,required=True)
    q.add_argument("--note",required=True)
    q.add_argument("--kind",choices=["comment","reject","revision"],default="comment")
    q=command("review")
    q.add_argument("--port",type=int,default=0)
    q.add_argument("--no-open",action="store_true",help="print the link instead of opening the browser")
    command("export").add_argument("--redact",action="store_true")
    command("cache").add_argument("--purge",action="store_true")
    command("backup")
    command("restore").add_argument("archive",type=Path)
    q=command("select")
    q.add_argument("--concept",required=True)
    q.add_argument("--reason",required=True)
    q=command("approve")
    q.add_argument("phase")
    q.add_argument("--run",required=True)
    q.add_argument("--revision",type=int,required=True)
    q.add_argument("--reason",required=True)
    q.add_argument("--concept")
    q.add_argument("--direction")
    q=command("memory")
    q.add_argument("op",choices=["save","edit","delete","promote","profile","find","export","import","enable","disable"])
    q.add_argument("--confirm",action="store_true")
    q.add_argument("--image")
    q.add_argument("--component")
    q.add_argument("--verdict",choices=["approved","rejected"])
    q.add_argument("--rating",type=float)
    q.add_argument("--scope",choices=["global","project"],default="project")
    q.add_argument("--note",default="")
    q.add_argument("--tags",default="")
    q.add_argument("--id")
    q.add_argument("--kind",choices=["explicit","inferred","temporary"],default="explicit")
    return p,command


def analyze(db,home,root,state):
    pid=state["projectId"]
    # The Preview scanner hashed its own findings as well as the file digests.
    # Only refresh a pristine brief in place when we can prove the inputs match.
    legacy=None
    if (state["phase"]=="brief" and not state.get("approvals") and
            "research-plan.json" not in state["artifacts"] and state.get("fingerprint")):
        legacy=discovery.preview_digests(db,pid,state["fingerprint"])
    facts,modules,metrics,fp=discovery.scan(root,db,pid)
    opts=state["options"]
    if state.get("fingerprint") and state["fingerprint"]!=fp:
        if legacy and not metrics["skipped"] and legacy==discovery.digests(db,pid):
            metrics["previewBriefRefreshed"]=True
        else:
            state=new(pid,opts)
    profiles=discovery.profiles(root,facts,modules,opts)
    for key,value in profiles.items():
        put(home,state,key,value)
    fw=profiles["framework-profile.json"]
    state.update(fingerprint=fp,targets=fw["targets"],classification=fw["classification"])
    if opts["intent"]=="inspect":
        state.update(phase="inspected",status="completed")
    elif state["phase"]=="analysis":
        state["phase"]="brief" if opts["mode"]=="guided" else "research"
        state["status"]="awaiting_approval" if state["phase"]=="brief" else "pending"
    return state,metrics


def execute(a,db,home,root):
    command=a.cmd
    pid,s=current(db,root,command in START)
    extra={}
    start=time.monotonic()
    before=json.dumps(s,sort_keys=True)
    if command in START:
        opts=dict(mode="guided",intent="design",brief="",count=3,screen="",framework=None)
        if s and not a.new:
            opts.update(s["options"])
        if command not in ("init","analyze"):
            opts["intent"]=command
        opts.update({k:v for k,v in vars(a).items() if (k in opts or k in ("rounds","seconds","budget","audience","directions","identity","consistency","platforms","individual_review","selection_review","finalist_review")) and v is not None})
        if opts.get("finalist_review"):
            opts["selection_review"]=True
        if opts.get("selection_review"):
            opts["individual_review"]=True
        if a.mode is None and a.screen and command in ("design","redesign","improve") and (not s or a.new):
            opts["mode"]="quick"
        switched=bool(s and not a.new and a.mode and a.mode!=s["options"]["mode"])
        if a.count is None and (not s or a.new or switched):
            opts["count"]=workflow.MODES[opts["mode"]]["concepts"]
        if switched:
            extra["modeChanged"]=dict(previous=s["options"]["mode"],current=opts["mode"],newRun=True)
        elif a.mode is None and opts["mode"]=="quick" and a.screen and (not s or a.new):
            extra["modeChanged"]=dict(previous=None,current="quick",newRun=True,reason="--screen without --mode")
        if not 1<=opts.get("budget",1)<=(workflow.MODES["quick"]["references"] if opts["mode"]=="quick" else 200) or not 1<=opts.get("seconds",1800)<=86400:
            raise ValueError("invalid research or time budget")
        if not s or a.new or opts!=s["options"]:
            s=new(pid,opts)
            s["directionPolicy"]=1
            s["tastePolicy"]=3
            s["platformPolicy"]=1
            s["creativePolicy"]=1
        if command=="init" and s["revision"]:
            return s,{}
        if command!="init":
            if s["status"] in {"cancelled","paused"}:
                raise ValueError("resume paused work or use --new")
            s,extra["scan"]=analyze(db,home,root,s)
    elif command in ("status","next"):
        return s,{}
    elif command=="compare" and a.packet:
        from . import explore
        packet=explore.packet(home,s)
        if packet.get("stage")=="finalists":
            return s,packet
        identity.review(home,s,packet)
        examples=taste.examples(db,home,s,packet["frames"])
        if examples:
            packet["tasteExamples"]=examples
        return s,packet
    elif command=="check":
        from . import evidence
        frames=evidence.batch(home,s)
        extra["screens"]=frames
        extra["signals"]=quality.signals(quality.source_of(home,s,f"v{s['version']}-"))
        extra["designDimensions"]=list(quality.DESIGN)
        if "directions.json" in s["artifacts"]:
            extra["neutrality"]=get(home,s,"directions.json").get("neutrality",[])
        if a.packet:
            examples=taste.examples(db,home,s,frames)
            if examples:
                extra["tasteExamples"]=examples
            extra["brief"]=s["options"].get("brief","")
            extra["platform"]=s["framework"]
            identity.review(home,s,extra)
            from . import surfaces
            extra["marginColors"]={key:value for key in frames
                                   if (value:=surfaces.sample(get(home,s,key)))}
            pairs=consistency.comparisons(home,s,frames)
            if pairs:
                extra["consistency"]=pairs
            extra["images"]={name:str(home/s["artifacts"][name]["path"]) for name in frames}
            key=f"v{s['version']}-journey.json"
            if key in s["artifacts"]:
                extra["journey"]=get(home,s,key)
            from .research import reviewer_context
            extra.update(reviewer_context(home,s))
            mapping=f"v{s['version']}-mapping.json"
            bindings=get(home,s,mapping).get("applications",[]) if mapping in s["artifacts"] else []
            extra["applications"]=[{k:v for k,v in item.items() if k in ("principle","screen","component")} for item in bindings]
        if a.image or a.rect:
            extra["sample"]=evidence.probe(home,frames,s,a.image,a.rect)
        return s,extra
    elif command=="history":
        rows=db.execute("""SELECT e.run,e.at,e.action,json_extract(e.state,'$.revision') revision,
            json_extract(e.state,'$.phase') phase FROM events e JOIN runs r ON r.id=e.run
            WHERE r.project=? ORDER BY e.rowid DESC LIMIT 100""",(pid,))
        return s,{"history":list(map(dict,rows))}
    elif command=="memory":
        if a.op in {"disable","enable"}:
            db.execute("CREATE TABLE IF NOT EXISTS optout(project TEXT PRIMARY KEY)")
            if a.op=="disable":
                db.execute("INSERT OR IGNORE INTO optout VALUES(?)",(pid,))
            else:
                db.execute("DELETE FROM optout WHERE project=?",(pid,))
            return s,{"memory":a.op}
        if a.op not in {"delete","export"} and db.execute("SELECT 1 FROM sqlite_master WHERE name='optout'").fetchone() and db.execute("SELECT 1 FROM optout WHERE project=?",(pid,)).fetchone():
            raise ValueError("memory disabled")
        if a.op=="profile":
            return s,{"memory":taste.profile(root,taste.guidance(db,home,s),home)}
        if a.op=="promote":
            return s,{"memory":taste.promote(db,pid,a.id,a.confirm)}
        if a.scope=="global" and a.op in ("save","edit","import"):
            raise ValueError("use memory promote --id PROJECT_NOTE --confirm")
        if a.op=="import":
            return s,{"memory":preferences.restore_notes(db,pid,a.scope,design.payload(),home)}
        if a.op in ("save","edit"):
            preferences.validate(a.note,a.tags,a.kind)
        if any(v is not None for v in (a.image,a.verdict,a.component,a.rating)):
            design.require(a.op=="save" and a.confirm and a.kind=="explicit" and a.image,
                           "visual save requires --image and --confirm")
            return s,{"memory":taste.save(db,home,s,a.note,a.image,a.component,a.verdict,rating=a.rating,tags=a.tags)}
        if a.op=="edit":
            row=db.execute("SELECT * FROM memory WHERE scope=? AND id=?",(pid,a.id)).fetchone()
            if row and row["context"]:
                design.require(a.kind=="explicit" and not a.tags.startswith("token:"),"invalid visual edit")
                a.tags=a.tags or row["tags"]
        return s,{"memory":memory(db,pid,a.op,a.scope,a.note,a.tags,a.kind,a.id)}
    elif command=="cancel":
        s["status"]="cancelled"
    elif s["status"]=="cancelled":
        raise ValueError("cancelled, use analyze --new")
    elif command=="pause":
        if s["status"]=="paused":
            return s,{}
        s["beforePause"]=s["status"]
        s["status"]="paused"
    elif command in {"resume","retry"}:
        if s["status"]=="paused":
            s["status"]=s.pop("beforePause")
        if s["phase"]=="analysis" or "fingerprint" in s:
            s,extra["scan"]=analyze(db,home,root,s)
        for name in s["artifacts"]:
            get(home,s,name)
        if s["status"]=="failed":
            s["status"]="pending"
            s["blockers"]=[]
    elif command=="extend":
        design.require(0<a.seconds<=86400,"extend by 1..86400 active seconds")
        s["options"]["seconds"]=s["options"].get("seconds",1800)+a.seconds
    elif s["status"]=="paused":
        raise ValueError("paused, run resume")
    else:
        if command not in ("feedback","approve","finish"):
            workflow.check(s)
        # A finished run only re-exports its stored artifacts, so later code changes do not block it.
        if not (command=="finish" and s["phase"]=="done") and s.get("fingerprint")!=discovery.scan(root,db,pid)[3]:
            raise ValueError("inputs changed, resume to analyze again")
        if command in ("prototype","directions","direction","variant"):
            design.require(not identity.pending(s),"submit identity before visual design")
        if command=="approve":
            if a.run!=s["runId"] or a.revision!=s["revision"] or a.phase!=s["phase"] or not a.reason.strip():
                raise ValueError("stale approval or missing reason")
            for name in s["artifacts"]:
                get(home,s,name)
            s["approvals"].append(dict(phase=a.phase,revision=a.revision,reason=a.reason,at=stamp(),concept=a.concept or s.get("selected"),checkpoint=workflow.digest(s)))
        if command=="approve" and a.phase=="brief":
            s.update(phase="research",status="pending")
        elif command=="approve" and a.phase=="board":
            s.update(phase="concepts",status="pending")
        elif command=="mobbin":
            mobbin.handle(a,s)
        elif command=="rate":
            from .research import rate
            rate(home,s,a.reference,a.vote,a.note)
        elif command=="rerun":
            workflow.reset(s,a.target)
        elif command=="edit":
            workflow.edit(home,s,design.payload())
        elif command=="compare":
            from . import explore
            explore.review(home,s,design.payload())
            if "direction-selection.json" in s["artifacts"]:
                extra["selectionReview"]=get(home,s,"direction-selection.json")
            if "direction-final.json" in s["artifacts"]:
                extra["finalReview"]=get(home,s,"direction-final.json")
        elif command=="identity":
            data=design.payload()
            tasks=set()
            if taste.enabled(db,pid):
                try:
                    profile=taste.profile(root,[],home)
                    tasks={h["task"] for h in profile.get("hypotheses",[])}
                except (ValueError,OSError):
                    extra["tasteWarning"]="Invalid taste profile, continue without hypotheses."
            identity.submit(home,s,data,workflow.mode(s)["directions"],tasks)
        elif command=="directions":
            from . import explore
            traits=taste.confirmed(root,home) if s.get("tastePolicy",0)>=3 and taste.enabled(db,pid) else set()
            explore.submit(home,s,design.payload(),s["options"].get("directions") or workflow.MODES[s["options"]["mode"]]["directions"],db,traits)
            extra["neutrality"]=get(home,s,"directions.json")["neutrality"]
        elif command=="direction" and a.choose:
            from . import explore, intent
            design.require(not intent.user_decides(s),"the user chooses the direction: approve direction --direction ID after they decide")
            explore.choose(home,s,a.choose,a.reason or "",method="select",db=db)
        elif command=="direction":
            design.require(s["phase"]=="prototype" and not s.get("exploration"),"select concept first or finish exploration")
            direction=design.payload()
            design.fields(direction,"hierarchy typography palette imagery motion")
            put(home,s,"direction.json",direction)
            if s["options"]["mode"]=="guided":
                s.update(phase="direction",status="awaiting_approval")
        elif command=="approve" and a.phase=="direction" and a.direction:
            from . import explore
            explore.choose(home,s,a.direction,a.reason,method="approve",db=db)
        elif command=="approve" and a.phase=="direction":
            design.require(not s.get("exploration"),"choose one explored direction with --direction ID")
            s.update(phase="prototype",status="pending",directionApproved=True)
        elif command=="constraints":
            from . import intent
            intent.constraints(home,s,design.payload())
        elif command=="prefer":
            from . import intent
            intent.prefer(home,s,design.payload())
        elif command=="finish" and s["phase"]=="done":
            design.require(a.handoff and not a.remember,"run already finished, only --handoff can be added")
            from . import handoff
            extra.update(handoff.approved(home,s,root))
        elif command=="finish":
            design.require(s["phase"]=="approved","approval required")
            if a.remember:
                design.require(not db.execute("SELECT 1 FROM optout WHERE project=?",(pid,)).fetchone(),"memory disabled")
                s["memoryDecision"]=memory(db,pid,"save","project",a.remember,s["selected"])["id"]
            else:
                s["memoryDecision"]="skip"
            if a.handoff:
                from . import handoff
                extra.update(handoff.approved(home,s,root))
            s.update(phase="done",status="completed")
            extra["simulatorsRemoved"]=len(native.cleanup(s["runId"]))
        elif command=="variant":
            native.variant(home,s)
        elif command=="prototype":
            design.require(a.calibrate is None or (a.calibrate and a.engine=="creative" and not a.direction),
                           "use --calibrate REF with --engine creative only")
            design.require(s.get("directionApproved") is not False or a.direction or a.calibrate,"guided needs an approved visual direction, submit mdf direction first")
            design.require(not (s.get("exploration") or {}).get("pending") or a.direction,"render the pending directions first")
            design.require(not a.direction or a.engine=="creative","directions need the creative engine")
            if a.engine=="creative":
                design.require(not a.tokens and a.test_path is None,"creative takes files and journey, not tokens or --test-path")
                if s.get("directionPolicy") and workflow.mode(s)["directions"]>1 and not (a.direction or a.calibrate):
                    design.require(s.get("chosenDirection"),"render and compare directions before the full creative prototype")
                native.creative(home,s,design.payload(),a.direction,a.calibrate)
            else:
                design.require(not consistency.enabled(s),"consistency needs --engine creative")
                updates=design.payload() if a.tokens else {}
                if not s.get("version"):
                    updates=preferences.apply(preferences.recall(db,pid,s["options"]["mode"]=="quick"),updates)
                native.prototype(home,s,updates,a.test_path)
        elif command in ("critique","audit","feedback","revise") or (command=="approve" and a.phase=="review"):
            quality.quality(a,home,s)
            if command=="approve":
                from . import handoff
                extra.update(handoff.approved(home,s,root))
            if taste.enabled(db,pid) and (command=="feedback" or command=="approve"):
                extra["memorySuggestion"]=dict(scope="project",image=f'v{s["version"]}-screen.png',
                    verdict="approved" if command=="approve" else "rejected" if a.kind=="reject" else None,
                    note=a.reason if command=="approve" else a.note,requiresConfirmation=True)
        else:
            design.handle(a,home,s)
    if before!=json.dumps(s,sort_keys=True):
        workflow.elapsed(s,start)
        save(db,s,command)
    return s,extra


def run(a):
    root=a.project.expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError("project must be a directory")
    if a.cmd=="doctor":
        return doctor.report(root,a.active)
    home=Path(os.environ.get("MDF_HOME","~/.mobile-design-factory")).expanduser().resolve()
    if home.is_relative_to(root) or root.is_relative_to(home):
        raise ValueError("choose a separate MDF_HOME outside the project")
    if a.cmd=="restore":
        return restore(a.archive,home)
    db=connect(home)
    try:
        if a.cmd=="calibration":
            from .intent import calibration
            return calibration(db)
        if a.cmd=="taste":
            if a.op=="save":
                return taste.save_traits(root,home,design.payload())
            if a.op=="confirm":
                design.require(a.ids,"name the trait ids the user approved, or all")
                return taste.confirm_traits(root,home,a.ids)
            path,_=taste.taste_path(root,home)
            return dict(path=str(path),**taste.profile(root,[],home))
        if a.cmd=="refine":
            state=quality.refine(a,db,home,root)
            return {**state,"home":str(home),"workflow":workflow.describe(state)}
        if a.cmd=="render":
            from .maintenance import render_unlocked
            state=render_unlocked(a,db,home,root)
            return {**state,"home":str(home),"workflow":workflow.describe(state)}
        if a.cmd=="cache":
            from .maintenance import usage
            with transaction(db):
                return usage(db,home,root,a.purge)
        if a.cmd=="backup":
            return backup(home,db)
        if a.cmd in ("review","export"):
            pid,s=current(db,root)
            if a.cmd=="export":
                dest=studio.export(home,db,pid,a.redact)
                return dict(schemaVersion=1,path=str(dest))
            if not 0<=a.port<=65535:
                raise ValueError("invalid port")
            with studio.server(home,pid,a.port) as http:
                print(json.dumps(dict(url=http.url)),flush=True)
                if not a.no_open:
                    import webbrowser
                    webbrowser.open(http.url)
                try:
                    http.serve_forever()
                except KeyboardInterrupt:
                    return dict(status="stopped")
        with transaction(db):
            state,extra=execute(a,db,home,root)
            if a.cmd in ("compare","check") and a.packet:
                return extra
            if a.cmd in START+("resume","next","status"):
                if identity.pending(state):
                    extra["identityContext"]=identity.context(home,state,workflow.mode(state)["directions"])
                extra["preferences"]=taste.guidance(db,home,state)
                if taste.enabled(db,state["projectId"]):
                    try:
                        profile=taste.profile(root,extra["preferences"],home)
                        if any(profile.values()):
                            profile["matchedReferences"]=taste.observed_matches(home,state,profile["likedApps"])
                            extra["taste"]=profile
                    except (ValueError,OSError):
                        extra["tasteWarning"]="Invalid taste file. Check MDF_TASTE_FILE, .mdf/taste.json or taste.json in MDF_HOME."
        if a.cmd=="memory" and a.op=="export":
            return {"schemaVersion":1,**extra}
        return {**state,**extra,"home":str(home),"workflow":workflow.describe(state)}
    finally:
        db.close()


def main():
    os.umask(0o077)
    if sys.version_info<(3,12):
        sys.exit("MDF requires Python 3.12+")
    p,command=parser()
    a=p.parse_args()
    try:
        result=run(a)
        print(json.dumps(result,ensure_ascii=False,allow_nan=False))
        if result.get("status")=="failed":
            sys.exit(1)
    except (ValueError,TypeError,KeyError,sqlite3.Error,OSError,zipfile.BadZipFile,IndexError) as exc:
        print(json.dumps(dict(schemaVersion=1,status="blocked",blockers=[str(exc)]),ensure_ascii=False))
        sys.exit(2)
