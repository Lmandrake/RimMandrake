#!/usr/bin/env python3
"""restart_reconcile: every goodbye or restart request ends in restart_verified or a told incident (CK3 in
design/RimMandrake/operating_requirements_2026-11-01.md, RESTART_JOIN_BUILD_EVERY_GOODBYE_ENDS).

Why it is a separate program: on 2026-11-01 two goodbyes were cancelled by a peer message and nobody heard. Each past fix
sat on the code path that dropped them, so this one trusts nothing there. No AI; the metronome raise phase runs it
(every beat, below); it imports the Dispatcher's readers but never runs a tick and never tells through it.

A REQUEST is any of, joined on seat and time:
  <dispatcher state>/restart/<SEAT>.request.json   written by the seat, whether or not any tick ever read it
  <dispatcher state>/restart/done/*.request.json   a request the Dispatcher took
  journal.jsonl restart_request                    including the ones the Dispatcher started itself
  his whole-message goodbye in a seat's transcript (a seat with goodbye_phrases), read by byte cursor: a window that
                                                   never ran `seat_restart.py request` leaves only this
It ENDS at the first journal restart_verified of that seat at or after it. A restart_cancel ends nothing: that is the
fault. The one exception is a cancel of a request the Dispatcher started itself, which asked nobody ("no restart owed").

An unmatched request alarms restart_reconcile_pass_s + restart_reconcile_slack_s before restart_reconcile_s, so the told
incident lands INSIDE restart_reconcile_s (a verified restart takes ~250 s, journal 2026-10-30..11-01). A request held
for its helpers (deferred, Dispatcher-started, or the Dispatcher still journalling restart_hold or a fresh kill) really takes up to 64
min, so it gets restart_reconcile_held_s from the same file until a cancel takes that away; a goodbye gets it too once
the Dispatcher took it (a request file or a journal row: 2026-12-01, a goodbye deferred for a helper and an unpublished
shard ran 9 min, false alarm at 473 s, OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY), but one only in a transcript never. A hold
line only lengthens a bound that still ends: a dropped request stops producing them. "Still journalling" means a hold
within restart_reconcile_hold_fresh_s: a tick stamps its lines at its start and writes them as it acts, so a slow tick
leaves none on disk for its whole length (3 m 56 s on 2026-11-01: a false alarm at 615 s, OPS_RESTART_UNSTICK_FOUNDRY_HDDT).
A request is lost only when it shows no progress: a fresh window of the seat, relaunched at or after it (journal
restart_relaunched), that is alive and wrote a transcript record within the fire time keeps it off the due list however
long its first turn runs (1,176 s on 2026-11-28: a false alarm at 445 s, OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY). A fresh
window that is silent for the fire time, or gone, or never relaunched, is due as before (window_progress, join).

One open incident per seat, so one outage is one alarm; later requests join it, and a verified restart closes it.
Told, in order, none through the Dispatcher: the Conductor log, the seat's doorbell if armed and free, one fixed ledger
item per seat for BENCH (OPS_ alarm items launch Operations), reopened on a repeat. The pass writes
ops_watch/restart_reconcile.json whatever it finds; deadman_check holds that file to its age. An unreadable journal or
transcript is an incident on the pseudo-seat JOURNAL or TRANSCRIPT, never silence.

    python3 src/RimMandrake/Utils/restart_reconcile.py run [--no-file] [--metronome-gen G]

Since OPS_METRONOME_MIGRATE_CLOCKS_FENCED the pass runs as the metronome's raise phase (metronome_phases.json, `owns`
rm-restart-reconcile.timer), every beat, with --metronome-gen {gen}. Ownership fencing: with a generation the pass
acts (tells, files, saves) only while metronome.may_act("raise", G) holds, checked at its start, before filing and
before saving; without one, a run refuses while the table names an owner, so an old timer run already going when the
cutover landed cannot write over the beat's. A beat (60 s) is shorter than restart_reconcile_pass_s, so every bound
below still holds.
"""
import argparse
import fcntl
import glob
import json
import os
import sys
import time
from pathlib import Path

