#!/usr/bin/env python3
"""selftest_outside_review_lander.py: the outside reviewer's records-only branches land; a branch that changes code waits.

Each case is real git: a local bare origin, a reviewer clone that pushes branches outside-review/<ID>, and the
lander's clone. The publish is a stand-in (commit the named paths, push to main): ./publish itself is not under test.
Item: RIMMANDRAKE_LAND_OUTSIDE_REVIEW_BRANCHES_HAND_LANDED_EIGHT. Page:
design/specs/2026-11-30-outside-review-lander/boundary.md

    python3 src/RimMandrake/rimflow/selftest_outside_review_lander.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import outside_review_lander as L  # noqa: E402


def subject(argv, module):
    """`--subject <rev>`: test outside_review_lander.py as it stood at that git revision (the repeat guard replays the
    instance: `rimflow guard ... --instance "--subject <the fix>^"`). -> the module."""
    if "--subject" not in argv:
        return module
    import importlib.util
    rev = argv[argv.index("--subject") + 1]
    repo = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    # budget: danger=a hung local git show stops the selftest; longest=under 1 s
    src = subprocess.run(["git", "-C", repo, "show", "%s:src/RimMandrake/rimflow/outside_review_lander.py" % rev],
                         capture_output=True, text=True, timeout=120, check=True).stdout
    path = os.path.join(tempfile.mkdtemp(prefix="selftest-lander-at-"), "outside_review_lander.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    spec = importlib.util.spec_from_file_location("outside_review_lander", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


L = subject(sys.argv, L)

FAILS = []
REC, FLG, LOG = L.RECORDS, L.FLAGS, L.LOG
POL = "design/specs/x/polish.md"


def check(ok, what, got=None):
    print("  %s %s%s" % ("PASS" if ok else "FAIL", what, "" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(what)


def git(cwd, *a):
    # budget: danger=a hung local git call in a fixture stops the selftest; longest=under 1 s (local repo)
    r = subprocess.run(["git", "-C", cwd] + list(a), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr))
    return r.stdout


def rec(n):
    return json.dumps({"file": "src/f%s.py" % n, "verdict": "clean", "n": n})


def put(cwd, path, text):
    full = os.path.join(cwd, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as f:
        f.write(text)


def get(cwd, rev, path):
    """-> the file at rev; None when rev's tree has no such path (a failing git raises)."""
    if not git(cwd, "ls-tree", "--name-only", rev, "--", path).strip():
        return None
    return git(cwd, "show", "%s:%s" % (rev, path))


class World:
    def __init__(self):
        self.d = tempfile.mkdtemp(prefix="orl_")
        self.origin = os.path.join(self.d, "origin.git")
        self.rev = os.path.join(self.d, "reviewer")
        self.land = os.path.join(self.d, "lander")
        self.state = os.path.join(self.d, "state")
        git(self.d, "init", "-q", "--bare", "-b", "main", self.origin)
        git(self.d, "clone", "-q", self.origin, self.rev)
        for k, v in (("user.email", "t@t"), ("user.name", "t")):
            git(self.rev, "config", k, v)
        put(self.rev, REC, rec(0) + "\n")
        put(self.rev, LOG, "# log\n\n## PREFLIGHT\n- result: ran\n")
        put(self.rev, POL, "# polish\n- line one\n- line two\n- line three\n")
        put(self.rev, "src/x.py", "x = 1\n")
        git(self.rev, "add", "-A")
        git(self.rev, "commit", "-q", "-m", "base")
        git(self.rev, "push", "-q", "origin", "HEAD:main")
        git(self.d, "clone", "-q", self.origin, self.land)
        for k, v in (("user.email", "t@t"), ("user.name", "t")):
            git(self.land, "config", k, v)
        self.needs, self.pubs, self.files = [], [], []
        self.file_rc = (0, "filed")
        os.environ["RM_OUTSIDE_REVIEW_LAND_DIR"] = self.state

    def main_commit(self, edits, msg="main moves"):
        """A commit straight on origin/main (another landing)."""
        git(self.rev, "checkout", "-q", "main")
        git(self.rev, "pull", "-q", "--rebase", "origin", "main")
        for p, t in edits.items():
            put(self.rev, p, t)
        git(self.rev, "commit", "-q", "-am", msg)
        git(self.rev, "push", "-q", "origin", "HEAD:main")

    def branch(self, name, edits, append=None, start="origin/main"):
        """A reviewer branch outside-review/<name> from start: edits replace files, append adds to them."""
        git(self.rev, "fetch", "-q", "origin")
        git(self.rev, "checkout", "-q", "-B", "w-" + name, start)
        for p, t in (edits or {}).items():
            put(self.rev, p, t)
        for p, t in (append or {}).items():
            cur = open(os.path.join(self.rev, p)).read() if os.path.exists(os.path.join(self.rev, p)) else ""
            put(self.rev, p, cur + t)
        git(self.rev, "add", "-A")
        git(self.rev, "commit", "-q", "-m", "outside review: " + name)
        git(self.rev, "push", "-q", "origin", "HEAD:refs/heads/outside-review/" + name)
        git(self.rev, "checkout", "-q", "main")

    def publish(self, root, msg, paths):
        self.pubs.append(paths)
        git(root, "add", "--", *paths)
        git(root, "commit", "-q", "-m", msg, "--", *paths)
        git(root, "push", "-q", "origin", "HEAD:main")
        return git(root, "rev-parse", "HEAD").strip(), "PUBLISHED"

    def tick(self, **fx):
        f = {"pause": lambda now: None, "off": lambda: None, "need": lambda t, now: self.needs.append(t),
             "publish": self.publish, "file": self.file}
        f.update(fx)
        return L.tick(root=self.land, apply=True, fx=f)

    def file(self, argv):
        self.files.append(argv)
        return self.file_rc

    def tip(self, name):
        return git(self.land, "rev-parse", "origin/outside-review/" + name).strip()

    def origin_text(self, path):
        return get(self.origin, "main", path)

    def done(self):
        shutil.rmtree(self.d, ignore_errors=True)


