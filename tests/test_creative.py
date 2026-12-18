import copy
import io
import base64
from unittest import skipUnless
from importlib.util import find_spec
import hashlib
import json
from pathlib import Path
from unittest import TestCase
import test_pipeline as fixtures
from contextlib import closing
from mdf import sandbox, storage, explore

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = json.loads((ROOT / "examples/creative/trails.json").read_text())
APP = "@main struct A: App { var body: some Scene { WindowGroup { Text(\"x\") } } }\n"


def tree(path):
    return hashlib.sha256(b"".join(p.relative_to(path).as_posix().encode() + p.read_bytes()
                                   for p in sorted(path.rglob("*")) if p.is_file())).hexdigest()


def png(red, green, text=""):
    if not find_spec("PIL"):
        return bytes([red,green])
    from PIL import Image, PngImagePlugin
    data = io.BytesIO()
    meta = PngImagePlugin.PngInfo()
    meta.add_text("note",text)
    Image.new("RGB",(16,16),(red,green,0)).save(data,format="PNG",pnginfo=meta)
    return data.getvalue()


class Policy(TestCase):
    @skipUnless(find_spec("PIL"),"pixel decoding requires Pillow")
    def test_duplicate_pixels_ignore_metadata(self):
        self.assertEqual(explore.pixel_hash(png(1,2,"x")), explore.pixel_hash(png(1,2,"y")))
        self.assertNotEqual(explore.pixel_hash(png(1,2)), explore.pixel_hash(png(1,3)))

    def test_single_screen_direction(self):
        shot = dict(do="screenshot",screen="summary")
        self.assertEqual(sandbox.journey([shot],single=True),(["summary"],[]))
        self.assertRaises(ValueError,sandbox.journey,[shot])

    @skipUnless(find_spec("PIL"),"optional PNG import requires Pillow")
    def test_embedded_png(self):
        data = base64.b64encode(png(2,3,"remove")).decode()
        swift = sandbox.artwork({"portrait":data})
        self.assertIn("img_portrait",swift)
        self.assertNotIn(data,swift)
        for images in ({"../bad":data},{"bad":"file:///etc"},{"logo":"YWJj"},{}):
            self.assertRaises(ValueError,sandbox.artwork,images)

    def test_legacy_exploration(self):
        state = dict(phase="critique",status="pending",version=1,drafting="a",options={"mode":"guided"},
                     exploration=dict(pending=["a"],rendered={}))
        explore.after_render(state,None)
        self.assertEqual(state["status"],"awaiting_approval")

    def test_sample_passes_and_imports_are_hoisted(self):
        src = sandbox.check(SAMPLE["files"])
        self.assertTrue(src.startswith("import Charts\nimport SwiftUI\n"))
        self.assertEqual(src.count("@main"), 1)

    def test_denied_apis(self):
        for snippet in ("let m = FileManager.default", "let d = Data(contentsOf: u)", "URLSession.shared",
                        "AsyncImage(url: u)", "Link(\"x\", destination: u)", "let p = ProcessInfo.processInfo",
                        "UIApplication.shared.open(u)", "dlopen(nil, 0)", "@_silgen_name(\"x\") func f()",
                        "UserDefaults(suiteName: \"g\")", "let x: UnsafeMutablePointer<Int>", "try s.write(to: u)",
                        "UIPasteboard.general", "Bundle(path: p)", "MKLocalSearch(request: r)",
                        "let m = CLLocationManager()", "MKDirections(request: r)"):
            with self.subTest(snippet):
                with self.assertRaisesRegex(ValueError, "not allowed"):
                    sandbox.check({"A.swift": APP + snippet})

    def test_common_swiftui_is_not_flagged(self):
        sandbox.check({"A.swift": APP + "let f = Font.system(size: 12)\nvar a=[1]; a.append(contentsOf: [2])\n"
                                        "let l = NavigationLink(\"x\", value: 1)\n// FileManager in a comment is fine\n"})

    def test_imports_files_and_entry(self):
        for files, why in (({"A.swift": "import CoreLocation\n" + APP}, "CoreLocation"), ({"A.swift": "import Darwin\n" + APP}, "Darwin"),
                           ({"../A.swift": APP}, "unsafe file name"), ({"A.swift": "struct X {}"}, "@main"),
                           ({"A.swift": APP, "B.swift": APP}, "@main"), ({"A.swift": APP + "x" * 400_001}, "400 KB")):
            with self.subTest(why):
                with self.assertRaisesRegex(ValueError, why):
                    sandbox.check(files)

    def test_journey_generates_interactions(self):
        screens, unverified = sandbox.journey(SAMPLE["journey"])
        self.assertEqual(screens, ["start", "garden", "saved-garden"])
        self.assertEqual(unverified, ["success haptic when saving"])
        test = sandbox.swift_test(SAMPLE["journey"] + [{"do": "type", "id": "f", "text": "\"); evil()"},
                                                         {"do": "longPress", "id": "r", "duration": 1.5}])
        for token in ("adjust(toNormalizedSliderPosition: 0.0)", "swipeLeft()", "MDFShot-", "MDF_LANGUAGE",
                      "press(forDuration: 1.5)", "waitForExistence"):
            self.assertIn(token, test)
        self.assertNotIn("evil", test)
        self.assertIn('reveal("f").tap()', test)
        self.assertNotIn('element.identifier', test)
        for bad in ([{"do": "tap", "id": "x"}, {"do": "screenshot", "screen": "a"}], [{"do": "screenshot", "screen": "a"}],
                    [{"do": "screenshot", "screen": "a"}, {"do": "tap", "id": "x\")"}],
                    [{"do": "screenshot", "screen": "a"}, {"do": "shell", "id": "x"}]):
            with self.assertRaises(ValueError):
                sandbox.journey(bad)

    def test_control_claims_match_source(self):
        src = sandbox.check(SAMPLE["files"])
        sandbox.controls(SAMPLE["controls"], src, {"detail"})
        fake = dict(SAMPLE["controls"][0], id="toggle", implementation="Toggle")
        with self.assertRaisesRegex(ValueError, "not found"):
            sandbox.controls([fake], src, {"detail"})
        custom = dict(SAMPLE["controls"][0], kind="custom")
        with self.assertRaisesRegex(ValueError, "product reason"):
            sandbox.controls([custom], src, {"detail"})
        with self.assertRaisesRegex(ValueError, "unknown reference"):
            sandbox.controls([dict(SAMPLE["controls"][0], refs=["ghost"])], src, set())


