#!/usr/bin/env python3
"""Selftest for open_front.py: a picture or page opened for the owner comes to the front.

Page: design/specs/2026-12-05-open-in-front/boundary.md. Each promise there has a test of its name here. No test opens a
window: every PowerShell call is a fake, and the never-opens test proves the real one is refused in a test process.
"""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "rimflow"))
import open_front as O  # noqa: E402

FAILS = []


def check(cond, name, detail=""):
    print(("  PASS  " if cond else "  FAIL  ") + name + ("" if cond else "  (%s)" % (detail,)))
    if not cond:
        FAILS.append(name)


class Fake:
    """A fake PowerShell: records each argv and answers `answer` (a dict, printed as one JSON line) or raw text."""
    def __init__(self, answer=None, rc=0, raw=None, boom=None, stderr=""):
        self.calls, self.answer, self.rc, self.raw, self.boom = [], answer, rc, raw, boom
        self.stderr = stderr

    def __call__(self, argv, **kw):
        self.calls.append(argv)
        if self.boom:
            raise self.boom
        out = self.raw if self.raw is not None else json.dumps(self.answer) + "\n"
        return subprocess.CompletedProcess(argv, self.rc, stdout=out, stderr=self.stderr)


class Seq:
    """A fake PowerShell with one answer for each call, in order."""
    def __init__(self, *answers):
        self.calls, self.answers = [], list(answers)

    def __call__(self, argv, **kw):
        self.calls.append(argv)
        a = self.answers.pop(0)
        if callable(a):
            return a(argv, **kw)
        return subprocess.CompletedProcess(argv, 0, stdout=a if isinstance(a, str) else json.dumps(a) + "\n",
                                           stderr="")


# A 3840 x 2160 screen with its taskbar, as measured on Archmagi, and a window that stands well on it.
WORK = [0, 0, 3840, 2064]
WELL = [1920, 0, 3840, 2064]
# Where Chrome put the page of 2026-12-30: almost wholly below the bottom edge.
BELOW = [1964, 2040, 3622, 3990]


def answer(how="alt", window=True, started=True, fg_same=True, rect=WELL, work=WORK, zoomed=False):
    w = {"h": 7, "pid": 9, "name": "Photos", "title": "RM_Oddu.png"} if window else None
    if not started:
        return {"started": False, "error": "This command cannot be run because the file was not found"}
    return {"started": True, "window": w, "new": True, "raise": how, "waited_ms": 1200,
            "fg_before": {"h": 3, "title": "CONDUCTOR"},
            "fg": (w if fg_same and w else {"h": 3, "title": "CONDUCTOR"}),
            "rect": rect if w else None, "work": work if w else None, "zoomed": zoomed}


def t_open_front_raises_the_window():
    # open-front-raises-the-window
    sc = O.script(r"D:\x\RM_Oddu.png", "", "RM_Oddu.png", [])
    i_snap, i_start = sc.find("[RmFront]::Snapshot("), sc.find("Start-Process -FilePath 'D:\\x\\RM_Oddu.png'")
    i_find, i_raise = sc.find("[RmFront]::Find("), sc.find("[RmFront]::Raise($h)")
    check(-1 < i_snap < i_start < i_find < i_raise, "open-front-raises-the-window (snapshot, start, find, raise, in order)",
          (i_snap, i_start, i_find, i_raise))
    body = O.CS[O.CS.index("public static string Raise"):]
    steps = [body.find("SetForegroundWindow(h) && Front(h)) return \"plain\""), body.find("keybd_event(0x12"),
             body.find("return \"alt\""), body.find("AttachThreadInput(tidMe, tidFg, true)")]
    check(all(x > -1 for x in steps) and steps == sorted(steps),
          "open-front-raises-the-window (the plain call, the Alt tap, the thread attach)", steps)
    check("ShowWindow(h, 9)" in body, "open-front-raises-the-window (a minimised window is restored first)")
    nr = O.script(r"D:\x\a.png", "", "a.png", [], raise_=False)
    check("elseif ($false)" in nr and "elseif ($true)" in sc,
          "open-front-raises-the-window (--no-raise starts and measures only)")
    # the verdict reads the measured foreground: a raise that Windows refused is NOT IN FRONT
    p = O.plan_win("default", r"D:\x\RM_Oddu.png")
    rc, line = O.open_planned(p, run=Fake(answer("alt")))
    check(rc == 0 and "IN FRONT (alt" in line and "RM_Oddu.png" in line,
          "open-front-raises-the-window (raised: exit 0, the route named)", line)


