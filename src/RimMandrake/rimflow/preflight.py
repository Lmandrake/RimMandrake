#!/usr/bin/env python3
"""THE PREFLIGHT (Maturation Pipeline Stage 2), one program for every mod. No model, no game.

Page: design/specs/2026-12-05-preflight-one-program/boundary.md (what it accepts, what it does not survive, its
promises; each promise has a test of its name in selftest_preflight.py). Item
RIMMANDRAKE_DIRECTSUN_0_1_0_PREFLIGHT_LOCK_BARS_TEST_TABLE. It replaces the per-mod throwaway preflights for their
common core; a mod's own clause stays in a program beside its version.

    python3 src/RimMandrake/rimflow/preflight.py run <Mod> [--write] [--no-run] [--root DIR]

Reads design/concepts/<Mod>/version/{VERSION.json, locked_bars.json, test_table.json, bars.md} and the concept's
scenes.json and record.json. Each refusal carries its route: Stage 1 (the locked design is wrong), Stage 2 (the test
table is wrong: this stage repairs it) or Stage 3 (work owed to the offline build). The exit
(maturation.read_preflight_exit) passes when nothing is refused or each refusal routes to Stage 3.
Exit 0 the exit passes; 1 a refusal routes to Stage 1 or 2 (an absent test table is one, to Stage 2); 2 could not look
(nothing written).
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import maturation as M                   # noqa: E402  (_table_runnable: the real reader of a test table)
import model                           # noqa: E402  (ledger_files: frozen events.jsonl plus events/*.jsonl shards)
import rerun_relation as RR            # noqa: E402  (_clean: a declared path as the relation reads it)
import tests_name_their_part as TN     # noqa: E402  (whole_kind, suite_command: the whole-unit rule)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import time_budget                     # noqa: E402  (CALL_S: the shared hang guard of one call)

PROGRAM = "src/RimMandrake/rimflow/preflight.py"
STAGES = {"2": 0, "3": 1, "4-5": 2, "6": 3, "8": 4}
S1, S2, S3 = "Stage 1", "Stage 2", "Stage 3"
RUNNABLE_FLAGS = ("every_decider_runnable_today", "offline_green_today", "any_test_runnable_today")
# Hang guard, not a speed bar: a hung test would hold the preflight run forever. Longest measured run 52 s
# (selftest_direct_sun.py, 2026-12-05); 3600 s is more than 10 times it (boundary.md LIMITS).
HANG_GUARD_S = 3600


class CouldNotLook(Exception):
    pass


def _json(root, rel, need=True):
    p = os.path.join(root, rel)
    if not os.path.exists(p):
        if need:
            raise CouldNotLook("%s is absent" % rel)
        return None
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise CouldNotLook("%s does not parse: %s" % (rel, e))


def tests_of(tt):
    t = tt.get("tests") or {}
    if isinstance(t, list):
        t = {x.get("id"): x for x in t if isinstance(x, dict) and x.get("id")}
    return {k: v for k, v in t.items() if isinstance(v, dict)}


def _aslist(v):
    return [v] if isinstance(v, str) else [x for x in (v or []) if isinstance(x, str)]


def _polish_removed_ids(root, ver):
    """-> {scene id} whose removal from test_table.json is recorded in version/polish.md (2026-11-20 rule)."""
    p = os.path.join(root, ver, "polish.md")
    if not os.path.isfile(p):
        return set()
    out, under = set(), False
    with open(p, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            if ln.startswith("#"):
                under = "removed from the test table" in ln
            elif ln.startswith("record:"):
                out.update(re.findall(r"`(\w+)`", ln))
            elif under:
                m = re.match(r"^- `(\w+)`", ln)
                if m:
                    out.add(m.group(1))
    return out


def real(root, path):
    p = RR._clean(path)
    return bool(p) and os.path.exists(os.path.join(root, p.rstrip("/")))


def ledger_ids(root):
    files = model.ledger_files(os.path.join(root, "infrastructure", "state", "ledger", "events.jsonl"))
    if not files:
        return None
    ids, pat = set(), re.compile(r'"id"\s*:\s*"([^"]+)"')
    for f in files:
        with open(f, encoding="utf-8", errors="replace") as fh:
            for ln in fh:          # line by line: the shards hold tens of MB, the id set a few hundred KB
                ids.update(pat.findall(ln))
    return ids


def run_command(root, cmd):
    """-> {"result": PASS|FAIL|UNMEASURED, "rc", "seconds", "last"}: one run of a built offline test's command."""
    t0 = time.time()
    try:
        p = subprocess.run(shlex.split(cmd), cwd=root, capture_output=True, text=True, timeout=HANG_GUARD_S)
        out, rc = (p.stdout or "") + (p.stderr or ""), p.returncode
    except subprocess.TimeoutExpired:
        return {"result": "UNMEASURED", "rc": None, "seconds": HANG_GUARD_S,
                "last": "stopped by the %d s hang guard" % HANG_GUARD_S}
    except OSError as e:
        return {"result": "UNMEASURED", "rc": None, "seconds": round(time.time() - t0, 1), "last": "could not start: %s" % e}
    lines = [l for l in out.splitlines() if l.strip()]
    fails = [l for l in lines if l.startswith("FAIL")]
    return {"result": "PASS" if rc == 0 else "FAIL", "rc": rc, "seconds": round(time.time() - t0, 1),
            "last": fails[0] if fails and rc else lines[-1] if lines else ""}