class Engine(TestCase):
    setUp = fixtures.Pipeline.setUp
    run_cli = fixtures.Pipeline.run_cli
    start = fixtures.Pipeline.start

    def test_creative_prototype_reuses_pipeline(self):
        before = tree(self.project)
        self.run_cli("design","--mode","auto","--directions","1")
        fixtures.choose_provider(self)
        self.run_cli("references",data=fixtures.EVIDENCE)
        self.run_cli("concepts", data=fixtures.FLOWS)
        self.run_cli("select", "--concept", "time", "--reason", "creative")
        self.run_cli("prototype", "--engine", "creative", "--tokens", data=SAMPLE, fail=True)
        bad = copy.deepcopy(SAMPLE)
        bad["files"]["Leak.swift"] = "let x = FileManager.default"
        self.run_cli("prototype", "--engine", "creative", data=bad, fail=True)
        s = self.run_cli("prototype", "--engine", "creative", data=SAMPLE)
        self.assertEqual((s["engine"], s["phase"], s["framework"]), ("creative", "render", "SwiftUI"))
        for name in ("Lab.swift", "FlowTests.swift", "test-path.json", "journey.json", "controls.json", "creative.json", "system.json"):
            self.assertIn("v1-" + name, s["artifacts"])
        plan = json.loads((self.home / s["artifacts"]["v1-test-path.json"]["path"]).read_text())
        self.assertEqual(plan["screens"], ["start", "garden", "saved-garden"])
        self.assertEqual(len(plan["path"]) + 1, len(plan["screens"]))
        self.assertEqual(tree(self.project), before)


def direction(id, composition, typography, density, components="system list", imagery="none", color="ink",
              accent="#2B3A55"):
    return dict(id=id, name=id, thesis="fixture thesis", screens=["start", "garden"], refs=["browse"],
                palette={"accent": accent}, basis=dict(domain="short city walks", audience="office workers at lunch",
                context="one hand, outdoors", personality="calm, practical", color="ink of a paper trail map",
                preference="no recorded preference, the user skipped the pairs"),
                axes=dict(composition=composition, typography=typography, density=density,
                          components=components, imagery=imagery, color=color))


