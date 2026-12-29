#!/usr/bin/env python3
"""selftest_seat_restart_death.py — the goodbye restart under real process death (ARENA_HANDOFF_PROVE_SURVIVES_PROCESS_DEATH).

The real-process half of the three deaths Utils/arena/formal/Handoff.tla models (selftest_seat_restart.py runs on simulated windows).
Every window, Dispatcher and fresh window here is a real child process that dies by a real SIGKILL at a stated point of
the real code: execute(), final_fence(), kill_pid(), decide(), `seat_restart.py intile` and _wake_conductor() are not
replaced. A child only PAUSES at a point (a wrapper that calls the real function) so that the parent can kill it there.
Two things are stubbed, both for isolation: recheck_at_kill and the bridge/game/ledger/helper readers, which would read
this machine's real seats. The live session list is the session files whose pid is alive (`claude agents` needs a real
Claude; assumed: it does not list a dead pid). Nothing outside the temp dir is written and only own children are killed.

The rows named after SEAT_RESTART_FIX_DEAD_WINDOW_UNREAD_LOST, _WAKE_DEATH_READ_LOST and _STALE_RECORD_RELAUNCH pin the
fixes of the gaps LiveHandoff.tla (deleted, merged into Handoff.tla) first reported as a broken S5/L3; run_tlc.py's d_*
rows expect them to pass.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = os.environ.get("RM_DEATH_TMP") or tempfile.mkdtemp(prefix="selftest_seat_restart_death_")
os.environ["RM_DEATH_TMP"] = TMP
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["CLAUDE_CONFIG_DIR"] = os.path.join(TMP, "claude")
os.environ["RM_SEAT_LOG_DIR"] = os.path.join(TMP, "seat_log")
os.environ["RM_SEAT_RESTART_SCHEDULE"] = os.path.join(TMP, "schedule.json")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
import doorbell  # noqa: E402
import seat_restart as SR  # noqa: E402

SR.read_draft = lambda cfg, pid: dict(SR.SD.EMPTY)      # a stub window has no Windows Terminal window to read
SR.SD.typed_at = lambda pid: None

GAP_DEAD = "SEAT_RESTART_FIX_DEAD_WINDOW_UNREAD_LOST"
GAP_WAKE = "SEAT_RESTART_FIX_WAKE_DEATH_READ_LOST"
GAP_STALE = "SEAT_RESTART_FIX_STALE_RECORD_RELAUNCH"
MSG = "owner message that must not be lost"
SCRIPT = os.path.abspath(__file__)
FAILS = []
CHILDREN = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg, flush=True)
    if not ok:
        FAILS.append(msg)


def sched(*seats):
    clone = os.path.join(TMP, "clone")
    return {"seats": {s: {"enabled": True, "session_name": "AGENT " + s, "clone": clone, "model": "sonnet"} for s in seats},
            "seat_restart": {"enabled": True, "seats": {s: {"kind": "conductor", "goodbye_quiet_s": 600} for s in seats}}}


def stamp(at):
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(at))


def append(path, rec):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def user_rec(text, at):
    return {"type": "user", "timestamp": stamp(at), "origin": {"kind": "human"}, "uuid": "u-%d" % int(at * 1000),
            "message": {"role": "user", "content": text}}


def end_rec(at):
    return {"type": "assistant", "timestamp": stamp(at),
            "message": {"role": "assistant", "stop_reason": "end_turn", "content": [{"type": "text", "text": "done"}]}}


def pause_at(mark):
    """Tell the parent this child reached the point; go on only if it says so (it may SIGKILL us here instead)."""
    with open(mark, "w") as f:
        f.write(str(os.getpid()))
    while not os.path.exists(mark + ".go"):
        time.sleep(0.02)


def wait_text(path, text, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        if text in read(path):
            return True
        time.sleep(0.02)
    return False


def wait_for(path, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        if os.path.exists(path):
            return True
        time.sleep(0.02)
    return False


def spawn(*args, stdout=None):
    p = subprocess.Popen([sys.executable, SCRIPT, "--child"] + list(args), stdout=stdout, stderr=subprocess.STDOUT)
    threading.Thread(target=p.wait, daemon=True).start()     # reaped at once: a zombie would read as alive
    CHILDREN.append(p)
    return p


def sigkill(p):
    os.kill(p.pid, signal.SIGKILL)
    p.wait()
    time.sleep(0.05)


class Scene:
    """A seat with a live window that has said goodbye: on disk exactly what a tick before the kill left."""

    def __init__(self, seat, wake=None):
        self.seat, self.sch = seat, sched(seat)
        self.cfg = SR.config(self.sch)[seat]
        self.sid, self.gen = "sid-" + seat.lower(), "gen-" + seat.lower()
        self.dir = os.path.join(TMP, seat)
        os.makedirs(self.dir)
        os.makedirs(os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "sessions"), exist_ok=True)
        self.window = spawn("window")
        self.pid = self.window.pid
        self.sess = {"pid": self.pid, "sessionId": self.sid, "cwd": self.cfg["clone"], "name": "AGENT " + seat,
                     "status": "idle", "kind": "interactive"}
        with open(os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "sessions", "%d.json" % self.pid), "w") as f:
            json.dump(self.sess, f)
        self.tx = SR.transcript_path(self.cfg["clone"], self.sid)
        os.makedirs(os.path.dirname(self.tx), exist_ok=True)
        now = time.time()
        self.goodbye_at = now - 1200
        append(self.tx, user_rec("goodbye", self.goodbye_at))
        cursor = os.path.getsize(self.tx)
        append(self.tx, end_rec(now - 1190))
        self.rs = {"source": "request", "ts": now - 1190, "req_ts": now - 1190, "session_id": self.sid, "pid": self.pid,
                   "start": SR.proc_start(self.pid), "ticket": "T", "reason": "goodbye", "busy": 0,
                   "cooldown_s": self.cfg["cooldown_s"], "state": "pending", "cancel_after": self.goodbye_at + 1,
                   "tx_offset": cursor, "tx_path": self.tx, "gen": self.gen, "quiet_since": now - 1000,
                   "seen_size": os.path.getsize(self.tx)}
        self.st_path = os.path.join(self.dir, "state.json")
        self.wake_mode = wake or "none"
        self.save({self.seat: self.rs})

    def save(self, R):
        with open(self.st_path + ".tmp", "w") as f:
            json.dump({"seat_restart": R}, f)
        os.replace(self.st_path + ".tmp", self.st_path)

    def state(self):
        with open(self.st_path) as f:
            return json.load(f)

    def owner_says(self, text=MSG):
        append(self.tx, user_rec(text, time.time()))
        self.rs["seen_size"] = os.path.getsize(self.tx)

    def argv(self):
        return [sys.executable, SCRIPT, "--child", "fresh", self.seat, self.gen, self.wake_mode]

    def dispatcher(self, pause):
        """A real Dispatcher tick that claimed the kill and paused at `pause` inside execute()."""
        act = {"do": "restart_kill", "seat": self.seat, "pid": self.pid, "session_id": self.sid,
               "session_name": self.cfg["session_name"], "session_names": [self.cfg["session_name"]], "ticket": "T",
               "gen": self.gen, "argv": self.argv()}
        with open(os.path.join(self.dir, "act.json"), "w") as f:
            json.dump({"act": act, "sch": self.sch}, f)
        p = spawn("dispatcher", self.seat, pause)
        check(wait_for(os.path.join(self.dir, pause)), "%s: the Dispatcher reached %s" % (self.seat, pause))
        return p

    def resume(self, pause, p):
        with open(os.path.join(self.dir, pause + ".go"), "w"):
            pass
        return p.wait(timeout=30)

    def live_sessions(self):
        out = []
        d = os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "sessions")
        for f in os.listdir(d):
            s = SR._read_json(os.path.join(d, f)) or {}
            if s.get("pid") and doorbell._alive(int(s["pid"])):
                out.append(s)
        return out

    def tick(self):
        """A restarted Dispatcher: state.json as it is on disk, the real decide() on real readings."""
        st = self.state()
        ro = dict(SR.default_obs(self.sch, lambda *a: []), helpers=lambda *a: [], work=lambda *a: [], game=lambda s: None,
                  bridge=lambda s: {"state": "MEASURED", "holders": []}, armed=lambda s: None,
                  shard=lambda s: None)     # published: these scenes test death, not the publication fence
        acts = []

        def act(**kw):
            acts.append(kw)
        SR.decide(self.sch, st, {"agents": {"state": "MEASURED", "sessions": self.live_sessions()}, "seat_restart": ro,
                                 "paused": None}, time.time(), True, act)
        for a in acts:               # what the tick itself carries out (a restart_kill goes through dispatcher())
            if a["do"] in ("restart_orphan", "restart_abort"):
                a["argv"] = self.argv() if a["do"] == "restart_orphan" else None
                SR.execute(a, self.sch, st, True, time.time())
        self.save(st["seat_restart"])
        return st["seat_restart"][self.seat], acts

    def tile(self):
        """The real `seat_restart.py intile`: exit 3 = no relaunch, else it exec's the record's argv (the fresh window)."""
        out = os.path.join(self.dir, "tile.%d.out" % time.monotonic_ns())
        with open(out, "w") as f:
            p = subprocess.Popen([sys.executable, os.path.join(HERE, "seat_restart.py"), "intile", "--seat", self.seat],
                                 stdout=f, stderr=subprocess.STDOUT)
        threading.Thread(target=p.wait, daemon=True).start()
        CHILDREN.append(p)
        return p, out

    def fresh_by_hand(self, gen):
        """A later window with this token (or none): the fleet launcher or the owner."""
        out = os.path.join(self.dir, "by_hand.%d.out" % time.monotonic_ns())
        with open(out, "w") as f:
            spawn("fresh", self.seat, gen or "-", "none", stdout=f).wait(timeout=30)
        return read(out)

    def record(self):
        return SR._read_json(SR.killed_path(self.seat)) or {}


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


# -- children ----------------------------------------------------------------------------------------------------------

def child_window():
    while True:
        time.sleep(1)


def child_dispatcher(seat, pause):
    d = os.path.join(TMP, seat)
    with open(os.path.join(d, "act.json")) as f:
        j = json.load(f)
    a, sch = j["act"], j["sch"]
    st_path = os.path.join(d, "state.json")
    with open(st_path) as f:
        st = json.load(f)
    st["seat_restart"][seat].update(state="claimed", claimed_at=time.time())     # decide(), this same tick: memory only
    mark = os.path.join(d, pause)

    def final(seat_, sch_, rs, sf):
        r = SR.final_fence(seat_, sch_, rs, sf)
        if pause == "after_fence":
            pause_at(mark)
        return r

    def before_fence(seat_, sch_, rs, sf):
        if pause == "after_record":
            pause_at(mark)
        return final(seat_, sch_, rs, sf)

    def kill(pid, start=None):
        how = SR.kill_pid(pid, start=start)
        if pause == "after_kill":
            pause_at(mark)
        return how
    try:
        res = SR.execute(a, sch, st, True, time.time(), {"recheck": lambda *x: [], "final": before_fence, "kill": kill})
    finally:                                     # dispatcher.tick's finally: the only save of a restart's state
        with open(st_path + ".tmp", "w") as f:
            json.dump(st, f)
        os.replace(st_path + ".tmp", st_path)
    print(res, flush=True)


def child_fresh(seat, gen, mode):
    """A fresh window's first turn: the real wake read; then it lives until killed."""
    d = os.path.join(TMP, seat)
    print("FRESH %d" % os.getpid(), flush=True)
    real = SR.write_killed

    def write(seat_, rec, root=None):
        sys.stdout.flush()
        if mode == "die_before_mark" and rec.get("woken_at"):   # the mark, not the registration before the read
            pause_at(os.path.join(d, "wake_read"))
        real(seat_, rec, root)
    SR.write_killed = write
    rec = SR._read_json(SR.killed_path(seat)) or {}
    me = None
    if mode == "answers":            # a real window: its session is known, and it ends the turn that read him
        me = {"pid": os.getpid(), "sessionId": "fresh-" + seat.lower(), "cwd": SR.config(sched(seat))[seat]["clone"]}
    SR._wake_conductor(seat, SR.config(sched(seat))[seat], rec, gen=None if gen == "-" else gen, me=me)
    sys.stdout.flush()
    if mode == "answers":
        append(SR.transcript_path(me["cwd"], me["sessionId"]), end_rec(time.time() + 1))
    if mode == "die_after_mark":
        pause_at(os.path.join(d, "wake_read"))
    elif mode == "live":
        pause_at(os.path.join(d, "fresh_up"))