_SETTINGS_MODULE = str(Path(__file__).resolve().parent.parent / "rimflow")
if _SETTINGS_MODULE not in sys.path:
    sys.path.insert(0, _SETTINGS_MODULE)
from settings_source import settings_path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
import doorbell  # noqa: E402
from enomem_read import read_file  # noqa: E402
import goodbye_phrase as GP  # noqa: E402
import metronome  # noqa: E402
import ops_watch as OW  # noqa: E402
import seat_restart as SR  # noqa: E402

SCHEDULE = HERE.parent / "rimflow" / "dispatcher_schedule.json"
RULES = HERE / "ops_watch_rules.json"
KEYS = ("restart_reconcile_s", "restart_reconcile_held_s", "restart_reconcile_hold_fresh_s", "restart_reconcile_pass_s",
        "restart_reconcile_slack_s", "restart_reconcile_lookback_s")
JOURNAL_SEAT = "JOURNAL"
TRANSCRIPT_SEAT = "TRANSCRIPT"
OLD_TIMER = "rm-restart-reconcile.timer"
PHASE = "raise"
EXIT_FENCED = 3
STUCK_PASSES = 3                 # a torn tail clears by the next pass; three in a row is a transcript we cannot read


def limits(sch):
    """-> the thresholds. A missing or senseless one fails loudly by name: no default stands in for a limit."""
    out = {}
    for k in KEYS:
        v = sch.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0:
            raise ValueError("dispatcher_schedule.json: %s is %r" % (k, v))
        out[k] = v
    if out["restart_reconcile_pass_s"] + out["restart_reconcile_slack_s"] >= out["restart_reconcile_s"]:
        raise ValueError("dispatcher_schedule.json: pass + slack leaves no time inside restart_reconcile_s")
    return out


def _restart_rows(stream):
    rows = []
    for line in stream:
        if '"restart_' not in line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("do") in ("restart_request", "restart_cancel", "restart_verified", "restart_hold", "restart_kill",
                             "restart_relaunched"):
            rows.append(row)
    return rows


def read_journal(root):
    """-> ([rows of restart_request, _cancel, _verified, _hold, _kill, _relaunched], None) | ([], why). A torn line is skipped: the
    Dispatcher may be mid-write. An unreadable file is not an empty one."""
    p = os.path.join(root, "journal.jsonl")
    try:
        return read_file(p, _restart_rows), None
    except OSError as e:
        return [], "%s: %s" % (p, e)


def _file_row(rec, source, seat=None):
    ts = rec.get("ts") if isinstance(rec, dict) else None
    seat = (rec.get("seat") if isinstance(rec, dict) else None) or seat
    if not seat or not isinstance(ts, (int, float)) or isinstance(ts, bool):
        return None
    return {"seat": seat, "ts": float(ts), "source": source, "reason": str(rec.get("reason") or ""),
            "held": rec.get("deferred") is True}


def read_requests(root):
    """-> rows of the request files, pending and taken. A file that does not parse names its seat and counts as written
    now: it is a request nobody can read."""
    d = SR.restart_dir(root)
    out = []
    for src, pat in (("pending", "*.request.json"), ("done", os.path.join("done", "*.request.json"))):
        for p in glob.glob(os.path.join(d, pat)):
            seat = os.path.basename(p).split(".")[0].split("-")[0]
            row = _file_row(SR._read_json(p), src, seat)
            if row is None:
                try:
                    row = {"seat": seat, "ts": os.path.getmtime(p), "source": src, "reason": "unreadable request file",
                           "held": False}
                except OSError:
                    continue
            out.append(row)
    return out


