"""selftest_game_focus.py - nothing brings RimWorld forward or minimises a window unless explicitly opted in.

FOCUS_HEAL_TAME_HANDS_OFF_HIS_WINDOWS (owner ruling 2026-10-04: never fullscreen or focus the game). Written
failing-first. PowerShell is faked: every script is captured, and a script that calls SetForegroundWindow,
ShowWindow or AppActivate counts as a focus/minimise act.
"""
# selftest temp containment (wave 7, DIRTY_CODE_REVIEW_STANDING_LOOP_1): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit — this
# test used to leave its temp dirs behind in the seat TMPDIR on every run.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_game_focus_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game_focus as G  # noqa: E402
import focus_heal as H  # noqa: E402
import game_instance as GI  # noqa: E402

ACTS = ("SetForegroundWindow", "ShowWindow", "AppActivate", "SendKeys")
SCRIPTS = []
FAKE_TITLE = ["Google Chrome"]
FAKE_HANDLE = ["42"]


def fake_ps(script):
    SCRIPTS.append(script)
    if "(Get-Fg).title" in script:
        return FAKE_TITLE[0]
    return "17|91|" + FAKE_HANDLE[0] + "|" + FAKE_TITLE[0]


def forbid_real_ps(*_a, **_k):
    raise AssertionError("selftest_game_focus must not shell out to real powershell.exe")


def acted():
    return any(a in s for s in SCRIPTS for a in ACTS)


def prefs(value):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "Prefs.xml")
    with open(p, "w") as fh:
        fh.write("<PrefsData>\n  <volumeGame>0.8</volumeGame>\n%s</PrefsData>\n" % (
            "" if value is None else "  <runInBackground>%s</runInBackground>\n" % value))
    return p


def case(name, cond, detail=""):
    print("%-4s %s%s" % ("ok" if cond else "FAIL", name, (" " + detail) if detail and not cond else ""))
    return bool(cond)


def main():
    G._ps = fake_ps
    GI._ps = forbid_real_ps
    GI.ps_process = lambda name=None: "Get-Process -Id 4242 -ErrorAction SilentlyContinue"
    os.environ.pop(G.OPT_IN_ENV, None)
    good = []

    good.append(case("pref read: True", G.run_in_background(prefs("True")) is True))
    good.append(case("pref read: False", G.run_in_background(prefs("False")) is False))
    good.append(case("pref read: absent is False (RimWorld ships it off)", G.run_in_background(prefs(None)) is False))
    good.append(case("pref read: unreadable is None, never True", G.run_in_background("/nope/Prefs.xml") is None))

    SCRIPTS.clear()
    r = G.preflight(prefs_path=prefs("True"))
    good.append(case("preflight with Run in background ON touches no window", r is None and not acted()))

    SCRIPTS.clear()
    try:
        G.preflight(prefs_path=prefs("False"))
        ok = False
    except G.FocusRefused as e:
        ok = "Run in background" in str(e)
    good.append(case("preflight with the pref OFF refuses loudly, no window touched", ok and not acted()))

    SCRIPTS.clear()
    try:
        G.focus_game(attempts=1, pause_s=0)
        ok = False
    except G.FocusRefused:
        ok = True
    good.append(case("focus_game without opt-in refuses and touches no window", ok and not acted()))

    SCRIPTS.clear()
    try:
        H.heal(RuntimeError("Chrome kept focus"))
        ok = False
    except H.FocusLost:
        ok = True
    good.append(case("heal without opt-in raises FocusLost and minimises nothing", ok and not acted()))

    SCRIPTS.clear()
    FAKE_TITLE[0] = "News | Google Chrome"
    os.environ[G.OPT_IN_ENV] = "focus"
    err_msg = ""
    try:
        G.focus_game(attempts=1, pause_s=0)
    except H.FocusLost as e:
        err_msg = str(e)
    good.append(case("opt-in 'focus' does try to focus", any("SetForegroundWindow" in s for s in SCRIPTS)))
    minimised = any("ShowWindow($fgH, 6)" in s for s in SCRIPTS)
    good.append(case("opt-in 'focus' never minimises another window", not minimised))
    app_act = [s for s in SCRIPTS if "AppActivate" in s]
    good.append(case("AppActivate fallback targets this instance's PID, not shared window title",
                     bool(app_act) and all("Get-Process -Id 4242" in s and "$w.AppActivate($p.Id)" in s
                                           and "RimWorld by Ludeon Studios" not in s for s in app_act),
                     repr(app_act)))
    good.append(case("foreground title containing '|' is preserved whole in FocusLost",
                     "News | Google Chrome" in err_msg, repr(err_msg)))
    SCRIPTS.clear()
    FAKE_TITLE[0] = "RimWorld by Ludeon Studios"
    try:
        G.focus_game(attempts=1, pause_s=0)
    except H.FocusLost:
        refused = True
    else:
        refused = False
    good.append(case("the other instance with the same title never counts as focused", refused, repr(SCRIPTS)))
    SCRIPTS.clear()
    FAKE_HANDLE[0] = "91"
    prev = G.focus_game(attempts=1, pause_s=0)
    good.append(case("the requested window succeeds and returns the original handle",
                     prev == "17" and not any("AppActivate" in script for script in SCRIPTS)))
    os.environ.pop(G.OPT_IN_ENV, None)

    print("%d/%d" % (sum(good), len(good)))
    return 0 if all(good) else 1


if __name__ == "__main__":
    sys.exit(main())
