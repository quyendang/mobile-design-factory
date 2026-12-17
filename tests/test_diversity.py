import copy
import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

import test_pipeline as fixtures
import test_creative as creative
from mdf import diversity,identity,explore
from scripts import blind_pairs


class Review(unittest.TestCase):
    setUp=fixtures.Pipeline.setUp
    run_cli=fixtures.Pipeline.run_cli
    rendered=creative.Exploration.rendered

    def test_review_before_comparison(self):
        self.exercise(False)

    def test_selection_review(self):
        self.exercise(True)

    def test_finalist_review(self):
        self.exercise(True,True)

    def exercise(self,scored,duel=False):
        self.run_cli("design","--mode","auto","--finalist-review" if duel else "--selection-review" if scored else "--individual-review")
        fixtures.choose_provider(self)
        self.run_cli("references",data=fixtures.EVIDENCE)
        self.run_cli("concepts",data=fixtures.FLOWS)
        self.run_cli("select","--concept","time","--reason","auto")
        plans=[creative.direction(k,k,k,k) for k in ("first","second","third")]
        for d in plans:
            d["basis"].update(surface="plain",environment="outdoors",alternative="tinted",material="flat",data="map")
        self.run_cli("directions",data=dict(directions=plans),fail=True)
        for d in plans:
            d["palette"]["background"]="#FFFFFF"
        s=self.run_cli("directions",data=dict(directions=plans))
        self.assertIn("all-pale",[x["kind"] for x in s["neutrality"]])
        small=copy.deepcopy(creative.SAMPLE)
        small["journey"]=[j for j in small["journey"] if j.get("screen")!="saved-garden"]
        for d in plans:
            self.run_cli("prototype","--engine","creative","--direction",d["id"],data=small)
            self.rendered()
        seen={}
        def note(p):
            return dict(run=p["run"],reviewer="human",frames={k:dict(sha256=m["sha256"],observed="row",tradeoff="size") for k,m in p["frames"].items()})
        for i in range(3):
            p=self.run_cli("compare","--packet")
            self.assertEqual(p["stage"],"individual")
            self.assertNotIn("observations",p)
            self.assertEqual(len(p["frames"]),2)
            self.assertEqual({m["direction"] for m in p["frames"].values()},{p["direction"]})
            self.assertNotIn(p["direction"],seen)
            if seen:
                self.run_cli("compare",data=next(iter(seen.values())),fail=True)
            row=dict(note(p),direction=p["direction"],surface="legible",axes={k:"observation "+k for k in p["axes"]})
            if scored:
                self.assertIn("rubric",p)
                self.assertNotIn("ratings",p)
                self.run_cli("compare",data=row,fail=True)
                row["identity"]=dict(score=8,reason="title")
                for x in row["frames"].values():
                    x.update(visual=dict(score=9 if p["direction"]=="second" else 8,reason="type"),
                             task=dict(score=9,reason="navigation"))
            self.run_cli("compare",data=dict(row,recommendation="first"),fail=True)
            self.run_cli("compare",data=dict(row,axes={}),fail=True)
            seen[p["direction"]]=row
            self.assertEqual(self.run_cli("compare",data=row)["workflow"]["next"],"compare")
            self.run_cli("direction","--choose","first","--reason","skip",fail=True)
        p=self.run_cli("compare","--packet")
        self.assertEqual(p["observations"],seen)
        self.assertEqual(len(p["pairs"]),6)
        for pair in p["pairs"]:
            self.assertEqual({p["frames"][k]["screen"] for k in pair["images"]},{pair["screen"]})
        report=dict(note(p),recommendation="first",reason="clear",runnerUp="second",surfaceDecision="clear page",
                    comparisons={k:dict(preferred="first",reason="visible") for k in ("start","garden")})
        self.run_cli("compare",data=report,fail=True)
        report["pairs"]=[dict(images=x["images"],differences=[],evidence="same layout") for x in p["pairs"]]
        self.run_cli("compare",data=dict(report,pairs=[report["pairs"][0]]*6),fail=True)
        if scored:
            self.assertEqual(p["visualLeaders"],["second"])
            report["comparisons"]["garden"]["preferred"]="second"
            self.run_cli("compare",data=report,fail=True)
            report.update(selectionReason="clear on both screens",tradeoffs={k:dict(visual="type",task="routing") for k in ("first","second")})
        result=self.run_cli("compare",data=report)
        if scored:
            self.assertTrue(result["selectionReview"]["split"])
            self.assertEqual(result["exploration"]["finalists"],["first","second"])
            self.run_cli("direction","--choose","third","--reason","unchecked",fail=True)
        if duel:
            self.assertEqual(result["workflow"]["next"],"compare")
            self.run_cli("direction","--choose","first","--reason","skip",fail=True)
            q=self.run_cli("compare","--packet")
            self.assertEqual(q["stage"],"finalists")
            self.assertEqual(q["candidates"],["first","second"])
            self.assertEqual(len(q["frames"]),4)
            for key in ("ratings","observations","recommendation","identity"):
                self.assertNotIn(key,q)
            pick=dict(preferred="second",reason="visual hierarchy")
            last=dict(note(q),lock=q["lock"],recommendation="second",reason="two readable screens",
                      comparisons={k:dict(visual=pick,task=pick) for k in ("start","garden")},identity=pick)
            for bad in (dict(lock="old"),dict(recommendation="third"),dict(comparisons={}),
                        dict(identity=dict(pick,preferred="third")),dict(frames=report["frames"])):
                self.run_cli("compare",data=dict(last,**bad),fail=True)
            outcome=self.run_cli("compare",data=last)
            self.assertEqual(outcome["selectionReview"]["recommendation"],"first")
            self.assertEqual(outcome["finalReview"]["recommendation"],"second")
            self.run_cli("compare",data=last,fail=True)
            self.run_cli("direction","--choose","first","--reason","wrong",fail=True)
        s=self.run_cli("status")
        self.run_cli("approve","direction","--run",s["runId"],"--revision",str(s["revision"]),
                     "--direction","second" if duel else "first","--reason","clear navigation")

    def test_identity_isolation(self):
        routes=[dict(id=k,signature=k,cues={}) for k in ("a","b")]
        with patch.object(identity,"get",return_value=dict(promise="goal",avoid="noise",routes=routes)):
            p=dict(direction="b")
            identity.review(None,dict(artifacts={identity.FILE:1}),p)
            self.assertEqual(p["identity"]["routes"],routes[1:])

    def test_no_hard_color_quota(self):
        d=dict(palette={"background":"#001122"},basis=dict(surface="brand",environment="night",alternative="fixed",material="matte",data="timeline"))
        diversity.validate_plan(d)
        self.assertEqual(diversity.hints([dict(d,id="a"),dict(d,id="b")])[0]["kind"],"shared-treatment")
        d["basis"]["environment"]=" "
        with self.assertRaises(ValueError):diversity.validate_plan(d)

    def test_rendered_pale_only_for_reliable_same_screen_samples(self):
        frames={i:dict(screen="home",marginColor=dict(share=.8,hex="#FFF7EC")) for i in range(2)}
        frames[2]=dict(screen="detail")
        self.assertEqual(diversity.measured_hints(frames),["home"])
        frames[0]["marginColor"]["share"]=.59
        self.assertEqual(diversity.measured_hints(frames),[])
        frames[0]["marginColor"]=dict(share=.9,hex="#222222")
        self.assertEqual(diversity.measured_hints(frames),[])

    def test_balanced(self):
        for n in range(1,14):
            layout=blind_pairs.assign(list(range(n)),["old","new"])
            self.assertEqual(len(layout),n)
            left=sum(next(iter(row.values()))=="old" for row in layout.values())
            self.assertEqual(abs(2*left-n),n%2)
            self.assertTrue(all(set(row.values())=={"old","new"} for row in layout.values()))

    @unittest.skipUnless(find_spec("PIL"),"requires PNG support")
    def test_sealed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            args=d,d/'ballot',d/'private/key.json',['one','two'],['dev-1','dev-2'],['home']
            for task in args[3]:
                for arm in args[4]:
                    path=d/task/arm
                    path.mkdir(parents=True)
                    (path/'home.png').write_bytes(creative.png(10,30))
            with self.assertRaises(ValueError):blind_pairs.build(d,args[1],args[1]/'key',*args[3:])
            blind_pairs.build(*args)
            page=(args[1]/'index.html').read_text()
            self.assertNotIn('dev-',page)
            self.assertEqual(len(json.loads(args[2].read_text())["sha256"]),4)
            with self.assertRaises(ValueError):blind_pairs.build(*args)
