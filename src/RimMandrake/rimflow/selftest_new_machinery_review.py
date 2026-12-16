#!/usr/bin/env python3
"""Offline promises of the new-machinery review boundary."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from io import StringIO
import os
import shlex
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[3]
FLOW = "src/RimMandrake/rimflow/"
sys.path.insert(0, str(REPO / "src/RimMandrake/Utils"))
import shared_lists  # noqa: E402
SCRIPT = FLOW + "new_tool.py"
OTHER = FLOW + "new_helper.sh"
CLEAN = FLOW + "new_clean.py"
ROWS = [shared_lists.PIPELINE_DIR + "/tests/rimflow.selftest_new.py.json", shared_lists.PAGES_DIR + "/x.boundary.md.json"]
FLAGGED = FLOW + "new_flagged.py"
WRITER = "rm-detached-bench-writer-1795700000"
REVIEWER = "rm-detached-bench-reviewer-1795700001"
TICKET_SHA = "5e1f0c2a9b8d7e6f5a4b3c2d1e0f9a8b7c6d5e4f"    # commit-shaped: the ticket names a commit, no git reads it


@contextmanager
def history(rows=False):
    """A local origin/main with one new-script run, then an edit-only run and an unpublished addition. rows: the first
    run also adds a row file of each shared list, and pipeline_files names the list folders (as the real list does)."""
    with TemporaryDirectory(dir=REPO) as tmp:
        def git(*args, **kw):
            return subprocess.run(["git", *args], cwd=tmp, check=True, capture_output=True, text=True, **kw).stdout

        def changes(ref, paths, deleted=(), parent=None, content="x"):
            commands = [f"commit {ref}", "committer Fixture <fixture@example.invalid> 1 +0000", "data 0"]
            if parent:
                commands.append(f"from {parent}")
            commands += [f"M 100644 inline {p}\ndata 2\n{content}\n" for p in paths]
            commands += [f"D {p}" for p in deleted]
            git("fast-import", "--quiet", input="\n".join(commands) + "\n\n")
            return git("rev-parse", ref).strip()

        git("init", "-q")
        main = "refs/remotes/origin/main"
        edit = FLOW + "old.py"
        deleted = FLOW + "new_deleted.py"
        base = changes(main, [edit])
        added = [SCRIPT, CLEAN, FLAGGED, deleted, "src/unmatched.py"] + (ROWS if rows else [])
        first = changes(main, added, parent=base)
        second = changes(main, [OTHER], [deleted], parent=first)
        edited = changes(main, [edit], parent=second, content="y")
        unpublished = changes("refs/heads/unpublished", [FLOW + "new_unpublished.py"])
        globs = [FLOW + "*.py", FLOW + "new_*.sh"] + ([d + "/*" for d in (shared_lists.PIPELINE_DIR,
                                                                         shared_lists.PAGES_DIR)] if rows else [])
        shared_lists.write_pipeline_tests(str(tmp), {"pipeline_files": globs})
        yield tmp, first, second, edited, unpublished


def run_file(commits, root):
    import fresh_reader as FR
    import new_machinery_review as NR

    reads = []
    with patch.object(FR, "read_published", side_effect=lambda root, sha, paths: reads.append((sha, paths)) or 0):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            result = NR.main(["file", *commits, "--maker", WRITER], root=root)
    return result, reads


def ticket():
    """A historical ticket already in the ledger when the live reading route arrived."""
    import new_machinery_review as NR

    iid = f"RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_{TICKET_SHA[:10].upper()}_BLIND"
    return iid, {"state": "proposed", "effect": f"cmd:python3 {NR.TOOL} holds {OTHER} {SCRIPT}", "verdict": "fails",
                 "title": f"{NR.PREFIX}{OTHER} {SCRIPT} (written by {WRITER})", "out": "DIRTY", "depth": 0,
                 "waits_on": []}


def t_a_run_that_adds_a_pipeline_script_reads_it_beside_the_run():
    import brief_new as BN
    import detached_helper as DH
    import fixer_rule as rules

    with history() as (root, first, second, _, _):
        got = run_file([first, second], root)
    assert got == (0, [(first, sorted([SCRIPT, CLEAN, FLAGGED])), (second, [OTHER])]), got
    assert rules.NEW_MACHINERY_RULE in DH.FOOTER
    for kind in BN.KINDS:
        assert rules.NEW_MACHINERY_RULE in BN.skeleton(kind, "TEST_ITEM"), kind


def t_a_list_row_is_data_not_machinery():
    with history(rows=True) as (root, first, second, _, _):
        got = run_file([first, second], root)
    assert got == (0, [(first, sorted([SCRIPT, CLEAN, FLAGGED])), (second, [OTHER])]), got


def t_the_legacy_command_reads_additions_only():
    with history() as (root, _, _, edited, unpublished):
        assert run_file([edited], root) == (0, [])
        assert run_file([unpublished], root) == (2, [])


def t_the_lane_offers_the_review_ticket():
    import item_packet
    import list_dispatch as LD
    import new_machinery_review as NR

    iid, it = ticket()
    cfg = {"enabled": True, "max_live": 2, "opus_cap_usd": 12, "seat": "BENCH",
           "bundle_hold_h": 24, "sonnet_if_check_regex": "new_machinery_review"}
    facts = {"items": {iid: it}, "runs": {}}       # no bundle facts (the store could not be read): a run of its own
    state, now, started = {}, 1_800_000_000.0, []
    rows, launches = LD.decide(cfg, state, facts, now)
    assert launches == [iid] and rows[0]["decision"] == "launch", rows
    assert not rows[0].get("bundle"), rows

    def launch(item, model, cap, brief, seat, mod, **kw):
        started.append((item, model, brief, kw.get("env")))
        return 0, "", REVIEWER

    page = "design/specs/example/boundary.md"
    tests = FLOW + "selftest_new_tool.py"
    assert NR.boundaries([NR.TOOL])[NR.TOOL] == [
        ("design/specs/2026-11-28-new-machinery-review/boundary.md", FLOW + "selftest_new_machinery_review.py")]
    nested = FLOW + "left_open_continue.py"
    assert ("design/specs/2026-12-01-slender-pipeline/warm-runs/boundary.md",
            FLOW + "selftest_left_open_continue.py") in NR.boundaries([nested])[nested], NR.boundaries([nested])
    with patch.object(NR, "boundaries", side_effect=lambda paths: {p: [(page, tests)] for p in paths}):
        LD.execute(cfg, state, rows, launches, facts, now, {"launch": launch})
    assert len(started) == 1 and rows[0]["unit"] == REVIEWER, rows
    item, model, brief, env = started[0]
    assert item == iid and model == "opus", started
    assert all(word in brief for word in (FLOW + "roles/code_review.md", WRITER, SCRIPT, OTHER, page, tests)), brief
    assert f"new_machinery_review.py independent {WRITER}" in brief, brief
    assert "Do not read the diff" in brief and "ITEM PACKET" not in brief, brief
    assert item_packet.role_of(brief, env), "the actual launch would receive item history"


def t_the_reviews_of_a_day_fold_into_one_bundle():
    """promise the-reviews-of-a-day-fold-into-one-bundle: each blind review ticket has the home pipeline:read-machinery
    (work_bundle.system_of), so the lane starts the ready reviews as one bundle, held like the reader bundles; the
    bundle brief carries each review's whole blind brief (role, independence check, files, pages, tests, no diff).
    Measured 2026-11-28: 9 of the lane's 49 runs in 24 h were lone machinery reviews."""
    import list_dispatch as LD
    import list_home as LH
    import work_bundle as WB

    iid, it = ticket()
    items = {"%s_%d" % (iid, n): dict(it) for n in range(5)}
    assert WB.system_of(it, lambda x: {}, items) == LH.READ_MACHINERY, WB.system_of(it, lambda x: {}, items)
    cfg = {"enabled": True, "max_live": 2, "opus_cap_usd": 12, "seat": "BENCH",
           "bundle_hold_h": 4, "bundle_full_n": 5, "sonnet_if_check_regex": "new_machinery_review"}
    facts = {"items": items, "runs": {}, "systems": {i: LH.READ_MACHINERY for i in items}}
    rows, launches = LD.decide(cfg, {}, facts, 1_800_000_000.0)
    leads = [r for r in rows if r.get("bundle") and r["item"] in launches]
    assert len(launches) == 1 and len(leads) == 1, (launches, rows)
    assert sorted(leads[0]["bundle"]["members"]) == sorted(items), leads[0]["bundle"]
    one = {k: items[k] for k in list(items)[:1]}
    lone = dict(facts, items=one, systems={i: LH.READ_MACHINERY for i in one})
    rows1, launches1 = LD.decide(dict(cfg, max_live=0), {}, lone, 1_800_000_000.0)
    assert launches1 == [] and rows1[0]["decision"] in ("bundle_hold", "slots_full"), rows1   # every slot busy: it waits
    rows1, launches1 = LD.decide(cfg, {}, lone, 1_800_000_000.0)
    assert launches1 == list(one), rows1     # a free slot: the hold yields to idle room (the-hold-yields-to-idle-room)
    page = "design/specs/example/boundary.md"
    tests = FLOW + "selftest_new_tool.py"
    rec = {"id": "WB-pipeline-read-machinery-1", "system": LH.READ_MACHINERY, "state_file": "s.json",
           "lead": sorted(items)[0], "members": sorted(items), "why": "fixture"}
    with patch.object(__import__("new_machinery_review"), "boundaries",
                      side_effect=lambda paths: {p: [(page, tests)] for p in paths}):
        brief = WB.brief(rec, items, {i: None for i in items}, root=REPO)
    assert brief.count(f"new_machinery_review.py independent {WRITER}") == 5, brief
    assert all(w in brief for w in (FLOW + "roles/code_review.md", SCRIPT, OTHER, page, tests, "Do not read the diff",
                                    "blind reviews of new machinery (5)")), brief
    assert "ITEM PACKET" not in brief, brief


