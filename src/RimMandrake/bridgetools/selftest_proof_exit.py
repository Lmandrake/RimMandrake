"""selftest_proof_exit.py - every live proof that cannot reach the bridge exits 2 (UNMEASURED), never 1 (a FAIL).

Bridge code review 2026-12-13, family-could-not-look-exits-one: the worker (`infrastructure/stevedesktop/worker.py`
proof_verdict) books exit 1 as a mod FAIL, so a proof that never reached the game booked FAIL. Each proof below is run
as a child with the endpoint pinned to a closed local port (no game can answer, and no live game port is named), and
must exit 2 with an UNMEASURED line. proof_exit.could_not_look and proof_exit.connect are read in-process as well.
Offline: no game, no network beyond a refused connect to 127.0.0.1.
"""
import io
import os
import socket
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))

# proof -> its arguments for a live run (the ones that need any). Every proof here reaches the bridge first.
PROOFS = {
    "prove_scene_tick_wiring.py": [], "prove_run_until.py": [], "prove_act_batch.py": [],
    "prove_calm_profile.py": [], "prove_run_life_cycle.py": [], "prove_tap_certificate.py": [],
    "prove_drawn_positions.py": [], "prove_render_guard.py": [], "prove_ordered_rescue.py": [],
    "prove_mod_hooks.py": [], "prove_three_tools.py": [], "prove_canonical_guard.py": [],
    "prove_wreck_reads.py": [], "prove_sea_dive_floor.py": [],
    "prove_deepfire_floor.py": [], "prove_deepfire_status_thoughts.py": [], "prove_deepfire_proxy_storage.py": [],
    "prove_deepfire_worn_glow.py": [], "prove_deepfire_firstcoat.py": [], "prove_deepfire_god_deltas.py": [],
    "prove_true_tool_outcomes.py": [], "prove_thing_tick_timing.py": [], "prove_terrain_overlays_cleared.py": [],
    "prove_excavation_rect_fields.py": [], "prove_list_pawns_hostile_mad.py": [], "prove_colony_holds.py": [],
    "prove_stage_ops.py": [], "nulltex_probe.py": ["--live", "A1"], "prove_flowworks_pulse.py": [],
    "prove_startup_types.py": [],
}
FAILS = []


def case(name, cond, detail=""):
    print("%-4s %s %s" % ("ok" if cond else "FAIL", name, str(detail)[:600]))
    if not cond:
        FAILS.append(name)


def closed_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()                       # nothing listens on it now: a connect is refused at once
    return port


def no_bridge_env(port, tmp):
    env = dict(os.environ)
    for k in ("RM_GAME_INSTANCE", "RIMFLOW_DRIVER_LOCK"):
        env.pop(k, None)
    env.update({"RIMBRIDGE_HOST": "127.0.0.1", "GABP_SERVER_PORT": str(port), "GABP_TOKEN": "selftest-no-bridge",
                "RM_DOOR_NO_LIVE_READS": "1", "RIMBRIDGE_EVIDENCE_LOG": os.path.join(tmp, "calls.jsonl"),
                "RIMBRIDGE_SESSION_LOG": "", "PYTHONDONTWRITEBYTECODE": "1", "TMPDIR": tmp})
    return env


def in_process():
    import proof_exit
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            proof_exit.could_not_look("why")
        code = None
    except SystemExit as e:
        code = e.code
    case("could_not_look prints the UNMEASURED line and exits 2", code == 2 and out.getvalue() == "UNMEASURED: why\n",
         (code, out.getvalue()))
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            proof_exit.connect(host="127.0.0.1", port=closed_port(), token="")
        code = None
    except SystemExit as e:
        code = e.code
    case("connect with no token exits 2", code == 2 and "no bridge token" in out.getvalue(), (code, out.getvalue()))

    import rimbridge_client as rb

    def unreadable_token_file(*a):
        raise PermissionError(13, "Permission denied", "token")
    keep, rb.resolve_endpoint = rb.resolve_endpoint, unreadable_token_file
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            proof_exit.connect()
        code = None
    except SystemExit as e:
        code = e.code
    finally:
        rb.resolve_endpoint = keep
    case("connect: an endpoint that cannot be read (OSError) exits 2", code == 2 and "UNMEASURED" in out.getvalue(),
         (code, out.getvalue()))

    def broken():
        raise rb.RimBridgeTransportError("socket closed")
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            proof_exit.run(broken)
        code = None
    except SystemExit as e:
        code = e.code
    case("run: a transport error that escapes main exits 2", code == 2 and "UNMEASURED" in out.getvalue(),
         (code, out.getvalue()))
    try:
        proof_exit.run(lambda: 1)
        code = None
    except SystemExit as e:
        code = e.code
    case("run: main's own code passes through", code == 1, code)


