"""Exercise the packaged scanner on synthetic SwiftUI and Compose inputs."""
import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT=Path(__file__).resolve().parents[1]


def measure(count):
    with TemporaryDirectory() as tmp:
        home=Path(tmp)/"home"
        project=Path(tmp)/"sample"
        project.mkdir()
        def generate(i):
            if i%2:
                return f"import SwiftUI\nstruct Row{i}View: View {{ var body: some View {{ Text(\"Row\") }} }}\n"
            return f'import androidx.compose.runtime.Composable\n@Composable fun Row{i}Screen() {{ Text("Row") }}\n'
        for i in range(count):
            (project/f'Row{i}.{"swift" if i%2 else "kt"}').write_text(generate(i))
        results={}
        for label,command,expected in (("cold","analyze",0),("warm","resume",count),("oneChanged","resume",count-1)):
            if label=="oneChanged":
                (project/"Row1.swift").write_text(generate(1)+"// change\n")
            start=perf_counter()
            out=subprocess.check_output([ROOT/"dist/mdf",command,"--project",project],
                                        env=dict(os.environ,MDF_HOME=str(home)))
            seconds=round(perf_counter()-start,4)
            state=json.loads(out)
            metrics=state["scan"]
            assert metrics["files"]==count and metrics["reused"]==expected and not metrics["skipped"]
            if label=="cold":
                checkpoint=state["workflow"]["checkpoint"]
            else:
                assert (state["workflow"]["checkpoint"]==checkpoint)==(label=="warm")
            results[label]=dict(seconds=seconds,reused=expected,percent=round(100*expected/count,3))
        return dict(syntheticFiles=count,measurement="CLI wall time with startup and SQLite",runs=results)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--files",type=int,default=4000)
    args=parser.parse_args()
    if not 2<=args.files<=8000:
        parser.error("expected 2 to 8000 files")
    print(json.dumps(measure(args.files),indent=2))