def by(r, name):
    return [b for b in r.get("branches") or [] if b["branch"] == "outside-review/" + name][0]


def t_records_only_branch_lands():
    w = World()
    try:
        w.branch("A", {FLG: json.dumps({"file": "src/f1.py", "flag": "x"}) + "\n"},
                 append={REC: rec(1) + "\n", LOG: "\n## A\n- result: PROBLEM\n"})
        w.main_commit({REC: rec(0) + "\n" + rec(9) + "\n"}, "a hand landing on main")
        w.branch("B", {"src/x.py": "x = 2\n"}, append={REC: rec(2) + "\n", LOG: "\n## B\n- result: PROBLEM\n"})
        code, r = w.tick()
        check(code == L.OK and r["status"] == "landed", "the beat lands", (code, r.get("status"), r.get("why")))
        check(by(r, "A")["class"] == "lands", "the records-only branch is classed lands", by(r, "A"))
        check(w.origin_text(REC) == rec(0) + "\n" + rec(9) + "\n" + rec(1) + "\n",
              "main's record lines stay in order and the branch's new line follows, once", w.origin_text(REC))
        check(w.origin_text(FLG) == json.dumps({"file": "src/f1.py", "flag": "x"}) + "\n",
              "the branch's flag line lands", w.origin_text(FLG))
        check(len(w.pubs) == 1, "one publish lands the paths", w.pubs)
        b = by(r, "B")
        check(b["class"] == "waits" and "src/x.py" in b["why"], "the branch that changes src/ waits, named with its path",
              b)
        check(w.origin_text("src/x.py") == "x = 1\n", "its change stays off main")
        check(rec(2) not in w.origin_text(REC), "its record stays off main")
        check(r.get("waiting") == ["outside-review/B"], "the reading names it", r.get("waiting"))
        check(len(w.files) == 1 and "outside-review/B" in " ".join(w.files[0]) and not w.needs,
              "one reader ticket names it, and no NEEDS CONDUCTOR line", (w.files, w.needs))
    finally:
        w.done()


def t_a_landed_branch_is_skipped():
    w = World()
    try:
        w.branch("A", None, append={REC: rec(1) + "\n"})
        w.branch("B", {"src/x.py": "x = 2\n", FLG: json.dumps({"file": "src/x.py", "flag": "y"}) + "\n"},
                 append={REC: rec(2) + "\n"})
        w.tick()
        n = len(w.pubs)
        code, r = w.tick()
        check(code == L.OK and len(w.pubs) == n, "a second beat publishes nothing", (code, r.get("status"), w.pubs))
        check(by(r, "A")["class"] == "landed", "the landed branch reads landed", by(r, "A"))
        w.main_commit({REC: w.origin_text(REC) + rec(2) + "\n"}, "the Conductor lands B's record and refuses its change")
        code, r = w.tick()
        check(by(r, "B")["class"] == "landed", "a waiting branch whose record lines are on main reads landed, its "
              "refused flag off main", by(r, "B"))
        check(len(w.pubs) == n, "and nothing is published for it", w.pubs)
        flag_c = json.dumps({"file": "src/x.py", "flag": "flag-only"})
        w.branch("C", {"src/x.py": "x = 3\n", FLG: flag_c + "\n"})
        code, r = w.tick()
        check(by(r, "C")["class"] == "waits", "a flag-only waiting branch waits while its flag line is off main",
              by(r, "C"))
        git(w.rev, "checkout", "-q", "main")
        git(w.rev, "pull", "-q", "--rebase", "origin", "main")
        put(w.rev, FLG, (w.origin_text(FLG) or "") + flag_c + "\n")
        git(w.rev, "add", "--", FLG)
        git(w.rev, "commit", "-q", "-m", "a reader lands C's flag line on main")
        git(w.rev, "push", "-q", "origin", "HEAD:main")
        code, r = w.tick()
        check(by(r, "C")["class"] == "waits", "a flag-only branch whose flag line is on main and whose change is "
              "off main waits (the worker on macOS lands its own flags first; Archmagi, 2026-12-03)", by(r, "C"))
        until = L.FLAGS_SHOW_A_READER_UNTIL
        L.FLAGS_SHOW_A_READER_UNTIL = 2 ** 40
        try:
            code, r = w.tick()
        finally:
            L.FLAGS_SHOW_A_READER_UNTIL = until
        check(by(r, "C")["class"] == "landed", "a tip made before door order 19 is still decided by its flag lines "
              "alone (a reader landed them)", by(r, "C"))
        put(w.rev, "src/x.py", "x = 3\n")
        git(w.rev, "add", "--", "src/x.py")
        git(w.rev, "commit", "-q", "-m", "a reader lands C's change on main")
        git(w.rev, "push", "-q", "origin", "HEAD:main")
        code, r = w.tick()
        check(by(r, "C")["class"] == "landed", "a waiting branch with no record line is decided by its flag lines "
              "and its change on main", by(r, "C"))
        check(len(w.pubs) == n, "and nothing is published for the flag-only landed branch", w.pubs)
    finally:
        w.done()


