import json
import unittest
from pathlib import Path
from unittest.mock import Mock
from mdf import android, compose, sandbox, storage, native, evidence, explore
import test_pipeline as fixtures
from test_creative import tree

SAMPLE=json.loads((fixtures.ROOT/"examples/creative/tasks-compose.json").read_text())
APP="@Composable fun MdfApp() { Text(\"Hello\") }"


class Compose(unittest.TestCase):
    setUp=fixtures.Pipeline.setUp
    run_cli=fixtures.Pipeline.run_cli

    def test_source_policy(self):
        for api in ("java.io.File","java.net.URL","Runtime.getRuntime()","ProcessBuilder()",
                    "kotlin.reflect.KClass","System.loadLibrary","context.openFileOutput",
                    "Class.forName","LocalContext.current","javaClass","obj::class",
                    "kotlin.io.path.Path","import android.content.Intent","import org.json.JSONObject",
                    "package other","class MainActivity","import androidx.activity.foo as x"):
            with self.subTest(api=api),self.assertRaises(ValueError):
                compose.check({"Demo.kt":APP+"\n"+api})
        for name in ("../Test.kt","build.gradle.kts","settings.gradle.kts","AndroidManifest.xml","x.java","a/b.kt"):
            with self.assertRaises(ValueError):
                compose.check({name:APP})
        for files in ({},{"A.kt":APP,"B.kt":APP},{"A.kt":"fun Other() {}"},
                      {"A.kt":APP+" "*400000},{f"A{i}.kt":APP for i in range(41)}):
            with self.assertRaises(ValueError):
                compose.check(files)
        src=compose.check({"A.kt":"import androidx.compose.runtime.*\n"+APP,
                           "B.kt":"import androidx.compose.material3.Text\nfun other() {}"})
        self.assertLess(src.index("import androidx.compose.material3.Text"),src.index("fun MdfApp"))
        self.assertIn("testTagsAsResourceId = true",src)

    def test_control_and_receipt(self):
        code=compose.check({"Demo.kt":'import androidx.compose.material3.Switch\n'+APP+' // Switch()'})
        self.assertNotIn("Switch",compose.control_source(code))
        self.assertNotIn("ComponentActivity",compose.control_source(code))
        self.home=self.home.resolve()
        self.home.mkdir()
        s=storage.new(storage.uid(),{})
        storage.put(self.home,s,"v1-MainActivity.kt",code)
        storage.put(self.home,s,"v1-journey.json",dict(steps=SAMPLE["journey"]))
        sha=s["artifacts"]["v1-MainActivity.kt"]["sha256"]
        receipt=json.dumps(dict(apk="abc",source=sha))
        meta=dict(build="abc",journeySha=s["artifacts"]["v1-journey.json"]["sha256"],stepsPassed=11)
        evidence.verify_compose(self.home,s,"v1-",meta,receipt)
        for bad in (dict(build="xyz"),dict(journeySha="bad"),dict(stepsPassed=10)):
            with self.assertRaises(ValueError):
                evidence.verify_compose(self.home,s,"v1-",{**meta,**bad},receipt)

    def test_journey(self):
        adb=Mock(return_value=b"mInputShown=true")
        nodes=[{"resource-id":k,"bounds":b,"text":"OK","enabled":"true"} for k,b in
               (("a","[0,0][120,60]"),("b","[100,200][200,300]"),("screen.home","[0,0][100,40]"))]
        def action(do,**kw):
            step=dict(do=do,**kw)
            compose.validate_steps([step])
            android.perform(step,nodes,adb)
        action("screenshot",screen="home")
        action("expect",id="a",label="OK")
        action("expect",id="missing",exists=False)
        action("tap",id="a")
        adb.assert_called_with("shell","input","tap","60","30")
        action("longPress",id="a")
        adb.assert_called_with("shell","input","swipe","60","30","60","30","850")
        action("swipe",id="a",direction="left")
        adb.assert_called_with("shell","input","swipe","100","30","20","30","350")
        action("drag",id="a",to="b")
        adb.assert_called_with("shell","input","draganddrop","60","30","150","250","350")
        action("adjust",id="a",value=1)
        adb.assert_called_with("shell","input","tap","119","30")
        action("type",id="a",text="Team A")
        adb.assert_called_with("shell","input","text","Team%sA")
        action("keyboard",visible=True)
        action("back")
        adb.assert_called_with("shell","input","keyevent","KEYCODE_BACK")
        for bad in ["a;exit","$HOME","x&y","%s","Tiếng Việt","x\ny"]:
            with self.assertRaises(ValueError):
                action("type",id="a",text=bad)
        with self.assertRaises(ValueError):action("keyboard",visible=False)
        with self.assertRaises(ValueError):action("expect",id="a",label="no")
        with self.assertRaises(ValueError):action("screenshot",screen="other")
        nodes.append(nodes[0])
        with self.assertRaises(ValueError):action("tap",id="a")

    def test_android_creative(self):
        self.home=self.home.resolve()
        self.project=fixtures.ROOT/"examples/Tasks"
        before=tree(self.project)
        study=self.project.parent/"tasks-study"
        self.run_cli("design","--mode","auto","--directions","1")
        fixtures.choose_provider(self)
        for cmd,name in [("references","evidence"),("concepts","concepts")]:
            self.run_cli(cmd,data=json.loads((study/(name+".json")).read_text()))
        self.run_cli("select","--concept","inbox","--reason","fixture")
        cmd=("prototype","--engine","creative")
        self.run_cli(*cmd,data=dict(SAMPLE,files={"build.gradle.kts":APP}),fail=True)
        self.run_cli(*cmd,data=dict(SAMPLE,controls=[dict(SAMPLE["controls"][0],implementation="Switch")]),fail=True)
        s=self.run_cli(*cmd,data=SAMPLE)
        self.assertEqual(tree(self.project),before)
        lab=self.home/s["androidLab"]
        self.assertEqual((lab/"build.gradle.kts").read_bytes(),native.LAB.joinpath("build.gradle.kts").read_bytes())
        self.assertEqual((lab/"src/main/java/MainActivity.kt").read_bytes(),storage.get(self.home,s,"v1-MainActivity.kt"))
        self.assertEqual(storage.get(self.home,s,"v1-journey.json")["unverified"],["TalkBack announcements"])
        self.assertNotIn("v1-FlowTests.swift",s["artifacts"])
        self.assertEqual(s["framework"],"Jetpack Compose")
        s.update(phase="critique")
        storage.put(self.home,s,"v1-capture.json",dict(flow="passed",source=s["artifacts"]["v1-MainActivity.kt"]["sha256"]))
        native.variant(self.home,s)
        self.assertEqual(storage.get(self.home,s,"v2-journey.json"),storage.get(self.home,s,"v1-journey.json"))

    def test_review_packet_from_compose(self):
        self.home=self.home.resolve()
        self.home.mkdir()
        s=storage.new(storage.uid(),{"brief":"Agenda"})
        s.update(framework="Jetpack Compose",phase="direction",selected="inbox",
                 exploration=dict(reviewPolicy=1,pending=[],rendered={"a":1},screens=["overdue","report"]))
        fixture=fixtures.ROOT/"tests/fixtures/compose"
        frames=json.loads((fixture/"captures.json").read_text())
        source=compose.check(SAMPLE["files"])
        def put(key,data):
            storage.put(self.home,s,"v1-"+key,data)
        put("MainActivity.kt",source)
        put("journey.json",dict(steps=SAMPLE["journey"],unverified=["TalkBack announcements"]))
        put("test-path.json",dict(path=[0],screens=["overdue","report"],journey="creative"))
        put("system.json",dict(platform="Jetpack Compose"))
        for key,meta in frames.items():
            if not key.startswith("v1-"):
                continue
            meta.update(run=s["runId"],project=s["projectId"])
            s["designRevision"]=meta["designRevision"]
            put(key[3:],(fixture/key).read_bytes())
            put(key[3:].replace("screen.png","capture.json"),meta)
            put("build.log",dict(source=meta["source"],apk=meta["build"]))
        s["version"]=1
        self.assertEqual(len(evidence.batch(self.home,s)),2)
        self.assertEqual(len(explore.packet(self.home,s)["frames"]),2)
        put("journey.json",dict(steps=[],unverified=[]))
        for check in (evidence.batch,explore.packet):
            with self.assertRaises(ValueError):
                check(self.home,s)

    def test_template_navigation(self):
        src=native.LAB.joinpath("MainActivity.kt").read_text()
        for name in ["TopAppBar(","BackHandler(","Icons.AutoMirrored.Filled.ArrowBack","IconButton("]:
            self.assertIn(name,src)
        self.assertNotIn("NavBack(",src)
        self.assertNotIn("›",src)
