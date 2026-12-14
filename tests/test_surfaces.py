import io
import sqlite3
import unittest
from unittest.mock import patch
from mdf import explore,surfaces

class Surfaces(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.db.row_factory=sqlite3.Row
        self.addCleanup(self.db.close)
        self.db.execute('CREATE TABLE projects(id text,path text)')
        self.s=dict(projectId='p',runId='r',options=dict(brief="Chưa có màu hay thương hiệu."))
        self.rows=[dict(id=k,name=k,axes=dict(composition=k,components=k,typography=k,density=k),
                    palette=dict(accent=a,background=b)) for k,a,b in [
                        ("a","#109666","#FAF6ED"),("b","#B71C31","#FBF6EB")]]

    def test_declared_separate_from_accent(self):
        hints=explore.neutrality(self.db,self.s,self.rows)
        self.assertIn("similar-background",[h["kind"] for h in hints])
        self.assertIn("model-default",[h["kind"] for h in hints])
        self.s["options"]["brief"]="Dùng màu xanh"
        self.assertNotIn("model-default",[x["kind"] for x in explore.neutrality(self.db,self.s,self.rows)])
        self.assertFalse(explore.COLOR_WORDS.search("shared credit"))
        self.assertTrue(explore.COLOR_WORDS.search("đỏ"))
        self.assertTrue(explore.COLOR_WORDS.search("#C33120"))

    def test_cross_project(self):
        explore.remember(self.db,self.s,self.rows[0])
        self.s["projectId"]="another"
        self.assertTrue(any(w["kind"]=="cross-project-background" for w in explore.neutrality(self.db,self.s,self.rows[1:])))
        self.assertIsNone(surfaces.declared({"accent":"#FAF6ED"}))

    def test_order(self):
        original=dict(a=1,b=2,c=3)
        self.assertEqual(surfaces.order("r",original),surfaces.order("r",dict(reversed(list(original.items())))))
        self.assertGreater(len({tuple(surfaces.order(str(i),original)) for i in range(10)}),1)

    def test_pixel_sample(self):
        try:
            from PIL import Image,ImageDraw
        except ImportError:
            self.skipTest("optional Pillow")
        im=Image.new("RGB",(160,320),"#FBF6EB")
        ImageDraw.Draw(im).rectangle((10,5,150,300),fill="blue")
        buf=io.BytesIO()
        im.save(buf,"PNG")
        self.assertEqual(surfaces.sample(buf.getvalue()),dict(hex="#FBF6EB",share=1))
        self.assertTrue(surfaces.ivory("#FBF6EB"))
        self.assertFalse(surfaces.ivory("#FFFFFF"))
        self.assertFalse(surfaces.ivory("#F2F5FB"))
        with patch.dict("sys.modules",{"PIL":None}):
            self.assertIsNone(surfaces.sample(buf.getvalue()))

    def test_group_only_like_screens(self):
        frames={k:dict(direction=k,screen='detail' if k=='c' else 'menu') for k in 'abcd'}
        with patch.object(surfaces,'sample',side_effect=lambda k:dict(hex='#FAF6ED',share=.4 if k=='d' else .98)):
            surfaces.measure(frames,lambda k:k)
        self.assertEqual(frames['a']['marginColor']['similarDirections'],['b'])
        for k in 'cd':
            self.assertNotIn('similarDirections',frames[k]['marginColor'])