def read_goodbyes(sch, cursors, now, lookback, stuck=None):
    """-> rows of his whole-message goodbyes in each goodbye seat's transcripts newer than lookback; cursors advance past
    complete records only. Never the code path: this reads what he typed, not what any window did about it."""
    out = []
    keep = {}
    peers = SR.peer_names(sch)
    for seat, cfg in (sch.get("seat_restart", {}).get("seats") or {}).items():
        phr = GP.phrases(cfg, default=())
        clone = (sch.get("seats", {}).get(seat) or {}).get("clone")
        if not phr or not clone:
            continue
        d = os.path.join(SR.claude_home(), "projects", SR.re.sub(r"[^A-Za-z0-9]", "-", clone))
        for p in glob.glob(os.path.join(d, "*.jsonl")):
            try:
                if os.path.getmtime(p) < now - lookback:
                    continue
            except OSError:
                continue
            pos = cursors.get(p, 0)
            try:
                for r, end in SR.scan_records(p, pos):
                    pos = end
                    if r.get("type") == "user" and SR._is_human_input(r, peers) and GP.is_goodbye(SR._text(r), phr):
                        ts = SR._ts(r.get("timestamp"))
                        if ts is not None:
                            out.append({"seat": seat, "ts": ts, "source": "transcript", "reason": "goodbye",
                                        "held": False})
                if stuck is not None:
                    stuck.pop(p, None)
            except (OSError, SR.Malformed):      # a record still being written: read from here next pass
                if stuck is not None:
                    stuck[p] = stuck.get(p, 0) + 1
            keep[p] = pos
    cursors.clear()
    cursors.update(keep)
    return out


def row_key(seat, ts):
    return "%s:%.2f" % (seat, ts)


def window_progress(sch, seat, session_id):
    """-> the time of the newest transcript record of the fresh window `session_id` of `seat` while that window is alive,
    else None (no session file names it, the window is gone, or its transcript has no reading). The readers are
    seat_restart's own (window_alive, transcript_for, tx_summary): the ones that write restart_verified's evidence."""
    if not session_id:
        return None
    cfg = {"clone": (sch.get("seats", {}).get(seat) or {}).get("clone")}
    for p in glob.glob(os.path.join(SR.claude_home(), "sessions", "*.json")):
        sf = SR._read_json(p) or {}
        if sf.get("sessionId") != session_id:
            continue
        if not SR.window_alive(sf):
            continue
        tx = SR.tx_summary(SR.transcript_for(sf, cfg) or "")
        if tx and tx.get("last_at") is not None:
            return tx["last_at"]
    return None


