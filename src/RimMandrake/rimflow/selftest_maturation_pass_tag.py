#!/usr/bin/env python3
"""Selftest for the pass tag of maturation.py (page design/specs/2026-11-20-maturation-pass-tag/boundary.md; item
RIMMANDRAKE_TAG_EACH_PASSED_MOD_VERSION_PIPELINE_DOES_IT). Each test builds a fixture clone with a bare origin and a
small `publish` of its own, moves a fixture mod his_walk -> passed through `advance` (its evaluation and refusal
store stubbed: what is under test is what happens after the move is allowed) or calls `tag_pass`, and MEASURES the
tag on origin with `git ls-remote`. Every test prints what it read. Red on the base 0fe80361702d (no tag code)."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import maturation as M  # noqa: E402

MOD, VER = "TagMod", "0.1.0"
TAG = "mod/%s/v%s" % (MOD, VER)
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
           "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}
PUBLISH = """#!/bin/sh
# fixture publish: commit the named paths, push them to origin main, print PUBLISHED <sha>
set -e
[ -f FAIL_PUBLISH ] && { echo "fixture publish: refused on purpose" >&2; exit 1; }
msg=""
if [ "$1" = "-m" ]; then msg="$2"; shift 2; fi
git add -- "$@"
git commit -q -m "$msg" -- "$@"
git push -q origin HEAD:main
echo "PUBLISHED $(git rev-parse HEAD)"
"""
REJECT_TAGS = """#!/bin/sh
while read old new ref; do case "$ref" in refs/tags/*) echo "fixture origin: tags refused" >&2; exit 1;; esac; done
exit 0
"""
FAILS = []
GIT_STARTS = [0]      # git processes this selftest started, for t_fixture_is_copied_from_one_template


def check(ok, what, got=None):
    print("%s %s%s" % ("PASS" if ok else "FAIL", what, "" if got is None else "  [read: %s]" % (got,)))
    if not ok:
        FAILS.append(what)


def git(cwd, *a, check_=True):
    GIT_STARTS[0] += 1
    r = subprocess.run(["git", "-C", cwd] + list(a), capture_output=True, text=True, timeout=60)
    if check_ and r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr.strip()))
    return r.stdout.strip()


def remote_tag(work):
    """-> the commit the tag peels to on origin, or None. Measured with ls-remote, never the clone's own refs."""
    out = git(work, "ls-remote", "origin", "refs/tags/%s^{}" % TAG)
    return out.split()[0] if out else None


def fixture(tmp, name):
    """A fixture clone and its bare origin. The first call in `tmp` builds a template; each call copies it and points
    the copy at its own origin (one git start, not seven)."""
    tpl, tpl_bare = os.path.join(tmp, "_template"), os.path.join(tmp, "_template.git")
    if not os.path.isdir(tpl):
        _build_fixture(tpl, tpl_bare)
    bare, work = os.path.join(tmp, name + ".git"), os.path.join(tmp, name)
    shutil.copytree(tpl_bare, bare, symlinks=True)
    shutil.copytree(tpl, work, symlinks=True)
    git(work, "remote", "set-url", "origin", bare)
    return work, bare


def _build_fixture(work, bare):
    tmp = os.path.dirname(work)
    git(tmp, "init", "-q", "--bare", "-b", "main", bare)
    git(tmp, "init", "-q", "-b", "main", work)
    git(work, "remote", "add", "origin", bare)
    with open(os.path.join(work, "publish"), "w") as f:
        f.write(PUBLISH)
    os.chmod(os.path.join(work, "publish"), 0o755)
    vd = os.path.join(work, "design", "concepts", MOD, "version")
    os.makedirs(vd)
    with open(os.path.join(vd, "stage_record.json"), "w") as f:
        json.dump({"mod": MOD, "version": VER, "stage": "his_walk", "moves": [], "cycles": {"visit": 0, "total": 0}},
                  f, indent=1)
    with open(os.path.join(work, "design", "concepts", MOD, "journal.md"), "w") as f:
        f.write("# TagMod journal\n\n- **Stage now:** his walk.\n- **Waiting on:** his walk.\n")
    with open(os.path.join(work, ".gitignore"), "w") as f:   # as the repo's .gitignore does (its line 357)
        f.write("design/concepts/*/.stage_move.lock\n")
    git(work, "add", "publish", ".gitignore", "design")
    git(work, "commit", "-q", "-m", "fixture base")
    git(work, "push", "-q", "origin", "main")


