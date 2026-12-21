#!/usr/bin/env python3
"""Replay Bash tool inputs through the configured hooks and the trial gate."""
import argparse
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOOKS = Path(__file__).resolve().parent
ROOT = HOOKS.parents[1]
SETTINGS = HOOKS.parent / "settings.json"
DATA = ROOT / "design/specs/2026-12-01-hooks-trial"
GATE = HOOKS / "bash_gate.py"
TRIAL = HOOKS / "bash_hook_trial.py"
GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null",
               GIT_AUTHOR_NAME="Hook Trial", GIT_COMMITTER_NAME="Hook Trial",
               GIT_AUTHOR_EMAIL="trial@example.invalid", GIT_COMMITTER_EMAIL="trial@example.invalid")
SHARD = "infrastructure/state/ledger/events/BENCH.jsonl"
ORPHAN = "infrastructure/state/items/TRIAL_ITEM_WITHOUT_ROW.md"
ART = "src/RimMandrake/TestMod/Textures/Trial.png"
PROJECT = "src/RimMandrake/TestMod/Source"
SOURCE = PROJECT + "/Foo.cs"
DLL = "src/RimMandrake/TestMod/Assemblies/TestMod.dll"
CASES = [
    ("allow", "git status --short", ()),
    ("unexpanded push directory", 'git -C "$REPO" push origin main', ()),
    ("scan", "grep -c biome world/ASHKARR_WORLDMAP_tiles.csv", ("block_blind_scan",)),
    ("stage", "git add -A", ("block_blanket_git_stage",)),
    ("ledger write", "echo '{}' >> " + SHARD, ("queue_lint",)),
    ("canon", "git commit design/trial.md -m trial", ("queue_lint", "block_canon_contradiction")),
    ("texture before commit", "git commit " + ART + " -m trial", ("block_unledgered_texture",)),
    ("skills notice", "git commit skills/trial/SKILL.md -m trial", ("warn_skill_unwired",)),
    ("validation", "echo '{}' > infrastructure/state/modcheck_status.json", ("block_forged_validation",)),
    ("worktree and tmpfs", "git worktree add /tmp/trial origin/main",
     ("block_worktrees", "block_tmpfs_clone")),
    ("robocopy", r"robocopy.exe E:\ D:\ClaudeWork\usb /E", ("block_unbounded_robocopy",)),
    ("trap command", "pkill -f my_probe.py", ("block_trap_commands",)),
    ("sheet", "rm Transient/biome_ffar/abyss_sheet_2026-10-04.html", ("block_hand_edited_sheet",)),
    ("owner document", "echo see /mnt/d/x >> /mnt/d/ClaudeWork/rimmandrake/Transient/x.md",
     ("block_hand_edited_sheet",)),
    ("push", "git push origin main",
     ("block_dll_source_mismatch", "block_ledger_lint", "block_unledgered_texture", "block_orphan_item_prose")),
    ("publish", "./publish -m trial design/trial.md", ("block_orphan_item_prose",)),
]


def matching(settings, event, tool="Bash"):
    for group in settings.get("hooks", {}).get(event, []):
        matcher = group.get("matcher", "")
        if matcher in ("", "*") or re.fullmatch(matcher, tool):
            yield from group["hooks"]


def bash_checks(settings):
    """The Bash pre-checks that the gate replaces: groups whose matcher names Bash. A hook on every tool
    (matcher "*") is not one of them; it stays registered beside the gate."""
    for group in settings.get("hooks", {}).get("PreToolUse", []):
        if "Bash" in group.get("matcher", "").split("|"):
            yield from group["hooks"]


def every_tool(settings):
    return [g for g in settings["hooks"]["PreToolUse"] if g.get("matcher", "") in ("", "*")]


def run_hook(hook, payload, cwd, env):
    # Measure the configured command, including each event's shell wrapper.
    return subprocess.run(
        ["bash", "-c", hook["command"]], input=json.dumps(payload), cwd=cwd, env=env,
        text=True, capture_output=True, timeout=hook.get("timeout", 60),
    )


