#!/usr/bin/env python3
"""selftest_maturation_now.py: the seven acceptance points of RIMMANDRAKE_BUILD_MATURATION_PAGE_NO_TOKENS_SPENT.

    python3 src/RimMandrake/Utils/selftest_maturation_now.py

1 no model, no network: the page builds with every model variable unset and every socket connect refused
2 every mod with a version/VERSION.json is on the page, its version and Designer step equal to the files
3 the intake count equals owner_queue.py's first-touch count
4 a field the files do not hold prints UNMEASURED, never a guess or a zero
5 in a temp copy, a planted stage change and a planted new mod folder are absent before and shown after
6 two runs on an unchanged tree differ only in the measurement line
7 when stage.json and VERSION.json disagree about a mod, the page says so
Round 2 (the owner, 2026-11-14 ~12:25 PM PST: yellow arrows where the Conductor intervened, cycling, what needs a reaction,
phone images):
8 every "CONDUCTOR INTERVENED" journal line is parsed and marked; a malformed one is a page defect, not a need
9 runs are placed on stages and counted: a stage run twice reads CYCLED x2 with a derived relaunch arrow
10 the reaction lists hold only real things (open question, answered one dropped, hold and release, long run, failed run)
11 what cannot be measured reads UNMEASURED (no run records, no tokens, no dollars, no stage.json), never 0 or blank
12 the phone images: an overview and one per mod, 1080 px wide, portrait
13 a folder with a stage record but no VERSION.json is on the map
14 a run's dollars are the measured cost_usd of its run record (RIMMANDRAKE_KEEP_RUN_RESULT_WHOLE_FINISH_WRITES_OVER)
15 the slots line names the pipeline's launches apart from the Conductor's (RIMMANDRAKE_SHOW_SLOTS_CONDUCTOR_APART_FROM_MODS)

Points 4, 5 and 7 run on a temp copy of design/concepts and the held-statement folder (--no-live: the ledger is not read).
Point 6 runs on the live tree twice with a pinned clock and a shared Dispatch reading/ticks snapshot; a ledger shard
that moved between the runs earns one retry. Its fixture regression advances the source reading by 60 seconds.
"""

import datetime as dt
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch
from contextlib import contextmanager

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rimflow"))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PROG = os.environ.get("MATURATION_NOW_UNDER_TEST") or os.path.join(HERE, "maturation_now.py")   # a mutant, to watch red
FAILS = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  -- " + detail) if (detail and not ok) else ""))
    if not ok:
        FAILS.append(name)


@contextmanager
def selftest_state():
    """All selftest writes, including child processes, belong to disposable state."""
    with tempfile.TemporaryDirectory(prefix="maturation_now_state_") as state:
        with patch.dict(os.environ, {"RM_OWNER_VIEW_DIR": os.path.join(state, "owner_view"),
                                     "RM_DISPATCHER_STATE": state}):
            yield


def t_selftest_writes_use_disposable_state():
    import owner_queue
    import maturation_read_cache
    with tempfile.TemporaryDirectory() as inherited:
        view = os.path.join(inherited, "view")
        os.makedirs(view)
        owner_path = os.path.join(view, "view.json")
        manifest = os.path.join(inherited, "maturation-phone-render-v1.json")
        for path in (owner_path, manifest):
            with open(path, "w") as f:
                f.write("sentinel")
        env = {"RM_OWNER_VIEW_DIR": view, "RM_DISPATCHER_STATE": inherited}
        with patch.dict(os.environ, env), selftest_state():
            owner_queue.write_view([], [], {}, 1)
            maturation_read_cache.save(os.path.join(maturation_read_cache.state_dir(),
                                                   "maturation-phone-render-v1.json"), {"fixture": []})
            child = subprocess.run([sys.executable, "-c", "import os; print(os.environ['RM_OWNER_VIEW_DIR'])"],
                                   capture_output=True, text=True, check=True)
            check("scan selftest children use disposable owner state", child.stdout.strip() != view)
        check("scan selftest leaves inherited shared files unchanged",
              all(open(path).read() == "sentinel" for path in (owner_path, manifest)))