def t_the_ticket_check_holds_on_a_review_record():
    import fresh_reader as FR
    import new_machinery_review as NR

    _, it = ticket()
    words = shlex.split(it["effect"].removeprefix("cmd:"))
    assert words == ["python3", FLOW + "new_machinery_review.py", "holds", OTHER, SCRIPT], words

    with history() as (root, first, _, _, _):
        root = Path(root)
        git = lambda *args: FR.beside.git(root, *args)
        store = root / "read-records"
        git("checkout", "--detach", "origin/main")
        FR.beside.write_record(store / first / "decision.json", {
            "commit": first, "decisions": {SCRIPT: {"decision": "PASS"}},
        })
        with patch.object(FR.beside, "record_store", return_value=store), redirect_stdout(StringIO()):
            assert NR.main(["holds", SCRIPT], root=root) == 0
            (root / SCRIPT).write_text("changed\n", encoding="utf-8")
            git("add", SCRIPT)
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "-c", "commit.gpgSign=false", "commit", "-qm", "change the reviewed script")
            tip = git("rev-parse", "HEAD")
            git("update-ref", "refs/remotes/origin/main", tip)
            assert NR.main(["holds", SCRIPT], root=root) != 0
            FR.beside.write_record(store / tip / "decision.json", {
                "commit": tip, "decisions": {SCRIPT: {"decision": "PASS"}},
            })
            assert NR.main(["holds", SCRIPT], root=root) == 0

    holds = FR.holds
    records = {OTHER: "READ-CLEAN", SCRIPT: "DIRTY"}
    flagged = set()

    def review_status(argv):
        p = argv[-1]
        value = records[p]
        return subprocess.CompletedProcess(argv, int(value != "READ-CLEAN"), f"{value} {p}" if value else "")

    # the fixture's paths never existed in this repo, so no sealed read covers them: current_completed reads False.
    # Asked of the real repo, each `git log -1 origin/main -- <path>` walked the whole history to say so (8 calls,
    # 83 s of an 84 s run; item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED)
    with patch.object(FR, "holds", side_effect=lambda sha, paths: holds(
            sha, paths, runner=review_status, flagged=lambda p: "older" if p in flagged else None)), \
            patch.object(FR, "current_completed", return_value=False):
        with redirect_stdout(StringIO()):
            assert NR.main(words[2:]) == 1
            records[SCRIPT] = ""
            assert NR.main(words[2:]) == 2
            records[SCRIPT] = "DIRTY"
            flagged.add(SCRIPT)
            assert NR.main(words[2:]) == 0
            flagged.clear()
            records[SCRIPT] = "READ-CLEAN"
            assert NR.main(words[2:]) == 0


