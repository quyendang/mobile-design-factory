import json
from unittest import TestCase
import test_pipeline as fixtures


class MobbinGate(TestCase):
    setUp = fixtures.Pipeline.setUp
    run_cli = fixtures.Pipeline.run_cli

    def decision(self, state, *args, fail=False):
        return self.run_cli("mobbin", *args, "--run", state["runId"],
                            "--revision", str(state["revision"]), fail=fail)

    def prepare(self, mode="auto"):
        state = self.run_cli("design", "--new", "--mode", mode, "--framework", "swiftui")
        plan = self.run_cli("research")
        if mode == "guided":
            self.assertEqual(plan["workflow"]["decision"], "approve brief")
            self.decision(plan, "skip", "--confirmed", fail=True)
            plan = self.run_cli("approve", "brief", "--run", state["runId"],
                                "--revision", str(plan["revision"]), "--reason", "test")
        self.assertEqual(plan["workflow"]["next"], "mobbin check")
        return plan

    def test_all_modes_and_greenfield_cannot_silently_fall_back(self):
        self.project = self.home.parent / "NewApp"
        self.project.mkdir()
        for mode in ("guided", "auto", "quick"):
            with self.subTest(mode=mode):
                plan = self.prepare(mode)
                check = self.run_cli("mobbin", "check")
                self.assertEqual(check["revision"], plan["revision"])
                self.assertEqual(check["workflow"]["mobbin"]["status"], "unchecked")
                self.run_cli("references", data=fixtures.EVIDENCE, fail=True)
                self.run_cli("concepts", data=fixtures.FLOWS, fail=True)
                self.assertNotIn("references.json", self.run_cli("status")["artifacts"])

    def test_setup_and_auth_require_recheck_and_real_screen(self):
        p = self.prepare()
        for result, word in [("missing", "Install"), ("login", "Sign in"), ("plan", "account"),
                             ("credits", "limit"), ("unavailable", "connection"), ("no-results", "query")]:
            p = self.decision(p, "check", "--result", result)
            self.assertEqual(p["status"], "awaiting_input")
            self.assertIn(word, p["workflow"]["decision"])
            self.assertIsNone(p["workflow"]["next"])
            self.run_cli("references", data=fixtures.EVIDENCE, fail=True)
        ready = self.decision(p, "check", "--result", "ready")
        self.assertEqual(ready["workflow"]["next"], "references")
        self.assertFalse(ready["blockers"])
        self.run_cli("references", data=fixtures.EVIDENCE, fail=True)
        blocked = self.decision(ready, "check", "--result", "login")
        self.assertEqual(blocked["status"], "awaiting_input")

    def test_plan_denied_waits_across_sessions_and_explicit_skip_is_scoped(self):
        plan = self.prepare("guided")
        denied = self.decision(plan, "check", "--result", "plan")
        self.run_cli("pause")
        resumed = self.run_cli("resume")
        self.assertEqual(resumed["workflow"]["decision"], denied["workflow"]["decision"])
        self.assertEqual(self.run_cli("retry")["status"], "awaiting_input")
        self.decision(denied, "skip", "--confirmed", fail=True)
        self.decision(resumed, "skip", fail=True)
        self.run_cli("mobbin", "skip", "--confirmed", fail=True)
        self.run_cli("references", data=fixtures.EVIDENCE, fail=True)
        skipped = self.decision(resumed, "skip", "--confirmed")
        self.assertEqual(skipped["workflow"]["next"], "references")
        self.assertEqual(self.run_cli("resume")["mobbin"], skipped["mobbin"])
        ref = dict(fixtures.EVIDENCE["references"][0], provider="mobbin",
                   source="https://mobbin.com/screens/01234567-0000-0000-0000-000000000000")
        self.run_cli("references", data=dict(fixtures.EVIDENCE, references=[ref]), fail=True)
        s = self.run_cli("references", data=fixtures.EVIDENCE)
        self.assertEqual((s["phase"], s["status"]), ("board", "awaiting_approval"))
        coverage = json.loads((self.home / s["artifacts"]["coverage.json"]["path"]).read_text())
        self.assertEqual(coverage["mobbin"], 0)
        self.assertEqual(coverage["mobbinDecision"]["previous"], "plan")
        self.assertTrue(coverage["mobbinDecision"]["confirmed"])
        self.assertNotIn("mobbin", self.run_cli("rerun", "research"))
        self.assertEqual(self.run_cli("research")["workflow"]["next"], "mobbin check")

    def test_no_cross_run_or_project_consent(self):
        old = self.prepare()
        self.decision(old, "skip", "--confirmed")
        self.prepare()
        self.decision(old, "skip", "--confirmed", fail=True)
        self.project = fixtures.ROOT/"examples/Ledger"
        fresh = self.prepare()
        self.assertNotIn("mobbin", fresh)
        self.decision(old, "skip", "--confirmed", fail=True)
        self.run_cli("references", data=fixtures.EVIDENCE, fail=True)
