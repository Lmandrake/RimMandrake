#!/usr/bin/env python3
"""Plant each fault of planted_faults.json in turn, run the deciders of its offline bars and lane 1, restore byte for byte.

    WINBUILD_ROOT=/mnt/d/ClaudeWork/rimmandrake/scratch/pyrelands_blind_c1_mut/ python3 plant_faults.py [--only PF_A,PF_B] [--out f]

A fault is CAUGHT only by a NEW failing row: a decider that PASSed at baseline and fails with the fault in, or a lane-1 row id that
is FAIL with the fault in and was not FAIL at baseline. A non-zero rc alone never counts. A fault whose `old` text is not found
exactly once is not planted (row `not_planted`). Fault kinds: text replace (file, old, new), create (a new file), png_flat (the
picture replaced by a flat one-colour PNG of the same size). Restores on SIGTERM, SIGINT and SIGHUP; ends by proving
`git diff --quiet -- src/RimMandrake/Pyrelands` and no untracked file left there. Writes planted_results.jsonl: baseline first,
one row per fault, {"tree_clean_after": true|false} last. Hang guard per suite run: 3600 s (10x the slowest decider, 155 s,
rounded up; a fault can make a test loop)."""
import argparse, json, os, signal, struct, subprocess, sys, tempfile, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
TABLE = os.path.join(REPO, "design/concepts/Pyrelands/version/test_table.json")
LANE1 = os.path.join(HERE, "..", "lane1", "run_lane1.py")
OFFLINE = ["ash_fertility_probe", "biome_text_says_engineered", "inv_firebreak_firefoam", "inv_lightning_breaker", "inv_settings_gate",
           "inv_art_and_text", "mechanics_switch_plain_no_biome", "crestfeather_has_its_own_look"]
HANG_S = 3600
SAVED = {}   # path -> original bytes, or None for a file the fault created


def restore():
    for p, b in list(SAVED.items()):
        if b is None:
            if os.path.exists(p):
                os.remove(p)
        else:
            open(p, "wb").write(b)
        SAVED.pop(p, None)


def on_signal(sig, frame):
    restore()
    sys.exit(128 + sig)


for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(s, on_signal)


