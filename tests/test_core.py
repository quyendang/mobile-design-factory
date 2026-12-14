from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp=Path(tmp.name)
        self.home=self.tmp/"data"
        self.project=self.tmp/"sample"
        shutil.copytree(ROOT/"examples/Trails",self.project)

    def cli(self,*args,root=None,fail=False):
        p=subprocess.run([sys.executable,str(ROOT/"bin/mdf"),*args],env=dict(os.environ,MDF_HOME=str(self.home)),
                         cwd=root or self.project,text=True,capture_output=True)
        self.assertEqual(p.returncode,2 if fail else 0,p.stdout+p.stderr)
        return json.loads(p.stdout)

    def artifact(self,s,name):
        return self.home/s["artifacts"][name]["path"]

    def test_analysis_integrity(self):
        def snapshot():
            return {p:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.project.rglob("*") if p.is_file()}
        before=snapshot()
        s=self.cli("init")
        a=self.cli("resume")
        self.assertEqual(s["projectId"],a["projectId"])
        self.assertIn("SwiftUI",a["targets"])
        self.assertEqual(len(a["artifacts"]),8)
        inventory=json.loads(self.artifact(a,"screen-inventory.json").read_text())
        self.assertEqual([c["value"] for c in inventory["candidates"]],["TrailListView","TrailDetailView"])
        self.assertGreater(self.cli("analyze")["scan"]["reused"],0)
        self.assertEqual(before,snapshot())

    def test_scope(self):
        for d in ("build","Pods","DerivedData",".git","node_modules","Secrets"):
            (self.project/d).mkdir()
            (self.project/d/"Fake.kt").write_text("import androidx.compose.runtime.Composable")
        (self.project/"Credentials.swift").write_text("struct SensitiveView: View {}")
        (self.project/"escape").symlink_to(ROOT/"examples/Tasks",target_is_directory=True)
        (self.project/"Fake.kt").symlink_to(ROOT/"examples/Tasks/src/main/java/TaskScreen.kt")
        s=self.cli("analyze")
        self.assertEqual(s["scan"]["files"],2)
        self.assertEqual(s["targets"],["SwiftUI"])
        self.home=self.project/"inside"
        self.cli("init",fail=True)
        self.assertFalse(self.home.exists())

    def test_android(self):
        s=self.cli("analyze",root=ROOT/"examples/Tasks")
        self.assertEqual(s["targets"],["Jetpack Compose"])
        self.assertEqual(json.loads(self.artifact(s,"design-constraints.json").read_text())["minimumOS"][0]["value"],"26")
        actions=json.loads(self.artifact(s,"feature-map.json").read_text())["actions"]
        self.assertFalse(any(h["line"]==4 for h in actions))
        self.assertFalse(any(h["value"]=="kotlin." for h in json.loads(self.artifact(s,"framework-profile.json").read_text())["versions"]))
        empty=self.tmp/"empty"
        empty.mkdir()
        self.assertEqual(self.cli("analyze",root=empty)["classification"],"greenfield")
        (empty/"Plain.kt").write_text("class User")
        self.assertEqual(self.cli("analyze",root=empty)["targets"],[])
        self.assertEqual(len(self.cli("analyze",root=ROOT/"examples")["targets"]),2)

    def test_approval_and_invalidation(self):
        s=self.cli("rebrand","--brief","Refresh routes")
        self.assertEqual(s["phase"],"brief")
        self.assertEqual(self.cli("resume")["revision"],s["revision"])
        args=("approve","brief","--run",s["runId"],"--revision",str(s["revision"]),"--reason","ok")
        self.assertEqual(self.cli(*args)["phase"],"research")
        self.cli(*args,fail=True)
        (self.project/"New.swift").write_text("import SwiftUI")
        updated=self.cli("resume")
        self.assertNotEqual(s["runId"],updated["runId"])
        self.assertEqual(updated["approvals"],[])
        self.assertTrue(self.artifact(s,"product-brief.md").exists())

    def test_interruption_and_cache(self):
        s=self.cli("analyze")
        self.cli("pause")
        self.cli("analyze",fail=True)
        self.assertEqual(self.cli("resume")["phase"],"brief")
        self.artifact(s,"product-brief.md").write_text("damaged")
        with closing(sqlite3.connect(self.home/"mdf.sqlite3")) as db, db:
            db.execute("UPDATE scan SET hits='{'")
        self.cli("retry")
        self.assertNotEqual(self.artifact(s,"product-brief.md").read_text(),"damaged")
        self.cli("cancel")
        self.cli("resume",fail=True)
        self.assertNotEqual(self.cli("analyze","--new")["runId"],s["runId"])

    def test_schema_guard(self):
        self.cli("init")
        with closing(sqlite3.connect(self.home/"mdf.sqlite3")) as db, db:
            db.execute("PRAGMA user_version=10")
        self.cli("status",fail=True)

    def test_memory(self):
        self.cli("analyze")
        other=ROOT/"examples/Ledger"
        self.cli("analyze",root=other)
        item=self.cli("memory","save","--note","Mật độ thấp")["memory"]["id"]
        args=("memory","find","--note","mat do")
        self.assertEqual(len(self.cli(*args)["memory"]),1)
        self.assertEqual(self.cli(*args,root=other)["memory"],[])
        self.cli("memory","save","--note","mật độ","--scope","global","--kind","inferred",fail=True)
        self.cli("memory","save","--note","mật độ","--scope","global",fail=True)
        self.cli("memory","promote","--id",item,"--confirm")
        self.assertEqual(len(self.cli(*args,root=other)["memory"]),1)
        self.cli("memory","delete","--id",item)
        self.cli("memory","disable")
        self.cli(*args,fail=True)
        self.cli("memory","enable")
        self.assertEqual(len(self.cli(*args)["memory"]),1)
