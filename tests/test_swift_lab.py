import json
from pathlib import Path
from unittest import TestCase
import test_pipeline as fixtures
from mdf import system,native


class SwiftLab(TestCase):
    setUp=fixtures.Pipeline.setUp
    run_cli=fixtures.Pipeline.run_cli

    def study(self,name,key):
        directory=fixtures.ROOT/"examples"/(name+"-study")
        def load(file):
            return json.loads((directory/(file+".json")).read_text())
        self.run_cli("design","--mode","auto")
        fixtures.choose_provider(self)
        self.run_cli("references",data=load("evidence"))
        self.run_cli("concepts",data=load("concepts"))
        if name=="route":
            self.run_cli("combine",data=load("combined"))
        self.run_cli("select","--concept",key,"--reason","test")
        spec=load("art")
        self.run_cli("direction",data=spec["direction"])
        return spec

    def read(self,s,key):
        return (self.home/s["artifacts"][key]["path"]).read_text()

    def test_trails_hybrid(self):
        spec=self.study("route","time-compare")
        s=self.run_cli("prototype","--tokens","--test-path","1","1","0",data=spec["tokens"])
        self.assertEqual(json.loads(self.read(s,"v1-test-path.json"))["screens"],["start","medium","garden","saved-garden"])
        self.assertNotIn("MDF_",self.read(s,"v1-Lab.swift"))
        self.assertIn("XCUIScreen.main",self.read(s,"v1-FlowTests.swift"))
        self.assertEqual(json.loads(self.read(s,"v1-system.json"))["components"]["medium"]["row"],"compare")
        self.run_cli("rerun","prototype")
        b=self.run_cli("prototype","--test-path","0","0")
        self.assertEqual(s["designRevision"],b["designRevision"])
        self.run_cli("rerun","prototype")
        c=self.run_cli("prototype","--tokens",data={"row":10})
        self.assertEqual(c["designRevision"],2)

    def test_signed_metrics(self):
        self.project=fixtures.ROOT/"examples/Ledger"
        spec=self.study("ledger","rank")
        spec["tokens"]["components"]["rank"]["values"][1]=27
        self.run_cli("prototype","--tokens",data=spec["tokens"],fail=True)
        spec["tokens"]["components"]["rank"]["values"][1]=-27
        s=self.run_cli("prototype","--tokens",data=spec["tokens"])
        self.assertEqual(s["framework"],"SwiftUI")
        self.assertIn("BalanceChart",self.read(s,"v1-Lab.swift"))

    def test_invalid_appearance(self):
        for patch in [{"light":"#FFFFFF"},{"components":{"no-such-page":{}}},{"row":False},
                      {"typeface":"other"},{"components":{"start":{"row":"script"}}}]:
            with self.assertRaises(ValueError):
                system.resolve(fixtures.FLOWS["concepts"][0],{},patch)
        self.assertAlmostEqual(system.contrast("#000000","#FFFFFF"),21)

    def test_reject_missing_capture(self):
        with self.assertRaisesRegex(ValueError,"expected one"):
            native.read_shots(self.home,[],["root"],"device")
        fake={"suggestedHumanReadableName":"MDFShot-0-root.png","deviceId":"other","isAssociatedWithFailure":False}
        with self.assertRaisesRegex(ValueError,"another device"):
            native.read_shots(self.home,[{"attachments":[fake]}],["root"],"device")

    def test_variant_requires_verified_capture(self):
        self.study("route","time-compare")
        self.run_cli("variant",fail=True)
        self.run_cli("prototype","--tokens",data=fixtures.ACCENT)
        self.run_cli("variant",fail=True)
        self.assertEqual(self.run_cli("status")["version"],1)

    def test_detail_metric(self):
        spec=self.study("route","time-compare")
        spec["tokens"]["components"]["garden"]["metrics"][0]["value"]="99 phút"
        self.run_cli("prototype","--tokens",data=spec["tokens"],fail=True)
        self.assertEqual(self.run_cli("status")["phase"],"prototype")

    def test_native_navigation_and_saved_state(self):
        spec=self.study("route","time-compare")
        state=self.run_cli("prototype","--tokens","--test-path","1","1","0",data=spec["tokens"])
        src=self.read(state,"v1-Lab.swift")
        test=self.read(state,"v1-FlowTests.swift")
        for api in (".listStyle(.insetGrouped)",".navigationTitle(",".sheet(item:",".swipeActions","LabeledContent"):
            self.assertIn(api,src)
        self.assertNotIn('Image(systemName: "chevron.forward")',src)
        self.assertIn(".font(.headline).foregroundStyle(paint.surface)",src)
        colors=json.loads(self.read(state,"v1-system.json"))["primitives"]["colors"]
        for fg,bg in zip(colors["surface"],colors["accent"]):
            self.assertGreaterEqual(system.contrast(fg,bg),4.5)
        self.assertIn('let savedItem = "garden"',test)
        self.assertIn('app.buttons["collection"]',test)
        self.assertIn("app.navigationBars",test)
        self.assertNotIn("MDF_TITLES",test)
        self.run_cli("rerun","prototype")
        state=self.run_cli("prototype","--test-path","0","0")
        self.assertIn('let savedItem = "river"',self.read(state,"v2-FlowTests.swift"))
        self.assertEqual(state["designRevision"],1)

    def test_reject_invalid_sheet_mapping(self):
        spec=self.study("route","time-compare")
        flow=json.loads((fixtures.ROOT/"examples/route-study/combined.json").read_text())["concept"]
        for key,patch in [("start",{"presentation":"saved"}),("saved-garden",{"presentation":"inspection"}),
                          ("garden",{"row":"standard"}),("saved-garden",{"navigationTitle":"Wrong"}),
                          ("saved-garden",{"presentation":"custom"})]:
            tokens=json.loads(json.dumps(spec["tokens"]))
            tokens["components"][key].update(patch)
            with self.subTest(key=key,patch=patch),self.assertRaises(ValueError):
                system.resolve(flow,{},tokens)

    def test_chart_categories(self):
        folder=fixtures.ROOT/"examples/ledger-study"
        flow=json.loads((folder/"concepts.json").read_text())["concepts"][0]
        tokens=json.loads((folder/"art.json").read_text())["tokens"]
        system.resolve(flow,{},tokens)
        actions=flow["screens"][0]["actions"]
        actions[1]["label"]=actions[0]["label"]
        with self.assertRaisesRegex(ValueError,"duplicate category"):
            system.resolve(flow,{},tokens)

    def test_evidence_rejects_changed_pixels(self):
        from scripts import swiftui_review as viewer
        import shutil
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp,patch.object(viewer,"ROOT",Path(tmp)):
            root=Path(tmp)/"reports"
            root.mkdir()
            for suffix in ["Lab.swift","test-path.json","light-0.json","light-0.png"]:
                name="Ledger-"+suffix
                shutil.copyfile(viewer.EVIDENCE/name,root/name)
            viewer.evidence("Ledger","light",0,root)
            (root/"Ledger-light-0.png").write_bytes(b"wrong image")
            with self.assertRaisesRegex(ValueError,"inconsistent runtime evidence"):
                viewer.evidence("Ledger","light",0,root)
