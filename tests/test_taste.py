import json
import os
import sqlite3
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from mdf import storage, backup, preferences, taste
import test_studio


class Taste(unittest.TestCase):
    setUp=test_studio.Decisions.setUp
    call=test_studio.Decisions.call
    review=test_studio.Decisions.review
    load=test_studio.Decisions.load
    post=test_studio.Decisions.post

    def test_observed_matches(self):
        refs=[dict(id="a",app="One",kind="product",viewed=True),
              dict(id="b",app="ONE",kind="concept",viewed=True),
              dict(id="c",app="One XL",kind="product",viewed=True),
              dict(id="d",app="One",kind="product",viewed=False)]
        storage.put(self.home,self.s,"references.json",refs)
        self.assertEqual(taste.observed_matches(self.home,self.s,["one"]),[dict(app="One",ref="a")])

    def test_project_apps(self):
        local=self.root/".mdf"
        local.mkdir()
        path=local/"taste.json"
        path.write_text(json.dumps(dict(schemaVersion=1,likedApps=["App A","app a","App B"])))
        with patch.dict(os.environ,MDF_TASTE_FILE=""):
            state=self.call("next")
            self.assertEqual(state["taste"]["likedApps"],["App A","App B"])
            self.assertNotIn("taste",self.call("design",other=True))
            self.assertNotIn("App A",json.dumps(self.call("check","--packet")))
            self.call("memory","disable")
            self.assertNotIn("taste",self.call("next"))
            self.call("memory","enable")
            path.write_text("{}")
            self.assertIn("tasteWarning",self.call("next"))
            with self.assertRaises(ValueError):
                self.call("memory","profile")

    def test_pin_and_promotion(self):
        self.assertFalse(self.post()["preferences"])
        state=self.call("status")
        n=self.post(remember=True,component="row",kind="reject",revision=state["revision"])["preferences"][0]
        self.assertEqual((n["screen"],n["component"],n["verdict"],n["context"]["pin"]),("moc","row","rejected",[.3,.2]))
        self.assertTrue(Path(n["imagePath"]).exists())
        self.call("design",other=True)
        for args,other in [((),False),(("--confirm",),True)]:
            with self.assertRaises(ValueError):
                self.call("memory","promote","--id",n["id"],*args,other=other)
        self.call("memory","promote","--id",n["id"],"--confirm")
        public=self.call("status",other=True)["preferences"][0]
        self.assertEqual(public["verdict"],"rejected")
        self.assertFalse(public["capture_sha"] or public["context"] or public["component"])
        self.assertNotIn("imagePath",public)
        self.assertFalse(self.call("design","--new","--mode","quick",other=True)["preferences"])

    def test_approve(self):
        state=self.post(action="approve",version=15,remember=True)
        self.assertEqual(state["preferences"][0]["verdict"],"approved")
        self.assertEqual(self.call("design","--new")["preferences"][0]["context"]["run"],self.s["runId"])

    def test_ratings_and_packet(self):
        args=("memory","save","--image",self.payload["image"],"--note","private rating note","--verdict","approved")
        for extra in [(),("--confirm","--rating","11"),("--confirm","--rating","nan")]:
            with self.assertRaises(ValueError):
                self.call(*args,*extra)
        for rating in ("10","9.8"):
            self.call(*args,"--confirm","--rating",rating)
        group=self.call("memory","profile")["memory"]["visualFeedback"][0]
        self.assertEqual((group["mean"],group["examples"]),(9.8,1))
        packet=self.call("check","--packet")
        self.assertIn("tasteExamples",packet)
        self.assertNotIn("private rating note",json.dumps(packet))
        self.assertNotIn("rating",packet["tasteExamples"][0])
        self.call("memory","disable")
        self.assertNotIn("tasteExamples",self.call("check","--packet"))
        self.call("memory","enable")
        path=Path(self.call("next")["preferences"][0]["imagePath"])
        path.write_bytes(b"bad")
        n=self.call("next")["preferences"][0]
        self.assertTrue(n["imageUnavailable"])
        self.assertNotIn("imagePath",n)

    def test_visual_roundtrip(self):
        n=self.post(remember=True)["preferences"][0]
        self.call("memory","edit","--id",n["id"],"--note","edited")
        data=self.call("memory","export")
        self.call("memory","delete","--id",n["id"])
        self.assertFalse(self.call("next")["preferences"])
        with closing(storage.connect(self.home)) as db,storage.transaction(db):
            pid=self.s["projectId"]
            with self.assertRaises(ValueError):
                preferences.restore_notes(db,pid,"project",dict(memory=[dict(data["memory"][0],capture_sha="wrong")]),self.home)
            for count in (1,0):
                self.assertEqual(preferences.restore_notes(db,pid,"project",data,self.home)["imported"],count)
        saved=self.call("next")["preferences"][0]
        self.assertEqual((saved["capture_sha"],saved["note"]),(n["capture_sha"],"edited"))

    def test_upgrade_v2(self):
        self.call("memory","save","--note","legacy")
        with closing(sqlite3.connect(self.home/"mdf.sqlite3")) as db,db:
            for col in ("screen","component","capture_sha","verdict","context"):
                db.execute("ALTER TABLE memory DROP COLUMN "+col)
            db.execute("PRAGMA user_version=2")
        self.assertEqual(self.call("next")["preferences"][0]["note"],"legacy")
        restored=self.home.parent/"v2"
        backup.restore(next(self.home.glob("backups/v2-*.zip")),restored)
        for folder,expected in ((restored,2),(self.home,3)):
            with closing(sqlite3.connect(folder/"mdf.sqlite3")) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],expected)
                self.assertEqual(db.execute("SELECT note FROM memory").fetchone()[0],"legacy")

    def test_visual_patterns(self):
        apps=["A","B","C"]
        sources=[dict(app=a,url=f"https://mobbin.com/screens/00000000-0000-0000-0000-{i:012d}") for i,a in enumerate(apps)]
        pattern=dict(task="map",idea="Keep context",sources=sources)
        self.assertEqual(taste.visual_patterns([pattern],apps)[0]["status"],"hypothesis")
        self.assertFalse(taste.visual_patterns([pattern],apps[:2]))
        sources[2]["url"]=sources[1]["url"]+"?x=1"
        self.assertFalse(taste.visual_patterns([pattern],apps))
        sources[2]["url"]="https://mobbin.com.example/screens/abc"
        with self.assertRaises(ValueError):
            taste.visual_patterns([pattern],apps)

    def test_private_hypotheses(self):
        profile=self.root/".mdf"
        profile.mkdir()
        apps=["A","B","C"]
        refs=[dict(app=a,url=f"https://mobbin.com/flows/00000000-0000-0000-0000-{i:012d}") for i,a in enumerate(apps)]
        data=dict(schemaVersion=1,likedApps=apps,visualPatterns=[dict(task="map",idea="Private idea",sources=refs)])
        (profile/"taste.json").write_text(json.dumps(data))
        with patch.dict(os.environ,MDF_TASTE_FILE=""):
            self.assertEqual(self.call("next")["taste"]["hypotheses"][0]["idea"],"Private idea")
            self.assertNotIn("Private idea",json.dumps(self.call("check","--packet")))
            self.call("memory","disable")
            self.assertNotIn("taste",self.call("next"))
