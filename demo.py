"""Run app.py first, then this in a second terminal."""
import json, urllib.request
def api(path, data=None):
    req = urllib.request.Request("http://127.0.0.1:8000" + path,
        None if data is None else json.dumps(data).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r: return json.load(r)

api("/students", {"name": "Test Student", "parent": "Test Parent", "phone": "0000000000",
                  "dept": "CSE", "attendance": 62, "consent": True})
task = api("/tasks", {"dept": "CSE"})
for call in api(f"/tasks/{task['id']}/start", {}):
    print("AI:", call["ai"])
    for text in ["Yes, speaking", "He was sick, we have a certificate"]:
        r = api(f"/calls/{call['call_id']}/reply", {"text": text})
        print("Parent:", text); print("AI:", r["ai"])
        if r["state"] == "ended": break
print(api("/dashboard"))