def run(args, env=None, timeout=120):
    p = subprocess.run([sys.executable, PROG] + args, capture_output=True, text=True, env=env, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def data_of(root, live=False):
    rc, out, err = run(["--root", root, "--json"] + ([] if live else ["--no-live"]))
    if rc != 0:
        raise RuntimeError("maturation_now.py --json exit %d: %s" % (rc, err[-600:]))
    return json.loads(out)


def page_of(root, live=False, env=None):
    # the summary page, then MATURATION_DETAIL (the cards and the whole lists)
    rc, out, err = run(["--root", root, "--print", "--print-detail"] + ([] if live else ["--no-live"]), env=env)
    if rc != 0:
        raise RuntimeError("maturation_now.py --print exit %d: %s" % (rc, err[-600:]))
    return out


def temp_tree():
    t = tempfile.mkdtemp(prefix="maturation_now_st_")
    shutil.copytree(os.path.join(REPO, "design", "concepts"), os.path.join(t, "design", "concepts"))
    shutil.copytree(os.path.join(REPO, "design", "RimMandrake", "validation_holding"),
                    os.path.join(t, "design", "RimMandrake", "validation_holding"))
    return t


def mod_of(d, name):
    return next((m for m in d["mods"] if m["name"] == name), None)


def p1_no_model_no_network():
    shim = tempfile.mkdtemp(prefix="maturation_now_net_")
    log = os.path.join(shim, "connects.log")
    with open(os.path.join(shim, "sitecustomize.py"), "w") as f:
        f.write("import socket\n"
                "def _refuse(self, *a, **k):\n"
                "    open(%r, 'a').write(repr(a) + '\\n')\n"
                "    raise OSError('network refused by selftest_maturation_now')\n"
                "socket.socket.connect = _refuse\n"
                "socket.socket.connect_ex = _refuse\n"
                "socket.create_connection = lambda *a, **k: _refuse(None, *a)\n" % log)
    env = {k: v for k, v in os.environ.items()
           if not re.match(r"(ANTHROPIC|CLAUDE|OPENAI|CODEX|GEMINI|AWS_BEDROCK)", k)}
    env["PYTHONPATH"] = shim + os.pathsep + env.get("PYTHONPATH", "")
    rc, out, err = run(["--print"], env=env)
    check("1 builds with model variables unset and sockets refused", rc == 0 and "# Maturation now" in out, err[-400:])
    check("1 no socket connect was attempted", not os.path.exists(log),
          open(log).read()[:300] if os.path.exists(log) else "")
    src = open(PROG, encoding="utf-8").read()
    bad = [w for w in ("import urllib", "import http", "import requests", "import socket", "import anthropic",
                       "claude -p", "\"claude\"", "'claude'") if w in src]
    check("1 the source imports no network client and calls no model", not bad, ", ".join(bad))
    shutil.rmtree(shim, ignore_errors=True)


def p2_every_versioned_mod(d, page):
    files = sorted(glob.glob(os.path.join(REPO, "design", "concepts", "*", "version", "VERSION.json")))
    check("2 the tree has VERSION files to test against", len(files) >= 1, "none found")
    for f in files:
        folder = os.path.basename(os.path.dirname(os.path.dirname(f)))
        if folder.startswith("_"):
            continue
        v = json.load(open(f))
        m = mod_of(d, folder)
        check("2 %s is on the page" % folder, m is not None and m["label"] in page)
        if m is None:
            continue
        check("2 %s version equals the file (%s)" % (folder, v.get("version")), m["version"] == v.get("version"),
              "page %r" % m["version"])
        sj = os.path.join(os.path.dirname(os.path.dirname(f)), "stage.json")
        want = json.load(open(sj)).get("stage") if os.path.exists(sj) else "UNMEASURED"
        check("2 %s Designer step equals stage.json (%s)" % (folder, want), m["designer_step"] == want,
              "page %r" % m["designer_step"])
        card = card_of(page, m["label"])
        check("2 %s card prints version and Designer step" % folder,
              str(v.get("version")) in card and ("step %s" % want if want != "UNMEASURED" else "UNMEASURED") in card)


def card_of(page, label):
    """The one line of the page that holds this mod's card."""
    want = 'data-mod="%s"' % html.escape(str(label), quote=True)
    for line in page.splitlines():
        if want in line:
            return line
    return ""


def p3_intake(d):
    p = subprocess.run([sys.executable, os.path.join(HERE, "owner_queue.py")], capture_output=True, text=True, timeout=120)
    m = re.search(r"^(\d+) first touches open", p.stdout, re.M)
    check("3 owner_queue.py printed its first-touch count", m is not None, p.stdout[-300:] + p.stderr[-300:])
    if m:
        check("3 the intake count equals owner_queue's (%s)" % m.group(1), d["intake"]["count"] == int(m.group(1)),
              "page %r" % d["intake"]["count"])


def p4_unmeasured():
    t = temp_tree()
    try:
        os.makedirs(os.path.join(t, "design", "concepts", "BareMod", "version"))
        json.dump({"mod": "BareMod", "version": "0.0.1"},
                  open(os.path.join(t, "design", "concepts", "BareMod", "version", "VERSION.json"), "w"))
        d = data_of(t)
        m = mod_of(d, "BareMod")
        check("4 a mod with a bare VERSION file is on the page", m is not None)
        if m is None:
            return
        for k in ("state", "designer_step", "bars_total", "bars_met", "judge_rounds", "tokens", "waits_on", "next",
                  "last_move", "held_statements"):
            check("4 BareMod %s prints UNMEASURED" % k, str(m.get(k)).startswith("UNMEASURED"), "got %r" % (m.get(k),))
        card = card_of(page_of(t), m["label"])
        check("4 BareMod card says UNMEASURED and shows no zero",
              card.count("UNMEASURED") >= 8 and not re.search(r">\s*0\s*<|\b0 bars|\b0 tokens|\b0 rounds", card),
              card[:300])
        d2 = data_of(t)       # --no-live: the ledger is not read, so its fields must not read as zero
        check("4 intake count unread prints UNMEASURED, not 0", d2["intake"]["count"] == "UNMEASURED",
              "got %r" % d2["intake"]["count"])
    finally:
        shutil.rmtree(t, ignore_errors=True)


def p5_planted_changes():
    t = temp_tree()
    try:
        rp = os.path.join(t, "design", "concepts", "ExplosiveKnockback", "version", "stage_record.json")
        rec = {"stage": "offline_build"}
        with open(rp, "w", encoding="utf-8") as f:
            json.dump(rec, f)
        before, pb = data_of(t), page_of(t)
        ek = mod_of(before, "ExplosiveKnockback")
        check("5 EK is on the temp page", ek is not None)
        check("5 red before: no PlantedMod on the page", mod_of(before, "PlantedMod") is None and "Planted Mod" not in pb)
        check("5 red before: EK is at Stage 3", ek is not None and ek["column"] == "3")
        j = os.path.join(t, "design", "concepts", "ExplosiveKnockback", "journal.md")
        txt = open(j).read() if os.path.exists(j) else "# journal\n\n## The mod as it stands\n\n- **Stage now:** x\n"
        txt2 = re.sub(r"(\*\*Stage now:\*\*).*", r"\1 Stage 7, the walk brief (planted by the selftest).", txt, count=1)
        check("5 the planted stage line took", txt2 != txt)
        open(j, "w").write(txt2)
        # RIMMANDRAKE_WRITE_STAGE_MOVES_ATOMICALLY: the stage record is the stage; a journal line alone does not move it
        mid = mod_of(data_of(t), "ExplosiveKnockback")
        check("5 a planted journal line alone does not move a mod with a stage record",
              mid is not None and mid["column"] == "3" and "stage record" in mid.get("stage_from", ""),
              "column %r from %r" % ((mid or {}).get("column"), (mid or {}).get("stage_from")))
        rec["stage"] = "pre_human"
        with open(rp, "w", encoding="utf-8") as f:
            json.dump(rec, f)
        os.makedirs(os.path.join(t, "design", "concepts", "PlantedMod", "version"))
        json.dump({"mod": "PlantedMod", "version": "0.3.0", "state": "locked"},
                  open(os.path.join(t, "design", "concepts", "PlantedMod", "version", "VERSION.json"), "w"))
        after, pa = data_of(t), page_of(t)
        ek2, pm = mod_of(after, "ExplosiveKnockback"), mod_of(after, "PlantedMod")
        check("5 green after: EK moved to Stage 7", ek2 is not None and ek2["column"] == "7",
              "column %r" % (ek2 or {}).get("column"))
        check("5 green after: EK's card says Stage 7", "Stage 7" in card_of(pa, "Explosive Knockback"))
        check("5 green after: PlantedMod is on the page at 0.3.0", pm is not None and pm["version"] == "0.3.0"
              and "Planted Mod" in pa and "0.3.0" in card_of(pa, "Planted Mod"))
    finally:
        shutil.rmtree(t, ignore_errors=True)


def p5_source_already_at_stage_7():
    """The planted transition must still start earlier when the source has already reached Stage 7."""
    tree = temp_tree()
    try:
        record = os.path.join(tree, "design", "concepts", "ExplosiveKnockback", "version", "stage_record.json")
        with open(record, "w", encoding="utf-8") as f:
            json.dump({"stage": "pre_human"}, f)
        with patch(__name__ + ".temp_tree", return_value=tree), patch(__name__ + ".check") as verdict:
            p5_planted_changes()
        failed = [call.args[0] for call in verdict.call_args_list if not call.args[1]]
        check("5 the transition fixture works when the source is already at Stage 7", not failed, repr(failed))
    finally:
        shutil.rmtree(tree, ignore_errors=True)


def p5_stage_words():
    sys.path.insert(0, HERE)
    import maturation_now as MN
    for text, want in (("Stage 1 being finished by hand (pilot row 2), 2026-11-14", ("1", False)),
                       ("Stage 1 finished by hand 2026-11-14 11:27 PST (pilot row 2); Stage 2 next", ("2", True)),
                       ("door of Stage 2; the pilot", ("2", True)),
                       ("Stage 2 (preflight) run by hand 2026-11-14 11:31 PST: refuse, 26 refusals", ("2", False)),
                       ("Stages 4 and 5, cycle 2", ("4+5", False)), ("Stage 5, tests first", ("4+5", False)),
                       ("waiting at intake", ("intake", False)), ("version passed 2026-12-01", ("passed", False)),
                       ("being argued", (None, False))):
        got = MN.stage_from_text(text)
        check("5 stage words %r -> %s" % (text[:40], want), got == want, "got %r" % (got,))


def p6_two_runs():
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
    import maturation_dispatch as MD

    def stamp():
        fs = glob.glob(os.path.join(REPO, "infrastructure", "state", "ledger", "events", "*.jsonl"))
        return sorted((f, os.path.getmtime(f)) for f in fs)
    with tempfile.TemporaryDirectory(prefix="mn_two_runs_") as snapshot:
        # Pin the reading as well as the page clock: Dispatch can write a new at_pac every minute.
        for name in ("reading.json", "ticks.jsonl"):
            try:
                shutil.copyfile(os.path.join(MD.sdir(), name), os.path.join(snapshot, name))
            except FileNotFoundError:
                pass
        import maturation_nonmod as MNM     # SteveDesktop's reading is rewritten each minute: pin it too
        try:
            shutil.copyfile(MNM.STEVE_READING, os.path.join(snapshot, "running_steve.json"))
        except OSError:
            pass
        import waiting_starts as WS         # its reasons hold the machine's load, rewritten each minute: pin it too
        try:
            shutil.copyfile(WS.state_path(), os.path.join(snapshot, "waiting_starts.json"))
        except OSError:
            pass
        import red_dispatch as RD           # its reading is written every ten minutes: pin it too
        os.makedirs(os.path.join(snapshot, "red"))
        for name in ("reading.json", "state.json"):
            try:
                shutil.copyfile(os.path.join(RD.sdir(), name), os.path.join(snapshot, "red", name))
            except OSError:
                pass
        # the door time line reads the door's timing log and the tip check's reading, which other publishes rewrite: pin both
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
        import test_budget as TB
        pin_root = os.path.join(snapshot, "rm")
        os.makedirs(os.path.join(pin_root, "tip-check"))
        for src, dst in ((os.path.join(TB.rm_root(), TB.TIP_READING_REL), os.path.join(pin_root, TB.TIP_READING_REL)),
                         (TB.door_log_path(REPO) or "", os.path.join(snapshot, "publish_door.jsonl"))):
            try:
                shutil.copyfile(src, dst)
            except OSError:
                pass        # absent stays absent: the line then says COULD NOT LOOK, the same in both runs
        # one seeded control store for both runs: a run that seeds its own stamps his holds' "since" at the real clock,
        # and two runs that straddle a minute then differ on the hold lines (seen 2026-12-04, 11:34 vs 11:35 PM PST)
        import control as CTL
        ctl_db = CTL.init(os.path.join(snapshot, "control.db"), seed_owner_holds=True)
        env = dict(os.environ, MATURATION_NOW_CLOCK=str(__import__("time").time()), RM_CONTROL_DB=ctl_db,
                   PUBLISH_RM_ROOT=pin_root, PUBLISH_TIMING_LOG=os.path.join(snapshot, "publish_door.jsonl"),
                   RM_MATURATION_DISPATCH_DIR=snapshot,   # "so far" minutes cannot tick
                   MATURATION_STEVE_READING=os.path.join(snapshot, "running_steve.json"),
                   RM_RED_DISPATCH_DIR=os.path.join(snapshot, "red"),
                   RM_WAITING_STARTS_STATE=os.path.join(snapshot, "waiting_starts.json"))
        for attempt in (1, 2):
            s0 = stamp()
            a, b = page_of(REPO, live=True, env=env), page_of(REPO, live=True, env=env)
            moved = stamp() != s0
            diff = [(x, y) for x, y in zip(a.splitlines(), b.splitlines()) if x != y]
            same_len = len(a.splitlines()) == len(b.splitlines())
            only_time = same_len and all(x.startswith("**Measured") and y.startswith("**Measured") for x, y in diff)
            if only_time or not moved or attempt == 2:
                check("6 two runs differ only in the measurement line", only_time,
                      "%d lines differ; first: %r" % (len(diff), diff[0] if diff else ("line count", same_len)))
                return


def p6_dispatch_clock():
    """RIMMANDRAKE_PIN_MATURATION_NOW_CLOCK_MINUTE_FLAKES: advance the source reading by a minute between runs."""
    M = MN()
    now = dt.datetime(2026, 11, 17, 14, 50, tzinfo=dt.timezone.utc).timestamp()
    M.live_facts = lambda mods, **kwargs: {"intake": 0, "questions": [], "records": [], "notes": [], "errors": []}
    M.convergence = lambda root, errors: None
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
    with tempfile.TemporaryDirectory(prefix="mn_clock_") as root:
        source = os.path.join(root, "dispatch")
        os.makedirs(source)
        reading = os.path.join(source, "reading.json")
        with open(os.path.join(source, "ticks.jsonl"), "w") as f:
            f.write(json.dumps({"at": now, "launched": []}) + "\n")

        def plant(kind, at):
            rd = {"at": at, "at_pac": M.pac(dt.datetime.fromtimestamp(at, dt.timezone.utc)),
                  "needs_conductor": ["Fixture mod needs its next step"], "mods": {}}
            if kind == "missing reading":
                if os.path.exists(reading):
                    os.remove(reading)
                return
            if kind == "missing timestamp":
                rd.pop("at_pac")
            if kind == "empty timestamp":
                rd["at_pac"] = ""
            if kind == "invalid timestamp":
                rd["at_pac"] = "invalid timestamp"
            with open(reading, "w") as f:
                f.write({"empty reading": "", "invalid reading": "{"}.get(kind, json.dumps(rd)))

        for kind in ("minute boundary", "missing reading", "empty reading", "invalid reading",
                     "missing timestamp", "empty timestamp", "invalid timestamp", "changed page content"):
            plant(kind, now)
            pages, source_times = [], []

            def render(root, live=False, env=None):
                at = now + 60 * len(pages)
                source_times.append(at)
                plant(kind, at)
                with patch.dict(os.environ, env, clear=True):
                    d = M.gather(root, live=live)
                    at_ = dt.datetime.fromtimestamp(d["now"], dt.timezone.utc)
                    pair = tuple(x + y for x, y in zip(M.build(d, at_), M.build_detail(d, at_)))
                pages.append(pair)
                return pair[0] + ("\nchanged content" if kind == "changed page content" and len(pages) == 2 else "")

            try:
                with patch.dict(os.environ, {"RM_MATURATION_DISPATCH_DIR": source}), \
                        patch(__name__ + ".REPO", root), patch(__name__ + ".page_of", render), \
                        patch(__name__ + ".check") as verdict, patch("time.time", return_value=now), \
                        patch.object(M.MR, "read_all", return_value={}), \
                        patch.object(M.MR, "section", return_value=M.MR.off_section("fixture")):
                    p6_two_runs()
                passed = verdict.call_count == 1 and verdict.call_args.args[1]
                check("6 %s: comparison with source readings 60 s apart" % kind,
                      source_times == [now, now + 60] and passed == (kind != "changed page content"),
                      repr(verdict.call_args))
                if kind == "minute boundary":
                    notice = "Dispatch step, %s: Fixture mod needs its next step" % M.pac(
                        dt.datetime.fromtimestamp(now, dt.timezone.utc))
                    check("6 the Dispatch timestamp stays on both Markdown and HTML pages",
                          len(pages) == 2 and all(notice in page for pair in pages for page in pair))
            except Exception as e:
                check("6 %s renders without crashing" % kind, False, repr(e))


def p7_disagreement():
    t = temp_tree()
    try:
        c = os.path.join(t, "design", "concepts", "GimmeSomeSlack")
        sj, vj = os.path.join(c, "stage.json"), os.path.join(c, "version", "VERSION.json")
        s, v = json.load(open(sj)), json.load(open(vj))
        s["stage"], s["status"] = 5, "locked"
        # The fixture itself supplies the re-pin history below. Live re-pins
        # would turn the preceding disagreement into a valid re-exam.
        s["history"] = []
        v["state"] = "locked"
        json.dump(s, open(sj, "w")), json.dump(v, open(vj, "w"))
        m = mod_of(data_of(t), "GimmeSomeSlack")
        check("7 agreeing files: no disagreement on GSS", m is not None and not m["disagree"],
              "got %r" % (m or {}).get("disagree"))
        s["status"] = "blocked"
        json.dump(s, open(sj, "w"))
        d, page = data_of(t), page_of(t)
        m = mod_of(d, "GimmeSomeSlack")
        check("7 locked version, blocked stage.json: the page says they disagree",
              m is not None and m["disagree"] and "disagree" in card_of(page, "Gimme Some Slack").lower())
        # RIMMANDRAKE_READ_LOCKED_CHANGE_AS_REEXAM_NOT_DISAGREEMENT: his card changed the locked version, the re-pin
        # voided stage 4's exam, the Designer retakes it. Both files are right (Pyrelands, 2026-11-15).
        s["stage"], s["status"] = 4, "ready"
        s.setdefault("history", []).append({"at": "2026-11-15T21:06:06Z", "what": "locked_change", "why": "his card"})
        json.dump(s, open(sj, "w"))
        m = mod_of(data_of(t), "GimmeSomeSlack")
        check("7 a locked change back in the Designer is not a disagreement", m is not None and not m["disagree"],
              "got %r" % (m or {}).get("disagree"))
        s["history"].append({"at": "2026-11-15T22:00:00Z", "what": "lock", "why": "the Designer locked it again"})
        json.dump(s, open(sj, "w"))
        m = mod_of(data_of(t), "GimmeSomeSlack")
        check("7 a Designer lock after the locked change, then not locked: they disagree again",
              m is not None and m["disagree"], "got %r" % (m or {}).get("disagree"))
        s["history"] = [h for h in s["history"] if h.get("what") not in ("locked_change", "lock")]
        s["status"], v["version"] = "locked", "0.2.0"
        json.dump(s, open(sj, "w")), json.dump(v, open(vj, "w"))
        tt = os.path.join(c, "version", "test_table.json")
        json.dump({"mod": "GimmeSomeSlack", "version": "0.1.0", "bars": []}, open(tt, "w"))
        m = mod_of(data_of(t), "GimmeSomeSlack")
        check("7 a version mismatch between VERSION.json and the test table is named",
              m is not None and any("0.2.0" in x and "0.1.0" in x for x in m["disagree"]), "got %r" % (m or {}).get("disagree"))
    finally:
        shutil.rmtree(t, ignore_errors=True)


def MN():
    import importlib.util
    spec = importlib.util.spec_from_file_location("maturation_now_under_test", PROG)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GOOD_IV = "- CONDUCTOR INTERVENED (stage 3, 2026-11-14 12:15 PST, kind hold): Stage 3 held for a planted reason. Source: test."
BAD_IV = "- CONDUCTOR INTERVENED stage three: no parenthesis, no colon form"


def p8_interventions(d, page):
    M = MN()
    g, b = M.parse_interventions(GOOD_IV + "\n" + BAD_IV + "\nplain line\n", "journal")
    check("8 a well-formed line parses: stage 3, kind hold, 12:15 PM PST",
          len(g) == 1 and g[0]["stage"] == "3" and g[0]["kind"] == "hold" and g[0]["when"].startswith("12:15 PM"),
          "got %r" % g)
    check("8 a malformed line is kept as unparsed, not dropped", len(b) == 1 and "stage three" in b[0]["line"], "got %r" % b)
    g2, _ = M.parse_interventions("- CONDUCTOR INTERVENED (stage 5, kind re-pin): x", "j")
    check("8 stage 5 is the 4+5 box; a line without a time reads UNMEASURED",
          g2 and g2[0]["stage"] == "4+5" and g2[0]["when"] == "UNMEASURED", "got %r" % g2)
    g3, b3 = M.parse_interventions("- CONDUCTOR INTERVENED (stage 3, 2026-11-14 13:50 PST, kind bar-added): x", "j")
    check("8 kind bar-added (spec 5 item 5) parses and is not left unparsed",
          g3 and g3[0]["kind"] == "bar-added" and not b3, "got %r / %r" % (g3, b3))
    # the live tree: every journal line is on the page (count measured by grep here, not by the generator)
    want = {}
    for f in glob.glob(os.path.join(REPO, "design", "concepts", "*", "journal.md")):
        n = sum(1 for ln in open(f, encoding="utf-8")       # a line that starts with it (needs-conductor page)
                if re.sub(r"^\W*", "", ln.strip()).upper().startswith("CONDUCTOR INTERVENED"))
        if n:
            want[os.path.basename(os.path.dirname(f))] = n
    check("8 the live journals hold intervention lines to test against", sum(want.values()) >= 1, "none")
    for folder, n in sorted(want.items()):
        m = mod_of(d, folder)
        got = len([i for i in (m or {}).get("ivs", []) + (m or {}).get("iv_bad", []) if i.get("source") == "journal"])
        check("8 %s: %d journal intervention lines, %d on the page" % (folder, n, got), got == n)
        card = card_of(page, (m or {}).get("label", "?"))
        check("8 %s card shows a yellow arrow line per intervention" % folder,
              card.count("<b>➤</b>") >= n, "arrows %d" % card.count("<b>➤</b>"))
    check("8 the picture draws yellow arrows", page.count('fill="%s" stroke' % M.YELLOW) >= len(want))
    t = temp_tree()
    try:
        j = os.path.join(t, "design", "concepts", "FlowWorks", "journal.md")
        open(j, "a").write("\n" + BAD_IV + "\n")
        d2 = data_of(t)
        check("8 a malformed journal line is a page defect (Could not read), never under Needs Conductor",
              any("cannot read" in x and "stage three" in x for x in d2["errors"])
              and not any("stage three" in x for x in d2["needs"]["conductor"]), "%r" % d2["errors"][-3:])
    finally:
        shutil.rmtree(t, ignore_errors=True)


def fake_recs(now, item="RIMMANDRAKE_ADVANCE_FOOMOD_OFFLINE"):
    return [{"unit": "u1", "item": item, "model": "opus", "at": now - 7200, "ended": now - 6000, "status": "finished",
             "result": "success (exited 0)", "tokens": 1000, "budget_usd": 15, "out": "/nonexistent"},
            {"unit": "u2", "item": item, "model": "opus", "at": now - 5000, "ended": now - 4000, "status": "finished",
             "result": "timeout (killed KILL)", "tokens": None, "budget_usd": 15, "out": "/nonexistent"},
            {"unit": "u3", "item": item, "model": "opus", "at": now - 3700, "status": "running", "live_state": "running",
             "budget_usd": 15, "out": "/nonexistent"}]


def fake_journal(now):
    import datetime as dt
    from zoneinfo import ZoneInfo

    def h(ts, what):
        return "### %s, %s" % (dt.datetime.fromtimestamp(ts, ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d %I:%M %p PST"), what)
    return "\n".join([h(now - 7100, "row 2 done: Stage 1 finished"), h(now - 4900, "Stage 1 again, a second pass"),
                      h(now - 3600, "Stage 3 begins")])


def p9_page_polish():
    """The page's small readings: a host work switch that cannot load is a line, not a crash of the page; his list that
    could not be read counts UNMEASURED (the panel and the phone read one his_blind)."""
    from unittest.mock import patch
    M = MN()
    with patch("importlib.util.spec_from_file_location", side_effect=SyntaxError("planted")):
        try:
            line = M.switch_line()
        except Exception as e:      # noqa: BLE001
            line = "raised %s" % type(e).__name__
    check("9 a host work switch that cannot load is one COULD NOT BE READ line",
          line.startswith("Machines: the host work switch COULD NOT BE READ (SyntaxError"), line)
    blind = {"view": None, "needs": {"mandrake": []}, "errors": ["ledger: unreadable"]}
    seen = {"view": None, "needs": {"mandrake": []}, "errors": []}
    check("9 his list unread is blind, an empty list read is not", M.his_blind(blind) and not M.his_blind(seen))


def p9_cycles():
    M = MN()
    now = 1_800_000_000.0
    j = M.parse_journal(fake_journal(now))
    recs = [dict(x, env={"RM_CONTROL_STAGE": st}) for x, st in zip(fake_recs(now), ("designer", "designer", "offline_build"))]
    runs = M.runs_for_mods(["FooMod", "BarMod"], recs, [], {"FooMod": j}, now, spend=lambda r: ("UNMEASURED", None, "UNMEASURED"))
    r = runs["FooMod"]
    check("9 three runs of a FOOMOD item are FooMod's, none BarMod's", len(r) == 3 and not runs["BarMod"], "%r" % runs)
    check("9 runs placed by the stage their launch recorded", [x["stages"] for x in r] == [["1"], ["1"], ["3"]],
          "%r" % [x["stages"] for x in r])
    m = {"column": "3", "label": "Foo Mod", "runs": r, "disagree": [], "his": [], "jquestions": []}
    box = M.stage_boxes(m, r, [], "3")
    check("9 Stage 1 ran twice: cycled 2 with one derived relaunch", box["1"]["cycled"] == 2 and
          sum(1 for i in box["1"]["ivs"] if i.get("derived")) == 1, "%r" % box.get("1"))
    m["boxes"] = box
    lines = [t for _, t in M.box_lines(m, "1", box["1"])]
    check("9 the box says CYCLED with the count", any("CYCLED: 2 helper launches" in x for x in lines), "%r" % lines)
    # a-killed-run-is-no-cycle-on-the-page: a run that died of a cause outside the work is in the box and no cycle
    dead = [dict(recs[0], unit="u-k%d" % k, result="killed: signal (exited 143)", status="finished") for k in range(3)]
    rk = M.runs_for_mods(["FooMod"], dead + [dict(recs[1])], [], {"FooMod": j}, now,
                         spend=lambda x: ("UNMEASURED", None, "UNMEASURED"))["FooMod"]
    mk = {"column": "1", "label": "Foo Mod", "name": "FooMod", "runs": rk, "disagree": [], "his": [], "jquestions": [],
          "ivs": []}
    mk["boxes"] = M.stage_boxes(mk, rk, [], "1")
    said = M.conductor_needs([mk], {}, now)["conductor"]
    check("9 a-killed-run-is-no-cycle-on-the-page: three killed runs and one real one raise no line",
          mk["boxes"]["1"]["cycled"] == 4 and not any("helper launch" in x for x in said), "%r" % said)
    check("9 the live run is in Stage 3's box", box["3"]["cycled"] == 1 and box["3"]["runs"][0]["live"])
    check("9 item names: GSS initials, KNOCKBACK word, a tie names none",
          M.item_mod("RIMMANDRAKE_PROVE_GSS_SWITCHBOARD", ["GimmeSomeSlack", "FlowWorks"]) == "GimmeSomeSlack"
          and M.item_mod("RIMMANDRAKE_DESIGN_KNOCKBACK_FIRST_TOUCH", ["ExplosiveKnockback"]) == "ExplosiveKnockback"
          and M.item_mod("PYRELANDS_FINISH", ["Pyrelands", "PyrelandsMechanics"]) == "Pyrelands"
          and M.item_mod("RIMMANDRAKE_SOMETHING_ELSE", ["Pyrelands"]) is None)
    notes = [{"id": "RIMMANDRAKE_LAY_SLACK_X", "text": "design/concepts/FlowWorks/a design/concepts/GimmeSomeSlack/c"}]
    check("9 an item its id does not name is the mod its title names, else none (never its notes' citations)",
          M.item_mod("RIMMANDRAKE_LAY_SLACK_X", ["GimmeSomeSlack", "FlowWorks"]) is None
          and M.item_mod("RIMMANDRAKE_LAY_SLACK_X", ["GimmeSomeSlack", "FlowWorks"],
                         "Gimme Some Slack: the 21 close-fitting poses") == "GimmeSomeSlack")
    # RIMMANDRAKE_UNPLACE_MACHINERY_HELPERS_FROM_MODS_SLOT_TAKEN: a helper on pipeline code whose notes cite a mod's
    # concept path is no run on that mod; a launch's recorded RM_CONTROL_MOD places it with no inference
    mach = [dict(r, item="RIMMANDRAKE_ADD_PAUSE_ALL_X") for r in fake_recs(now)]
    cite = [{"id": "RIMMANDRAKE_ADD_PAUSE_ALL_X", "text": "found on design/concepts/FooMod/journal.md"}] + notes
    said = [dict(r, item="RIMMANDRAKE_RESCUE_X", env={"RM_CONTROL_MOD": "BarMod"}) for r in fake_recs(now)]
    pl = M.runs_for_mods(["FooMod", "BarMod"], mach + said, cite, {}, now,
                         spend=lambda r: ("UNMEASURED", None, "UNMEASURED"))
    check("9 a machinery helper citing FooMod's concept path is placed on no mod; RM_CONTROL_MOD places a run",
          pl["FooMod"] == [] and [r["item"] for r in pl["BarMod"]] == ["RIMMANDRAKE_RESCUE_X"] * 3, "%r" % {
              k: [r["item"] for r in v] for k, v in pl.items()})
    check("9 'stopped before Stage 3' names no Stage 3", M.stages_named("Rows 1-3 done, stopped before Stage 3.") == [])


def p10_reactions():
    M = MN()
    now = 1_800_000_000.0
    j = M.parse_journal(fake_journal(now))
    r = M.runs_for_mods(["FooMod"], fake_recs(now), [], {"FooMod": j}, now, spend=lambda r: ("UNMEASURED", None, "UNMEASURED"))["FooMod"]
    jtext = ("### Questions (open)\n\n1. **Which colour?** asked.\n2. **The g4 weight** (for the Conductor).\n"
             "3. **Already settled.** x\n\n## History\n- the steward answers question 3 here.\n")
    ivs, _ = M.parse_interventions(GOOD_IV, "journal")
    m = {"column": "3", "label": "Foo Mod", "runs": r, "disagree": [], "his": [], "jquestions": M.journal_questions(jtext)}
    m["boxes"] = M.stage_boxes(m, r, ivs, "3")
    n = M.reactions([m], now)
    me, co = " | ".join(n["mandrake"]), " | ".join(n["conductor"])
    check("10 an open question for him is under Needs Mandrake", "Which colour?" in me, me)
    check("10 a question 'for the Conductor' is under Needs Conductor", "The g4 weight" in co and "g4" not in me, co)
    check("10 an answered question is in neither list", "Already settled" not in me + co)
    check("10 a hold is listed with what holds it", "HELD" in co and "planted reason" in co, co)
    check("10 a run live over an hour is listed", "has been live" in co, co)
    # needs-conductor page: a failed run with a later run after it is history; the newest failed run is a need
    check("10 a run that ended non-success with a later run on the mod is history, not listed",
          "killed at its time limit" not in co, co)
    m2 = dict(m, runs=r[:2])
    m2["boxes"] = M.stage_boxes(m2, r[:2], ivs, "3")
    co2 = " | ".join(M.reactions([m2], now)["conductor"])
    check("10 a run that ended non-success, the newest on the mod, is listed", "killed at its time limit" in co2, co2)
    check("10 a successful run is not listed", "finished OK" not in co, co)
    rel = ivs + M.parse_interventions("- CONDUCTOR INTERVENED (stage 3, 2026-11-14 12:30 PST, kind release): go.", "j")[0]
    m["boxes"] = M.stage_boxes(m, r, rel, "3")
    check("10 a hold followed by a release is no longer held", m["boxes"]["3"]["held"] is None)
    r3 = M.runs_for_mods(["FooMod"], fake_recs(now)[:1] * 4, [], {"FooMod": j}, now,
                         spend=lambda r: ("UNMEASURED", None, "UNMEASURED"))["FooMod"]
    for x in r3:
        x["stages"] = ["3"]
    m["boxes"] = M.stage_boxes(m, r3, [], "3")
    check("10 a current stage run 3+ times is listed", any("4 helper launches" in x for x in M.reactions([m], now)["conductor"]))


def p11_unmeasured(d_nolive_page):
    d_nolive_page = re.sub(r"<[^>]+>", "", d_nolive_page)
    M = MN()
    now = 1_800_000_000.0
    r = M.run_view({"unit": "u", "item": "X", "at": now - 100, "ended": now, "status": "finished",
                    "result": "success (exited 0)", "out": "/nonexistent"}, now)
    line = M.run_line(r, 1)
    check("11 a run with no tokens reads weighted tokens UNMEASURED, never 0", "weighted tokens UNMEASURED" in line
          and " 0 " not in line, line)
    # the owner, 2026-11-16: "Please speak in terms of weighted tokens not money." A run's line says weighted tokens
    # and no dollar figure, measured, said or capped (RIMMANDRAKE_ENACT_TOKENS_NOT_DOLLARS_NO_LIVE_HOLD)
    r3 = dict(M.run_view({"unit": "u", "item": "X", "at": now - 100, "ended": now, "status": "finished",
                          "result": "success (exited 0)", "out": "/nonexistent", "tokens": 2_400_000,
                          "budget_usd": 15}, now), usd=4.25, said_usd=2.0, cap=15)
    l3 = M.run_line(r3, 1)
    check("11 a run line says weighted tokens, never dollars", "2.4 M weighted tokens" in l3
          and not re.search(r"USD|\$\s*\d|dollar", l3), l3)
    page = d_nolive_page
    check("11 the page states no dollar figure", not re.search(r"USD ?\d|\$\s*\d", page),
          [x for x in page.splitlines() if re.search(r"USD ?\d|\$\s*\d", x)][:2])
    # a run on another host (SteveDesktop): its end and result reach this machine's record as host_end only; with no
    # end the run was never "ended", so its spend reached no version record (Ignition 0.1.0's 9.87M offline builder,
    # RIMMANDRAKE_SIZE_BUILDER_STOP_FROM_MEASURED_TOKENS_PER_BAR)
    rh = M.run_view({"unit": "u", "item": "X", "at": now - 100, "status": "finished", "tokens": 9_866_130,
                     "token_unit": "weighted_v2", "host_end": {"status": "finished", "ended": now,
                                                               "result": "success (exited 0)"}}, now)
    check("11 a remote run's host_end gives its end and outcome", rh["end"] == now and rh["wall_s"] == 100
          and rh["outcome"] == "finished OK", "%r" % rh)
    r2 = M.run_view({"unit": "u", "item": "X", "status": "finished"}, now)
    check("11 a run with no times reads UNMEASURED wall time and outcome", r2["wall"] == "UNMEASURED" and r2["outcome"] == "UNMEASURED", "%r" % r2)
    check("11 no stage.json: Designer cycles UNMEASURED", M.designer_cycles(None) == "UNMEASURED")
    check("11 --no-live: stage boxes say runs UNMEASURED, never 0",
          "Runs at this stage: UNMEASURED" in d_nolive_page and "Runs at this stage: 0" not in d_nolive_page)
    check("11 --no-live: the cycle chip reads UNMEASURED", "cycles UNMEASURED" in d_nolive_page)


def p12_phone():
    import tempfile
    out = tempfile.mkdtemp(prefix="maturation_now_phone_")
    try:
        rc, o, e = run(["--no-live", "--out", out])
        ph = os.path.join(out, "MATURATION_NOW_phone")
        files = sorted(os.listdir(ph)) if os.path.isdir(ph) else []
        mods = [os.path.basename(os.path.dirname(os.path.dirname(f))) for f in
                glob.glob(os.path.join(REPO, "design", "concepts", "*", "version", "VERSION.json"))
                if not os.path.basename(os.path.dirname(os.path.dirname(f))).startswith("_")]
        check("12 the program wrote an overview and one image per mod", rc == 0 and "00_overview.png" in files and
              all("%s.png" % m in files for m in mods), "rc %d files %r %s" % (rc, files, e[-300:]))
        from PIL import Image
        for f in files:
            w, h = Image.open(os.path.join(ph, f)).size
            check("12 %s is 1080 wide and portrait" % f, w == 1080 and h > w, "%dx%d" % (w, h))
    finally:
        shutil.rmtree(out, ignore_errors=True)


def p12b_phone_concurrent_save():
    """RIMMANDRAKE_TRACE_PHONE_IMAGE_TMP_FILE_VANISHED_ONCE: two writers of one phone image must not share a temp name
    (one's os.replace took the other's temp file: FileNotFoundError on x.png.tmp.png)."""
    import importlib.util
    import threading
    spec = importlib.util.spec_from_file_location("matnow_phone_race", PROG)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    out = tempfile.mkdtemp(prefix="maturation_now_phone_race_")
    errs = []

    def work():
        try:
            for _ in range(15):
                p = m.Phone()
                p.text("race", "h1", True, gap=4)
                p.save(os.path.join(out, "x.png"))
        except Exception as e:      # noqa: BLE001
            errs.append("%s: %s" % (type(e).__name__, e))
    try:
        ts_ = [threading.Thread(target=work) for _ in range(4)]
        for t in ts_:
            t.start()
        for t in ts_:
            t.join()
        check("12b four concurrent writers of one phone image all succeed", not errs, str(errs[:2]))
        check("12b no temp file is left", sorted(os.listdir(out)) == ["x.png"], str(os.listdir(out)))
    finally:
        shutil.rmtree(out, ignore_errors=True)


def p12c_phone_write_enomem():
    """RIMMANDRAKE_RETRY_PHONE_IMAGE_WRITE_ENOMEM_FAILS_PAGE: a 9p write that raises ENOMEM is tried again, on
    the same image; another error, and an ENOMEM that lasts, still fail."""
    import builtins
    import errno
    import importlib.util
    spec = importlib.util.spec_from_file_location("matnow_phone_enomem", PROG)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    out = tempfile.mkdtemp(prefix="maturation_now_phone_enomem_")
    real, m.WRITE_WAITS = builtins.open, (0, 0)
    if hasattr(m, "write_again"):
        m.write_again.__defaults__ = ((0, 0),)

    def run(code, times):
        left = [times]

        def opener(path, mode="r", *a, **k):
            f = real(path, mode, *a, **k)
            if left[0] and "w" in mode and str(path).startswith(out):
                left[0] -= 1
                f.close()
                raise OSError(code, "planted")
            return f
        builtins.open = opener
        try:
            p = m.Phone()
            p.text("enomem", "h1", True, gap=4)
            p.save(os.path.join(out, "x.png"))
            return "saved"
        except OSError as e:
            return e.errno
        finally:
            builtins.open = real
    try:
        check("12c a write that raises ENOMEM once is tried again and the image lands",
              run(errno.ENOMEM, 1) == "saved" and os.listdir(out) == ["x.png"], str(os.listdir(out)))
        check("12c an ENOMEM that lasts still fails, and no temp file is left",
              run(errno.ENOMEM, 9) == errno.ENOMEM and os.listdir(out) == ["x.png"], str(os.listdir(out)))
        check("12c another write error is not tried again", run(errno.ENOSPC, 1) == errno.ENOSPC)
    finally:
        shutil.rmtree(out, ignore_errors=True)


def p13_versionless():
    """RIMMANDRAKE_SHOW_VERSIONLESS_MOD_GRAFFITI_ON_MAP: a folder with a stage record but no VERSION.json is on the map."""
    t = temp_tree()
    try:
        cr = os.path.join(t, "design", "concepts")
        def plant(name, stage=None, locked=False):
            os.makedirs(os.path.join(cr, name))
            if stage is not None:
                json.dump({"stage": stage, "status": "locked" if locked else "waiting_owner", "history": []},
                          open(os.path.join(cr, name, "stage.json"), "w"))
        plant("VlLocked", 5, True)
        plant("VlOpen", 1, False)
        plant("VlBare")
        d, page = data_of(t), page_of(t)
        base = len(d["mods"])
        for nm, label in (("VlLocked", "Vl Locked"), ("VlOpen", "Vl Open")):
            m = mod_of(d, nm)
            check("13 %s is on the map data" % nm, m is not None)
            check("13 %s stands at the Designer column on the map" % nm, m is not None and m["column"] == "1", repr((m or {}).get("column")))
            card = card_of(page, label)
            check("13 %s has a card saying no Design Version named yet" % nm, "no Design Version named yet" in card, card[:120])
            check("13 %s invents no version number" % nm, m is not None and m["version"] == "UNMEASURED")
            check("13 %s has a line in the one-line section" % nm, nm in ("VlLocked", "VlOpen") and re.search(r"\*\*%s\*\*[^\n]*|%s[^\n]*" % (label, label), page) is not None)
        check("13 the locked one says the lock is the owner's", "owner" in card_of(page, "Vl Locked").lower())
        check("13 the unlocked one does not claim a lock", "lock is the owner" not in card_of(page, "Vl Open").lower())
        check("13 versionless count in the chip", "%d mods in the pipeline" % len([x for x in d["mods"] if not x["held"]]) in page)
        check("13 no stage record: not a mod, stays in the list", mod_of(d, "VlBare") is None and
              "VlBare" in page and "not placed on the map" in page)
        # a normal versioned mod is unchanged
        ek = mod_of(d, "ExplosiveKnockback")
        check("13 a versioned mod keeps its version and has no versionless words",
              ek is not None and ek["version"] != "UNMEASURED" and "no Design Version named yet" not in card_of(page, "Explosive Knockback"))
    finally:
        shutil.rmtree(t, ignore_errors=True)


def p14_measured_dollars():
    """RIMMANDRAKE_KEEP_RUN_RESULT_WHOLE_FINISH_WRITES_OVER: the run record's measured cost_usd is the run's dollars;
    the record's UNMEASURED stays unmeasured, never 0 and never the cap."""
    M = MN()
    t = tempfile.mkdtemp(prefix="mn_spend_")
    try:
        out = os.path.join(t, "u.out.json")
        with open(out, "w") as f:
            f.write('FINISHED u\n"modelUsage":{}, "result": "I spent about $2 on this"}')
        usd, said, over = M.read_spend({"out": out, "cost_usd": 4.25, "budget_usd": 3})
        check("14 a measured cost_usd in the run record is the run's dollars", usd == 4.25, repr(usd))
        check("14 the run's own word is still read from its result file", said == 2.0, repr(said))
        check("14 measured dollars over the cap read over", over is True, repr(over))
        usd, _, over = M.read_spend({"out": out, "cost_usd": 1.5, "budget_usd": 3})
        check("14 measured dollars under the cap read not over (the run's word does not decide)",
              usd == 1.5 and over is False, repr((usd, over)))
        usd, _, _ = M.read_spend({"out": out, "cost_usd": "UNMEASURED", "budget_usd": 3})
        check("14 a record that says UNMEASURED reads UNMEASURED", usd == M.UNM, repr(usd))
        with open(out, "w") as f:
            f.write('{"type": "result", "total_cost_usd": 0.75}')
        usd, _, _ = M.read_spend({"out": out, "budget_usd": 3})
        check("14 a record without cost_usd still reads a whole result file", usd == 0.75, repr(usd))
    finally:
        shutil.rmtree(t, ignore_errors=True)


def p15_slots():
    """RIMMANDRAKE_SHOW_SLOTS_CONDUCTOR_APART_FROM_MODS: the pipeline lines open with who holds the launch slots, the
    pipeline's launches (ticks.jsonl "launched") apart from the Conductor's; an unreadable source reads UNMEASURED."""
    M = MN()
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
    import maturation_dispatch as MD  # noqa: E402
    mx = MD.load_cfg().get("max_live", 2)
    t = tempfile.mkdtemp(prefix="mn_slots_")
    old = os.environ.get("RM_MATURATION_DISPATCH_DIR")
    os.environ["RM_MATURATION_DISPATCH_DIR"] = t
    now = __import__("time").time()

    def plant(mods, ticks):
        json.dump({"at": now, "at_pac": "now", "mods": mods}, open(os.path.join(t, "reading.json"), "w"))
        tp = os.path.join(t, "ticks.jsonl")
        if ticks is None:
            if os.path.exists(tp):
                os.remove(tp)
        else:
            with open(tp, "w") as f:
                f.write("".join(json.dumps({"at": now, "launched": [{"mod": m, "unit": u, "item": "X"} for m, u in tk]})
                                + "\n" for tk in ticks))
        errs = []
        got = M.dispatch_pipeline(now, errs)
        return (got[0] if got else ""), got, errs
    try:
        mods = {"Alpha": {"live": ["rm-a1", "rm-a2"], "status": "moving", "for_min": 3},
                "Beta": {"live": ["rm-conductor-b"]}, "Gamma": {"live": []}}
        line, got, errs = plant(mods, [[("Alpha", "rm-a1")], [], [("Alpha", "rm-a2"), ("Gamma", "rm-gone")]])
        check("15 the first pipeline line is the slots line", line.startswith("Slots: 3 live of max_live %s" % mx), line)
        check("15 it counts the pipeline's launches", "2 launched by the pipeline (Alpha 2)" in line, line)
        check("15 it names the Conductor's launch by mod and unit", "1 by the Conductor (Beta: rm-conductor-b)" in line, line)
        check("15 the per-mod lines still follow", any(x.startswith("Alpha: moving") for x in got[1:]), repr(got))
        line, _, _ = plant(mods, None)
        check("15 no ticks file: who launched them reads UNMEASURED, never 0",
              "UNMEASURED" in line and "0 launched" not in line and "3 live" in line, line)
        line, _, _ = plant(mods, [])
        check("15 an empty ticks file reads UNMEASURED too", "UNMEASURED" in line and "0 launched" not in line, line)
        line, _, _ = plant(dict(mods, Delta={"live": "UNMEASURED"}), [[("Alpha", "rm-a1")]])
        check("15 a mod whose live runs cannot be read makes the live count UNMEASURED",
              line.startswith("Slots: UNMEASURED") and "Delta" in line, line)
        line, _, _ = plant({"Alpha": {"live": []}}, [[("Alpha", "rm-a1")]])
        check("15 no live run: 0 live is a measured 0", line.startswith("Slots: 0 live of max_live"), line)
    finally:
        if old is None:
            os.environ.pop("RM_MATURATION_DISPATCH_DIR", None)
        else:
            os.environ["RM_MATURATION_DISPATCH_DIR"] = old
        shutil.rmtree(t, ignore_errors=True)


def p16_clone_line():
    """RIMMANDRAKE_UNJAM_DISPATCH_CLONE_TWO_WRITERS_BLOCK_EACH_REBASE: the page's "Pipeline now" list leads with the
    dispatch clone's distance from origin/main, from the tick's reading (behind, and level)."""
    import importlib.util
    import time
    t = tempfile.mkdtemp(prefix="matnow_clone_")
    old = os.environ.get("RM_MATURATION_DISPATCH_DIR")
    try:
        os.environ["RM_MATURATION_DISPATCH_DIR"] = t
        spec = importlib.util.spec_from_file_location("matnow_under_test", PROG)
        mn = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mn)
        now = time.time()
        rd = {"at": now - 30, "at_pac": "now", "mods": {"Foo": {"status": "moving", "for_min": 2}},
              "clone": {"measured": True, "behind": 7, "ahead": 2, "behind_min": 39.0, "level_pac": "11:41 AM"}}
        with open(os.path.join(t, "reading.json"), "w") as f:
            json.dump(rd, f)
        lines = mn.dispatch_pipeline(now, [])
        check("16 the page names a dispatch clone behind origin, how far and for how long",
              bool(lines) and lines[0].startswith("clone: BEHIND origin/main by 7 (ahead 2) for 39.0 min"), repr(lines[:2]))
        rd["clone"] = {"measured": True, "behind": 0, "ahead": 0, "behind_min": 0.0}
        with open(os.path.join(t, "reading.json"), "w") as f:
            json.dump(rd, f)
        lines = mn.dispatch_pipeline(now, [])
        check("16 a level clone reads level, and the mod lines follow it",
              lines[:1] == ["clone: level with origin/main"] and any(x.startswith("Foo: moving") for x in lines),
              repr(lines[:2]))
    finally:
        if old is None:
            os.environ.pop("RM_MATURATION_DISPATCH_DIR", None)
        else:
            os.environ["RM_MATURATION_DISPATCH_DIR"] = old
        shutil.rmtree(t, ignore_errors=True)


def p17_owed_close():
    """RIMMANDRAKE_FLAG_DETACHED_SUCCESS_LEAVING_ITEM_OPEN: a detached run finish flagged (it ended success with its item
    still open, no LEFT OPEN: note) is a Needs Conductor line on the page while its item stays open."""
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
    import detached_helper as DH
    mn = MN()
    never = "RIMMANDRAKE_NEVER_FILED_SELFTEST_FIXTURE_ITEM_OWED_CLOSE"     # never on the ledger: reads "absent"
    rec = {"unit": "rm-detached-fixture-owed", "item": never, "status": "finished", "result": "success (exited 0)",
           "at": 1794775111.0, "owed_close": "flagged"}
    was = DH.all_records
    try:
        DH.all_records = lambda root=None, **k: [rec, dict(rec, unit="rm-detached-fixture-clean", owed_close="")]
        lf = mn.live_facts([])
    finally:
        DH.all_records = was
    owed = lf.get("owed") or []
    check("17 the page's live read lists a run that ended success with its item open",
          len(owed) == 1 and ("item %s is still absent from the ledger" % never) in owed[0], repr(owed)[:300])
    t = tempfile.mkdtemp(prefix="matnow_owed_")
    try:
        os.makedirs(os.path.join(t, "design", "concepts"))
        mn.live_facts = lambda mods, **kwargs: {"intake": 0, "intake_why": "", "questions": [], "records": [], "notes": [],
                                      "errors": [], "owed": ["run U ended success; item X is still proposed: close it"]}
        d = mn.gather(t, live=True)
        check("17 a flagged run is a Needs Conductor line",
              any("item X is still proposed" in x for x in d["needs"]["conductor"]), repr(d["needs"]["conductor"])[:300])
    finally:
        shutil.rmtree(t, ignore_errors=True)


def p18_dense_mod_section(d, page):
    """RIMMANDRAKE_WIDEN_EVERY_MOD_TABLE_ON_MATURATION_PAGE_SPARSE_IN_TYPORA: the markdown section is one compact block per
    advancing mod, no cut text, held and off mods in one short list, and a passed mod never reads as waiting."""
    m0 = re.search(r"^## Every mod, one line\n(.*?)(?=^---$)", page, re.M | re.S)
    check("18 the section exists", m0 is not None)
    if m0 is None:
        return
    sec = m0.group(1)
    check("18 the section holds no table (Typora sizes its columns by the longest cell)", "|---" not in sec and "| mod |" not in sec)
    check("18 the section holds no cut text", "\u2026" not in sec, "found an ellipsis")
    for m in d["mods"]:
        check("18 %s is in the section" % m["label"], "**%s**" % m["label"] in sec or m["label"] in sec)
    active = [m for m in d["mods"] if not m["held"] and not re.match(r"(held|off|paused)\b", str(m["waits_on"]))]
    for m in active:
        check("18 %s has its own waits-on and needs-you lines" % m["label"],
              ("**%s**" % m["label"]) in sec and re.search(r"\*\*%s\*\*.*?\n\s+- Waits on: .*?\n\s+- Needs you: " % re.escape(m["label"]), sec, re.S) is not None)
    for m in d["mods"]:
        if m["column"] == "passed":
            line = next((l for l in sec.splitlines() if "Waits on:" in l and l.strip() and
                         sec.index(l) > sec.index(m["label"])), "")
            check("18 passed mod %s does not read as waiting" % m["label"], not re.search(r"waits on: waiting", line, re.I) and
                  "waiting:" not in line, line[:100])
    import importlib.util
    sp = importlib.util.spec_from_file_location("mn_under_test", PROG)
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    fake = {"column": "passed", "waits_on": "waiting: the version passed and the mod rests; opening the next is the Conductor's call"}
    check("18 waits_text of a passed mod drops the word waiting", not mod.waits_text(fake).lower().startswith("waiting"),
          mod.waits_text(fake))
    fake2 = {"column": "6", "waits_on": "waiting: a helper is live on it"}
    check("18 waits_text of a running mod is unchanged", mod.waits_text(fake2) == fake2["waits_on"])
    os.environ["MATURATION_NOW_CLOCK"] = str(1_800_000_000 + 45 * 3600)
    rest = dict(fake, rest_since=1_800_000_000.0)
    check("18 a resting mod shows the age of its rest beside Resting (stuck-items part 4)",
          mod.waits_text(rest).startswith("Resting 45 h, passed."), mod.waits_text(rest))
    check("18 a rest of unknown start says so", mod.waits_text(dict(fake, rest_since=None)).startswith("Resting (age UNMEASURED), passed."),
          mod.waits_text(dict(fake, rest_since=None)))
    del os.environ["MATURATION_NOW_CLOCK"]


def p19_badges():
    """A mod's badge is true (RIMMANDRAKE_FIX_PASSED_MOD_BADGE_HELPER_WAS_TOOL_REPAIR): a run of the ticket lane that repairs
    a pipeline tool is no work on a mod, though an older launch recorded the word tie as RM_CONTROL_MOD; a run of a mod's
    own stage names its stage or item; no run leaves the badge as it was; a held mod reads held."""
    M = MN()
    now = 1_800_000_000.0
    spend = lambda r: ("UNMEASURED", None, "UNMEASURED")      # noqa: E731
    live = {"at": now - 600, "status": "running", "live_state": "running", "budget_usd": 15, "out": "/nonexistent",
            "model": "opus"}
    lane = dict(live, unit="u-lane", item="RIMMANDRAKE_FIX_HAND_ACT_CLOCK_LOCAL_TIME_READ_AS_UTC",
                next_act_owner="list_dispatch", env={"RM_CONTROL_MOD": "ExplosiveKnockback"})
    own = dict(live, unit="u-own", item="RIMMANDRAKE_ADVANCE_FOOMOD_OFFLINE", next_act_owner="maturation_dispatch",
               env={"RM_CONTROL_MOD": "FooMod", "RM_CONTROL_STAGE": "offline_build"})

    def mod_view(folder, column, recs, held=False):
        r = M.runs_for_mods(["ExplosiveKnockback", "FooMod"], recs, [], {}, now, spend=spend)[folder]
        m = {"name": folder, "column": column, "held": held, "runs": r}
        m["status"], m["status_what"] = M.badge_of(m)
        return m

    m1 = mod_view("ExplosiveKnockback", "passed", [lane])
    check("19 a Passed mod with one live run on a pipeline-tool item: the badge is not 'helper on it'",
          m1["status"] != "helper" and "helper on it" not in M.status_word(m1) and not m1["runs"],
          "status %r word %r runs %d" % (m1["status"], M.status_word(m1), len(m1["runs"])))
    hand = dict(live, unit="u-hand", item="RIMMANDRAKE_FIX_PASSED_MOD_BADGE", env=None)    # a hand launch, no recorded mod
    r1b = M.runs_for_mods(["ExplosiveKnockback", "FooMod"], [hand], [], {}, now, spend=spend,
                          titles={"RIMMANDRAKE_FIX_PASSED_MOD_BADGE": "Explosive Knockback 0.2.0 read helper on it"})
    check("19 a run with no recorded mod, on a ticket whose title (not its id) names a mod, is on no mod",
          not r1b["ExplosiveKnockback"] and not r1b["FooMod"], "%r" % r1b)
    m2 = mod_view("FooMod", "3", [own])
    w2, w2s = M.status_word(m2), M.status_word(m2, short=True)
    check("19 a mod in a build stage with one live run of its own stage: the badge names the stage",
          m2["status"] == "helper" and "Offline build" in w2 and "3" in w2s and "helper on it" not in w2 + w2s,
          "status %r long %r short %r" % (m2["status"], w2, w2s))
    m2b = mod_view("FooMod", "3", [dict(own, env={"RM_CONTROL_MOD": "FooMod"})])
    check("19 a hand run on a mod with no recorded stage: the badge names its item",
          m2b["status"] == "helper" and "RIMMANDRAKE_ADVANCE_FOOMOD_OFFLINE" in M.status_word(m2b),
          "word %r" % M.status_word(m2b))
    m3 = mod_view("FooMod", "3", [])
    check("19 a mod with no live run is waiting; with no recorded reason its badge says could not look (case 20 has the reasons)",
          m3["status"] == "waiting" and M.status_word(m3).startswith("could not look"), "%r %r" % (m3["status"], M.status_word(m3)))
    m4 = mod_view("FooMod", "3", [own], held=True)
    check("19 a held mod with a live run tied to it: the badge still reads held",
          m4["status"] == "held" and M.status_word(m4) == "held", "%r %r" % (m4["status"], M.status_word(m4)))


def p20_a_badge_of_a_mod_with_no_live_run_names_the_next_step_and_who_takes_it():
    """A badge of a mod with no live run names the next step and who takes it
    (RIMMANDRAKE_NAME_WHAT_A_WAITING_MOD_WAITS_FOR_PASSED_READ_STUCK): a passed mod rests (calm, not orange) and says
    whether a scope page exists; a scope page with no answer waits for the owner and names the page; a build stage
    names the dispatch tick's reason; a reason that cannot be read says COULD NOT LOOK and what; a hold is unchanged."""
    M = MN()

    def view(column, rest=None, waits="UNMEASURED (not given)", held=False):
        m = {"name": "FooMod", "column": column, "held": held, "runs": [], "waits_on": waits}
        if rest is not None:
            m["rest"] = rest
        m["status"], m["status_what"] = M.badge_of(m)
        return m, M.status_word(m), M.status_word(m, short=True)

    passed_waits = "waiting: the version passed and the mod rests; its next version opens only on his answer"
    m1, w1, s1 = view("passed", {"pages": [], "answer": "", "err": None}, passed_waits)
    check("20 a passed mod with no scope page: the badge is not the bare word 'waiting'; it says passed, rests, no scope page",
          w1 != "waiting" and "rest" in w1.lower() and "no scope page" in w1.lower() and s1 != "waiting",
          "status %r long %r short %r" % (m1["status"], w1, s1))
    check("20 a passed mod that rests is not orange (orange is a wait on an act that somebody owes)",
          M.STATUS[m1["status"]][0] != M.STATUS["waiting"][0], "status %r fill %r" % (m1["status"], M.STATUS[m1["status"]][0]))
    m2, w2, s2 = view("passed", {"pages": ["scope_proposal_0.3.0.md"], "answer": "", "err": None}, passed_waits)
    check("20 a passed mod with a scope page and no scope_answer: waits for the owner's answer and names the page",
          m2["status"] == "waiting" and "owner" in w2.lower() and "scope_proposal_0.3.0.md" in w2 and "owner" in s2.lower(),
          "status %r long %r short %r" % (m2["status"], w2, s2))
    m2b, w2b, _s = view("passed", {"pages": ["scope_proposal_0.3.0.md"], "answer": "OWNER:1", "err": None}, passed_waits)
    check("20 a passed mod with a recorded scope_answer is not shown as waiting for it",
          "owner's answer" not in w2b.lower() and m2b["status"] == "waiting", "status %r long %r" % (m2b["status"], w2b))
    m2c, w2c, s2c = view("passed", {"pages": None, "answer": None, "err": "VERSION.json: no file"}, passed_waits)
    check("20 a passed mod whose scope facts cannot be read: COULD NOT LOOK and what could not be read",
          "could not look" in w2c.lower() and "VERSION.json" in w2c and w2c != "waiting",
          "status %r long %r short %r" % (m2c["status"], w2c, s2c))
    m3, w3, s3 = view("3", None, "waiting: waiting, says the Dispatch tick (11:50 AM for 12 min): needs an owner answer on card X")
    check("20 a mod in a build stage with no live run: the badge names the dispatch tick's reason",
          m3["status"] == "waiting" and "needs an owner answer on card X" in w3 and s3 != "waiting",
          "status %r long %r short %r" % (m3["status"], w3, s3))
    m3b, w3b, _s = view("3", None, "UNMEASURED (mod_next: OSError: boom)")
    check("20 a build-stage mod whose reason cannot be read: COULD NOT LOOK and what; never a made-up reason or an empty badge",
          "could not look" in w3b.lower() and "mod_next" in w3b, "status %r long %r" % (m3b["status"], w3b))
    m4, w4, s4 = view("3", None, "held: HELD BY OWNER 2026-11-20 x", held=True)
    check("20 a held mod: the badge reads held, unchanged", m4["status"] == "held" and w4 == "held" and s4 == "held",
          "%r %r %r" % (m4["status"], w4, s4))
    # the reading of the files: a planted folder tree
    with tempfile.TemporaryDirectory() as t:
        c = os.path.join(t, "design", "concepts", "FooMod", "version", "next_version")
        os.makedirs(c)
        open(os.path.join(c, "README.md"), "w").write("x")
        json.dump({"version": "0.2.0", "state": "passed"}, open(os.path.join(t, "design", "concepts", "FooMod", "version", "VERSION.json"), "w"))
        r0 = M.read_rest(t, "FooMod")
        open(os.path.join(c, "scope_proposal_0.3.0.md"), "w").write("page")
        r1 = M.read_rest(t, "FooMod")
        json.dump({"version": "0.2.0", "scope_answer": "OWNER:77"}, open(os.path.join(t, "design", "concepts", "FooMod", "version", "VERSION.json"), "w"))
        r2 = M.read_rest(t, "FooMod")
        r3 = M.read_rest(t, "NoSuchMod")
    check("20 read_rest reads the page, the answer, and says could-not-look for a missing tree",
          r0["pages"] == [] and not r0["answer"] and r1["pages"] == ["scope_proposal_0.3.0.md"]
          and r2["answer"] == "OWNER:77" and r3["err"] and r3["pages"] is None, "%r %r %r %r" % (r0, r1, r2, r3))


def p21_a_paused_mod_names_who_acts():
    """RIMMANDRAKE_REWORD_CHART_PAUSE_NAMES_WHO_ACTS_NOT_HOLDING_FOR_USER: at 8:27 AM PST 2026-12-03 his chart read
    Ignition as a wait for him (the chip said "waits: owner": the pause's words "hold no card" matched the owner regex)
    while the mod waited for the Conductor. The chain is the real one: the tick's own words for a look that REFUSED
    under an uncalibrated brief (maturation_dispatch.look_end, look_stop_said), mod_next.next_for on that row, then the
    page. The chip, the long badge and the "waits on" line name the Conductor and the smallest act; none says owner or
    paid."""
    import time
    M = MN()
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
    import maturation_dispatch as MD
    import mod_next as MNX
    now = time.time()
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 60))
    x = {"cycle": 1, "program_look": True, "unit": "rm-card-look-ignition-1-x", "at": now - 3600}
    look = {"sealed": True, "kind": "blind_round", "verdict": "REFUSE", "starts_fix": False,
            "calibration_status": "UNTESTED", "look_id": "LOOK-Ignition-blind_round-1-14ee9c", "at": at}
    end = MD.look_end({"look_ends": [], "look_rows": [look]}, x)
    why, need, act = MD.look_stop_said({}, 1, x, end, "Ignition")
    row = {"decision": "stopped", "klass": "paused", "why": why, "need": "Ignition: " + need, "act": act}
    reading = {"at": now - 30, "at_pac": "8:27 AM PST", "mods": {"Ignition": row}}
    srcx = {"holds": lambda: {}, "blocked": lambda spec: None, "pause": lambda n: {},
            "reading": lambda: (reading, "/fx/reading.json", None), "stage": lambda root, mod: "blind_challenge",
            "gate": lambda root, mod: {}}
    r = MNX.next_for("/fx", "Ignition", now=now, gate=False, src=srcx)
    m = {"name": "Ignition", "column": "4", "held": False, "runs": []}
    m.update(M.wait_fields(r))
    m["status"], m["status_what"] = M.badge_of(m)
    short, long_, line = M.status_word(m, short=True), M.status_word(m), M.waits_text(m)
    words = (short, long_, line)
    check("21 a paused mod's chip names the Conductor, never the owner",
          "conductor" in short.lower() and "owner" not in short.lower(), "short %r" % short)
    check("21 the long badge and the waits-on line name the Conductor first and the smallest act",
          all("the Conductor" in w[:60] for w in (long_, line)) and "calibrate" in line and "launch_tries -1" in line,
          "long %r line %r" % (long_, line))
    check("21 no word of the pause reads as a wait for him or for spend",
          not any(re.search(r"(?i)\bowner\b|\bpaid\b|\bspend\b|for user", w) for w in words), repr(words))
    check("21 a paused mod still folds into the short list", M.folded(m), m.get("waits_on"))
    # the structured who outranks the words: a tick wait whose words name a card is a run's wait, not his
    m2 = {"name": "FooMod", "column": "3", "held": False, "runs": [], "who": "a run",
          "waits_on": "waiting: waiting, says the Dispatch tick: the card look is live"}
    m2["status"], m2["status_what"] = M.badge_of(m2)
    check("21 a wait the tick classes as a run's reads a run, though its words say card",
          "owner" not in M.status_word(m2, short=True), M.status_word(m2, short=True))