def t_the_log_never_loses_a_line():
    w = World()
    try:
        w.branch("A", None, append={LOG: "\n## A\n- result: CLEAN\n"})
        w.branch("B", None, append={LOG: "\n## A\n- result: CLEAN\n\n## B\n- result: CLEAN"})  # no last newline
        w.tick()
        got = w.origin_text(LOG)
        check(got is not None and got.rstrip("\n").endswith("## B\n- result: CLEAN") and got.count("## A") == 1,
              "the newest branch's log is taken when it keeps main's lines", got)
        w.main_commit({LOG: got.rstrip("\n") + "\n\n## CONDUCTOR NOTE\n- by hand\n"}, "a hand line in the log")
        w.branch("C", None, append={REC: rec(3) + "\n", LOG: "\n## C\n- result: CLEAN\n"},
                 start="origin/outside-review/B")
        w.tick()
        got2 = w.origin_text(LOG)
        check(all(x in got2.split("\n") for x in got.rstrip("\n").split("\n")) and "## CONDUCTOR NOTE" in got2,
              "no line of main's log is removed", got2)
        check("## C" in got2 and got2.count("## B") == 1, "the landing branch's new block is appended once", got2)
        # a log differing only in its last newline counts as the same lines (nothing written or published)
        w.branch("D", {LOG: got2.rstrip("\n")})
        pubs_before = len(w.pubs)
        code_d, r_d = w.tick()
        check(code_d == L.OK and len(w.pubs) == pubs_before and LOG not in (r_d.get("writes") or [])
              and r_d.get("log") is None,
              "a log differing only in its last newline counts as the same lines",
              (code_d, r_d.get("status"), r_d.get("log"), r_d.get("writes")))
        # a landing branch that rewrote its base log gives no entry, and the reading names it
        base_b_log = get(w.origin, "refs/heads/outside-review/B", LOG) or ""
        w.branch("E", {LOG: base_b_log.replace("# log", "# REWRITTEN", 1) + "\n\n## E\n- result: CLEAN\n"},
                 append={REC: rec(5) + "\n"}, start="origin/outside-review/B")
        code_e, r_e = w.tick()
        got3 = w.origin_text(LOG)
        check(code_e == L.OK and r_e["status"] == "landed" and "## E" not in got3
              and "rewrote" in (r_e.get("log") or "") and "E" in (r_e.get("log") or ""),
              "a branch that rewrote its log gives no entry and the reading names it", (code_e, r_e.get("log"), got3))
    finally:
        w.done()


def t_polish_merges_or_waits():
    w = World()
    try:
        base = ["- l%d" % i for i in range(1, 10)]
        w.main_commit({POL: "\n".join(base) + "\n"}, "a longer polish list")
        w.branch("A", {POL: "\n".join(x for x in base if x != "- l5") + "\n"})           # takes line five
        w.branch("B", {POL: "\n".join(["- l1 by B"] + base[1:]) + "\n"})
        w.main_commit({POL: "\n".join(["- l1 by main"] + base[1:] + ["- l10"]) + "\n"})
        code, r = w.tick()
        got = w.origin_text(POL)
        check(by(r, "A")["class"] == "lands", "a polish change classes lands", by(r, "A"))
        want = "\n".join(["- l1 by main"] + [x for x in base[1:] if x != "- l5"] + ["- l10"]) + "\n"
        check(got == want, "it merges three-way: its line goes and main's own changes stay", got)
        b = by(r, "B")
        check(b["class"] == "waits" and POL in b["why"], "a polish change that conflicts waits, named with its file", b)
    finally:
        w.done()


def t_a_bad_record_waits():
    w = World()
    try:
        w.branch("A", None, append={REC: "not json\n"})
        w.branch("B", {REC: ""})
        w.branch("C", {FLG: "[]\n"}, append={REC: rec(3) + "\n"})
        before = w.origin_text(REC)
        flags_before = w.origin_text(FLG)
        code, r = w.tick()
        check(by(r, "A")["class"] == "waits" and "JSON" in by(r, "A")["why"], "a line that is not JSON waits", by(r, "A"))
        check(by(r, "B")["class"] == "waits" and "removes" in by(r, "B")["why"], "a branch that removes a line waits",
              by(r, "B"))
        c = by(r, "C")
        check(c["class"] == "waits" and FLG in c["why"] and "JSON object" in c["why"],
              "a JSON array in the flags file makes the branch wait", c)
        check(w.origin_text(REC) == before and w.origin_text(FLG) == flags_before and not w.pubs,
              "neither a bad flag nor its branch's valid record lands", (w.origin_text(REC), w.origin_text(FLG)))
    finally:
        w.done()


