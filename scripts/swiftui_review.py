"""Check SwiftUI sample provenance before displaying a capture."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/"tests/fixtures"
SCREENS={"Trails":["Time","Compare","Details","Saved"],"Ledger":["Rank","Details"]}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evidence(product,mode,index,folder):
    key=f"{product}-{mode}-{index}"
    route=json.loads((folder/f"{product}-test-path.json").read_text())["screens"]
    meta=json.loads((folder/(key+".json")).read_text())
    path=folder/(key+".png")
    if (len(route)!=len(SCREENS[product]) or meta["flow"]!="passed" or meta["screen"]!=route[index]
            or meta["source"]!=sha(folder/f"{product}-Lab.swift") or meta["step"]!=index
            or meta["sha256"]!=sha(path) or meta["method"]!="native-runtime"
            or meta["theme"]!=("dark" if mode=="dark" else "light")
            or meta["fontScale"]!=("accessibility-large" if mode=="access" else "large")
            or meta["os"]!=("27.1" if mode=="duo-light" else "18.6")):
        raise ValueError("inconsistent runtime evidence "+key)
    return path.relative_to(ROOT/"reports").as_posix(),meta
