#!/usr/bin/env python3
"""selftest_game_wait.py - the promises of design/specs/2026-12-14-queued-game-wait/boundary.md, one test each.

Every case runs the real `game_lock.py` (verbs `claim --any` and `wait`) against throwaway locks. This machine is a
throwaway Archmagi (games ArchBig = a, ArchSmall = b); the other machine is a second throwaway box that plays
SteveDesktop (Steve1 = a, Steve2 = b), reached through RM_FAR_SSH, a stub that runs the far command with the far box's
environment instead of ssh. Holders and waiters are real processes, named with RM_DRIVER_PID.
"""
import copy
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_game_lock as SG   # noqa: E402  (its Box, sleeper and lock helpers; its main() is not run on import)
from selftest_game_lock import Box, sleeper, kill, ident_of  # noqa: E402

GL = SG.GL
TMP = SG.TMP
FAILS = []
WAITERS = []


def check(cond, msg, detail=""):
    print(("ok   " if cond else "FAIL ") + msg + ("" if cond else "  %s" % (detail,))[:1200])
    if not cond:
        FAILS.append(msg)
    return bool(cond)


STUB = os.path.join(TMP, "stub_ssh.py")
with open(STUB, "w", encoding="utf-8") as _f:
    _f.write("import json, os, signal, subprocess, sys\n"
             "env = json.load(open(os.environ['RM_FAR_STUB_ENV']))\n"
             "p = subprocess.run(['bash', '-c', sys.argv[-1]], env=env, stdout=subprocess.PIPE, text=True)\n"
             "sys.stdout.write(p.stdout)\n"
             "mark = os.environ.get('RM_FAR_STUB_STOP')\n"   # a test: stop the waiter once its far claim has landed
             "if mark and 'game_lock.py claim ' in sys.argv[-1]:\n"
             "    open(mark, 'w').write(p.stdout)\n"
             "    os.kill(os.getppid(), signal.SIGTERM)\n"
             "sys.exit(p.returncode)\n")
FAR_CLONE = os.path.join(TMP, "far_clone")      # a clone of nothing but `src`: no testcentre_env.sh to repoint the far box
os.makedirs(FAR_CLONE)
os.symlink(os.path.dirname(os.path.dirname(HERE)), os.path.join(FAR_CLONE, "src"))


def world():
    """-> (near box, far box): near plays Archmagi, far plays SteveDesktop; near's env reaches far through the stub."""
    near, far = Box(), Box()
    far.env.update(RM_HOST="stevedesktop")
    for k in ("RM_FAR_SSH", "RM_FAR_STUB_ENV"):
        far.env.pop(k, None)
    envf = os.path.join(near.d, "far_env.json")
    with open(envf, "w", encoding="utf-8") as f:
        json.dump(far.env, f)
    near.env.update(RM_FAR_SSH="%s %s" % (sys.executable, STUB), RM_FAR_STUB_ENV=envf,
                    RM_FAR_CLONE_STEVEDESKTOP=FAR_CLONE, RM_FAR_CLONE_ARCHMAGI=FAR_CLONE)
    return near, far


def hold(bx, game, purpose="held by a test"):
    s = sleeper()
    r = bx.gl("claim", game, "--for", purpose, pid=s.pid)
    assert r.returncode == 0, r.stdout + r.stderr
    return s