def t_open_front_picks_the_opener():
    # open-front-picks-the-opener
    d = tempfile.mkdtemp(prefix="open_front_")
    for n in ("a.md", "b.html", "c.png", "it's.png"):
        open(os.path.join(d, n), "w").close()
    os.makedirs(os.path.join(d, "sub"))
    win = lambda q: O.win_path(q)   # noqa: E731
    got = {n: O.plan(os.path.join(d, n)) for n in ("a.md", "b.html", "c.png", "sub")}
    check(got["a.md"]["file"] == O.TYPORA and got["a.md"]["hint"] == "a.md" and got["a.md"]["procs"] == ["Typora"],
          "open-front-picks-the-opener (markdown in Typora)", got["a.md"])
    check(got["b.html"]["file"] == "chrome.exe" and got["b.html"]["args"].startswith("--new-window ")
          and "msedge" not in json.dumps(got["b.html"]).lower(),
          "open-front-picks-the-opener (html in a new chrome.exe window)", got["b.html"])
    check(got["c.png"]["app"] == "default" and got["c.png"]["file"] == win(os.path.join(d, "c.png"))
          and got["c.png"]["hint"] == "c.png", "open-front-picks-the-opener (a picture in its default viewer)",
          got["c.png"])
    check(got["sub"]["file"] == "explorer.exe" and got["sub"]["hint"] == "sub" and "/select" not in got["sub"]["args"],
          "open-front-picks-the-opener (a folder in Explorer)", got["sub"])
    sel = O.plan(os.path.join(d, "c.png"), "explorer")
    check(sel["args"] == '/select,"%s"' % win(os.path.join(d, "c.png")) and sel["hint"] == os.path.basename(d),
          "open-front-picks-the-opener (--with explorer selects the file in its folder)", sel)
    u = O.plan("https://github.com/x/y?a=1&b=2")
    check(u["file"] == "chrome.exe" and u["args"] == '--new-window "https://github.com/x/y?a=1&b=2"',
          "open-front-picks-the-opener (a web address in chrome.exe)", u)
    check("error" in O.plan("https://x.example/a'b") and "error" in O.plan(os.path.join(d, "none.png"))
          and "error" in O.plan(os.path.join(d, "sub"), "typora") and "error" in O.plan(u["shown"], "explorer"),
          "open-front-picks-the-opener (a bad web address, a missing path, a folder in Typora: refused, nothing runs)")
    root = O.plan_win("explorer", "D:\\", folder=True)
    check(root["hint"] == "" and root["procs"] == ["explorer"], "open-front-picks-the-opener (a drive root)", root)


def t_open_front_four_answers():
    # open-front-four-answers
    p = O.plan_win("typora", r"D:\x\a.md")
    cases = [
        (Fake(answer("plain")), 0, "IN FRONT"),
        (Fake(answer("already")), 0, "IN FRONT"),
        (Fake(answer("alt", fg_same=False)), 1, "NOT IN FRONT"),
        (Fake(answer("failed", fg_same=False)), 1, "NOT IN FRONT"),
        (Fake(answer("not raised", fg_same=False)), 1, "NOT IN FRONT"),
        (Fake(answer("not raised", fg_same=True)), 0, "IN FRONT"),
        (Fake(answer(started=False)), 2, "COULD NOT OPEN"),
        (Fake(answer("none", window=False)), 3, "COULD NOT LOOK"),
        (Fake(raw="#< CLIXML garbage", rc=1), 3, "COULD NOT LOOK"),
        (Fake(boom=OSError("no powershell.exe")), 3, "COULD NOT LOOK"),
    ]
    for fake, want, word in cases:
        rc, line = O.open_planned(p, run=fake)
        check(rc == want and word in line and (word != "IN FRONT" or "NOT IN FRONT" not in line),
              "open-front-four-answers (%s -> %d %s)" % ((fake.answer or {}).get("raise", fake.raw or fake.boom), want,
                                                         word), (rc, line))
    rc, line = O.open_front("/mnt/z/no/such/picture.png", run=Fake(answer()))
    check(rc == 2 and "COULD NOT FIND" in line, "open-front-four-answers (a missing path: could not open)", line)
    r = subprocess.run([sys.executable, os.path.join(HERE, "open_front.py")], capture_output=True, text=True,
                       timeout=60)
    check(r.returncode == 2, "open-front-four-answers (no target: usage, exit 2)", r.returncode)


