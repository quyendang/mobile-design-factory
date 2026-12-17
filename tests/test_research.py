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
            crafted=next(q for q in read("research-plan.json")["queries"] if q["domain"]=="crafted")
            self.assertIn("Gentler Streak",crafted["apps"])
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

    def test_mode_and_legacy_mapping(self):
        import copy
        data=copy.deepcopy(fixtures.EVIDENCE)
        data["dna"].pop("mapping")
        for mode in ("auto","guided","quick"):
            state=self.run_cli("design","--new","--mode",mode)
            if mode=="guided":
                self.run_cli("approve","brief","--run",state["runId"],"--revision",str(state["revision"]),"--reason","fixture")
            fixtures.choose_provider(self)
            self.run_cli("references",data=data,fail=mode!="quick")

    def test_optional_details(self):
        from mdf.research import details
        region=dict(role="header",rect=[0,0,1,.25],observed=["heading"],inferred=[])
        details(dict(regions=[region],components=[dict(name="List",anatomy="rows",states=["empty"],observed=True)],
                     typography=[dict(level="title",observed="bold")],geometry=dict(estimated=True,margins="16pt")))
        for rect in ([0,0,0,1],[.9,.1,.2,.3],[0,0,True,1],[-1,0,1,1],[0,1,1]):
            self.assertRaises(ValueError,details,dict(regions=[dict(region,rect=rect)]))
        for data in (dict(regions=[dict(region,observed=[])]),dict(components=[{}]),dict(geometry=dict(estimated="yes")),
                     dict(typography=[dict(level="body",inferred="17pt")])):
            self.assertRaises(ValueError,details,data)

    def test_trace_to_runtime(self):
        import copy
        from mdf import storage,research
        self.home=self.home.resolve()
        self.run_cli("design","--mode","auto")
        fixtures.choose_provider(self)
        data=copy.deepcopy(fixtures.EVIDENCE)
        key="duration"
        rule=dict(id=key,refs=["browse"],statement="Filter before results",applyTo=["start"])
        data["dna"].update(principles=[rule],mapping=[dict(ref="detail",principle=key,native="List")])
        self.run_cli("references",data=data,fail=True)
        data["dna"]["mapping"][0]["ref"]="browse"
        state=self.run_cli("references",data=data)
        packet=research.reviewer_context(self.home,state)
        self.assertEqual(packet["references"][0]["observed"],data["references"][0]["observed"])
        self.assertNotIn("reason",packet["references"][0])
        self.run_cli("concepts",data=fixtures.FLOWS)
        self.run_cli("select","--concept","time","--reason","test")
        item=dict(principle=key,screen="start",decision="time first")
        for bad in ([],[dict(item,principle="ghost")],[dict(item,screen="garden")]):
            self.run_cli("prototype","--tokens",data=dict(fixtures.ACCENT,applications=bad),fail=True)
        state=self.run_cli("prototype","--tokens",data=dict(fixtures.ACCENT,applications=[item]))
        self.assertEqual(storage.get(self.home,state,"v1-mapping.json")["applications"],[item])
        frames={"one":dict(screen="start"),"two":dict(screen="garden")}
        ok=dict(image="one",ref="browse",principle=key)
        for bad in ([],[dict(ok,ref="detail")],[dict(ok,image="two")],[dict(ok,principle="wrong")]):
            self.assertRaises(ValueError,research.check_comparisons,self.home,state,"v1-",frames,bad)
        research.check_comparisons(self.home,state,"v1-",frames,[ok])

    def test_local_preview_opt_in_and_calibration(self):
        import copy
        from mdf import storage,research
        self.home=self.home.resolve()
        data=copy.deepcopy(fixtures.EVIDENCE)
        ref=data["references"][0]
        ref.update(provider="local",source=str(fixtures.ROOT/"docs/images/trails.png"))
        for allow in (False,True):
            self.run_cli("design","--mode","auto","--new")
            fixtures.choose_provider(self)
            ref["storeLocal"]=allow
            state=self.run_cli("references",data=data)
            local=research.reviewer_context(self.home,state)["references"][0]
            self.assertNotIn("source",local)
            self.assertEqual("image" in local,allow)
            self.assertEqual(any(k.startswith("reference-") for k in state["artifacts"]),allow)
        self.run_cli("concepts",data=fixtures.FLOWS)
        self.run_cli("select","--concept","time","--reason","test")
        payload=json.loads((fixtures.ROOT/"examples/creative/trails.json").read_text())
        args=("prototype","--engine","creative","--calibrate")
        self.run_cli(*args,"browse",data=payload,fail=True)
        payload["journey"]=payload["journey"][:1]
        self.run_cli(*args,"missing",data=payload,fail=True)
        state=self.run_cli(*args,"browse",data=payload)
        self.assertEqual(state["calibrating"],"browse")
        self.assertEqual(storage.get(self.home,state,"v1-calibration.json")["screen"],"start")
