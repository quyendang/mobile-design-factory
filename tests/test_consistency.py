import copy
import json
from unittest import TestCase
import test_pipeline as fixtures
import test_quality
from mdf import consistency, evidence, storage, native

SAMPLE=json.loads((fixtures.ROOT/"examples/creative/trails-consistency.json").read_text())


class Flow(TestCase):
    setUp=fixtures.Pipeline.setUp
    run_cli=fixtures.Pipeline.run_cli

    def test_five_screen_contract(self):
        self.run_cli("design","--mode","auto","--directions","1","--consistency")
        fixtures.choose_provider(self)
        self.run_cli("references",data=fixtures.EVIDENCE)
        self.run_cli("concepts",data=fixtures.FLOWS)
        self.run_cli("select","--concept","time","--reason","fixture")
        cmd=("prototype","--engine","creative")
        data=copy.deepcopy(SAMPLE)
        del data["consistency"]
        self.run_cli(*cmd,data=data,fail=True)
        data=copy.deepcopy(SAMPLE)
        data["consistency"]["screens"].pop("garden")
        self.run_cli(*cmd,data=data,fail=True)
        data=copy.deepcopy(SAMPLE)
        data["consistency"]["screens"]["garden"]["controls"]=["fake"]
        self.run_cli(*cmd,data=data,fail=True)
        s=self.run_cli(*cmd,data=SAMPLE)
        self.assertIn("consistency.json",s["workflow"]["inputs"])
        self.assertEqual(len(storage.get(self.home.resolve(),s,"v1-consistency.json")["screens"]),5)
        s=self.run_cli("rerun","selection")
        self.assertNotIn("consistency.json",s["artifacts"])

    def test_compose(self):
        self.project=fixtures.ROOT/"examples/Tasks"
        self.run_cli("design","--mode","auto","--directions","1","--consistency")
        fixtures.choose_provider(self)
        for cmd,name in (("references","evidence"),("concepts","concepts")):
            self.run_cli(cmd,data=json.loads((self.project.parent/"tasks-study"/(name+".json")).read_text()))
        self.run_cli("select","--concept","inbox","--reason","fixture")
        d=json.loads((fixtures.ROOT/"examples/creative/tasks-compose.json").read_text())
        names=[x["screen"] for x in d["journey"] if x["do"]=="screenshot"]
        d["consistency"]=dict(anchor=names[0],rules=SAMPLE["consistency"]["rules"],
             screens={n:dict(task=n,layout="list",cue="task name",controls=[]) for n in names})
        s=self.run_cli("prototype","--engine","creative",data=d)
        self.assertEqual(s["framework"],"Jetpack Compose")
        self.assertIn("v1-consistency.json",s["artifacts"])


