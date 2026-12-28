#!/usr/bin/env python3
"""crystallize_weekly.py - the weekly Crystallize pass runs by itself (RIMMANDRAKE_REVIVE_WEEKLY_CRYSTALLIZE_RAN_31_DAYS_APART).

The pass ran 2026-10-19 and 2026-11-19, 31 days apart, because nothing scheduled it. The Conductor decided on 2026-11-23:
a weekly scheduled run, not a reminder (his card of that day gave the daily improvement pass's work to this pass).
Rule: design/RimMandrake/standing_rulings.md §The weekly Crystallize pass improves the agents. Page:
design/specs/2026-11-25-weekly-crystallize-run/boundary.md.

    crystallize_weekly.py tick [--apply]   rm-crystallize.timer, daily. When this ISO week has no FINAL report and no
                                           good launch, file the week's item (RIMMANDRAKE_RUN_WEEKLY_CRYSTALLIZE_<YYYY>W<WW>)
                                           if it is not on the ledger, and launch it as a detached opus helper with the
                                           brief crystallize_weekly_brief.md. Plan only without --apply. Writes READING.
                                           It first takes the reports that a pass left on the other machine (pull_reports).
    crystallize_weekly.py report WEEK      exit 0 when <conductor>/crystallize_WEEK/CYCLE_REPORT.md holds `Status: FINAL`
                                           (the week item's outcome check), else 1
    crystallize_weekly.py fresh            exit 0 when rm-crystallize.timer is enabled and active AND the newest FINAL
                                           report is of this ISO week or the week before; else 1; 2 could not look
                                           (the repair item's outcome check: the pass runs weekly by itself)

Each tick also runs the weekly card line of the Pre-Design Concepts store (pre_design_concepts.py sweep): once per ISO
week it appends "PRE-DESIGN CONCEPTS: card due" and the due concepts to <conductor>/log.md.

<conductor> is `agent_storage.py rimmandrake`/conductor; RM_CRYSTALLIZE_DIR overrides it (tests).
"""
import argparse
import datetime as DT
import glob
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import time
from pathlib import Path

_SETTINGS_MODULE = str(Path(__file__).resolve().parents[1] / "rimflow")
if _SETTINGS_MODULE not in sys.path:
    sys.path.insert(0, _SETTINGS_MODULE)
from settings_source import settings_path  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(ROOT, "src", "RimMandrake", "rimflow")
TIMER = "rm-crystallize.timer"
ITEM_PREFIX = "RIMMANDRAKE_RUN_WEEKLY_CRYSTALLIZE_"
FINAL_RX = re.compile(r"^Status: FINAL\b", re.M)
TERMINAL = ("done", "dropped", "superseded")
sys.path.insert(0, HERE)
import time_budget  # noqa: E402
sys.path.insert(0, RIMFLOW)
import fulltext  # noqa: E402
import host_guard  # noqa: E402  how the other machine is reached (SSH_TARGETS)
import pre_design_concepts as PDC  # noqa: E402  the weekly card line of the Pre-Design Concepts store

CONCEPTS_STORE = PDC.STORE      # the store the weekly card line reads (tests point it elsewhere)

LAUNCH_TIMEOUT_S = time_budget.LAUNCH_S     # hang guard on one `cli.py file` or `detached_helper.py launch`
# budget: danger=a spend-capped pass relaunched without end; one continuation after a cap stop, then the week waits for
# a hand (detached_helper --continue-on-cap)
CONTINUE_ON_CAP = 1


def storage():
    if os.environ.get("RM_CRYSTALLIZE_DIR"):
        return os.environ["RM_CRYSTALLIZE_DIR"]
    helper = os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")
    r = subprocess.run([sys.executable, helper, "rimmandrake"], capture_output=True, text=True, timeout=60)
    root = (r.stdout or "").strip()
    if r.returncode or not root:
        raise SystemExit("crystallize_weekly: agent_storage.py rimmandrake gave no root (rc %s): %s"
                         % (r.returncode, (r.stderr or "").strip()))
    return os.path.join(root, "conductor")


def reading_dir(conductor):
    return os.path.join(os.path.dirname(conductor.rstrip("/")), "crystallize_weekly")


def week_of(day):
    y, w, _ = day.isocalendar()
    return "%dW%02d" % (y, w)


def monday(week):
    m = re.fullmatch(r"(\d{4})W(\d{2})", week)
    if not m:
        raise ValueError("not a week: %r" % week)
    return DT.date.fromisocalendar(int(m.group(1)), int(m.group(2)), 1)


def item_id(week):
    return ITEM_PREFIX + week


