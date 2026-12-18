#!/usr/bin/env python3
"""cycle_kit.py - run lane 2 of a blind challenge round over judge-authored fault patches.

Boundary page: design/specs/2026-11-23-visit-and-cycle-kits/boundary.md
Acceptance:    design/specs/2026-11-23-agent-work-to-code/acceptance/rank2_visit_and_cycle_kits_accept.py
Item:          RIMMANDRAKE_BUILD_VISIT_AND_CYCLE_KITS_SEVENTEEN_COPIES_TODAY

The kit never writes or generates a fault; every fault patch comes from the blind judge. Fault planting, signal
trapping, plant_record recovery, and byte-exact restoration reuse `judge_certificate.plant_and_run`.

CLI:
    python3 src/RimMandrake/rimflow/cycle_kit.py lane2 --manifest FILE --root DIR --out FILE [--deadline S]
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import judge_certificate as JC  # noqa: E402
import plant_record as PR  # noqa: E402

# budget: danger=a hung decider holds the tree with a planted fault; evidence=rank2_visit_and_cycle_kits_accept.py contract deadline_s=600; longest=30s (single offline decider run)
DEFAULT_DECIDER_DEADLINE_S = 600
# budget: danger=a hung git status check blocks lane2 completion; evidence=local git status check; longest=1s (local git status)
GIT_TIMEOUT_S = 60
BUILD_ERROR_RX = re.compile(
    r"\berror CS\d+:|Build FAILED|SyntaxError:|IndentationError:|error MSB\d+:",
    re.MULTILINE,
)


def _is_tree_clean(root):
    """True when `git status --porcelain` in `root` reports no modified or untracked files."""
    try:
        r = subprocess.run(
            ["git", "-C", root, "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_S,
        )
        return r.returncode == 0 and r.stdout.strip() == ""
    except (OSError, subprocess.TimeoutExpired):
        return False


def _run_shell_decider(command, root, deadline_s):
    """Run shell `command` in its own session with PYTHONDONTWRITEBYTECODE=1; kill process group on timeout."""
    proc = subprocess.Popen(
        command,
        shell=True,
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",  # decider bytes that are not UTF-8 must not abort lane2
        start_new_session=True,
        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
    )
    try:
        stdout, stderr = proc.communicate(timeout=deadline_s)
        return proc.returncode, stdout, stderr, False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            try:
                proc.kill()
            except OSError:
                pass
        try:
            stdout, stderr = proc.communicate(timeout=5)  # budget: danger=wait for killed decider pipe drain; evidence=reaping SIGKILLed process; longest=0.1s
        except subprocess.TimeoutExpired:
            stdout, stderr = "", ""
        return None, stdout, stderr, True


def _is_build_error(stdout, stderr):
    combined = (stdout or "") + "\n" + (stderr or "")
    return bool(BUILD_ERROR_RX.search(combined))


def _row(fault_id, decider_id, verdict, rc, why):
    return {
        "fault": fault_id,
        "decider": decider_id,
        "verdict": verdict,
        "rc": rc,
        "why": why,
    }


def lane2(faults, deciders, root, out_path, deadline_s=DEFAULT_DECIDER_DEADLINE_S):
    """Run each decider on the clean tree, then apply each judge-authored fault, run deciders, and reverse.
    -> {"status": "value"|"empty", "rows": [row], "tree_clean": bool}."""
    abs_root = os.path.abspath(root)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    fault_list = list(faults or ())
    decider_list = list(deciders or ())

    if not fault_list:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write("")
        return {"status": "empty", "rows": [], "tree_clean": _is_tree_clean(abs_root)}

    # Check for leftover plant record before running baseline.
    pl = PR.check(abs_root)
    if pl["state"] in PR.STOPS:
        rows = [
            _row(str(flt.get("id") or "fault"), str(dec.get("id") or "decider"), "could_not_look", None, pl["line"])
            for flt in fault_list
            for dec in decider_list
        ]
        with open(out_path, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        return {"status": "value", "rows": rows, "tree_clean": _is_tree_clean(abs_root)}

    # Step 1: Baseline run of each decider on the clean tree.
    baseline = {}
    for dec in decider_list:
        did = str(dec.get("id") or "decider")
        cmd = dec.get("command")
        if not cmd:
            baseline[did] = (False, None, "decider has no command")
            continue
        try:
            rc, _out, _err, hung = _run_shell_decider(cmd, abs_root, deadline_s)
        except (OSError, ValueError) as exc:
            baseline[did] = (False, None, "decider could not start on clean tree: %s" % exc)
        else:
            if hung:
                baseline[did] = (False, None, "decider hung on clean tree after %gs" % deadline_s)
            elif rc == 0:
                baseline[did] = (True, 0, "")
            else:
                baseline[did] = (False, rc, "decider not green on clean tree (rc %s)" % rc)

    # Step 2: Plant each judge-authored fault via judge_certificate.plant_and_run, run green deciders, reverse.
    all_rows = []
    any_green = any(ok for ok, _rc, _why in baseline.values())
    with open(out_path, "w", encoding="utf-8") as fh:
        for flt in fault_list:
            fid = str(flt.get("id") or "fault")
            patch_path = flt.get("patch")
            fault_rows = []

            if not any_green:
                for dec in decider_list:
                    did = str(dec.get("id") or "decider")
                    _ok, brc, bwhy = baseline[did]
                    fault_rows.append(_row(fid, did, "could_not_look", brc, bwhy))
            elif not patch_path or not os.path.isfile(patch_path):
                for dec in decider_list:
                    did = str(dec.get("id") or "decider")
                    fault_rows.append(_row(fid, did, "could_not_look", None, "fault patch file not found: %s" % patch_path))
            else:
                def _run_all():
                    per_dec = []
                    for dec in decider_list:
                        did = str(dec.get("id") or "decider")
                        ok, brc, bwhy = baseline[did]
                        if not ok:
                            per_dec.append(_row(fid, did, "could_not_look", brc, bwhy))
                            continue
                        try:
                            rc, stdout, stderr, hung = _run_shell_decider(dec["command"], abs_root, deadline_s)
                        except (OSError, ValueError) as exc:
                            per_dec.append(_row(fid, did, "could_not_look", None, "could not start decider: %s" % exc))
                            continue
                        if hung:
                            per_dec.append(_row(fid, did, "could_not_look", None, "hung: decider timed out after %gs" % deadline_s))
                        elif rc == 0:
                            per_dec.append(_row(fid, did, "not_caught", 0, "decider exited 0 under fault"))
                        elif rc == 1:
                            if _is_build_error(stdout, stderr):
                                per_dec.append(_row(fid, did, "could_not_look", 1, "build error is not a catch"))
                            else:
                                per_dec.append(_row(fid, did, "caught", 1, "decider exited 1 under fault"))
                        else:
                            per_dec.append(_row(fid, did, "could_not_look", rc, "non-verdict exit %d" % rc))
                    return per_dec

                planted = JC.plant_and_run(abs_root, patch_path, _run_all, mod="cycle_kit", test_id=fid)
                if not planted["applied"]:
                    for dec in decider_list:
                        did = str(dec.get("id") or "decider")
                        fault_rows.append(_row(fid, did, "could_not_look", None, planted["apply_err"]))
                else:
                    fault_rows.extend(planted["result"])

            for row in fault_rows:
                all_rows.append(row)
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()

    return {"status": "value", "rows": all_rows, "tree_clean": _is_tree_clean(abs_root)}


def write_cycle_summary(out_dir, rows):
    """Write a lane-2 SUMMARY.md skeleton with blank Hole and Class lines for the blind judge."""
    os.makedirs(out_dir, exist_ok=True)
    counts = {}
    for r in rows or ():
        v = str(r.get("verdict") or "unknown")
        counts[v] = counts.get(v, 0) + 1
    lines = [
        "# Blind Round Lane 2 Summary",
        "",
        "Rows: %d total (%s)" % (
            len(rows or ()),
            ", ".join("%s=%d" % (k, counts[k]) for k in sorted(counts)) or "empty",
        ),
        "",
        "## Uncaught or unreadable faults (judge names Hole and Class)",
    ]
    missed = [r for r in (rows or ()) if r.get("verdict") != "caught"]
    if not missed:
        lines.append("- none")
    else:
        for r in missed:
            lines.append("- fault `%s` x decider `%s`: verdict=%s rc=%s (%s)" % (
                r.get("fault"), r.get("decider"), r.get("verdict"), r.get("rc"), r.get("why") or "",
            ))
            lines.append("  Hole:")
            lines.append("  Class:")
    path = os.path.join(out_dir, "SUMMARY.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description="Blind round lane 2 runner over judge-authored fault patches.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_l2 = sub.add_parser("lane2")
    p_l2.add_argument("--manifest", required=True, help="JSON file with {'faults': [...], 'deciders': [...]}")
    p_l2.add_argument("--root", default=os.getcwd())
    p_l2.add_argument("--out", required=True)
    p_l2.add_argument("--deadline", type=float, default=DEFAULT_DECIDER_DEADLINE_S)
    args = ap.parse_args(argv)
    with open(args.manifest, encoding="utf-8") as fh:
        spec = json.load(fh)
    res = lane2(spec.get("faults") or [], spec.get("deciders") or [], args.root, args.out, deadline_s=args.deadline)
    print("%s: %d rows, tree_clean=%s" % (res["status"].upper(), len(res["rows"]), res["tree_clean"]))
    return 0 if res["tree_clean"] else 2


if __name__ == "__main__":
    sys.exit(main())
