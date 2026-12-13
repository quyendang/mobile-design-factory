import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from . import workflow, preferences, mobbin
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
        q.add_argument("--budget",type=int)
        q.add_argument("--rounds",type=int,choices=range(4))
        q.add_argument("--seconds",type=int)
        q.add_argument("--new",action="store_true")
    for name in ("status","next","pause","resume","cancel","retry","history","edit","direction"):
        command(name).add_argument("--json",action="store_true")
    command("rerun").add_argument("target")
    command("extend").add_argument("--seconds",type=int,required=True)
    q=command("finish")
    q.add_argument("--remember")
    q.add_argument("--handoff",action="store_true")
    for name in ("research","references","concepts","combine"):
        command(name)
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
    q=command("check")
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
    q.add_argument("--os",choices=["18.6","27.1"],default="18.6")
    q.add_argument("--device",choices=["iPhone-16-Pro","iPhone-16e","iPhone-Duo"])
    q.add_argument("--theme",choices=["light","dark"],default="light")
    q.add_argument("--locale",choices=["vi_VN","en_US"],default="en_US")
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
    q=command("memory")
    q.add_argument("op",choices=["save","edit","delete","find","export","import","enable","disable"])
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
        opts.update({k:v for k,v in vars(a).items() if (k in opts or k in ("rounds","seconds","budget","audience")) and v is not None})
        if a.mode is None and a.screen and command in ("design","redesign","improve") and (not s or a.new):
            opts["mode"]="quick"
        if opts["mode"]=="quick" and a.count is None and (not s or a.new or a.mode):
            opts["count"]=1
        if not 1<=opts.get("budget",1)<=(5 if opts["mode"]=="quick" else 200) or not 1<=opts.get("seconds",1800)<=86400:
            raise ValueError("invalid research or time budget")
        if not s or a.new or opts!=s["options"]:
            s=new(pid,opts)
        if command=="init" and s["revision"]:
            return s,{}
        if command!="init":
            if s["status"] in {"cancelled","paused"}:
                raise ValueError("resume paused work or use --new")
            s,extra["scan"]=analyze(db,home,root,s)
    elif command in ("status","next"):
        return s,{}
    elif command=="check":
        from . import evidence
        frames=evidence.batch(home,s)
        extra["screens"]=frames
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
        if a.op=="import":
            return s,{"memory":preferences.restore_notes(db,pid,a.scope,design.payload())}
        if a.op in ("save","edit"):
            preferences.validate(a.note,a.tags,a.kind)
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
        if s.get("fingerprint")!=discovery.scan(root,db,pid)[3]:
            raise ValueError("inputs changed, resume to analyze again")
        if command=="approve":
            if a.run!=s["runId"] or a.revision!=s["revision"] or a.phase!=s["phase"] or not a.reason.strip():
                raise ValueError("stale approval or missing reason")
            for name in s["artifacts"]:
                get(home,s,name)
            s["approvals"].append(dict(phase=a.phase,revision=a.revision,reason=a.reason,at=stamp(),concept=a.concept or s.get("selected"),checkpoint=workflow.digest(s)))
        if command=="approve" and a.phase=="brief":
            s.update(phase="research",status="pending")
        elif command=="mobbin":
            mobbin.handle(a,s)
        elif command=="rate":
            from .research import rate
            rate(home,s,a.reference,a.vote,a.note)
        elif command=="rerun":
            workflow.reset(s,a.target)
        elif command=="edit":
            workflow.edit(home,s,design.payload())
        elif command=="direction":
            design.require(s["phase"]=="prototype","select concept first")
            direction=design.payload()
            design.fields(direction,"hierarchy typography palette imagery motion")
            put(home,s,"direction.json",direction)
            if s["options"]["mode"]=="guided":
                s.update(phase="direction",status="awaiting_approval")
        elif command=="approve" and a.phase=="direction":
            s.update(phase="prototype",status="pending")
        elif command=="finish":
            design.require(s["phase"]=="approved","approval required")
            if a.remember:
                design.require(not db.execute("SELECT 1 FROM optout WHERE project=?",(pid,)).fetchone(),"memory disabled")
                s["memoryDecision"]=memory(db,pid,"save","project",a.remember,s["selected"])["id"]
            else:
                s["memoryDecision"]="skip"
            if a.handoff:
                put(home,s,"handoff.json",dict(approval=s["approvals"][-1],framework=s["framework"],
                    assets={k:v["sha256"] for k,v in s["artifacts"].items() if k.startswith(f"v{s['version']}-")}))
                s["handoff"]=True
            s.update(phase="done",status="completed")
        elif command=="variant":
            native.variant(home,s)
        elif command=="prototype":
            updates=design.payload() if a.tokens else {}
            if not s.get("version"):
                updates=preferences.apply(preferences.recall(db,pid),updates)
            native.prototype(home,s,updates,a.test_path)
        elif command in ("critique","audit","feedback","revise") or (command=="approve" and a.phase=="review"):
            quality.quality(a,home,s)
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
                try:
                    http.serve_forever()
                except KeyboardInterrupt:
                    return dict(status="stopped")
        with transaction(db):
            state,extra=execute(a,db,home,root)
            if a.cmd in START+("resume","next","status"):
                extra["preferences"]=preferences.recall(db,state["projectId"])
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
