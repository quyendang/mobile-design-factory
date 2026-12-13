import json
import subprocess
import signal

signal.alarm(35)
server=subprocess.Popen(["codex","app-server","--stdio"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
def send(data):
    print(json.dumps(data),file=server.stdin,flush=True)
    if "id" in data:
        for line in server.stdout:
            response=json.loads(line)
            if response.get("id")==data["id"]:
                if response.get("error"):
                    raise RuntimeError(response["error"]["message"])
                return response["result"]
try:
    send({"method":"initialize","id":1,"params":{"clientInfo":{"name":"mdf_test","version":"0.1.0"}}})
    send({"method":"initialized","params":{}})
    result=send({"method":"skills/list","id":2,"params":{"forceReload":True}})
    skills=[s for entry in result["data"] for s in entry["skills"] if "mdf" in s["name"]]
    print("Discovered",[(s["name"],s.get("enabled")) for s in skills])
    assert any(s.get("enabled") and "mdf-design" in s["name"] for s in skills)
finally:
    server.terminate()
    server.wait(timeout=5)