def t_open_front_keeps_unparsed_diagnostics():
    # open-front-keeps-unparsed-diagnostics
    p = O.plan_win("typora", r"D:\x\a.md")
    stdout = "Loading the opener\nAdd-Type failed"
    stderr = "#< CLIXML\n" + "context " * 50 + "Compiler error"
    rc, line = O.open_planned(p, run=Fake(rc=7, raw=stdout, stderr=stderr))
    check(rc == 3 and "no answer from PowerShell (exit 7)" in line
          and stdout + "\n" + stderr in line, "open-front-keeps-unparsed-diagnostics (both streams)", line)
    rc, line = O.open_planned(p, run=Fake(answer("plain"), stderr="{a diagnostic, not an answer}\n"))
    check(rc == 0 and "IN FRONT" in line,
          "open-front-keeps-unparsed-diagnostics (an answer comes from stdout)", line)
    rc, line = O.open_planned(p, run=Seq(answer(rect=BELOW), Fake(rc=7, raw=stdout, stderr=stderr)))
    check(rc == 3 and "COULD NOT LOOK" in line and "IN FRONT" not in line and "a move was tried" in line
          and "no answer from PowerShell (exit 7)" in line and stdout + "\n" + stderr in line,
          "open-front-keeps-unparsed-diagnostics (after the move, both streams)", line)
    rc, line = O.open_planned(p, run=Seq(answer(rect=BELOW),
                                         Fake(answer(rect=WELL), stderr="{a diagnostic, not an answer}\n")))
    check(rc == 0 and "IN FRONT" in line and "moved from" in line,
          "open-front-keeps-unparsed-diagnostics (after the move, an answer comes from stdout)", line)
    # RIMMANDRAKE_OPEN_FRONT_PY_DECODE_THE_POWERSHELL_OUTPUT_WITH: a real subprocess emitting non-UTF-8 byte 0xfa
    # on stdout (e.g. a CP1252/OEM window title) or stderr must decode with replacement instead of raising UnicodeDecodeError.
    payload = json.dumps(answer("plain")).replace("RM_Oddu.png", "RM_Oddu_X.png").encode("ascii")
    payload = payload.replace(b"_X.", b"_\xfa.")

    def emit_bytes(out_b, err_b=b"", rc=0):
        code = ("import sys; sys.stdout.buffer.write(%r); sys.stderr.buffer.write(%r); sys.exit(%d)"
                % (out_b, err_b, rc))
        return lambda argv, **kw: subprocess.run([sys.executable, "-c", code], **kw)

    rc, line = O.open_planned(p, run=emit_bytes(payload + b"\n", b"warn \xfa\n"))
    check(rc == 0 and "IN FRONT" in line and "\ufffd" in line,
          "open-front-keeps-unparsed-diagnostics (non-UTF-8 byte 0xfa in PowerShell output is replaced, not raised)",
          (rc, line))
    rc, line = O.open_planned(p, run=emit_bytes(b"bad stdout \xfa\n", b"bad stderr \xfa\n", rc=1))
    check(rc == 3 and "COULD NOT LOOK" in line and "bad stdout \ufffd" in line and "bad stderr \ufffd" in line,
          "open-front-keeps-unparsed-diagnostics (non-UTF-8 bytes in unparsed stdout/stderr survive as replacement chars)",
          (rc, line))
    check("[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)" in O.script(p["file"], p["args"], p["hint"], p["procs"]),
          "open-front-keeps-unparsed-diagnostics (PowerShell sets UTF-8 Console OutputEncoding)")
    got_wp_ok = O.win_path("/home/mandrake/ok.png", run=emit_bytes(b"\\\\wsl$\\Ubuntu\\home\\ok.png\n", b"warn \xfa\n"))
    got_wp_bad = O.win_path("/home/mandrake/caf\xe9.png", run=emit_bytes(b"\\\\wsl$\\Ubuntu\\home\\caf\xfa.png\n"))
    check(got_wp_ok == "\\\\wsl$\\Ubuntu\\home\\ok.png" and got_wp_bad is None,
          "open-front-keeps-unparsed-diagnostics (wslpath tolerates non-UTF-8 stderr and rejects mangled stdout path)",
          (got_wp_ok, got_wp_bad))


