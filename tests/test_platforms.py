import unittest
from mdf import platforms

IDIOM = dict(navigation="n", typography="t", iconography="i", surface="s", motion="m")


def direction(**over):
    d = dict(id="calm", platforms=dict(ios=dict(IDIOM), android=dict(IDIOM, navigation="NavigationBar", differs="bottom NavigationBar and a FAB replace the top toolbar action")), components=[
        dict(role="navigation", ios="TabView with glass", android="NavigationBar", reason="system"),
        dict(role="segmented", ios="Picker(.segmented)", android="SegmentedButton", reason="system"),
        dict(role="date", ios="DatePicker", android="DatePicker dialog", reason="system")])
    d.update(over)
    return d


class Platforms(unittest.TestCase):
    def test_validate(self):
        platforms.validate(direction())
        mimic = direction()
        mimic["components"][1] = dict(role="segmented", ios="Picker(.segmented)", android="Picker in a row", reason="match")
        with self.assertRaises(ValueError):
            platforms.validate(mimic)
        glass = direction()
        glass["platforms"]["android"]["navigation"] = "Liquid Glass tab bar"
        with self.assertRaises(ValueError):
            platforms.validate(glass)
        with self.assertRaises(ValueError):
            platforms.validate(direction(platforms=dict(ios=IDIOM)))
        same = direction()
        same["platforms"]["android"]["differs"] = "same"
        with self.assertRaises(ValueError):
            platforms.validate(same)

    def test_source_and_order(self):
        platforms.check_source(direction(), "android", "NavigationBar { } SegmentedButton DatePicker(")
        with self.assertRaises(ValueError):
            platforms.check_source(direction(), "ios", "TabView { } DatePicker(")
        s = dict(platformPolicy=1, options={}, classification="greenfield")
        self.assertEqual(platforms.pending([dict(id="a"), dict(id="b")], s), ["a", "a@android", "b", "b@android"])
        self.assertEqual(platforms.framework(s, "a@android"), "compose")
        self.assertEqual(platforms.framework(s, "a"), "swiftui")
        self.assertEqual(platforms.active(dict(s, options=dict(platforms=["ios"]))), ["ios"])
        self.assertEqual(platforms.active(dict(options={})), [])


class Revision(unittest.TestCase):
    def test_one_rebuild_per_direction_before_review(self):
        from mdf import explore
        ex = dict(pending=[], rendered={"a": 1}, platformRendered={"a": {"android": 2}})
        s = dict(creativePolicy=1, exploration=ex)
        self.assertTrue(explore.revisable(s, "a"))
        self.assertTrue(explore.revisable(s, "a@android"))
        self.assertFalse(explore.revisable(s, "b"))
        ex["revised"] = {"a": 1}
        self.assertFalse(explore.revisable(s, "a"))
        self.assertFalse(explore.revisable(dict(s, creativePolicy=0, exploration=dict(ex, revised={})), "a"))
        self.assertFalse(explore.revisable(dict(s, exploration=dict(ex, revised={}, pending=["b"])), "a"))