def t_the_ticket_fixture_starts_no_git():
    """The ticket fixture needs only a commit-shaped name: the fixture repo was gone before any test read the ticket.
    Measured 2026-12-16: each of the four ticket() calls built a fixture history of 11 git subprocesses."""
    calls = []
    real = subprocess.run
    with patch.object(subprocess, "run", side_effect=lambda *a, **k: calls.append(a) or real(*a, **k)):
        iid, it = ticket()
    assert calls == [], calls
    assert iid == f"RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_{TICKET_SHA[:10].upper()}_BLIND", iid
    assert it["title"].endswith(f"(written by {WRITER})"), it


def t_the_writing_run_is_never_the_reviewer():
    import new_machinery_review as NR

    _, it = ticket()
    _, maker = NR.parse_title(it["title"])
    with redirect_stdout(StringIO()):
        assert NR.main(["independent", maker], env={"RM_ROLE_UNIT": WRITER}) == 2
        assert NR.main(["independent", maker], env={"RM_DETACHED_UNIT": WRITER}) == 2
        assert NR.main(["independent", maker], env={}) == 2
        assert NR.main(["independent", maker], env={"RM_ROLE_UNIT": REVIEWER}) == 0


def main():
    tests = [t_a_run_that_adds_a_pipeline_script_reads_it_beside_the_run, t_a_list_row_is_data_not_machinery,
             t_the_legacy_command_reads_additions_only,
             t_the_lane_offers_the_review_ticket, t_the_reviews_of_a_day_fold_into_one_bundle,
             t_the_ticket_check_holds_on_a_review_record,
             t_the_ticket_fixture_starts_no_git, t_the_writing_run_is_never_the_reviewer]
    failed = 0
    with TemporaryDirectory() as state, patch.dict(os.environ, {
        "RM_UNDER_SELFTEST": "1", "RM_LIST_DISPATCH_DIR": state, "RM_WORK_BUNDLE_DIR": state,
    }):
        for test in tests:
            try:
                test()
                print("PASS", test.__name__)
            except Exception as e:
                failed += 1
                print("FAIL", test.__name__, f"{type(e).__name__}: {e}")
    print(f"FAILED {failed} of {len(tests)}" if failed else f"ALL PASS ({len(tests)})")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