def t_level_ladder_maps_passed_counts_to_badges():
    """Promise level-ladder-maps-passed-counts-to-badges (design/specs/2026-12-01-mod-level-badges/boundary.md)."""
    M = MN()
    has_api = all(hasattr(M, k) for k in ("LEVEL_LADDER", "level_badge", "level_legend", "level_hover"))
    check("21 level badge API (LEVEL_LADDER, level_badge, level_legend, level_hover) exists", has_api)
    if not has_api:
        return
    check("21 LEVEL_LADDER has 13 entries (levels 0..12)",
          len(M.LEVEL_LADDER) == 13, "%d" % len(M.LEVEL_LADDER))
    want = {
        0: "🥚",
        1: "🌱",
        2: "🔥",
        3: "⭐",
        4: "🌙",
        5: "☀️",
        6: "🔮",
        7: "💎",
        8: "👑",
        9: "🐉",
        10: "🌌",
        11: "🌌🌌",
        12: "🌌🌌🌌",
        13: "🌌🌌🌌 13",
        14: "🌌🌌🌌 14",
        20: "🌌🌌🌌 20",
    }
    for lvl, expected in want.items():
        got = M.level_badge(lvl)
        check("21 level_badge(%d) == %s" % (lvl, expected), got == expected, "got %r" % (got,))
    for bad in (None, "UNMEASURED", -1, True, False, "2"):
        got = M.level_badge(bad)
        check("21 level_badge(%r) says 'level: could not look', never egg" % (bad,),
              got == "level: could not look" and "🥚" not in got, "got %r" % (got,))
    leg = M.level_legend()
    want_leg = (
        "Level badge: one badge for each passed version: "
        "🥚 unhatched (0: no version has passed yet), 🌱 seedling, 🔥 flame, ⭐ star, "
        "🌙 moon, ☀️ sun, 🔮 orb, 💎 gem, 👑 crown, 🐉 dragon, 🌌 night sky, "
        "🌌🌌 two night skies, 🌌🌌🌌 three night skies."
    )
    check("21 legend states one-badge rule and lists the ladder in order with no spend figures",
          leg == want_leg
          and not re.search(r"token|spend|\$|usd", leg, re.I)
          and "\u2026" not in leg, leg)
    hov2 = M.level_hover(2)
    hov13 = M.level_hover(13)
    check("21 hover text explains the level with no spend figures",
          hov2 == "Level 2 (2 passed versions: flame) — one badge for each passed version"
          and hov13 == "Level 13 (13 passed versions: three night skies) — one badge for each passed version"
          and not re.search(r"token|spend|\$|usd", hov2 + " " + hov13, re.I), "%r / %r" % (hov2, hov13))
    check("21 emoji splitter keeps multi-icon badges intact",
          M._emoji_rx().split("🌌🌌🌌 14 Mod") == ["", "🌌🌌🌌", " 14 Mod"]
          and M._emoji_rx().split("🌌🌌 Mod") == ["", "🌌🌌", " Mod"],
          repr(M._emoji_rx().split("🌌🌌🌌 14 Mod")))
    # Single-place configurability: changing LEVEL_LADDER drives badge, overflow, hover and legend with no other edit.
    old_ladder = M.LEVEL_LADDER
    try:
        M.LEVEL_LADDER = (("🥚", "unhatched"), ("🌿", "fern"), ("⚡", "bolt"))
        check("21 changing LEVEL_LADDER updates badges, overflow and legend automatically",
              M.level_badge(0) == "🥚" and M.level_badge(1) == "🌿" and M.level_badge(2) == "⚡"
              and M.level_badge(3) == "⚡ 3"
              and "🌿 fern" in M.level_legend() and "⚡ bolt" in M.level_legend(),
              "%r / %r / %r / %r" % (M.level_badge(1), M.level_badge(2), M.level_badge(3), M.level_legend()))
    finally:
        M.LEVEL_LADDER = old_ladder


