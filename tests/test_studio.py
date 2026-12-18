import json
from contextlib import closing
from unittest import TestCase
from pathlib import Path
from mdf import studio,storage
import test_quality


class Decisions(TestCase):
    def setUp(self):
        test_quality.test_foundation.Foundation.setUp(self)
        self.s=self.call("design","--brief","private brief")
        self.s.update(phase="critique",framework="SwiftUI",selected="rank",version=15,designRevision=7)
        home=self.home
        base=test_quality.ROOT
        for f in ("Lab.swift","FlowTests.swift","system.json","test-path.json"):
            storage.put(home,self.s,"v15-"+f,(base/("Ledger-"+f)).read_bytes())
        storage.put(home,self.s,"v15-build.log","fixture")
        for i in range(2):
            path=base/f"Ledger-light-{i}"
            m=json.loads(path.with_suffix(".json").read_text())
            m.update(project=self.s["projectId"],run=self.s["runId"])
            stem="v15-"+("step1-" if i else "")
            storage.put(home,self.s,stem+"screen.png",path.with_suffix(".png").read_bytes())
            storage.put(home,self.s,stem+"capture.json",m)
        self.review("critique",self.load("critique"))
        self.review("audit",self.load("audit"))
        with closing(storage.connect(home)) as db,storage.transaction(db):
            storage.save(db,self.s,"fixture")
        self.payload=dict(run=self.s["runId"],revision=self.s["revision"],note="sample",kind="comment",
                          image="v15-step1-screen.png",sha256=m["sha256"],pin=[.3,.2])

    call=test_quality.Gate.call
    review=test_quality.Gate.review
    load=test_quality.Gate.load

    def post(self,**updates):
        with closing(storage.connect(self.home)) as db,storage.transaction(db):
            studio.decide(self.home,db,self.root,{**self.payload,**updates})
        return self.call("status")

    def test_pin_restart(self):
        for bad in [dict(run="wrong"),dict(sha256="wrong"),dict(pin=[-1,1]),dict(image="v15-screen.png")]:
            with self.assertRaises(ValueError): self.post(**bad)
        state=self.post()
        comment=state["feedback"][0]
        self.assertEqual((comment["screen"],comment["pin"]),("moc",[.3,.2]))
        with self.assertRaises(ValueError): self.post()
        updated=self.post(action="resolve",id=comment["id"],revision=state["revision"])
        self.assertTrue(updated["feedback"][0]["resolved"])

    def test_approval_scope(self):
        with self.assertRaises(ValueError):self.post(action="approve",version=14)
        state=self.post(action="approve",version=15)
        self.assertEqual(state["phase"],"approved")
        self.assertEqual(state["approvals"][-1]["version"],15)
        from mdf import handoff
        self.assertIn(handoff.START,(Path(self.root)/"AGENTS.md").read_text())
        self.assertIn("implementation-spec.md",state["artifacts"])
        self.assertEqual(self.post(kind="revision",revision=state["revision"])["phase"],"refine")

    def test_reject_blocked(self):
        s=self.post(kind="reject")
        with self.assertRaises(ValueError):self.post(action="approve",version=15,revision=s["revision"])

    def test_redaction_and_history(self):
        data=json.loads(Path(self.call("export","--redact")["path"]).read_text())
        self.assertEqual(set(data),{"phase","status","count","framework","versions","score"})
        self.call("design","--new")
        other=self.call("design",other=True)
        with closing(storage.connect(self.home)) as db:
            page=studio.page(self.home,db,self.s["projectId"],True,self.s["runId"])
            self.assertIn('"live": false',page)
            with self.assertRaises(ValueError):
                studio.page(self.home,db,self.s["projectId"],True,other["runId"])

    def test_direction_choice_needs_direction_phase(self):
        with self.assertRaises(ValueError):
            self.post(action="direction",direction="calm",note="đẹp")
        with closing(storage.connect(self.home)) as db:
            html=studio.page(self.home,db,self.s["projectId"],True)
        self.assertIn("Chọn hướng này",html)
        self.assertIn("data-theme",html)