@contextlib.contextmanager
def stubbed():
    """The move is allowed: evaluate passes, the refusal store takes it, the pass record is a small fixed one."""
    saved = (M.evaluate, M.tag_new_since, M.RC.submit, M.pass_record, M.ledger_stage_move)

    def evaluate(root, mod, to, **kw):
        rec = M.load(root, mod)
        return {"ok": True, "from": rec["stage"], "to": to,
                "revision": (rec["stage"], rec.get("version"), len(rec.get("moves") or [])),
                "walk_identity": {"visit_record": "version/in_game/visit_1/exit.json", "mod_hash": "h"},
                "verdict": {"ok": True, "sha": "fixture", "passed": [{"clause": "owner_said"}], "refusals": [],
                            "item": "%s@%s" % (mod, VER), "family": "fixture"}}
    M.evaluate = evaluate
    M.tag_new_since = lambda v: 0
    M.RC.submit = lambda v, now=None: {"ok": True, "counted": False, "errors": []}
    M.pass_record = lambda root, mod, rec, owner, sha, t, wid: ("%s/%s.json" % (M.PASS_RECORD_DIR, rec["version"]),
                                                                {"mod": mod, "version": rec["version"]})
    M.ledger_stage_move = lambda *a, **k: None
    try:
        yield
    finally:
        M.evaluate, M.tag_new_since, M.RC.submit, M.pass_record, M.ledger_stage_move = saved


def do_pass(work):
    with stubbed():
        return M.advance(work, MOD, "passed", by="CONDUCTOR", why="his walk passed it", owner="OWNER:1")


def pass_file(work):
    return os.path.join(work, "design", "concepts", MOD, M.PASS_RECORD_DIR, VER + ".json")


def t_pass_lands_and_tags(tmp):
    work, _ = fixture(tmp, "lands")
    r = do_pass(work)
    head = git(work, "rev-parse", "origin/main")
    added = git(work, "log", "--diff-filter=A", "--format=%H", "origin/main", "--",
                os.path.relpath(pass_file(work), work))
    on_origin = remote_tag(work)
    tag = r.get("tag") or {}
    check(r.get("ok") and M.load(work, MOD)["stage"] == "passed", "the move to passed is made", r.get("ok"))
    check(added == head, "the PUBLISHED commit is the one that adds the pass record", (added[:10], head[:10]))
    check(on_origin == head and tag.get("name") == TAG and tag.get("commit") == head and tag.get("pushed") is True,
          "origin's tag %s peels to the pass commit and res['tag'] says so" % TAG,
          (on_origin and on_origin[:10], tag))
    kind = git(work, "cat-file", "-t", "refs/tags/" + TAG)
    check(kind == "tag", "the tag is annotated (a tag object, not a bare ref)", kind)
    check(not r.get("untagged"), "no untagged outcome on a clean pass", r.get("untagged"))
    clean = git(work, "status", "--porcelain", "--", "design")
    check(clean == "", "the pass's own files are all committed", clean or "clean")


def t_untagged_pass_is_loud(tmp):
    # planted fault 1: origin refuses every tag push
    work, bare = fixture(tmp, "loud_push")
    hook = os.path.join(bare, "hooks", "pre-receive")
    with open(hook, "w") as f:
        f.write(REJECT_TAGS)
    os.chmod(hook, 0o755)
    r = do_pass(work)
    u = r.get("untagged") or {}
    check(r.get("ok") and M.load(work, MOD)["stage"] == "passed" and os.path.isfile(pass_file(work)),
          "a push that fails leaves the move made and the pass record written once", M.load(work, MOD)["stage"])
    check(u.get("name") == TAG and u.get("step") == "push" and "tag-pass %s" % MOD in (u.get("retry") or "")
          and not r.get("tag") and remote_tag(work) is None,
          "the failed push is res['untagged'] with name, step push and the retry command; no res['tag']", u)
    # planted fault 2: the landing itself fails
    work2, _ = fixture(tmp, "loud_land")
    open(os.path.join(work2, "FAIL_PUBLISH"), "w").close()
    r2 = do_pass(work2)
    u2 = r2.get("untagged") or {}
    check(u2.get("step") == "land" and "refused on purpose" in (u2.get("why") or "") and not r2.get("tag"),
          "a landing that fails is res['untagged'] step land, its cause quoted", u2)
    # the CLI: PASSED BUT NOT TAGGED, exit 5
    out = io.StringIO()
    with stubbed(), contextlib.redirect_stdout(out):
        work3, _ = fixture(tmp, "loud_cli")
        open(os.path.join(work3, "FAIL_PUBLISH"), "w").close()
        rc = M.main(["--root", work3, "advance", MOD, "--to", "passed", "--by", "CONDUCTOR", "--why", "x",
                     "--owner-said", "Fixture owner: this version passes."])
    said = out.getvalue()
    check(rc == 5 and "PASSED BUT NOT TAGGED" in said and TAG in said,
          "the CLI prints PASSED BUT NOT TAGGED with the tag name and exits 5", (rc, said.strip().splitlines()[-1:]))


