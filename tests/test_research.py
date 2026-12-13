import json
from unittest import TestCase
import test_pipeline as fixtures


class Research(TestCase):
    setUp=fixtures.Pipeline.setUp
    run_cli=fixtures.Pipeline.run_cli
    def test_products(self):
        for product in ("Ledger","Tasks"):
            self.project=fixtures.ROOT/"examples"/product
            data=json.loads((self.project.parent/(product.lower()+"-study")/"evidence.json").read_text())
            self.run_cli("design","--mode","auto","--brief","Private internal 812")
            fixtures.choose_provider(self)
            s=self.run_cli("references",data=data)
            def read(name):
                return json.loads((self.home/s["artifacts"][name]["path"]).read_text())
            self.assertNotIn("812",str(read("research-plan.json")["queries"]))
            self.assertEqual(len(read("coverage.json")["products"]),2)
            s=self.run_cli("rate","flag","like","--note","fixture")
            self.assertIn("preferences.json",s["workflow"]["inputs"])
            self.assertEqual(read("preferences.json")["flag"]["vote"],"like")
            self.run_cli("rate","ghost","like","--note","fixture",fail=True)

    def test_mapping(self):
        self.run_cli("design","--mode","auto")
        data=json.loads(json.dumps(fixtures.EVIDENCE))
        data["dna"]["mapping"]=[dict(ref="ghost",principle="list",native="List")]
        fixtures.choose_provider(self)
        self.run_cli("references",data=data,fail=True)
        self.assertNotIn("coverage.json",self.run_cli("status")["artifacts"])
