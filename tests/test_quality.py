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
            # 1.0 fixtures predate the design gate: add the 2.0 fields a critic now supplies.
            obj["design"]={k:dict(score=8,reason="fixture",images=["v15-screen.png"]) for k in quality.DESIGN}
            for issue in obj["issues"]:
                issue.update(gate="design",rect=[0,0,100,100],rootCause="fixture root cause")
        else:
            obj["capture"]=self.s["artifacts"]["v15-screen.png"]["sha256"]
        return obj

    def test_reviewed_directions_require_independent_final_review(self):
        self.s["exploration"]=dict(reviewPolicy=1,rendered={})
        c=self.load("critique")
        with self.assertRaisesRegex(ValueError,"independent final"):
            self.review("critique",dict(c,reviewer="separate-pass"))
        self.review("critique",dict(c,reviewer="human"))
        self.assertEqual(self.s["phase"],"audit")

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
        c["issues"]=[dict(image="v15-step1-screen.png",location="header",severity="major",gate="technical",
                          rect=[0,0,300,200],rootCause="fixed height row",
                          issue="Header title clipped at the right edge",reason="fixture",fix="wrap",principle="readability",confidence=1)]
        self.review("critique",c)
        self.review("audit",self.load("audit"))
        self.assertEqual(self.s["blockers"],["Header title clipped at the right edge"])
        audit=storage.get(self.home,self.s,"v15-audit.json")
        self.assertEqual((audit["gates"]["technical"]["passed"],audit["gates"]["design"]["passed"]),(False,True))

    def test_minimum_category(self):
        c=self.load("critique")
        c["design"]["nativeAuthenticity"]["score"]=6
        self.review("critique",c)
        a=self.load("audit")
        for item in a["scores"].values():item["score"]=10  # author scores cannot compensate
        self.review("audit",a)
        self.assertEqual(self.s["blockers"],["nativeAuthenticity below 7"])
        audit=storage.get(self.home,self.s,"v15-audit.json")
        self.assertTrue(audit["gates"]["technical"]["passed"])
        self.assertFalse(audit["gates"]["design"]["passed"])
        self.assertNotIn("total",audit)
        self.s["rounds"]={"rank":3}
        with self.assertRaisesRegex(ValueError,"exhausted"):
            quality.quality(Namespace(cmd="revise",manual=False),self.home,self.s)

    def test_critique_needs_specific_regional_evidence(self):
        base=self.load("critique")
        issue=dict(image="v15-screen.png",location="whole screen",severity="minor",gate="design",rect=[0,0,200,200],
                   rootCause="every section shares one card template",reason="fixture",fix="vary grouping",principle="hierarchy",confidence=.6)
        for change,why in ((dict(issue="Trông giống AI, chưa premium"),"be specific"),(dict(issue="Chưa đẹp"),"be specific"),
                           (dict(issue="Three stacked cards repeat the same header",rect=None),"rect"),
                           (dict(issue="Three stacked cards repeat the same header",rect=[0,0,99999,10]),"rect"),
                           (dict(issue="Three stacked cards repeat the same header",gate=None),"gate"),
                           (dict(issue="Three stacked cards repeat the same header",ref="ghost"),"unknown reference")):
            c=json.loads(json.dumps(base))
            c["issues"]=[{**issue,**change}]
            with self.subTest(why), self.assertRaisesRegex(ValueError,why):
                self.review("critique",c)
        c=json.loads(json.dumps(base))
        del c["design"]["identity"]
        with self.assertRaisesRegex(ValueError,"every design dimension"):
            self.review("critique",c)
        c=json.loads(json.dumps(base))
        c["design"]["noise"]["images"]=["v1-screen.png"]
        with self.assertRaisesRegex(ValueError,"cite"):
            self.review("critique",c)
        c=json.loads(json.dumps(base))
        c["issues"]=[{**issue,"issue":"Three stacked cards repeat the same header"}]
        c["frames"]=list(c["frames"].values())
        self.review("critique",c)
        saved=storage.get(self.home,self.s,"v15-critique.json")
        self.assertIn("fullWidthControls",saved["signals"])

    def test_reference_comparison_required(self):
        storage.put(self.home,self.s,"references.json",[dict(id="maps",kind="product",app="Maps")])
        c=self.load("critique")
        with self.assertRaisesRegex(ValueError,"side by side"):
            self.review("critique",c)
        c["comparisons"]=[dict(image="v15-screen.png",ref="maps",aspect="list density",observation="Maps rows are 2 lines, ours 3")]
        self.review("critique",c)

    def test_principle_must_match_the_reviewed_frame(self):
        frames=evidence.batch(self.home,self.s)
        source="v15-screen.png"
        ref=dict(id="maps",kind="product")
        storage.put(self.home,self.s,"references.json",[ref])
        storage.put(self.home,self.s,"design-dna.json",dict(principles=[dict(id="rank",refs=["maps"])]))
        storage.put(self.home,self.s,"v15-mapping.json",dict(applications=[
            dict(principle="rank",screen=frames[source]["screen"])]))
        c=self.load("critique")
        item=dict(image=source,ref="maps",aspect="ranking",observation="The first entry is highlighted.")
        c["comparisons"]=[item]
        with self.assertRaisesRegex(ValueError,"applied principle"):
            self.review("critique",c)
        item.update(principle="rank",image="v15-step1-screen.png")
        with self.assertRaisesRegex(ValueError,"applied principle"):
            self.review("critique",c)
        item["image"]=source
        self.review("critique",c)
        self.assertEqual(self.s["phase"],"audit")

    def test_no_reused_screenshot(self):
        frames=evidence.batch(self.home,self.s)
        self.s["refinementBase"]={"images":list(frames),"probes":[]}
        with self.assertRaisesRegex(ValueError,"fresh evidence"):
            evidence.compare(self.home,self.s,frames)

    def test_button_pixels(self):
        for name,expected in [("before",False),("after",True)]:
            report=evidence.sample((ROOT/(name+".png")).read_bytes(),[420,2330,790,2450])
            self.assertEqual(report["passed"],expected)