def t_open_front_text_stays_data():
    # open-front-text-stays-data
    for name in ("it's.png", "x'; Remove-Item C:\\ -Recurse; '.png"):
        p = O.plan_win("default", "D:\\x\\" + name)
        sc = O.script(p["file"], p["args"], p["hint"], p["procs"])
        q = O._ps_str("D:\\x\\" + name)
        start = [ln for ln in sc.splitlines() if "Start-Process" in ln][0]
        check(("Start-Process -FilePath %s }" % q) in start and start.count("'") == 10 + 2 * name.count("'"),
              "open-front-text-stays-data (%r stays inside its PowerShell string)" % name, start)
        pt = O.plan_win("typora", "D:\\x\\" + name)
        sct = O.script(pt["file"], pt["args"], pt["hint"], pt["procs"])
        q_args = "'" + pt["args"].replace("'", "''") + "'"
        q_hint = "'" + pt["hint"].replace("'", "''") + "'"
        start_t = [ln for ln in sct.splitlines() if "Start-Process" in ln][0]
        snap_t = [ln for ln in sct.splitlines() if "[RmFront]::Snapshot(" in ln][0]
        find_t = [ln for ln in sct.splitlines() if "[RmFront]::Find(" in ln][0]
        check(("-ArgumentList %s }" % q_args) in start_t
              and start_t.count("'") == 12 + 2 * pt["args"].count("'")
              and ("[RmFront]::Snapshot(%s)" % q_hint) in snap_t
              and snap_t.count("'") == 2 + 2 * pt["hint"].count("'")
              and ("[RmFront]::Find($before, %s," % q_hint) in find_t
              and find_t.count("'") == 4 + 2 * pt["hint"].count("'"),
              "open-front-text-stays-data (%r stays inside -ArgumentList and hint PowerShell strings)" % name,
              (start_t, snap_t, find_t))
    argv = O.ps_argv("x")
    check(argv[-2] == "-EncodedCommand" and O.script_of(argv) == "x",
          "open-front-text-stays-data (one -EncodedCommand: no shell parses a path)", argv[:4])