def words(result):
    """Decode this fixture's legacy or gate result as Claude sees its verdict and messages."""
    data = json.loads(result.stdout) if result.stdout else {}
    specific = data.get("hookSpecificOutput", {})
    deny = specific.get("permissionDecision") == "deny" or result.returncode == 2
    reasons = specific.get("permissionDecisionReason", "").removesuffix("\n")
    notices = data.get("systemMessage", "")
    if result.returncode == 2:
        reasons = result.stderr.removesuffix("\n")
    elif result.stderr:
        notices = result.stderr.removesuffix("\n")
    return deny, reasons, notices, specific.get("additionalContext", "")


def combine(results):
    parsed = [words(result) for result in results]
    return (any(row[0] for row in parsed),
            *("\n".join(row[index] for row in parsed if row[index]) for index in (1, 2, 3)))


def payload(command, cwd, event="PreToolUse", session="bash-trial"):
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd),
            "hook_event_name": event, "session_id": session}


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV, text=True,
                          capture_output=True, check=True).stdout.strip()


def put(root, name, body):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


def commit(root, *paths):
    git(root, "add", "--", *paths)
    git(root, "commit", "-qm", "fixture", "--", *paths)


def fixture(root):
    git(root, "init", "-qb", "main")
    (root / ".claude").mkdir()
    (root / ".claude/hooks").symlink_to(HOOKS)
    put(root, SHARD, '{"event":"note","id":"BASE","seat":"BENCH","ts":"2026-11-01T00:00:00Z"}\n')
    old_source = "// first build\n"
    dll = "fixture DLL bytes\n"
    put(root, SOURCE, old_source)
    put(root, PROJECT + "/TestMod.csproj", """<Project><PropertyGroup>
<OutputPath>..\\Assemblies\\</OutputPath></PropertyGroup>
<ItemGroup><Compile Include="Foo.cs" /></ItemGroup></Project>
""")
    put(root, DLL, dll)
    put(root, DLL + ".srchash", "# project: RimMandrake/TestMod/Source/TestMod.csproj\n"
        + "# dll: " + hashlib.sha256(dll.encode()).hexdigest() + "\n"
        + hashlib.sha256(old_source.encode()).hexdigest() + " Foo.cs\n")
    put(root, ART, "original texture bytes\n")
    commit(root, "infrastructure", "src")
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    put(root, SOURCE, "// source changed without a build\n")
    put(root, SHARD, (root / SHARD).read_text() + "{torn\n")
    put(root, ORPHAN, "# A live-looking item without a live ledger row\n")
    put(root, ART, "unledgered PNG change\n")
    commit(root, "infrastructure", "src")
    put(root, ART, "another unledgered PNG change\n")
    put(root, "skills/trial/SKILL.md", "# An unwired skill\n")
    put(root, "design/trial.md", "Water is ~25% of tiles, accept 22-28%.\n")
    # Utils is linked entry by entry, but doc_roster.py is a copy: it finds its repo from its own resolved path, so a
    # link would read the REAL design/INDEX.md and the queue_lint drift warning would follow the real repo's state.
    utils = root / "src/RimMandrake/Utils"
    utils.mkdir(parents=True, exist_ok=True)
    for entry in (ROOT / "src/RimMandrake/Utils").iterdir():
        if entry.name == "doc_roster.py":
            (utils / entry.name).write_bytes(entry.read_bytes())
        else:
            (utils / entry.name).symlink_to(entry)
    (root / "src/RimMandrake/rimflow").symlink_to(ROOT / "src/RimMandrake/rimflow")
    put(root, "infrastructure/state/canon.yml", (ROOT / "infrastructure/state/canon.yml").read_text())


def pre_rows(pool, hooks, event, root, env):
    return list(pool.map(lambda hook: run_hook(hook, event, root, env), hooks))


