"""Phase 2 spike: launch a wrapper-owned Save Garage engine instance headlessly,
probe it read-only, then stop it. Token is generated on this PC and never printed."""
import json, os, secrets, subprocess, sys, time, urllib.request, urllib.error

APP = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "Save Garage", "app")
PY = os.path.join(APP, "python", "python.exe")
MAIN = os.path.join(APP, "engine", "main.py")
HOME = os.path.join(os.path.expanduser("~"), "save-garage-agent")
os.makedirs(HOME, exist_ok=True)
PORT = 7283

token = secrets.token_urlsafe(32)
with open(os.path.join(HOME, "engine-token.txt"), "w") as f:
    f.write(token)

env = dict(os.environ)
env.update({
    "SAVEGARAGE_DESKTOP": "1",
    "SAVEGARAGE_NO_BROWSER": "1",
    "SAVEGARAGE_PORT": str(PORT),
    "SAVEGARAGE_HOST": "127.0.0.1",
    "SAVEGARAGE_TOKEN": token,
})

log = open(os.path.join(HOME, "engine-spike.log"), "ab")
proc = subprocess.Popen(
    [PY, MAIN, "--no-browser", "--port", str(PORT)],
    cwd=APP, env=env, stdout=log, stderr=log,
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
)
print("engine pid:", proc.pid)

def get_state(with_token):
    req = urllib.request.Request("http://127.0.0.1:%d/api/state" % PORT)
    if with_token:
        req.add_header("X-SaveGarage-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return None, str(e).encode()

ok = False
for i in range(30):
    if proc.poll() is not None:
        print("engine exited early, code:", proc.returncode)
        break
    status, body = get_state(True)
    if status == 200:
        st = json.loads(body)
        print("state OK: version=%s hasSession=%s slots=%d readyToUpload=%s job=%s xboxCloud=%s" % (
            st.get("version"), st.get("hasSession"), len(st.get("slots") or []),
            st.get("readyToUpload"),
            (st.get("job") or {}).get("status"),
            "present" if st.get("xboxCloud") else "absent"))
        ok = True
        break
    time.sleep(1)

if ok:
    status, body = get_state(False)
    print("no-token probe:", "FORBIDDEN" if b"forbidden" in body else "status %s" % status)

proc.terminate()
try:
    proc.wait(timeout=10)
except subprocess.TimeoutExpired:
    proc.kill()
print("engine stopped, code:", proc.returncode)
print("SPIKE:", "PASS" if ok else "FAIL")