def join(rows, journal, now, lim, armed_at, told=(), progress=None):
    """Pure. -> [unmatched requests due now, oldest first]. rows: request rows (files, goodbyes). journal: read_journal.
    A row older than armed_at or the lookback is history; what was unmatched then is not this pass's to say. told: keys
    already alarmed. A later hold or kill does not un-alarm one: only restart_verified ends it. progress(seat, session_id)
    -> the newest record time of that fresh window while it is alive, or None (window_progress): a request with a fresh
    window relaunched after it that wrote within the fire time is not due, however long its first turn
    (OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY, 2026-11-28: a first turn of 1,176 s read as an outage at 445 s)."""
    epoch = OW.epoch
    fire = lim["restart_reconcile_s"] - lim["restart_reconcile_pass_s"] - lim["restart_reconcile_slack_s"]
    held = lim["restart_reconcile_held_s"]
    merged = {}

    def add(r):
        if r["ts"] < armed_at or r["ts"] < now - lim["restart_reconcile_lookback_s"] or r["ts"] > now:
            return
        k = (r["seat"], round(r["ts"], 2))
        m = merged.setdefault(k, dict(r, sources=[]))
        m["sources"].append(r["source"])
        m["held"] = m["held"] or r["held"]
        m["synthetic"] = m.get("synthetic") or r.get("synthetic", False)
        m["goodbye"] = m.get("goodbye") or "goodbye" in r["reason"].lower()
    for r in rows:
        add(r)
    verified, cancels, holds, kills, relaunched = {}, {}, {}, {}, {}
    for j in journal:
        t = epoch(j.get("at"))
        if t is None or not j.get("seat"):
            continue
        if j["do"] == "restart_verified":
            verified.setdefault(j["seat"], []).append(t)
        elif j["do"] == "restart_cancel":
            cancels.setdefault(j["seat"], []).append(t)
        elif j["do"] == "restart_hold":
            holds[j["seat"]] = max(t, holds.get(j["seat"], 0))
        elif j["do"] in ("restart_kill", "restart_relaunched"):
            kills[j["seat"]] = max(t, kills.get(j["seat"], 0))
            if j["do"] == "restart_relaunched" and j.get("session_id"):
                relaunched.setdefault(j["seat"], []).append((t, j["session_id"]))
        elif not str(j.get("result") or "").startswith("would"):     # a dry run asked for nothing
            why = str(j.get("why") or "")
            synth = str(j.get("result") or "").startswith("started by the Dispatcher")
            ts = j.get("req_ts")
            add({"seat": j["seat"], "ts": float(ts) if isinstance(ts, (int, float)) else t, "source": "journal",
                 "reason": why, "held": synth or why.startswith("DEFERRED"), "synthetic": synth})
    seen = {}

    def writing(seat, ts):
        """A fresh window relaunched at or after the request is alive and wrote within the fire time."""
        for t, sid in sorted(relaunched.get(seat, ()), reverse=True):
            if t < ts - 1:
                break
            if sid not in seen:
                seen[sid] = progress(seat, sid)
            last = seen[sid]
            if last is not None and last >= ts and now - last < fire:
                return True
        return False
    out = []
    for m in sorted(merged.values(), key=lambda x: x["ts"]):
        ts = m["ts"]
        if any(v >= ts for v in verified.get(m["seat"], ())):
            continue
        cancelled = [c for c in cancels.get(m["seat"], ()) if c >= ts - 1]
        if cancelled and m.get("synthetic"):
            continue                     # the Dispatcher withdrew its own: nobody asked, nothing is owed
        holding = now - holds.get(m["seat"], 0) <= lim["restart_reconcile_hold_fresh_s"] \
            or now - kills.get(m["seat"], 0) <= fire      # killed: the relaunch has the ordinary time to verify
        # a goodbye only in the transcript was never taken by the Dispatcher: a hold of the seat is another request's
        taken = any(src != "transcript" for src in m["sources"])
        eligible_for_hold = (m["held"] or holding) and (taken or not m["goodbye"])
        cancelled_held_goodbye = cancelled and m["goodbye"] and eligible_for_hold
        limit = held if eligible_for_hold and not cancelled else fire
        key = row_key(m["seat"], ts)
        if cancelled_held_goodbye or now - ts >= limit or key in told:
            if not cancelled_held_goodbye and key not in told and progress and writing(m["seat"], ts):
                continue                 # progress, not an outage: the fresh window is alive and writing
            m["age_s"] = int(now - ts)
            m["cancelled"] = bool(cancelled)
            out.append(m)
    return out


def item_name(seat):
    base = "OPS_RESTART_UNSTICK_%s" % seat
    return "%s_%s" % (base, OW.alarm_twist(base))


def title_of(seat, rows):
    r = rows[0]
    how = "cancelled" if r.get("cancelled") else "no restart_verified"
    return "Restart request of %s unmatched %d s (%s): %s" % (seat, r.get("age_s", 0), how, r.get("reason", ""))


def seat_log(sch, seat):
    cfg = (sch.get("seat_restart", {}).get("seats") or {}).get(seat) or {}
    return cfg.get("seat_log") or (sch.get("seat_restart", {}).get("seats", {}).get("BENCH") or {}).get("seat_log")


def tell_log(sch, seat, line):
    """The Conductor's log: it reads this at wake and it needs no Dispatcher, ledger or filer alive."""
    p = seat_log(sch, "BENCH")
    if not p:
        return "no Conductor log in the schedule"
    try:
        with open(p, "a", encoding="utf-8") as f:
            f.write("\n- restart_reconcile (%s): %s\n" % (OW.iso(time.time()), line))
        return None
    except OSError as e:
        return str(e)