REAL = ("dirty-scan-hour-17", "RIMMANDRAKE_FIX_COULD_NOT_LOOK_LINT_THREE_NEW_SITES_RED_ON_MAIN")   # waited 2026-12-03..04


def _filed_ids(w):
    return [a[a.index("file") + 1] for a in w.files if "file" in a]


def _arg(argv, flag):
    return argv[argv.index(flag) + 1] if flag in argv else None


def t_a_waiting_branch_is_named_once():
    """Each waiting tip gets one Workshop reader ticket, not a NEEDS CONDUCTOR line. The two real tips that waited
    from 2026-12-03 with no reader, each already named to the Conductor by the parent, are filed at the next beat."""
    w = World()
    try:
        w.branch(REAL[0], {"src/x.py": "x = 2\n"}, append={REC: rec(2) + "\n"})
        w.branch(REAL[1], {"src/y.py": "y = 1\n"}, append={REC: rec(3) + "\n"})
        git(w.land, "fetch", "-q", "origin", "+refs/heads/outside-review/*:refs/remotes/origin/outside-review/*")
        tips = [w.tip(n) for n in REAL]
        os.makedirs(w.state, exist_ok=True)
        with open(os.path.join(w.state, "named.json"), "w") as f:   # the parent named both to the Conductor
            json.dump({"outside-review/%s@%s" % (n, t[:12]): 1796300000 for n, t in zip(REAL, tips)}, f)
        w.tick()
        ids = _filed_ids(w)
        want = ["RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_" + t[:12].upper() for t in tips]
        check(sorted(ids) == sorted(want), "each real waiting tip named before gets one reader ticket", ids)
        check(not w.needs, "no NEEDS CONDUCTOR line when the ticket is filed", w.needs)
        for n, t in zip(REAL, tips):
            a = next((a for a in w.files if t[:12].upper() in " ".join(a)), None) or []
            eff, title = _arg(a, "--effect") or "", _arg(a, "--title") or ""
            check(eff == "cmd:python3 src/RimMandrake/rimflow/outside_review_lander.py settled outside-review/%s %s"
                  % (n, t), "the ticket of %s carries the settled check on its full tip" % n, eff)
            check(t in title and "planted fault" in title and "outside_review_receipts" in title and "src/" in title,
                  "the ticket of %s names the full tip, the paths and the reader's act" % n, title)
        w.tick()
        check(len(w.files) == 2, "a second beat on the same tips files nothing", len(w.files))
        w.branch(REAL[0], {"src/x.py": "x = 3\n"}, start="origin/outside-review/" + REAL[0])
        w.tick()
        check(len(w.files) == 3, "a new tip gets its own ticket", len(w.files))
    finally:
        w.done()


def t_a_failed_filing_names_it_once_and_files_again():
    w = World()
    try:
        w.branch("B", {"src/x.py": "x = 2\n"}, append={REC: rec(2) + "\n"})
        w.file_rc = (5, "file refused: the ledger is busy")
        w.tick()
        w.tick()
        check(len(w.needs) == 1 and "ledger is busy" in w.needs[0] and "outside-review/B" in w.needs[0],
              "a failed filing writes one NEEDS CONDUCTOR line with the filing's words", w.needs)
        check(len(w.files) == 2, "each beat tries to file again while the filing fails", len(w.files))
        w.file_rc = (0, "filed")
        w.tick()
        w.tick()
        check(len(w.files) == 3, "the filing that passes is the last", len(w.files))
        w.branch("C", {"src/z.py": "z = 2\n"}, append={REC: rec(4) + "\n"})
        git(w.land, "fetch", "-q", "origin", "+refs/heads/outside-review/*:refs/remotes/origin/outside-review/*")
        w.file_rc = (2, "%s already exists — give the new item its own name" % L.ticket_id(w.tip("C")))
        w.tick()
        w.tick()
        check(len(w.files) == 4 and len(w.needs) == 1, "an id that already exists counts as filed", (w.files, w.needs))
    finally:
        w.done()


def t_settled_reads_the_plan():
    w = World()
    try:
        settled = getattr(L, "settled", None)
        check(settled is not None, "the lander has a settled check")
        if settled is None:
            return
        w.branch(REAL[1], {"src/y.py": "y = 1\n"}, append={REC: rec(3) + "\n"})
        name = "outside-review/" + REAL[1]
        git(w.land, "fetch", "-q", "origin", "+refs/heads/outside-review/*:refs/remotes/origin/outside-review/*")
        tip = w.tip(REAL[1])
        check(settled(w.land, name, tip)[0] == 1, "a waiting tip reads 1 (the check fails)")
        git(w.rev, "checkout", "-q", "main")
        git(w.rev, "pull", "-q", "--rebase", "origin", "main")
        put(w.rev, L.RECEIPTS + "/%s.txt" % tip, "refused " + name + "\n")
        git(w.rev, "add", "-A")
        git(w.rev, "commit", "-q", "-m", "reader refuses")
        git(w.rev, "push", "-q", "origin", "HEAD:main")
        check(settled(w.land, name, tip)[0] == 0, "a refused tip reads 0 (the check holds)")
        w.branch(REAL[1], {"src/y.py": "y = 2\n"}, start="origin/outside-review/" + REAL[1])
        check(settled(w.land, name, tip)[0] == 0, "a tip the branch moved past reads 0 (the new tip has its ticket)")
        check(settled(w.land, "outside-review/gone", tip)[0] == 0, "a branch that is gone reads 0")
        code, why = settled(os.path.join(w.d, "no-such-clone"), name, tip)
        check(code == 2 and why, "a clone that cannot be read reads 2 with its cause", (code, why))
    finally:
        w.done()


