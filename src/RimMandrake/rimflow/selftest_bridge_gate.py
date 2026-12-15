#!/usr/bin/env python3
"""model.bridge_gate: the check a game-touching tool (modset_builder --apply/--restore) runs first.
BRIDGE_LOCK_CROSS_CLONE_RACE_1 part 2: a tier swap from a window not holding the bridge rewrote the
other window's next load. Game a is judged by its driver lock, the one record (game_lock.py); a machine with no lock
(the Mac) by the ledger. Runs on a throwaway ledger and lock; touches nothing real."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(HERE, "cli.py")
FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def main():
    tmp = tempfile.mkdtemp(prefix="rf_gate_")
    try:
        os.makedirs(os.path.join(tmp, "items"))
        # RM_GAME_INSTANCE/RM_HOST of the caller (a run launched to drive a game) would aim these takes at its real game
        base = {k: v for k, v in os.environ.items() if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID",
                                                                  "RM_GAME_INSTANCE", "RIMFLOW_DRIVER_LOCK")}
        base.update(RIMFLOW_LEDGER=os.path.join(tmp, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(tmp, "items"),
                    RIMFLOW_PROBE="no-reading")

        def gate(seat):
            e = dict(base)
            if seat:
                e["RIMFLOW_SEAT"] = seat
            code = ("import sys; sys.path[:0] = %r; from rimflow import model as m; "
                    "r = m.bridge_gate(m.ambient_window_seat()); print('PASS' if r is None else 'REFUSE ' + r)"
                    % [os.path.dirname(HERE), HERE])
            return subprocess.run([sys.executable, "-c", code], env=e, capture_output=True, text=True).stdout.strip()

        def rf(seat, *args):
            e = dict(base, RIMFLOW_SEAT=seat)
            return subprocess.run([sys.executable, CLI] + list(args), env=e, capture_output=True, text=True)

        check(gate(None) == "PASS", "the owner (no window seat) always passes")
        check(gate("FOUNDRY").startswith("REFUSE") and "does not hold" in gate("FOUNDRY"), "a window with a free bridge is refused")
        rf("FOUNDRY", "bridge", "take", "--for", "swap")
        check(gate("FOUNDRY") == "PASS", "the holder passes")
        check(gate("BENCH").startswith("REFUSE"), "the other window is refused while FOUNDRY holds it")
        # with game a's lock (Archmagi): the lock decides, never the ledger. This test's own process is the live holder
        lock = os.path.join(tmp, "DRIVER_LOCK.json")
        base.update(RIMFLOW_DRIVER_LOCK=lock, RM_HOST="archmagi", RM_DRIVER_PID=str(os.getpid()))
        base.pop("RM_GAME_INSTANCE", None)
        check(gate("FOUNDRY").startswith("REFUSE") and "nobody" in gate("FOUNDRY"),
              "lock: the ledger's FOUNDRY take is not a hold while game a's lock is free: " + gate("FOUNDRY"))
        r = rf("FOUNDRY", "bridge", "take", "--for", "swap")
        check(r.returncode == 0 and gate("FOUNDRY") == "PASS", "lock: the holder passes: " + gate("FOUNDRY"))
        g = gate("BENCH")
        check(g.startswith("REFUSE") and "FOUNDRY" in g, "lock: the other window is refused, naming the holder: " + g)
        with open(lock) as f:
            cur = json.load(f)
        with open(lock, "w") as f:           # another clone's live take (same process here, another seat)
            json.dump(dict(cur, seat="BENCH", clone="/b"), f)
        g = gate("FOUNDRY")
        check(g.startswith("REFUSE") and "BENCH" in g, "lock: a live hold from another clone refuses this ledger's holder: " + g)
        with open(lock, "w") as f:           # its process has ended: free at once, for every seat
            json.dump(dict(cur, seat="BENCH", identity=dict(cur["identity"], pid=999999, start=1.0)), f)
        g = gate("BENCH")
        check(g.startswith("REFUSE") and "nobody" in g, "lock: a holder whose process is gone holds nothing: " + g)
        with open(lock, "w") as f:
            f.write("{not json")
        g = gate("FOUNDRY")
        check(g.startswith("REFUSE") and "could not look" in g, "lock: an unreadable lock refuses (never free): " + g)
        archsmall_by_its_lock(tmp, base)
        stevedesktop_by_its_lock(tmp, base)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%d failed" % len(FAILS))
    return 1 if FAILS else 0


def archsmall_by_its_lock(tmp, base):
    """RIMMANDRAKE_GATE_ARCHSMALL_TIER_SWAP_ON_DRIVER_LOCK_NOT_LEDGER: ArchSmall (archmagi.b) is judged by its own driver
    lock, the one record, as ArchBig is. Seen 2026-11-25: `game_lock.py run ArchSmall -- drive.sh` held the lock, the
    ledger's archmagi.b entry read nobody, and modset_builder's tier swap inside the hold was refused."""
    env = {k: v for k, v in base.items() if k not in ("RIMFLOW_DRIVER_LOCK",)}
    env.update(RM_INSTANCES_ROOT=os.path.join(tmp, "instances"), RM_HOST="archmagi", RM_DRIVER_PID=str(os.getpid()),
               RM_GAME_INSTANCE="b")
    os.makedirs(os.path.join(tmp, "instances", "b"), exist_ok=True)
    lock = os.path.join(tmp, "instances", "b", "DRIVER_LOCK.json")
    root = os.path.dirname(HERE)

    def gate(seat):
        code = ("import sys; sys.path[:0] = %r; from rimflow import model as m; "
                "r = m.bridge_gate(%r, m.ambient_bridge_host()); print('PASS' if r is None else 'REFUSE ' + r)"
                % ([root, HERE], seat))
        p = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
        return (p.stdout.strip() or p.stderr.strip()[-300:])

    g = gate("BENCH")
    check(g.startswith("REFUSE") and "nobody" in g, "ArchSmall: a free lock and an empty ledger entry refuse: " + g)
    code = ("import sys; sys.path.insert(0, %r); import game_lock as gl; r = gl.claim('b', 'tier swap', seat='BENCH'); "
            "print(r.get('ok'), r.get('line'))" % HERE)
    p = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    check(p.stdout.startswith("True") and os.path.exists(lock),
          "ArchSmall: the test claims game b's lock: " + (p.stdout + p.stderr).strip()[-300:])
    g = gate("BENCH")
    check(g == "PASS", "ArchSmall: the lock's live holder passes while the ledger's archmagi.b entry reads nobody: " + g)
    g = gate("FOUNDRY")
    check(g.startswith("REFUSE") and "BENCH" in g, "ArchSmall: another seat is refused, naming the lock's holder: " + g)
    with open(lock) as f:
        cur = json.load(f)
    with open(lock, "w") as f:           # its process has ended: free at once
        json.dump(dict(cur, identity=dict(cur["identity"], pid=999999, start=1.0)), f)
    g = gate("BENCH")
    check(g.startswith("REFUSE") and "nobody" in g, "ArchSmall: a holder whose process is gone holds nothing: " + g)
    with open(lock, "w") as f:
        f.write("{not json")
    g = gate("BENCH")
    check(g.startswith("REFUSE") and "could not look" in g, "ArchSmall: an unreadable lock refuses (never free): " + g)
    os.remove(lock)
    remote = dict(base, RM_HOST="archmagi")

    def remote_gate(seat):
        code = ("import sys; sys.path[:0] = %r; from rimflow import model as m; "
                "r = m.bridge_gate(%r, 'stevedesktop.b'); print('PASS' if r is None else 'REFUSE ' + r)"
                % ([root, HERE], seat))
        return subprocess.run([sys.executable, "-c", code], env=remote, check=True, capture_output=True,
                              text=True).stdout.strip()

    g = remote_gate("BENCH")
    check(g.startswith("REFUSE") and "stevedesktop.b" in g, "Steve2 with no ledger holder refuses: " + g)
    # Seed a remote take directly in the throwaway ledger, without contacting SteveDesktop.
    code = ("import sys; sys.path[:0] = %r; from rimflow import model as m; "
            "m.append({'event': 'bridge', 'state': 'taken', 'host': 'stevedesktop.b', 'seat': 'BENCH'}, %r)"
            % ([root, HERE], remote["RIMFLOW_LEDGER"]))
    subprocess.run([sys.executable, "-c", code], env=remote, check=True, capture_output=True, text=True)
    g = remote_gate("BENCH")
    check(g == "PASS", "Steve2 ledger holder passes: " + g)
    g = remote_gate("FOUNDRY")
    check(g.startswith("REFUSE") and "BENCH" in g and "stevedesktop.b" in g,
          "Steve2 refuses another seat, naming the ledger holder: " + g)


def stevedesktop_by_its_lock(tmp, base):
    """Running on SteveDesktop (RM_HOST=stevedesktop), Steve1 (stevedesktop) and Steve2 (stevedesktop.b) are local
    games judged by their own driver locks, as ArchBig and ArchSmall are on Archmagi. Seen 2026-12-13: walk_stage.py on
    Steve2 held Steve2's lock through game_lock.run, the ledger entry for stevedesktop.b read nobody, and
    modset_builder --apply was refused. ArchBig read from SteveDesktop stays judged by the ledger."""
    root = os.path.dirname(HERE)
    sroot = os.path.join(tmp, "steve")
    s_inst = os.path.join(sroot, "instances")
    os.makedirs(os.path.join(s_inst, "b"), exist_ok=True)
    os.makedirs(os.path.join(sroot, "items"), exist_ok=True)
    s_ledger = os.path.join(sroot, "events.jsonl")
    s_base = {k: v for k, v in base.items() if k not in ("RIMFLOW_DRIVER_LOCK", "RM_GAME_INSTANCE", "RM_INSTANCES_ROOT")}
    s_base.update(RIMFLOW_LEDGER=s_ledger, RIMFLOW_ITEMS=os.path.join(sroot, "items"),
                  RM_CONTROL_DB=os.path.join(sroot, "control.db"),
                  RM_HOST="stevedesktop", RM_DRIVER_PID=str(os.getpid()), RM_INSTANCES_ROOT=s_inst)

    def probe(env, seat, host_expr="m.ambient_bridge_host()"):
        code = ("import sys; sys.path[:0] = %r; from rimflow import model as m; "
                "r = m.bridge_gate(%r, %s); print('PASS' if r is None else 'REFUSE ' + r)"
                % ([root, HERE], seat, host_expr))
        p = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
        return (p.stdout.strip() or p.stderr.strip()[-300:])

    # Steve2 (stevedesktop.b) on SteveDesktop
    env_b = dict(s_base, RM_GAME_INSTANCE="b")
    lock_b = os.path.join(s_inst, "b", "DRIVER_LOCK.json")
    g = probe(env_b, "BENCH")
    check(g.startswith("REFUSE") and "nobody" in g, "Steve2 local: free lock and empty ledger refuse: " + g)
    p = subprocess.run([sys.executable, "-c",
                        "import sys; sys.path.insert(0, %r); import game_lock as gl; "
                        "r = gl.claim('b', 'walk stage', seat='BENCH'); print(r.get('ok'), r.get('line'))" % HERE],
                       env=env_b, capture_output=True, text=True)
    check(p.stdout.startswith("True") and os.path.exists(lock_b),
          "Steve2 local: claim b's lock: " + (p.stdout + p.stderr).strip()[-300:])
    g = probe(env_b, "BENCH")
    check(g == "PASS", "Steve2 local: lock holder passes while ledger reads nobody: " + g)
    g = probe(env_b, "FOUNDRY")
    check(g.startswith("REFUSE") and "BENCH" in g, "Steve2 local: another seat refused naming lock holder: " + g)
    with open(lock_b) as f:
        cur = json.load(f)
    with open(lock_b, "w") as f:
        json.dump(dict(cur, identity=dict(cur["identity"], pid=999999, start=1.0)), f)
    g = probe(env_b, "BENCH")
    check(g.startswith("REFUSE") and "nobody" in g, "Steve2 local: dead holder holds nothing: " + g)
    with open(lock_b, "w") as f:
        f.write("{not json")
    g = probe(env_b, "BENCH")
    check(g.startswith("REFUSE") and "could not look" in g, "Steve2 local: unreadable lock refuses: " + g)
    os.remove(lock_b)

    # Steve1 (stevedesktop) on SteveDesktop
    lock_a = os.path.join(sroot, "DRIVER_LOCK.json")
    env_a = dict(s_base, RM_GAME_INSTANCE="a", RIMFLOW_DRIVER_LOCK=lock_a)
    g = probe(env_a, "BENCH")
    check(g.startswith("REFUSE") and "nobody" in g, "Steve1 local: free lock and empty ledger refuse: " + g)
    p = subprocess.run([sys.executable, "-c",
                        "import sys; sys.path.insert(0, %r); import game_lock as gl; "
                        "r = gl.claim('a', 'walk stage', seat='BENCH'); print(r.get('ok'), r.get('line'))" % HERE],
                       env=env_a, capture_output=True, text=True)
    check(p.stdout.startswith("True") and os.path.exists(lock_a),
          "Steve1 local: claim a's lock: " + (p.stdout + p.stderr).strip()[-300:])
    g = probe(env_a, "BENCH")
    check(g == "PASS", "Steve1 local: lock holder passes while ledger reads nobody: " + g)
    g = probe(env_a, "FOUNDRY")
    check(g.startswith("REFUSE") and "BENCH" in g, "Steve1 local: another seat refused naming lock holder: " + g)
    # Steve1 with RM_GAME_INSTANCE unset (`game_instance.py env Steve1` sets nothing: game a is today's game). The list
    # modset_builder writes is Steve1's, so its gate judges Steve1's lock, never Archmagi's ledger bridge (2026-12-14:
    # a run holding Steve1 through game_lock.run was refused "holder: nobody" and told to take ArchBig's bridge).
    env_unset = {k: v for k, v in env_a.items() if k != "RM_GAME_INSTANCE"}
    utils = os.path.join(root, "Utils")

    def list_gate(env, seat):
        code = ("import sys; sys.path[:0] = %r; import modset_builder as mb; print('PASS' if mb.bridge_ok(None) else 'REFUSE')"
                % ([utils, root, HERE],))
        p = subprocess.run([sys.executable, "-c", code], env=dict(env, RIMFLOW_SEAT=seat), capture_output=True, text=True)
        return (p.stdout.strip().splitlines() or [p.stderr.strip()[-300:]])[-1]
    g = list_gate(env_unset, "BENCH")
    check(g == "PASS", "Steve1 unset instance: the list gate reads Steve1's lock, whose holder passes: " + g)
    g = list_gate(env_unset, "FOUNDRY")
    check(g == "REFUSE", "Steve1 unset instance: another seat's list write is refused: " + g)

    # A take on ArchBig cannot authorize a Steve1 list write. Keep the later empty-ledger probe independent.
    conflict = dict(env_unset, RIMFLOW_LEDGER=os.path.join(sroot, "conflict.jsonl"))
    subprocess.run([sys.executable, "-c",
                    "import sys; sys.path[:0] = %r; from rimflow import model as m; "
                    "m.append({'event': 'bridge', 'state': 'taken', 'seat': 'FOUNDRY'}, %r)"
                    % ([root, HERE], conflict["RIMFLOW_LEDGER"])],
                   env=conflict, check=True, capture_output=True, text=True)
    g = probe(conflict, "FOUNDRY", "'archmagi'")
    check(g == "PASS", "FOUNDRY holds ArchBig in the conflicting ledger: " + g)
    g = list_gate(conflict, "FOUNDRY")
    check(g == "REFUSE", "Steve1 unset instance: ArchBig's ledger holder cannot write BENCH's list: " + g)

    def written_key(env):
        code = "import sys; sys.path[:0] = %r; from rimflow import model as m; print(repr(m.written_game_bridge_host()))" % ([root, HERE],)
        p = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
        return (p.stdout.strip() or p.stderr.strip()[-300:])
    for host, inst, want in (("stevedesktop", None, "'stevedesktop'"), ("archmagi", None, "None"),
                             ("stevedesktop", "b", "'stevedesktop.b'"), ("archmagi", "b", "'archmagi.b'")):
        env = dict(env_unset, RM_HOST=host, **({"RM_GAME_INSTANCE": inst} if inst else {}))
        g = written_key(env)
        check(g == want, "the written game's key on %s, instance %s: %s (want %s)" % (host, inst or "unset", g, want))
    with open(lock_a) as f:
        cur = json.load(f)
    with open(lock_a, "w") as f:
        json.dump(dict(cur, identity=dict(cur["identity"], pid=999999, start=1.0)), f)
    g = probe(env_a, "BENCH")
    check(g.startswith("REFUSE") and "nobody" in g, "Steve1 local: dead holder holds nothing: " + g)
    with open(lock_a, "w") as f:
        f.write("{not json")
    g = probe(env_a, "BENCH")
    check(g.startswith("REFUSE") and "could not look" in g, "Steve1 local: unreadable lock refuses: " + g)
    # Give Steve1 a live holder that conflicts with the remote ArchBig ledger.
    with open(lock_a, "w") as f:
        json.dump(dict(cur, seat="FOUNDRY"), f)

    # Remote ArchBig checked from SteveDesktop stays judged by the ledger (never Steve1's lock)
    g = probe(env_a, "BENCH", "'archmagi'")
    check(g.startswith("REFUSE") and "nobody" in g, "ArchBig from SteveDesktop: empty ledger refuses: " + g)
    subprocess.run([sys.executable, "-c",
                    "import sys; sys.path[:0] = %r; from rimflow import model as m; "
                    "m.append({'event': 'bridge', 'state': 'taken', 'seat': 'BENCH'}, %r)" % ([root, HERE], s_ledger)],
                   env=env_a, check=True, capture_output=True, text=True)
    g = probe(env_a, "BENCH", "'archmagi'")
    check(g == "PASS", "ArchBig from SteveDesktop: ledger holder passes: " + g)
    g = probe(env_a, "FOUNDRY", "'archmagi'")
    check(g.startswith("REFUSE") and "BENCH" in g, "ArchBig from SteveDesktop: another seat refused naming ledger holder: " + g)


if __name__ == "__main__":
    sys.exit(main())
