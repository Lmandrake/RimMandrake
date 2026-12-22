#!/usr/bin/env python3
"""selftest_game_wait.py - the promises of design/specs/2026-12-14-queued-game-wait/boundary.md, one test each.

Every case runs the real `game_lock.py` (verbs `claim --any` and `wait`) against throwaway locks. This machine is a
throwaway Archmagi (games ArchBig = a, ArchSmall = b); the other machine is a second throwaway box that plays
SteveDesktop (Steve1 = a, Steve2 = b), reached through RM_FAR_SSH, a stub that runs the far command with the far box's
environment instead of ssh. Holders and waiters are real processes, named with RM_DRIVER_PID.
"""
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
    _f.write("import json, os, subprocess, sys\n"
             "env = json.load(open(os.environ['RM_FAR_STUB_ENV']))\n"
             "sys.exit(subprocess.run(['bash', '-c', sys.argv[-1]], env=env).returncode)\n")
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


def tickets(path):
    try:
        return sorted(os.listdir(path + ".queue"))
    except OSError:
        return []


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
    far_holder = [hold(far, "a"), hold(far, "b"), hold(far, "c")]
    w = sleeper()
    p = spawn(near, w, "wait", "--any", "--for", "reach across", "--poll", "1", "--far-poll", "1")
    time.sleep(3)
    check(p.poll() is None, "all five games held: the wait goes on")
    kill(far_holder[1])
    rc, out, err = finish(p, 30)
    check(rc == 0 and "Steve2" in out and "Guardian" in out, "the wait takes Steve2 when it frees and says "
          "which machine", (rc, out, err))
    lock = far.lock(far.b)
    check(lock and lock["identity"]["pid"] == w.pid, "the far lock names the caller", lock)
    for x in holders + [far_holder[0], far_holder[2], w]:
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


def main():
    t_claim_any_takes_the_first_free_game_and_says_which()
    t_a_full_list_caller_is_offered_only_the_full_list_game()
    t_claim_any_reaches_a_game_of_the_other_machine()
    t_the_holder_of_a_far_game_refreshes_and_releases_it_from_here()
    t_a_far_machine_that_cannot_be_reached_is_could_not_look_never_free()
    t_wait_returns_the_moment_a_game_is_free()
    t_the_queue_is_first_come_first_served()
    t_a_waiter_whose_ticket_is_removed_writes_it_again_in_its_place()
    t_wait_json_prints_one_answer_when_it_claims()
    t_a_dead_waiter_is_skipped()
    t_a_waiter_that_is_stopped_leaves_no_ticket()
    t_wait_takes_a_game_of_the_other_machine_when_this_machines_are_held()
    t_wait_ends_at_once_when_it_can_look_at_nothing()
    t_wait_takes_a_flyers_flight_like_any_work()
    t_take_back_passes_the_queue()
    t_the_ticket_names_who_waits()
    for p in SG.SLEEPERS + WAITERS:
        if p.poll() is None:
            p.kill()
    print("\n%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
