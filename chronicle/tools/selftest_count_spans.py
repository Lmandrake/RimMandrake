#!/usr/bin/env python3
"""Selftest of count_spans.py on a small fixed sample: a git repo over two spans, two transcripts (one
of this project, one not) and one conversation record. Promises checked:
  - commits are counted per span by Pacific hour and weekday; lines leave out infrastructure/state and the root;
  - the state folder's lines are the span's net diff; pictures and mods are listed;
  - seats and skills are read from the tree at the span's end;
  - a span with no record says UNMEASURED, never 0;
  - transcript tokens are counted once per message id (Claude Code repeats usage on every content block), a human
    turn is told from a launch prompt, and another project's session is left out.
Run: python3 chronicle/tools/selftest_count_spans.py   (exit 0 = pass)
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "count_spans.py")
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))


def sh(cwd, *args, env=None):
    return subprocess.run(list(args), cwd=cwd, check=True, capture_output=True, text=True, env=env).stdout


def commit(repo, when, msg, files):
    for p, text in files.items():
        full = os.path.join(repo, p)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as fh:
            fh.write(text)
        sh(repo, "git", "add", p)
    env = dict(os.environ, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when, GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    sh(repo, "git", "commit", "-q", "-m", msg, env=env)


def line(**kw):
    return json.dumps(kw, separators=(",", ":")) + "\n"  # the compact form Claude Code writes


def main():
    fails = []

    def check(cond, what):
        if not cond:
            fails.append(what)

    with tempfile.TemporaryDirectory() as tmp:
        repo = os.path.join(tmp, "repo")
        os.makedirs(repo)
        sh(repo, "git", "init", "-q", "-b", "main")
        # span 1 = 2026-08-05..18; span 2 = 08-19..09-01 (Pacific, PDT = UTC-7)
        commit(repo, "2026-08-06T10:00:00-07:00", "root import", {"README.md": "a\nb\n"})
        commit(repo, "2026-08-06T23:30:00-07:00", "add mod and seat", {
            "src/Mod/About/About.xml": "<x/>\n", "CLAUDE.md": "rules\nThe Maturation Pipeline runs.\n",
            "infrastructure/agents/CONDUCTOR.md": "seat\n", "infrastructure/agents/CHARTER.md": "c\n",
            "skills/alpha/SKILL.md": "s\n", "art/pic.png": "notreallyapng"})
        commit(repo, "2026-08-08T09:00:00-07:00", "ledger: write", {
            "infrastructure/state/ledger/events/BENCH.jsonl": "1\n2\n3\n"})
        commit(repo, "2026-08-20T14:00:00-07:00", "code with codex", {
            "src/Mod/x.cs": "1\n2\n", "README.md": "a\n",
            "infrastructure/agents/RUNNER.md": "seat\n", "skills/beta/SKILL.md": "s\n"})
        commit(repo, "2026-08-21T08:00:00-07:00", "steven account turned on", {
            "infrastructure/state/ledger/events/BENCH.jsonl": "1\n2\n3\n4\n"})
        commit(repo, "2026-08-22T08:00:00-07:00", "restore ledger", {
            "infrastructure/state/ledger/events/BENCH.jsonl": "1\n2\n3\n"})
        sh(repo, "git", "switch", "-qc", "feature")
        commit(repo, "2026-08-23T08:00:00-07:00", "add feature", {"src/Mod/Feature.cs": "feature\n"})
        sh(repo, "git", "switch", "-q", "main")
        merge_time = "2026-08-24T08:00:00-07:00"
        sh(repo, "git", "-c", "user.name=t", "-c", "user.email=t@t", "merge", "-q", "--no-ff", "-m",
           "merge feature", "feature", env=dict(os.environ, GIT_AUTHOR_DATE=merge_time, GIT_COMMITTER_DATE=merge_time))
        os.makedirs(os.path.join(repo, "conversations"))
        with open(os.path.join(repo, "conversations", "2026-08-20-1500-aaaa.md"), "w") as fh:
            fh.write("# Conversation — 2026-08-20\n\n- Session: `aaaa-1`\n- Began: 2026-08-20T22:00:00.000Z\n"
                     "- Branch: `main`\n- 2 turn(s) from Lukas, 3 reply block(s), 4 action(s)\n\nRendered.\n\n"
                     "## Lukas\n\nhello, I am on my phone\n\n## Claude\n\nhi\n")

        proj = os.path.join(tmp, "projects")
        rm_dir = os.path.join(proj, "-home-mandrake-rm-bench")
        other = os.path.join(proj, "-home-mandrake-dev-Other")
        os.makedirs(rm_dir)
        os.makedirs(other)
        usage = {"input_tokens": 10, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000,
                 "output_tokens": 50, "cache_creation": {"ephemeral_5m_input_tokens": 0,
                                                         "ephemeral_1h_input_tokens": 100}}
        with open(os.path.join(rm_dir, "s1.jsonl"), "w") as fh:
            fh.write(line(type="session-owner", accountUuid="acct-1", sessionId="s1"))
            fh.write(line(type="bridge-session", sessionId="s1", bridgeSessionId="b"))
            fh.write(line(type="user", timestamp="2026-08-20T21:00:00Z", cwd="/home/mandrake/rm/bench",
                          entrypoint="cli", message={"role": "user", "content": "[RimFlow seat restart] wake"}))
            fh.write(line(type="user", timestamp="2026-08-20T21:05:00Z", cwd="/home/mandrake/rm/bench",
                          entrypoint="cli", origin={"kind": "human"}, message={"role": "user", "content": "go"}))
            for _ in range(3):  # one message written as three content-block lines
                fh.write(line(type="assistant", timestamp="2026-08-20T21:06:00Z",
                              message={"id": "msg_1", "model": "claude-opus-5-5", "usage": usage}))
            fh.write(line(type="user", timestamp="2026-08-20T21:30:00Z", entrypoint="cli",
                          message={"role": "user", "content": [{"type": "tool_result", "content": "x"}]}))
        with open(os.path.join(other, "s2.jsonl"), "w") as fh:
            fh.write(line(type="user", timestamp="2026-08-20T21:00:00Z", cwd="/home/mandrake/dev/Other",
                          entrypoint="cli", message={"role": "user", "content": "hi"}))
        # a home-folder scratch session of another project is not this project's; the storage root's is
        home_scratch = os.path.join(proj, "-home-mandrake-ClaudeWork-scratch-deck-review")
        os.makedirs(home_scratch)
        with open(os.path.join(home_scratch, "s3.jsonl"), "w") as fh:
            fh.write(line(type="user", timestamp="2026-08-20T21:00:00Z", cwd="/home/mandrake/ClaudeWork/scratch/deck",
                          entrypoint="sdk-cli", message={"role": "user", "content": "review a deck"}))
        storage_scratch = os.path.join(proj, "-mnt-d-ClaudeWork-scratch-probe")
        os.makedirs(storage_scratch)
        with open(os.path.join(storage_scratch, "s4.jsonl"), "w") as fh:
            fh.write(line(type="user", timestamp="2026-08-20T21:00:00Z", cwd="/mnt/d/ClaudeWork/scratch/probe",
                          entrypoint="sdk-cli", message={"role": "user", "content": "judge a probe"}))

        idx = os.path.join(tmp, "sessions_t.jsonl")
        out = sh(tmp, sys.executable, TOOL, "index-sessions", "--projects", proj, "--host", "testhost")
        with open(idx, "w") as fh:
            fh.write(out)
        recs = [json.loads(x) for x in out.splitlines()]
        summ = [r for r in recs if r.get("_summary")][0]
        sess = [r for r in recs if not r.get("_summary")]
        by_id = {r["session"]: r for r in sess}
        check(set(by_id) == {"s1", "s4"} and summ["sessions_of_other_projects"] == 2,
              "this project's sessions (including storage-root scratch) kept, other projects' left out (%r, %r)" % (
                  sorted(by_id), summ))
        s = by_id["s1"]
        check(len(s["human"]) == 1, "one human turn, the wake prompt and tool result are not (%r)" % s["human"])
        row = s["tok"]["2026-08-20"]["claude-opus-5-5"]
        check(row == [10, 0, 100, 1000, 50, 1], "usage counted once per message id (%r)" % row)
        check(s["rc"] is True and s["accounts"] == ["acct-1"], "Remote Control and account read")

        outdir = os.path.join(tmp, "spans")
        sh(tmp, sys.executable, TOOL, "build", "--repo", repo, "--sessions", idx, "--out", outdir,
           "--now", "2026-08-25T12:00:00-07:00")
        spans = sorted(os.listdir(outdir))
        check(spans[:2] == ["01_2026-08-05_2026-08-18", "02_2026-08-19_2026-09-01"], "span folders %r" % spans)
        c1 = json.load(open(os.path.join(outdir, spans[0], "counts.json")))
        c2 = json.load(open(os.path.join(outdir, spans[1], "counts.json")))
        check(c1["commits"]["count"] == 3 and c2["commits"]["count"] == 5,
              "commits per span include the merge (span 2: %d)" % c2["commits"]["count"])
        check(c2["commits"]["total_to_span_end"] == 8, "cumulative commits include the merge")
        check(c1["commits"]["by_hour_pacific"]["23"] == 1 and c1["commits"]["by_hour_pacific"]["10"] == 1,
              "Pacific hours %r" % c1["commits"]["by_hour_pacific"])
        check(c1["commits"]["by_weekday"]["Thu"] == 2, "weekday (2026-08-06 is a Thursday)")
        # span 1 lines: commit 2 adds 1+2+1+1+1 = 6 text lines (png counts as text here since it holds text); the
        # root commit and the state commit add none
        check(c1["lines"]["added"] == 7, "span-1 lines leave out root and state (%r)" % c1["lines"])
        check(c2["lines"]["added"] == 5 and c2["lines"]["removed"] == 1, "span-2 lines %r" % c2["lines"])
        check(c2["lines"]["added_removed_by_kind"]["csharp"] == [3, 0], "lines by kind %r" % c2["lines"])
        state1, state2 = c1["lines"]["state_net"], c2["lines"]["state_net"]
        check(state1["added"] == 3 and state1["removed"] == 0, "state net diff over span 1 %r" % state1)
        check(state2["added"] == 0 and state2["removed"] == 0, "state edits cancel over span 2 %r" % state2)
        check(c1["repo_at_end"]["mods"] == 1 and c1["repo_at_end"]["by_kind"].get("art") == 1, "repo kinds")
        ag = c1["agent_structure_at_end"]
        check(ag["seats"] == ["CONDUCTOR"] and ag["skills"] == ["alpha"], "seats and skills %r" % ag)
        ag2 = c2["agent_structure_at_end"]
        check(ag2["seats"] == ["CONDUCTOR", "RUNNER"] and ag2["skills"] == ["alpha", "beta"],
              "span-2 seats and skills %r" % ag2)
        check(ag["pipelines_named"] == ["Maturation Pipeline"], "pipelines %r" % ag["pipelines_named"])
        check(str(c1["sessions"]["conversation_records"]).startswith("UNMEASURED"), "span 1 has no record")
        check(c1["sessions"]["count"] != 0 and str(c1["sessions"]["count"]).startswith("UNMEASURED"),
              "no record reads UNMEASURED, never 0")
        check(c2["sessions"]["conversation_records"]["count"] == 1, "record counted in span 2")
        check(c2["sessions"]["transcripts"]["human_turns"] == 1, "human turns in span 2")
        check(c2["sessions"]["phone"]["records_whose_user_turns_mention_the_phone"].startswith("INFERRED: 1 of 1"),
              "phone mention is INFERRED")
        check(c2["sessions"]["phone"]["sessions_with_remote_control_registered"] == 1, "RC registered")
        mv = c2["models_vendors_accounts"]
        w = mv["weighted_v2_tokens_claude_transcripts"]
        check(isinstance(w, int) and w > 0, "weighted tokens computed (%r)" % w)
        check("Claude 'steven' account" in mv["accounts_inferred"]
              and "Claude 'steven' account" not in c1["models_vendors_accounts"]["accounts_inferred"],
              "turn-on inferred from the first naming subject onward")
        check(c1["pictures"]["in_git"] == 1 and c2["pictures"]["in_git"] == 0, "pictures listed")
        check(c2["partial"] is True and c1["partial"] is False, "last span marked partial")

    if fails:
        print("FAIL")
        for f in fails:
            print(" -", f)
        return 1
    print("PASS selftest_count_spans (%s)" % "all checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
