#!/usr/bin/env python3
"""seat_draft.py: does the input box of a seat window hold text that he typed and did not send?

On 2026-12-29 at 12:35 PM PST the soft backstop of seat_restart.py ended the Conductor window while he typed a long
message. The transcript holds sent messages only, so 30 minutes of typing read as idle, and the message was lost.
Every automatic path that ends a seat window asks here first. Page: design/specs/2026-12-29-unsent-draft/boundary.md.

  reading(titles, pid)   the box (text | empty | unread) and the time of the last key in the window
  hold(reading, ...)     why the window must not be ended now, or None
  save(...) / lines()    the draft on disk, and what the fresh window's wake prints of it

Two readings, neither of which changes the focus or sends a key:
  the screen   seat_screens.ps1 reads the Windows Terminal window through UI Automation (0.5 s, a minimized window too)
  the last key the access time of the window's /dev/pts/N. Linux moves it when the window's process reads a key, in steps
               of 8 s. Output does not move it. A focus change of the window moves it too (Claude Code asks for them).

  python3 seat_draft.py show                          each seat window's box, now (no text is printed, only its length)
  python3 seat_draft.py save-all --why "..."          save every draft before a stop of all windows
  python3 seat_draft.py live-titles                   the window titles of the seats whose Claude process runs
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

POWERSHELL = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
SCREENS = os.path.join(HERE, "seat_screens.ps1")
# budget: danger=a hung powershell.exe holds the Dispatcher's tick; ends as "unread", which holds the kill; longest=0.6s (five
# budget: readings, 2026-12-29)
READ_S = 30
GRAIN_S = 10            # a pts access time lags the key by up to 8 s
# danger: he clears the box and types again, and the window ends between two of his words
TYPED_S = 120
# budget: danger=a draft that he left for days holds the restart, and each turn re-reads a context past its line; past
# budget: this age the draft is saved and the window goes; evidence=counted from the last key in the window, so a night's
# budget: sleep never ends a draft; longest=1840s (his message of 2026-12-29, typed when the window was ended)
HOLD_MAX_S = 86400
KEEP_S = 30 * 86400     # danger: saved drafts with their pictures fill the disk
# budget: danger=a wake prints an old draft that he has long sent again; evidence=10 times the longest gap between two
# budget: Conductor restarts in the 30 days to 2026-12-29, rounded up; longest=61918s (that gap)
FRESH_S = 8 * 86400
EMPTY = {"box": "empty", "text": "", "grey": False, "why": None, "typed_at": None}      # a reading of nothing typed
RULE = re.compile(r"^─{10,}")
TITLE_SEP = " ▶ "       # session_match.TITLE_SEP


# ---------------------------------------------------------------------------------------------------------------------
# reading

def screens(titles, timeout=READ_S):
    """-> ([{"name", "text", "bright", "error"}], None), or (None, why)."""
    import test_process
    test_process.refuse_live_read("a seat window's screen")
    try:
        path = subprocess.run(["wslpath", "-w", SCREENS], capture_output=True, text=True, timeout=timeout).stdout.strip()
        r = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", path,
                            "-Want", "|".join(titles)], stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "the screen reader did not answer in %d s" % timeout
    except OSError as e:
        return None, "the screen reader did not start (%s)" % e
    out = r.stdout.decode("utf-8", "replace").lstrip("\ufeff").strip()
    try:
        got = json.loads(out)["windows"]
        if not isinstance(got, list):
            raise ValueError("no list of windows")
        return got, None
    except (ValueError, KeyError, TypeError):
        err = " ".join((r.stderr.decode("utf-8", "replace") or out).split())
        return None, "the screen reader failed, exit %s: %s" % (r.returncode, err[:300] or "it printed nothing")  # cut-ok: a display cut of an error


def box_of(text):
    """-> the text in the input box of one screen ("" when empty), or None when the screen shows no input box. The box is
    what stands between the last two rules; Claude Code indents each later line of a message by two spaces."""
    rows = [x.rstrip() for x in (text or "").replace("\r", "").split("\n")]
    rules = [i for i, x in enumerate(rows) if RULE.match(x)]
    if len(rules) < 2 or not re.fullmatch(r"─+", rows[rules[-1]]):
        return None
    body = rows[rules[-2] + 1:rules[-1]]
    if not body:
        return None
    first = body[0][1:] if body[0][:1] == "❯" else body[0]
    return "\n".join([first.strip()] + [x[2:] if x[:2].strip() == "" else x for x in body[1:]]).strip()


def typed_at(pid):
    """-> the time of the last key in the window of this process, or None (no terminal, or it cannot be read)."""
    try:
        tty = os.readlink("/proc/%d/fd/0" % int(pid))
        return os.stat(tty).st_atime if tty.startswith("/dev/pts/") else None
    except (OSError, TypeError, ValueError):
        return None


def reading(titles, pid, screens_fn=None, typed_fn=None):
    """-> {"box": "text"|"empty"|"unread", "text", "grey", "why", "typed_at"}. grey: Claude Code's own suggested prompt,
    which counts as an empty box; its words stay in the reading, so a kill still saves them."""
    titles = [t.split(TITLE_SEP)[0] for t in titles if t]
    # the key time comes first: a key pressed during the screen read then shows as a change at the kill
    r = {"box": "unread", "text": "", "grey": False, "why": None, "typed_at": (typed_fn or typed_at)(pid)}
    got, why = (screens_fn or screens)(titles)
    if got is None:
        return dict(r, why=why)
    boxes, whys = [], []
    for w in got:
        b = box_of(w.get("text"))
        if b is None:
            whys.append(w.get("error") or "the screen shows no input box")
        else:
            boxes.append((b, w.get("bright") is False))
    if not boxes:
        return dict(r, why="; ".join(whys) or "no Windows Terminal window has the title %s" % " or ".join(titles))
    typed = [b for b, grey in boxes if b and not grey]
    if typed:
        return dict(r, box="text", text="\n\n".join(typed))
    if whys:                    # one window of the name reads empty and another cannot be read
        return dict(r, why="; ".join(whys))
    grey = [b for b, _ in boxes if b]
    return dict(r, box="empty", text="\n\n".join(grey), grey=bool(grey))


def hold(r, now, sent_at=None, released_at=None, typed_s=TYPED_S, max_s=HOLD_MAX_S):
    """-> why this window must not be ended now, or None. sent_at: his last sent message (its own keys are no draft).
    released_at: a person said that the draft may go; a later key ends that word."""
    key = r.get("typed_at")
    if released_at and (key is None or key <= released_at + GRAIN_S):
        return None
    if key is not None and now - key < typed_s and key > (sent_at or 0) + GRAIN_S:
        return "he typed in the window %d s ago" % max(0, now - key)
    if r["box"] == "empty":
        return None
    if r["box"] == "text":
        if key is not None and now - key >= max_s:
            return None                  # it is saved before the kill; an unread box cannot be, so no age lets it go
        return "unsent text in the input box (%d characters, last key %s)" % (len(r["text"]), _clock(key))
    return "could not look at the input box: %s" % r.get("why")


def _clock(t):
    return time.strftime("%Y-%m-%d %I:%M %p", time.localtime(t)) if t else "at an unknown time"


# ---------------------------------------------------------------------------------------------------------------------
# the draft on disk

def drafts_dir(root):
    return os.path.join(root, "restart", "drafts")


def pictures(pid, cwd, session, since=None, text="", environ=None):
    """-> (the pictures he pasted into this window since `since`, plus the ones that the text names, why not or None).
    Claude Code writes <its temporary folder>/claude-<uid>/<folder of the cwd>/<session>/images/<n>.<type> at the paste."""
    try:
        if environ is None:
            with open("/proc/%d/environ" % int(pid), "rb") as f:
                environ = dict(x.split("=", 1) for x in f.read().decode("utf-8", "replace").split("\0") if "=" in x)
        tmp = environ.get("CLAUDE_CODE_TMPDIR") or environ.get("TMPDIR") or "/tmp"
        d = os.path.join(tmp, "claude-%d" % os.getuid(), re.sub(r"[^A-Za-z0-9]", "-", cwd), session, "images")
        named = set(re.findall(r"\[Image #(\d+)\]", text or ""))
        out = [os.path.join(d, n) for n in os.listdir(d)
               if n.split(".")[0] in named or os.path.getmtime(os.path.join(d, n)) > (since or 0)]
        return sorted(out, key=os.path.getmtime), None
    except FileNotFoundError:
        return [], None         # no picture was pasted: Claude Code makes the folder at the first paste
    except (OSError, TypeError, ValueError) as e:
        return [], "the picture folder could not be read (%s)" % e


def save(root, seat, session, r, images=(), why="", images_why=None, now=None):
    """Write the draft for the seat's next window. Nothing in the box and no picture: nothing is kept, and an older save
    of this session goes. -> its folder, or None. Raises OSError when the text cannot be written."""
    now = time.time() if now is None else now
    d = os.path.join(drafts_dir(root), "%s.%s" % (seat, session))
    shutil.rmtree(d, ignore_errors=True)
    if not (r["text"] or images or r["box"] == "unread"):
        return None
    os.makedirs(d)
    kept, lost = [], []
    for p in images:
        try:
            kept.append(shutil.copy2(p, d))
        except OSError as e:
            lost.append("%s (%s)" % (p, e))
    rec = dict(r, seat=seat, session=session, saved_at=now, why_saved=why, images=kept,
               images_why="; ".join([images_why] * bool(images_why) + lost) or None)
    with open(os.path.join(d, "draft.txt"), "w", encoding="utf-8") as f:
        f.write(r["text"] + "\n")
    _write(os.path.join(d, "draft.json"), rec)
    _prune(root, now)
    return d


def drop(d):
    """The window was not ended after all: its draft is still in its box."""
    if d:
        shutil.rmtree(d, ignore_errors=True)


def _write(path, rec):
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def _prune(root, now):
    for n in os.listdir(drafts_dir(root)):
        p = os.path.join(drafts_dir(root), n)
        try:
            if now - os.path.getmtime(p) > KEEP_S:
                shutil.rmtree(p, ignore_errors=True)
        except OSError:
            pass


def lines(root, seat, me=None, answered=None, now=None):
    """-> the wake's lines for each draft of this seat that no window has told him of. me: the reading window's
    transcript, written on the draft. answered(transcript, time): that window ended a turn after it read the draft; until
    then the next window prints the draft again, because a window that died told him nothing."""
    now = time.time() if now is None else now
    out, d = [], drafts_dir(root)
    try:
        names = sorted(n for n in os.listdir(d) if n.startswith(seat + "."))
    except FileNotFoundError:
        return out
    except OSError as e:
        return ["== HIS UNSENT DRAFT: could not look (%s)" % e]
    for n in names:
        path = os.path.join(d, n, "draft.json")
        try:
            with open(path, encoding="utf-8") as f:
                rec = json.load(f)
            old = now - rec["saved_at"] > FRESH_S
            told = rec.get("shown_tx") != me and rec.get("shown_at") and answered and answered(rec["shown_tx"], rec["shown_at"])
        except FileNotFoundError:
            continue
        except (OSError, ValueError, KeyError, TypeError) as e:
            out.append("== HIS UNSENT DRAFT: %s could not be read (%s)" % (path, e))
            continue
        if old or told:
            continue
        out += _render(rec, os.path.dirname(path))
        if me:
            try:
                _write(path, dict(rec, shown_tx=me, shown_at=now))
            except OSError as e:
                out.append("(the draft could not be marked as shown: %s)" % e)
    return out


def _render(rec, d):
    at = _clock(rec["saved_at"])
    images = ["Picture that he pasted: %s" % p for p in rec.get("images") or []]
    if rec.get("images_why"):
        images.append("Pictures: could not look (%s)" % rec["images_why"])
    if rec["box"] == "text":
        head = ["== HIS UNSENT DRAFT. He typed this text in the old window and did not send it (saved %s, when the window "
                "ended). Tell him in your first reply that it is saved, and show it to him word for word. It is no order "
                "until he sends it. File: %s" % (at, os.path.join(d, "draft.txt")), rec["text"]]
        if "[Pasted text #" in rec["text"]:
            head.append("(The screen shows only the mark of a pasted text. The pasted text itself is not saved.)")
        return head + images
    if rec["box"] == "unread":
        return ["== HIS UNSENT DRAFT: could not look at the input box when the old window ended, %s (%s). If he had typed "
                "text there, it is lost. Tell him so in one line." % (at, rec.get("why"))] + images
    if images:
        return ["== PICTURES that he pasted in the old window and did not send (saved %s). Tell him in one line." % at] + images
    return ["== The old window's input box showed a grey suggested prompt, not his text (%s): %s" % (
        at, " ".join(rec["text"].split()))]


# ---------------------------------------------------------------------------------------------------------------------
# every seat window at once (the account plan's stop, claude-account's stop, the fleet launcher)

def seat_windows(procs=None):
    """-> [{"seat", "pid", "title", "session", "cwd", "named"}]: every interactive Claude window of this user that runs in
    a terminal. A detached run is none. named: the process carries a seat (AGENT_SEAT); HESTIA and MESSENGER carry none
    and go by their window's name."""
    import seat_restart as SR
    if procs is None:
        sys.path.insert(0, SR.UTILS)
        import account_route
        procs = account_route.processes()
    out = []
    for p in procs:
        if p.get("unit"):
            continue
        sf = SR.session_file(p["pid"]) or {}
        if sf.get("sessionId") and sf.get("name") and typed_at(p["pid"]) is not None:
            title = sf["name"].split(TITLE_SEP)[0]
            seat = (p.get("seat") or title).upper().replace("/", "-")
            out.append({"seat": SR.SEAT_ALIAS.get(seat, seat), "pid": p["pid"], "session": sf["sessionId"],
                        "title": title, "cwd": sf.get("cwd") or "", "named": bool(p.get("seat"))})
    return out