def nulltex_bad_reply():
    """nulltex_probe: a probe reply that is not JSON is an instrument error (exit 2), not a traceback (exit 1)."""
    import json
    import nulltex_probe

    def bad(_which):
        raise json.JSONDecodeError("Expecting value", "<html>", 0)
    keep, argv = nulltex_probe.live, sys.argv
    nulltex_probe.live, sys.argv = bad, ["nulltex_probe.py", "--live", "A1"]
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            code = nulltex_probe.main()
    except BaseException as e:  # noqa: BLE001 - the old code let it escape
        code = "raised %s" % type(e).__name__
    finally:
        nulltex_probe.live, sys.argv = keep, argv
    case("nulltex_probe: a reply that is not JSON exits 2 with INSTRUMENT ERROR",
         code == 2 and "INSTRUMENT ERROR" in out.getvalue(), (code, out.getvalue()))


def lifecycle_failures_stop():
    """A proof whose start (await_lifecycle) failed stops there. prove_venomvine_flyer printed UNMEASURED and went on to
    destroy every wild animal and clear 30x30 on whatever map was loaded (bridge code review 2026-12-13,
    proofs-drive-old-map-after-failed-start). Every `if not <r>.ok:` on an await_lifecycle result must exit, return or
    raise in its branch."""
    import ast
    import glob
    STOPS = ("exit", "could_not_look", "blind", "_blind", "fail_exit")
    bad = []
    for path in sorted(glob.glob(os.path.join(HERE, "*.py"))):
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
        except (SyntaxError, UnicodeDecodeError):
            continue
        lc_names = {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call)
                    and getattr(n.value.func, "id", getattr(n.value.func, "attr", None)) == "await_lifecycle"
                    for t in n.targets if isinstance(t, ast.Name)}
        for n in ast.walk(tree):
            if not (isinstance(n, ast.If) and isinstance(n.test, ast.UnaryOp) and isinstance(n.test.op, ast.Not)
                    and isinstance(n.test.operand, ast.Attribute) and n.test.operand.attr == "ok"
                    and isinstance(n.test.operand.value, ast.Name) and n.test.operand.value.id in lc_names):
                continue
            stops = any(isinstance(m, (ast.Return, ast.Raise)) or (isinstance(m, ast.Call) and getattr(
                m.func, "attr", getattr(m.func, "id", None)) in STOPS) for b in n.body for m in ast.walk(b))
            if not stops:
                bad.append("%s:%d" % (os.path.basename(path), n.lineno))
    case("every failed await_lifecycle start stops the proof", not bad, bad)


def children():
    tmp = tempfile.mkdtemp(prefix="selftest_proof_exit_")
    for name, args in sorted(PROOFS.items()):
        port = closed_port()
        try:
            p = subprocess.run([sys.executable, os.path.join(HERE, name)] + args, cwd=tmp, env=no_bridge_env(port, tmp),
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
            rc, tail = p.returncode, (p.stdout + p.stderr).strip().splitlines()
        except subprocess.TimeoutExpired:
            rc, tail = "TIMEOUT", []
        said = [l for l in tail if l.startswith(("UNMEASURED", "INSTRUMENT ERROR"))]
        case("%s with no bridge exits 2" % name, rc == 2 and said, (rc, said[:1] or tail[-3:]))


if __name__ == "__main__":
    in_process()
    nulltex_bad_reply()
    lifecycle_failures_stop()
    children()
    print("selftest_proof_exit: %s" % ("PASS" if not FAILS else "FAIL %d: %s" % (len(FAILS), ", ".join(FAILS))))
    sys.exit(1 if FAILS else 0)