def preflight(root, mod, run_tests=True, runner=run_command):
    """-> the preflight record of the mod's current version. Raises CouldNotLook."""
    con = "design/concepts/%s" % mod
    ver = con + "/version"
    locked = _json(root, ver + "/locked_bars.json")
    # an absent table is a measured Stage 2 fault, not a could-not-look: a first version reaches this stage with its
    # bars locked and no table, and this stage writes the table (RIMMANDRAKE_REPAIR_UTILITYCREATURES_FORM_REFUSAL_AT_RUN_THREE)
    tt = _json(root, ver + "/test_table.json", need=False)
    table_absent = tt is None
    if table_absent:
        tt = {"tests": {}, "bars": []}
    if not isinstance(locked, dict) or not isinstance(tt, dict):
        raise CouldNotLook("locked_bars.json or test_table.json is not an object")
    vjson = _json(root, ver + "/VERSION.json", need=False)
    scenes = _json(root, con + "/scenes.json", need=False)
    record = _json(root, con + "/record.json", need=False)
    version = str((vjson or {}).get("version") or locked.get("version") or tt.get("version") or "")
    T = tests_of(tt)
    B = [b for b in (tt.get("bars") or []) if isinstance(b, dict)]
    bids = {b.get("id"): b for b in B}
    ids = list(locked.get("ids") or [])
    ledger = ledger_ids(root)
    checks, refusals, runs = [], [], {}

    def check(cid, what, found, evidence, verdict=None, notes=None):
        for line, ev, fix, route in found:
            refusals.append({"check": cid, "line": line, "evidence": ev, "smallest_fix": fix, "route": route})
        checks.append({"id": cid, "what": what, "verdict": verdict or ("refuse" if found else "pass"),
                       "refusals": len(found), "evidence": evidence, "notes": notes})

    # table_present
    f = [("version/test_table.json", "absent: no table names the deciding tests of the locked bars",
          "write the table in the common form (one row per locked bar with its deciding tests, one entry per test; "
          "design/specs/2026-12-05-preflight-one-program/boundary.md, the-common-table), then run `python3 %s run %s "
          "--write`" % (PROGRAM, mod), S2)] if table_absent else []
    check("table_present", "the version has a test table", f, "%s/test_table.json %s" % (
        ver, "absent" if table_absent else "read"))

    # version_locked
    f = []
    if not isinstance(vjson, dict):
        f.append(("version/VERSION.json", "absent", "lock the Design Version", S1))
    else:
        if not str(vjson.get("state", "")).startswith("locked"):
            f.append(("version/VERSION.json", "state %r" % vjson.get("state"), "lock the Design Version", S1))
        if locked.get("version") and str(locked["version"]) != version:
            f.append(("version/locked_bars.json", "version %s, VERSION.json %s" % (locked["version"], version),
                      "lock the bars of this version (`maturation.py lock-bars %s`)" % mod, S1))
    check("version_locked", "the Design Version is locked and its bars are its own", f, "version %s" % version)

    # bars_complete
    f = []
    have = [b.get("id") for b in B]
    if not ids:
        f.append(("version/locked_bars.json", "names no bar", "lock the bars (`maturation.py lock-bars %s`)" % mod, S1))
    for b in sorted(set(ids) - set(have)):
        f.append(("bar " + b, "locked, not in test_table.json", "add the bar with its deciding tests", S2))
    for b in sorted(set(have) - set(ids)):
        f.append(("bar %s" % b, "in test_table.json, not locked", "drop it, or lock it in the design", S2))
    for b in sorted({x for x in have if have.count(x) > 1}):
        f.append(("bar %s" % b, "twice in test_table.json", "keep one row", S2))
    bars_complete_ok = not f
    check("bars_complete", "the table holds exactly the locked bars", f, "%d bars, %d locked" % (len(have), len(ids)))

    # runnable_flags (maturation._table_runnable and maturation_now read these true/false flags on each bar)
    f, notes = [], None
    if table_absent:
        notes = "no test_table.json: skipped"
    else:
        raw_bars = tt.get("bars")
        if not isinstance(raw_bars, list):
            f.append(("version/test_table.json", "bars is not a list",
                      "write bars as a list of bar objects with true/false %s" % ", ".join(RUNNABLE_FLAGS), S2))
        else:
            if len(B) != len(raw_bars):
                f.append(("version/test_table.json", "bars contains a non-object entry",
                          "keep only bar objects in test_table.json bars", S2))
            for b in B:
                missing = [k for k in RUNNABLE_FLAGS if not isinstance(b.get(k), bool)]
                if missing:
                    f.append(("bar %s" % b.get("id"), "lacks true/false %s" % ", ".join(missing),
                              "write true/false %s on each bar (read by maturation._table_runnable and maturation_now)"
                              % ", ".join(RUNNABLE_FLAGS), S2))
        if not f and bars_complete_ok:
            bad, why = M._table_runnable(tt, vjson, ids)
            if bad is None:
                f.append(("version/test_table.json", "maturation._table_runnable refuses the table: %s" % why,
                          "repair test_table.json so maturation._table_runnable accepts it", S2))
    check("runnable_flags", "every bar carries true/false runnable-today flags and maturation._table_runnable reads it",
          f, "%d bars checked" % len(B), notes=notes)

    # bars_decided
    f = []
    for b in B:
        if not _aslist(b.get("decides")):
            f.append(("bar %s" % b.get("id"), "no deciding test", "name the test that decides it", S2))
        for x in _aslist(b.get("decides")) + _aslist(b.get("supports")):
            if x not in T:
                f.append(("bar %s" % b.get("id"), "names test %s, which the table does not define" % x,
                          "define the test or drop the name", S2))
    check("bars_decided", "every bar names a deciding test and every named test is defined", f,
          "%d bars, %d tests" % (len(B), len(T)))

    # stages_named
    f = []
    for tid, x in T.items():
        if str(x.get("stage")) not in STAGES:
            f.append(("test " + tid, "stage %r" % x.get("stage"), "give it stage 2, 3, 4-5, 6 or 8", S2))
        if not str(x.get("kind") or "").strip():
            f.append(("test " + tid, "no kind", "give it a kind (offline, live_minimal, look, ...)", S2))
    for b in B:
        st = [str(T[d]["stage"]) for d in _aslist(b.get("decides")) if d in T and str(T[d].get("stage")) in STAGES]
        top = max(st, key=lambda s: STAGES[s]) if st else None
        if b.get("proves_at") is not None and top and str(b["proves_at"]) != top:
            f.append(("bar %s" % b.get("id"), "proves_at %s, its deciders reach %s" % (b["proves_at"], top),
                      "set proves_at to %s" % top, S2))
    check("stages_named", "every test names its stage; each bar's proves_at is its highest decider", f, "%d tests" % len(T))

    # parts_named
    f = []
    for tid, x in T.items():
        if str(x.get("kind")) == "look":
            continue
        if not _aslist(x.get("reads")) and not _aslist(x.get("exercises")) and not x.get("file"):
            f.append(("test " + tid, "declares no file and no read", "name the files it reads", S2))
        if str(x.get("whole_why") or "").strip():
            continue
        for k in ("reads", "exercises", "file"):
            for e in _aslist(x.get(k)):
                w = TN.whole_kind(e, root)
                if w:
                    f.append(("test " + tid, "%s %r is %s" % (k, e, w), "name the files or parts it reads "
                              "(`F.cs::Type,member`), or say why in whole_why", S2))
        if x.get("kind") == "live_full":
            f.append(("test " + tid, "a full-list check declares the whole mod", "use the small list, or say why in "
                      "whole_why", S2))
        if TN.suite_command(str(x.get("command") or ""), root):
            f.append(("test " + tid, "command %r runs a whole suite" % x.get("command"), "run one test (--only)", S2))
    check("parts_named", "every test names the files it reads, never a whole unit without whole_why", f,
          "%d tests" % len(T))

    # owed_to_the_build
    f = [("test " + tid, "marked new: %s is not written yet%s" % (x.get("case") or x.get("file") or "its code",
          " (%s)" % (x.get("item") or x.get("owed_by")) if (x.get("item") or x.get("owed_by")) else ""),
          "write and run it in the offline build", S3) for tid, x in sorted(T.items()) if x.get("new")]
    check("owed_to_the_build", "every test that is not written yet is owed to the offline build", f,
          "%d new tests" % len(f))

    # files_real (a built test's file and reads)
    f = []
    for tid, x in T.items():
        if x.get("new") or str(x.get("kind")) == "look":
            continue
        for e in ([x["file"]] if x.get("file") else []) + _aslist(x.get("reads")):
            if not TN.whole_kind(e, root) and RR._clean(e) not in ("", RR.NONE) and not real(root, e):
                f.append(("test " + tid, "%s is not real" % e, "point it at the real file, or mark the test new", S2))
    check("files_real", "every built test's file and reads are real", f, "%d tests" % len(T))

    # entries_written (a built live test's entry is in its file)
    f, texts = [], {}       # one read of each scene file, however many rows name it
    for tid, x in T.items():
        if x.get("new") or not str(x.get("kind", "")).startswith("live") or not x.get("entry") or not x.get("file"):
            continue
        p = os.path.join(root, RR._clean(x["file"]))
        if p not in texts:
            if not os.path.isfile(p):
                texts[p] = None
            else:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    texts[p] = fh.read()
        src = texts[p]
        if src is None:
            continue        # files_real names it
        e = re.escape(x["entry"])
        if not re.search(r"^\s*def %s\(|[\"']%s[\"']" % (e, e), src, re.M):
            f.append(("test " + tid, "entry %s is not in %s" % (x["entry"], x["file"]), "write the scene's entry", S3))
    check("entries_written", "every built live test's entry is written in its file", f, "%d live tests" % sum(
        1 for x in T.values() if str(x.get("kind", "")).startswith("live")))

    # why_game
    f = [("test " + tid, "no why_game or cheaper_why", "say why an offline test cannot decide it", S2)
         for tid, x in sorted(T.items()) if str(x.get("kind", "")).startswith("live")
         and not str(x.get("why_game") or x.get("cheaper_why") or "").strip()]
    check("why_game", "every live test says why an offline test cannot decide its bar", f, "%d live tests" % sum(
        1 for x in T.values() if str(x.get("kind", "")).startswith("live")))

    # scenes_wired
    f, notes = [], None
    if not isinstance(scenes, dict):
        notes = "no scenes.json: skipped"
    else:
        removed = _polish_removed_ids(root, ver)
        on_bar = {x for b in B for x in _aslist(b.get("decides"))}
        for sc in scenes.get("scenes") or []:
            if not isinstance(sc, dict) or sc.get("kind") in ("exploration", "interaction") or not sc.get("entry_point"):
                continue
            sid = sc.get("id")
            if sid in removed:
                continue
            reqs = _aslist(sc.get("requirement"))
            if reqs and not any(leaf in bids for leaf in reqs):
                continue
            if sid not in T:
                f.append(("scenes.json " + str(sid), "no test row", "add the scene's test", S2))
                continue
            if sid not in on_bar:
                f.append(("scenes.json " + sid, "decides no bar", "put it in its bar's decides", S2))
            for leaf in reqs:
                if leaf in bids and sid not in _aslist(bids[leaf].get("decides")):
                    f.append(("bar " + leaf, "scene %s is required for it but does not decide it" % sid,
                              "add it to the bar's decides", S2))
    check("scenes_wired", "every acceptance scene is a test that decides the bars it is required for", f,
          "%d scenes" % len((scenes or {}).get("scenes") or []), notes=notes)

    # items_real
    f, verdict = [], None
    named = [("test " + tid, x.get("item")) for tid, x in sorted(T.items()) if isinstance(x.get("item"), str)]
    named += [("scenes.json " + str(sc.get("id")), sc.get("entry_point_item")) for sc in (scenes or {}).get("scenes") or []
              if isinstance(sc, dict) and isinstance(sc.get("entry_point_item"), str)]
    if ledger is None:
        verdict = "unmeasured"
        f.append(("infrastructure/state/ledger/events", "no ledger file could be read", "run where the ledger is", S2))
    else:
        f = [(who, "item %s is not in the ledger" % it, "name a real item, or file it", S2)
             for who, it in named if it not in ledger]
    check("items_real", "every item a test or scene names is in the ledger", f, "%d items named" % len(named),
          verdict=verdict)

    # pins_current
    f, notes = [], None
    bars_md = os.path.join(root, ver, "bars.md")
    pins = []
    if os.path.exists(bars_md):
        with open(bars_md, encoding="utf-8", errors="replace") as fh:
            pins = re.findall(r"\|\s*`(%s/[\w./-]+)`\s*\|\s*`([0-9a-f]{40})`" % re.escape(con), fh.read())
        present = [path for path, _ in pins if os.path.exists(os.path.join(root, path))]
        hashed = subprocess.run(["git", "hash-object", "--"] + [os.path.join(root, x) for x in present],
                                capture_output=True, text=True, timeout=time_budget.CALL_S).stdout.split() \
            if present else []     # one git call hashes every pin, in argument order
        blobs = dict(zip(present, hashed))
        for path, blob in pins:
            now = blobs.get(path, "absent") if path in present else "absent"
            if now != blob:
                f.append((path, "blob %s, pinned %s" % (now[:12], blob[:12]), "re-pin it in bars.md (an amendment "
                          "under the re-pin rule) or restore the pinned bytes", S1))
    else:
        notes = "no version/bars.md: skipped"
    check("pins_current", "each locked file still hashes to its pin in bars.md", f, "%d pins read" % len(pins),
          notes=notes)

    # record_evidence
    f, n, notes = [], 0, None
    if not isinstance(record, dict):
        notes = "no record.json: skipped"
    for inv in (record or {}).get("inventory") or []:
        for ev in _aslist((inv or {}).get("impl_evidence")):
            n += 1
            if ev.startswith("ITEM:"):
                if ledger is not None and ev[5:] not in ledger:
                    f.append(("record.json " + str(inv.get("id")), "%s is not in the ledger" % ev, "name a real item", S1))
                continue
            path, _, ln = ev.partition(":")
            if not real(root, path):
                f.append(("record.json " + str(inv.get("id")), "%s is not real" % path, "correct the evidence path", S1))
    check("record_evidence", "every record.json impl_evidence path and item is real", f, "%d evidence entries" % n,
          notes=notes)

    # bar_sources_real (a bar's `source` is read by every look's room, judge_beside._bar_words; a value that names no
    # file stopped DirectSun's blind look three times on 2026-12-10, each launched look spending an automatic try)
    f, n, notes = [], 0, None
    if table_absent:
        notes = "no test_table.json: skipped"
    for b in B:
        for src in (x.strip() for x in str(b.get("source") or "").split("+") if x.strip()):
            src = src + ".json" if src in ("record", "tree") else src     # the two bare names the look reader accepts
            if src.startswith("OWNER:") or not src.endswith(".json"):
                continue                                                    # a provenance label, not a file
            n += 1
            if not real(root, con + "/" + src):
                f.append(("bar %s" % b.get("id"), "source %r names no file (%s/%s)" % (src, con, src),
                          "in %s/test_table.json set the bar's `source` to a .json that exists under %s/, or remove it"
                          % (ver, con), S2))
    check("bar_sources_real", "every bar source names a file of the concept folder", f, "%d bar sources" % n, notes=notes)

    # offline_green
    f, verdict = [], None
    built = [(tid, x) for tid, x in sorted(T.items()) if x.get("kind") == "offline" and not x.get("new")]
    if not run_tests:
        if built:
            verdict = "unmeasured"
            f.append(("%d built offline tests" % len(built), "not run (--no-run)", "run the preflight with its tests", S2))
    else:
        for tid, x in built:
            cmd = str(x.get("command") or ("python3 " + x["file"] if str(x.get("file", "")).endswith(".py") else ""))
            if not cmd.startswith("python3 "):
                f.append(("test " + tid, "command %r is not a python3 command" % cmd, "give the row a python3 command", S2))
                continue
            if cmd not in runs:
                runs[cmd] = runner(root, cmd)
            r = runs[cmd]
            if r["result"] == "UNMEASURED":
                f.append(("test " + tid, "UNMEASURED: %s" % r["last"], "run it where it can run", S2))
            elif r["result"] != "PASS":
                f.append(("test " + tid, "red today (rc %s): %s" % (r["rc"], r["last"]), "make it green", S3))
    check("offline_green", "every built offline test passes today", f, "%d built offline tests, %d commands run" % (
        len(built), len(runs)), verdict=verdict)

    exit_ok = all(r["route"] == S3 for r in refusals)
    return {"mod": mod, "version": version, "program": PROGRAM, "page": "design/specs/2026-12-05-preflight-one-program/"
            "boundary.md", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "verdict": "refuse" if refusals or any(c["verdict"] == "unmeasured" for c in checks) else "pass",
            "exit_passes": exit_ok, "routes": sorted({r["route"] for r in refusals}),
            "refusals": refusals, "checks": checks, "runs": runs}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("mod")
    r.add_argument("--write", action="store_true")
    r.add_argument("--no-run", action="store_true")
    r.add_argument("--root", default=REPO)
    a = ap.parse_args(argv)
    try:
        pf = preflight(a.root, a.mod, run_tests=not a.no_run)
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s (nothing written)" % e)
        return 2
    for x in pf["refusals"]:
        print("REFUSED %s | %s | %s | %s" % (x["route"], x["check"], x["line"], x["evidence"]))
    print("%s %s: verdict %s, %d refusals (routes %s); the Stage 2 exit %s" % (
        pf["mod"], pf["version"], pf["verdict"], len(pf["refusals"]), ", ".join(pf["routes"]) or "none",
        "passes" if pf["exit_passes"] else "refuses"))
    if a.write:
        p = os.path.join(a.root, "design/concepts/%s/version/preflight.json" % a.mod)
        with open(p, "w", encoding="utf-8") as f:
            f.write(json.dumps(pf, indent=1) + "\n")
        print("wrote %s" % os.path.relpath(p, a.root))
    return 0 if pf["exit_passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