def tell_seat(root, seat, line, now):
    """Ring the seat's own doorbell. Only an armed window with nothing waiting: a ring nobody takes would hold the
    Dispatcher's next kill, and the Dispatcher's own ring is not ours to overwrite."""
    if not SR._read_json(doorbell.armed_path(seat, root)) or os.path.exists(doorbell.inbox_path(seat, root)):
        return False
    doorbell._write_json_atomic(doorbell.inbox_path(seat, root), {
        "seat": seat, "ring_id": "restart_reconcile-%d" % now, "message": line, "rung_at": now, "session_id": None})
    return True


def run_pass(now, root, sch, state, filer, out_dir, progress=None):
    """One pass. state: the saved dict, updated in place. filer(todo, conf) as ops_watch.real_filer, or None.
    progress: join's reader of a fresh window (default window_progress, the real session files and transcript)."""
    lim = limits(sch)
    state.setdefault("armed_at", now)
    cursors = state.setdefault("cursors", {})
    open_ = state.setdefault("open", {})
    filed = state.setdefault("filed", {})
    journal, blind = read_journal(root)
    stuck = state.setdefault("stuck", {})
    rows = read_requests(root) + read_goodbyes(sch, cursors, now, lim["restart_reconcile_lookback_s"], stuck)
    state["goodbyes"] = [g for g in state.get("goodbyes", []) + [r for r in rows if r["source"] == "transcript"]
                         if g["ts"] >= now - lim["restart_reconcile_lookback_s"]]
    rows = [r for r in rows if r["source"] != "transcript"] + state["goodbyes"]
    told = {k for cur in open_.values() for k in cur.get("keys", ())}
    due = join(rows, journal, now, lim, state["armed_at"], told,
               progress=progress or (lambda seat, sid: window_progress(sch, seat, sid)))
    by = {}
    for m in due:
        by.setdefault(m["seat"], []).append(m)
    if blind:
        by[JOURNAL_SEAT] = [{"seat": JOURNAL_SEAT, "age_s": 0, "reason": blind}]
    bad = sorted(p for p, n in stuck.items() if n >= STUCK_PASSES)
    if bad:                              # a goodbye behind this line cannot be read: silence here would be a false clean
        by[TRANSCRIPT_SEAT] = [{"seat": TRANSCRIPT_SEAT, "age_s": 0, "reason": "unreadable: " + bad[0]}]
    todo = []
    for seat in sorted(set(by) | set(open_)):
        cur = open_.get(seat)
        if seat not in by:
            if cur:
                note = "restart_reconcile: closed at %s, the seat verified a restart or the request aged out" % OW.iso(now)
                if cur.get("filed"):
                    todo.append({"note_only": True, "item": cur["name"], "name": "note:" + seat, "text": note})
                tell_log(sch, seat, "%s: incident closed" % seat)
                del open_[seat]
            continue
        if not cur:
            title = title_of(seat, by[seat])
            cur = open_[seat] = {"since": OW.iso(now), "name": item_name(seat), "title": title, "filed": False,
                                 "told": {"log": tell_log(sch, seat, title) or "ok",
                                          "doorbell": seat not in (JOURNAL_SEAT, TRANSCRIPT_SEAT) and tell_seat(
                                              root, seat, title + ". Ask for it again or say why not.", now)}}
        cur["rows"] = len(by[seat])
        cur["keys"] = sorted(set(cur.get("keys", ())) | {row_key(m["seat"], m["ts"]) for m in by[seat] if "ts" in m})
        if cur["told"]["log"] != "ok":   # the Conductor's line is owed until it lands
            cur["told"]["log"] = tell_log(sch, seat, cur["title"]) or "ok"
        if not cur.get("filed"):
            todo.append({"aid": "restart_reconcile:" + seat, "name": cur["name"], "title": cur["title"], "seat": seat,
                         "reopen": cur["name"] in filed})
    if todo and filer:
        conf = OW.alarm_conf(json.loads(Path(settings_path(RULES)).read_text(encoding="utf-8")))
        conf["for"] = "BENCH"
        try:
            res = filer(todo, conf)
        except Exception as e:  # noqa: BLE001 - a filing outage retries next pass; the log line is already out
            res = {a["name"]: "%s: %s" % (type(e).__name__, str(e)) for a in todo}
        for a in todo:
            err = res.get(a["name"], "no answer from the filer")
            seat = a.get("seat")
            if seat in open_:
                open_[seat]["error"] = err
                if err is None:
                    open_[seat]["filed"] = True
                    filed[a["name"]] = OW.iso(now)
                elif not a["reopen"]:
                    filed.setdefault(a["name"], None)   # a spawn that failed may mean it exists: the next try reopens
    line = "%d request(s) read, %d unmatched, %d incident(s) open" % (len(rows), len(due), len(open_))
    report = {"t": now, "at": OW.iso(now), "line": line, "journal": blind or "read", "armed_at": state["armed_at"],
              "open": open_, "unmatched": due}
    OW_atomic(Path(out_dir) / "restart_reconcile.json", report)
    return report