def t_pause_and_off_stop_it():
    w = World()
    try:
        w.branch("A", None, append={REC: rec(1) + "\n"})
        w.branch("B", {"src/x.py": "x = 2\n"}, append={REC: rec(2) + "\n"})
        code, r = w.tick(pause=lambda now: "the owner's pause")
        check(code == L.PAUSED and r["status"] == "paused" and "pause" in r["why"], "the pause stops the beat",
              (code, r))
        code, r = w.tick(off=lambda: "pipe off family:outside_review_land")
        check(code == L.PAUSED and "pipe off" in r["why"], "pipe off stops the beat", (code, r))

        def boom(now):
            raise OSError("db locked")
        code, r = w.tick(pause=boom)
        check(code == L.PAUSED and "could not be read" in r["why"], "an unreadable pause store is a pause", (code, r))
        check(not w.pubs and not w.needs, "nothing published and nobody named", (w.pubs, w.needs))
    finally:
        w.done()


def t_could_not_look_is_not_zero():
    w = World()
    try:
        code, r = w.tick()
        check(code == L.OK and r["status"] == "no_branches", "an origin with no branch reads no_branches", (code, r))
        w.branch("A", None, append={REC: rec(1) + "\n"})
        code, r = w.tick(publish=lambda root, msg, paths: (False, "push refused: hook said no"))
        check(code == L.NOT_LANDED and r["status"] == "not_landed" and "hook said no" in r["why"],
              "a failed publish reads not_landed with its words", (code, r))
        git(w.land, "checkout", "-q", "--", ".")
        git(w.land, "remote", "set-url", "origin", os.path.join(w.d, "gone.git"))
        code, r = w.tick()
        check(code == L.COULD_NOT_LOOK and r["status"] == "could_not_look" and "fetch" in r["why"],
              "a failed fetch reads could_not_look with its cause", (code, r))
        check(json.load(open(os.path.join(w.state, "reading.json")))["status"] == "could_not_look",
              "the reading file says so")
    finally:
        w.done()


def t_a_landing_that_publish_missed_counts():
    w = World()
    try:
        w.branch("A", None, append={REC: rec(1) + "\n"})

        def raced(root, msg, paths):    # the clone's own sync pushed the commit first (Archmagi, 2026-11-30 20:45 PST)
            w.publish(root, msg, paths)
            return False, "REFUSED: nothing to publish: HEAD is already on origin/main"
        code, r = w.tick(publish=raced)
        check(code == L.OK and r["status"] == "landed" and r.get("sha"),
              "origin holds what the beat wrote: the beat reads landed, with origin's commit", (code, r.get("status")))
        check("nothing to publish" in (r.get("publish_said") or ""), "publish's words stay in the reading", r)
        w.branch("C", None, append={REC: rec(3) + "\n"})
        code, r = w.tick(publish=lambda root, msg, paths: (False, "REFUSED: a check went red"))
        check(code == L.NOT_LANDED and r["status"] == "not_landed", "origin without the text still reads not_landed",
              (code, r.get("status")))
    finally:
        w.done()


def t_a_behind_clone_levels_first():
    w = World()
    try:
        w.main_commit({REC: rec(0) + "\n" + rec(9) + "\n"})          # the lander's clone has not pulled this
        w.branch("A", None, append={REC: rec(1) + "\n"})
        code, r = w.tick()
        check(code == L.OK and r["status"] == "landed", "a behind clone pulls first and lands", (code, r))
        check(w.origin_text(REC) == rec(0) + "\n" + rec(9) + "\n" + rec(1) + "\n", "with every line", w.origin_text(REC))
        w.main_commit({REC: w.origin_text(REC) + rec(8) + "\n"})
        w.branch("C", None, append={REC: rec(3) + "\n"})
        put(w.land, REC, "a dirty edit\n")
        code, r = w.tick()
        check(code == L.COULD_NOT_LOOK and REC in r["why"] and "refused" in r["why"],
              "a refused pull writes nothing and names the path", (code, r))
        check(open(os.path.join(w.land, REC)).read() == "a dirty edit\n", "the dirty file is untouched")
    finally:
        w.done()


def t_main_moves_after_planning():
    w = World()
    real_level = L.level
    try:
        w.branch("A", None, append={REC: rec(1) + "\n"})
        moved = []

        def level_after_peer(root, paths):
            if not moved:
                w.main_commit({REC: rec(0) + "\n" + rec(9) + "\n"})
                git(root, "pull", "-q", "--ff-only", "origin", "main")
                moved.append(True)
            return real_level(root, paths)

        L.level = level_after_peer
        code, reading = w.tick()
        check(code == L.OK and w.origin_text(REC) == "\n".join((rec(0), rec(9), rec(1), "")),
              "retain the peer record landed after planning", (reading, w.origin_text(REC)))
    finally:
        L.level = real_level
        w.done()


