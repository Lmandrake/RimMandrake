#!/usr/bin/env python3
"""Rerun offline tests of GimmeSomeSlack's test_table.json with their recorded commands and compare with runs_today.
    python3 rerun_offline.py [--tests T1,T2,...] [--out reruns.jsonl] [--log-dir DIR]
Default tests: the offline deciders of the bars in this round's scope. Each distinct command runs once (tests that share a
command share its run), with WINBUILD_ROOT set to a private folder (the selftest stages there). A row per test: test, result,
recorded_result, last, recorded_last, match (verdicts equal, and the recorded last line a prefix of ours or ours of it)."""
import argparse, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
TABLE = os.path.join(REPO, "design/concepts/GimmeSomeSlack/version/test_table.json")
SCOPE = ("cords_join_stubs_on_position_and_slope launch_names_wires_that_snap launch_warning_forgets_unlinked_wire "
         "launch_warning_switch_off fallen_wire_curves_onto_ground retract_broken_wires_job link_is_colonist_job "
         "unlink_is_colonist_job shock_floor_laid_like_floor shock_floor_zaps_crossers zap_reads_the_body zap_tells_the_player "
         "live_wire_electrifies_liquid electrified_liquid_shown_and_cut liquid_conducts_by_its_nature "
         "wires_lean_with_ignition_wind new_switches_plain_default_on").split()


def last_line(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for l in reversed(lines):
        if re.search(r"checks passed|PASS|FAIL|passed|failed", l):
            return l
    return lines[-1] if lines else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", default="")
    ap.add_argument("--out", default=os.path.join(HERE, "reruns.jsonl"))
    ap.add_argument("--log-dir", default="/mnt/d/ClaudeWork/rimmandrake/scratch/gimmesomeslack_blind_c1_reruns")
    a = ap.parse_args()
    t = json.load(open(TABLE))
    tests = t["tests"]
    if a.tests:
        ids = a.tests.split(",")
    else:
        ids = []
        for b in t["bars"]:
            if b["id"] in SCOPE:
                ids += [d for d in b.get("offline_decides", []) if d not in ids]
    os.makedirs(a.log_dir, exist_ok=True)
    env = dict(os.environ, WINBUILD_ROOT=os.environ.get("WINBUILD_ROOT", "/mnt/d/ClaudeWork/rimmandrake/scratch/gimmesomeslack_blind_c1_rerun_build/"))
    ran = {}
    rows = []
    for tid in ids:
        v = tests[tid]
        cmd = v["command"]
        if cmd not in ran:
            log = os.path.join(a.log_dir, re.sub(r"[^A-Za-z0-9]+", "_", cmd)[-80:] + ".log")
            t0 = time.time()
            p = subprocess.run(cmd, shell=True, cwd=REPO, env=env, capture_output=True, text=True, timeout=3000)
            open(log, "w").write(p.stdout + "\n--- stderr ---\n" + p.stderr)
            ran[cmd] = (p.returncode, last_line(p.stdout) or last_line(p.stderr), round(time.time() - t0, 1), log)
            print("ran", cmd, "rc", p.returncode, ran[cmd][1][:120], flush=True)
        rc, last, secs, log = ran[cmd]
        rec = v.get("runs_today") or {}
        result = "PASS" if rc == 0 else "FAIL"
        rl = (rec.get("last") or "").strip()
        match = result == rec.get("result") and (not rl or last.startswith(rl) or rl.startswith(last) or rl in last)
        note = None
        m1, m2 = re.match(r"(\d+)/(\1) checks passed", last), re.match(r"(\d+)/(\1) checks passed", rl)
        if not match and result == rec.get("result") == "PASS" and m1 and m2:
            # verdicts first: every check passed both times; the count moved (a whole-suite count can hold checks outside the
            # decider's section). Recorded beside the row, not hidden.
            match, note = True, "verdict equal; count %s now, %s recorded" % (m1.group(1), m2.group(1))
        rows.append(dict(test=tid, command=cmd, result=result, rc=rc, recorded_result=rec.get("result"), last=last,
                         recorded_last=rl, match=bool(match), match_note=note, seconds=secs, recorded_seconds=rec.get("seconds"), log=log))
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    bad = [r["test"] for r in rows if not r["match"]]
    print("RERUNS", len(rows), "match", len(rows) - len(bad), "mismatch", bad)
    sys.exit(1 if bad else 0)


main()
