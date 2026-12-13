import json
import hashlib
from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
import test_pipeline as fixtures
from mdf import storage,android_build, native

class AndroidLab(TestCase):
    setUp=fixtures.Pipeline.setUp
    run_cli=fixtures.Pipeline.run_cli
    def prepare(self):
        self.home=self.home.resolve()
        self.project=fixtures.ROOT/"examples/Tasks"
        study=self.project.parent/"tasks-study"
        self.run_cli("design","--mode","auto")
        fixtures.choose_provider(self)
        self.run_cli("references",data=json.loads((study/"evidence.json").read_text()))
        self.run_cli("concepts",data=json.loads((study/"concepts.json").read_text()))
        self.run_cli("select","--concept","inbox","--reason","fixture")
        spec=json.loads((study/"art.json").read_text())
        return self.run_cli("prototype","--tokens",data=spec["tokens"])

    def test_mapping_and_variant(self):
        s=self.prepare()
        spec=storage.get(self.home,s,"v1-system.json")
        self.assertEqual(spec["platform"],"Jetpack Compose")
        src=storage.get(self.home,s,"v1-MainActivity.kt")
        self.assertNotIn(b"MDF_",src)
        self.assertIn(b"rememberSaveable",src)
        storage.put(self.home,s,"v1-capture.json",dict(flow="passed",source=hashlib.sha256(src).hexdigest()))
        s["phase"]="critique"
        native.variant(self.home,s)
        self.assertEqual(s["designRevision"],1)
        self.assertEqual(storage.get(self.home,s,"v2-MainActivity.kt"),src)

    def test_offline_fresh_and_hash(self):
        s=self.prepare()
        old=self.home/s["androidLab"]
        (old/"build.gradle.kts").write_text("untrusted")
        def build(cmd,cwd,**kwargs):
            self.assertNotEqual(cwd,old)
            self.assertIn("--offline",cmd)
            self.assertIn("assembleDebug",cmd)
            self.assertNotIn("untrusted",(cwd/"build.gradle.kts").read_text())
            apk=cwd/"build/outputs/apk/debug/MDFAndroid-debug.apk"
            apk.parent.mkdir(parents=True)
            apk.write_bytes(b"fixture")
            return fixtures.subprocess.CompletedProcess(cmd,0)
        with patch.object(android_build,"toolchain",return_value=(Path("/sdk"),Path("/java"),Path("/gradle"),{})),patch.object(android_build.subprocess,"run",side_effect=build):
            lab=android_build.assemble(self.home,s,"v1-",None)
            with self.assertRaises(ValueError):
                android_build.assemble(self.home,s,"v1-","0"*64)
            self.assertEqual(android_build.assemble(self.home,s,"v1-",hashlib.sha256(b"fixture").hexdigest()),lab)

    def test_optional_workflow(self):
        with self.assertRaises(ValueError):
            android_build.build_command(Path("/gradle"),"../outside")
        with patch.object(Path,"is_file",return_value=True):
            cmd=android_build.build_command(Path("/gradle"),"a"*32)
        self.assertEqual(cmd[1].name,"gradle_run.py")
        self.assertEqual(cmd[cmd.index("--")+1:],android_build.build_command(Path("/gradle"),None))
        self.assertIn("--offline",cmd)
        self.assertEqual(cmd[-1],"assembleDebug")
