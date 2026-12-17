import tempfile
from pathlib import Path
from unittest import TestCase
from mdf import intent, storage, workflow


class Intent(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.s = storage.new("p1", {"mode": "auto"})
        self.s["tastePolicy"] = 1
        storage.put(self.home, self.s, "references.json", [{"id": k} for k in ("a", "b", "c", "d", "e", "monzo", "venmo")])

    def test_constraints_rule_out_colors_and_dark(self):
        with self.assertRaises(ValueError):
            intent.gate_constraints(self.s)
        for bad in ({}, {"appearance": []}, {"appearance": ["sepia"]},
                    {"appearance": ["light"], "avoidColors": [{"hex": "green"}]}):
            with self.assertRaises(ValueError):
                intent.constraints(self.home, self.s, bad)
        intent.constraints(self.home, self.s, {"appearance": ["light"],
                                               "avoidColors": [{"hex": "#2E9E5B", "reason": "old brand green"}]})
        intent.gate_constraints(self.s)
        with self.assertRaisesRegex(ValueError, "rules out"):
            intent.check_palette(self.s, {"accent": "#33A862"}, "x")
        intent.check_palette(self.s, {"accent": "#E8743B", "background": "#FFFFFF"}, "x")
        with self.assertRaisesRegex(ValueError, "excludes dark"):
            intent.check_theme(self.s, "dark")
        self.assertEqual(workflow.mode(self.s)["matrix"], ["light", "accessibility-large"])

    def test_pairs_or_explicit_skip(self):
        intent.constraints(self.home, self.s, {"appearance": ["light", "dark"]})
        with self.assertRaises(ValueError):
            intent.gate_visual(self.s)
        pairs = [dict(a="a", b="b", choice="a", note="calmer"), dict(a="a", b="c", choice="a"),
                 dict(a="d", b="b", choice="b"), dict(a="e", b="c", choice="none")]
        for bad in (pairs[:3], pairs + [pairs[0]], [dict(pairs[0], choice="z")] + pairs[1:],
                    [dict(pairs[0], b="zz")] + pairs[1:], {"skipped": " "}):
            with self.assertRaises(ValueError):
                intent.prefer(self.home, self.s, bad if isinstance(bad, dict) else {"pairs": bad})
        intent.prefer(self.home, self.s, {"pairs": pairs})
        saved = storage.get(self.home, self.s, intent.PAIRS)
        self.assertEqual((saved["preferred"], saved["rejected"], saved["notes"]), (["a"], ["c", "d"], ["calmer"]))
        intent.gate_visual(self.s)
        # The skill's a | b letters name the pair's side and are stored as the chosen reference ID.
        intent.prefer(self.home, self.s, {"pairs": pairs[1:] + [dict(a="monzo", b="venmo", choice="b")]})
        saved = storage.get(self.home, self.s, intent.PAIRS)
        self.assertEqual((saved["pairs"][-1]["choice"], saved["preferred"]), ("venmo", ["a", "b", "venmo"]))
        intent.prefer(self.home, self.s, {"skipped": "user wants to move on"})
        self.assertTrue(storage.get(self.home, self.s, intent.PAIRS)["skipped"])

    def test_reference_domains(self):
        refs = [dict(id=k, domain="direct") for k in "abcdefg"]
        intent.domains(self.s, [dict(id="a")], [])  # policy 1 runs keep the old rule
        self.s["tastePolicy"] = 2
        with self.assertRaises(ValueError):
            intent.domains(self.s, [dict(id="a")], [])
        refs[0]["domain"] = "outside"
        for bad_refs, maps in ((refs, [dict(ref="a")]),  # 1 of 7 is under 30%
                               ([dict(r, domain="adjacent") if r["id"] in "bc" else r for r in refs], [dict(ref="b")]),
                               ([dict(r, domain="adjacent") if r["id"] in "abc" else r for r in refs], [dict(ref="a")])):
            with self.assertRaises(ValueError):
                intent.domains(self.s, bad_refs, maps)
        good = [dict(r, domain="adjacent") if r["id"] in "bc" else r for r in refs]
        intent.domains(self.s, good, [dict(ref="a")])
        self.s["options"]["mode"] = "quick"
        intent.domains(self.s, refs, [])

    def test_user_decides_and_legacy_runs(self):
        self.s["exploration"] = dict(rendered={"x": 1, "y": 2})
        self.assertTrue(intent.user_decides(self.s))
        self.s["exploration"] = dict(rendered={"x": 1})
        self.assertFalse(intent.user_decides(self.s))
        legacy = storage.new("p1", {"mode": "auto"})
        legacy["exploration"] = dict(rendered={"x": 1, "y": 2})
        self.assertFalse(intent.user_decides(legacy))
        intent.gate_visual(legacy)