class Review(TestCase):
    setUp=test_quality.Gate.setUp
    call=test_quality.Gate.call
    review=test_quality.Gate.review
    load=test_quality.Gate.load

    def prepare(self):
        frames=evidence.batch(self.home,self.s)
        names=[v["screen"] for v in frames.values()]
        plan=dict(anchor=names[0],rules=SAMPLE["consistency"]["rules"],
                  screens={n:dict(task=n,layout="list",cue="amount",controls=["amount"]) for n in names})
        consistency.record(self.home,self.s,"v15-",plan,names,[dict(id="amount",implementation="Text")])
        return plan,frames

    def test_comparison_and_critique(self):
        plan,frames=self.prepare()
        packet=consistency.comparisons(self.home,self.s,frames)
        self.assertEqual(packet["hints"][0]["sharedLayout"],"list")
        c=self.load("critique")
        c.update(reviewer="human",issues=[])
        for key,other in packet["compareTo"].items():
            c["frames"][key]["consistency"]=dict(comparedTo=other,observation="Amount alignment matches",drift=[])
        k=next(iter(frames))
        bad=copy.deepcopy(c)
        bad["frames"][k]["consistency"]["comparedTo"]=k
        with self.assertRaisesRegex(ValueError,"assigned frame"):
            self.review("critique",bad)
        c["frames"][k]["consistency"]["drift"]=["spacing"]
        with self.assertRaisesRegex(ValueError,"localized"):
            self.review("critique",c)
        issue=dict(location="top",rect=[1,1,20,20],gate="design",confidence=.9,
                   rootCause="inconsistent grid",reason="slower comparison",fix="align columns",principle="spacing")
        c["issues"]=[dict(issue,image=k,severity="major",issue="Amount alignment shifted across rows")]
        self.review("critique",c)
        self.review("audit",self.load("audit"))
        self.assertIn("Amount alignment shifted across rows",self.s["blockers"])

    def test_new_feature_and_baseline(self):
        plan,frames=self.prepare()
        with self.assertRaisesRegex(ValueError,"shared rules"):
            consistency.record(self.home,self.s,"v16-",dict(plan,rules=dict(plan["rules"],color="new")),
                               list(plan["screens"]),[dict(id="amount",implementation="Text")])
        plan["screens"]["extra"]=dict(task="inspect",cue="amount",layout="detail",controls=[])
        names=list(plan["screens"])
        consistency.record(self.home,self.s,"v16-",plan,names,[dict(id="amount",implementation="TextField")])
        self.s["version"]=16
        with self.assertRaisesRegex(ValueError,"incomplete"):
            consistency.comparisons(self.home,self.s,frames)
        k=next(iter(frames))
        frames["extra.png"]=dict(frames[k],screen="extra")
        storage.put(self.home,self.s,"extra.png",storage.get(self.home,self.s,k))
        hints=consistency.comparisons(self.home,self.s,frames)["hints"]
        self.assertTrue(any("identicalPixels" in x for x in hints))
        self.assertTrue(any(x.get("changed")=="implementation" for x in hints))
        del plan["screens"]["extra"]
        with self.assertRaisesRegex(ValueError,"regression"):
            consistency.record(self.home,self.s,"v17-",plan,names[:-1],[dict(id="amount",implementation="Text")])

    def test_variant_uses_same_contract(self):
        self.prepare()
        for suffix in ("tokens.json","mapping.json"):
            storage.put(self.home,self.s,"v15-"+suffix,{})
        native.variant(self.home,self.s)
        hashes=self.s["artifacts"]
        self.assertEqual(hashes["v15-consistency.json"]["sha256"],hashes["v16-consistency.json"]["sha256"])

    def test_eight_screens_two_configurations(self):
        plan,frames=self.prepare()
        names=list(plan["screens"])
        for i in range(6):
            name="extra-"+str(i)
            plan["screens"][name]=dict(task=name,layout="detail",cue="balance",controls=[])
            names.append(name)
        consistency.record(self.home,self.s,"v16-",plan,names,[dict(id="amount",implementation="Text")])
        self.s["version"]=16
        raw=storage.get(self.home,self.s,next(iter(frames)))
        matrix={}
        for v in ("v16-","v17-"):
            for name in names:
                key=v+name+".png"
                matrix[key]=dict(screen=name,variant=v)
                storage.put(self.home,self.s,key,raw)
        result=consistency.comparisons(self.home,self.s,matrix)
        self.assertEqual(len(result["compareTo"]),16)
        for k,target in result["compareTo"].items():
            self.assertEqual(k[:4],target[:4])
            self.assertNotEqual(k,target)
        self.assertEqual(sum("identicalPixels" in x for x in result["hints"]),14)

    def test_edges_measure_structure(self):
        try:
            from PIL import Image,ImageDraw
        except ImportError:
            self.skipTest("optional Pillow not installed")
        import io
        def layout(x,color):
            image=Image.new("RGB",(240,480),"white")
            draw=ImageDraw.Draw(image)
            for y in range(60,420,60):
                draw.rectangle((x,y,x+70,y+22),fill=color)
            out=io.BytesIO()
            image.save(out,"PNG")
            return consistency.edge_grid(out.getvalue())
        a=layout(10,"#202020")
        self.assertGreater(consistency.similarity(a,layout(10,"#415370")),.96)
        self.assertLess(consistency.similarity(a,layout(140,"#415370")),.5)
