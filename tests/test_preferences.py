from contextlib import closing
import json
import sqlite3
import test_pipeline
from test_pipeline import FLOWS, ROOT
import unittest

class Recall(unittest.TestCase):
    setUp=test_pipeline.Pipeline.setUp
    run_cli=test_pipeline.Pipeline.run_cli
    start=test_pipeline.Pipeline.start
    def test_next_design(self):
        self.run_cli("design")
        source=self.run_cli("memory","save","--note","10","--tags","token:row")["memory"]["id"]
        self.run_cli("memory","promote","--id",source,"--confirm")
        self.run_cli("memory","save","--note","6","--tags","token:row")
        self.run_cli("memory","save","--note","8","--tags","token:row","--kind","inferred")
        self.run_cli("memory","save","--note","Quá nhiều thẻ","--tags","reject:cards")
        self.run_cli("memory","save","--kind","temporary","--note","tạm")
        self.run_cli("design","--new","--mode","auto")
        self.assertEqual([m["note"] for m in self.run_cli("next")["preferences"]],["Quá nhiều thẻ","6"])
        self.start()
        self.run_cli("concepts",data=FLOWS)
        self.run_cli("select","--concept","browse","--reason","test")
        s=self.run_cli("prototype","--tokens",data=test_pipeline.ACCENT)
        self.assertEqual(json.loads((self.home/s["artifacts"]["v1-tokens.json"]["path"]).read_text())["row"],6)
        self.project=ROOT/"examples/Ledger"
        self.assertEqual([m["note"] for m in self.run_cli("design")["preferences"]],["10"])

    def test_archive(self):
        self.run_cli("design")
        key=self.run_cli("memory","save","--note","Đậm","--tags","typography:title")["memory"]["id"]
        data=self.run_cli("memory","export")
        self.assertEqual(set(data),{"schemaVersion","memory"})
        self.run_cli("memory","delete","--id",key)
        bad=dict(data["memory"][0],scope="global",tags="reject:X")
        self.run_cli("memory","import",data={"memory":[bad,*data["memory"]]},fail=True)
        self.assertFalse(self.run_cli("status")["preferences"])
        for count in (1,0):
            self.assertEqual(self.run_cli("memory","import",data=data)["memory"]["imported"],count)
        self.assertEqual(self.run_cli("memory","find","--note","dam")["memory"][0]["note"],"Đậm")
        self.run_cli("memory","disable")
        self.assertFalse(self.run_cli("resume")["preferences"])
        self.run_cli("memory","import",data=data,fail=True)
        self.run_cli("memory","enable")
        with closing(sqlite3.connect(self.home/"mdf.sqlite3")) as db, db:
            db.execute("UPDATE memory SET created='2020-01-01T00:00:00+00:00'")
        self.assertFalse(self.run_cli("next")["preferences"])
        self.run_cli("memory","save","--tags","token:row","--note","30",fail=True)
