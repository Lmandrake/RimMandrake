#!/usr/bin/env python3
"""selftest_pre_design_concepts.py: the Pre-Design Concepts store (design/pre_design_concepts/), its program
pre_design_concepts.py, and its count. Promises: design/specs/2026-11-26-pre-design-concepts/boundary.md.
Item RIMMANDRAKE_BUILD_IDEAS_LIST_AT_INTAKE_TWO_IDEAS_SAT_UNPLACED.

    python3 src/RimMandrake/Utils/selftest_pre_design_concepts.py

Each check first proves that it can see (a planted fault inside the test is caught), then reads the real store.
Offline: no ledger, no network.
"""
import datetime as DT
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
STORE = os.path.join(REPO, "design", "pre_design_concepts")
PROG = os.path.join(HERE, "pre_design_concepts.py")
sys.path.insert(0, HERE)
import time_budget  # noqa: E402
CHILD_TIMEOUT_S = time_budget.CALL_S     # the hang guard of one child run (class call)


def lib():
    import pre_design_concepts as P  # noqa: E402  imported late: a missing module is this test's red, named
    return P


def run(argv):
    r = subprocess.run([sys.executable] + argv, capture_output=True, text=True, timeout=CHILD_TIMEOUT_S)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def concept(name, added, offered="never", answer="none yet", kind="new mod", went=""):
    return ("# %s\n\n- **Name:** %s\n- **Kind:** %s\n- **Gets:** the player gets a planted thing.\n- **Added:** %s\n"
            "- **From ticket:** `PLANTED_TICKET_NAME_ONLY`\n- **Code:** none, planted.\n- **Last offered:** %s\n"
            "- **His answer:** %s\n%s\n## Everything known\n\nPlanted.\n"
            % (name, name, kind, added, offered, answer, ("- **Went to:** %s\n" % went) if went else ""))


def tmp_root(copy_real=True):
    """-> a temp root whose design/pre_design_concepts holds a copy of the real store (or nothing)."""
    t = tempfile.mkdtemp(prefix="pre_design_concepts_st_")
    d = os.path.join(t, "design", "pre_design_concepts")
    if copy_real:
        shutil.copytree(STORE, d)
    else:
        os.makedirs(d)
    return t, d


def t_check_passes_on_the_real_store():
    """`check` exits 0 on the real store; a concept file that lacks a field fails by the file's name and the field."""
    P = lib()
    t, d = tmp_root()
    try:
        files = sorted(f for f in os.listdir(d) if P.is_concept_file(f))
        assert files, "the real store holds no concept file"
        p = os.path.join(d, files[0])
        text = open(p, encoding="utf-8").read()
        broken = re.sub(r"(?m)^- \*\*Kind:\*\*.*\n", "", text, count=1)
        assert broken != text, "the plant did not change %s" % files[0]
        open(p, "w", encoding="utf-8").write(broken)
        rc, out = run([PROG, "check", "--store", d])
        assert rc == 1 and files[0] in out and "Kind" in out, "a file with no Kind was not named: rc=%d %s" % (rc, out)
    finally:
        shutil.rmtree(t)
    rc, out = run([PROG, "check"])
    assert rc == 0, "check fails on the real store: %s" % out[-600:]
    r = P.read_store(STORE)
    assert r["count"] != P.UNM and not r["faults"], (r["why"], r["faults"])
    for c in r["concepts"]:
        assert re.search(r'"[^"]{8,}"', c["body"]), "%s: the body quotes no owner words" % c["file"]


def t_unreadable_store_reads_unmeasured():
    """A store that cannot be read gives UNMEASURED with its cause, never 0: a missing folder, a file in
    the folder's place, a concept file that cannot be read. An empty store reads 0, a measured zero."""
    P = lib()
    cases = []
    t, d = tmp_root(copy_real=False)
    shutil.rmtree(d)
    cases.append((t, "missing"))
    t, d = tmp_root(copy_real=False)
    os.rmdir(d)
    open(d, "w").write("not a folder")
    cases.append((t, "NotADirectoryError"))
    t, d = tmp_root(copy_real=False)
    os.makedirs(os.path.join(d, "a_folder.md"))
    cases.append((t, "a_folder.md"))
    for t, cause in cases:
        try:
            r = P.read_store(os.path.join(t, "design", "pre_design_concepts"))
        finally:
            shutil.rmtree(t)
        assert r["count"] == P.UNM == "UNMEASURED", "an unreadable store (%s) gave %r" % (cause, r["count"])
        assert cause in str(r["why"]), "the UNMEASURED reading does not name %r: %s" % (cause, str(r["why"])[:300])
    t, d = tmp_root(copy_real=False)
    try:
        n = P.read_store(d)["count"]
    finally:
        shutil.rmtree(t)
    assert n == 0, "an empty store did not read a measured 0: %r" % n


