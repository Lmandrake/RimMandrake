#!/usr/bin/env python3
"""Run the publish door against disposable local Git histories, with no push."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import publish as P
import shared_lists
import treecheck_slots

LIST_DISPATCH = "src/RimMandrake/rimflow/list_dispatch.json"
BOUNDARY_PAGES = shared_lists.PAGES_DIR + "/" + shared_lists.row_name("design/specs/a/boundary.md")   # one row


def git(repo, *args):
    return subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-C", str(repo), *args],
        check=True, text=True, capture_output=True, timeout=30,
    ).stdout.strip()


def write(repo, path, contents):
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(contents, encoding="utf-8")


def snapshot(repo, message, *parents):
    git(repo, "add", "--all")
    parent_args = [arg for parent in parents for arg in ("-p", parent)]
    return git(repo, "commit-tree", git(repo, "write-tree"), *parent_args, "-m", message)


def histories(root, path, *, whole_tree=True, conflict=True):
    origin, work, log = root / "origin", root / "work", root / "checks.log"
    git(root, "init", "-q", "-b", "main", str(origin))
    write(origin, path, "base\n")
    checks = []
    if whole_tree:
        checks.append(("tree", P.TREE_CHECKS, "checks"))
    checks.append(("pipeline", P.PIPELINE_TESTS, "tests"))
    for name, config, key in checks:
        test = name + "_probe.py"
        source = (
            "from pathlib import Path\n"
            f"with Path({str(log)!r}).open('a', encoding='utf-8') as log:\n"
            f"    log.write({(name + ' ')!r} + str(Path('upstream.txt').is_file()) + '\\n')\n"
        )
        write(origin, test, source)
        cfg = {"timeout_s": 20, key: [{"test": test, "inputs": [path], "any_change": True}]}
        if name == "pipeline":
            shared_lists.write_pipeline_tests(str(origin), cfg)
        else:
            write(origin, config, json.dumps(cfg))
    base = snapshot(origin, "base")
    git(origin, "update-ref", "HEAD", base)
    git(root, "clone", "-q", str(origin), str(work))
    write(work, path, "local edit\n")
    local = snapshot(work, "local change", base)
    write(origin, path if conflict else "upstream.txt", "upstream edit\n")
    upstream = snapshot(origin, "upstream change", base)
    git(origin, "update-ref", "HEAD", upstream)
    assert git(work, "rev-parse", "origin/main") == base, "fixture must start with stale origin/main"
    return work, log, base, local, upstream


def t_a_conflict_is_refused_before_checks(root, path, *, whole_tree=True, named=False, merge=False):
    work, log, base, local, upstream = histories(root, path, whole_tree=whole_tree, conflict=not merge)
    if merge:
        side = git(work, "commit-tree", base + "^{tree}", "-p", base, "-m", "side")
        local = snapshot(work, "local merge", local, side)

    def install_local(top, paths, message):
        # The fixture already has the object and index that committing the named edit would create.
        assert top == str(work) and paths == [path] and message.splitlines()[0] == "local change"
        git(work, "update-ref", "HEAD", local, base)
        return local

    if not named:
        git(work, "update-ref", "HEAD", local, base)
    write(work, "unrelated.txt", "staged peer edit\n")
    git(work, "add", "unrelated.txt")
    before_index = git(work, "write-tree")
    output = io.StringIO()
    with (
        contextlib.redirect_stdout(output),
        patch.object(P, "commit", side_effect=install_local) as commit,
        patch.object(P, "polish_door_check", wraps=P.polish_door_check) as polish,
        patch.object(P, "full_head_tree", wraps=P.full_head_tree) as checkout,
        patch.object(treecheck_slots.Gate, "take", autospec=True, side_effect=treecheck_slots.Gate.take) as slot,
        patch.object(P, "before_push", side_effect=AssertionError("conflict reached push")) as push,
    ):
        try:
            P.publish(str(work), [path] if named else [], "local change" if named else None)
        except P.Refuse as error:
            reason = str(error)
        else:
            raise AssertionError("the conflicting publish passed")
    expected = ("local commit " + local[:12] + " is a merge" if merge
                else "stopped on a conflict in: " + path)
    assert expected in reason, reason
    assert not log.exists(), f"{path}: checks ran before refusal: {log.read_text()}"
    polish.assert_not_called()
    checkout.assert_not_called()
    slot.assert_not_called()
    push.assert_not_called()
    assert commit.call_count == int(named), commit.call_args_list
    assert git(work, "rev-parse", "origin/main") == upstream, "publish did not fetch the current origin"
    assert git(work, "rev-parse", "HEAD") == local, "conflict lost the local commit"
    assert git(work, "write-tree") == before_index, "conflict changed the index"
    assert (work / path).read_text() == "local edit\n", "conflict changed the working file"
    assert (work / "unrelated.txt").read_text() == "staged peer edit\n", "conflict changed a peer file"


def t_a_clean_replay_still_runs_checks(root):
    work, log, base, local, upstream = histories(root, BOUNDARY_PAGES, conflict=False)
    git(work, "update-ref", "HEAD", local, base)
    output = io.StringIO()

    def ready_to_land(top, *, push_fence):
        assert callable(push_fence), "clean replay lost the push fence"
        assert git(top, "rev-parse", "HEAD") == local, "preflight moved HEAD"
        assert log.read_text().splitlines() == ["tree True", "pipeline True"], output.getvalue()
        return local

    with contextlib.redirect_stdout(output), patch.object(P, "land", side_effect=ready_to_land) as land:
        assert P.publish(str(work), [], None) == local
    assert land.call_count == 1 and land.call_args.args == (str(work),)
    assert "replayed onto origin/main " + upstream[:12] in output.getvalue(), output.getvalue()


def t_a_commit_that_did_not_land_is_refused(root, *, lands, already_upstream=False):
    """2026-12-02: a fresh reader switched this clone's branch while ./publish waited for checks; land() pushed nothing
    of ours and publish printed PUBLISHED with origin's sha. The landed range must hold this run's commit."""
    work, log, base, local, upstream = histories(root, "design/rules.md", whole_tree=False, conflict=False)

    def install_local(top, paths, message):
        git(work, "update-ref", "HEAD", local, base)
        return local

    def landed(top, **_):
        if already_upstream:         # another run landed the same bytes; the replay drops ours as already upstream
            write(work, "design/rules.md", "local edit\n")
            git(work, "add", "design/rules.md")
            return git(work, "commit-tree", git(work, "write-tree"), "-p", upstream, "-m", "someone else's same edit")
        if not lands:
            return upstream          # HEAD was switched to origin's tip: nothing of this run went up
        msg = git(work, "log", "-1", "--format=%B", local)
        return git(work, "commit-tree", local + "^{tree}", "-p", upstream, "-m", msg)   # the replay of our commit

    output = io.StringIO()
    with contextlib.redirect_stdout(output), patch.object(P, "commit", side_effect=install_local), \
            patch.object(P, "land", side_effect=landed):
        try:
            sha = P.publish(str(work), ["design/rules.md"], "local change")
        except P.Refuse as error:
            reason = str(error)
            sha = None
        else:
            reason = ""
    if lands:
        assert sha and not reason and "PUBLISHED " + sha in output.getvalue(), (reason, output.getvalue())
    else:
        assert sha is None and "is not in what landed" in reason and local[:12] in reason, (reason, output.getvalue())
        assert "PUBLISHED" not in output.getvalue(), output.getvalue()


def t_head_moved_during_checks_refuses_before_land(root):
    """If another writer moves HEAD during door_checks, publish refuses before land() can push the unchecked HEAD."""
    work, log, base, local, upstream = histories(root, "design/rules.md", whole_tree=False, conflict=False)
    git(work, "update-ref", "HEAD", local, base)
    write(work, "unchecked.txt", "peer unchecked commit\n")
    rogue = snapshot(work, "rogue commit", base)
    git(work, "reset", "-q", "--hard", local)

    real_door = P.door_checks

    def switch_during_checks(*args, **kwargs):
        real_door(*args, **kwargs)
        git(work, "update-ref", "HEAD", rogue)

    output = io.StringIO()
    with contextlib.redirect_stdout(output), patch.object(P, "door_checks", side_effect=switch_during_checks), \
            patch.object(P, "land", side_effect=AssertionError("unchecked HEAD reached land()")) as land:
        try:
            P.publish(str(work), [], None)
        except P.Refuse as error:
            reason = str(error)
        else:
            raise AssertionError("moved HEAD was not refused before land()")
    land.assert_not_called()
    assert "HEAD moved" in reason and local[:12] in reason and rogue[:12] in reason, reason
    assert "PUBLISHED" not in output.getvalue(), output.getvalue()


def t_already_upstream_with_later_edit_is_not_falsely_refused(root):
    """When our commit is already on origin under another message and a later origin commit edits the same file (or
    appends to a merge=union shard), replay() drops ours as already upstream and _carrier must not refuse. The line
    names the twin that carried ours, not the later edit (RIMMANDRAKE_PRINT_PUBLISHED_SHA_OF_RUN_NOT_LATER_TIP)."""
    work, _log, base, _local, _upstream = histories(root, "design/rules.md", whole_tree=False, conflict=False)
    origin = root / "origin"
    write(origin, ".gitattributes", "shard.jsonl merge=union\n")
    write(origin, "shard.jsonl", "line0\n")
    write(origin, "design/rules.md", "line1\nline2\nline3\n")
    b0 = snapshot(origin, "b0")
    git(origin, "update-ref", "HEAD", b0)
    git(work, "fetch", "-q", "origin")
    git(work, "reset", "-q", "--hard", b0)

    # Case 1: union shard where origin already holds our line plus a newer line.
    write(origin, "shard.jsonl", "line0\nours\npeer\n")
    u1 = snapshot(origin, "landed via ledger door", b0)
    git(origin, "update-ref", "HEAD", u1)
    output = io.StringIO()
    write(work, "shard.jsonl", "line0\nours\n")
    with contextlib.redirect_stdout(output):
        sha1 = P.publish(str(work), ["shard.jsonl"], "append ours")
    assert sha1 == u1 and "PUBLISHED " + u1 in output.getvalue(), output.getvalue()

    # Case 2: landed_twin on an ordinary file followed by a later upstream edit to another part of that file.
    git(work, "reset", "-q", "--hard", u1)
    write(origin, "design/rules.md", "line1-ours\nline2\nline3\n")
    twin = snapshot(origin, "same edit, other session trailer", u1)
    write(origin, "design/rules.md", "line1-ours\nline2\nline3-later\n")
    u2 = snapshot(origin, "later edit to rules.md", twin)
    git(origin, "update-ref", "HEAD", u2)
    write(work, "design/rules.md", "line1-ours\nline2\nline3\n")
    output2 = io.StringIO()
    with contextlib.redirect_stdout(output2):
        sha2 = P.publish(str(work), ["design/rules.md"], "our edit to line1")
    assert sha2 == twin and "PUBLISHED " + twin in output2.getvalue(), (twin, u2, output2.getvalue())


def main():
    failures = []
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="publish-conflict-first-") as tmp:
        root = Path(tmp)
        env = {
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
            "PUBLISH_RM_ROOT": tmp, P.KEPT_ROOT_ENV: str(root / "kept"),
            "SELFTEST_OWN_DIRS_REG": str(root / "owners"),
            **dict.fromkeys(P.SKIP_VARS, ""),
        }
        for name, run in (
            ("list-dispatch", lambda case: t_a_conflict_is_refused_before_checks(case, LIST_DISPATCH, named=True)),
            ("boundary-pages", lambda case: t_a_conflict_is_refused_before_checks(
                case, BOUNDARY_PAGES, whole_tree=False)),
            ("text", lambda case: t_a_conflict_is_refused_before_checks(case, "design/rules.md")),
            ("merge", lambda case: t_a_conflict_is_refused_before_checks(case, "design/rules.md", merge=True)),
            ("clean", t_a_clean_replay_still_runs_checks),
            ("lost", lambda case: t_a_commit_that_did_not_land_is_refused(case, lands=False)),
            ("landed", lambda case: t_a_commit_that_did_not_land_is_refused(case, lands=True)),
            ("already-upstream", lambda case: t_a_commit_that_did_not_land_is_refused(case, lands=True,
                                                                                     already_upstream=True)),
            ("head-moved", t_head_moved_during_checks_refuses_before_land),
            ("already-upstream-later-edit", t_already_upstream_with_later_edit_is_not_falsely_refused),
        ):
            case = root / name
            case.mkdir()
            with patch.dict(os.environ, env), patch.object(P, "RM_ROOT", tmp):
                try:
                    run(case)
                except AssertionError as error:
                    failures.append(f"FAIL {name}: {error}")
    if failures:
        raise SystemExit("\n".join(failures))
    print("PASS: publish refuses conflicts before checks and still checks a clean replay")


if __name__ == "__main__":
    main()