def t_open_front_keeps_the_window_on_the_screen():
    # open-front-keeps-the-window-on-the-screen
    name = "open-front-keeps-the-window-on-the-screen"
    p = dict(O.plan_win("chrome", r"D:\x\b.html"), page=None)       # no look for an open copy: its own test is below
    sc = O.script(p["file"], p["args"], p["hint"], p["procs"])
    i_aware, i_snap = sc.find("[RmFront]::Aware()"), sc.find("[RmFront]::Snapshot(")
    check(-1 < i_aware < i_snap and "SetProcessDPIAware()" in O.CS and "[RmFront]::Place($h)" in sc,
          name + " (real pixels are asked for before any window is read, and the window is measured)", (i_aware, i_snap))
    run = Seq(answer(rect=BELOW), answer(rect=WELL))
    rc, line = O.open_planned(p, run=run)
    mv = O.script_of(run.calls[-1]) or ""
    check(len(run.calls) == 2 and "[RmFront]::Move([IntPtr]7, 1920, 0, 3840, 2064)" in mv
          and -1 < mv.find("[RmFront]::Aware()") < mv.find("[RmFront]::Move(") < mv.find("[RmFront]::Place("),
          name + " (a window below the screen is moved to the right half and measured again)", mv[-500:])
    check("[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)" in mv,
          name + " (move script sets UTF-8 Console OutputEncoding)")
    check(rc == 0 and "IN FRONT" in line and "moved from 1964,2040 1658x1950 to 1920,0 1920x2064" in line,
          name + " (the answer says what was moved)", (rc, line))
    for label, rect, to in (
            ("a part stands outside at the right", [3000, 100, 4400, 1900], "1920, 0, 3840, 2064"),
            ("less than half of the work area's height", [100, 100, 1700, 1100], "1920, 0, 3840, 2064")):
        run = Seq(answer(rect=rect), answer(rect=WELL))
        O.open_planned(p, run=run)
        check(len(run.calls) == 2 and to in (O.script_of(run.calls[-1]) or ""), name + " (%s: moved)" % label,
              len(run.calls))
    small = [0, 0, 1920, 1040]
    run = Seq(answer(rect=[0, 900, 1200, 1900], work=small), answer(rect=small, work=small))
    O.open_planned(p, run=run)
    check("[RmFront]::Move([IntPtr]7, 0, 0, 1920, 1040)" in (O.script_of(run.calls[-1]) or ""),
          name + " (a screen too narrow to halve: the whole work area)", run.calls[-1:])
    second = [3840, 0, 6400, 1344]
    run = Seq(answer(rect=[3900, 1300, 5000, 2300], work=second), answer(rect=[5120, 0, 6400, 1344], work=second))
    O.open_planned(p, run=run)
    check("[RmFront]::Move([IntPtr]7, 5120, 0, 6400, 1344)" in (O.script_of(run.calls[-1]) or ""),
          name + " (the work area of the window's own screen)", run.calls[-1:])
    run = Seq(answer(rect=BELOW), answer(rect=BELOW))
    rc, line = O.open_planned(p, run=run)
    check(rc == 1 and "NOT WHOLLY ON THE SCREEN" in line and "IN FRONT" not in line and len(run.calls) == 2,
          name + " (a move that did not take is never IN FRONT)", (rc, line))
    for label, bad in (("no rectangle", answer(rect=None)), ("no work area", answer(work=None))):
        run = Seq(bad)
        rc, line = O.open_planned(p, run=run)
        check(rc == 3 and "COULD NOT LOOK" in line and "IN FRONT" not in line and len(run.calls) == 1,
              name + " (%s: COULD NOT LOOK)" % label, (rc, line))
    for label, second_answer in (("no answer", "#< CLIXML garbage"), ("the window is gone", answer(rect=None))):
        rc, line = O.open_planned(p, run=Seq(answer(rect=BELOW), second_answer))
        check(rc == 3 and "COULD NOT LOOK" in line and "IN FRONT" not in line and "a move was tried" in line,
              name + " (after the move, %s: COULD NOT LOOK)" % label, (rc, line))
    run = Seq(answer("not raised", rect=BELOW))
    rc, line = O.open_planned(p, raise_=False, run=run)
    check(rc == 1 and "NOT WHOLLY ON THE SCREEN" in line and len(run.calls) == 1,
          name + " (--no-raise moves nothing and still never says IN FRONT)", (rc, line, len(run.calls)))


