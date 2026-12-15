#!/usr/bin/env python3
"""judge_malformed_stop.py: a judge whose verdict is malformed twice alerts the Conductor at once and is not asked again.

Ruling (the user, 2026-12-14): "A judge emitting malformed results should alert the conductor immediately. That's a major
fault." Page: design/specs/2026-12-14-judge-loop-preflight/boundary.md (§A twice-malformed judge). Test:
selftest_judge_malformed_alert.py.

Danger: a judge that always answers malformed ended its loop as `wait` (judge_beside.HarnessFault), which spends no trial and
starts a fresh look, so the same judge was asked again on every fresh look until the stage's spend stop, and nobody was told.

record() writes one stop and one NEEDS CONDUCTOR line. open_stops() is what a look reads before it starts; lift() is the
Conductor's act. A stop is a line of the file `malformed_stops.jsonl` in the look store; the file is append-only, a lift is a
line, and no line is ever rewritten.

    python3 src/RimMandrake/rimflow/judge_malformed_stop.py show [--all]
    python3 src/RimMandrake/rimflow/judge_beside.py lift <id> --why "<why the judge's form is right now>"   (this file's `lift` is the same act)
"""
import argparse
import fcntl
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "Utils")]

FILE = "malformed_stops.jsonl"
ANSWER_CHARS = 300      # the part of each malformed answer that the Conductor's line carries
LIFT = "python3 src/RimMandrake/rimflow/judge_beside.py lift %s --why \"<why the judge's form is right now>\""


def _store(store=None):
    if store:
        return store
    import judge_beside as JB
    return JB.look_store()


def path(store=None):
    return os.path.join(_store(store), FILE)


class TestWroteRealStore(OSError):
    """A test process tried to write a stop to the real look store."""


def _refuse_if_test(store=None):
    """A test process never writes a stop to the real look store (the way conductor_log_guard keeps it from the real Conductor
    log): a stop there would refuse a real judge. Any other store, and any other process, passes."""
    import test_process
    import detached_helper as DH
    real = os.path.join(DH.state_dir(), "judge_looks")
    if test_process.under_test() and os.path.realpath(_store(store)) == os.path.realpath(real):
        raise TestWroteRealStore("a test process may not write a stop to the real look store: point RM_CARDS_LOOK_STORE at a "
                                 "temporary folder: %s" % real)


def _events(store=None):
    """-> every event of the file. A missing file is no stop (an empty list); a line that cannot be read raises ValueError, never
    reads as 'no stop': a store that cannot be read must not let a stopped judge be asked again."""
    try:
        with open(path(store), encoding="utf-8") as fh:
            lines = [ln for ln in fh.read().splitlines() if ln.strip()]
    except FileNotFoundError:
        return []
    out = []
    for n, ln in enumerate(lines, 1):
        try:
            ev = json.loads(ln)
        except ValueError as exc:
            raise ValueError("%s line %d cannot be read: %s" % (path(store), n, exc)) from exc
        if not isinstance(ev, dict):
            raise ValueError("%s line %d is not an object" % (path(store), n))
        out.append(ev)
    return out


def _append(ev, store=None):
    _refuse_if_test(store)
    p = path(store)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(ev, sort_keys=True) + "\n")


class _Lock:
    def __init__(self, store=None):
        _refuse_if_test(store)
        os.makedirs(_store(store), exist_ok=True)
        self.fh = open(path(store) + ".lock", "w")

    def __enter__(self):
        fcntl.flock(self.fh, fcntl.LOCK_EX)
        return self

    def __exit__(self, *_):
        self.fh.close()


def _matches(rec, mod, kind, scene, checks):
    if rec.get("mod") != mod or rec.get("kind") != kind:
        return False
    if scene is not None and rec.get("scene") is not None and rec["scene"] != scene:
        return False
    if checks is not None and rec.get("checks") and not (set(map(str, checks)) & set(rec["checks"])):
        return False
    return True


def stops(store=None):
    """-> {id: {stop event, "lifted": lift event or None}} in the order the stops were written."""
    out = {}
    for ev in _events(store):
        if ev.get("event") == "stop":
            out[ev["id"]] = dict(ev, lifted=None)
        elif ev.get("event") == "lift" and ev.get("id") in out:
            out[ev["id"]]["lifted"] = ev
        elif ev.get("event") == "alert_failed" and ev.get("id") in out:
            out[ev["id"]]["alert_failed"] = ev.get("error")
    return out


def open_stops(mod, kind, *, scene=None, checks=None, store=None):
    """-> the stops that still stand for this judge kind of `mod`: the ones whose scene (when both name one) and whose checks
    (when both name any) agree with the look's. `checks=None` asks for every stop of the kind."""
    return [s for s in stops(store).values() if not s["lifted"] and _matches(s, mod, kind, scene, checks)]


def _flat(text, n=None):
    t = " ".join(str(text or "").split())
    return t if n is None or len(t) <= n else t[:n]