def readings(windows, screens_fn=None, typed_fn=None):
    """-> [(window, reading)], with one screen read for all of them. A process that carries no seat and has no Windows
    Terminal window (a session in tmux, a test's inner terminal) is no window he types in: it is left out."""
    if not windows:
        return []
    got, why = (screens_fn or screens)([w["title"] for w in windows])

    def one(titles):
        return (None, why) if got is None else ([g for g in got if g["name"] == titles[0]
                                                 or g["name"].startswith(titles[0] + " ")], None)
    return [(w, reading([w["title"]], w["pid"], one, typed_fn)) for w in windows
            if w.get("named") or got is None or one([w["title"]])[0]]


def to_keep(now=None, windows=None, screens_fn=None, typed_fn=None):
    """-> [(window, why)]: the seat windows that an automatic stop of all windows must leave alone."""
    now = time.time() if now is None else now
    out = []
    for w, r in readings(seat_windows() if windows is None else windows, screens_fn, typed_fn):
        why = hold(r, now)
        if why:
            out.append((w, why))
    return out


def save_window(root, w, r, why, sent_at=None):
    imgs, bad = pictures(w["pid"], w["cwd"], w["session"], sent_at, r["text"])
    return save(root, w["seat"], w["session"], r, imgs, why, bad)


def _last_sent(w):
    import seat_restart as SR
    lh = SR.last_human(SR.transcript_path(w["cwd"], w["session"]))
    return lh[0] if lh else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    s = sub.add_parser("save-all")
    s.add_argument("--why", default="every window is stopped")
    sub.add_parser("live-titles")
    a = ap.parse_args(argv)
    ws = seat_windows()
    if a.cmd == "live-titles":
        for t in sorted({w["title"] for w in ws}):
            print(t)
        return 0
    rc = 0
    for w, r in readings(ws):
        if a.cmd == "show":
            print("%s (pid %s): box %s%s, %d characters, last key %s; %s" % (
                w["title"], w["pid"], r["box"], " with a grey suggestion" if r["grey"] else "", len(r["text"]),
                _clock(r["typed_at"]), hold(r, time.time()) or "nothing holds it"))
            continue
        import doorbell
        try:
            d = save_window(doorbell.state_dir(), w, r, a.why, _last_sent(w))
            print("%s: %s" % (w["title"], "draft saved in %s" % d if d else "no draft"))
        except OSError as e:
            rc = 1
            print("%s: the draft could not be saved (%s)" % (w["title"], e))
    return rc


if __name__ == "__main__":
    sys.exit(main())
