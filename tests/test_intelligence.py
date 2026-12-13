import json
from unittest import TestCase
import test_pipeline as fixtures


class Products(TestCase):
    setUp=fixtures.Pipeline.setUp
    run_cli=fixtures.Pipeline.run_cli

    def read(self,s,name):
        return json.loads((self.home/s["artifacts"][name+".json"]["path"]).read_text())

    def test_products(self):
        for project,signal,expected in [("Trails","states","@State"),("Ledger","operations","sorted"),("Tasks","guards","TaskScreen → task.overdue")]:
            self.project=fixtures.ROOT/"examples"/project
            s=self.run_cli("inspect")
            self.assertIsNone(s["workflow"]["next"])
            self.assertEqual(s["status"],"completed")
            evidence=self.read(s,"feature-map")[signal]
            self.assertIn(expected,[e["value"] for e in evidence])
            for e in evidence:
                self.assertTrue((self.project/e["file"]).is_file())
                self.assertGreater(e["line"],0)

    def test_routing(self):
        s=self.run_cli("redesign","--screen","TrailDetailView")
        self.assertEqual(s["options"]["mode"],"quick")
        self.assertEqual(self.run_cli("improve","--new","--mode","guided","--screen","TrailListView")["phase"],"brief")

    def test_runtime_module_and_sheets(self):
        self.project=self.home.parent/"fixture"
        core=self.project/"core"
        app=self.project/"app"
        for module in (core,app):
            module.mkdir(parents=True)
            (module/"build.gradle.kts").write_text("// kotlin")
        (core/"State.kt").write_text("import androidx.compose.runtime.mutableStateOf\nval state=mutableStateOf(1)")
        self.assertEqual(self.run_cli("inspect")["targets"],[])
        (app/"UI.kt").write_text("import androidx.compose.runtime.*\n@Composable\nprivate fun ActionSheet() {}")
        s=self.run_cli("inspect","--new")
        modules=self.read(s,"framework-profile")["modules"]
        self.assertNotIn("Jetpack Compose",modules["core"])
        self.assertIn("Compose Runtime",modules["core"])
        self.assertIn("Jetpack Compose",modules["app"])
        self.assertIn("ActionSheet",[x["value"] for x in self.read(s,"screen-inventory")["candidates"]])

    def test_guided_specialized_plan(self):
        for screen,term in [("WorkoutView","workout"),("ScoreInputSheet","scorekeeper")]:
            self.run_cli("redesign","--mode","guided","--new","--screen",screen,"--brief","Private 812")
            s=self.run_cli("research")
            self.assertEqual(s["workflow"]["decision"],"approve brief")
            self.assertIn("research-plan.json",s["workflow"]["inputs"])
            queries=self.read(s,"research-plan")["queries"]
            self.assertIn(term,queries[0]["query"])
            self.assertNotIn("812",str(queries))
            self.assertEqual(s["runId"],self.run_cli("resume")["runId"])
