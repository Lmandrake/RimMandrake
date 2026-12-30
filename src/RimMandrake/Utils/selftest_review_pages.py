#!/usr/bin/env python3
"""selftest for review_pages.py: one check per pages-* promise of design/specs/2026-12-30-archmagi-upkeep/pages_boundary.md.
Offline: the windows are stand-in answers of PowerShell, the pages stand in a temporary folder; no window is read or closed."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import open_front as O  # noqa: E402
import review_pages as R  # noqa: E402

FAILS = []
T0 = 1_000_000.0


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


class Desk:
    """His screen, his folder D:\\ClaudeWork and the records, all stand-ins."""
    def __init__(self, d):
        self.d, self.windows, self.closed, self.answer = d, [], [], "CLOSED"
        self.moved = False
        self.up, self.inform, self.shard = (os.path.join(d, n) for n in ("up", "inform.json", "OWNER.jsonl"))
        self.told = {"also": {}, "done": {}}
        open(self.shard, "w").close()
        R.wsl = lambda p: os.path.join(d, "D", *p.split("\\")[1:])

    def page(self, name, text="<title>Look</title>", at=T0 - 5000):
        p = R.wsl("D:\\ClaudeWork\\" + name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)
        os.utime(p, (at, at))

    def window(self, h, name, **kw):
        a = "D:/ClaudeWork/" + name.replace("\\", "/")
        w = dict({"h": h, "title": "Look - Google Chrome", "front": False, "tabs": 1, "groups": 0, "address": a,
                  "url": "file:///" + a.replace(" ", "%20"), "texts": []}, **kw)
        self.windows.append(w)
        return w

    def run(self, argv, **kw):
        sc = O.script_of(argv)
        if "PostMessage($p" in sc:
            want = json.loads(__import__("base64").b64decode(sc.split("FromBase64String('")[1].split("'")[0]))
            self.closed.append(want)
            if self.answer == "CLOSED":
                self.windows = [w for w in self.windows if w["h"] != want["h"]]
            out = "%sSAID %s\n" % ("FOCUS MOVED\n" if self.moved else "", self.answer)
        else:
            out = "".join("WIN %s\n" % json.dumps(w) for w in self.windows) + "END\n"
        return subprocess.CompletedProcess(argv, 0, stdout=out, stderr="")

    def ask_and_settle(self, i, name, asked, settled):
        self.told["also"][i] = {"at": asked, "open": {"page": "/mnt/d/ClaudeWork/" + name}}
        self.told["done"][i] = {"revision": asked, "at": settled}

    def go(self, now, apply=True):
        with open(self.inform, "w") as f:
            json.dump(self.told, f)
        rc, out = R.run_pass(apply, now, self.up, self.run, self.inform, [self.shard])
        self.out = out
        return rc, out

    def log(self):
        p = os.path.join(R.folder(self.up), "closed_pages.log")
        return open(p).read() if os.path.exists(p) else ""

    def handles(self):
        return [w["h"] for w in self.windows]


def settled(d, **kw):
    """A desk with one page that he settled 100 s after a pass saw it, and the pass after that not yet run."""
    k = Desk(d)
    k.page("art\\a\\look.html", **{x: kw.pop(x) for x in ("text",) if x in kw})
    k.window(1, "art\\a\\look.html", **kw)
    k.go(T0)
    k.ask_and_settle("need-1", "art/a/look.html", T0 - 50, T0 + 100)
    return k


def t_pages_a_settled_page_closes_and_is_logged(d):
    k = settled(d)
    k.window(2, "art\\b\\look.html")
    k.page("art\\b\\look.html")
    check(k.handles() == [1, 2], "a page that he has not settled stays")
    rc, out = k.go(T0 + 200)
    check(rc == 0 and k.handles() == [2], "after `ops done` the page closes, and another page stays: %s" % out)
    check("D:\\ClaudeWork\\art\\a\\look.html" in k.log() and "ops done" in k.log() and k.log().count("\n") == 1,
          "the log holds its path and the cause: %s" % k.log())


def t_pages_a_closed_line_needs_the_page_and_his_answer(d):
    for i, (extra, page, closes) in enumerate((
            ({"ownerSaid": "I like it"}, "D:\\ClaudeWork\\art\\a\\look.html", True),
            ({"byCard": "Look -> yes"}, "/mnt/d/ClaudeWork/art/a/look.html,", True),
            ({"perRuling": "X"}, "D:\\ClaudeWork\\art\\a\\look.html", False),
            ({"ownerSaid": "I like it"}, "D:\\ClaudeWork\\art\\a", False),
            ({"ownerSaid": "I like it"}, "D:\\ClaudeWork\\art\\a\\look.html.old", False))):
        k = Desk(os.path.join(d, str(i)) if not os.makedirs(os.path.join(d, str(i))) else d)
        k.page("art\\a\\look.html")
        k.window(1, "art\\a\\look.html")
        k.go(T0)
        with open(k.shard, "w") as f:
            for e in (dict(extra, event="close", noCode="page %s shown" % page, tsn=int((T0 + 50) * 1e9)),
                      {"event": "note", "tsn": int((T0 + 60) * 1e9)}):
                f.write(json.dumps(e) + "\n")
        k.go(T0 + 200)
        check((k.handles() == []) is closes, "a closed line with %s that names %s %s" % (
            list(extra)[0], page, "closes the page" if closes else "closes nothing"))
    s = os.path.join(d, "asked")
    os.makedirs(s)
    k = Desk(s)
    k.page("art\\a\\look.html")
    k.window(1, "art\\a\\look.html")
    k.go(T0)
    with open(k.shard, "w") as f:
        f.write(json.dumps({"event": "close", "ownerSaid": "I like it", "noCode": "page D:\\ClaudeWork\\art\\a\\look.html shown",
                            "tsn": int((T0 + 50) * 1e9)}) + "\n")
    k.told["also"]["need-2"] = {"at": T0 + 100, "open": {"page": "D:\\ClaudeWork\\art\\a\\look.html"}}
    k.go(T0 + 200)
    check(k.handles() == [1], "asked about after the closed line: it stays: %s" % k.out)


def t_pages_doubt_keeps_it_open(d):
    cases = {
        "two tabs": dict(tabs=2), "a group of tabs": dict(groups=1), "the window in front": dict(front=True),
        "typed text": dict(texts=["my new words"]),
        "a short text that stands in the page as another word": dict(text="<title>Look</title><p>yes</p><textarea></textarea>", texts=["yes"]),
        "a typed word that is only the value of a choice": dict(
            text='<title>Look</title><input type="radio" value="yes"><select><option value="yes">y</option></select><textarea></textarea>',
            texts=["yes"]),
        "a file that says nothing of what was typed": dict(text="<title>Look</title><div contenteditable></div>"),
        "a page that asks before it closes": dict(text="<title>Look</title><script>onbeforeunload = () => 'Stay?'</script>"),
        "text fields that could not be read": dict(text="<title>Look</title><textarea></textarea>", url=None, texts=None),
        "another title, and no page to read": dict(title="Something else", url=None, texts=None),
        "an address box that names another place": dict(address="D:/ClaudeWork/art/b/look.html"),
        "an address box that he is typing in": dict(address="mail"),
    }
    for i, (label, kw) in enumerate(cases.items()):
        s = os.path.join(d, str(i))
        os.makedirs(s)
        k = settled(s, **kw)
        k.page("art\\a\\look.decisions.json", json.dumps({"another question": "yes"}))
        _, out = k.go(T0 + 200)
        check(k.handles() == [1] and k.closed == [] and "but" in out[0], "%s: it stays, and the doubt is said: %s" % (label, out))
        check("my new words" not in " ".join(out) + open(os.path.join(R.folder(k.up), "reading.json")).read(),
              "%s: no typed text is written" % label)
    for i, (label, kw, name) in enumerate((
            ("the text stands in the page itself", dict(text="<title>Look</title><textarea>A &amp; B</textarea>", texts=["A & B"]), None),
            ("the text is a text field's own first text", dict(text='<title>Look</title><input type="text" value="A &amp; B">',
                                                              texts=["A & B"]), None),
            ("the text stands in a .json file beside it", dict(texts=['I say "yes" to all']), "art\\a\\look.decisions.json"),
            ("no page to read, but no text field in its file and its own title", dict(url=None, texts=None), None))):
        s = os.path.join(d, "x%d" % i)
        os.makedirs(s)
        k = settled(s, **kw)
        if name:
            k.page(name, json.dumps({"note": 'I say "yes" to all'}))
        k.go(T0 + 200)
        check(k.handles() == [], "%s: it closes: %s" % (label, k.out))


def t_pages_shown_again_or_changed_after_he_settled_stays(d):
    for i, label in enumerate(("opened after", "shown again after", "changed after", "asked again after",
                               "asked about by another item after")):
        s = os.path.join(d, str(i))
        os.makedirs(s)
        k = settled(s)
        if i == 0:
            k.windows[0]["h"] = 9
        if i == 1:
            R.note_shown(1, "D:\\ClaudeWork\\art\\a\\look.html", T0 + 150, d=k.up)
        if i == 2:
            k.page("art\\a\\look.html", at=T0 + 150)
        if i == 3:
            k.told["also"]["need-1"]["at"] = T0 + 150
        if i == 4:
            k.told["also"]["need-2"] = {"at": T0 + 150, "open": {"page": "D:\\ClaudeWork\\art\\a\\look.html"}}
        k.go(T0 + 200)
        k.go(T0 + 500)
        check(len(k.windows) == 1, "%s he settled it: it stays: %s" % (label, k.out))
    s = os.path.join(d, "early")
    os.makedirs(s)
    k = Desk(s)
    k.page("art\\a\\look.html")
    k.go(T0)
    k.window(1, "art\\a\\look.html")
    R.note_shown(1, "D:\\ClaudeWork\\art\\a\\look.html", T0 + 10, d=k.up)
    k.ask_and_settle("need-1", "art/a/look.html", T0 + 5, T0 + 100)
    k.go(T0 + 200)
    check(k.handles() == [], "opened by open_front.py and settled between two passes: it closes: %s" % k.out)
    s = os.path.join(d, "older")
    os.makedirs(s)
    k = settled(s)
    k.told["also"]["need-0"] = {"at": T0 - 60, "open": {"page": "D:\\ClaudeWork\\art\\a\\look.html"}}
    k.go(T0 + 200)
    check(k.handles() == [], "an older item that still names the page does not hold it open: %s" % k.out)


def t_pages_the_older_of_two_copies_closes(d):
    k = Desk(d)
    k.page("art\\a\\look.html")
    k.window(1, "art\\a\\look.html")
    k.go(T0)
    k.windows.append(dict(k.windows[0], h=2))
    k.go(T0 + 200)
    check(k.handles() == [2], "the window that was there first closes: %s" % k.out)
    k.windows += [dict(k.windows[0], h=3, address=k.windows[0]["address"] + "#b", url=k.windows[0]["url"] + "#b"),
                  dict(k.windows[0], h=4, tabs=3)]
    k.go(T0 + 400)
    check(k.handles() == [2, 3, 4], "another place of the page, and a copy among other tabs, are no second copy: %s" % k.out)
    k.windows = [dict(k.windows[0], h=5), dict(k.windows[0], h=6)]
    k.go(T0 + 600)
    check(k.handles() == [5], "two that one pass saw first: the one further back closes: %s" % k.out)
    k.windows = [dict(k.windows[0], h=5, texts=["typed"]), dict(k.windows[0], h=7)]
    k.go(T0 + 800)
    check(k.handles() == [5, 7], "an older copy with typed text stays: %s" % k.out)


def t_pages_only_local_pages_under_claudework(d):
    k = Desk(d)
    for i, url in enumerate(("https://mail.google.com/mail/u/0/", "file:///D:/Luke/dev/Ops/screen/index.html", "chrome://newtab/",
                             "http://localhost:8765/look.html", "file:///D:/ClaudeWorkshop/look.html")):
        for h in (10 * i, 10 * i + 1):
            k.window(h, "x.html", url=url, address=url.replace("file:///", ""), texts=None)
    before = k.handles()
    rc, out = k.go(T0)
    k.go(T0 + 400)
    check(k.handles() == before and out == [] and k.closed == [], "mail, the web, a local server and other folders are never touched: %s" % out)


def t_pages_never_takes_the_focus(d):
    for call in ("SetForegroundWindow", "ShowWindow", "SwitchToThisWindow", "SetFocus", "BringWindowToTop", "keybd_event",
                 "SetWindowPos", "Start-Process", ".Invoke("):
        check(call not in R.PS_READ + R.PS_CLOSE, "neither the read nor the close uses %s" % call)
    check("-not $r.front" in R.PS_CLOSE, "the close looks again whether the window came to the front meanwhile")
    sc = R.PS_CLOSE % ("x", R.AT_REST_S, R.CLOSE_WAIT_S)
    check(R.AT_REST_S >= 60 and 0 < sc.find("IdleS() -lt %d) { $out = 'BUSY' }" % R.AT_REST_S) < sc.find("PostMessage($p"),
          "no window closes within a minute of his last key or mouse move")
    k = settled(d)
    k.answer = "BUSY"
    rc, out = k.go(T0 + 200)
    check(rc == 0 and k.handles() == [1] and out[0].startswith("BUSY") and k.log() == "", "while he works the page waits: %s" % out)
    k.answer, k.moved = "CLOSED", True
    rc, out = k.go(T0 + 500)
    check(rc == 1 and k.handles() == [] and "CAME TO THE FRONT" in out[0], "a focus that moved is said, and the pass fails: %s" % out)


def t_pages_says_what_did_not_close(d):
    k = settled(d)
    k.answer = "STAYED"
    rc, out = k.go(T0 + 200)
    check(rc == 1 and out[0].startswith("STAYED") and k.log() == "", "a window that stayed is said, and is not in the log: %s" % out)
    k.answer = "CHANGED"
    rc, out = k.go(T0 + 200)
    check(rc == 0 and out[0].startswith("CHANGED") and k.log() == "", "a window that changed under the read is left: %s" % out)
    k.answer = "CLOSED"
    n = len(k.closed)
    k.go(T0 + 200, apply=False)
    check(len(k.closed) == n and "would close" in k.out[0], "without --apply nothing closes: %s" % k.out)


def t_pages_could_not_look_is_an_error(d):
    ok = {"h": 1, "address": "x", "tabs": 1}
    for label, text in (("no end", "WIN %s\n" % json.dumps(ok)), ("nothing", ""),
                        ("every window unread", 'WIN {"h":0,"error":"no access"}\nEND\n')):
        try:
            R.parse(text)
            check(False, "%s raises" % label)
        except OSError as e:
            check(True, "%s is COULD NOT LOOK, never `no page`: %s" % (label, e))
    check(len(R.parse('WIN %s\nWIN %s\nWIN {"h":0,"error":"gone"}\nEND\n' % (json.dumps(ok), json.dumps(ok)))) == 2,
          "one window that went away while it was read costs only itself")
    try:
        R.read_windows()
        check(False, "a test process never reads his windows")
    except OSError as e:
        check("test process" in str(e), "a test process never reads his windows")


def main():
    keep = R.wsl
    for t in (t_pages_a_settled_page_closes_and_is_logged,
              t_pages_a_closed_line_needs_the_page_and_his_answer, t_pages_doubt_keeps_it_open,
              t_pages_shown_again_or_changed_after_he_settled_stays, t_pages_the_older_of_two_copies_closes,
              t_pages_only_local_pages_under_claudework, t_pages_never_takes_the_focus,
              t_pages_says_what_did_not_close, t_pages_could_not_look_is_an_error):
        with tempfile.TemporaryDirectory() as d:
            try:
                t(d)
            finally:
                R.wsl = keep
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