def gate_hook(path=GATE):
    return {"command": f'exec python3 "{path}"', "timeout": 120}


def t_bash_verdicts_and_words_match(root, pool, settings, compare):
    hooks = list(bash_checks(settings))
    gate = None
    if compare:
        from bash_hook_trial import replace_bash

        assert GATE.is_file(), "comparison gate does not exist"
        gate = next(bash_checks(replace_bash(settings)))
    cases = CASES + [
        (row["check"], row["command"], tuple(row["expected"]))
        for row in json.loads((DATA / "refusals.json").read_text())
    ]
    env = dict(GIT_ENV, CLAUDE_PROJECT_DIR=str(root), MEASURE_ALLOW_SCAN="", TMPDIR="/tmp")
    observed = set()
    for name, command, expected in cases:
        event = payload(command, root)
        legacy = pre_rows(pool, hooks, event, root, env)
        signals = {
            re.search(r"/([^/]+)\.py", hook["command"])[1]: words(result)
            for hook, result in zip(hooks, legacy)
        }
        signalled = {hook for hook, outcome in signals.items() if any(outcome)}
        assert signalled == set(expected), f"{name}: signals {signalled}, expected {set(expected)}"
        for hook in signalled:
            denied, _, notice, _ = signals[hook]
            if hook == "warn_skill_unwired" or (name, hook) == ("canon", "queue_lint"):
                assert notice and not denied, f"{name}: expected a warning from {hook}"
            else:
                assert denied, f"{name}: expected a refusal from {hook}"
        observed.update(signalled)
        if compare:
            candidate = run_hook(gate, event, root, env)
            assert words(candidate) == combine(legacy), (
                f"{name}: gate {words(candidate)!r} != legacy {combine(legacy)!r}"
            )
    configured = {re.search(r"/([^/]+)\.py", h["command"])[1] for h in hooks}
    assert observed == configured, f"hooks with no observed signal: {configured - observed}"
    print(f"PASS {'bash verdicts and words match' if compare else 'legacy signal coverage'} ({len(cases)} cases, {len(hooks)} checks)")


def t_a_crash_refuses_and_the_other_checks_finish(root, pool, settings):
    bad_hooks = root / "mutant/.claude/hooks"
    shutil.copytree(HOOKS, bad_hooks, ignore=shutil.ignore_patterns("__pycache__"))
    (root / "mutant/src").symlink_to(ROOT / "src")
    env = dict(GIT_ENV, CLAUDE_PROJECT_DIR=str(root))
    use = payload("git add -A; echo '{}' >> " + SHARD, root)
    hooks = list(bash_checks(settings))
    reason = combine(pre_rows(pool, hooks, use, root, env))[1]
    assert "git add -A" in reason and "ledger" in reason.lower(), reason
    broken = bad_hooks / "block_shared_tree_merge.py"
    original = broken.read_text()
    broken.write_text("raise RuntimeError('planted fault')\n")
    gate = gate_hook(bad_hooks / GATE.name)
    crash = run_hook(gate, use, root, env)
    assert crash.returncode == 2, crash
    crash_line = "Bash hook crashed: block_shared_tree_merge.py\n"
    assert crash.stderr.count(crash_line) == 1
    assert crash.stderr.replace(crash_line, "") == reason + "\n", crash.stderr
    refused = run_hook(gate, payload("git status --short", root), root, env)
    assert refused.returncode == 2 and refused.stderr == "Bash hook crashed: block_shared_tree_merge.py\n"
    mixed = payload("git commit skills/trial/SKILL.md -m trial; pkill -f my_probe.py", root)
    results = pre_rows(pool, hooks, mixed, root, env)
    _, denial, warning, _ = combine(results)
    assert warning and "pgrep-f-self" in denial
    ordered = run_hook(gate, mixed, root, env)
    assert ordered.returncode == 2
    assert ordered.stderr == crash_line + warning + "\n" + denial + "\n", ordered.stderr
    broken.write_text(original)
    stage = bad_hooks / "block_blanket_git_stage.py"
    original = stage.read_text()
    stage.write_text("def main():\n    return 0\n")
    lost = run_hook(gate, use, root, env)
    assert words(lost)[0] and words(lost)[1] != reason, "missing refusal escaped comparison"
    changed = original.replace("Blocked by project house rule", "A different refusal", 1)
    assert changed != original, "word mutation did not apply"
    stage.write_text(changed)
    changed_result = words(run_hook(gate, use, root, env))
    assert changed_result[0] and changed_result[1] != reason, "changed refusal words escaped comparison"
    print("PASS a crash refuses and the other checks finish (crash, missing check, changed text)")