# -- the deaths --------------------------------------------------------------------------------------------------------

def test_old_window_dies_before_the_record():
    s = Scene("DEATHA", wake="live")
    s.owner_says()                  # the window took it into its transcript and died before answering
    sigkill(s.window)
    rs, acts = s.tick()
    check(rs["state"] == "killed" and s.record().get("gen") == s.gen and any(a["do"] == "restart_orphan" for a in acts),
          "%s, no record yet: the next tick writes one for the dead window (%s)" % (GAP_DEAD, rs["state"]))
    p, out = s.tile()
    check(wait_for(os.path.join(s.dir, "fresh_up")) and MSG in read(out), "%s: the tile relaunched, the wake read him" % GAP_DEAD)
    sigkill(p)


def test_old_window_dies_tile_asks_before_the_tick():
    s = Scene("DEATHJ", wake="live")
    s.owner_says()
    sigkill(s.window)
    SR._write_json(os.path.join(doorbell.state_dir(), "state.json"), {"seat_restart": {s.seat: s.rs}})
    p, out = s.tile()               # seat_loop.sh runs as the window ends, before any tick
    time.sleep(1.5)
    check(p.poll() is None, "%s: the tile waits for the tick instead of dropping to a login shell" % GAP_DEAD)
    s.tick()
    check(wait_for(os.path.join(s.dir, "fresh_up"), 30) and MSG in read(out), "%s: the waiting tile relaunches" % GAP_DEAD)
    sigkill(p)
    os.remove(os.path.join(doorbell.state_dir(), "state.json"))