def t_tag_taken_refuses_before_write(tmp):
    work, _ = fixture(tmp, "taken")
    git(work, "tag", "-a", "-m", "someone else", TAG)
    r = do_pass(work)
    check(not r.get("ok") and r.get("tag_taken") and M.load(work, MOD)["stage"] == "his_walk"
          and not os.path.exists(pass_file(work)),
          "a taken tag name refuses the pass before any file is written", (r.get("ok"), r.get("tag_taken")))


def t_retry_tags_the_recorded_commit(tmp):
    work, bare = fixture(tmp, "retry")
    hook = os.path.join(bare, "hooks", "pre-receive")
    with open(hook, "w") as f:
        f.write(REJECT_TAGS)
    os.chmod(hook, 0o755)
    r = do_pass(work)
    pass_commit = git(work, "log", "--diff-filter=A", "--format=%H", "origin/main", "--",
                      os.path.relpath(pass_file(work), work))
    os.remove(hook)
    git(work, "tag", "-d", TAG)          # a clone that never had the tag (another seat's): the retry makes it
    with open(os.path.join(work, "later.txt"), "w") as f:      # main moves on after the pass
        f.write("later\n")
    git(work, "add", "later.txt")
    git(work, "commit", "-q", "-m", "later work")
    git(work, "push", "-q", "origin", "main")
    t1 = M.tag_pass(work, MOD, VER)
    on_origin = remote_tag(work)
    check((r.get("untagged") or {}).get("step") == "push" and (t1.get("tag") or {}).get("commit") == pass_commit
          and on_origin == pass_commit,
          "the retry tags the commit that added the pass record, not HEAD, and origin shows it",
          (on_origin and on_origin[:10], pass_commit[:10], git(work, "rev-parse", "HEAD")[:10]))
    t2 = M.tag_pass(work, MOD, VER)
    check(t2.get("already") and (t2.get("tag") or {}).get("commit") == pass_commit and not t2.get("untagged"),
          "a second run makes nothing new (already)", t2)
    t3 = M.tag_pass(work, MOD, "9.9.9")
    check((t3.get("untagged") or {}).get("step") == "land",
          "a version no commit on origin/main recorded is untagged, step land", t3.get("untagged"))


def t_no_commit_outside_its_own_root(tmp):
    work, _ = fixture(tmp, "outside")
    inner = os.path.join(work, "inner")
    shutil.copytree(os.path.join(work, "design"), os.path.join(inner, "design"))
    shutil.copy2(os.path.join(work, "publish"), os.path.join(inner, "publish"))   # a copied tree, publish and all
    before = (git(work, "rev-parse", "HEAD"), git(work, "tag", "-l"))
    r = do_pass(inner)
    after = (git(work, "rev-parse", "HEAD"), git(work, "tag", "-l"))
    plain = os.path.join(tmp, "plain")
    shutil.copytree(os.path.join(work, "design"), os.path.join(plain, "design"))
    r2 = do_pass(plain)
    check((r.get("untagged") or {}).get("step") == "land" and before == after and remote_tag(work) is None,
          "a root inside another clone commits, tags and pushes nothing there", (r.get("untagged"), after[1]))
    check((r2.get("untagged") or {}).get("step") == "land" and r2.get("ok"),
          "a plain folder (no git) is untagged, step land", r2.get("untagged"))


