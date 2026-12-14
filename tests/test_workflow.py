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
        b=self.run_cli("prototype","--tokens",data=fixtures.ACCENT)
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
        approve(self.run_cli("references",data=fixtures.EVIDENCE),"board")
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


class Modes(TestCase):
    setUp=fixtures.Pipeline.setUp
    run_cli=fixtures.Pipeline.run_cli

    def test_defaults_come_from_mode(self):
        for name,count,refs,rounds in (("guided",3,40,3),("auto",3,40,3),("quick",1,5,1)):
            s=self.run_cli("design","--new","--mode",name,"--brief","x")
            m=s["workflow"]["mode"]
            self.assertEqual((s["options"]["mode"],s["options"]["count"],m["name"],m["workflow"]),(name,count,name,"design"))
            self.assertEqual((s["workflow"]["remaining"]["references"],s["workflow"]["remaining"]["refinements"]),(refs,rounds))
            self.assertEqual(m["checkpoints"],workflow.MODES[name]["checkpoints"])
        s=self.run_cli("feature","--new","--mode","quick","--count","2","--rounds","2")
        self.assertEqual((s["options"]["count"],s["workflow"]["remaining"]["refinements"]),(2,2))
        self.assertEqual(s["workflow"]["mode"]["overrides"],{"count":2,"rounds":2})

    def test_mode_persists_and_switch_is_reported(self):
        a=self.run_cli("rebrand","--mode","auto","--brief","native")
        b=self.run_cli("rebrand","--mode","auto")
        self.assertEqual(b["runId"],a["runId"])
        self.assertNotIn("modeChanged",b)
        self.assertEqual(self.run_cli("resume")["options"]["mode"],"auto")
        c=self.run_cli("rebrand","--mode","quick")
        self.assertNotEqual(c["runId"],a["runId"])
        self.assertEqual(c["modeChanged"],dict(previous="auto",current="quick",newRun=True))
        self.assertEqual(c["options"]["count"],1)

    def test_auto_skips_design_checkpoints(self):
        self.run_cli("design","--mode","auto")
        fixtures.choose_provider(self)
        s=self.run_cli("references",data=fixtures.EVIDENCE)
        self.assertEqual((s["phase"],s["status"]),("concepts","pending"))
        s=self.run_cli("concepts",data=fixtures.FLOWS)
        self.assertEqual(s["workflow"]["next"],"select")
        s=self.run_cli("select","--concept","time","--reason","auto")
        self.assertNotIn("directionApproved",s)
        self.assertEqual(s["workflow"]["next"],"directions")
        self.run_cli("prototype","--tokens",data=fixtures.ACCENT)