def test_old_window_dies_with_nothing_unanswered():
    s = Scene("DEATHK")
    s.owner_says()
    append(s.tx, end_rec(time.time()))    # it answered him, then died
    sigkill(s.window)
    rs, acts = s.tick()
    check(rs["state"] == "cancelled" and not s.record(), "a dead window that owes nothing is cancelled, no relaunch (%s)" % rs["state"])
    p, _ = s.tile()
    check(p.wait(timeout=30) == 3, "and its tile drops to a shell at once (exit 3)")


def test_old_window_dies_after_the_record_message_at_fence():
    s = Scene("DEATHB", wake="live")
    d = s.dispatcher("after_record")
    s.owner_says()
    sigkill(s.window)
    check(s.resume("after_record", d) == 0, "death 1, input at the fence: the tick ends")
    check(not s.record().get("aborted"), "the fence ignores his message: a goodbye cannot be interrupted by text")
    rs = s.state()["seat_restart"][s.seat]
    check(rs["state"] == "killed", "the goodbye proceeds to the kill despite his message (%s)" % rs["state"])
    p, out = s.tile()
    check(wait_for(os.path.join(s.dir, "fresh_up")) and MSG in read(out), "%s: relaunched, and the wake read him" % GAP_DEAD)
    sigkill(p)


