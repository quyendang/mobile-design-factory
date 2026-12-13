import json
from unittest.mock import patch
import test_pipeline as fixtures
from unittest import TestCase
from mdf import workflow


class Orchestration(TestCase):
    setUp=fixtures.Pipeline.setUp
    run_cli=fixtures.Pipeline.run_cli
    start=fixtures.Pipeline.start

    def test_checkpoint(self):
        a=self.run_cli("design","--rounds","2","--seconds","900")
        self.assertEqual(len(a["workflow"]["stages"]),21)
        self.assertEqual(a["workflow"]["decision"],"approve brief")
        self.assertEqual(self.run_cli("pause")["workflow"]["next"],"resume")
        b=self.run_cli("resume")
        self.assertEqual(self.run_cli("next","--json")["workflow"],b["workflow"])
        self.assertEqual(b["workflow"]["remaining"]["refinements"],2)
        self.assertEqual(b["runId"],a["runId"])
        self.run_cli("rerun","render",fail=True)
        self.assertEqual(self.run_cli("cancel")["workflow"]["next"],"design --new")

    def test_edit_reuses_inputs(self):
        self.start()
        a=self.run_cli("concepts",data=fixtures.FLOWS)
        self.assertEqual(a["workflow"]["next"],"select")
        self.run_cli("select","--concept","time","--reason","test")
        b=self.run_cli("prototype")
        patch_data=dict(screen="garden",action=0,label="Lưu vào bộ sưu tập")
        self.run_cli("edit",data={**patch_data,"action":-1},fail=True)
        c=self.run_cli("edit",data=patch_data)
        self.assertEqual(c["workflow"]["next"],"prototype")
        for name in ("references.json","design-dna.json","browse.html","compare.html"):
            self.assertEqual(c["artifacts"][name],a["artifacts"][name])
        self.assertNotEqual(c["artifacts"]["time.html"],a["artifacts"]["time.html"])
        d=self.run_cli("prototype")
        self.assertEqual(b["artifacts"]["v1-Lab.swift"],d["artifacts"]["v1-Lab.swift"])
        self.assertNotEqual(b["artifacts"]["v1-Lab.swift"]["sha256"],d["artifacts"]["v2-Lab.swift"]["sha256"])
        e=self.run_cli("rerun","concepts")
        self.assertNotIn("selected",e)
        self.assertNotIn("concepts.json",e["artifacts"])
        self.assertEqual(e["artifacts"]["references.json"],a["artifacts"]["references.json"])

    def test_quick_limits(self):
        self.run_cli("design","--mode","quick","--budget","6",fail=True)
        a=self.run_cli("design","--mode","quick","--budget","2")
        self.assertEqual(a["options"]["count"],1)
        fixtures.choose_provider(self)
        self.run_cli("references",data=fixtures.EVIDENCE,fail=True)
        b=self.run_cli("extend","--seconds","60")
        self.assertGreater(b["workflow"]["remaining"]["seconds"],1800)
        b["activeSeconds"]=2000
        with self.assertRaisesRegex(ValueError,"exhausted"):
            workflow.check(b)
        self.assertIsNone(workflow.describe(b)["next"])

    def test_direction(self):
        a=self.run_cli("design")
        def approve(s,phase,*extra):
            return self.run_cli("approve",phase,"--run",s["runId"],"--revision",str(s["revision"]),"--reason","fixture",*extra)
        approve(a,"brief")
        fixtures.choose_provider(self)
        self.run_cli("references",data=fixtures.EVIDENCE)
        b=self.run_cli("concepts",data=fixtures.FLOWS)
        approve(b,"selection","--concept","time")
        c=self.run_cli("direction",data=dict(hierarchy="minutes",typography="body",palette="green",imagery="none",motion="system"))
        self.run_cli("prototype",fail=True)
        d=approve(c,"direction")
        self.assertEqual(d["approvals"][-1]["checkpoint"],c["workflow"]["checkpoint"])
        self.assertEqual(d["workflow"]["next"],"prototype")

    def test_combine_requires_review(self):
        self.start()
        self.run_cli("concepts",data=fixtures.FLOWS)
        hybrid=json.loads(json.dumps(fixtures.FLOWS["concepts"][0]))
        hybrid.update(id="hybrid",interaction="shortlist then compare")
        root=hybrid["screens"][0]
        root["actions"]=root["actions"][1:]
        hybrid["screens"]=[n for n in hybrid["screens"] if n["id"]!="short"]
        for n in hybrid["screens"]:
            if n["id"] in ("medium","all"):
                n["layout"]="compare"
        data=dict(sources=["time","ghost"],reason="fixture",concept=hybrid)
        self.run_cli("combine",data=data,fail=True)
        data["sources"]=["time","compare"]
        state=self.run_cli("combine",data=data)
        self.assertEqual(len(state["concepts"]),4)
        self.assertEqual(state["phase"],"selection")
        self.assertNotIn("selected",state)
        self.assertEqual(state["approvals"],[])