def t_level_count_from_version_passes_folder():
    """Promise level-count-from-version-passes-folder (design/specs/2026-12-01-mod-level-badges/boundary.md)."""
    M = MN()
    if not hasattr(M, "read_level"):
        check("22 read_level exists", False, "missing read_level")
        return
    t = tempfile.mkdtemp(prefix="mn_level_read_")
    try:
        def mkmod(name, passes=None, corrupt=False, passes_is_file=False):
            vdir = os.path.join(t, "design", "concepts", name, "version")
            os.makedirs(vdir, exist_ok=True)
            json.dump({"mod": name, "version": "0.1.0", "state": "locked"}, open(os.path.join(vdir, "VERSION.json"), "w"))
            pdir = os.path.join(vdir, "passes")
            if passes_is_file:
                open(pdir, "w").write("not a dir")
                return
            if passes is not None:
                os.makedirs(pdir, exist_ok=True)
                for ver in passes:
                    with open(os.path.join(pdir, "%s.json" % ver), "w") as f:
                        f.write("{corrupt" if corrupt else json.dumps({"mod": name, "version": ver}))

        mkmod("ZeroMod")
        mkmod("OneMod", ["0.1.0"])
        mkmod("TwoMod", ["0.1.0", "0.2.0"])
        mkmod("FourMod", ["0.1.0", "0.1.1", "0.2.0", "0.3.0"])
        mkmod("CorruptMod", ["0.1.0"], corrupt=True)
        mkmod("FilePassesMod", passes_is_file=True)

        l0, e0 = M.read_level(t, "ZeroMod")
        l1, e1 = M.read_level(t, "OneMod")
        l2, e2 = M.read_level(t, "TwoMod")
        l4, e4 = M.read_level(t, "FourMod")
        lc, ec = M.read_level(t, "CorruptMod")
        lf, ef = M.read_level(t, "FilePassesMod")
        lm, em = M.read_level(t, "MissingMod")

        check("22 absent passes folder is measured 0 (egg)", l0 == 0 and e0 is None and M.level_badge(l0) == "🥚", "%r %r" % (l0, e0))
        check("22 one pass file reads as level 1 (seedling)", l1 == 1 and e1 is None and M.level_badge(l1) == "🌱", "%r %r" % (l1, e1))
        check("22 two pass files read as level 2 (flame)", l2 == 2 and e2 is None and M.level_badge(l2) == "🔥", "%r %r" % (l2, e2))
        check("22 four pass files including patch 0.1.1 read as level 4 (moon)",
              l4 == 4 and e4 is None and M.level_badge(l4) == "🌙", "%r %r" % (l4, e4))
        check("22 corrupt pass JSON reads UNMEASURED, never 0",
              lc == M.UNM and ec is not None and M.level_badge(lc) == "level: could not look", "%r %r" % (lc, ec))
        check("22 non-directory passes reads UNMEASURED, never 0",
              lf == M.UNM and ef is not None and M.level_badge(lf) == "level: could not look", "%r %r" % (lf, ef))
        check("22 missing concept folder reads UNMEASURED, never 0",
              lm == M.UNM and em is not None and M.level_badge(lm) == "level: could not look", "%r %r" % (lm, em))
    finally:
        shutil.rmtree(t, ignore_errors=True)