def OW_atomic(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(obj, indent=1, sort_keys=True))
        f.flush()
        os.fsync(f.fileno())    # without it a crash of the machine leaves the renamed file full of NUL bytes
    os.replace(tmp, path)


def main(argv=None, filer=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--no-file", action="store_true", help="read and report; tell nobody, file nothing, save nothing")
    ap.add_argument("--metronome-gen", type=int, help="the metronome's ownership generation (its raise phase)")
    a = ap.parse_args(argv)
    if a.metronome_gen is None and not a.no_file:
        owner = metronome.owner_of(OLD_TIMER)
        if owner:
            print("restart_reconcile: the metronome's %s phase owns this clock; a run without --metronome-gen acts "
                  "nothing" % owner)
            return 0
    mdir = metronome.state_dir(os.environ.get("METRONOME_DIR"))

    def still_owner(what):
        if a.metronome_gen is None:
            return True
        ok, why = metronome.may_act(mdir, PHASE, a.metronome_gen)
        if not ok:
            print("restart_reconcile: fenced before %s: %s" % (what, why))
        return ok
    d = OW.ops_dir()
    d.mkdir(parents=True, exist_ok=True)
    sp = d / "restart_reconcile_state.json"
    with open(d / "restart_reconcile.lock", "w") as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("restart_reconcile: another pass is running")
            return 0
        saved = OW.read_json(sp) if sp.exists() else {}
        if not isinstance(saved, dict):
            # a crash of the machine leaves this file full of NUL bytes. Refusing here stopped every pass from Dec 25 to
            # Dec 28, 2026 and nobody was told of a lost restart; the open incidents are in the ledger, so start anew.
            aside = sp.with_name(sp.name + ".unreadable-%d" % time.time())
            os.replace(sp, aside)
            print("restart_reconcile: %s was unreadable, kept as %s; this pass starts a new state" % (sp, aside.name))
            saved = {}
        sched_override = os.environ.get("RM_RESTART_RECONCILE_SCHEDULE")
        if sched_override or Path(SCHEDULE).resolve() != (HERE.parent / "rimflow" / "dispatcher_schedule.json").resolve():
            sch = json.loads(Path(settings_path(sched_override or SCHEDULE)).read_text(encoding="utf-8"))
        else:
            import dispatcher as D
            sch = D.load_schedule()
        if a.no_file:
            lim = limits(sch)
            rows = read_requests(doorbell.state_dir())
            print(json.dumps(join(rows, read_journal(doorbell.state_dir())[0], time.time(), lim,
                                  saved.get("armed_at", time.time() - lim["restart_reconcile_lookback_s"]),
                                  progress=lambda seat, sid: window_progress(sch, seat, sid)), indent=1))
            return 0
        if not still_owner("the pass"):
            return EXIT_FENCED
        real = filer or OW.real_filer

        def fenced_filer(todo, conf):
            if not still_owner("filing"):
                raise RuntimeError("fenced: the metronome generation moved on")
            return real(todo, conf)
        rep = run_pass(time.time(), doorbell.state_dir(), sch, saved, fenced_filer, d)
        if not still_owner("saving"):
            return EXIT_FENCED
        OW_atomic(sp, saved)
    print("restart_reconcile: " + rep["line"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
