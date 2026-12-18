import base64
from contextlib import closing
import json
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from .storage import get,save,connect,transaction,current,stamp,uid,folder
from .quality import feedback,quality
from . import discovery, taste
from .workflow import digest
from argparse import Namespace
import re
from .workflow import describe
from .design import require


def export(home,db,pid,private):
    dest=folder(home,"exports",uid())
    if private:
        state=json.loads(db.execute("SELECT state FROM runs JOIN projects ON runs.id=current_run WHERE projects.id=?",(pid,)).fetchone()[0])
        safe=dict(framework=state.get("framework"),phase=state["phase"],status=state["status"],
                  versions=state.get("version",0),score=state.get("score"),count=len(state.get("concepts",[])))
        path=dest/"summary.json"
        path.write_text(json.dumps(safe,indent=2))
    else:
        path=dest/"index.html"
        path.write_text(page(home,db,pid,False))
    return path


def decide(home,db,root,req):
    pid,s=current(db,root)
    require(req["run"]==s["runId"] and req["revision"]==s["revision"],"stale run")
    action=req.get("action","feedback")
    require(s["status"] not in ("paused","cancelled","failed"),"inactive")
    if action=="direction":
        from . import explore
        require(isinstance(req.get("note"),str) and 0<len(req["note"].strip())<=4000,"missing reason")
        explore.choose(home,s,req["direction"],req["note"],method="approve",db=db)
    elif action=="resolve":
        item=next((x for x in s.get("feedback",[]) if x["id"]==req["id"]),None)
        require(item and not item.get("resolved"),"unknown comment")
        item["resolved"]=stamp()
    elif action=="approve":
        require(s.get("version")==req["version"] and s["phase"]=="review","wrong version")
        require(s["fingerprint"]==discovery.scan(root,db,pid)[3],"inputs changed")
        require(isinstance(req["note"],str) and 0<len(req["note"].strip())<=4000,"missing reason")
        for name in s["artifacts"]:
            get(home,s,name)
        checkpoint=digest(s)
        quality(Namespace(cmd="approve",phase="review"),home,s)
        s["approvals"].append(dict(phase="review",at=stamp(),revision=s["revision"],version=s["version"],
            reason=req["note"],concept=s["selected"],checkpoint=checkpoint))
        from .handoff import approved
        approved(home,s,root)
    else:
        require(action=="feedback","unknown operation")
        key=req["image"]
        require(isinstance(key,str) and re.fullmatch(r"v[1-9][0-9]*-(step[0-9]+-)?screen[.]png",key),"invalid image")
        name=key.removesuffix("screen.png")+"capture.json"
        meta=get(home,s,name)
        get(home,s,key)
        require(meta["sha256"]==req["sha256"]==s["artifacts"][key]["sha256"] and meta["run"]==s["runId"]
                and meta["project"]==pid,"wrong image")
        version=int(key.split("-")[0][1:])
        require(req["kind"]=="comment" or (meta["source"]==get(home,s,f'v{s["version"]}-capture.json')["source"]
                and meta["concept"]==s["selected"]),"historical revision")
        feedback(s,req["note"],req["kind"],req["revision"],req.get("pin"))
        s["feedback"][-1].update(image=key,version=version,screen=meta["screen"],concept=meta["concept"],capture=meta["sha256"])
    if req.get("remember") is True:
        require(action in ("feedback","approve"),"invalid memory action")
        key=req["image"]
        if action=="approve":
            meta=get(home,s,key.removesuffix("screen.png")+"capture.json")
            require(meta["source"]==get(home,s,f'v{s["version"]}-capture.json')["source"]
                    and meta["concept"]==s["selected"] and s["artifacts"][key]["sha256"]==req["sha256"],
                    "wrong approval image")
        verdict="approved" if action=="approve" else "rejected" if req["kind"]=="reject" else None
        taste.save(db,home,s,req["note"],key,req.get("component"),verdict,req.get("pin"))
    save(db,s,action)


