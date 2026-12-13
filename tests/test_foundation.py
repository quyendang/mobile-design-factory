import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
from mdf import backup,cli,storage,maintenance


class Foundation(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        self.home=base/"home"
        self.root=base/"first"
        self.other=base/"other"
        self.root.mkdir()
        self.other.mkdir()
        (self.root/"A.swift").write_text("import SwiftUI")
        env=patch.dict("os.environ",MDF_HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.parser=cli.parser()[0]

    def call(self,*args,other=False):
        return cli.run(self.parser.parse_args([*args,"--project",str(self.other if other else self.root)]))

    def preview(self):
        state=self.call("analyze")
        with closing(sqlite3.connect(self.home/"mdf.sqlite3")) as db:
            db.execute("PRAGMA user_version=1")
        return state

    def test_upgrade_rollback(self):
        s=self.preview()
        self.assertEqual(self.call("status")["revision"],s["revision"])
        restored=self.home.parent/"restored"
        backup.restore(next(self.home.glob("backups/preview-*.zip")),restored)
        with closing(sqlite3.connect(restored/"mdf.sqlite3")) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],1)
            self.assertEqual(storage.current(db,self.root)[1]["runId"],s["runId"])

    def test_upgrade_abort(self):
        s=self.preview()
        (self.home/s["artifacts"]["product-brief.md"]["path"]).write_bytes(b"bad")
        with self.assertRaises(ValueError):
            self.call("status")
        with closing(sqlite3.connect(self.home/"mdf.sqlite3")) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],1)

    def test_cache(self):
        s=self.call("analyze")
        self.assertEqual(self.call("cache","--purge")["purged"],1)
        self.assertEqual(self.call("resume")["runId"],s["runId"])
        self.assertEqual(self.call("cache")["cacheEntries"],1)

    def test_render_competition(self):
        self.call("analyze")
        with closing(storage.connect(self.home)) as db,storage.transaction(db):
            _,s=storage.current(db,self.root)
            s.update(phase="render",status="pending",framework="SwiftUI")
            storage.save(db,s,"fixture")
        def overlapping(*args):
            self.assertEqual(self.call("analyze",other=True)["phase"],"brief")
            with self.assertRaisesRegex(ValueError,"already rendering"):
                self.call("render")
            self.call("pause")
        with patch("mdf.native.render",overlapping), self.assertRaisesRegex(ValueError,"stale result"):
            self.call("render")
        self.assertEqual(self.call("resume")["phase"],"render")
        with maintenance.lease(self.home,s["projectId"]):
            pass

    def test_cross_project_artifact(self):
        a=self.call("analyze")
        b=self.call("analyze",other=True)
        a["artifacts"]["product-brief.md"]=b["artifacts"]["product-brief.md"]
        with self.assertRaisesRegex(ValueError,"artifact path"):
            storage.get(self.home,a,"product-brief.md")