def test_old_window_dies_after_the_fence():
    s = Scene("DEATHC", wake="live")
    d = s.dispatcher("after_fence")
    s.owner_says()                  # the milliseconds between the fence and the signal
    sigkill(s.window)
    check(s.resume("after_fence", d) == 0, "death 1, after the fence: the tick ends")
    rs = s.state()["seat_restart"][s.seat]
    check(rs["state"] == "killed" and rs.get("kill") == "already gone", "kill_pid: already gone, not a failure (%s %s)"
          % (rs["state"], rs.get("kill")))
    p, out = s.tile()
    check(wait_for(os.path.join(s.dir, "fresh_up")), "the tile relaunched on the record")
    check(MSG in read(out), "SURVIVES: the fresh window's wake read his message")
    sigkill(p)


def test_dispatcher_dies_after_the_record():
    s = Scene("DEATHD", wake="live")
    d = s.dispatcher("after_record")
    sigkill(d)
    check(s.state()["seat_restart"][s.seat]["state"] == "pending", "death 2: SIGKILL lost the tick; state.json says pending")
    check(s.window.poll() is None and s.record().get("gen") == s.gen, "the window lives and the record is on disk")
    rs, acts = s.tick()
    check(rs["state"] == "claimed" and any(a["do"] == "restart_kill" for a in acts),
          "SURVIVES: the restarted Dispatcher judges again and claims (%s %s)" % (rs["state"], [a["do"] for a in acts]))
    d2 = s.dispatcher("after_kill")
    s.owner_says()                  # accepted in the instant before the signal
    check(s.resume("after_kill", d2) == 0, "the second tick's kill lands")
    p, out = s.tile()
    check(wait_for(os.path.join(s.dir, "fresh_up")) and MSG in read(out), "SURVIVES: relaunched, and the wake read him")
    sigkill(p)


