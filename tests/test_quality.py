from argparse import Namespace
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import json
import test_foundation
from mdf import evidence, quality, storage

ROOT=Path(__file__).resolve().parents[1]/"tests/fixtures"


class Gate(TestCase):
    call=test_foundation.Foundation.call

    def setUp(self):
        test_foundation.Foundation.setUp(self)
        self.s=self.call("design")
        self.s.update(phase="critique",framework="SwiftUI",selected="rank",version=15,designRevision=7)
        prefix="v15-"
        for f in ("Lab.swift","FlowTests.swift","system.json","test-path.json"):
            storage.put(self.home,self.s,prefix+f,(ROOT/("Ledger-"+f)).read_bytes())
        storage.put(self.home,self.s,prefix+"build.log","fixture")
        for i in range(2):
            path=ROOT/f"Ledger-light-{i}"
            m=json.loads(path.with_suffix(".json").read_text())
            m.update(project=self.s["projectId"],run=self.s["runId"])
            stem=prefix+("step1-" if i else "")
            storage.put(self.home,self.s,stem+"screen.png",path.with_suffix(".png").read_bytes())
            storage.put(self.home,self.s,stem+"capture.json",m)

    def review(self,cmd,data):
        with patch("mdf.quality.payload",return_value=data):
            quality.quality(Namespace(cmd=cmd),self.home,self.s)

    def load(self,key):
        obj=json.loads((ROOT/("Ledger-"+key+".json")).read_text())
        if key=="critique":
            obj["capture"]=obj["frames"]["v15-screen.png"]["sha256"]
            obj["frames"]={k:v for k,v in obj["frames"].items() if k.startswith("v15-")}
        else:
            obj["capture"]=self.s["artifacts"]["v15-screen.png"]["sha256"]
        return obj

    def test_missing_and_corrupt(self):
        c=self.load("critique")
        del c["frames"]["v15-step1-screen.png"]
        with self.assertRaisesRegex(ValueError,"all runtime"):
            self.review("critique",c)
        (self.home/self.s["artifacts"]["v15-step1-screen.png"]["path"]).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"corrupt"):
            evidence.batch(self.home,self.s)

    def test_major_blocks(self):
        c=self.load("critique")
        c["issues"]=[dict(image="v15-step1-screen.png",location="header",severity="major",
                          issue="clipping",reason="fixture",fix="wrap",principle="readability",confidence=1)]
        self.review("critique",c)
        self.review("audit",self.load("audit"))
        self.assertEqual(self.s["blockers"],["clipping"])

    def test_minimum_category(self):
        self.review("critique",self.load("critique"))
        a=self.load("audit")
        for item in a["scores"].values():item["score"]=10
        a["scores"]["ux"]["score"]=6
        self.review("audit",a)
        self.assertEqual(self.s["blockers"],["ux below 7"])
        self.s["rounds"]={"rank":3}
        with self.assertRaisesRegex(ValueError,"exhausted"):
            quality.quality(Namespace(cmd="revise",manual=False),self.home,self.s)

    def test_no_reused_screenshot(self):
        frames=evidence.batch(self.home,self.s)
        self.s["refinementBase"]={"images":list(frames),"probes":[]}
        with self.assertRaisesRegex(ValueError,"fresh evidence"):
            evidence.compare(self.home,self.s,frames)

    def test_button_pixels(self):
        for name,expected in [("before",False),("after",True)]:
            report=evidence.sample((ROOT/(name+".png")).read_bytes(),[420,2330,790,2450])
            self.assertEqual(report["passed"],expected)
