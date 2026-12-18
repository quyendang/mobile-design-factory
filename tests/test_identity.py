import json
from unittest import TestCase
from unittest.mock import patch
import test_pipeline as fixtures
from test_creative import direction
from mdf import identity

EXAMPLE = fixtures.ROOT/"skills/mdf-design/references/identity.json"


class ProductIdentity(TestCase):
    setUp = fixtures.Pipeline.setUp
    run_cli = fixtures.Pipeline.run_cli

    def selected(self, count=3):
        self.run_cli("design","--mode","auto","--identity","--directions",str(count),
                     "--brief","Chọn tuyến đi bộ trước giờ làm")
        fixtures.choose_provider(self)
        self.run_cli("references",data=fixtures.EVIDENCE)
        self.run_cli("concepts",data=fixtures.FLOWS)
        s = self.run_cli("select","--concept","time","--reason","minutes")
        self.assertEqual(s["workflow"]["next"],"identity")
        context = self.run_cli("next")["identityContext"]
        self.assertEqual(context["routeCount"],count)
        self.assertEqual(context["requiredScreens"],["start"])
        self.assertEqual(context["minimumScreens"],2)
        data = json.loads(EXAMPLE.read_text())
        data["routes"] = data["routes"][:count]
        return data

    def test_routes_and_reset(self):
        data = self.selected()
        self.run_cli("directions",data={},fail=True)
        self.run_cli("prototype",fail=True)
        self.run_cli("identity",data=data)
        s = self.run_cli("resume")
        self.assertIn(identity.FILE,s["workflow"]["inputs"])
        self.assertEqual(s["workflow"]["next"],"directions")
        items = []
        for p in data["routes"]:
            d = direction(p["id"],p["composition"],p["typography"],"medium",imagery=p["imagery"])
            d["basis"]["personality"] = p["personality"]
            items.append(d)
        self.run_cli("directions",data=dict(directions=[dict(items[0],id="other")]+items[1:]),fail=True)
        moved = [dict(items[0],axes=dict(items[0]["axes"],imagery="none"))]+items[1:]
        state = dict(artifacts={identity.FILE: True}, creativePolicy=0)
        from unittest import mock
        with mock.patch.object(identity, "get", return_value=data), self.assertRaises(ValueError):
            identity.match(None, state, moved)  # runs before dev.26 keep the route verbatim
        self.run_cli("directions",data=dict(directions=moved))  # creative runs may move the route
        self.run_cli("directions",data=dict(directions=items))
        s = self.run_cli("rerun","selection")
        self.assertNotIn(identity.FILE,s["artifacts"])
        s = self.run_cli("select","--concept","time","--reason","again")
        self.assertEqual(s["workflow"]["next"],"identity")

    def test_single_route(self):
        data = self.selected(1)
        s = self.run_cli("identity",data=data)
        self.assertEqual(s["workflow"]["next"],"prototype")
        self.run_cli("identity",data=data,fail=True)

    def test_reject_repetition_and_missing_cues(self):
        data = self.selected()
        a,b,c = data["routes"]
        for change in [dict(signature=" "+b["signature"].upper()),dict(composition=c["composition"]),
                       dict(cues={"start":"one"}),dict(taste=dict(task="missing",adaptation="x"))]:
            self.run_cli("identity",data=dict(data,routes=[dict(a,**change),b,c]),fail=True)
        self.assertNotIn(identity.FILE,self.run_cli("status")["artifacts"])

    def test_taste_alternative_and_review_scope(self):
        data = json.loads(EXAMPLE.read_text())
        state = dict(phase="prototype",selected="time",options=dict(identity=True),artifacts={})
        for p in data["routes"]:
            p["taste"] = dict(task="walking",adaptation="local note")
        with patch.object(identity,"get",return_value=fixtures.FLOWS["concepts"]), patch.object(identity,"put") as put:
            with self.assertRaisesRegex(ValueError,"alternative"):
                identity.submit(None,state,data,3,{"walking"})
            del data["routes"][-1]["taste"]
            identity.submit(None,state,data,3,{"walking"})
            stored = put.call_args.args[-1]
        state.update(artifacts={identity.FILE:{}},chosenDirection={"id":"path"})
        packet = {}
        with patch.object(identity,"get",return_value=stored):
            identity.review(None,state,packet)
        self.assertEqual([r["id"] for r in packet["identity"]["routes"]],["path"])
        self.assertNotIn("local note",str(packet))