def test_dispatcher_dies_after_the_kill():
    s = Scene("DEATHE", wake="live")
    d = s.dispatcher("after_kill")
    sigkill(d)
    check(s.window.poll() is not None, "death 2: the window was killed by the real kill_pid before the Dispatcher died")
    s.owner_says()                  # accepted in the instant before the signal: past the cursor
    p, out = s.tile()               # the Dispatcher is still dead
    check(wait_for(os.path.join(s.dir, "fresh_up")), "SURVIVES: the tile relaunched with no Dispatcher alive")
    check(MSG in read(out), "SURVIVES: the wake read his message with no Dispatcher alive")
    rs, acts = s.tick()
    check(rs["state"] == "killed" and rs.get("gen") == s.gen, "%s: the restarted Dispatcher, on a stale state.json, finds "
          "the kill in the record and keeps first-turn verification (%s)" % (GAP_STALE, rs["state"]))
    sigkill(p)


def test_dispatcher_dies_then_input_does_not_cancel_the_goodbye():
    # owner 2026-11-01: a goodbye cannot be interrupted by text. Input after the Dispatcher died changes nothing:
    # the restarted Dispatcher still claims the kill, and his text is read by the next window's wake.
    s = Scene("DEATHF", wake="live")
    d = s.dispatcher("after_record")
    sigkill(d)
    s.owner_says()
    append(s.tx, end_rec(time.time()))
    rs, acts = s.tick()
    check(rs["state"] != "cancelled" and any(a["do"] == "restart_kill" for a in acts),
          "his text does not cancel the goodbye: the restart is claimed (%s %s)" % (rs["state"], [a["do"] for a in acts]))
    check(not s.record().get("aborted"), "%s: the record is not aborted by his text" % GAP_STALE)


def test_dispatcher_dies_then_the_window_dies_alone():
    s = Scene("DEATHL", wake="live")
    d = s.dispatcher("after_record")
    sigkill(d)
    s.owner_says()
    sigkill(s.window)
    rs, _ = s.tick()
    check(rs["state"] == "killed", "%s: the record is the persisted claim: a dead window reconciles it (%s)" % (GAP_STALE, rs["state"]))


def _to_fresh(seat, mode):
    s = Scene(seat, wake=mode)
    d = s.dispatcher("after_kill")
    s.owner_says()
    s.resume("after_kill", d)
    p, out = s.tile()
    check(wait_for(os.path.join(s.dir, "wake_read")), "%s: the fresh window reached its wake point" % seat)
    return s, p, out