def t_open_front_shows_an_open_page_in_its_own_window():
    # open-front-shows-an-open-page-in-its-own-window
    name = "open-front-shows-an-open-page-in-its-own-window"
    import review_pages as R
    d, up = tempfile.mkdtemp(prefix="open_front_page_"), tempfile.mkdtemp(prefix="open_front_up_")
    page, other = os.path.join(d, "look.html"), os.path.join(d, "other.html")
    for q in (page, other):
        with open(q, "w") as f:
            f.write("<title>A look</title><textarea></textarea>")
    old_env = os.environ.get("RM_UPKEEP_DIR")
    os.environ["RM_UPKEEP_DIR"] = up
    old_wsl, R.wsl = R.wsl, lambda q: os.path.join(d, q.rsplit("\\", 1)[1])
    try:
        p = O.plan_win("chrome", r"D:\x\look.html")

        def windows(url="file:///D:/x/look.html", texts=()):
            w = {"h": 41, "title": "A look - Google Chrome", "front": False, "tabs": 1, "groups": 0,
                 "address": url[8:], "url": url, "texts": list(texts)}
            return "WIN %s\nEND\n" % json.dumps(w)
        again = dict(answer(), reused=True, reloaded=True, window={"h": 41, "pid": 9, "name": "chrome", "title": "A look"}, front=True)
        run = Seq(windows(), again)
        rc, line = O.open_planned(p, run=run)
        sc = O.script_of(run.calls[-1])
        check(rc == 0 and len(run.calls) == 2 and "Start-Process" not in sc and "$h = [IntPtr]41" in sc and "Raise($h)" in sc
              and "ReloadButton" in sc and "loaded again" in line, name + " (one window, raised and loaded again)", (rc, line))
        check("[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)" in sc,
              name + " (reuse script sets UTF-8 Console OutputEncoding)")
        run = Seq(windows(), dict(again, reloaded=False))
        rc, line = O.open_planned(p, run=run)
        check(rc == 0 and "ReloadButton" not in O.script_of(run.calls[-1]) and "open already" in line,
              name + " (a page that did not change since is not loaded again)", (rc, line))
        picture = os.path.join(d, "picture.png")        # the page's file stays as it was: only a file beside it is new
        open(picture, "w").close()
        os.utime(picture, (4e9, 4e9))
        run = Seq(windows(), again)
        rc, line = O.open_planned(p, run=run)
        check(rc == 0 and "ReloadButton" in O.script_of(run.calls[-1]) and "loaded again" in line,
              name + " (a new file in the page's folder loads it again)", (rc, line))
        os.remove(picture)
        os.utime(page, (4e9, 4e9))
        run = Seq(windows(texts=["his words"]), dict(again, reloaded=False))
        rc, line = O.open_planned(p, run=run)
        check("ReloadButton" not in O.script_of(run.calls[-1]) and "NOT loaded again" in line and "his words" not in line,
              name + " (typed text is never lost by loading again, and the line says that the page is old)", (rc, line))
        for label, first in (("the page is not open", windows("file:///D:/x/other.html")), ("the windows could not be read", "garbage"),
                             ("the same page at another place", windows("file:///D:/x/look.html#part2"))):
            run = Seq(first, answer())
            rc, line = O.open_planned(p, run=run)
            check(rc == 0 and len(run.calls) == 2 and "Start-Process" in O.script_of(run.calls[-1]) and "already" not in line,
                  name + " (%s: a new window)" % label, (rc, line))
        run = Seq(windows(), answer(rect=None), answer())
        rc, line = O.open_planned(p, run=run)
        check(rc == 0 and "Start-Process" in O.script_of(run.calls[-1]), name + " (the window went away: a new window)", (rc, line))
        run = Seq(answer())
        O.open_planned(p, raise_=False, run=run)
        check(len(run.calls) == 1, name + " (--no-raise looks for no open copy)", len(run.calls))
        check(R.shown()[(7, "d:\\x\\look.html")][0] > 0, name + " (each showing is on record for review_pages.py)", R.shown())
    finally:
        R.wsl = old_wsl
        if old_env is None:
            os.environ.pop("RM_UPKEEP_DIR", None)
        else:
            os.environ["RM_UPKEEP_DIR"] = old_env


def t_open_front_leaves_a_well_placed_window():
    # open-front-leaves-a-well-placed-window
    name = "open-front-leaves-a-well-placed-window"
    p = O.plan_win("default", r"D:\x\a.png")
    for label, kw in (("wholly inside, over half the height", {"rect": [100, 500, 1800, 2000]}),
                      ("exactly the work area", {"rect": WORK}),
                      ("exactly half the height", {"rect": [0, 0, 900, 1032]}),
                      ("maximized", {"rect": [-11, -11, 3851, 2075], "zoomed": True})):
        run = Seq(answer(**kw))
        rc, line = O.open_planned(p, run=run)
        check(rc == 0 and "IN FRONT" in line and "moved" not in line and len(run.calls) == 1,
              name + " (%s: stays where he put it)" % label, (rc, line, len(run.calls)))


