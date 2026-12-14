"""Kotlin source policy and fixed entry point for the offline Compose lab."""
import re
from .design import require
from .sandbox import MAX_FILES, MAX_BYTES, COMMENTS

# Static guardrails only. The fixed Gradle project and dedicated emulator are required.
IMPORT = re.compile(r"(?m)^[ \t]*import[ \t]+((?:androidx\.(?:activity|compose)|kotlin)(?:\.\w+)*(?:\.\*)?|android\.os\.Bundle)[ \t]*;?[ \t]*$")
DENIED = re.compile(
    r"[\x00`]|@\s*file\s*:|\b(?:package|external|java|javax|javaClass|kotlinx|Runtime|ProcessBuilder|"
    r"System|Class|ClassLoader|Thread|Process|File|URL|Socket|KClass|reflect|MainActivity|"
    r"LocalContext|LocalActivity|LocalView|AndroidView|Intent|context|openFile\w*|getSystemService|"
    r"getSharedPreferences|contentResolver|startActivity\w*|loadLibrary|forName|getDeclared\w*|"
    r"getClass|exec|exitProcess|io|net)\b|\bandroid\s*\.|::\s*class\b")
BASE = """package local.mdf.lab
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId
"""
ACTIVITY = """
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            Box(Modifier.semantics { testTagsAsResourceId = true }) { MdfApp() }
        }
    }
}
"""


def check(files):
    require(isinstance(files,dict) and 1<=len(files)<=MAX_FILES,"expected 1..40 Kotlin files")
    imports=set()
    bodies=[]
    total=0
    for name,src in files.items():
        require(isinstance(name,str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}\.kt",name)
                and isinstance(src,str) and src.strip(),"expected flat .kt sources")
        total+=len(src.encode())
        require(total<=MAX_BYTES,"creative source over 400 KB")
        src=src.replace("\r\n","\n")
        paths=IMPORT.findall(src)
        body=IMPORT.sub("",src)
        require(not re.search(r"\bimport\b",body),"unsupported Kotlin import")
        for path in paths:
            if path!="android.os.Bundle":
                require(not DENIED.search(path),"blocked Kotlin import "+path)
            imports.add("import "+path)
        match=DENIED.search(re.sub(r"@OptIn\(Experimental(?:Material3|Foundation|ComposeUi)Api::class\)", "", body))
        require(not match,"blocked Kotlin API "+(match[0] if match else ""))
        bodies.append(body)
    body="\n".join(bodies)
    require(len(re.findall(r"\bfun\s+MdfApp\s*\(\s*\)",COMMENTS.sub("",body)))==1,
            "define exactly one @Composable fun MdfApp()")
    return BASE+"\n".join(sorted(imports-set(BASE.splitlines())))+"\n"+body+ACTIVITY


def control_source(src):
    # The lab wrapper, imports, comments and literal text cannot substantiate a control.
    body=src.removeprefix(BASE).removesuffix(ACTIVITY)
    body=IMPORT.sub("",body)
    return re.sub(r'""".*?"""|"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', " ", body, flags=re.S)


def validate_steps(steps):
    for step in steps:
        if step["do"]=="type":
            require(re.fullmatch(r"[a-zA-Z0-9 .,_-]+",step["text"]),"adb type supports simple ASCII only, use unverified for other text")
        if step["do"]=="expect":
            require(type(step.get("exists",True)) is bool,"expect requires boolean exists")
        if step["do"]=="keyboard":
            require(type(step.get("visible",True)) is bool,"keyboard requires boolean visible")