def spawn(bx, holder, *args):
    p = subprocess.Popen([sys.executable, GL] + list(args), env=dict(bx.env, RM_DRIVER_PID=str(holder.pid)),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    WAITERS.append(p)
    return p


def tickets(path, end=".json"):
    """The live-ticket files of a game's queue (end=".kept": the kept places)."""
    try:
        return sorted(n for n in os.listdir(path + ".queue") if n.endswith(end))
    except OSError:
        return []


def as_job(bx, job, **env):
    """The same box, seen by a caller that names its job (HanSolo's door sets RM_GAME_JOB to the run's label)."""
    other = copy.copy(bx)
    other.env = dict(bx.env, RM_GAME_JOB=job, **env)
    return other


def last_line(text):
    return (text.strip().splitlines() or [""])[-1]


def stop(p, times=1):
    """End a waiter as `timeout` does: TERM to the process, and again to its group."""
    for _ in range(times):
        p.send_signal(signal.SIGTERM)
    return finish(p, 15)


# A waiter as every tools folder ran it before the kept place (2026-12-22): it polls its game's queue, deletes a ticket whose
# process is gone, stands behind every live ticket older than its own, and knows nothing of a `.kept` file. The rules of
# game_wait.py at 58c46162dd (live_tickets, ahead, leave) in one file, so the test needs no old clone.
OLD_WAITER = os.path.join(TMP, "old_waiter.py")
with open(OLD_WAITER, "w", encoding="utf-8") as _f:
    _f.write("""import json, os, signal, sys, time
sys.path.insert(0, sys.argv[1])
import driver_lock as D
lock, purpose = sys.argv[2:4]
q = lock + ".queue"
me = {"pid": os.getpid(), "start": D._proc_start(os.getpid()), "boot_id": D.current_boot_id(), "platform": "wsl"}
tid = "%020d-%d" % (time.time_ns(), os.getpid())
def stop(s, f):
    raise SystemExit(128 + s)
signal.signal(signal.SIGTERM, stop)
os.makedirs(q, exist_ok=True)
with open(os.path.join(q, tid + ".json"), "w") as f:
    json.dump({"identity": me, "seat": "HANSOLO", "purpose": purpose, "mod": None, "since": "2026-12-22T21:45:13Z"}, f)
def live():
    out = []
    for n in sorted(n for n in os.listdir(q) if n.endswith(".json") and not n.startswith(".")):
        try:
            rec = json.load(open(os.path.join(q, n)))
        except (OSError, ValueError):
            continue
        if D.process_alive(rec["identity"]) is True:
            out.append(n[:-5])
        else:
            os.unlink(os.path.join(q, n))
    return out
try:
    while True:
        cur, _p = D._read(lock)
        if (cur is None or not D._alive(cur)[0]) and live()[0] == tid:
            r = D.acquire(lock, "HANSOLO", purpose, D.my_identity())
            if r["ok"]:
                print("CLAIMED", flush=True)
                break
        time.sleep(0.3)
finally:
    os.unlink(os.path.join(q, tid + ".json"))
    try:
        os.rmdir(q)
    except OSError:
        pass
""")


def spawn_old(bx, holder, purpose):
    n = len(tickets(bx.b))
    p = subprocess.Popen([sys.executable, OLD_WAITER, HERE, bx.b, purpose], env=dict(bx.env, RM_DRIVER_PID=str(holder.pid)),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    WAITERS.append(p)
    until(lambda: len(tickets(bx.b)) == n + 1)
    return p


def until(fn, secs=20):
    end = time.time() + secs
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(0.1)
    return None


def finish(p, secs=30):
    try:
        out, err = p.communicate(timeout=secs)
    except subprocess.TimeoutExpired:
        p.kill()
        out, err = p.communicate()
        return None, out, err
    return p.returncode, out, err


# --- promises -----------------------------------------------------------------------------------------------------
def t_claim_any_takes_the_first_free_game_and_says_which():
    bx, _far = world()
    h = sleeper()
    r = bx.gl("claim", "--any", "--machine", "archmagi", "--for", "any test", pid=h.pid)
    check(r.returncode == 0 and "ArchSmall" in r.stdout, "claim --any: a small-list caller gets ArchSmall first and the "
          "line names it", r.stdout + r.stderr)
    check(bx.lock(bx.b) and bx.lock(bx.a) is None, "claim --any writes only the chosen game's lock", (bx.lock(bx.a), bx.lock(bx.b)))
    h2 = sleeper()
    r = bx.gl("claim", "--any", "--machine", "archmagi", "--for", "second", pid=h2.pid)
    check(r.returncode == 0 and "ArchBig" in r.stdout, "with ArchSmall held, a small-list caller takes ArchBig (last choice)",
          r.stdout + r.stderr)
    h3 = sleeper()
    r = bx.gl("claim", "--any", "--machine", "archmagi", "--for", "third", pid=h3.pid)
    check(r.returncode == 75 and "ArchSmall" in r.stdout and "ArchBig" in r.stdout, "every game held: exit 75 and the "
          "line names each game and who holds it", (r.returncode, r.stdout, r.stderr))
    for p in (h, h2, h3):
        kill(p)


def t_a_full_list_caller_is_offered_only_the_full_list_game():
    bx, _far = world()
    holder = hold(bx, "a", "full list holder")
    h = sleeper()
    r = bx.gl("claim", "--any", "--list", "full", "--for", "needs the full list", pid=h.pid)
    check(r.returncode == 75 and bx.lock(bx.b) is None, "--list full with ArchBig held: exit 75, ArchSmall is not taken",
          (r.returncode, r.stdout, r.stderr, bx.lock(bx.b)))
    check("ArchSmall" not in r.stdout, "--list full never names a tier-list game", r.stdout)
    kill(holder)
    r = bx.gl("claim", "--any", "--list", "full", "--for", "needs the full list", pid=h.pid)
    check(r.returncode == 0 and "ArchBig" in r.stdout, "--list full with ArchBig free takes ArchBig", r.stdout + r.stderr)
    kill(h)


def t_claim_any_reaches_a_game_of_the_other_machine():
    for verb in ("claim", "wait"):
        near, far = world()
        holder = hold(near, "b")
        caller = sleeper()
        r = near.gl(verb, "--any", "--list", "tier", "--for", "tier choice", pid=caller.pid)
        lock = far.lock(far.a)
        check(r.returncode == 0 and "Steve1" in r.stdout and lock and lock["identity"]["pid"] == caller.pid
              and near.lock(near.a) is None, verb + " --any takes Steve1 before ArchBig when ArchSmall is held",
              (r.stdout, r.stderr, lock, near.lock(near.a)))
        kill(caller)
        kill(holder)

    near, far = world()
    holders = [hold(near, "a"), hold(near, "b")]
    h = sleeper()
    r = near.gl("claim", "--any", "--for", "far test", pid=h.pid)
    check(r.returncode == 0 and "Steve1" in r.stdout and "Guardian" in r.stdout,
          "both of this machine's games held: claim --any takes Steve1 and names its machine", r.stdout + r.stderr)
    lock = far.lock()
    check(lock and lock["identity"]["pid"] == h.pid and lock["purpose"] == "far test",
          "the far lock names the caller's identity and purpose", lock)
    check("game_lock.py release Steve1" in r.stdout, "the line says how to release a far game", r.stdout)
    r2 = near.gl("claim", "--any", "--for", "second far", pid=sleeper().pid)
    check(r2.returncode == 0 and "Steve2" in r2.stdout, "the next caller gets Steve2", r2.stdout + r2.stderr)
    for p in holders + [h]:
        kill(p)


def t_the_holder_of_a_far_game_refreshes_and_releases_it_from_here():
    """A far claim's holder is a process of this machine, so the far machine cannot see it in any tree: the claim and the
    release it prints must reach the far lock with the caller's identity. (2026-12-15: a `wait --any` on SteveDesktop took
    ArchSmall; `cli.py bridge release --host ArchSmall` refused from SteveDesktop, `game_lock.py release ArchSmall` refused
    on both machines, and the queue behind it waited on the 45-min heartbeat.)"""
    near, far = world()
    holders = [hold(near, "a"), hold(near, "b")]
    h = sleeper()
    r = near.gl("claim", "--any", "--for", "far test", pid=h.pid)
    check(r.returncode == 0 and "game_lock.py release Steve1" in r.stdout,
          "the far claim's line names the release that works from here", r.stdout + r.stderr)
    r = near.gl("claim", "Steve1", "--for", "far test", pid=h.pid)
    check(r.returncode == 0 and "already held by this process tree" in r.stdout and far.lock()["identity"]["pid"] == h.pid,
          "its holder refreshes the far game from here with claim <game>", r.stdout + r.stderr)
    other = sleeper()
    r = near.gl("release", "Steve1", pid=other.pid)
    check(r.returncode != 0 and far.lock() is not None, "another caller's release of the far game is refused",
          (r.stdout, r.stderr, far.lock()))
    r = near.gl("release", "Steve1", pid=h.pid)
    check(r.returncode == 0 and "RELEASED" in r.stdout and far.lock() is None,
          "its holder releases the far game from here with release <game>", (r.stdout, r.stderr, far.lock()))
    for p in holders + [h, other]:
        kill(p)


def t_a_far_machine_that_cannot_be_reached_is_could_not_look_never_free():
    near, _far = world()
    near.env["RM_FAR_SSH"] = "false"
    holders = [hold(near, "a"), hold(near, "b")]
    r = near.gl("claim", "--any", "--for", "unreachable", pid=sleeper().pid)
    check(r.returncode == 75 and "COULD NOT LOOK" in r.stdout, "far games unreachable and local ones held: exit 75, the far "
          "games read COULD NOT LOOK, none is called free", (r.returncode, r.stdout, r.stderr))
    for p in holders:
        kill(p)


def t_wait_returns_the_moment_a_game_is_free():
    bx, _far = world()
    holders = [hold(bx, "a"), hold(bx, "b")]
    w = sleeper()
    p = spawn(bx, w, "wait", "--any", "--machine", "archmagi", "--for", "wait test", "--poll", "1")

    def waiter_has_ticket(path):
        names = tickets(path)
        if len(names) != 1 or not names[0].endswith(".json"):
            return False
        with open(os.path.join(path + ".queue", names[0]), encoding="utf-8") as f:
            return json.load(f).get("identity", {}).get("pid") == p.pid

    ok = until(lambda: waiter_has_ticket(bx.a) and waiter_has_ticket(bx.b))
    check(ok, "each wanted game has exactly one ticket naming the wait process", (tickets(bx.a), tickets(bx.b)))
    time.sleep(3)
    check(p.poll() is None, "wait does not return while every game is held, and has no time limit of its own")
    t0 = time.time()
    kill(holders[1])
    rc, out, err = finish(p, 20)
    check(rc == 0 and "ArchSmall" in out, "wait exits 0 naming the game once one frees", (rc, out, err))
    check(time.time() - t0 < 6, "wait claims the freed game within seconds", time.time() - t0)
    lock = bx.lock(bx.b)
    check(lock and lock["identity"]["pid"] == w.pid, "the freed game is claimed for the caller, not for the wait process", lock)
    check(not tickets(bx.a) and not tickets(bx.b), "the waiter's tickets are gone once it has its game", (tickets(bx.a), tickets(bx.b)))
    for x in (holders[0], w):
        kill(x)


def t_the_queue_is_first_come_first_served():
    bx, _far = world()
    holder = hold(bx, "b")
    w1, w2, sniper = sleeper(), sleeper(), sleeper()
    p1 = spawn(bx, w1, "wait", "b", "--for", "first in line", "--poll", "3")
    until(lambda: tickets(bx.b))
    p2 = spawn(bx, w2, "wait", "b", "--for", "second in line", "--poll", "3")
    until(lambda: len(tickets(bx.b)) == 2)
    check(len(tickets(bx.b)) == 2, "two waiters, two tickets", tickets(bx.b))
    kill(holder)
    r = bx.gl("claim", "b", "--for", "sniper", pid=sniper.pid)
    check(r.returncode == 75 and "QUEUED" in r.stdout, "a plain claim of a game with a waiter ahead is refused, naming the "
          "queue (the waiter has not woken yet)", (r.returncode, r.stdout, r.stderr))
    rc1, out1, err1 = finish(p1, 20)
    check(rc1 == 0, "the first waiter gets the freed game", (rc1, out1, err1))
    check(p2.poll() is None, "the second waiter keeps waiting while the first one drives it")
    lock = bx.lock(bx.b)
    check(lock and lock["identity"]["pid"] == w1.pid, "the lock names the first waiter's caller", lock)
    check(len(tickets(bx.b)) == 1, "only the second waiter's ticket is left", tickets(bx.b))
    for x in (w1, w2, sniper):
        kill(x)
    p2.kill()


def t_a_waiter_whose_ticket_is_removed_writes_it_again_in_its_place():
    """RIMMANDRAKE_RESTAGE_ROUND_2_OF_THE_EXPLOSIVEKNOCKBACK_SITTING (SteveDesktop, 2026-12-14/15): a waiter's ticket
    vanished from every queue within an hour, the wait went on printing "0 ahead of you", and two later takes of a freed
    Steve1 passed it. The waiter writes its own ticket again, under its own id, on the poll after it is gone."""
    bx, _far = world()
    holder = hold(bx, "b")
    w1, w2, sniper = sleeper(), sleeper(), sleeper()
    p1 = spawn(bx, w1, "wait", "b", "--for", "first in line", "--poll", "1")
    until(lambda: tickets(bx.b))
    p2 = spawn(bx, w2, "wait", "b", "--for", "second in line", "--poll", "1")

    def expect_ahead(count, phase):
        progress = bytearray()
        expected = ("; %d ahead of you;" % count).encode()

        def reported():
            if select.select([p2.stderr], [], [], 0)[0]:
                progress.extend(os.read(p2.stderr.fileno(), 4096))
            return expected in progress

        check(until(reported, 10), "second waiter reports %d ahead %s" % (count, phase), progress)

    expect_ahead(1, "before removal")
    original = tickets(bx.b)
    # Progress prints on a change. Let the second waiter restore alone so it sees the count fall first.
    p1.send_signal(signal.SIGSTOP)
    try:
        os.waitpid(p1.pid, os.WUNTRACED)
        shutil.rmtree(bx.b + ".queue")
        expect_ahead(0, "while the first ticket is missing")
    finally:
        p1.send_signal(signal.SIGCONT)
    expect_ahead(1, "after both tickets return")
    restored = tickets(bx.b)
    check(len(original) == 2 and restored == original, "both waiters restore their original ticket ids",
          (original, restored))
    kill(holder)
    r = bx.gl("claim", "b", "--for", "sniper", pid=sniper.pid)
    check(r.returncode == 75 and "QUEUED" in r.stdout, "a plain claim is refused by the rewritten queue",
          (r.returncode, r.stdout, r.stderr))
    rc1, out1, err1 = finish(p1, 20)
    check(rc1 == 0 and bx.lock(bx.b)["identity"]["pid"] == w1.pid, "the first waiter still gets the freed game",
          (rc1, out1, err1, bx.lock(bx.b)))
    for x in (w1, w2, sniper):
        kill(x)
    p2.kill()


def t_wait_json_prints_one_answer_when_it_claims():
    """RIMMANDRAKE_RESTAGE_ROUND_2_OF_THE_EXPLOSIVEKNOCKBACK_SITTING (SteveDesktop 09:11 PST 2026-12-15): `wait --json`
    claimed Steve1, then raised "Circular reference detected" (its answer's `tried` held the answer itself), so the
    caller's script never read the game, ended, and the claim's holder was dead: the next run took the game."""
    bx, _far = world()
    holder = hold(bx, "b")
    w = sleeper()
    p = spawn(bx, w, "wait", "b", "--for", "json caller", "--poll", "1", "--json")
    until(lambda: tickets(bx.b))
    kill(holder)
    rc, out, err = finish(p, 20)
    try:
        ans = json.loads(out)
    except ValueError:
        ans = None
    check(rc == 0 and isinstance(ans, dict) and ans.get("game") == "ArchSmall" and ans.get("ok") is True,
          "wait --json exits 0 with one JSON answer naming the claimed game", (rc, out[-300:], err[-600:]))
    kill(w)


def t_a_dead_waiter_is_skipped():
    bx, _far = world()
    holder = hold(bx, "b")
    w1, w2 = sleeper(), sleeper()
    p1 = spawn(bx, w1, "wait", "b", "--for", "dies", "--poll", "1")
    until(lambda: tickets(bx.b))
    p2 = spawn(bx, w2, "wait", "b", "--for", "survives", "--poll", "1")
    until(lambda: len(tickets(bx.b)) == 2)
    p1.send_signal(signal.SIGKILL)       # no clean-up of its ticket
    p1.wait()
    check(len(tickets(bx.b)) == 2, "a killed waiter leaves its ticket file behind", tickets(bx.b))
    kill(holder)
    rc, out, err = finish(p2, 20)
    check(rc == 0 and "ArchSmall" in out, "the next waiter gets the game past the dead one's ticket", (rc, out, err))
    check(bx.lock(bx.b)["identity"]["pid"] == w2.pid, "the lock names the surviving waiter's caller", bx.lock(bx.b))
    p3 = spawn(bx, sleeper(), "wait", "b", "--for", "dies alone", "--poll", "1")
    until(lambda: len(tickets(bx.b)) == 1)
    p3.send_signal(signal.SIGKILL)       # no live waiter left to sweep this dead ticket before claim runs
    p3.wait()
    check(len(tickets(bx.b)) == 1, "a lone killed waiter leaves its ticket file behind for claim", tickets(bx.b))
    kill(w2)
    r = bx.gl("claim", "b", "--for", "after", pid=sleeper().pid, timeout=30)
    check(r.returncode == 0 and "QUEUED" not in r.stdout, "a dead waiter's ticket never blocks a claim (its stale ticket is "
          "swept)", (r.returncode, r.stdout, r.stderr))
    check(not tickets(bx.b), "the claim swept the dead waiter's ticket file", tickets(bx.b))
    kill(w1)


def t_a_waiter_that_is_stopped_leaves_no_ticket():
    bx, _far = world()
    holder = hold(bx, "b")
    p = spawn(bx, sleeper(), "wait", "b", "--for", "stopped", "--poll", "1")
    until(lambda: tickets(bx.b))
    p.send_signal(signal.SIGTERM)
    rc, out, err = finish(p, 10)
    check(rc not in (None, 0) and not tickets(bx.b), "SIGTERM ends the wait and removes its ticket", (rc, tickets(bx.b), err))
    kill(holder)


def t_wait_takes_a_game_of_the_other_machine_when_this_machines_are_held():
    near, far = world()
    holders = [hold(near, "a"), hold(near, "b")]
    import game_names
    far_holder = [hold(far, x) for x in game_names.letters_on("stevedesktop")]
    w = sleeper()
    p = spawn(near, w, "wait", "--any", "--for", "reach across", "--poll", "1", "--far-poll", "1")
    time.sleep(3)
    check(p.poll() is None, "every game held: the wait goes on")
    kill(far_holder[1])
    rc, out, err = finish(p, 30)
    check(rc == 0 and "Steve2" in out and "Guardian" in out, "the wait takes Steve2 when it frees and says "
          "which machine", (rc, out, err))
    lock = far.lock(far.b)
    check(lock and lock["identity"]["pid"] == w.pid, "the far lock names the caller", lock)
    for x in holders + far_holder[:1] + far_holder[2:] + [w]:
        kill(x)


def t_wait_ends_at_once_when_it_can_look_at_nothing():
    bx, _far = world()
    env = dict(bx.env)
    env.pop("RIMFLOW_DRIVER_LOCK")
    env.pop("RM_INSTANCES_ROOT")
    t0 = time.time()
    r = subprocess.run([sys.executable, GL, "wait", "--any", "--machine", "archmagi", "--for", "blind", "--poll", "1"],
                       env=env, capture_output=True, text=True, timeout=30)
    check(r.returncode == 2 and "COULD NOT LOOK" in r.stdout + r.stderr and time.time() - t0 < 10,
          "no game can be looked at: exit 2 by name at once, never a wait", (r.returncode, r.stdout, r.stderr))


def t_wait_takes_a_flyers_flight_like_any_work():
    """The user lifted the human-only live flight test on 2026-12-19 (c4e05c5be3): an agent claims a game for it."""
    bx, _far = world()
    r = bx.gl("wait", "--any", "--machine", "archmagi", "--for", "watch the hawk fly", "--poll", "1", timeout=30)
    check(r.returncode == 0 and "CLAIMED" in r.stdout, "a flight purpose claims a free game like any other work",
          (r.returncode, r.stdout, r.stderr))


def t_take_back_passes_the_queue():
    bx, _far = world()
    ticket_dir = bx.b + ".queue"
    os.makedirs(ticket_dir)
    s = sleeper()
    with open(os.path.join(ticket_dir, "%020d-%d.json" % (time.time_ns(), s.pid)), "w", encoding="utf-8") as f:
        json.dump({"identity": ident_of(s.pid), "seat": "BENCH", "purpose": "waits", "mod": "OtherMod"}, f)
    r = bx.gl("claim", "b", "--for", "plain", pid=sleeper().pid)
    check(r.returncode == 75 and "QUEUED" in r.stdout, "a plain claim yields to a live ticket", (r.returncode, r.stdout))
    r = bx.gl("take-back", "b", "--mod", "Mine", "--for", "the rerun", pid=sleeper().pid)
    check(r.returncode == 0, "take-back for a given-back game passes the queue", (r.returncode, r.stdout, r.stderr))
    kill(s)


def t_a_claim_with_the_owners_words_passes_the_queue():
    """2026-12-23: `./pipe` held ArchSmall for his walk, so the runs that waited for it could never take it, and their
    tickets still refused the walk's own claim QUEUED, for as long as they waited."""
    bx, _far = world()
    holder = hold(bx, "b")
    waiter = sleeper()
    p = spawn(bx, waiter, "wait", "b", "--for", "a review", "--poll", "30")
    until(lambda: tickets(bx.b))
    walk = sleeper()
    r = bx.gl("claim", "b", "--for", "his walk", "--with-owner", "let's try it out", pid=walk.pid)
    check(r.returncode == 75 and "QUEUED" not in r.stdout, "his words never break a live hold", (r.returncode, r.stdout))
    kill(holder)
    r = bx.gl("claim", "b", "--for", "plain", pid=sleeper().pid)
    check(r.returncode == 75 and "QUEUED" in r.stdout, "a plain claim still yields to the waiter", (r.returncode, r.stdout))
    r = bx.gl("claim", "b", "--for", "his walk", "--with-owner", "let's try it out", pid=walk.pid)
    check(r.returncode == 0, "a claim with his words takes the free game before the waiter", (r.returncode, r.stdout, r.stderr))
    check(p.poll() is None and len(tickets(bx.b)) == 1, "the waiter keeps its place", tickets(bx.b))
    p.kill()
    kill(walk)


def t_the_ticket_names_who_waits():
    bx, _far = world()
    holder = hold(bx, "b")
    p = spawn(bx, sleeper(), "wait", "b", "--for", "named ticket", "--seat", "BENCH", "--poll", "1")
    names = until(lambda: tickets(bx.b))
    rec = {}
    if names:
        with open(os.path.join(bx.b + ".queue", names[0]), encoding="utf-8") as f:
            rec = json.load(f)
    check(rec.get("purpose") == "named ticket" and rec.get("seat") == "BENCH" and rec.get("identity", {}).get("pid") == p.pid,
          "a ticket holds the waiter's purpose, seat and the wait process's identity", rec)
    r = bx.gl("query", "b")
    check("waiting" in r.stdout.lower() and "named ticket" in r.stdout, "query names who is waiting for a held game", r.stdout)
    p.kill()
    kill(holder)


def t_a_waiter_that_ends_keeps_its_place_for_the_same_job():
    """2026-12-22, Guardian: Contagion queued on Steve2 at 12:04 with 3 ahead, its 50-minute waiter ended at 12:54, and the
    waiter it armed at once stood behind a run that had queued at 12:18. A ticket lived only while its process lived."""
    bx, _far = world()
    holder = hold(bx, "b")
    one, two = as_job(bx, "SOLO: One review"), as_job(bx, "SOLO: Two review")
    w1, w2 = sleeper(), sleeper()
    p1 = spawn(one, w1, "wait", "b", "--for", "look one", "--poll", "0.3")
    place = until(lambda: tickets(bx.b))
    p2 = spawn(two, w2, "wait", "b", "--for", "look two", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    rc, out, err = stop(p1, times=2)
    end = last_line(out)
    check(rc == 143 and "NOT YOURS" in end and "is kept until" in end and "0 ahead" in end,
          "a stopped waiter ends non-zero, and its last line says the game is not its own and until when its place is kept",
          (rc, out, err))
    r = bx.gl("query", "b")
    check("1 waiting" in r.stdout and "look one (place kept until" in r.stdout,
          "query tells the live waiter from the kept place", r.stdout)
    w1b = sleeper()       # a new session of the same job, with other words for the look
    p1b = spawn(one, w1b, "wait", "b", "--for", "look one, again", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    check(tickets(bx.b)[:1] == place and not tickets(bx.b, ".kept"), "the same job's new waiter stands in the old place",
          (place, tickets(bx.b), tickets(bx.b, ".kept")))
    kill(holder)
    rc, out, err = finish(p1b, 20)
    check(rc == 0 and bx.lock(bx.b)["identity"]["pid"] == w1b.pid and p2.poll() is None,
          "the freed game goes to the job that waited longest, across its new arm", (rc, out, err, bx.lock(bx.b)))
    for x in (w1, w1b, w2, p2):
        kill(x)


def t_an_absent_waiter_never_blocks_the_next_in_line():
    bx, _far = world()
    holder = hold(bx, "b")
    one, two = as_job(bx, "SOLO: One review"), as_job(bx, "SOLO: Two review")
    p1 = spawn(one, sleeper(), "wait", "b", "--for", "absent", "--poll", "0.3")
    until(lambda: tickets(bx.b))
    w2, w3 = sleeper(), sleeper()
    p2 = spawn(two, w2, "wait", "b", "--for", "present", "--poll", "0.3")
    p3 = None
    until(lambda: len(tickets(bx.b)) == 2)
    p3 = spawn(as_job(bx, "SOLO: Three review"), w3, "wait", "b", "--for", "third", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 3)
    stop(p1)
    kill(holder)
    t0 = time.time()
    rc, out, err = finish(p2, 20)
    check(rc == 0 and time.time() - t0 < 6 and bx.lock(bx.b)["identity"]["pid"] == w2.pid,
          "a free game goes at once to the first live waiter, past the kept place", (rc, out, err, time.time() - t0))
    w1b = sleeper()
    p1b = spawn(one, w1b, "wait", "b", "--for", "back again", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    kill(w2)
    rc, out, err = finish(p1b, 20)
    check(rc == 0 and bx.lock(bx.b)["identity"]["pid"] == w1b.pid and p3.poll() is None,
          "the one that came back inside its grace is first again", (rc, out, err, bx.lock(bx.b)))
    for x in (w1b, w3, p3):
        kill(x)


def t_a_place_is_dropped_after_its_grace():
    bx, _far = world()
    holder = hold(bx, "b")
    one = as_job(bx, "SOLO: One review", RM_PLACE_GRACE_S="1")
    p1 = spawn(one, sleeper(), "wait", "b", "--for", "late", "--poll", "0.3")
    place = until(lambda: tickets(bx.b))
    p2 = spawn(as_job(bx, "SOLO: Two review", RM_PLACE_GRACE_S="1"), sleeper(), "wait", "b", "--for", "stays", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    stop(p1)
    check(len(tickets(bx.b, ".kept")) == 1, "the place is kept first", tickets(bx.b, ".kept"))
    check(until(lambda: not tickets(bx.b, ".kept"), 10), "the place is gone after its grace", tickets(bx.b, ".kept"))
    p1b = spawn(one, sleeper(), "wait", "b", "--for", "late", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    check(len(tickets(bx.b)) == 2 and place[0] not in tickets(bx.b), "a job that comes back after its grace joins at the back",
          (place, tickets(bx.b)))
    for x in (holder, p1b, p2):
        kill(x)
    bx2, _far = world()
    holder2 = hold(bx2, "b")
    one2 = as_job(bx2, "SOLO: One review", RM_PLACE_GRACE_S="1")
    p3 = spawn(one2, sleeper(), "wait", "b", "--for", "late unswept", "--poll", "0.3")
    place2 = until(lambda: tickets(bx2.b))
    old = spawn_old(bx2, sleeper(), "SOLO: Old review - look")
    stop(p3)
    time.sleep(1.3)
    check(len(tickets(bx2.b, ".kept")) == 1, "beside an old waiter the expired kept place is still on disk",
          tickets(bx2.b, ".kept"))
    p3b = spawn(one2, sleeper(), "wait", "b", "--for", "late unswept", "--poll", "0.3")
    until(lambda: len(tickets(bx2.b)) == 2)
    check(len(tickets(bx2.b)) == 2 and place2[0] not in tickets(bx2.b) and not tickets(bx2.b, ".kept"),
          "a returning job drops an unswept expired place itself and joins at the back",
          (place2, tickets(bx2.b), tickets(bx2.b, ".kept")))
    for x in (holder2, p3b, old):
        kill(x)


def _age_kept(path, secs):
    """Make every kept place of the game whose lock is `path` look as if its waiter left `secs` ago."""
    d = path + ".queue"
    for n in tickets(path, ".kept"):
        t = time.time() - secs
        os.utime(os.path.join(d, n), (t, t))


def t_a_place_outlives_the_longest_measured_re_arm_gap():
    """HanSolo's lock history to 2026-12-22 16:00 PST, both machines: 57 waits armed again after a 124 or 143 end, 13 of them
    after more than 10 min (Miasma 1599 s and 1292 s, Contagion 3047 s). Each of those stood last again under a 10-min grace."""
    bx, _far = world()
    holder = hold(bx, "b")
    one = as_job(bx, "SOLO: One review")
    p1 = spawn(one, sleeper(), "wait", "b", "--for", "long gap", "--poll", "0.3")
    place = until(lambda: tickets(bx.b))
    p2 = spawn(as_job(bx, "SOLO: Two review"), sleeper(), "wait", "b", "--for", "came later", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    old_t = time.time() - 4000
    os.utime(os.path.join(bx.b + ".queue", place[0]), (old_t, old_t))
    stop(p1)
    r0 = bx.gl("query", "b")
    check(len(tickets(bx.b, ".kept")) == 1 and "place kept" in r0.stdout,
          "a long-waiting ticket's kept place measures grace from when the waiter left, not when it queued",
          (tickets(bx.b, ".kept"), r0.stdout))
    _age_kept(bx.b, 3047 + 60)           # the longest measured re-arm gap, and a minute more
    p1b = spawn(one, sleeper(), "wait", "b", "--for", "long gap", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    check(tickets(bx.b)[:1] == place and not tickets(bx.b, ".kept"),
          "a job that re-arms 52 min after its waiter ended stands in its old place", (place, tickets(bx.b), tickets(bx.b, ".kept")))
    stop(p1b)
    _age_kept(bx.b, 3600 + 60)
    r = bx.gl("query", "b")
    check(not tickets(bx.b, ".kept") and "place kept" not in r.stdout, "a place an hour and a minute old is gone",
          (tickets(bx.b, ".kept"), r.stdout))
    for x in (holder, p2):
        kill(x)


def t_a_job_that_gets_a_game_keeps_no_old_place():
    """With an hour's grace a job's place on a game it no longer waits for would outlive its whole turn on another game: back
    within the hour, it would stand first again, before every run that waited through that turn."""
    bx, _far = world()
    ha, hb = hold(bx, "a"), hold(bx, "b")
    one = as_job(bx, "SOLO: One review")
    w1 = sleeper()
    pb = spawn(one, w1, "wait", "b", "--for", "b first", "--poll", "0.3")
    until(lambda: tickets(bx.b))
    p2 = spawn(as_job(bx, "SOLO: Two review"), sleeper(), "wait", "b", "--for", "waits through", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    stop(pb)
    check(len(tickets(bx.b, ".kept")) == 1, "the place on b is kept", tickets(bx.b, ".kept"))
    pa = spawn(one, w1, "wait", "a", "--for", "then a", "--poll", "0.3")
    until(lambda: tickets(bx.a))
    kill(ha)
    rc, out, err = finish(pa, 20)
    check(rc == 0 and not tickets(bx.b, ".kept"), "the job that got a game has no place left in this machine's other queues",
          (rc, out, err, tickets(bx.b, ".kept")))
    for x in (hb, w1, p2):
        kill(x)


def t_a_ticket_of_an_earlier_boot_becomes_a_kept_place():
    """Guardian hung at 15:07 PST on 2026-12-22 and booted again at 15:45: every waiter was gone with no clean-up, and its
    ticket names a boot that is over. The run's next wait after the boot must find its place."""
    bx, _far = world()
    holder = hold(bx, "b")
    d = bx.b + ".queue"
    os.makedirs(d, exist_ok=True)
    tid = "%020d-%d" % (time.time_ns() - 3000 * 10 ** 9, 4242)
    old = {"identity": dict(ident_of(os.getpid()), boot_id="0-earlier-boot"), "seat": "HANSOLO", "purpose": "before the hang",
           "job": "SOLO: One review", "since": "2026-12-22T22:30:00Z", "games": ["ArchSmall"]}
    with open(os.path.join(d, tid + ".json"), "w", encoding="utf-8") as f:
        json.dump(old, f)
    old_t = time.time() - 4000
    os.utime(os.path.join(d, tid + ".json"), (old_t, old_t))
    p2 = spawn(as_job(bx, "SOLO: Two review"), sleeper(), "wait", "b", "--for", "after the boot", "--poll", "0.3")
    until(lambda: tickets(bx.b) and tickets(bx.b, ".kept"))
    check(tickets(bx.b, ".kept") == [tid + ".kept"], "the first reader after the boot turns the old ticket into a kept place",
          (tickets(bx.b), tickets(bx.b, ".kept")))
    p1 = spawn(as_job(bx, "SOLO: One review"), sleeper(), "wait", "b", "--for", "after the boot", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    check(tickets(bx.b)[:1] == [tid + ".json"], "the job's first wait after the boot stands where it stood before",
          tickets(bx.b))
    for x in (holder, p1, p2):
        kill(x)


def t_a_kept_place_is_only_its_own_jobs():
    bx, _far = world()
    holder = hold(bx, "b")
    p1 = spawn(as_job(bx, "SOLO: One review"), sleeper(), "wait", "b", "--for", "x", "--poll", "0.3")
    place = until(lambda: tickets(bx.b))
    stop(p1)
    p2 = spawn(as_job(bx, "SOLO: Two review"), sleeper(), "wait", "b", "--for", "x", "--poll", "0.3")
    until(lambda: tickets(bx.b))
    check(tickets(bx.b) != place and len(tickets(bx.b, ".kept")) == 1, "another job never takes the place, whatever its purpose",
          (place, tickets(bx.b), tickets(bx.b, ".kept")))
    p1b = spawn(as_job(bx, "SOLO: One review"), sleeper(), "wait", "b", "--for", "y", "--poll", "0.3")
    p1c = spawn(as_job(bx, "SOLO: One review"), sleeper(), "wait", "b", "--for", "y", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 3)
    check(len(tickets(bx.b)) == 3 and tickets(bx.b)[:1] == place, "of two new waiters of one job, one takes the place",
          (place, tickets(bx.b)))
    for x in (holder, p1b, p1c, p2):
        kill(x)


def t_a_kept_place_that_cannot_be_read_is_not_dropped():
    import builtins
    import errno
    import game_wait as W
    from unittest.mock import patch
    lock = os.path.join(TMP, "unreadable", "DRIVER_LOCK.json")
    W.enqueue(lock, "00000000000000000001-1", {"identity": {}, "job": "SOLO: One review", "since": "s"})
    check(W.live_tickets(lock) == [] and len(tickets(lock, ".kept")) == 1, "a place is kept", tickets(lock, ".kept"))
    real = builtins.open

    def no_memory(path, *a, **k):
        if str(path).endswith(".kept"):
            raise OSError(errno.ENOMEM, "Cannot allocate memory")
        return real(path, *a, **k)
    with patch.object(builtins, "open", no_memory):
        seen = W.kept_places(lock)
    check(seen == [] and len(tickets(lock, ".kept")) == 1,
          "a kept place whose file cannot be read this once stays on disk", (seen, tickets(lock, ".kept")))
    back = W.take_place(lock, "SOLO: One review")
    check(back and back[0] == "00000000000000000001-1", "and its job still gets it back", back)
    W.enqueue(lock, "00000000000000000002-1", {"identity": {}, "job": "SOLO: Two review"})
    W.live_tickets(lock)
    gone = os.path.join(lock + ".queue", "00000000000000000002-1.kept")
    os.utime(gone, (1, 1))
    with patch.object(builtins, "open", no_memory):
        W.kept_places(lock)
    check(not os.path.exists(gone), "past its grace an unreadable place is dropped all the same")


def t_a_killed_waiter_keeps_its_place_too():
    bx, _far = world()
    holder = hold(bx, "b")
    one = as_job(bx, "SOLO: One review")
    p1 = spawn(one, sleeper(), "wait", "b", "--for", "x", "--poll", "0.3")
    place = until(lambda: tickets(bx.b))
    p2 = spawn(as_job(bx, "SOLO: Two review"), sleeper(), "wait", "b", "--for", "x", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    p1.kill()
    p1.wait()
    check(until(lambda: tickets(bx.b, ".kept")), "the next reader turns a killed waiter's ticket into a kept place", tickets(bx.b))
    p1b = spawn(one, sleeper(), "wait", "b", "--for", "x", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    check(tickets(bx.b)[:1] == place, "the same job stands in it again", (place, tickets(bx.b)))
    for x in (holder, p1b, p2):
        kill(x)


def t_a_waiter_of_the_old_code_works_beside_the_new_code():
    """19 runs waited with the old code in memory when the kept place landed. An old waiter deletes a dead ticket and lists
    `.json` files only, so a kept place must live in a file it does not touch, and a re-taken place must be a ticket it obeys."""
    bx, _far = world()
    holder = hold(bx, "b")
    one = as_job(bx, "SOLO: One review")
    p1 = spawn(one, sleeper(), "wait", "b", "--for", "new code", "--poll", "0.3")
    place = until(lambda: tickets(bx.b))
    wo = sleeper()
    old = spawn_old(bx, wo, "SOLO: Old review - look")
    stop(p1)
    time.sleep(1)                               # three polls of the old waiter
    check(len(tickets(bx.b, ".kept")) == 1, "an old waiter's sweep leaves the kept place alone", tickets(bx.b, ".kept"))
    w1b = sleeper()
    p1b = spawn(one, w1b, "wait", "b", "--for", "new code", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    check(tickets(bx.b)[:1] == place, "the re-taken place stands before the old waiter's ticket", (place, tickets(bx.b)))
    kill(holder)
    rc, out, err = finish(p1b, 20)
    check(rc == 0 and old.poll() is None and bx.lock(bx.b)["identity"]["pid"] == w1b.pid,
          "the old waiter lets the re-taken place go first", (rc, out, err, old.poll()))
    kill(w1b)
    rc, out, err = finish(old, 20)
    check(rc == 0 and bx.lock(bx.b)["identity"]["pid"] == wo.pid, "then the old waiter gets the game", (rc, out, err))
    kill(wo)
    holder = hold(bx, "b")
    old = spawn_old(bx, sleeper(), "SOLO: Old review - look")
    r = bx.gl("claim", "b", "--for", "sniper", pid=sleeper().pid)
    p2 = spawn(as_job(bx, "SOLO: Two review"), sleeper(), "wait", "b", "--for", "behind", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    kill(holder)
    rc, out, err = finish(old, 20)
    check(r.returncode == 75 and rc == 0 and p2.poll() is None, "a new waiter stands behind an old one that came first",
          (r.stdout, rc, out, err, p2.poll()))
    kill(p2)


def t_a_job_that_gets_one_game_leaves_the_other_queue():
    """BlueDesert, TheRot and Greentide each queued on two games with one waiter per game (2026-12-22). The second waiter
    took the second game as well when its turn came, and the queue behind it waited for a game nobody drove."""
    bx, _far = world()
    ha, hb = hold(bx, "a"), hold(bx, "b")
    one = as_job(bx, "SOLO: One review")
    w1, w2 = sleeper(), sleeper()
    pa = spawn(one, w1, "wait", "a", "--for", "either game", "--poll", "0.3")
    pb = spawn(one, w1, "wait", "b", "--for", "either game", "--poll", "0.3")
    until(lambda: tickets(bx.a) and tickets(bx.b))
    p2 = spawn(as_job(bx, "SOLO: Two review"), w2, "wait", "b", "--for", "next in line", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    kill(ha)
    rc, out, err = finish(pa, 20)
    check(rc == 0, "the first waiter gets its game", (rc, out, err))
    rc, out, err = finish(pb, 10)
    check(rc == 75 and "NOT YOURS" in last_line(out) and "ArchBig" in last_line(out) and not tickets(bx.b, ".kept"),
          "the job's other waiter ends, says which game the job got, and keeps no place", (rc, out, err, tickets(bx.b, ".kept")))
    kill(hb)
    rc, out, err = finish(p2, 20)
    check(rc == 0 and bx.lock(bx.b)["identity"]["pid"] == w2.pid, "the other queue goes on to the next job", (rc, out, err))
    p3 = spawn(one, w1, "wait", "b", "--for", "a second game on purpose", "--poll", "0.3")
    until(lambda: tickets(bx.b))
    time.sleep(1.5)
    check(p3.poll() is None, "a wait armed while the job already holds a game is a wait for a second game: it goes on",
          p3.poll())
    for x in (w1, w2, p3):
        kill(x)


def t_a_waiter_that_can_claim_nothing_gives_the_front_of_the_line_up():
    """LanternDeeps (ArchBig, 35 min) and TheRot (Steve3, 100 min), 2026-12-22: at the front of the queue of a FREE game the
    claim read COULD NOT LOOK (the companion's source could not be hashed), and the waiter sat there while all behind it waited."""
    bx, _far = world()
    holder = hold(bx, "b")
    one = as_job(bx, "SOLO: One review", RM_BLIND_END_S="1")
    p1 = spawn(one, sleeper(), "wait", "b", "--for", "blind later", "--poll", "0.3")
    until(lambda: tickets(bx.b))
    w2 = sleeper()
    p2 = spawn(as_job(bx, "SOLO: Two review"), w2, "wait", "b", "--for", "next", "--poll", "3")
    until(lambda: len(tickets(bx.b)) == 2)
    until(lambda: select.select([p1.stderr], [], [], 0)[0] and select.select([p2.stderr], [], [], 0)[0])
    # both completed a first pass (QUEUED): a waiter whose first look met the broken lock would end at it too
    with open(bx.b, encoding="utf-8") as f:
        good_lock = f.read()
    with open(bx.b, "w", encoding="utf-8") as f:
        f.write("not a lock")
    time.sleep(0.5)                                              # transient COULD NOT LOOK (< RM_BLIND_END_S)
    check(p1.poll() is None, "a single transient COULD NOT LOOK pass never ends the wait before RM_BLIND_END_S", p1.poll())
    tmp_lock = bx.b + ".restore"
    with open(tmp_lock, "w", encoding="utf-8") as f:
        f.write(good_lock)
    os.replace(tmp_lock, bx.b)
    time.sleep(0.7)                                              # past RM_BLIND_END_S since the transient glitch; lock is HELD again
    check(p1.poll() is None, "a recovered lock resets the blind timer and keeps the wait alive", p1.poll())
    with open(bx.b, "w", encoding="utf-8") as f:
        f.write("not a lock")
    t0 = time.time()
    rc, out, err = finish(p1, 15)
    elapsed = time.time() - t0
    check(rc == 2 and "COULD NOT LOOK" in out and "NOT YOURS" in last_line(out) and elapsed >= 0.9,
          "a waiter whose games all read could not look, pass after pass for RM_BLIND_END_S, ends with the cause",
          (rc, elapsed, out, err))
    check(len(tickets(bx.b, ".kept")) == 1, "its place is kept for the arm that repairs the cause", tickets(bx.b, ".kept"))
    kill(p2)
    kill(holder)
    bx2, _far = world()
    holder2 = hold(bx2, "b")
    p0 = spawn(as_job(bx2, "SOLO: Zero review"), sleeper(), "wait", "b", "--for", "ahead first", "--poll", "0.3")
    until(lambda: tickets(bx2.b))
    old_one = as_job(bx2, "SOLO: One review", RM_BLIND_END_S="1",
                     RM_COMPANION_DLL_B=os.path.join(bx2.d, "missing.dll"))
    p_old = spawn(old_one, sleeper(), "wait", "b", "--for", "old companion", "--poll", "0.3")
    until(lambda: len(tickets(bx2.b)) == 2)
    w_after = sleeper()
    p_after = spawn(as_job(bx2, "SOLO: Two review"), w_after, "wait", "b", "--for", "behind old", "--poll", "0.3")
    until(lambda: len(tickets(bx2.b)) == 3)
    until(lambda: select.select([p_old.stderr], [], [], 0)[0])   # p_old completed its first pass (QUEUED behind p0)
    stop(p0)                                    # p_old reaches the front of the queue and hits OLD COMPANION
    t0 = time.time()
    rc, out, err = finish(p_old, 15)
    elapsed_old = time.time() - t0
    check(rc == 4 and "OLD COMPANION" in out and "NOT YOURS" in last_line(out) and elapsed_old >= 0.85,
          "a waiter whose games all read OLD COMPANION, pass after pass for RM_BLIND_END_S, ends with exit 4 and the cause",
          (rc, elapsed_old, out, err))
    kept_jobs = []
    for n in tickets(bx2.b, ".kept"):
        with open(os.path.join(bx2.b + ".queue", n), encoding="utf-8") as f:
            kept_jobs.append(json.load(f).get("job"))
    check("SOLO: One review" in kept_jobs, "the old-companion waiter keeps its place for the arm that repairs it", kept_jobs)
    kill(holder2)
    rc2, out2, err2 = finish(p_after, 15)
    check(rc2 == 0 and bx2.lock(bx2.b)["identity"]["pid"] == w_after.pid,
          "once the old-companion waiter gives up the front, the waiter behind it claims the freed game", (rc2, out2, err2))
    kill(w_after)
    bx3, _far = world()
    ha = hold(bx3, "a")
    with open(bx3.b, "w", encoding="utf-8") as f:
        f.write("not a lock")
    w3 = sleeper()
    p3 = spawn(as_job(bx3, "SOLO: One review", RM_BLIND_END_S="1"), w3,
               "wait", "--any", "--machine", "archmagi", "--for", "one blind one held", "--poll", "0.3")
    until(lambda: tickets(bx3.a))
    time.sleep(1.6)
    check(p3.poll() is None, "one COULD NOT LOOK game beside a HELD wanted game never ends the wait", p3.poll())
    kill(ha)
    rc3, out3, err3 = finish(p3, 15)
    check(rc3 == 0 and "ArchBig" in out3 and bx3.lock(bx3.a)["identity"]["pid"] == w3.pid,
          "the wait goes on past RM_BLIND_END_S and claims the held game once it frees", (rc3, out3, err3))
    kill(w3)


def t_a_waiter_that_may_not_take_a_free_game_lets_the_next_one_take_it():
    """Steve1, 2026-12-30: free from 10:30 to 10:45 PST with six runs in its queue. The first of them wanted any game; Steve1's
    companion was old for it and its other games were held, so it neither took Steve1 nor ended, and nobody behind it could."""
    bx, _far = world()
    ha, hb = hold(bx, "a"), hold(bx, "b")
    w1 = sleeper()
    first = spawn(as_job(bx, "SOLO: One review", RM_COMPANION_DLL_B=os.path.join(bx.d, "missing.dll")), w1,
                  "wait", "--any", "--machine", "archmagi", "--for", "any game", "--poll", "0.3")
    until(lambda: tickets(bx.b))
    until(lambda: select.select([first.stderr], [], [], 0)[0])
    w2 = sleeper()
    second = spawn(as_job(bx, "SOLO: Two review"), w2, "wait", "b", "--for", "behind", "--poll", "0.3")
    until(lambda: len(tickets(bx.b)) == 2)
    kill(hb)
    rc, out, err = finish(second, 15)
    check(rc == 0 and bx.lock(bx.b)["identity"]["pid"] == w2.pid,
          "the run behind a waiter whose companion check refuses the free game takes it", (rc, out, err))
    check(first.poll() is None and len(tickets(bx.b)) == 1, "the refused waiter waits on, with its place", (first.poll(), tickets(bx.b)))
    kill(ha)
    rc, out, err = finish(first, 15)
    check(rc == 0 and "ArchBig" in out, "it takes another wanted game once that is free", (rc, out, err))
    kill(w1)
    kill(w2)
    # STAYS GREEN: a waiter that may take the game keeps the front, and gets it back when its refusal ends
    bx2, _far = world()
    ha2, hb2 = hold(bx2, "a"), hold(bx2, "b")
    w3, w4 = sleeper(), sleeper()
    third = spawn(as_job(bx2, "SOLO: Three review"), w3, "wait", "--any", "--machine", "archmagi", "--for", "any game", "--poll", "0.3")
    until(lambda: tickets(bx2.b))
    until(lambda: select.select([third.stderr], [], [], 0)[0])
    fourth = spawn(as_job(bx2, "SOLO: Four review"), w4, "wait", "b", "--for", "behind", "--poll", "0.3")
    until(lambda: len(tickets(bx2.b)) == 2)
    path = os.path.join(bx2.b + ".queue", tickets(bx2.b)[0])
    with open(path, encoding="utf-8") as f:
        rec = json.load(f)
    with open(path + ".t", "w", encoding="utf-8") as f:
        json.dump(dict(rec, refused="OLD COMPANION"), f)
    os.replace(path + ".t", path)

    def mark():
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("refused")
    until(lambda: mark() is None)
    check(mark() is None, "a mark that no longer holds is taken off by its waiter", mark())
    kill(hb2)
    rc, out, err = finish(third, 15)
    check(rc == 0 and bx2.lock(bx2.b)["identity"]["pid"] == w3.pid, "a waiter with no refusal is served first", (rc, out, err))
    for x in (fourth, ha2, w3, w4):
        kill(x)


def t_a_stopped_wait_never_leaves_a_claim():
    """`timeout` reports 124 whatever its command says, so a claim that lands in the same moment as the stop would be a game
    held for a caller that was told it has none."""
    bx, _far = world()
    code = ("import os, signal, sys\nsys.path.insert(0, %r)\nimport game_lock as G, game_wait as W\nreal = G.claim\n"
            "def claim(*a, **k):\n    r = real(*a, **k)\n    os.kill(os.getpid(), signal.SIGTERM)\n    return r\n"
            "G.claim = claim\nsys.argv = ['game_lock.py']\n"
            "sys.exit(G.main(['wait', 'b', '--for', 'x', '--poll', '0.3', '--despite-old-companion', 'test']))\n" % HERE)
    h = sleeper()
    r = subprocess.run([sys.executable, "-c", code], env=dict(as_job(bx, "SOLO: One review").env, RM_DRIVER_PID=str(h.pid)),
                       capture_output=True, text=True, timeout=30)
    check(r.returncode == 143 and "NOT YOURS" in last_line(r.stdout) and bx.lock(bx.b) is None,
          "a claim that lands as the wait is stopped is released, and the last line says NOT YOURS",
          (r.returncode, r.stdout, r.stderr, bx.lock(bx.b)))

    near, far = world()
    holders = [hold(near, "a"), hold(near, "b")]
    h = sleeper()
    mark = os.path.join(near.d, "far_claim.out")
    r = as_job(near, "SOLO: One review", RM_FAR_STUB_STOP=mark).gl("wait", "--any", "--for", "x", "--poll", "0.3",
                                                                   pid=h.pid, timeout=30)
    landed = ""
    if os.path.isfile(mark):
        with open(mark, encoding="utf-8") as f:
            landed = f.read()
    check('"ok": true' in landed and r.returncode == 143 and "NOT YOURS" in last_line(r.stdout) and far.lock(far.a) is None,
          "a far claim that lands as the wait is stopped is released too", (landed, r.returncode, r.stdout, r.stderr,
                                                                             far.lock(far.a)))
    for p in holders + [h]:
        kill(p)


def t_a_stopped_wait_with_no_reader_never_exits_0():
    bx, _far = world()
    holder = hold(bx, "b")
    p = spawn(as_job(bx, "SOLO: One review"), sleeper(), "wait", "b", "--for", "x", "--poll", "0.3")
    until(lambda: tickets(bx.b))
    p.stdout.close()                            # the caller's pipe is gone (`wait ... | tail`, the tail killed)
    p.send_signal(signal.SIGTERM)
    rc = p.wait(15)
    check(rc == 143 and len(tickets(bx.b, ".kept")) == 1, "its exit code is the stop's, never 0, and the place is kept",
          (rc, tickets(bx.b, ".kept")))
    p.stdout = None
    kill(holder)


def t_the_shared_wsl_relay_is_no_ones_process_tree():
    """2026-12-22 13:19, Steve1: the Abyss run's orphaned waiter had WSL's relay (/init, comm "Relay(2358891)") as its parent
    and claimed the game under that pid, an ancestor of every run. Four other waiters read "already held by this process
    tree" and exited 0; GelatinousSlime restarted the game under Abyss."""
    import driver_lock as D
    import game_lock as G
    from unittest.mock import patch
    shared = ("Relay(2358891)", "SessionLeader", "init(Ubuntu)", "tmux: server")
    for comm in shared:
        chain = {500: (400, "bash"), 400: (300, "claude"), 300: (2, comm)}
        held = {"identity": {"pid": 300, "start": 1.0, "boot_id": "b", "platform": "wsl", "host": D._local_host()},
                "purpose": "SOLO: Abyss review - first look"}
        with patch.object(D, "_comm", side_effect=lambda p, chain=chain: chain.get(p, (0, ""))[1]), \
             patch.object(D, "_ppid", side_effect=lambda p, chain=chain: chain.get(p, (0, ""))[0]), \
             patch.object(D, "_proc_start", return_value=1.0), patch.object(D, "current_boot_id", return_value="b"), \
             patch.object(G.os, "getpid", return_value=500), \
             patch.object(D, "my_identity", return_value=dict(held["identity"], pid=400)), \
             patch.dict(os.environ):
            os.environ.pop("RM_GAME_JOB", None)
            os.environ.pop("RM_ROLE_UNIT", None)
            check(not G.in_my_tree(held["identity"], held),
                  "a hold whose holder is %s is in no caller's tree" % comm)
            os.environ["RM_GAME_JOB"] = "SOLO: Slime review"
            check(not G.in_my_tree(held["identity"], held), "another job does not own a hold on %s" % comm)
            os.environ["RM_GAME_JOB"] = "SOLO: Abyss review"
            check(G.in_my_tree(held["identity"], held),
                  "the job that took a hold on %s still owns it, and can release it" % comm)
    for comm in shared:
        with patch.object(D, "_ppid", return_value=292), patch.object(D.os, "getppid", return_value=292), \
             patch.object(D, "_comm", side_effect=lambda p, comm=comm: comm if p == 292 else "python3"), \
             patch.object(D.os, "getpid", return_value=555), patch.dict(os.environ):
            os.environ.pop("RM_DRIVER_PID", None)
            check(D.owner_pid() == 555, "an orphan under %s never makes it the holder" % comm, D.owner_pid())


def main():
    """With names as arguments, only those tests: split the file over a few processes and they run side by side."""
    want = sys.argv[1:]
    tests = (
        t_claim_any_takes_the_first_free_game_and_says_which,
        t_a_full_list_caller_is_offered_only_the_full_list_game,
        t_claim_any_reaches_a_game_of_the_other_machine,
        t_the_holder_of_a_far_game_refreshes_and_releases_it_from_here,
        t_a_far_machine_that_cannot_be_reached_is_could_not_look_never_free,
        t_wait_returns_the_moment_a_game_is_free,
        t_the_queue_is_first_come_first_served,
        t_a_waiter_whose_ticket_is_removed_writes_it_again_in_its_place,
        t_wait_json_prints_one_answer_when_it_claims,
        t_a_dead_waiter_is_skipped,
        t_a_waiter_that_is_stopped_leaves_no_ticket,
        t_wait_takes_a_game_of_the_other_machine_when_this_machines_are_held,
        t_wait_ends_at_once_when_it_can_look_at_nothing,
        t_wait_takes_a_flyers_flight_like_any_work,
        t_take_back_passes_the_queue,
        t_a_claim_with_the_owners_words_passes_the_queue,
        t_the_ticket_names_who_waits,
        t_a_waiter_that_ends_keeps_its_place_for_the_same_job,
        t_an_absent_waiter_never_blocks_the_next_in_line,
        t_a_place_is_dropped_after_its_grace,
        t_a_place_outlives_the_longest_measured_re_arm_gap,
        t_a_job_that_gets_a_game_keeps_no_old_place,
        t_a_ticket_of_an_earlier_boot_becomes_a_kept_place,
        t_a_kept_place_is_only_its_own_jobs,
        t_a_killed_waiter_keeps_its_place_too,
        t_a_kept_place_that_cannot_be_read_is_not_dropped,
        t_a_waiter_of_the_old_code_works_beside_the_new_code,
        t_a_job_that_gets_one_game_leaves_the_other_queue,
        t_a_waiter_that_can_claim_nothing_gives_the_front_of_the_line_up,
        t_a_waiter_that_may_not_take_a_free_game_lets_the_next_one_take_it,
        t_a_stopped_wait_never_leaves_a_claim,
        t_a_stopped_wait_with_no_reader_never_exits_0,
        t_the_shared_wsl_relay_is_no_ones_process_tree,
    )
    unknown = [n for n in want if n not in [t.__name__ for t in tests]]
    if unknown:
        print("no such test: %s" % ", ".join(unknown))
        return 2
    for t in tests:
        if not want or t.__name__ in want:
            t()
    for p in SG.SLEEPERS + WAITERS:
        if p.poll() is None:
            p.kill()
    print("\n%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