def reports(conductor):
    """-> [(week, path, final)] for every crystallize_<week>/CYCLE_REPORT.md, oldest week first."""
    out = []
    for p in glob.glob(os.path.join(conductor, "crystallize_*", "CYCLE_REPORT.md")):
        week = os.path.basename(os.path.dirname(p))[len("crystallize_"):]
        try:
            monday(week)
            with open(p, encoding="utf-8", errors="replace") as f:
                final = bool(FINAL_RX.search(f.read()))
        except (ValueError, OSError):
            continue
        out.append((week, p, final))
    return sorted(out, key=lambda r: monday(r[0]))


REPORT_NAME = re.compile(r"(?:\./)?(crystallize_\d{4}W\d{2})/CYCLE_REPORT\.md")
PULL_CMD = ('cd "$(python3 ~/dev/Lodestar/bin/lib/agent_storage.py rimmandrake)/conductor" && '
            "tar -cf - crystallize_*/CYCLE_REPORT.md")


def pull_reports(conductor, runner=subprocess.run):
    """Take the reports that a pass left on another machine (the launch goes to the machine with room, the report stays
    there). A missing or unfinished report here is written; a FINAL one here stays. -> a line for the reading; a machine
    that cannot be read is `could not look: ...`, and the tick goes on with the reports it has."""
    said = []
    for machine, target in sorted(host_guard.SSH_TARGETS.items()):
        try:
            r = runner(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", target, PULL_CMD], capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=LAUNCH_TIMEOUT_S)
            if r.returncode:
                said.append("could not look: %s: %s" % (machine, (r.stderr or b"").decode("utf-8", "replace").strip()))
                continue
            took = []
            with tarfile.open(fileobj=io.BytesIO(r.stdout)) as t:
                for m in t:
                    ok = REPORT_NAME.fullmatch(m.name)
                    if not ok or not m.isfile():
                        continue
                    dst = os.path.join(conductor, ok.group(1), "CYCLE_REPORT.md")
                    if os.path.exists(dst):
                        with open(dst, encoding="utf-8", errors="replace") as f:
                            if FINAL_RX.search(f.read()):
                                continue
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst + ".tmp", "wb") as f:
                        f.write(t.extractfile(m).read())
                    os.replace(dst + ".tmp", dst)
                    took.append(ok.group(1))
            said.append("%s: took %s" % (machine, ", ".join(took) or "nothing new"))
        except (OSError, subprocess.TimeoutExpired, tarfile.TarError) as e:
            said.append("could not look: %s: %s" % (machine, e))
    return "; ".join(said) or "no other machine"


def newest_final(conductor, before=None):
    rs = [r for r in reports(conductor) if r[2] and (before is None or monday(r[0]) < monday(before))]
    return rs[-1] if rs else None


def decide(week, final_this_week, state, launched_this_week):
    """Pure. -> (act, why). act: none | file+launch | launch."""
    if final_this_week:
        return "none", "the %s report is FINAL" % week
    if state in TERMINAL:
        return "none", "%s is %s" % (item_id(week), state)
    if launched_this_week:
        return "none", "%s was launched this week; the detached run owns it (finish, continuation)" % item_id(week)
    return ("file+launch" if state is None else "launch"), "no FINAL report for %s" % week


def item_state(iid):
    sys.path.insert(0, RIMFLOW)
    import model
    w = model.replay(model.read())
    it = w.items.get(iid)
    return getattr(it, "state", None) if it else None


def history(rdir):
    try:
        with open(os.path.join(rdir, "history.jsonl"), encoding="utf-8") as f:
            return [json.loads(ln) for ln in f if ln.strip()]
    except (OSError, ValueError):
        return []