def t_badges_appear_before_mod_names_not_in_prose():
    """Promise badges-appear-before-mod-names-not-in-prose (design/specs/2026-12-01-mod-level-badges/boundary.md)."""
    M = MN()
    if not hasattr(M, "level_badge"):
        check("23 level_badge exists for fixture page test", False, "missing level_badge")
        return
    t = tempfile.mkdtemp(prefix="mn_level_page_")
    out = tempfile.mkdtemp(prefix="mn_level_out_")
    try:
        os.makedirs(os.path.join(t, "design", "RimMandrake", "validation_holding"), exist_ok=True)
        open(os.path.join(t, "design", "RimMandrake", "validation_holding", "README.md"), "w").write("# holding\n")

        def plant(name, ver, stage, passes=None, corrupt=False, question=None, held=False):
            c = os.path.join(t, "design", "concepts", name)
            vdir = os.path.join(c, "version")
            os.makedirs(vdir, exist_ok=True)
            json.dump({"mod": name, "version": ver, "state": "not started: held" if held else "locked"},
                      open(os.path.join(vdir, "VERSION.json"), "w"))
            json.dump({"stage": 5, "status": "locked", "history": []}, open(os.path.join(c, "stage.json"), "w"))
            json.dump({"stage": stage}, open(os.path.join(vdir, "stage_record.json"), "w"))
            if question:
                open(os.path.join(c, "journal.md"), "w").write(
                    "# journal\n\n### Questions (open)\n\n1. **%s** asked.\n" % question)
            if passes is not None:
                pdir = os.path.join(vdir, "passes")
                os.makedirs(pdir, exist_ok=True)
                for pv in passes:
                    with open(os.path.join(pdir, "%s.json" % pv), "w") as f:
                        f.write("{bad" if corrupt else json.dumps({"mod": name, "version": pv}))

        plant("ModTwo", "0.2.0", "passed", ["0.1.0", "0.2.0"], question="Should Mod Two glow more?")
        plant("ModOne", "0.1.0", "passed", ["0.1.0"])
        plant("ModZero", "0.1.0", "offline_build", None)
        plant("ModHeldOne", "0.1.0", "passed", ["0.1.0"], held=True)
        plant("ModBroken", "0.1.0", "offline_build", ["0.1.0"], corrupt=True)

        d = M.gather(t, live=False)
        now = dt.datetime.fromtimestamp(d["now"], dt.timezone.utc)
        md, page_html = M.build(d, now)
        dmd, dhtml = M.build_detail(d, now)

        # 1) Markdown overview ("Every mod, one line") + SVG picture + legend
        sec_m = re.search(r"^## Every mod, one line\n(.*?)(?=^---$)", md, re.M | re.S)
        sec = sec_m.group(1) if sec_m else ""
        check("23 .md overview puts 🔥 before Mod Two", "🔥 **Mod Two**" in sec, sec[:400])
        check("23 .md overview puts 🌱 before Mod One", "🌱 **Mod One**" in sec, sec[:400])
        check("23 .md overview puts 🥚 before Mod Zero", "🥚 **Mod Zero**" in sec, sec[:400])
        check("23 .md overview puts 🌱 before held Mod Held One", "🌱 Mod Held One" in sec, sec[:400])
        check("23 .md overview puts 'level: could not look' before Mod Broken, never egg",
              "level: could not look **Mod Broken**" in sec and "🥚 **Mod Broken**" not in sec, sec[:400])
        check("23 .md overview includes the legend line under the overview",
              M.level_legend() in sec, sec[-300:])

        # 2) SVG picture (embedded in both .md and .html)
        svg = M.picture(d)
        check("23 SVG pipeline picture puts badges before mod names",
              "🔥 Mod Two" in svg and "🌱 Mod One" in svg and "🥚 Mod Zero" in svg
              and "level: could not look Mod Broken" in svg, svg[:500])

        # 3) HTML overview table (narrow badge column before mod column + hover title + legend)
        check("23 .html overview table has a narrow badge column before mod with badges and hover text",
              "<th>level</th><th>mod</th>" in page_html
              and re.search(r"<td[^>]*><span title=\"[^\"]*\"[^>]*>🔥</span></td><td>Mod Two</td>", page_html) is not None
              and re.search(r"<td[^>]*><span title=\"[^\"]*\"[^>]*>🌱</span></td><td>Mod One</td>", page_html) is not None
              and re.search(r"<td[^>]*><span title=\"[^\"]*\"[^>]*>🥚</span></td><td>Mod Zero</td>", page_html) is not None
              and re.search(r"<td[^>]*><span title=\"[^\"]*\"[^>]*>level: could not look</span></td><td>Mod Broken</td>", page_html) is not None,
              page_html[page_html.find("Every mod, one line"):page_html.find("Every mod, one line") + 1200])
        check("23 .html held/off line puts 🌱 before Mod Held One",
              re.search(r">🌱</span>\s*Mod Held One", page_html) is not None)
        check("23 .html overview includes the legend line",
              "one badge for each passed version" in page_html)

        # 4) Detail section headings (MATURATION_DETAIL.md and .html)
        for name, badge in (("Mod Two", "🔥"), ("Mod One", "🌱"), ("Mod Zero", "🥚"), ("Mod Broken", "level: could not look")):
            c_md = card_of(dmd, name)
            c_html = card_of(dhtml, name)
            pat = r"%s</span>\s*%s" % (re.escape(badge), re.escape(name))
            check("23 detail card heading puts %s before %s on .md and .html" % (badge, name),
                  re.search(pat, c_md) is not None and re.search(pat, c_html) is not None, c_md[:250])

        # 5) Running prose has NO level badge
        check("23 running prose (Needs Mandrake / journal question) carries no level badge",
              "Mod Two: question 1" in md and "🔥 Mod Two: question 1" not in md and "🔥 Mod Two: question 1" not in page_html)

        # 6) Phone pictures carry badges before mod names and render cleanly
        po = M.phone_overview(d, now)
        po_text = "".join(op[3] for op in po.ops if op[0] in ("t", "te"))
        check("23 phone overview puts badges before mod names and includes legend",
              "🔥 Mod Two" in po_text and "🌱 Mod One" in po_text and "🥚 Mod Zero" in po_text
              and "level: could not look Mod Broken" in po_text
              and "one badge for each passed version" in po_text, po_text[-500:])
        pm_two = M.phone_mod(mod_of(d, "ModTwo"))
        pm_two_text = "".join(op[3] for op in pm_two.ops if op[0] in ("t", "te"))
        check("23 phone mod image puts 🔥 before Mod Two heading", "🔥 Mod Two" in pm_two_text, pm_two_text[:200])
        pm_one = M.phone_mod(mod_of(d, "ModOne"))
        pm_one_text = "".join(op[3] for op in pm_one.ops if op[0] in ("t", "te"))
        check("23 phone mod image puts 🌱 before Mod One heading", "🌱 Mod One" in pm_one_text, pm_one_text[:200])
        imgs = M.write_phone(d, os.path.join(out, "MATURATION_NOW_phone"), now)
        check("23 phone images save cleanly with emoji badges",
              len(imgs) >= 6 and all(sz and sz[0] == 1080 and sz[1] > sz[0] for _, sz in imgs), repr(imgs))
    finally:
        shutil.rmtree(t, ignore_errors=True)
        shutil.rmtree(out, ignore_errors=True)