def t_open_front_never_opens_under_test():
    # open-front-never-opens-under-test
    import test_process
    fake = os.environ.pop(O.FAKE_ENV, None)
    real = O.subprocess.run
    started = []
    O.subprocess.run = lambda argv, **kw: started.append(argv)
    try:
        rc, line = O.open_planned(O.plan_win("default", r"D:\x\a.png"))
    finally:
        O.subprocess.run = real
    check(test_process.under_test() and rc == 3 and "test process" in line and started == [],
          "open-front-never-opens-under-test (no fake named: refused, nothing starts)", (rc, line, started))
    rec = os.path.join(tempfile.mkdtemp(prefix="open_front_rec_"), "calls.jsonl")
    os.environ[O.FAKE_ENV] = rec
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "open_front.py"), os.path.join(HERE, "open_front.py")],
                           capture_output=True, text=True, timeout=60, env=dict(os.environ))
    finally:
        if fake is None:
            os.environ.pop(O.FAKE_ENV, None)
        else:
            os.environ[O.FAKE_ENV] = fake
    got = open(rec).read().splitlines() if os.path.exists(rec) else []
    check(r.returncode == 0 and len(got) == 1 and "Start-Process" in (O.script_of(json.loads(got[0])) or ""),
          "open-front-never-opens-under-test (the command line in a test records its call, never runs it)",
          (r.returncode, r.stdout, r.stderr[-300:], got))


# The openers of a thing for him, and what each must call. Any other file that starts a viewer is a finding.
RAW = [
    (r"Start-Process[^\n]{0,80}(chrome|Typora|\.png|\.html|\.md|\{url\}|'\$f)", "Start-Process of a viewer"),
    (r"explorer\.exe\s+\"?\$", "explorer.exe started by hand"),
    (r"\[\s*\"cmd\.exe\"\s*,\s*\"/c\"\s*,\s*\"start\"", "cmd.exe /c start"),
]
# Starts that are not a showing for him: the game and its guard, a hidden helper, a test fake, and the minimised logon
# start of the status pages (pages_open without --show: it must not take the focus from the game).
NOT_A_SHOWING = {
    "src/RimMandrake/Utils/open_front.py", "src/RimMandrake/Utils/launch_behind.py",
    "src/RimMandrake/Utils/game_instance.py", "src/RimMandrake/Utils/fake_two_games.py",
    "src/RimMandrake/Utils/pages_open.py",
}