def record(rdir, rec):
    os.makedirs(rdir, exist_ok=True)
    tmp = os.path.join(rdir, "last.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1)
    os.replace(tmp, os.path.join(rdir, "last.json"))
    with open(os.path.join(rdir, "history.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def brief(week, conductor, prev):
    with open(os.path.join(HERE, "crystallize_weekly_brief.md"), encoding="utf-8") as f:
        text = f.read()
    folder = os.path.join(conductor, "crystallize_" + week)
    return (text.replace("{WEEK}", week).replace("{ITEM}", item_id(week)).replace("{FOLDER}", folder)
            .replace("{PREV}", prev[1] if prev else "none: no earlier FINAL report in %s" % conductor)
            .replace("{PREV_WEEK}", prev[0] if prev else "none"))


def opus_cap():
    import control_settings as S
    return S.setting("ticket_lane.opus_cap_usd")     # the one runaway-spend cap of an opus helper; its danger is doc'd there


def run(argv):
    r = subprocess.run(argv, capture_output=True, text=True, timeout=LAUNCH_TIMEOUT_S, stdin=subprocess.DEVNULL, cwd=ROOT)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def tick(apply, now=None):
    now = now or DT.datetime.now()
    conductor = storage()
    rdir = reading_dir(conductor)
    week = week_of(now.date())
    iid = item_id(week)
    pulled = pull_reports(conductor) if apply else "a plan pulls nothing"
    final = any(w == week and fin for w, _, fin in reports(conductor))
    state = item_state(iid)
    launched = any(h.get("week") == week and h.get("act") in ("launch", "file+launch") and h.get("ok")
                   for h in history(rdir))
    act, why = decide(week, final, state, launched)
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "week": week, "item": iid, "state": state,
           "act": act, "why": why, "apply": apply, "ok": True, "out": "", "pulled": pulled}
    rec["concepts"] = concepts_card(conductor, apply, now)
    if act != "none" and apply:
        prev = newest_final(conductor, before=week)
        out = []
        if act == "file+launch":
            rc, o = run([sys.executable, os.path.join(RIMFLOW, "cli.py"), "file", iid, "--for", "BENCH",
                         "--title", "Run the weekly Crystallize pass of %s: improve the role files and skills on the "
                                    "evidence since the last pass, carry the skill and tool proposals, write the report"
                                    % week,
                         "--effect", "cmd:python3 src/RimMandrake/Utils/crystallize_weekly.py report %s" % week,
                         "--seat", "BENCH", "--why", "rm-crystallize.timer: the week has no Crystallize report",
                         "--publish"])
            out.append(fulltext.fit(o, 600, tail=True))
            if rc:
                rec.update(ok=False, out="\n".join(out), rc=rc)
                record(rdir, rec)
                print(json.dumps(rec))
                return 1
        bdir = os.path.join(rdir, "briefs")
        os.makedirs(bdir, exist_ok=True)
        bpath = os.path.join(bdir, "%s-%d.md" % (iid, int(time.time())))
        with open(bpath, "w", encoding="utf-8") as f:
            f.write(brief(week, conductor, prev))
        rc, o = run([sys.executable, os.path.join(RIMFLOW, "detached_helper.py"), "launch", "--by-program",
                     "crystallize_weekly", "--seat", "BENCH", "--item", iid, "--brief-file", bpath, "--model", "opus",
                     "--budget-usd", "%g" % opus_cap(), "--continue-on-cap", str(CONTINUE_ON_CAP)])
        out.append(fulltext.fit(o, 600, tail=True))
        m = re.search(r"^DETACHED (\S+)", o, re.M)
        rec.update(ok=rc == 0, rc=rc, out="\n".join(out), brief=bpath, unit=m.group(1) if m else None)
    if apply:
        record(rdir, rec)
    print(json.dumps(rec))
    return 0 if rec["ok"] else 1


def concepts_card(conductor, apply, now):
    """The Pre-Design Concepts card line, once per ISO week (pre_design_concepts.sweep; design/specs/
    2026-11-26-pre-design-concepts/boundary.md). Its failure is named here and never stops the Crystallize tick."""
    try:
        return PDC.sweep(CONCEPTS_STORE, conductor, apply, now)[1].get("act")
    except Exception as e:      # noqa: BLE001  the tick's own work goes on; the reading names the failure
        return "failed: %s: %s" % (e.__class__.__name__, e)


def timer_on():
    """-> (enabled and active, text), or (None, cause) when systemctl cannot be read."""
    try:
        en = subprocess.run(["systemctl", "--user", "is-enabled", TIMER], capture_output=True, text=True, timeout=60)
        ac = subprocess.run(["systemctl", "--user", "is-active", TIMER], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "systemctl: %s" % e
    e, a = en.stdout.strip(), ac.stdout.strip()
    if not e and not a:
        return None, "systemctl gave nothing: %s" % (en.stderr or ac.stderr).strip()
    return e in ("enabled", "enabled-runtime") and a == "active", "%s is %s/%s" % (TIMER, e or "?", a or "?")


def fresh(now=None, timer=timer_on):
    today = (now or DT.datetime.now()).date()
    conductor = storage()
    on, ttext = timer()
    if on is None:
        print("COULD NOT LOOK: " + ttext)
        return 2
    nf = newest_final(conductor)
    current = monday(week_of(today))
    due = current - DT.timedelta(days=7)
    ok_report = nf is not None and due <= monday(nf[0]) <= current
    rtext = ("newest FINAL report %s (%s)" % (nf[0], nf[1]) if nf else "no FINAL report in %s" % conductor)
    print("%s: %s; %s; needs a FINAL report of %s or %s" % ("HOLDS" if on and ok_report else "FAILS", ttext, rtext,
                                                                week_of(due), week_of(current)))
    return 0 if on and ok_report else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tick")
    t.add_argument("--apply", action="store_true")
    r = sub.add_parser("report")
    r.add_argument("week")
    sub.add_parser("fresh")
    a = ap.parse_args(argv)
    if a.cmd == "tick":
        return tick(a.apply)
    if a.cmd == "report":
        conductor = storage()
        hit = [x for x in reports(conductor) if x[0] == a.week and x[2]]
        print(("FINAL: %s" % hit[0][1]) if hit else "no FINAL report for %s in %s" % (a.week, conductor))
        return 0 if hit else 1
    return fresh()


if __name__ == "__main__":
    sys.exit(main())