def t_local_activation_preserves_other_wiring(root, settings):
    import bash_hook_trial as trial

    checkout = root / "checkout"
    checkout.mkdir()
    git(checkout, "init", "-qb", "main")
    path = put(checkout, ".claude/settings.json", json.dumps(settings))
    put(checkout, ".gitignore", ".claude/settings.local.json\n")
    local = put(checkout, ".claude/settings.local.json", '{"permissions":{"deny":["Bash(no)"]}}')
    instructions = put(checkout, "CLAUDE.md", "# Project instructions\n")
    skill = put(checkout, ".claude/skills/example/SKILL.md", "# Project skill\n")
    commit(checkout, ".gitignore", ".claude/settings.json", "CLAUDE.md", ".claude/skills")
    original = git(checkout, "rev-parse", "HEAD")
    updated = dict(settings, showTurnDuration=True)
    path.write_text(json.dumps(updated))
    commit(checkout, ".claude/settings.json")
    next_main = git(checkout, "rev-parse", "HEAD")
    future_hooks = json.loads(path.read_text())
    future_hooks["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = "python3 unknown_bash_hook.py"
    path.write_text(json.dumps(future_hooks))
    commit(checkout, ".claude/settings.json")
    drifted_main = git(checkout, "rev-parse", "HEAD")
    git(checkout, "reset", "--keep", original)
    attrs = put(checkout, ".git/info/attributes", "*.md text\n")

    try:
        trial.enable(checkout, host="Archmagi")
    except ValueError:
        pass
    else:
        raise AssertionError("trial enabled on Archmagi")
    assert json.loads(path.read_text()) == settings
    indexed = git(checkout, "rev-parse", ":.claude/settings.json")
    trial.enable(checkout, host="SteveDesktop")
    active = json.loads(path.read_text())
    assert len(list(bash_checks(active))) == 1
    gate = next(bash_checks(active))
    assert "bash_gate.py" in gate["command"]
    assert gate.get("timeout") == sum(h.get("timeout", 600) for h in bash_checks(settings))
    assert every_tool(active) == every_tool(settings), "a hook on every tool was lost on activation"
    for tool in ("Read", "Write", "Edit", "MultiEdit", "NotebookEdit", "Agent", "AskUserQuestion", "SendMessage"):
        assert list(matching(active, "PreToolUse", tool)) == list(matching(settings, "PreToolUse", tool)), tool
    assert {k: v for k, v in active["hooks"].items() if k != "PreToolUse"} == {
        k: v for k, v in settings["hooks"].items() if k != "PreToolUse"
    }
    assert {k: v for k, v in active.items() if k != "hooks"} == {
        k: v for k, v in settings.items() if k != "hooks"
    }
    assert git(checkout, "status", "--porcelain") == ""
    git(checkout, "add", "--", ".claude/settings.json")
    assert git(checkout, "rev-parse", ":.claude/settings.json") == indexed, "indexed settings bytes changed"
    git(checkout, "reset", "--keep", next_main)
    assert json.loads(path.read_text())["showTurnDuration"] is True
    assert len(list(bash_checks(json.loads(path.read_text())))) == 1
    assert git(checkout, "status", "--porcelain") == ""
    git(checkout, "reset", "--keep", drifted_main)
    assert json.loads(path.read_text()) == future_hooks
    git(checkout, "reset", "--keep", next_main)
    assert len(list(bash_checks(json.loads(path.read_text())))) == 1
    assert instructions.read_text() == "# Project instructions\n"
    assert skill.read_text() == "# Project skill\n"
    assert local.read_text() == '{"permissions":{"deny":["Bash(no)"]}}'
    trial.disable(checkout)
    assert json.loads(path.read_text()) == updated
    assert attrs.read_text() == "*.md text\n"
    assert git(checkout, "status", "--porcelain") == ""
    print("PASS local activation preserves other wiring and rollback")


def checkpoint(root, settings):
    from bash_hook_trial import replace_bash

    previous = list(matching(settings, "PostToolUse"))
    current = list(matching(replace_bash(settings), "PostToolUse"))
    assert previous == current and len(current) == 1
    notice = put(root, "plan/notice.json", '{"state":"soft","switch_pending":true,"since":"fixture"}')
    event = payload("git status --short", root, "PostToolUse")
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(ROOT), RM_DETACHED_UNIT="trial",
               RM_SWITCH_PLAN_DIR=str(notice.parent), RM_SWITCH_SIGNAL_DIR=str(root / "old-markers"))
    old = words(run_hook(previous[0], event, root, env))
    env["RM_SWITCH_SIGNAL_DIR"] = str(root / "new-markers")
    assert old[3] and words(run_hook(current[0], event, root, env)) == old
    assert words(run_hook(current[0], event, root, env)) == (False, "", "", "")
    print("PASS checkpoint still signals once, after the command")