def t_phone_renders_fixed_strike_emoji():
    from PIL import Image, ImageDraw, ImageFont

    M = MN()
    preferred = "seguiemj.ttf"
    bitmap = "NotoColorEmoji.ttf"
    real_font = ImageFont.truetype
    real_text = ImageDraw.ImageDraw.text

    def fixed_font(path, size, *args, **kwargs):
        if path == preferred:
            raise OSError("cannot open resource")
        if path == bitmap:
            if size != 109:
                raise OSError("invalid pixel size")
            return real_font(M.PH_FONTS["r"], size)
        return real_font(path, size, *args, **kwargs)

    def draw_text(draw, xy, text, *args, **kwargs):
        if kwargs.get("embedded_color") and text == M.level_badge(1):
            assert kwargs["font"].size == 109
            x, y = xy
            draw.rectangle((x, y, x + 72, y + 72), fill="#00ff00")
            return
        return real_text(draw, xy, text, *args, **kwargs)

    with tempfile.TemporaryDirectory() as directory, \
            patch.object(M, "PH_EMOJI_CANDIDATES", (preferred, bitmap)), \
            patch.object(M.os.path, "isfile", side_effect=lambda path: path in (preferred, bitmap)), \
            patch.object(ImageFont, "truetype", side_effect=fixed_font), \
            patch.object(ImageDraw.ImageDraw, "text", draw_text):
        phone = M.Phone()
        phone.text(M.level_badge(1) + " Mod", "h1", True)
        path = os.path.join(directory, "badge.png")
        phone.save(path, cache={})
        with Image.open(path) as image:
            green = image.getchannel("G").point(lambda n: 255 if n == 255 else 0)
            bounds = green.getbbox()
        assert bounds and 35 <= bounds[2] - bounds[0] <= 50, bounds
        label = next(op for op in phone.ops if op[0] == "t" and op[3] == " Mod")
        strike = real_font(M.PH_FONTS["r"], 109)
        assert abs(label[1] - M.PH_M - strike.getlength(M.level_badge(1)) * 66 / 109) < 1