def page(home,db,active,interactive,run=None):
    projects=[]
    for row in db.execute("SELECT projects.path,runs.state FROM projects JOIN runs ON current_run=runs.id ORDER BY projects.rowid DESC"):
        s=json.loads(row[1])
        if not interactive and s["projectId"]!=active:
            continue
        summary=dict(name=Path(row[0]).name,id=s["projectId"],phase=s["phase"],count=len(s.get("concepts",[])),mode=s["options"].get("mode","guided"))
        projects.append(summary)
        if s["projectId"]==active:
            recent=s["runId"]
            if run:
                past=db.execute("SELECT state FROM runs WHERE project=? AND id=?",(active,run)).fetchone()
                require(past and interactive,"unknown project run")
                s=json.loads(past[0])
            content={**s,"workflow":describe(s),"name":summary["name"],"live":interactive}
            content["live"]=interactive and recent==s["runId"]
            content["session"]=interactive
            content["canRemember"]=content["live"] and taste.enabled(db,active)
            content["runs"]=[dict(row) for row in db.execute("""SELECT id,json_extract(state,'$.phase') phase,
                    json_extract(state,'$.status') status FROM runs WHERE project=? ORDER BY rowid DESC""",(active,))] if interactive else []
            content["events"]=[dict(row) for row in db.execute("""SELECT at,action,json_extract(state,'$.revision') revision,
                    json_extract(state,'$.phase') phase FROM events WHERE run=? ORDER BY rowid DESC""",(s["runId"],))]
            content["data"]={}
            for name in s["artifacts"]:
                if not name.endswith((".png",".json",".swift",".kt")):
                    continue
                obj=get(home,s,name)
                if name=="references.json":
                    obj=[{**r,"source":r["source"] if r["provider"]!="local" else "Local"} for r in obj]
                if name.endswith(".png"):
                    obj="data:image/png;base64,"+base64.b64encode(obj).decode()
                elif isinstance(obj,bytes):
                    obj=obj.decode()
                content["data"][name]=obj
    content["projects"]=projects
    content.pop("artifacts")
    raw=json.dumps(content,ensure_ascii=False).replace("<","\\u003c")
    return files("mdf").joinpath("studio.html").read_text().replace("MDF_STATE",raw)


def server(home,project,port):
    home=home.resolve(strict=True)
    key=secrets.token_urlsafe(28)
    class Handler(BaseHTTPRequestHandler):
        timeout=15

        def log_message(self,*args):
            pass

        def handle_request(self,write):
            try:
                host="127.0.0.1:"+str(self.server.server_port)
                require(self.headers.get("Host")==host,"host")
                path,_,pid=self.path.partition("?")
                require(path=="/"+key,"session")
                pid,_,run=pid.partition("&")
                if write:
                    require(self.headers.get("Origin")=="http://"+host and self.headers.get("Content-Type")=="application/json"
                            and self.headers.get("X-MDF")=="studio","origin")
                    require(not self.headers.get_all("Transfer-Encoding") and
                            len(self.headers.get_all("Content-Length",[]))==1,"framing")
                    size=int(self.headers["Content-Length"])
                    require(0<size<=20000,"size")
                    data=self.rfile.read(size)
                    require(len(data)==size,"incomplete request")
                    request=json.loads(data)
                    require(isinstance(request,dict) and (not run or request["run"]==run),"request")
                with closing(connect(home)) as db:
                    row=db.execute("SELECT path FROM projects WHERE id=?",(pid or project,)).fetchone()
                    require(row is not None,"project")
                    if write:
                        with transaction(db):
                            if request.get("action")=="export":
                                _,s=current(db,Path(row[0]))
                                require(s["runId"]==request["run"] and s["revision"]==request["revision"],"stale")
                                result={"path":str(export(home,db,pid or project,request["private"] is True))}
                            else:
                                decide(home,db,Path(row[0]),request)
                                result={}
                        body=json.dumps(result).encode()
                    else:
                        db.execute("BEGIN")
                        body=page(home,db,pid or project,True,run).encode()
                self.send_response(200)
                self.send_header("Content-Type","application/json" if write else "text/html; charset=utf-8")
                self.send_header("Content-Length",str(len(body)))
                self.send_header("Cache-Control","no-store")
                self.send_header("Referrer-Policy","no-referrer")
                self.send_header("Content-Security-Policy","default-src 'none'; frame-ancestors 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; frame-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'")
                self.end_headers()
                self.wfile.write(body)
            except (ConnectionError,TimeoutError):
                self.close_connection=True
            except (ValueError,KeyError,TypeError,OSError,sqlite3.Error):
                self.send_error(409,"Invalid or stale request")
        def do_GET(self):
            self.handle_request(False)
        def do_POST(self):
            self.handle_request(True)
    http=ThreadingHTTPServer(("127.0.0.1",port),Handler)
    http.url=f"http://127.0.0.1:{http.server_port}/{key}"
    return http