def t_a_lost_race_is_run_again():
    """Another writer in the shared dispatch clone wins a race; the beat runs the lost step once more (Archmagi,
    2026-11-30: a fetch ref race at 21:11 PST, publish's 'HEAD moved ... Nothing was lost; re-run' at 22:12 PST)."""
    w = World()
    real = getattr(L, "_run", subprocess.run)   # the parent of the fix has no _run door: the test then fails, not crashes
    try:
        w.branch("A", None, append={REC: rec(1) + "\n"})
        seen = []

        def fetch_races_once(cmd, **kw):
            if "fetch" in cmd and not seen:
                seen.append(cmd)
                return subprocess.CompletedProcess(cmd, 1, "", "error: fetching ref refs/remotes/origin/main failed: "
                                                   "incorrect old value provided")
            return real(cmd, **kw)
        L._run = fetch_races_once
        code, r = w.tick()
        check(seen and code == L.OK and r["status"] == "landed",
              "a fetch that loses a ref race once is run again and the beat lands", (code, r.get("status"), r.get("why")))
        L._run = real
        w.branch("B", None, append={REC: rec(2) + "\n"})
        calls = []

        def publish_races_once(root, msg, paths):
            calls.append(paths)
            if len(calls) == 1:
                git(root, "add", "--", *paths)
                git(root, "commit", "-q", "-m", msg, "--", *paths)
                return False, ("REFUSED: the branch was not moved. Your commit is intact on HEAD and nothing was lost; "
                               "re-run ./publish.")
            git(root, "push", "-q", "origin", "HEAD:main")
            return git(root, "rev-parse", "HEAD").strip(), "PUBLISHED"
        code, r = w.tick(publish=publish_races_once)
        check(len(calls) == 2 and code == L.OK and r["status"] == "landed" and rec(2) in (w.origin_text(REC) or ""),
              "a publish refused with 're-run' is run once more and the beat lands", (len(calls), code, r.get("status")))
        L._run = lambda cmd, **kw: (subprocess.CompletedProcess(cmd, 1, "", "incorrect old value provided")
                                    if "fetch" in cmd else real(cmd, **kw))
        w.branch("C", None, append={REC: rec(3) + "\n"})
        code, r = w.tick()
        check(code == L.COULD_NOT_LOOK and r["status"] == "could_not_look",
              "a fetch that loses every time still reads could_not_look", (code, r.get("status")))
        L._run = real
        n = []
        code, r = w.tick(publish=lambda root, msg, paths: (n.append(1), (False, "REFUSED: nothing was lost; re-run"))[1])
        check(len(n) == 2 and code == L.NOT_LANDED, "a publish refused twice runs twice, then reads not_landed",
              (len(n), code, r.get("why")))
        # any other error fails at once and names its cause: no second run
        runs = []

        def fetch_dies(cmd, **kw):
            if "fetch" in cmd:
                runs.append(cmd)
                return subprocess.CompletedProcess(cmd, 128, "", "fatal: unable to access origin: network is down")
            return real(cmd, **kw)
        L._run = fetch_dies
        code, r = w.tick()
        check(len(runs) == 1 and code == L.COULD_NOT_LOOK and "network is down" in (r.get("why") or ""),
              "a fetch that fails for another cause runs once and names the cause", (len(runs), code, r.get("why")))
        L._run = real
        n = []
        code, r = w.tick(publish=lambda root, msg, paths: (n.append(1), (False, "REFUSED: pre-push lint failed"))[1])
        check(len(n) == 1 and code == L.NOT_LANDED and "pre-push lint failed" in (r.get("why") or ""),
              "a publish refused for another cause runs once and names the cause", (len(n), code, r.get("why")))
    finally:
        L._run = real
        w.done()


def t_a_reader_receipt_disposes_of_one_tip():
    w = World()
    try:
        for disposition in ("landed", "refused"):
            name = disposition + "-code"
            ref = "refs/heads/outside-review/" + name
            w.branch(name, {"src/x.py": "x = 2\n"})
            tip = git(w.origin, "rev-parse", ref).strip()
            path = "infrastructure/state/outside_review_receipts/" + tip + ".txt"
            put(w.rev, path, disposition + " outside-review/another-branch\n")
            git(w.rev, "add", "--", path)
            git(w.rev, "commit", "-qm", "receipt for another branch")
            git(w.rev, "push", "-q", "origin", "HEAD:main")

            def kind():
                rows = L.plan(w.land)["branches"]
                return next(r["class"] for r in rows if r["branch"] == "outside-review/" + name)

            check(kind() == "waits", "a wrong branch name does not decide this tip")
            w.main_commit({path: disposition + " outside-review/" + name + "\n"}, "reader disposition")
            check(kind() == disposition, "the exact tip and name read as " + disposition, kind())
            w.branch(name, {"src/x.py": "x = 3\n"}, start=tip)
            check(kind() == "waits", "the next tip waits for its own reader")
    finally:
        w.done()


AUD = "infrastructure/agents/outside_review/def_audit/"


