import copy
from scripts.studies import tag_domains
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile
import threading
import urllib.error
import urllib.request
from mdf import studio

ROOT=Path(__file__).resolve().parents[1]
STUDY=ROOT/"examples/route-study"
EVIDENCE=json.loads((STUDY/"evidence.json").read_text())
FLOWS=json.loads((STUDY/"concepts.json").read_text())
ACCENT={"light":"#1F4E8C","dark":"#8DB8F2"}  # fixture colors, chosen per test run, not a house palette


def choose_provider(test, *, mobbin=False):
    state = test.run_cli("research")
    choice = ("check", "--result", "ready") if mobbin else ("skip", "--confirmed")
    return test.run_cli("mobbin", *choice, "--run", state["runId"], "--revision", str(state["revision"]))


class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)/"data"
        self.project=ROOT/"examples/Trails"

    def run_cli(self,*args,data=None,fail=False):
        if args and args[0]=="concepts" and not fail:
            # Runs from this version record brief constraints and preferences first. Legacy scenarios
            # record neutral ones so they keep testing what they were written for.
            for cmd,payload in (("constraints",{"appearance":["light","dark"]}),("prefer",{"skipped":"test fixture"})):
                subprocess.run([str(ROOT/"dist/mdf"),cmd],cwd=self.project,input=json.dumps(payload),text=True,
                               capture_output=True,env=dict(os.environ,MDF_HOME=str(self.home)))
        if args and args[0]=="references" and isinstance(data,dict):
            data=tag_domains(data)
        p=subprocess.run([str(ROOT/"dist/mdf"),*args],cwd=self.project,input=json.dumps(data),text=True,
                         capture_output=True,env=dict(os.environ,MDF_HOME=str(self.home)))
        self.assertEqual(p.returncode,2 if fail else 0,p.stdout+p.stderr)
        return json.loads(p.stdout)

    def start(self):
        self.run_cli("design","--mode","auto")
        choose_provider(self)
        self.run_cli("references",data=EVIDENCE)

    def test_guided(self):
        s=self.run_cli("design")
        self.run_cli("references",data=EVIDENCE,fail=True)
        self.run_cli("approve","brief","--run",s["runId"],"--revision","1","--reason","test")
        choose_provider(self)
        board=self.run_cli("references",data=EVIDENCE)
        self.assertEqual(board["workflow"]["decision"],"approve board")
        self.run_cli("concepts",data=FLOWS,fail=True)
        self.run_cli("approve","board","--run",s["runId"],"--revision",str(board["revision"]),"--reason","test")
        selection=self.run_cli("concepts",data=FLOWS)
        self.run_cli("select","--concept","time","--reason","test",fail=True)
        chosen=self.run_cli("approve","selection","--run",s["runId"],"--revision",str(selection["revision"]),
                     "--concept","time","--reason","test")
        self.assertEqual(chosen["workflow"]["next"],"directions")
        self.run_cli("prototype",fail=True)
        d=self.run_cli("direction",data=dict(hierarchy="minutes",typography="body",palette="green",imagery="none",motion="system"))
        self.run_cli("approve","direction","--run",s["runId"],"--revision",str(d["revision"]),"--reason","test")
        self.run_cli("prototype","--test-path","1","3","0",fail=True)
        self.run_cli("prototype","--test-path","1","1","0",fail=True)  # no default palette
        s=self.run_cli("prototype","--tokens","--test-path","1","1","0",data=ACCENT)
        path=self.home/s["artifacts"]["v1-FlowTests.swift"]["path"]
        self.assertIn("saved-garden",path.read_text())
        self.run_cli("audit",data={},fail=True)
        self.run_cli("approve","review","--run",s["runId"],"--revision",str(s["revision"]),"--reason","test",fail=True)

    def test_android_source(self):
        self.project=ROOT/"examples/Tasks"
        self.start()
        self.run_cli("concepts",data=FLOWS)
        self.run_cli("select","--concept","browse","--reason","test")
        s=self.run_cli("prototype","--tokens",data=ACCENT)
        self.assertEqual(s["framework"],"Jetpack Compose")
        self.assertIn("v1-MainActivity.kt",s["artifacts"])
        self.assertTrue((self.home/s["androidLab"]/"build.gradle.kts").is_file())
        self.run_cli("render",fail=True)

    def test_bad_research(self):
        self.run_cli("design","--mode","quick")
        choose_provider(self)
        for patch in [{"viewed":False},{"provider":"mobbin"},{"source":"https://a.org/file?secret=test"},
                      {"kind":"concept"},{"relevance":.2},{"captured":"2012-01-01"}]:
            data=dict(EVIDENCE,references=[dict(EVIDENCE["references"][0],**patch)])
            self.run_cli("references",data=data,fail=True)
        self.run_cli("references",data=dict(EVIDENCE,references=EVIDENCE["references"][:1]*2),fail=True)
        self.assertEqual(self.run_cli("status")["phase"],"research")

    def test_mobbin_host_metadata(self):
        self.run_cli("design","--mode","quick")
        choose_provider(self,mobbin=True)
        link="https://mobbin.com/screens/01234567-0000-0000-0000-000000000000"
        ref=dict(EVIDENCE["references"][0],provider="mobbin",source=link)
        for patch in [{"source":link+"?token=secret"},{"image_url":"temporary"},{"platform":"Android"},
                      {"provider":"official"},{"source":link.replace(".com",".com.example.org")},
                      {"observed":"Copied URL https://example.org/?secret=value"}]:
            self.run_cli("references",data=dict(EVIDENCE,references=[dict(ref,**patch)]),fail=True)
        self.run_cli("references",data=dict(EVIDENCE,references=[ref,dict(ref,id="other",location="crop")]),fail=True)
        s=self.run_cli("references",data=dict(EVIDENCE,references=[ref,*EVIDENCE["references"][1:]]))
        self.assertEqual(json.loads((self.home/s["artifacts"]["coverage.json"]["path"]).read_text())["mobbin"],1)

    def test_diversity(self):
        self.start()
        data=copy.deepcopy(FLOWS)
        data["concepts"][0]["screens"]=data["concepts"][1]["screens"]
        self.run_cli("concepts",data=data,fail=True)
        data=copy.deepcopy(FLOWS)
        data["concepts"][0]["screens"][0]["actions"][0]["to"]="missing"
        self.run_cli("concepts",data=data,fail=True)
        self.assertEqual(self.run_cli("status")["phase"],"concepts")

    def test_export_escapes_markup(self):
        self.run_cli("design","--brief","</script><script>alert(1)</script>")
        page=Path(self.run_cli("export")["path"]).read_text()
        self.assertNotIn("</script><script>",page)
        self.assertIn("\\u003c/script>",page)

    def test_snapshot_restore(self):
        self.start()
        s=self.run_cli("status")
        backup=self.run_cli("backup")
        self.run_cli("restore",backup["path"],fail=True)
        self.home=self.home.parent/"restored"
        self.run_cli("restore",backup["path"])
        self.assertEqual(s["runId"],self.run_cli("resume")["runId"])
        self.home=self.home.parent/"bad"
        with zipfile.ZipFile(self.home.parent/"bad.zip","w") as z:
            z.writestr("../outside","forbidden")
        self.run_cli("restore",str(self.home.parent/"bad.zip"),fail=True)
        self.assertFalse((self.home.parent/"outside").exists())

    def test_studio_origin(self):
        s=self.run_cli("analyze")
        try:
            server=studio.server(self.home,s["projectId"],0)
        except PermissionError:
            self.skipTest("no loopback permission")
        with server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                with urllib.request.urlopen(server.url,timeout=5) as response:
                    self.assertEqual(response.status,200)
                    self.assertIn("frame-ancestors",response.headers["Content-Security-Policy"])
                with self.assertRaises(urllib.error.HTTPError) as err:
                    urllib.request.urlopen(urllib.request.Request(server.url,data=b"{}",headers={"Origin":"https://example.org"}),timeout=5)
                self.assertEqual(err.exception.code,409)
                err.exception.close()
            finally:
                server.shutdown()
                thread.join()