def p22_tick_launch_badges_and_escaped_cards():
    """RIMMANDRAKE_RESTORE_FLOWWORKS_AND_IGNITION_CARDS_ON_MATURATION_PAGE: a mod whose display name holds '&' has its
    card HTML-escaped and found by card_of; a tick launch (such as Ignition's certificate rerun) names what the tick is
    doing and never falls back to the vague badge 'waits: tick'."""
    import time
    M = MN()
    # 1) HTML-escaped display names (FlowWorks: Earth & Water, Ignition: Fire & Air)
    sample = {"name": "AmpMod", "label": "Amp & Co", "version": "0.1.0", "state": "locked", "scope": "",
              "versionless": False, "owner_lock": False, "column": "3", "at_door": False, "held": False,
              "status": "waiting", "status_what": "waiting: test", "waits_on": "waiting: test", "next": "NEXT: x",
              "stage_text": "Stage 3", "stage_from": "stage record", "designer_step": 5, "designer_step_name": "Lock",
              "designer_status": "locked", "designer_why": "", "bars_total": 1, "bars_met": 0, "judge_rounds": 0,
              "tokens": 0, "estimates": 0, "held_statements": 0, "runs": [], "last_move": M.UNM, "last_move_what": "",
              "disagree": [], "his": [], "questions": "", "table": None, "boxes": {}, "records": [], "unread": [],
              "files": [], "level": 0}
    rendered = M.card(sample)
    check("22 card() HTML-escapes '&' in data-mod", 'data-mod="Amp &amp; Co"' in rendered, rendered[:160])
    check("22 card_of finds a card whose display name contains '&'",
          card_of(rendered, "Amp & Co") == rendered and card_of(rendered, "Other & Co") == "",
          repr(card_of(rendered, "Amp & Co")[:120]))
    # 2) 'waits: tick' is gone: tick launches name what the tick is doing
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
    import mod_next as MNX
    now = time.time()

    def launch_view(row):
        reading = {"at": now - 30, "at_pac": "8:00 AM PST", "mods": {"Ignition": row}}
        srcx = {"holds": lambda: {}, "blocked": lambda spec: None, "pause": lambda n: {},
                "reading": lambda: (reading, "/fx/reading.json", None), "stage": lambda root, mod: "blind_challenge",
                "gate": lambda root, mod: {}}
        r = MNX.next_for("/fx", "Ignition", now=now, gate=False, src=srcx)
        m = {"name": "Ignition", "column": "4+5", "held": False, "runs": []}
        m.update(M.wait_fields(r))
        m["status"], m["status_what"] = M.badge_of(m)
        return M.status_word(m, short=True), M.status_word(m)

    s_cert, l_cert = launch_view({
        "decision": "launched", "klass": "launch", "unit": "rm-cert-rerun-ignition-1796659000",
        "why": "STARTED rm-cert-rerun-ignition-1796659000: certificate Ignition --run, zero tokens",
        "launch": {"kind": "certificate rerun", "model": "none (zero tokens)", "cap_tokens": 0, "rule": "cert_rerun_decide"},
    })
    check("22 launched certificate rerun names cert rerun, never 'waits: tick'",
          s_cert != "waits: tick" and "cert rerun" in s_cert and "certificate" in l_cert.lower(),
          "short %r long %r" % (s_cert, l_cert))
    s_bld, l_bld = launch_view({
        "decision": "launched", "klass": "launch", "why": "STARTED rm-b1",
        "launch": {"kind": "builder (gemini whole job)", "model": "gemini", "cap_tokens": 0, "rule": "decide"},
    })
    check("22 launched builder names builder, never 'waits: tick'",
          s_bld != "waits: tick" and "builder" in s_bld and "builder" in l_bld.lower(),
          "short %r long %r" % (s_bld, l_bld))
    s_card, _ = launch_view({
        "decision": "launched", "klass": "launch", "why": "the program completed Ignition's card",
        "launch": {"kind": "autocard", "model": "none", "cap_tokens": 0, "rule": "maturation_autonomy autocard"},
    })
    check("22 launched autocard names what the tick is doing, never 'waits: tick'",
          s_card != "waits: tick" and "card" in s_card, "short %r" % s_card)
    m_bare = {"name": "FooMod", "column": "3", "held": False, "runs": [], "waits_on": "waiting: the tick is busy"}
    m_bare["status"], m_bare["status_what"] = M.badge_of(m_bare)
    check("22 no tick decision with 'tick' in prose reads could not look, never 'waits: tick'",
          M.status_word(m_bare, short=True) == "could not look", repr(M.status_word(m_bare, short=True)))


def t_stdout_modes_write_nothing():
    import contextlib
    import io
    import types
    import fleet_mods
    import owner_queue
    import detached_helper
    import waiting_starts
    import no_home
    M = MN()
    with tempfile.TemporaryDirectory() as root, selftest_state():
        fixture = os.path.join(root, "fixture.json")
        with open(fixture, "w") as f:
            json.dump({"value": 1}, f)
        cache_path = no_home.state_path(create=False)
        world = types.SimpleNamespace(items={})
        with patch.object(fleet_mods, "ledger", return_value=([], world)), \
             patch.object(fleet_mods, "run_store_states", return_value={}), \
             patch.multiple(owner_queue, needs_you=lambda *a, **k: {"awaiting_designer": [], "lines": [], "phase": []},
                            designer_turns=lambda: [], ours=lambda *a: []), \
             patch.multiple(detached_helper, all_records=lambda **k: [], owed_lines=lambda *a: []), \
             patch.object(no_home, "sources", return_value={"fixture": lambda: ["one"]}), \
             patch.object(M, "read_dispatch", side_effect=lambda now, errors: (M.read_json(fixture)[0], [])), \
             patch.object(M, "dispatch_pipeline", return_value=[]), \
             patch.multiple(M.MR, default_ctx=lambda *a, **k: {}, read_all=lambda ctx: {},
                            section=lambda *a: M.MR.off_section("fixture")), \
             patch.multiple(M.MNM, read_stores=lambda *a: {"records": []},
                            safe_section=lambda *a, **k: {"state": "unmeasured"}), \
             patch.object(M, "trend", return_value={"state": "unmeasured", "whole_live": [], "whole_errors": {}}), \
             patch("whole_jobs.fleet_runs", return_value=([], {})), \
             patch.multiple(M, offs_page=lambda *a, **k: None, bundle_page=lambda now: None,
                            monitor_page=lambda: None, door_time=lambda root: "fixture",
                            convergence=lambda root, errors: None,
                            _page_build_provider=lambda: (M.UNM, M.UNM),
                            _page_steward_provider=lambda: (M.UNM, M.UNM),
                            build=lambda *a: ("summary", "html"),
                            build_detail=lambda *a: ("detail", "html")), \
             patch.object(waiting_starts, "status_line", return_value="waiting"), \
             patch.object(M.maturation_read_cache, "slow", return_value=True), \
             patch.object(owner_queue, "write_view", return_value=None) as writes, \
             patch.object(M.maturation_read_cache, "save") as saves:
            for mode in ("--print", "--print-detail", "--json"):
                writes.reset_mock(); saves.reset_mock()
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    rc = M.main([mode, "--root", root])
                check("scan %s writes no owner view or read cache" % mode,
                      rc == 0 and output.getvalue() and writes.call_count == saves.call_count == 0,
                      "view writes=%d cache writes=%d" % (writes.call_count, saves.call_count))
                check("scan %s leaves the no-home cache absent" % mode, not os.path.exists(cache_path))
                if os.path.exists(cache_path):
                    os.remove(cache_path)
                if mode == "--json":
                    home = json.loads(output.getvalue())["view"]["home"]
                    check("scan --json computes the no-home count and metadata on a cache miss",
                          home["no_home"] == 1 and home["window_s"] == no_home.WINDOW_S and isinstance(home["at"], (int, float)))
            writes.reset_mock()
            with contextlib.redirect_stdout(io.StringIO()):
                M.main(["--root", root, "--out", os.path.join(root, "out"), "--no-phone"])
            check("scan a published page still writes its owner view", writes.call_count == 1)
            cached = no_home.last(M.time_now(), no_home.TTL_S)
            check("scan a published page caches the no-home count", cached is not None and cached["no_home"] == 1)
            with open(cache_path, "rb") as f:
                cache_bytes = f.read()
            with patch.object(no_home, "sources", side_effect=AssertionError("recounted a fresh cache")) as sources:
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    rc = M.main(["--json", "--root", root])
                check("scan --json returns a fresh cached reading",
                      rc == 0 and json.loads(output.getvalue())["view"]["home"] == cached and not sources.called)
            with open(cache_path, "rb") as f:
                check("scan --json leaves the fresh cache unchanged", f.read() == cache_bytes)


def scan_data():
    return {"mods": [], "others": [], "view": None, "needs": {"mandrake": [], "conductor": []},
            "errors": [], "intake": {"count": "UNMEASURED"}, "held": {"total": 0},
            "waiting_starts_line": "fixture waiting", "now": 1}


def t_unread_owner_queue_stays_unmeasured():
    M = MN()
    now = dt.datetime(2026, 12, 12, tzinfo=dt.timezone.utc)
    for errors in (["ledger: unreadable"], ["live reads off (--no-live)"]):
        for questions in ([], ["Foo: question 1, Choose a colour"]):
            d = scan_data()
            d["errors"] = errors
            d["needs"]["mandrake"] = questions
            panel = M.needs_panel(d)
            phone = M.phone_overview(d, now)
            words = " ".join(str(op[3]) for op in phone.ops if op[0] == "t")
            for kind, output in (("panel", panel), ("phone", words),
                                 ("detail Markdown", "\n".join(M.needs_md(d))),
                                 ("detail HTML", M.needs_html(d))):
                check("scan %s unread owner queue is UNMEASURED even with %d journal questions (%s)" %
                      (kind, len(questions), errors[0]),
                      "Needs Mandrake (UNMEASURED)" in output and "Could not look" in output
                      and "Nothing waits on you" not in output)
                if questions:
                    check("scan %s retains known journal question beside unread ledger" % kind,
                          "Choose a colour" in output)
    d = scan_data()
    check("scan an empty owner list that was read stays measured", not M.his_blind(d))



def scan_mod(M):
    with tempfile.TemporaryDirectory() as root:
        c = os.path.join(root, "design", "concepts", "FooMod")
        os.makedirs(os.path.join(c, "version"))
        with open(os.path.join(c, "version", "VERSION.json"), "w") as f:
            json.dump({"version": "0.1.0", "state": "locked"}, f)
        with open(os.path.join(c, "stage.json"), "w") as f:
            json.dump({"stage": 1, "status": "ready", "history": []}, f)
        m = M.read_mod(root, "FooMod", M.DESIGNER_STEPS, live=False)
    m.update(runs=[], his=[], boxes={}, held_statements=M.UNM)
    m["status"], m["status_what"] = M.badge_of(m)
    return m


def t_folded_mod_labels_agree():
    M = MN()
    m = scan_mod(M)
    for kind in ("held", "off", "paused"):
        for text in (kind, kind.upper()):
            m.update(waits_on=text + ": fixture", held=kind == "held")
            d = scan_data(); d["mods"] = [m]
            md, html = M.build(d, dt.datetime(2026, 12, 12, tzinfo=dt.timezone.utc))
            check("scan folded %s has the same label in Markdown and HTML" % text,
                  "(%s)" % kind in md and ", %s)" % kind in html)



def t_versionless_designer_badge_is_measured():
    M = MN()
    with tempfile.TemporaryDirectory() as root:
        c = os.path.join(root, "design", "concepts", "FooMod")
        os.makedirs(c)
        for reason in ("", "the Designer examines the vision", "owner chooses a colour"):
            with open(os.path.join(c, "stage.json"), "w") as f:
                json.dump({"stage": 1, "status": "ready", "blocked_on": reason}, f)
            with patch.object(M, "mod_next_text", return_value=("nothing: it may run (ready)", "next", None, None, None)):
                m = M.read_mod(root, "FooMod", M.DESIGNER_STEPS)
            m["runs"] = []
            m["status"], m["status_what"] = M.badge_of(m)
            check("scan readable versionless Designer wait has a Designer badge (%s)" % reason,
                  M.status_word(m, short=True) == ("waits: owner" if reason.startswith("owner") else "waits: the Designer")
                  and "could not look" not in M.status_word(m))
        with patch.object(M, "mod_next_text", return_value=("paused: fixture", "next", "the Conductor", "resume", None)):
            m = M.read_mod(root, "FooMod", M.DESIGNER_STEPS)
        check("scan versionless mod keeps an explicit pause", m["waits_on"] == "paused: fixture")



def t_tick_skips_page_readers_without_changing_runs():
    import selftest_maturation_dispatch as recorded
    from contextlib import ExitStack
    M = MN()
    now = 1_800_000_000.0
    with tempfile.TemporaryDirectory() as root:
        for mod in recorded.FOUR:
            for rel in recorded.COPY:
                data = recorded.fixture(mod, rel)
                if data is not None:
                    dst = os.path.join(root, "design", "concepts", mod, rel)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as f: f.write(data)
        records = [dict(r, env={"RM_CONTROL_MOD": "FlowWorks", "RM_CONTROL_STAGE": "offline_build"})
                   for r in fake_recs(now)]
        lf = {"records": records, "records_raw": records, "notes": [{"event": "note", "role_unit": records[0]["unit"],
               "text": "recorded result"}], "errors": []}
        with patch.object(M, "time_now", return_value=now), patch.object(M, "live_facts", return_value=lf), \
             patch("whole_jobs.fleet_runs", return_value=([], {})):
            before = [M.read_mod(root, mod, M.DESIGNER_STEPS, live=False) for mod in recorded.FOUR]
            journals = {m["name"]: m["_journal"] for m in before}
            runs = M.runs_for_mods(list(recorded.FOUR), records, lf["notes"], journals, now)
            for m in before:
                m["runs"] = runs[m["name"]]
                M.last_words(m["runs"], M.ending_notes(lf["notes"]))
                m["boxes"] = M.stage_boxes(m, m["runs"], m["ivs"], m["column"])
            names = ("display_name", "read_level", "stops_text", "mod_next_text", "read_rest", "disagreements",
                     "journal_questions", "designer_cycles", "fast_add_lines", "tweak_lines", "asserted_lines", "early_look_fault_lines")
            with ExitStack() as stack:
                spies = {n: stack.enter_context(patch.object(M, n, wraps=getattr(M, n))) for n in names}
                tick = M._gather_tick(root, live=True)
            count = sum(p.call_count for p in spies.values())
            def view(mods):
                return {m["name"]: {k: m[k] for k in ("runs", "boxes")} for m in mods}
            check("scan tick preserves recorded mods, runs, boxes and raw records", view(before) == view(tick["mods"])
                  and tick["records_raw"] == records)
            check("scan tick calls no page-only per-mod readers", count == 0,
                  "%d calls across %d recorded mods" % (count, len(before)))



