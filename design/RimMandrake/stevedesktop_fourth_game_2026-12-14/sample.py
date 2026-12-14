import json, os, glob, subprocess, sys, time, datetime
S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(S, "..", "..", "..", "src", "RimMandrake", "Utils"))
from game_paths import LOCALLOW  # the one seam for the game's userdata path (selftest_one_path_seam.py)
DIRS = {"Steve1": os.path.join(LOCALLOW, "JawaBench"),
        "Steve2": "/mnt/d/ClaudeWork/rimmandrake/instances/b/JawaBench",
        "Steve3": "/mnt/d/ClaudeWork/rimmandrake/instances/c/JawaBench"}
for extra in sys.argv[3:]:
    n, d = extra.split("=", 1); DIRS[n] = d
def game_state(d):
    fs = sorted(glob.glob(os.path.join(d, "tps", "tps_*.jsonl")), key=os.path.getmtime)
    if not fs: return {"state": "no tps"}
    f = fs[-1]; out = {"file": os.path.basename(f), "age_s": round(time.time() - os.path.getmtime(f))}
    with open(f, "rb") as fh:
        offset = max(0, os.path.getsize(f) - 200000)
        if offset:
            fh.seek(offset - 1)
            if fh.read(1) != b"\n":
                fh.readline()
        lines = fh.read().decode("utf8", "replace").splitlines()
    for ln in reversed(lines):
        try: r = json.loads(ln)
        except Exception: continue
        k = r.get("kind")
        if k == "sample" and "sample" not in out:
            out["sample"] = {x: r.get(x) for x in ("utc", "state", "fps", "tps", "gapMaxMs", "simMs", "heapMB", "speed", "frames", "dReal")}
        if k == "vitals" and "curMap" not in out: out["curMap"] = r.get("curMap")
        if k == "menu" and "menu" not in out: out["menu"] = r.get("programState"); out["menu_utc"] = r.get("utc")
        if "sample" in out and "curMap" in out: break
    return out
ps1 = subprocess.run(["wslpath", "-w", os.path.join(S, "mem4.ps1")], capture_output=True, text=True).stdout.strip()
n = int(sys.argv[1]); gap = int(sys.argv[2])
log = open(os.path.join(S, "samples.jsonl"), "a")
for i in range(n):
    t = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ps = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1], capture_output=True, text=True, timeout=180).stdout
    nv = subprocess.run(["nvidia-smi.exe", "--query-gpu=memory.used,memory.free,memory.total,utilization.gpu", "--format=csv,noheader"], capture_output=True, text=True, timeout=60).stdout.strip()
    la = open("/proc/loadavg").read().split()[:3]
    rec = {"t": t, "ps": ps.strip().splitlines(), "nvidia": nv, "wsl_load": la, "games": {g: game_state(d) for g, d in DIRS.items()}}
    log.write(json.dumps(rec) + "\n"); log.flush()
    print(t, nv, la, [l for l in rec["ps"] if l.startswith(("WIN", "PROC Rim"))], {g: (v.get("sample") or {}).get("state", v.get("menu")) for g, v in rec["games"].items()}, {g: v.get("curMap") for g, v in rec["games"].items()}, flush=True)
    if i < n - 1: time.sleep(gap)