def t_a_zero_finding_def_audit_lands():
    w = World()
    try:
        z1 = "# Def audit: Z1\n\nNo findings.\n\nread: 4 XML files; findings: 0; could not look: 1\n"
        z2 = "# Def audit \u2014 Z2\n- Result: AUDIT 0\n\nAll four checks passed with 0 findings.\n"
        w.branch("DEF_AUDIT_Z1", {AUD + "Z1.md": z1})
        w.branch("DEF_AUDIT_Z2", {AUD + "Z2.md": z2})
        w.branch("DEF_AUDIT_F", {AUD + "F.md": "- mayrequire-top-level a.xml:3 x : runs\n\n"
                                               "read: 2 XML files; findings: 1; could not look: 0\n"})
        w.branch("DEF_AUDIT_M", {AUD + "M.md": z1.replace("Z1", "M"), "src/x.py": "x = 2\n"})
        w.branch("DEF_AUDIT_S", {AUD + "summary.md": "# summary\n- Pyrelands: 0\n"})
        code, r = w.tick()
        check(code == L.OK and r["status"] == "landed", "the beat lands", (code, r.get("status"), r.get("why")))
        for name, path, text in (("Z1", "Z1.md", z1), ("Z2", "Z2.md", z2)):
            check(by(r, "DEF_AUDIT_" + name)["class"] == "lands", "a zero-finding audit (%s) is classed lands" % name,
                  by(r, "DEF_AUDIT_" + name))
            check(w.origin_text(AUD + path) == text, "its report lands on main as the branch wrote it",
                  w.origin_text(AUD + path))
        for name, path, word in (("F", "F.md", "F.md"), ("M", "M.md", "src/x.py"), ("S", "summary.md", "summary.md")):
            b = by(r, "DEF_AUDIT_" + name)
            check(b["class"] == "waits" and word in b["why"], "%s waits, named with %s" % (name, word), b)
            check(w.origin_text(AUD + path) is None, "%s's report stays off main" % name)
        check(len(w.pubs) == 1, "one publish lands both reports", w.pubs)
        check(len(w.files) == 3, "a reader ticket for each waiting branch, none for a landed one", len(w.files))
        code, r = w.tick()
        check(by(r, "DEF_AUDIT_Z1")["class"] == "landed" and len(w.pubs) == 1,
              "a second beat reads it landed and publishes nothing", (by(r, "DEF_AUDIT_Z1"), len(w.pubs)))
        report = AUD + "Z1.md"
        git(w.rev, "fetch", "-q", "origin", "main")
        git(w.rev, "checkout", "-q", "-B", "w-DEF_AUDIT_DELETE", "origin/main")
        git(w.rev, "rm", "--", report)
        git(w.rev, "commit", "-qm", "outside review: delete a zero-finding audit")
        git(w.rev, "push", "-q", "origin", "HEAD:refs/heads/outside-review/DEF_AUDIT_DELETE")
        git(w.rev, "checkout", "-q", "main")
        code, r = w.tick()
        deleted = by(r, "DEF_AUDIT_DELETE")
        check(deleted["class"] == "waits" and report in deleted["why"],
              "a deleted audit report waits, named with its path", deleted)
        check(w.origin_text(report) == z1, "the deleted report stays unchanged on main", w.origin_text(report))

        z3 = z1.replace("Z1", "Z3")
        w.branch("DEF_AUDIT_Z3", {AUD + "Z3.md": z3})
        tip = git(w.origin, "rev-parse", "refs/heads/outside-review/DEF_AUDIT_Z3").strip()
        receipt = "infrastructure/state/outside_review_receipts/%s.txt" % tip
        git(w.rev, "pull", "-q", "--rebase", "origin", "main")
        put(w.rev, receipt, "refused outside-review/DEF_AUDIT_Z3\n")
        git(w.rev, "add", "--", receipt)
        git(w.rev, "commit", "-qm", "a reader refuses one zero-finding audit")
        git(w.rev, "push", "-q", "origin", "HEAD:main")
        git(w.land, "pull", "-q", "--rebase", "origin", "main")   # the fixture's publish pushes; ./publish replays
        code, r = w.tick()
        check(by(r, "DEF_AUDIT_Z3")["class"] == "refused" and w.origin_text(AUD + "Z3.md") is None,
              "a reader's refused receipt keeps a zero-finding audit off main", by(r, "DEF_AUDIT_Z3"))

        # contradictory zero + non-zero counts, nested paths, and merge conflicts all wait
        w.branch("DEF_AUDIT_CONTRA_F", {AUD + "ContraF.md": "- Result: AUDIT 0\n\nread: 2 XML files; findings: 1; could not look: 0\n"})
        w.branch("DEF_AUDIT_CONTRA_A", {AUD + "ContraA.md": "- Result: AUDIT 2\n\nread: 2 XML files; findings: 0; could not look: 0\n"})
        w.branch("DEF_AUDIT_SUB", {AUD + "sub/Nested.md": z1})
        w.branch("DEF_AUDIT_CONFLICT", {AUD + "Z1.md": z1.replace("No findings.", "Branch note.")})
        w.main_commit({AUD + "Z1.md": z1.replace("No findings.", "Main note.")}, "main edits Z1 report")
        git(w.land, "pull", "-q", "--rebase", "origin", "main")
        code, r = w.tick()
        for name, path in (("CONTRA_F", "ContraF.md"), ("CONTRA_A", "ContraA.md"), ("SUB", "sub/Nested.md")):
            b = by(r, "DEF_AUDIT_" + name)
            check(b["class"] == "waits" and path in b["why"], "%s waits, named with %s" % (name, path), b)
            check(w.origin_text(AUD + path) is None, "%s stays off main" % name)
        conflict = by(r, "DEF_AUDIT_CONFLICT")
        check(conflict["class"] == "waits" and (AUD + "Z1.md") in conflict["why"],
              "a conflicting audit report waits, named with its path", conflict)
        check(w.origin_text(AUD + "Z1.md") == z1.replace("No findings.", "Main note."),
              "main's version of the conflicting audit report stays unchanged", w.origin_text(AUD + "Z1.md"))
    finally:
        w.done()