def t_every_opener_goes_through_open_front():
    # every-opener-goes-through-open-front
    show = open(os.path.join(HERE, "show.sh"), encoding="utf-8").read()
    check("open_front.py" in show and not re.search(r"^\s*[^#\n]*explorer\.exe \"\$", show, re.M),
          "every-opener-goes-through-open-front (show.sh)")
    msg = open(os.path.join(HERE, "..", "rimflow", "messenger.py"), encoding="utf-8").read()
    check("open_front" in msg and "Start-Process -FilePath chrome.exe" not in msg and "Start-Process -FilePath %s" not in msg,
          "every-opener-goes-through-open-front (messenger.py open)")
    import pages_open
    fp = pages_open.front_plan(["file:///D:/c/A.html", "file:///D:/c/B.html"])
    check(pages_open.url_of(r"D:\Status#Today\conductor\CODEBASE_NOW.html")
          == "file:///D:/Status%23Today/conductor/CODEBASE_NOW.html",
          "folder-from-rmpaths (a hash in the conductor path stays in the file URL path)")
    picked = []
    real_front, real_launch = pages_open.launch_front, pages_open.launch
    pages_open.launch_front = lambda cmd, urls=None: picked.append("front") or 0
    pages_open.launch = lambda cmd: picked.append("min") or 0
    try:
        d = tempfile.mkdtemp(prefix="open_front_pages_")
        for n in pages_open.PAGES:
            open(os.path.join(d, n), "w").close()
        real_path, real_win = pages_open.rmpaths.rm_path, pages_open.rmpaths.rm_win
        pages_open.rmpaths.rm_path = lambda *a: d
        pages_open.rmpaths.rm_win = lambda *a: "D:\\c"
        try:
            pages_open.main(["--show"])
            pages_open.main([])
        finally:
            pages_open.rmpaths.rm_path, pages_open.rmpaths.rm_win = real_path, real_win
    finally:
        pages_open.launch_front, pages_open.launch = real_front, real_launch
    check(fp["file"] == "chrome.exe" and fp["args"] == '--new-window "file:///D:/c/A.html" "file:///D:/c/B.html"'
          and fp["procs"] == ["chrome"] and picked == ["front", "min"],
          "every-opener-goes-through-open-front (pages_open.py --show in front; the logon start stays minimised)",
          (fp, picked))
    from unittest.mock import patch
    urls = ["https://www.myrandus.com/monitors/solo.html", "file:///D:/c/CODEBASE_NOW.html"]
    cmd = ["cmd.exe", "/c", "start", "", "chrome", "--new-window"] + urls
    with patch.object(O, "open_planned", return_value=(0, "IN FRONT")) as planned:
        rc_front = pages_open.launch_front(cmd)
    check(rc_front == 0 and planned.call_count == 1 and planned.call_args.args == (pages_open.front_plan(urls),),
          "every-opener-goes-through-open-front (pages_open.launch_front delegates to open_front.open_planned)",
          (rc_front, planned.call_args))
    rq = open(os.path.join(HERE, "art", "review_queue.py"), encoding="utf-8").read()
    check("open_front" in rq and "Start-Process '{url}'" not in rq,
          "every-opener-goes-through-open-front (art/review_queue.py)")
    sys.path.insert(0, os.path.join(HERE, "art"))
    try:
        import review_queue
    finally:
        sys.path.pop(0)
    url = "http://localhost:8765/?t=review_token"
    with patch.object(O, "open_front", return_value=(0, "IN FRONT")) as opener:
        opened = review_queue.open_url(url)
    check(opened and opener.call_count == 1 and opener.call_args.args == (url,),
          "every-opener-goes-through-open-front (the queue sends the served URL to the shared opener)")
    found = []
    for f in glob.glob(os.path.join(REPO, "src", "RimMandrake", "**", "*.py"), recursive=True) + \
            glob.glob(os.path.join(REPO, "src", "RimMandrake", "**", "*.sh"), recursive=True):
        rel = os.path.relpath(f, REPO)
        if rel in NOT_A_SHOWING or os.path.basename(f).startswith("selftest"):
            continue
        try:
            text = open(f, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for pat, what in RAW:
            for m in re.finditer(pat, text):
                ln = text.count("\n", 0, m.start()) + 1
                line = text.splitlines()[ln - 1]
                if line.lstrip().startswith("#"):
                    continue
                found.append("%s:%d %s" % (rel, ln, what))
    check(found == [], "every-opener-goes-through-open-front (no other file starts a viewer by hand)", found)
    live = open(os.path.join(REPO, "skills", "rimworld-live-review", "SKILL.md"), encoding="utf-8").read()
    check("open_front.py" in live and "powershell.exe Start-Process '<windows path>'" not in live,
          "every-opener-goes-through-open-front (the live-review skill names the opener)")


def main():
    for t in (t_open_front_raises_the_window, t_open_front_picks_the_opener, t_open_front_four_answers,
              t_open_front_keeps_unparsed_diagnostics, t_open_front_text_stays_data,
              t_open_front_keeps_the_window_on_the_screen,
              t_open_front_shows_an_open_page_in_its_own_window, t_open_front_leaves_a_well_placed_window,
              t_open_front_never_opens_under_test, t_every_opener_goes_through_open_front):
        try:
            t()
        except Exception as e:      # a crash is a failure of that test, named
            import traceback
            traceback.print_exc()
            check(False, t.__name__, "%s: %s" % (type(e).__name__, e))
    print("\n%s" % ("ALL OK" if not FAILS else "%d FAILED: %s" % (len(FAILS), ", ".join(FAILS))))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