def scan_render_outputs():
    from contextlib import ExitStack
    M = MN()
    m = scan_mod(M)
    d = scan_data(); d.update(mods=[m], trend={"state": "fixture"}, nonmod={"state": "fixture"})
    names = ("needs_panel", "picture", "pipeline_line", "concepts_line", "summary_rows", "offs_md",
             "top_chips", "unread_lines", "card")
    with patch.object(M, "switch_line", return_value="Machines: fixture"), \
         patch.object(M, "offs_md", return_value=["## Switched off (1)", "", "- fixture", ""]), \
         patch.object(M.MT, "block", return_value="trend fixture") as trend, \
         patch.object(M.MNM, "panel", return_value="work fixture") as panel, \
         patch.object(M, "nonmod_md", return_value=[]), patch.object(M, "nonmod_html", return_value=""), ExitStack() as stack:
        spies = {n: stack.enter_context(patch.object(M, n, wraps=getattr(M, n))) for n in names}
        now = dt.datetime(2026, 12, 12, tzinfo=dt.timezone.utc)
        outputs = M.build(d, now) + M.build_detail(d, now)
        counts = {n: p.call_count for n, p in spies.items()}
        counts.update(trend=trend.call_count, nonmod=panel.call_count)
    return outputs, counts


def t_shared_page_blocks_render_once():
    import hashlib
    outputs, counts = scan_render_outputs()
    hashes = [hashlib.sha256(s.encode()).hexdigest() for s in outputs]
    check("scan page rendering preserves recorded Markdown and HTML", hashes == ['548f0590b77e238aea1401c452e109371b0b7ef451584bd05ee8ee35242b6dd5', '18798a5a0bf3a8eef63868c74f32200fb1499be6cb27a07a855912a0a01ef90b', '5bf53351aafcc70ebc81b0bf369b76f3e6d0630a851fa360f4aba1d726470a64', '9c6e05bd6f6f70b3bfc98f84500052be3dd665d6794d2cac5a9922baca400aa1'], repr(hashes))
    expected = {"needs_panel": 1, "picture": 1, "pipeline_line": 1, "concepts_line": 2, "summary_rows": 1,
                "offs_md": 1, "top_chips": 1, "unread_lines": 1, "card": 1, "trend": 1, "nonmod": 1}
    check("scan shared page blocks render once per build", counts == expected, repr(counts))



def t_journal_start_computed_only_when_needed():
    M = MN()
    now = 1_800_000_000.0
    journal = M.parse_journal(fake_journal(now))
    calls = []
    class Timestamp:
        def __init__(self, value): self.value = value
        def timestamp(self):
            calls.append(self.value)
            return self.value.timestamp()
    counted = {"history": [(Timestamp(t), h) for t, h in journal["history"]]}
    for staged in (True, False):
        records = [dict(r, unit="u%d" % i, env={"RM_CONTROL_MOD": "FooMod", **(
                   {"RM_CONTROL_STAGE": "offline_build"} if staged else {})})
                   for i, r in enumerate(fake_recs(now) * 10)]
        spend = lambda r: ("UNMEASURED", None, "UNMEASURED")
        expected = M.runs_for_mods(["FooMod"], records, [], {"FooMod": journal}, now, spend=spend)
        calls.clear()
        result = M.runs_for_mods(["FooMod"], records, [], {"FooMod": counted}, now, spend=spend)
        check("scan journal-start optimization preserves recorded run placement (%s)" % staged, result == expected)
        check("scan journal timestamps read once only for unplaced records (%s)" % staged,
              len(calls) == (0 if staged else len(journal["history"])),
              "%d timestamp calls for %d records and %d history entries" % (len(calls), len(records), len(journal["history"])))



def t_graph_fonts_loaded_once_per_style():
    from PIL import Image, ImageDraw, ImageFont
    M = MN()
    with tempfile.TemporaryDirectory() as root:
        p = M.Phone(fonts={})
        # The graph's actual text primitive shape, repeated labels at its two styles.
        p.ops = [("g", 0, ("t", 10, 30 + i * 25, "label %d" % i, 12, M.TEXT, bool(i % 2), "start")) for i in range(12)]
        p.y = 400
        ref = Image.new("RGB", (M.PH_W, M.PH_W * 5 // 4), M.BG)
        draw = ImageDraw.Draw(ref)
        for _, y, q in p.ops:
            ft = ImageFont.truetype(M.PH_FONTS["b" if q[6] else "r"], int(q[4]))
            draw.text((M.PH_M + q[1], y + q[2]), q[3], font=ft, fill=q[5], anchor="ls")
        with patch.object(ImageFont, "truetype", wraps=ImageFont.truetype) as load:
            p.save(os.path.join(root, "graph.png"))
        with Image.open(os.path.join(root, "graph.png")) as actual:
            check("scan graph font sharing preserves rendered pixels", actual.tobytes() == ref.tobytes())
        check("scan graph fonts load once per size and style", load.call_count == 2,
              "%d TTF loads for 12 text primitives, 2 styles" % load.call_count)



def t_gather_refreshes_mod_next_snapshot():
    import mod_next
    M = MN()
    generations = []
    def readers():
        generations.append(len(generations) + 1)
        return {"generation": generations[-1]}
    def next_for(root, folder, gate, src):
        return {"may_run": {"result": "waiting", "why": "generation %d" % src["generation"]}, "next": "fixture"}
    def gathered(root, live, **kwargs):
        return {"waits": [M.mod_next_text(root, folder)[0] for folder in ("Foo", "Bar")]}
    with selftest_state(), patch.object(mod_next, "readers", side_effect=readers), \
         patch.object(mod_next, "next_for", side_effect=next_for), patch.object(M, "_gather", side_effect=gathered), \
         patch("waiting_starts.status_line", return_value="fixture"):
        first, second = M.gather("/fixture", readonly=True), M.gather("/fixture", readonly=True)
    check("scan each gather refreshes its mod_next snapshot", generations == [1, 2]
          and first["waits"] == ["waiting: generation 1"] * 2 and second["waits"] == ["waiting: generation 2"] * 2,
          repr((generations, first, second)))



def t_stage_prose_reader_supports_seed():
    import maturation
    M = MN()
    stamp = dt.datetime(2026, 11, 14, tzinfo=dt.timezone.utc)
    with patch.object(maturation, "MN", M):
        since, why = maturation._since([(stamp, "Stage 3 begins")], "3")
    check("scan prose-stage reader remains required by maturation seed",
          since == stamp.isoformat(timespec="seconds") and "earliest journal heading" in why)


def t_tick_history_scan_measurement():
    M = MN()
    with tempfile.TemporaryDirectory() as root:
        path = os.path.join(root, "ticks.jsonl")
        with open(path, "w") as f:
            for i in range(10000):
                f.write(json.dumps({"at": i, "launched": [{"unit": "u%d" % i}]}) + "\n")
        with patch.object(M.json, "loads", wraps=json.loads) as parse:
            first, second = M.pipeline_units(path), M.pipeline_units(path)
        check("scan tick-history measurement preserves all launch identities", first == second == {"u%d" % i for i in range(10000)})
        print("MEASURE scan synthetic ticks=10000 bytes=%d reads=2 JSON parses=%d units=%d" %
              (os.stat(path).st_size, parse.call_count, len(second)))


def t_switched_off_ages_use_page_clock():
    import control
    import pipe_off_end
    from contextlib import ExitStack
    M = MN()
    now = 1_800_000_000.0
    row = {"scope": "mod:Foo", "layer": "owner", "why": "fixture hold", "said": "fixture hold",
           "act": "ct_fixture", "extra": "{}"}
    lf = {"intake": 0, "questions": [], "records": [], "notes": [], "errors": [], "_items": {}}
    stubs = {"time_now": lambda: now, "live_facts": lambda *a, **k: dict(lf, errors=[]),
             "_page_build_provider": lambda: ("codex", "Codex"),
             "_page_steward_provider": lambda: ("codex", "Codex"),
             "read_dispatch": lambda *a: (None, []), "dispatch_pipeline": lambda *a: [],
             "trend": lambda *a, **k: {"state": "unmeasured", "whole_live": [], "whole_errors": {}},
             "bundle_page": lambda *a: None, "monitor_page": lambda: None,
             "door_time": lambda *a: "fixture", "read_concepts": lambda *a: {"count": 0, "names": []},
             "convergence": lambda *a: None}
    with tempfile.TemporaryDirectory() as root, ExitStack() as stack:
        for name, fn in stubs.items(): stack.enter_context(patch.object(M, name, fn))
        stack.enter_context(patch("whole_jobs.fleet_runs", return_value=([], {})))
        stack.enter_context(patch.object(M.MNM, "read_stores", return_value={"records": []}))
        stack.enter_context(patch.object(M.MNM, "safe_section", return_value={"state": "unmeasured"}))
        stack.enter_context(patch.object(M.MR, "default_ctx", return_value={}))
        stack.enter_context(patch.object(M.MR, "read_all", return_value={}))
        stack.enter_context(patch.object(M.MR, "section", return_value=M.MR.off_section("fixture")))
        stack.enter_context(patch.object(control, "switches", return_value=[row]))
        stack.enter_context(patch.object(control, "_q", return_value={"ts": now - 30}))
        ages = []
        for wall in (now, now + 60):
            with patch.object(pipe_off_end.time, "time", return_value=wall):
                d = M._gather(root, live=True)
            ages.append(d["offs"][0]["age"])
        check("clock switched-off ages use the pinned page measurement across a minute", ages == ["0m", "0m"], repr(ages))


@selftest_state()
def t_visit_head_reads_an_empty_exit_as_open():
    """The page's visit headline asks the pipeline's rule for an exit (maturation.read_ingame_exit: an Exit block
    with every key of INGAME_KEYS). On 2026-12-16 LeaningScrub's visit_1/SUMMARY.md held '## Exit' over '(not yet
    written)' while its rehearsals ran, and the headline read 'ended' (RIMMANDRAKE_READ_THE_75_MOD_TICKETS_NOBODY_IS_ON_ANSWER)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("matnow_visit_head", PROG)
    mn = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mn)
    with tempfile.TemporaryDirectory(prefix="visit_head_") as root:
        v = os.path.join(root, "design", "concepts", "FakeMod", "version")
        os.makedirs(os.path.join(v, "in_game", "visit_1"))
        json.dump({"stage": "in_game", "since": "2026-12-13T00:52:00-08:00",
                   "moves": [{"from": "blind_challenge", "to": "in_game", "at": "2026-12-13T00:52:00-08:00"}]},
                  open(os.path.join(v, "stage_record.json"), "w"))
        summ = os.path.join(v, "in_game", "visit_1", "SUMMARY.md")
        now = dt.datetime(2026, 12, 16, 20, 0, tzinfo=dt.timezone.utc).timestamp()
        open(summ, "w").write("# visit 1\n\n## Exit\n\n(not yet written)\n\n## Progress 08:18\n\n- rehearsal 39\n")
        vh = mn.visit_head(root, "FakeMod", [], now)
        check("an Exit heading over '(not yet written)' reads owed, not ended", vh.get("state") == "owed", str(vh))
        open(summ, "w").write("# visit 1\n\n## Exit\n\ningame_rows: {sc_a: pass}\nstrange_open: 0\n"
                              "savegame: FAKE_SAVE\nexit_met: true\n")
        vh = mn.visit_head(root, "FakeMod", [], now)
        check("an Exit block with its four keys reads ended", vh.get("state") == "ended", str(vh))


def main():
    t_visit_head_reads_an_empty_exit_as_open()
    t_switched_off_ages_use_page_clock()
    t_tick_history_scan_measurement()
    t_stage_prose_reader_supports_seed()
    t_gather_refreshes_mod_next_snapshot()
    t_graph_fonts_loaded_once_per_style()
    t_journal_start_computed_only_when_needed()
    t_shared_page_blocks_render_once()
    t_tick_skips_page_readers_without_changing_runs()
    t_versionless_designer_badge_is_measured()
    t_folded_mod_labels_agree()
    if not os.path.exists(PROG):
        check("maturation_now.py exists", False, PROG)
        print("FAILED: 1")
        return 1
    t_unread_owner_queue_stays_unmeasured()
    t_stdout_modes_write_nothing()
    t_selftest_writes_use_disposable_state()
    p1_no_model_no_network()
    d, page = data_of(REPO, live=True), page_of(REPO, live=True)
    p2_every_versioned_mod(d, page)
    p3_intake(d)
    p4_unmeasured()
    p5_planted_changes()
    p5_source_already_at_stage_7()
    p5_stage_words()
    p6_two_runs()
    p6_dispatch_clock()
    p7_disagreement()
    p8_interventions(d, page)
    p9_cycles()
    p9_page_polish()
    p10_reactions()
    p11_unmeasured(page_of(REPO))
    p12_phone()
    p12b_phone_concurrent_save()
    p12c_phone_write_enomem()
    p13_versionless()
    p14_measured_dollars()
    p15_slots()
    p16_clone_line()
    p17_owed_close()
    p18_dense_mod_section(d, page)
    p19_badges()
    p20_a_badge_of_a_mod_with_no_live_run_names_the_next_step_and_who_takes_it()
    p21_a_paused_mod_names_who_acts()
    t_level_ladder_maps_passed_counts_to_badges()
    t_level_count_from_version_passes_folder()
    t_badges_appear_before_mod_names_not_in_prose()
    t_phone_renders_fixed_strike_emoji()
    p22_tick_launch_badges_and_escaped_cards()
    print("FAILED: %d (%s)" % (len(FAILS), ", ".join(FAILS)) if FAILS else "ALL PASS")
    return 1 if FAILS else 0



if __name__ == "__main__":
    sys.exit(main())