class Exploration(TestCase):
    setUp = fixtures.Pipeline.setUp
    run_cli = fixtures.Pipeline.run_cli
    start = fixtures.Pipeline.start

    def rendered(self, duplicate=False):
        """Stand-in for a Simulator render: the CLI's post-render hook on the stored state."""
        self.home = self.home.resolve()
        with closing(storage.connect(self.home)) as db, storage.transaction(db):
            _, s = storage.current(db, self.project)
            s["phase"] = "critique"
            prefix = f"v{s['version']}-"
            for step, screen in enumerate(storage.get(self.home,s,prefix+"test-path.json")["screens"]):
                stem = prefix + (f"step{step}-" if step else "")
                name = stem+"screen.png"
                storage.put(self.home,s,name,png(s['version'],0 if duplicate else step, str(step)))
                storage.put(self.home,s,stem+"capture.json",dict(screen=screen,step=step,run=s["runId"],
                    project=s["projectId"],concept=s["selected"],variant=prefix,flow="passed",method="native-runtime",
                    sha256=s["artifacts"][name]["sha256"],source=s["artifacts"][prefix+"Lab.swift"]["sha256"]))
            explore.after_render(s,self.home)
            storage.save(db, s, "fixture-render")
        return s

    def test_two_directions_then_choose(self):
        self.start()
        self.run_cli("concepts", data=fixtures.FLOWS)
        s = self.run_cli("select", "--concept", "time", "--reason", "auto")
        self.assertEqual(s["workflow"]["next"], "directions")
        self.run_cli("prototype","--engine","creative",data=SAMPLE,fail=True)
        cosmetic = [direction("calm", "list", "system", "airy", color="green"),
                    direction("bold", "list", "system", "airy", color="orange")]
        self.run_cli("directions", data={"directions": cosmetic}, fail=True)
        self.run_cli("directions", data={"directions": cosmetic[:1]}, fail=True)
        real = [direction("calm", "single list with live filter", "system text styles", "airy"),
                direction("map", "full-bleed map with bottom sheet", "rounded numerals", "dense", components="map and sheet",
                          accent="#C2410C"),
                direction("track", "timeline of the walk", "condensed serif headings", "medium", components="scroll timeline",
                          accent="#7A1F3D")]
        self.run_cli("directions", data={"directions": cosmetic + real[2:]}, fail=True)
        no_basis = json.loads(json.dumps(real))
        del no_basis[0]["basis"]
        self.run_cli("directions", data={"directions": no_basis}, fail=True)
        no_refs = json.loads(json.dumps(real))
        no_refs[1]["refs"] = ["ghost"]
        self.run_cli("directions", data={"directions": no_refs}, fail=True)
        self.run_cli("directions", data={"directions": [dict(x,screens=["start"]) for x in real]}, fail=True)
        url = "https://mobbin.com/screens/00b6daa3-72b9-48bd-900c-32b17058bb8b"
        apps = ["Fi", "Tiimo", "Bevel"]
        (self.home/"taste.json").write_text(json.dumps(dict(schemaVersion=1, likedApps=apps, traits=[
            dict(id=i, axis="typography", trait=i, status="confirmed", sources=[dict(app=a, url=url) for a in apps])
            for i in ("numerals", "calm")])))
        ghost = [dict(real[0], taste=dict(follows=["ghost"], how="x"))] + real[1:]
        self.run_cli("directions", data={"directions": ghost}, fail=True)  # only confirmed traits
        self.run_cli("directions", data={"directions": [dict(real[0], concept="nope")] + real[1:]}, fail=True)
        follows = dict(follows=["numerals"], how="rounded numerals make the count readable at a glance")
        real = [dict(real[0], taste=follows)] + real[1:]  # taste is optional: no quota
        s = self.run_cli("directions", data={"directions": real})
        self.assertEqual(s["workflow"]["next"], "prototype --engine creative --direction calm")
        (self.home/"taste.json").unlink()
        self.assertEqual([w["direction"] for w in s["neutrality"] if w["kind"] == "model-default"], ["map"])
        self.run_cli("prototype", "--engine", "creative", data=SAMPLE, fail=True)  # must name the direction
        bad = copy.deepcopy(SAMPLE)  # captures saved-garden, outside the direction's screens
        self.run_cli("prototype", "--engine", "creative", "--direction", "calm", data=bad, fail=True)
        small = copy.deepcopy(SAMPLE)
        small["journey"] = [j for j in SAMPLE["journey"] if j.get("screen") != "saved-garden"]
        missing = dict(small,journey=[dict(do="screenshot",screen="start")]*2)
        self.run_cli("prototype", "--engine", "creative", "--direction", "calm", data=missing, fail=True)
        self.run_cli("prototype", "--engine", "creative", "--direction", "calm", data=small)
        failed = self.rendered(duplicate=True)
        self.assertEqual(failed["status"],"failed")
        self.assertIn("duplicate screenshot",failed["blockers"][0])
        self.assertEqual(failed["exploration"]["rendered"],{})
        self.run_cli("retry")
        self.run_cli("prototype", "--engine", "creative", "--direction", "calm", data=small)
        s = self.rendered()
        self.assertEqual((s["phase"], s["exploration"]["rendered"]), ("prototype", {"calm": 2}))
        for name in ("map", "track"):
            self.run_cli("prototype", "--engine", "creative", "--direction", name, data=small)
            s = self.rendered()
        self.assertEqual((s["phase"], s["status"]), ("direction", "pending"))
        self.assertEqual(self.run_cli("status")["workflow"]["next"], "compare")
        self.run_cli("prototype", "--engine", "creative", "--direction", "calm", data=small)  # one rebuild
        s = self.rendered()
        self.assertEqual((s["phase"], s["exploration"]["revised"]), ("direction", {"calm": 1}))
        self.run_cli("prototype", "--engine", "creative", "--direction", "calm", data=small, fail=True)
        self.run_cli("direction","--choose","map","--reason","early",fail=True)
        p = self.run_cli("compare","--packet")
        self.assertEqual(set(p),{"run","brief","platform","frames"})
        self.assertEqual(len(p["frames"]),6)
        from unittest.mock import patch
        with patch.object(explore, "pixel_hash", side_effect=AssertionError("redundant decode")):
            self.assertEqual(explore.packet(self.home, s), p)
            path = Path(next(iter(p["frames"].values()))["path"])
            original = path.read_bytes()
            try:
                path.write_bytes(original + b"x")
                with self.assertRaises(ValueError):
                    explore.packet(self.home, s)
            finally:
                path.write_bytes(original)
        report = dict(run=p["run"],reviewer="independent",recommendation="map",reason="visible route",
            frames={k:dict(sha256=v["sha256"],observed="visible "+v["screen"],tradeoff="less space for text")
                    for k,v in p["frames"].items()},
            comparisons={k:dict(preferred="map",reason="route stays visible") for k in ["start","garden"]})
        self.run_cli("compare",data=dict(report,reviewer="separate-pass"),fail=True)
        self.run_cli("compare",data=dict(report,comparisons={}),fail=True)
        stale=copy.deepcopy(report)
        next(iter(stale["frames"].values()))["sha256"]="wrong"
        self.run_cli("compare",data=stale,fail=True)
        s=self.run_cli("compare",data=report)
        # With several directions the user decides, even in auto mode; the critic only recommends.
        self.assertEqual((s["workflow"]["next"], s["status"]), ("approve direction", "awaiting_approval"))
        self.run_cli("direction", "--choose", "map", "--reason", "critic pick", fail=True)
        approve = ("approve", "direction", "--run", s["runId"], "--revision", str(s["revision"]))
        self.run_cli(*approve, "--direction", "ghost", "--reason", "x", fail=True)
        s = self.run_cli(*approve, "--direction", "map", "--reason", "map carries the product")
        self.assertEqual((s["phase"], s["chosenDirection"]["version"]), ("prototype", 3))
        self.assertEqual(s["workflow"]["next"], "prototype")
        chosen = json.loads((self.home / s["artifacts"]["direction.json"]["path"]).read_text())
        self.assertEqual(chosen["axes"]["composition"], "full-bleed map with bottom sheet")
        self.assertEqual(chosen["criticRecommendation"], "map")
        self.assertEqual(self.run_cli("calibration"), dict(decisions=1, agreed=1, rate=1.0))
        # A second project choosing the same accent and structure is told so.
        self.project = ROOT / "examples/Tasks"
        self.start()
        self.run_cli("concepts", data=fixtures.FLOWS)
        self.run_cli("select", "--concept", "time", "--reason", "auto")
        again = [real[1], direction("plain", "single list with live filter", "system text styles", "airy", accent="#3F6212"),
                 direction("grid", "two column grid", "large numerals", "dense", components="grid cells", accent="#1E3A8A")]
        s = self.run_cli("directions", data={"directions": again})
        notes = [w["note"] for w in s["neutrality"] if w["kind"] == "cross-project"]
        self.assertTrue(any("accent nearly identical to Trails · map" in n for n in notes), notes)
        self.assertTrue(any(n.startswith("same composition") for n in notes), notes)
        self.project = ROOT / "examples/Trails"
        s = self.run_cli("rerun", "selection")
        self.assertNotIn("exploration", s)