def t_file_reads_take_one_git_call_per_branch():
    """Waste read 57 (2026-12-16): a beat over 310 branches started 2,480 git processes, 1,858 of them an ls-tree and a
    show for each file read. The files of one branch are read in one git call; the plan is unchanged."""
    w = World()
    real = getattr(L, "_run", subprocess.run)
    try:
        for n in range(3):
            w.branch("R%d" % n, None, append={REC: rec(10 + n) + "\n", LOG: "\n## R%d\n- result: ran\n" % n})
        w.branch("CODE", {"src/x.py": "x = 5\n"})
        flag_done = json.dumps({"file": "src/x.py", "flag": "done-batch"})
        w.branch("CODE_DONE", {"src/x.py": "x = 7\n", "src/y.py": "y = 2\n", FLG: flag_done + "\n"})
        w.branch("REC0", {"src/r0.py": "r = 0\n"})
        w.branch("REC1", {"src/r1.py": "r = 1\n"})
        tip0 = git(w.origin, "rev-parse", "refs/heads/outside-review/REC0").strip()
        tip1 = git(w.origin, "rev-parse", "refs/heads/outside-review/REC1").strip()
        receipt0 = "infrastructure/state/outside_review_receipts/%s.txt" % tip0
        receipt1 = "infrastructure/state/outside_review_receipts/%s.txt" % tip1
        git(w.rev, "checkout", "-q", "main")
        git(w.rev, "pull", "-q", "--rebase", "origin", "main")
        put(w.rev, FLG, (w.origin_text(FLG) or "") + flag_done + "\n")
        put(w.rev, "src/x.py", "x = 7\n")
        put(w.rev, "src/y.py", "y = 2\n")
        put(w.rev, receipt0, "refused outside-review/REC0\n")
        put(w.rev, receipt1, "landed outside-review/REC1\n")
        git(w.rev, "add", "--", FLG, "src/x.py", "src/y.py", receipt0, receipt1)
        git(w.rev, "commit", "-qm", "land flag-only code change and two receipts")
        git(w.rev, "push", "-q", "origin", "HEAD:main")
        git(w.land, "fetch", "-q", "origin", "+refs/heads/outside-review/*:refs/remotes/origin/outside-review/*")
        git(w.land, "fetch", "-q", "origin", "main")
        seen = []

        def counting(cmd, **kw):
            seen.append(cmd[3])
            return real(cmd, **kw)
        L._run = counting
        p = L.plan(w.land, fetch=False)
        reads = sum(1 for v in seen if v in ("ls-tree", "show", "cat-file"))
        # 4 read_branch (R0..R2, CODE_DONE) + 1 main_text + 2 receipts (ls-tree + cat-file) + 1 change_on_main = 8
        check(reads <= 8, "file reads take one git call per branch, one for main, one for change_on_main and two for receipts",
              (reads, seen))
        classes = {b["branch"][len(L.PREFIX):]: b["class"] for b in p["branches"]}   # one commit second ties: by name
        want_classes = {
            "R0": "lands", "R1": "lands", "R2": "lands", "CODE": "waits",
            "CODE_DONE": "landed", "REC0": "refused", "REC1": "landed",
        }
        check(classes == want_classes, "the plan's classes are unchanged", classes)
        check(p["writes"].get(REC) == "\n".join([rec(0)] + [rec(10 + n) for n in range(3)] + [""]),
              "the joined records are unchanged", p["writes"].get(REC))
        check("## R2" in (p["writes"].get(LOG) or ""), "the log is taken as before", p.get("log"))
    finally:
        L._run = real
        w.done()


def main():
    for t in (t_records_only_branch_lands, t_a_landed_branch_is_skipped, t_the_log_never_loses_a_line,
              t_a_reader_receipt_disposes_of_one_tip, t_polish_merges_or_waits, t_a_bad_record_waits, t_a_waiting_branch_is_named_once,
              t_a_failed_filing_names_it_once_and_files_again, t_settled_reads_the_plan,
              t_pause_and_off_stop_it, t_could_not_look_is_not_zero, t_a_landing_that_publish_missed_counts,
              t_a_behind_clone_levels_first, t_main_moves_after_planning, t_a_lost_race_is_run_again,
              t_a_zero_finding_def_audit_lands, t_file_reads_take_one_git_call_per_branch):
        print(t.__name__)
        t()
    print("FAIL: %d check(s) failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
