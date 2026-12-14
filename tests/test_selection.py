import unittest
from mdf import selection,workflow


class Selection(unittest.TestCase):
    def test_invalid_ratings(self):
        for score in (True,11,-1,None,"8",float("nan")):
            with self.assertRaises(ValueError):
                selection.rating(dict(score=score,reason="visible"))
        with self.assertRaises(ValueError):
            selection.rating(dict(score=9,reason=" "))

    def test_equal_task_weight(self):
        def r(n):return dict(score=n,reason="visible")
        frames={k:dict(screen=s) for k,s in zip("abc",("home","home","detail"))}
        obs={"x":dict(identity=r(8),frames={k:dict(visual=r(n),task=r(7)) for k,n in zip("abc",[7,9,10])})}
        result=selection.scores(frames,obs)["x"]
        self.assertEqual((result["visual"],result["task"],result["identity"]),(9,7,8))

    def test_ties_and_split(self):
        self.assertEqual(selection.finalists(dict(home="x",detail="y"),"x",["z"]),["x","y","z"])
        self.assertEqual(selection.leaders(dict(a=dict(task=7),b=dict(task=7)),"task"),["a","b"])
        self.assertEqual(selection.finalists(dict(home="x",detail="x"),"x"),["x"])

    def test_reset(self):
        s=dict(phase="direction",options=dict(mode="auto"),artifacts={selection.FILE:{}},exploration=dict(finalists=["a","b"]))
        workflow.reset(s,"selection")
        self.assertNotIn(selection.FILE,s["artifacts"])
        self.assertNotIn("exploration",s)

    def test_invalid_decision(self):
        packet=dict(ratings={k:dict(visual=n,task=9,identity=9) for k,n in zip("abc",[8,9,7])},frames={})
        report=dict(comparisons={"home":dict(preferred="a")},recommendation="c",selectionReason="readable")
        with self.assertRaises(ValueError):selection.decision(packet,report)
        report["recommendation"]="a"
        with self.assertRaises(ValueError):selection.decision(packet,report)
        report["tradeoffs"]={k:dict(visual="spacing",task="navigation") for k in "ab"}
        self.assertEqual(selection.decision(packet,report)["finalists"],["a","b"])

    def test_finalist_pair(self):
        p=dict(run="one",brief="task",platform="ios",
               frames={k:dict(sha256=k,direction=k) for k in "abc"})
        d=dict(recommendation="b",scores={k:{} for k in "abc"},finalists=["b"],
               evidence={k:k for k in "abc"})
        q=selection.duel(p,d,"a")
        self.assertEqual(q["candidates"],["a","b"])
        self.assertEqual(set(q["frames"]),{"a","b"})
        with self.assertRaises(ValueError):selection.duel(p,d,"b")
        d["finalists"]=["b","c"]
        self.assertEqual(selection.duel(p,d,"a")["candidates"],["b","c"])
        d["finalists"]=list("abc")
        self.assertNotEqual(selection.duel(p,d,"a")["lock"],q["lock"])
        with self.assertRaises(ValueError):selection.duel(p,d,"unknown")
        p["frames"]["b"]["sha256"]="changed"
        with self.assertRaises(ValueError):selection.duel(p,d,"a")
