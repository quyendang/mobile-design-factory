import json
import tempfile
from pathlib import Path
from unittest import TestCase
from mdf import handoff, storage


class Handoff(TestCase):
    def test_spec_points_at_approved_lab_and_screens(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            s = storage.new("p1", {"mode": "guided"})
            s.update(version=2, framework="SwiftUI", engine="creative", selected="time",
                     approvals=[dict(phase="review", revision=4)])
            storage.put(home, s, "v1-Lab.swift", "old")
            storage.put(home, s, "v2-Lab.swift", "struct Lab {}")
            storage.put(home, s, "v2-screen.png", b"png")
            storage.put(home, s, "v2-tokens.json", {"light": "#112233"})
            storage.put(home, s, "v2-controls.json", [{"id": "pick", "implementation": "Picker"}])
            storage.put(home, s, "concepts.json", [{"id": "time", "screens": [{"id": "start"}]}, {"id": "other"}])
            storage.put(home, s, "direction.json", {"id": "clock", "palette": {"accent": "#AA0000"}})
            storage.put(home, s, "product-identity.json", {"routes": [{"id": "clock"}, {"id": "path"}]})
            spec_path = handoff.build(home, s)
            spec = Path(spec_path).read_text()
            meta = storage.get(home, s, "handoff.json")
            self.assertEqual(Path(meta["source"]).read_text(), "struct Lab {}")
            self.assertEqual(len(meta["screenshots"]), 1)
            self.assertEqual(set(meta["assets"]), {"v2-Lab.swift", "v2-screen.png", "v2-tokens.json", "v2-controls.json"})
            for needle in (meta["source"], "#112233", "#AA0000", "Picker", '"start"', "side by side"):
                self.assertIn(needle, spec)
            self.assertNotIn('"other"', spec)
            self.assertNotIn('"path"', spec)
            self.assertNotIn("v1-Lab.swift", json.dumps(meta))


class ProjectRules(TestCase):
    def state(self):
        s = storage.new("p1", {"mode": "guided"})
        s.update(selected="time", approvals=[dict(phase="review", revision=4)])
        return s

    def test_creates_both_files_when_none_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            written = handoff.write_rules(root, self.state(), str(Path.home() / "x/spec.md"))
            self.assertEqual([Path(p).name for p in written], ["CLAUDE.md", "AGENTS.md"])
            text = (root / "AGENTS.md").read_text()
            self.assertIn("`~/x/spec.md`", text)
            self.assertIn("revision 4", text)

    def test_updates_only_existing_file_and_replaces_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "CLAUDE.md").write_text("# Project\n\nKeep this.\n")
            s = self.state()
            handoff.write_rules(root, s, "/a/spec.md")
            s["approvals"].append(dict(phase="review", revision=7))
            handoff.write_rules(root, s, "/b/spec.md")
            text = (root / "CLAUDE.md").read_text()
            self.assertFalse((root / "AGENTS.md").exists())
            self.assertTrue(text.startswith("# Project\n\nKeep this.\n"))
            self.assertEqual(text.count(handoff.START), 1)
            self.assertIn("/b/spec.md", text)
            self.assertNotIn("/a/spec.md", text)