def t_owner_pass_from_every_stage(tmp):
    words = "The fixture version passes."
    for stage in M.WORDS[:-1]:
        work, _ = fixture(tmp, "owner_" + stage)
        rec = M.load(work, MOD)
        rec["stage"] = stage
        M.write_text(work, MOD, M.RECORD, M.dump(rec))
        M.write_text(work, MOD, "version/locked_bars.json", json.dumps({"ids": ["fixture_bar"]}))
        M.write_text(work, MOD, "version/test_table.json", json.dumps({
            "version": VER, "bars": [{"id": "fixture_bar", "decides": ["check_live"]}],
            "tests": {"check_live": {"kind": "live", "stage": 6}}}))
        args = ["python3", os.path.join(HERE, "maturation.py"), "--root", work, "owner-pass", MOD]
        if stage == "offline_build":
            ledger = os.path.join(work, "infrastructure/state/ledger/events")
            os.makedirs(ledger)
            with open(os.path.join(ledger, "OWNER.jsonl"), "w") as f:
                f.write(json.dumps({"seat": "OWNER", "event": "note", "tsn": 1, "ownerSaid": words}) + "\n")
            args += ["--owner-event", "OWNER:1"]
        else:
            args += ["--owner-said", words]
        result = subprocess.run(args, capture_output=True, text=True)
        added = git(work, "log", "--diff-filter=A", "--format=%H", "origin/main", "--",
                    os.path.relpath(pass_file(work), work))
        on_origin = remote_tag(work)
        check(result.returncode == 0 and M.load(work, MOD)["stage"] == "passed"
              and bool(added) and on_origin == added and on_origin == git(work, "rev-parse", "origin/main"),
              "owner_pass_from_every_stage: " + stage, (result.stdout + result.stderr).strip()[-500:])
        if result.returncode == 0:
            with open(pass_file(work)) as f:
                data = json.load(f)
            check(data["owner_said"]["words"] == words and "check_live" in data["unchecked"]["checks"]
                  and "fixture_bar" in data["unchecked"]["bars_without_certificate"],
                  "pass note names the check and bar with missing evidence: " + stage, data["unchecked"])


def t_owner_pass_week_replay(tmp):
    # The 3 walk_build, 3 order, 2 owner_said and 1 exit_met rows in the Fable audit's advance family.
    cases = [
        ("11-25T03:03:18Z", "Pyrelands", "0.1.0", "his_walk", "owner_said"),
        ("11-25T03:04:57Z", "Pyrelands", "0.1.0", "his_walk", "walk_build"),
        ("11-25T03:05:41Z", "Pyrelands", "0.1.0", "his_walk", "walk_build"),
        ("11-25T19:07:34Z", "FlowWorks", "0.1.0", "in_game", "exit_met"),
        ("11-26T04:20:35Z", "FlowWorks", "0.1.0", "offline_build", "order"),
        ("11-26T17:34:41Z", "ExplosiveKnockback", "0.2.0", "his_walk", "owner_said"),
        ("11-30T02:02:00Z", "Pyrelands", "0.2.0", "pre_human", "order"),
        ("11-30T02:03:14Z", "Pyrelands", "0.2.0", "his_walk", "walk_build"),
        ("12-02T00:08:35Z", "GimmeSomeSlack", "0.3.0", "offline_build", "order"),
    ]
    for number, (when, mod, version, stage, clause) in enumerate(cases):
        work, _ = fixture(tmp, "replay_%s" % number)
        os.rename(M.mod_dir(work, MOD), M.mod_dir(work, mod))
        rec = M.load(work, mod)
        rec.update(mod=mod, stage=stage, version=version)
        M.write_text(work, mod, M.RECORD, M.dump(rec))
        # Keep the refusal's version and stage. The authority is a fixture quote, not a new historical event.
        r = M.record_owner_pass(work, mod, words="Fixture owner: this version passes.")
        check(r.get("ok") and (r.get("tag") or {}).get("pushed") and M.load(work, mod)["stage"] == "passed",
              "owner_pass_week_replay: %s %s %s %s" % (when, mod, version, clause), r.get("untagged"))


def t_pass_note_distinguishes_the_walked_build(tmp):
    work, _ = fixture(tmp, "walk_identity")
    check_dot_py = "src/RimMandrake/%s/validation.py" % MOD
    os.makedirs(os.path.join(work, os.path.dirname(check_dot_py)))
    with open(os.path.join(work, check_dot_py), "w") as f:
        f.write("def current():\n    return True\n\ndef earlier():\n    return True\n")
    tests = {t: {"kind": "live_minimal", "stage": 6, "file": check_dot_py, "entry": t,
                 "reads": [check_dot_py]} for t in ("current", "earlier")}
    M.write_text(work, MOD, "version/test_table.json", json.dumps({"version": VER, "tests": tests}))
    git(work, "add", "src", "design")
    git(work, "commit", "-qm", "record checks")
    old = git(work, "rev-parse", "HEAD")
    git(work, "commit", "--allow-empty", "-qm", "new walk source")
    new = git(work, "rev-parse", "HEAD")
    M.write_text(work, MOD, "%s/visit_1/rows.jsonl" % M.INGAME_DIR, "".join(
        json.dumps({"test": t, "mod_sha": sha, "verdict": "PASS", "outcome": "SUCCESS"}) + "\n"
        for t, sha in (("earlier", old), ("current", new))))
    gaps = M.pass_evidence(work, MOD, M.load(work, MOD), {"mod_sha": new})
    check(gaps["checks"] == ["earlier"], "pass_note_distinguishes_the_walked_build", gaps)


