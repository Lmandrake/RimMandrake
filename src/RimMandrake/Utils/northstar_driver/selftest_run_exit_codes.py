#!/usr/bin/env python3
"""selftest_run_exit_codes: the exit-code contract of `northstar_driver/cli.py run` (its page:
design/specs/2026-11-21-northstar-run-exit-codes/boundary.md). Offline: mock runs, and one real (non-mock) run aimed at
a port where no game listens, so no game is reached. Exit 0 = every promise holds, 1 = one does not (named)."""
import atexit
import contextlib
import os
import shutil
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_UTILS = os.path.dirname(_HERE)
for p in (_UTILS, os.path.join(_UTILS, "modcheck")):
    if p not in sys.path:
        sys.path.insert(0, p)
import game_focus  # noqa: E402
from northstar_driver import bars as B, cli  # noqa: E402

DEAD_PORT = "5999"   # no game instance listens there (game_instance.py: game a 5174, game b 5175)
TMP = tempfile.mkdtemp(prefix="ns_exit_")
atexit.register(shutil.rmtree, TMP, True)
PLAN = os.path.join(TMP, "plan.py")
with open(PLAN, "w") as f:
    f.write("from northstar_driver import bars as B\nMOD='SelftestMod'\nRECT='90,90,20,20'\n"
            "@B.bar('st.1', mod='SelftestMod')\ndef f(t):\n    return B.passed('hi')\n")


@contextlib.contextmanager
def _with_prefs(run_in_bg):
    """Isolate game_focus._prefs_path to a temp Prefs.xml so this test never depends on host RimWorld files."""
    p = os.path.join(TMP, "Prefs_%s.xml" % ("on" if run_in_bg else "off"))
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("<Prefs><runInBackground>%s</runInBackground></Prefs>\n" % ("True" if run_in_bg else "False"))
    orig = game_focus._prefs_path
    game_focus._prefs_path = lambda: p
    try:
        yield p
    finally:
        game_focus._prefs_path = orig


def _run(argv, env=None):
    """-> (exit code or 'raised', the reason text). An exception escaping main() is what Python turns into exit 1."""
    B.REGISTRY.clear()
    keep = {k: os.environ.get(k) for k in (env or {})}
    os.environ.update(env or {})
    try:
        code = cli.main(argv)
        return code, "code=%s" % code
    except BaseException as ex:  # noqa: BLE001 - the defect under test: an escape out of main()
        return "raised", "%s: %s" % (type(ex).__name__, str(ex)[:160])
    finally:
        for k, v in keep.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def t_clean_run_exits_0():
    out = os.path.join(TMP, "clean.json")
    code, why = _run(["run", "--mock", "--plan", PLAN, "--out", out, "--mod", "SelftestMod"])
    return code == 0 and os.path.isfile(out), why


def t_dirty_site_is_refused():
    out = os.path.join(TMP, "dirty.json")
    code, why = _run(["run", "--mock", "--fault", "modal", "--plan", PLAN, "--out", out, "--mod", "SelftestMod"])
    import json
    return code == 2 and os.path.isfile(out) and json.load(open(out))["bars"] == [], why


def t_unreachable_bridge_is_refused():
    # RIMMANDRAKE_REPAIR_PYRE_TABLE_LIVE_COMMANDS_THAT_NEVER_START: with the game down this run exited 1 (a traceback,
    # measured 2026-11-21 4:35 AM PST), so red_seen and a Stage 6 reader read "no game" as a failed bar.
    out = os.path.join(TMP, "dead.json")
    with _with_prefs(True):
        code, why = _run(["run", "--plan", PLAN, "--out", out, "--mod", "SelftestMod", "--no-record"],
                         env={"GABP_SERVER_PORT": DEAD_PORT, "GABP_TOKEN": "selftest", "RIMBRIDGE_HOST": "127.0.0.1",
                              "RM_GAME_INSTANCE": ""})
    return code == 2 and not os.path.exists(out), why


def t_focus_refused_is_refused():
    # FastSession.connect() runs game_focus.preflight() before _open(); with runInBackground=False (or Prefs.xml
    # unreadable) it raises FocusRefused (a FocusLost). Nothing ran, so cli.py run must exit 2 (REFUSED), never 1.
    out = os.path.join(TMP, "focus_off.json")
    with _with_prefs(False):
        code, why = _run(["run", "--plan", PLAN, "--out", out, "--mod", "SelftestMod", "--no-record"],
                         env={"GABP_SERVER_PORT": DEAD_PORT, "GABP_TOKEN": "selftest", "RIMBRIDGE_HOST": "127.0.0.1",
                              "RM_GAME_INSTANCE": "", "RM_FOCUS_OPT_IN": ""})
    return code == 2 and not os.path.exists(out), why


def t_read_only_verbs_refuse_unreachable_bridge():
    # running-list promises exit 2 (unmeasured) on no reply (1 means differs); needs-mods and preflight also promise 2.
    dead_env = {"GABP_SERVER_PORT": DEAD_PORT, "GABP_TOKEN": "selftest", "RIMBRIDGE_HOST": "127.0.0.1",
                "RM_GAME_INSTANCE": ""}
    mlist = os.path.join(TMP, "ModsConfig.xml")
    with open(mlist, "w", encoding="utf-8") as fh:
        fh.write("<ModsConfigData><activeMods><li>ludeon.rimworld</li></activeMods></ModsConfigData>\n")
    got = []
    with _with_prefs(True):
        for verb, argv in (("running-list", ["running-list", "--list", mlist]),
                           ("needs-mods", ["needs-mods", "--id", "ludeon.rimworld"]),
                           ("preflight", ["preflight"])):
            code, why = _run(argv, env=dead_env)
            got.append((verb, code, why))
    ok = all(code == 2 for _v, code, _w in got)
    return ok, "; ".join("%s=%s (%s)" % item for item in got)


def main():
    res = []
    for name, fn in (("clean-run-exits-0", t_clean_run_exits_0), ("dirty-site-is-refused", t_dirty_site_is_refused),
                     ("unreachable-bridge-is-refused", t_unreachable_bridge_is_refused),
                     ("focus-refused-is-refused", t_focus_refused_is_refused),
                     ("read-only-verbs-refuse-unreachable-bridge", t_read_only_verbs_refuse_unreachable_bridge)):
        ok, why = fn()
        res.append(ok)
        print("%s  %s  %s" % ("ok  " if ok else "FAIL", name, why))
    print("selftest_run_exit_codes: %s (%d of %d)" % ("PASS" if all(res) else "FAIL", sum(res), len(res)))
    return 0 if all(res) else 1


if __name__ == "__main__":
    sys.exit(main())