def t_due_puts_never_offered_first():
    """`due` lists the concepts never offered first, oldest added first, then the ones offered longest ago; at most
    four; never a concept that went. `offered` writes the date and his answer, and moves the concept back."""
    t, d = tmp_root(copy_real=False)
    try:
        for fn, args in (("old_offer.md", ("Old offer", "2026-01-01", "2026-02-01", "let it sleep")),
                         ("new_offer.md", ("New offer", "2026-01-01", "2026-03-01", "let it sleep")),
                         ("never_late.md", ("Never late", "2026-05-01")),
                         ("never_early.md", ("Never early", "2026-04-01")),
                         ("gone.md", ("Gone", "2025-01-01", "never", "none yet", "new mod", "a ticket")),
                         ("fifth.md", ("Fifth", "2026-01-01", "2026-04-01", "let it sleep"))):
            open(os.path.join(d, fn), "w", encoding="utf-8").write(concept(*args))
        rc, out = run([PROG, "due", "--store", d])
        got = [ln.split(" · ")[0].strip() for ln in out.splitlines() if ln.strip()]
        assert rc == 0 and got == ["Never early", "Never late", "Old offer", "New offer"], (rc, out)
        rc, out = run([PROG, "offered", "never early", "--answer", "a planted answer", "--store", d])
        assert rc == 0, out
        text = open(os.path.join(d, "never_early.md"), encoding="utf-8").read()
        today = DT.date.today().isoformat()
        assert "- **Last offered:** %s" % today in text and "a planted answer" in text, text[:600]
        rc, out = run([PROG, "due", "--store", d])
        got = [ln.split(" · ")[0].strip() for ln in out.splitlines() if ln.strip()]
        assert got == ["Never late", "Old offer", "New offer", "Fifth"], got
        rc, out = run([PROG, "offered", "no such concept", "--answer", "x", "--store", d])
        assert rc != 0 and "no such concept" in out, "an unknown name was not refused by name: %s" % out
        # Name with underscore, ## Offers without trailing newline, blank/multiline --answer, and missing conductor dir
        open(os.path.join(d, "ash.md"), "w", encoding="utf-8").write(
            concept("RM_Pyrelands ash", "2026-05-02").rstrip("\n") + "\n\n## Offers")
        rc, out = run([PROG, "offered", "   ", "--answer", "x", "--store", d])
        assert rc != 0, "blank concept name must fail"
        rc, out = run([PROG, "offered", "Never late", "--answer", "   ", "--store", d])
        assert rc != 0 and "answer" in out.lower(), "blank --answer would corrupt His answer field and must be refused: %s" % out
        rc, out = run([PROG, "offered", "RM_Pyrelands ash", "--answer", "first line\nsecond line", "--store", d])
        assert rc == 0, "concept Name containing underscore was not matched by offered: %s" % out
        ash_text = open(os.path.join(d, "ash.md"), encoding="utf-8").read()
        assert "- %s: first line second line\n" % today in ash_text, "offer dropped after bare ## Offers at EOF: %r" % ash_text[-200:]
        rc, out = run([PROG, "check", "--store", d])
        assert rc == 0, "check failed after offered: %s" % out
        P = lib()
        missing_con = os.path.join(t, "uncreated_storage", "conductor")
        s_rc, s_rec = P.sweep(d, missing_con + "/", True, DT.datetime(2026, 12, 2, 12, 0))
        assert s_rc == 0 and os.path.isfile(os.path.join(missing_con, "log.md")), (s_rc, s_rec)
    finally:
        shutil.rmtree(t)


def t_a_moved_record_is_not_a_concept():
    """A page `moved_<date>.md` (the record of tickets moved into the store) is no concept: `check` passes with it, and
    the count, the names and `due` do not change."""
    P = lib()
    r = P.read_store(STORE)
    t, d = tmp_root()
    try:
        due_cmd = [PROG, "due", "--store", d]
        rc, before = run(due_cmd)
        assert rc == 0, before
        with open(os.path.join(d, "moved_2000-01-01.md"), "w", encoding="utf-8") as log:
            log.write("# Tickets moved\n\nA table with no concept fields.\n")
        rc, out = run([PROG, "check", "--store", d])
        assert rc == 0, "check refuses a moved_ record: rc=%d %s" % (rc, out[-300:])
        r2 = P.read_store(d)
        assert r2["count"] == r["count"] and r2["names"] == r["names"], (r2["count"], r["count"], r2["names"])
        # A record shaped like a concept would sort first if due included moved records.
        with open(os.path.join(d, "moved_2000-01-01.md"), "w", encoding="utf-8") as log:
            log.write(concept("Moved log marker", "2000-01-01"))
        rc, after = run(due_cmd)
        assert rc == 0 and after == before, (rc, before, after)
    finally:
        shutil.rmtree(t)


def t_charter_routes_concepts_to_store():
    """CHARTER.md routes nonbinding ideas to design/pre_design_concepts/, never straight to design/V2_DREAMS.md."""
    charter = open(os.path.join(REPO, "infrastructure", "agents", "CHARTER.md"), encoding="utf-8").read()
    assert "design/pre_design_concepts/" in charter, "CHARTER.md does not name design/pre_design_concepts/"
    assert not re.search(r"go\s+straight\s+to\s+`?design/V2_DREAMS\.md`?", charter), (
        "CHARTER.md still routes nonbinding ideas straight to design/V2_DREAMS.md")


def main():
    tests = [t_check_passes_on_the_real_store, t_unreadable_store_reads_unmeasured,
             t_due_puts_never_offered_first, t_a_moved_record_is_not_a_concept, t_charter_routes_concepts_to_store]
    failed = 0
    for t in tests:
        try:
            t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001  each test's own red, named
            failed += 1
            print("FAIL", t.__name__, "%s: %s" % (e.__class__.__name__, str(e)[:500]))
    print("FAILED %d of %d" % (failed, len(tests)) if failed else "ALL %d PASS" % len(tests))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
