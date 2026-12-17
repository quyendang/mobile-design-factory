"""Offline comparison board made only from allowlisted, validated sample data."""
from pathlib import Path
import json
import os
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
SAMPLES=[("Trails","quickstart","Save a walk that fits in 30 minutes."),
         ("Ledger","ledger","Identify the largest contributor and inspect its impact."),
         ("Tasks","tasks","Move the overdue weekly report to tomorrow.")]


def tag_domains(data):
    """Legacy fixtures predate reference domains: label the first mapped reference outside, enough others
    adjacent for the 30% mix, the rest direct. Payloads that already carry domains are sent unchanged."""
    refs=data.get("references")
    if not isinstance(refs,list) or not refs or any("domain" in r for r in refs if isinstance(r,dict)):
        return data
    ids=[r.get("id") for r in refs]
    first=next((m.get("ref") for m in (data.get("dna") or {}).get("mapping") or [] if isinstance(m,dict) and m.get("ref") in ids),ids[0])
    need=-(-3*len(refs)//10)
    other={first,*[i for i in ids if i!=first][:max(0,need-1)]}
    return dict(data,references=[dict(r,domain="outside" if r.get("id")==first else "adjacent" if r.get("id") in other else "direct")
                                 if isinstance(r,dict) else r for r in refs])


def build(home):
    studies=[]
    for product,name,goal in SAMPLES:
        path=ROOT/"examples"/(name if name=="quickstart" else name+"-study")
        def run(*args,data=None):
            return json.loads(subprocess.check_output([str(ROOT/"dist/mdf"),*args,"--project",str(ROOT/"examples"/product)],
                env=dict(os.environ,MDF_HOME=str(home)),input=data))
        s=run("design","--mode","auto","--brief",goal)
        # The bundled study deliberately replays only offline sample inputs.
        state=run("research")
        run("mobbin","skip","--confirmed","--run",state["runId"],"--revision",str(state["revision"]))
        run("references",data=json.dumps(tag_domains(json.loads((path/"evidence.json").read_text()))).encode())
        run("constraints",data=b'{"appearance":["light","dark"]}')
        s=run("concepts",data=(path/"concepts.json").read_bytes())
        def read(key):
            return json.loads((home/s["artifacts"][key+".json"]["path"]).read_text())
        assert s["phase"]=="selection" and not s["approvals"]
        studies.append(dict(product=product,goal=goal,platform=s["targets"][0],concepts=read("concepts"),
                            comparisons=read("comparison"),digest=s["artifacts"]["concepts.json"]["sha256"]))
    return studies


def serve(board):
    """A read-only view of public samples. Never expose the filesystem or project data."""
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    class Preview(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host")!=f"127.0.0.1:{self.server.server_port}" or self.path!="/":
                self.send_error(404)
                return
            body=board.encode("utf8")
            self.send_response(200)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Content-Security-Policy","frame-ancestors 'none'")
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write(body)
    with ThreadingHTTPServer(("127.0.0.1",0),Preview) as http:
        print(f"http://127.0.0.1:{http.server_port}/",flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true")
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as t:
        data=build(Path(t))
    board=(ROOT/"mdf/board.html").read_text().replace("MDF_STUDIES",json.dumps(data,ensure_ascii=False).replace("<","\\u003c"))
    if args.live:
        serve(board)
        raise SystemExit
    (ROOT/"reports/evidence").mkdir(parents=True,exist_ok=True)
    (ROOT/"reports/Concepts.html").write_text(board)
    (ROOT/"reports/evidence/comparison.json").write_text(json.dumps([{k:v for k,v in item.items() if k!="concepts"} for item in data],indent=2,ensure_ascii=False))