def flat_png(w, h):
    raw = b"".join(b"\x00" + b"\xc8\x64\x32\xff" * w for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def plant(f):
    p = os.path.join(REPO, f["file"])
    if f.get("create"):
        if os.path.exists(p):
            return "the file to create already exists"
        SAVED[p] = None
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(f["new"])
        return None
    if not os.path.exists(p):
        return "no such file"
    b = open(p, "rb").read()
    if f.get("png_flat"):
        w, h = struct.unpack(">II", b[16:24])
        SAVED[p] = b
        open(p, "wb").write(flat_png(w, h))
        return None
    t = b.decode("utf-8")
    n = t.count(f["old"])
    if n != 1:
        return "old text found %d times" % n
    SAVED[p] = b
    open(p, "wb").write(t.replace(f["old"], f["new"]).encode("utf-8"))
    return None


def deciders():
    t = json.load(open(TABLE))
    bars = {b["id"]: b for b in t["bars"]}
    return {b: [d for d in bars[b].get("decides", []) if t["tests"].get(d, {}).get("kind") in ("offline", "record")] for b in OFFLINE}, t["tests"]


def run_decider(tid, tests, env):
    try:
        p = subprocess.run(tests[tid]["command"], shell=True, cwd=REPO, capture_output=True, text=True, timeout=HANG_S, env=env)
        lines = [l for l in ((p.stdout or "") + (p.stderr or "")).splitlines() if l.strip()]
        return ("PASS" if p.returncode == 0 else "FAIL"), (lines[-1][:240] if lines else "")
    except subprocess.TimeoutExpired:
        return "UNRUN", "hang guard %d s" % HANG_S


def run_lane1(env):
    out = tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False).name
    try:
        p = subprocess.run(["python3", LANE1, "--out", out], cwd=REPO, capture_output=True, text=True, timeout=HANG_S, env=env)
        if p.returncode == 2:
            return None, "lane 1 could not build or run: " + (p.stdout + p.stderr)[-300:]
        rows = [json.loads(l) for l in open(out)]
        return {r["id"] for r in rows if r["verdict"] == "FAIL"}, "%d rows" % len(rows)
    except subprocess.TimeoutExpired:
        return None, "hang guard %d s" % HANG_S
    finally:
        if os.path.exists(out):
            os.remove(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default=os.path.join(HERE, "planted_results.jsonl"))
    a = ap.parse_args()
    root = os.environ.get("WINBUILD_ROOT")
    if not root:
        print("WINBUILD_ROOT is not set: set it to a private folder (the deciders' C# builds stage there)")
        sys.exit(2)
    env = dict(os.environ, PYRE_LANE1_STAGE=os.path.join(root.rstrip("/"), "lane1"))
    faults = json.load(open(os.path.join(HERE, "planted_faults.json")))["faults"]
    only = [x for x in a.only.split(",") if x]
    if only:
        faults = [f for f in faults if f["id"] in only]
    dec, tests = deciders()
    out = open(a.out, "w")
    # baseline: every decider the faults name, and lane 1
    need = sorted({d for f in faults for b in f["bars"] if b in dec for d in dec[b]})
    base = {d: run_decider(d, tests, env) for d in need}
    base_l1, l1note = run_lane1(env)
    out.write(json.dumps({"baseline": True, "deciders": {d: v[0] for d, v in base.items()}, "lane1_fail_rows": sorted(base_l1 or []), "lane1": l1note}) + "\n")
    out.flush()
    print("BASELINE", {d: v[0] for d, v in base.items()}, "lane1 FAIL rows", sorted(base_l1 or []), l1note)
    try:
        for f in faults:
            t0 = time.time()
            why = plant(f)
            if why:
                restore()
                r = {"id": f["id"], "not_planted": why}
                out.write(json.dumps(r) + "\n"); out.flush(); print("NOT PLANTED", f["id"], why)
                continue
            try:
                ds = sorted({d for b in f["bars"] if b in dec for d in dec[b]})
                res = {d: run_decider(d, tests, env) for d in ds}
                l1, note = run_lane1(env)
            finally:
                restore()
            caught_by = [d for d, v in res.items() if v[0] == "FAIL" and base.get(d, ("PASS",))[0] == "PASS"]
            new_l1 = sorted((l1 or set()) - (base_l1 or set()))
            r = {"id": f["id"], "file": f["file"], "where": f.get("where"), "bars": f["bars"],
                 "deciders": {d: v[0] for d, v in res.items()}, "decider_last": {d: v[1] for d, v in res.items() if v[0] != "PASS"},
                 "lane1_new_fail_rows": new_l1, "lane1": note if l1 is None else "ran",
                 "caught_by_deciders": caught_by, "caught_by_lane1": bool(new_l1), "caught": bool(caught_by or new_l1),
                 "seconds": round(time.time() - t0, 1)}
            out.write(json.dumps(r) + "\n"); out.flush()
            print("%-40s caught=%-5s deciders=%s lane1=%s %.0fs" % (f["id"], r["caught"], caught_by, new_l1, r["seconds"]))
    finally:
        restore()
        clean = subprocess.run(["git", "diff", "--quiet", "--", "src/RimMandrake/Pyrelands"], cwd=REPO).returncode == 0
        untracked = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--", "src/RimMandrake/Pyrelands"], cwd=REPO,
                                   capture_output=True, text=True).stdout.strip()
        ok = clean and not untracked
        out.write(json.dumps({"tree_clean_after": ok} if ok else {"tree_clean_after": False, "left": untracked}) + "\n")
        out.close()
        print("TREE CLEAN" if ok else "TREE NOT CLEAN: " + untracked)


main()
