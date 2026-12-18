import json, os, tempfile, unittest
from pathlib import Path
from mdf import taste

URL = "https://mobbin.com/screens/00b6daa3-72b9-48bd-900c-32b17058bb8b"
APPS = ["Fi", "Tiimo", "Bevel", "Luma"]


def trait(tid, apps=APPS[:3]):
    return dict(id=tid, axis="typography", trait="Large rounded numerals", sources=[dict(app=a, url=URL) for a in apps])


class Traits(unittest.TestCase):
    def setUp(self):
        os.environ.pop("MDF_TASTE_FILE", None)
        tmp = Path(tempfile.mkdtemp())
        self.root, self.home = tmp/"project", tmp/"home"
        self.root.mkdir(); self.home.mkdir()

    def test_global_file_confirm_and_override(self):
        out = taste.save_traits(self.root, self.home, dict(likedApps=APPS, traits=[trait("numerals"), trait("calm")]))
        self.assertEqual(out["path"], str(self.home/"taste.json"))
        self.assertEqual(taste.confirmed(self.root, self.home), set())
        taste.confirm_traits(self.root, self.home, ["numerals"])
        self.assertEqual(taste.confirmed(self.root, self.home), {"numerals"})
        # Saving the same trait keeps it confirmed; changed text needs the user again.
        changed = dict(trait("calm"), trait="Quiet surfaces")
        taste.save_traits(self.root, self.home, dict(likedApps=APPS, traits=[trait("numerals"), changed]))
        self.assertEqual(taste.confirmed(self.root, self.home), {"numerals"})
        with self.assertRaises(ValueError):
            taste.confirm_traits(self.root, self.home, ["ghost"])
        (self.root/".mdf").mkdir()
        (self.root/".mdf"/"taste.json").write_text(json.dumps(dict(schemaVersion=1, likedApps=["Fi"])))
        self.assertEqual(taste.confirmed(self.root, self.home), set())

    def test_trait_needs_three_liked_apps(self):
        with self.assertRaises(ValueError):
            taste.save_traits(self.root, self.home, dict(likedApps=APPS, traits=[trait("x", ["Fi", "Tiimo", "Other"])]))