def benchmark(pool, settings):
    """Run the same 200 recorded tool inputs on both arms, without running Bash commands."""
    from bash_hook_trial import replace_bash

    rows = [json.loads(line) for line in (DATA / "commands.jsonl").read_text().splitlines()]
    assert len(rows) == 200
    assert len({row["record"] for row in rows}) == 200
    with tempfile.TemporaryDirectory(prefix="bash-hook-timing-") as path:
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(ROOT),
                   RM_SWITCH_PLAN_DIR=path, RM_SWITCH_SIGNAL_DIR=path, RM_DETACHED_UNIT="timing")
        arms = (("before", settings), ("after", replace_bash(settings)))
        verdicts = []
        for label, arm in arms:
            pre = list(matching(arm, "PreToolUse"))
            post = list(matching(arm, "PostToolUse"))
            counts = []
            started = time.perf_counter()
            for row in rows:
                verdict = combine(pre_rows(pool, pre, payload(row["command"], ROOT), ROOT, env))
                counts.append(verdict)
                if not verdict[0]:
                    pre_rows(pool, post, payload(row["command"], ROOT, "PostToolUse"), ROOT, env)
            seconds = time.perf_counter() - started
            verdicts.append(counts)
            print(f"{socket.gethostname()} {label}: {seconds:.3f} s / {len(rows)} commands "
                  f"({len(pre)} pre, {len(post)} post, {sum(row[0] for row in counts)} refused)", flush=True)
        assert verdicts[0] == verdicts[1], "timing arms did not render the same verdicts and words"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--benchmark", action="store_true")
    args = parser.parse_args()
    settings = json.loads(SETTINGS.read_text())
    if any("bash_gate.py" in hook["command"] for hook in bash_checks(settings)):
        settings = json.loads(git(ROOT, "show", "HEAD:.claude/settings.json"))
    with ThreadPoolExecutor() as pool:
        if args.benchmark:
            benchmark(pool, settings)
        else:
            with tempfile.TemporaryDirectory(prefix="bash-hook-trial-") as path:
                root = Path(path)
                fixture(root)
                t_bash_verdicts_and_words_match(root, pool, settings, not args.baseline)
                if not args.baseline:
                    t_a_crash_refuses_and_the_other_checks_finish(root, pool, settings)
                    t_local_activation_preserves_other_wiring(root, settings)
                    checkpoint(root, settings)


if __name__ == "__main__":
    main()