def t_owner_pass_detects_an_occupied_remote_tag(tmp):
    work, bare = fixture(tmp, "owner_tag_taken")
    git(bare, "tag", "-a", "-m", "existing tag", TAG, "main")
    old = git(work, "rev-parse", "HEAD")
    r = M.record_owner_pass(work, MOD, words="The fixture version passes.")
    check(not r.get("ok") and (r.get("tag_taken") or TAG in str(r.get("why")))
          and M.load(work, MOD)["stage"] == "his_walk" and git(work, "rev-parse", "HEAD") == old
          and not os.path.exists(pass_file(work)),
          "owner_pass_detects_an_occupied_remote_tag", r)


def t_pass_notes_an_unreadable_remote_tag_check(tmp):
    work, _ = fixture(tmp, "tag_lookup_offline")
    saved = M._g

    def git_probe(root, *args, **kwargs):
        if args[:2] == ("ls-remote", "--tags"):
            raise OSError("fixture could not look")
        return saved(root, *args, **kwargs)

    M._g = git_probe
    try:
        result = M.record_owner_pass(work, MOD, words="The fixture version passes.")
    finally:
        M._g = saved
    with open(pass_file(work)) as f:
        notes = json.load(f)["unchecked"]["notes"]
    check(result.get("ok") and remote_tag(work) and any("fixture could not look" in n for n in notes),
          "pass_notes_an_unreadable_remote_tag_check", notes)


def t_owner_pass_repeat_retries_publish_and_tag(tmp):
    words = "The fixture version passes."
    work, _ = fixture(tmp, "owner_retry")
    fail_publish = os.path.join(work, "FAIL_PUBLISH")
    open(fail_publish, "w").close()
    r1 = M.record_owner_pass(work, MOD, words=words)
    first_note = open(pass_file(work)).read() if os.path.isfile(pass_file(work)) else ""
    check(r1.get("ok") and (r1.get("untagged") or {}).get("step") == "land"
          and M.load(work, MOD)["stage"] == "passed" and bool(first_note) and remote_tag(work) is None,
          "first owner-pass with failed publish leaves retryable pass record", r1.get("untagged"))
    os.remove(fail_publish)
    r2 = M.record_owner_pass(work, MOD, words=words)
    added = git(work, "log", "--diff-filter=A", "--format=%H", "origin/main", "--",
                os.path.relpath(pass_file(work), work))
    on_origin = remote_tag(work)
    check(r2.get("ok") and not r2.get("untagged") and (r2.get("tag") or {}).get("pushed") is True
          and bool(added) and on_origin == added and (r2.get("tag") or {}).get("commit") == added
          and open(pass_file(work)).read() == first_note,
          "repeating owner-pass publishes and tags the same pass record",
          (on_origin and on_origin[:10], added[:10], r2.get("untagged")))


def t_fixture_is_copied_from_one_template(tmp):
    fixture(tmp, "copied_first")
    before = GIT_STARTS[0]
    work, bare = fixture(tmp, "copied_second")
    starts = GIT_STARTS[0] - before
    check(starts <= 1, "a second fixture copies the template: at most 1 git start", starts)
    check(git(work, "remote", "get-url", "origin") == bare and git(work, "rev-parse", "origin/main")
          == git(bare, "rev-parse", "main") and M.load(work, MOD)["stage"] == "his_walk"
          and git(work, "status", "--porcelain") == "",
          "the copy points at its own origin, is level with it and clean", git(work, "remote", "get-url", "origin"))


def main():
    tests = [t_fixture_is_copied_from_one_template, t_pass_lands_and_tags, t_untagged_pass_is_loud,
             t_tag_taken_refuses_before_write, t_retry_tags_the_recorded_commit, t_no_commit_outside_its_own_root, t_owner_pass_from_every_stage,
             t_owner_pass_week_replay, t_pass_note_distinguishes_the_walked_build,
             t_owner_pass_detects_an_occupied_remote_tag, t_pass_notes_an_unreadable_remote_tag_check,
             t_owner_pass_repeat_retries_publish_and_tag]
    saved_env = {k: os.environ.get(k) for k in GIT_ENV}
    os.environ.update(GIT_ENV)
    tmp = tempfile.mkdtemp(prefix="pass_tag_selftest_")
    try:
        for t in tests:
            try:
                t(tmp)
            except Exception as e:  # a crash is a FAIL of that test, named, never a silent skip
                check(False, "%s crashed: %r" % (t.__name__, e))
                traceback.print_exc(limit=2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    print("selftest_maturation_pass_tag: %d tests, %d checks failed%s"
          % (len(tests), len(FAILS), "" if not FAILS else ": " + "; ".join(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