def alert_text(rec):
    """-> the words of the NEEDS CONDUCTOR line (the prefix `NEEDS CONDUCTOR (judge malformed): ` is written by the log's writer)."""
    a = list(rec.get("answers") or [])
    answers = " ".join("Answer %d: %r." % (i, _flat(x, ANSWER_CHARS)) for i, x in enumerate(a, 1)) or "No answer text kept."
    return ("stop %s: the %s judge (model %s) of %s on %s answered MALFORMED twice, which is a harness fault, never the mod's. "
            "Every further %s look of it on that check is refused until you lift the stop: %s. The form's fault: %s. %s"
            % (rec["id"], rec["kind"], rec.get("model") or "unknown", rec["mod"], ",".join(rec.get("checks") or ()) or "-",
               rec["kind"], LIFT % rec["id"], _flat(rec.get("fault")), answers))


def _conductor_need(text, now):
    import list_effect
    return list_effect.conductor_need(text, now, source="judge malformed")


def record(kind, mod, checks, model, answers, fault, *, scene=None, now=None, need=None, store=None):
    """The second malformed verdict of a judge: write the stop, then the one NEEDS CONDUCTOR line. -> the stop (`new`: False
    when the same stop already stood, which writes no second line). `answers` are the malformed answers (the first
    ANSWER_CHARS characters of each are kept). A line that cannot be written is said on stderr and kept as an `alert_failed`
    event; the stop stands either way."""
    now = time.time() if now is None else now
    checks = sorted({str(c) for c in checks or ()})
    with _Lock(store):
        for s in open_stops(mod, kind, scene=scene, checks=checks, store=store):
            if s.get("scene") == scene and s.get("checks") == checks:
                return dict(s, new=False)
        seed = "%s|%s|%s|%s|%r" % (mod, kind, scene, ",".join(checks), now)
        rec = {"event": "stop", "id": "JMS-%s-%s-%s" % (mod, kind, hashlib.sha256(seed.encode()).hexdigest()[:6]),
               "mod": mod, "kind": kind, "scene": scene, "checks": checks, "model": model, "at": now,
               "answers": [_flat(a, ANSWER_CHARS) for a in list(answers or ())[:2]], "fault": _flat(fault, 600)}
        _append(rec, store)
    try:
        (need or _conductor_need)(alert_text(rec), now)
    except Exception as exc:  # noqa: BLE001 - the stop stands; the line that was not written is said, never hidden
        err = "%s: %s" % (type(exc).__name__, exc)
        print("judge_malformed_stop: the NEEDS CONDUCTOR line for %s was NOT written (%s); read `%s show`"
              % (rec["id"], err, "python3 src/RimMandrake/rimflow/judge_malformed_stop.py"), file=sys.stderr)
        _append({"event": "alert_failed", "id": rec["id"], "error": err, "at": now}, store)
        rec["alert_failed"] = err
    return dict(rec, new=True)


def lift(stop_id, why, *, now=None, store=None):
    """The Conductor's act. -> the lift event. Raises ValueError for no reason, an id that no stop has, or a stop already lifted."""
    if not _flat(why):
        raise ValueError("a lift names why the judge's form is right now (--why \"...\")")
    now = time.time() if now is None else now
    with _Lock(store):
        s = stops(store).get(stop_id)
        if s is None:
            raise ValueError("no stop %s (the ids are in `judge_malformed_stop.py show --all`)" % stop_id)
        if s["lifted"]:
            raise ValueError("stop %s was already lifted at %s" % (stop_id, s["lifted"].get("at")))
        ev = {"event": "lift", "id": stop_id, "why": _flat(why), "at": now}
        _append(ev, store)
    return ev


def refusal(stop):
    """-> the text of a look that a stop refuses: a wait that spends no trial (maturation.WAIT_MARK, which
    maturation_autonomy.wait_refusal reads), and the one REPAIR line (the Conductor's act, naming the log line)."""
    import maturation as M
    return ("%s the %s look of %s on %s is stopped: its judge answered malformed twice (stop %s, in the Conductor log as "
            "`NEEDS CONDUCTOR (judge malformed)`); the mod loses no trial.\nREPAIR: the Conductor reads that log line "
            "and lifts the stop: %s"
            % (M.WAIT_MARK, stop["kind"], stop["mod"], ",".join(stop.get("checks") or ()) or "its checks", stop["id"],
               LIFT % stop["id"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sh = sub.add_parser("show")
    sh.add_argument("--all", action="store_true", help="also the lifted stops")
    lf = sub.add_parser("lift")
    lf.add_argument("id")
    lf.add_argument("--why", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "lift":
        try:
            ev = lift(a.id, a.why)
        except ValueError as exc:
            print("Lift refused: %s" % exc, file=sys.stderr)
            return 2
        print("LIFTED %s: %s" % (ev["id"], ev["why"]))
        return 0
    rows = [s for s in stops().values() if a.all or not s["lifted"]]
    for s in rows:
        print("%s  %s %s checks=%s model=%s%s" % (s["id"], s["kind"], s["mod"], ",".join(s["checks"]) or "-", s.get("model"),
                                                  "  LIFTED: %s" % s["lifted"]["why"] if s["lifted"] else ""))
    if not rows:
        print("no %sstop stands" % ("" if a.all else "open "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