def test_fresh_window_dies_before_the_wake_marks():
    s, p, out = _to_fresh("DEATHG", "die_before_mark")
    sigkill(p)
    check(not s.record().get("woken_at"), "death 3, before woken_at: the record is not consumed")
    check(MSG in s.fresh_by_hand(None), "%s: a window with no token reads the unanswered message" % GAP_WAKE)
    q, out2 = s.tile()
    check(wait_text(out2, MSG), "%s: the same tile relaunches for an unanswered restart" % GAP_WAKE)
    sigkill(q)


def test_fresh_window_dies_after_the_wake_marks():
    s, p, out = _to_fresh("DEATHH", "die_after_mark")
    check(MSG in read(out), "death 3: the wake printed his message")
    sigkill(p)
    check(s.record().get("woken_at"), "the wake marked the record before anything answered him")
    q, out2 = s.tile()
    check(wait_text(out2, MSG), "%s: read but unanswered: the tile relaunches and the wake reads him again" % GAP_WAKE)
    sigkill(q)
    check(MSG in s.fresh_by_hand(s.gen), "%s: the same token is not refused" % GAP_WAKE)


def test_fresh_window_answers_then_quits():
    s = Scene("DEATHI", wake="answers")
    d = s.dispatcher("after_kill")
    s.owner_says()
    s.resume("after_kill", d)
    p, out = s.tile()
    check(wait_text(out, MSG), "the fresh window read him")
    p.wait(timeout=30)
    q, _ = s.tile()
    check(q.wait(timeout=30) == 3, "%s: an answered restart is not relaunched" % GAP_WAKE)
    text = s.fresh_by_hand(s.gen)
    check("not replayed" in text and MSG not in text, "%s: and not replayed with its token" % GAP_WAKE)
    check(MSG not in s.fresh_by_hand(None), "%s: nor without one" % GAP_WAKE)


def unmeasurable():
    """-> why this machine cannot run the real-death half at all, or "" when it can.

    The whole point of this file is that the REAL kill path runs, and `seat_restart.kill_pid` pins its target with
    `os.pidfd_open` + `signal.pidfd_send_signal` — Linux-only syscalls, absent on this Mac. Stubbing them out would
    leave a file that proves process death survives death without ever pinning a process, which is worse than no
    test: it would read GREEN on a machine where the mechanism cannot exist.

    So this machine answers UNMEASURED, by name, in run_selftests' own phrase. It is NOT a pass and NOT a fail: the
    runner lists it loudly and does not count it green. Before this, the file reported `FAIL DEATHE: the Dispatcher
    reached after_kill` on every Mac run while measuring nothing — a Linux-only instrument recorded as a verdict on
    the code, which is exactly the 2026-11-17 four-answers defect, and it refused ./publish at the pipeline door
    for changes that have nothing to do with seat restarts."""
    missing = [n for n, ok in (("os.pidfd_open", hasattr(os, "pidfd_open")),
                               ("signal.pidfd_send_signal", hasattr(signal, "pidfd_send_signal")))
               if not ok]
    return ("%s: this platform has no %s, so the real pinned-kill path cannot run"
            % (sys.platform, " or ".join(missing))) if missing else ""


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        return {"window": child_window, "dispatcher": child_dispatcher, "fresh": child_fresh}[sys.argv[2]](*sys.argv[3:])
    why = unmeasurable()
    if why:
        shutil.rmtree(TMP, ignore_errors=True)
        print("UNMEASURED, not a pass or a fail — %s" % why)
        print("  run it on the Linux bench (or in a container) to measure the three deaths; nothing was checked here.")
        return 0
    if not (doorbell.state_dir().startswith(TMP) and SR.claude_home().startswith(TMP)):
        print("FAIL  refusing to run: state or claude home outside the temp dir")
        return 1
    with open(os.environ["RM_SEAT_RESTART_SCHEDULE"], "w") as f:      # what the real `intile` reads
        json.dump(sched(*("DEATH" + c for c in "ABCDEFGHIJKL")), f)
    try:
        for name, fn in sorted(globals().items()):
            if name.startswith("test_"):
                print("-- " + name, flush=True)
                fn()
    finally:
        for c in CHILDREN:
            if c.poll() is None:
                c.kill()
        shutil.rmtree(TMP, ignore_errors=True)
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
