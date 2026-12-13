import copy
import json
from pathlib import Path
import tempfile
import unittest
from mdf import design
from scripts.studies import build


class ConceptStudies(unittest.TestCase):
    def test_nine_journeys(self):
        with tempfile.TemporaryDirectory() as home:
            data=build(Path(home))
        self.assertEqual(len(data),3)
        for study in data:
            self.assertEqual(len(study["comparisons"]),3)
            for flow in study["concepts"]:
                nodes={n["id"]:n for n in flow["screens"]}
                node=flow["screens"][0]
                for index in flow["testPath"]:
                    node=nodes[node["actions"][index]["to"]]
                self.assertEqual(node["layout"],"result")

    def test_reordering(self):
        c=json.loads((Path(__file__).resolve().parents[1]/"examples/route-study/concepts.json").read_text())["concepts"][0]
        alias=copy.deepcopy(c)
        alias["screens"][1:]=reversed(alias["screens"][1:])
        alias["interaction"]="different words only"
        with self.assertRaisesRegex(ValueError,"cosmetic"):
            design.compare(c,alias)
