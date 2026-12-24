#!/usr/bin/env python3
"""selftest: the Conductor window starts small, and only that window (page
design/specs/2026-12-22-conductor-window-small/boundary.md; each promise has a test of its name). Scratch folders and a fake
claude only: no model call, no live state."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
BOUNDED = os.path.join(REPO, "src", "RimMandrake", "Utils", "claude_bounded.sh")
sys.path.insert(0, HERE)
import conductor_window as CW  # noqa: E402

TMP = tempfile.mkdtemp(prefix="selftest_conductor_window_")
FAILS = []


def check(ok, what, got=""):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)
        print("   got: %s" % str(got)[:1500])


def put(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def fixture():
    cfg, repo = os.path.join(TMP, "cfg"), os.path.join(TMP, "repo")
    for n in ("question-card", "todoist", "artisan"):
        put(os.path.join(cfg, "skills", n, "SKILL.md"))
    os.makedirs(os.path.join(cfg, "skills", "no-skill-file"), exist_ok=True)
    put(os.path.join(cfg, "skills", "synced", "acc1", "pdf", "SKILL.md"))
    put(os.path.join(cfg, "plugins", "synced", "acc1", "pythia", "skills", "pythia", "SKILL.md"))
    put(os.path.join(cfg, "plugins", "synced", "acc1", "with-hook", "skills", "x", "SKILL.md"))
    put(os.path.join(cfg, "plugins", "synced", "acc1", "with-hook", "hooks", "hooks.json"))
    put(os.path.join(cfg, "plugins", "synced", "acc1", "with-server", "skills", "x", "SKILL.md"))
    put(os.path.join(cfg, "plugins", "synced", "acc1", "with-server", ".mcp.json"))
    for n in ("using-rimflow", "rimbridge"):
        put(os.path.join(repo, ".claude", "skills", n, "SKILL.md"))
    put(os.path.join(repo, ".claude", "commands", "broadcast.md"))
    put(os.path.join(repo, ".claude", "settings.json"), json.dumps({"skillOverrides": {"artisan": "off"}}))
    return cfg, repo


def t_the_window_starts_without_the_tools_it_does_not_use():
    cfg, repo = fixture()
    deny = CW.settings(repo, cfg)["permissions"]["deny"]
    check(set(deny) == {"Agent", "Workflow", "ScheduleWakeup", "ReportFindings", "NotebookEdit"}, "the five tools are denied", deny)
    check(not {"AskUserQuestion", "Skill", "Bash", "Read", "ToolSearch"} & set(deny), "the tools it uses stay", deny)


def t_only_the_kept_skills_are_listed_and_none_is_switched_off():
    cfg, repo = fixture()
    s = CW.settings(repo, cfg)
    over = s["skillOverrides"]
    for n in ("todoist", "rimbridge", "broadcast", "anthropic-skills:pdf", "dataviz"):
        check(over.get(n) == "user-invocable-only", "%s leaves the list and still runs by its /name" % n, over)
    check("question-card" not in over and "using-rimflow" not in over, "a kept skill stays listed", over)
    check("artisan" not in over, "a skill the project switched off stays off", over)
    check("off" not in over.values(), "no skill is switched off", over)
    check("no-skill-file" not in over, "a folder with no SKILL.md is no skill", over)
    check(s["enabledPlugins"] == {"pythia@synced": False},
          "a plugin that holds only skills is off in this window; one with a hook or a tool server stays", s["enabledPlugins"])


def t_every_skill_a_conductor_page_names_is_kept():
    pages = [os.path.join(REPO, "infrastructure", "agents", "CONDUCTOR.md")]
    cards = os.path.join(HERE, "roles", "conductor_cards")
    pages += [os.path.join(cards, n) for n in sorted(os.listdir(cards)) if n.endswith(".md")]
    named = {}
    for p in pages:
        with open(p, encoding="utf-8") as f:
            text = f.read()
        for m in re.finditer(r"skills/([a-z0-9-]+)/SKILL\.md|[Ss]kill: `([a-z0-9-]+)`|`([a-z0-9-]+)` skill\b", text):
            named[next(g for g in m.groups() if g)] = os.path.basename(p)
    check(len(named) >= 4, "the reader finds the skills the pages name (a reader that finds none proves nothing)", named)
    lost = {n: p for n, p in named.items() if n not in CW.KEEP_SKILLS}
    check(not lost, "each skill a Conductor page names is in KEEP_SKILLS", lost)


FAKE_CLAUDE = """#!/bin/bash
printf 'ARG<%s>\\n' "$@"
"""
FAKE_SCOPE = """#!/bin/bash
while [ $# -gt 0 ] && [ "$1" != -- ]; do shift; done
shift; exec "$@"
"""


def start(args, **env):
    """-> (the arguments the fake claude got, all output) of claude_bounded.sh."""
    b, home = os.path.join(TMP, "bin"), os.path.join(TMP, "home")
    if not os.path.isdir(b):
        for name, text in (("claude", FAKE_CLAUDE), ("systemd-run", FAKE_SCOPE), ("systemctl", "#!/bin/bash\nexit 0\n")):
            put(os.path.join(b, name), text)
            os.chmod(os.path.join(b, name), 0o755)
        os.makedirs(home)
    e = {k: v for k, v in os.environ.items() if not k.startswith(("RM_", "CLAUDE", "AGENT_", "RIMFLOW"))}
    e.update(PATH=b + os.pathsep + e["PATH"], HOME=home, CLAUDE_CONFIG_DIR=os.path.join(TMP, "cfg"), AGENT_SEAT="BENCH",
             RM_DISPATCHER_STATE=os.path.join(TMP, "state"), SEAT_TMP_ROOT=os.path.join(TMP, "seat"),
             RM_CONDUCTOR_LOG=os.path.join(TMP, "default_conductor_log.md"),
             CLAUDE_CODE_TOOL_MEMORY_LIMIT="none", PYTHONDONTWRITEBYTECODE="1")
    e.update(env)
    r = subprocess.run(["bash", BOUNDED] + args, env=e, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                       timeout=300)     # budget: class=selftest
    return re.findall(r"ARG<(.*)>", r.stdout), r.stdout + r.stderr


WINDOW = ["--dangerously-skip-permissions", "--name", "CONDUCTOR", "--model", "opus", "--effort", "medium",
          "--remote-control", "CONDUCTOR", "wake now"]


def t_every_door_to_the_window_passes_the_settings_and_no_other_seat_gets_them():
    fixture()
    args, out = start(WINDOW)
    path = args[args.index("--settings") + 1] if "--settings" in args else None
    check(path and os.path.isfile(path), "the Conductor window starts with its settings file", out)
    check("refusing to write the REAL conductor log" not in out,
          "start() routes Conductor log writes to scratch, never the live log", out)
    with open(path, encoding="utf-8") as f:
        s = json.load(f)
    check(s["permissions"]["deny"] == list(CW.DROP_TOOLS) and s["skillOverrides"].get("todoist") == "user-invocable-only",
          "the file holds the settings, read from the account's own skill folder", s)
    check(args[-len(WINDOW):] == WINDOW, "the window's own arguments and its first prompt are untouched", args)
    for what, a, env in (("a launched run of the seat", WINDOW, {"RM_ROLE_UNIT": "rm-x"}),
                         ("the Messenger", [x.replace("CONDUCTOR", "MESSENGER") for x in WINDOW], {"AGENT_SEAT": "MESSENGER"}),
                         ("a claude that a seat command starts", ["-p", "hi", "--model", "opus", "--effort", "high"], {}),
                         ("a BENCH session of another name", [x.replace("CONDUCTOR", "OTHER") for x in WINDOW], {}),
                         ("another tile named CONDUCTOR", WINDOW, {"AGENT_SEAT": ""})):
        args, out = start(a, **env)
        check(args and "--settings" not in args, "%s keeps every tool and skill" % what, out)
    args, out = start(["--settings", "/his/own.json"] + WINDOW)
    check(args.count("--settings") == 1 and "/his/own.json" in args, "a caller's own settings file stands", args)


def t_a_kept_skill_the_window_will_not_have_is_named():
    """2026-12-23 on Archmagi: the account folder of the window held Claude Code's own synced/ alone, and nothing said that
    question-card and handoff were gone."""
    fixture()
    full, bare = os.path.join(TMP, "acct_full"), os.path.join(TMP, "acct_bare")
    for n in CW.KEEP_SKILLS:
        put(os.path.join(TMP, "personal", n, "SKILL.md"))
    os.makedirs(full, exist_ok=True)
    os.symlink(os.path.join(TMP, "personal"), os.path.join(full, "skills"))
    put(os.path.join(bare, "skills", "synced", "acc1", "handoff", "SKILL.md"))
    log = os.path.join(TMP, "conductor_log.md")
    put(log)
    args, out = start(WINDOW, CLAUDE_CONFIG_DIR=full, RM_CONDUCTOR_LOG=log)
    with open(log, encoding="utf-8") as f:
        check("--settings" in args and "!!!" not in out and f.read() == "", "a window that has every kept skill says nothing", out)
    args, out = start(WINDOW, CLAUDE_CONFIG_DIR=bare, RM_CONDUCTOR_LOG=log)
    with open(log, encoding="utf-8") as f:
        logged = f.read()
    for what, text in (("terminal", out), ("Conductor log", logged)):
        check("question-card" in text and "handoff" in text and os.path.join(bare, "skills") in text,
              "the %s names the missing skills and the account folder" % what, text)
    check(" NEEDS CONDUCTOR: " in logged and "using-rimflow" not in logged, "a skill that the repo holds is not named", logged)
    check("--settings" in args and args[-len(WINDOW):] == WINDOW, "the window still starts, with its settings", args)
    for folder, rc in ((full, 0), (bare, 1), (os.path.join(TMP, "acct_none"), 1)):
        r = subprocess.run([sys.executable, os.path.join(HERE, "conductor_window.py"), "check"], capture_output=True, text=True,
                           env=dict(os.environ, CLAUDE_CONFIG_DIR=folder), timeout=300)  # budget: class=selftest
        check(r.returncode == rc and ("question-card" in r.stdout) == bool(rc), "`check` on %s exits %d" % (
            os.path.basename(folder), rc), r.stdout + r.stderr)


def t_a_window_with_no_settings_file_still_starts_and_says_so():
    fixture()
    put(os.path.join(TMP, "a_file"))
    args, out = start(WINDOW, RM_DISPATCHER_STATE=os.path.join(TMP, "a_file", "state"))
    check(args[-1:] == ["wake now"] and "--settings" not in args and "wrote no settings" in out,
          "a settings file that cannot be written costs the saving, never the window", out)


def event(text, command="ls", **r):
    return {"tool_name": "Bash", "tool_use_id": "toolu_1", "tool_input": {"command": command},
            "tool_response": dict({"stdout": text, "stderr": "", "interrupted": False, "isImage": False}, **r)}


def t_a_long_result_keeps_its_start_its_end_and_a_path_to_the_whole():
    d = os.path.join(TMP, "out")
    text = "\n".join("line %d %s" % (n, "." * 40) for n in range(400)) + "\nREFUSED: the verdict comes last"
    got = CW.cap(event(text), d)
    new = got["hookSpecificOutput"]["updatedToolOutput"]
    path = next(w for w in new["stdout"].split() if w.startswith(d))
    with open(path, encoding="utf-8") as f:
        check(f.read() == text, "the file holds the whole output")
    check(new["stdout"].startswith("line 0 ") and new["stdout"].endswith("REFUSED: the verdict comes last"),
          "the start and the end stay in the window", new["stdout"])
    check(len(new["stdout"]) <= CW.OUTPUT_CAP, "the result is inside the cap (%d)" % len(new["stdout"]))
    said = int(re.search(r"\[(\d+) of %d characters" % len(text), new["stdout"]).group(1))
    shown = sum(len(p) for p in re.split(r"\n\[\d+ of .*?\]\n", new["stdout"]))
    check(abs(len(text) - said - shown) <= 1, "it says how many characters are left out", (len(text), said, shown))
    check(set(new) == {"stdout", "stderr", "interrupted", "isImage"}, "the answer keeps the tool's own shape", list(new))
    one = CW.cap(event("x" * 20000), d)["hookSpecificOutput"]["updatedToolOutput"]["stdout"]
    check(len(one) <= CW.OUTPUT_CAP and one.startswith("xxx") and one.endswith("xxx"), "one line with no break is cut too", len(one))
    err = CW.cap(event("a" * 5000, stderr="b" * 5000), d)["hookSpecificOutput"]["updatedToolOutput"]
    check(err["stderr"] == "" and err["stdout"].endswith("b") and len(err["stdout"]) <= CW.OUTPUT_CAP,
          "the error stream counts and is kept", len(err["stdout"]))


def t_a_result_is_left_alone_when_a_cut_would_lose_or_gain_nothing():
    d = os.path.join(TMP, "out2")
    check(CW.cap(event("x" * CW.OUTPUT_CAP), d) is None, "a result of exactly the cap is left alone")
    check(CW.cap(event("x" * 20000, persistedOutputPath="/a/file"), d) is None, "a result Claude Code put in a file is left alone")
    put(os.path.join(TMP, "a_file"))
    check(CW.cap(event("x" * 20000), os.path.join(TMP, "a_file", "d")) is None,
          "a file that cannot be written: the whole result stays in the window")
    check(CW.cap({"tool_response": "text"}, d) is None and CW.cap({}, d) is None, "a failed or unknown result is left alone")


def t_the_wake_page_and_his_words_are_never_cut():
    d = os.path.join(TMP, "out3")
    w = "python3 src/RimMandrake/rimflow/seat_restart.py "
    for c in (w + "wake --seat CONDUCTOR --gen c4b63f30bd4e 2>&1", "cd /x; " + w + "wake --seat CONDUCTOR; date",
              w + "words --seat BENCH", w + "last-reply --seat BENCH", "python3 src/RimMandrake/Utils/handoff.py --wake"):
        check(CW.cap(event("x" * 20000, c), d) is None, "whole: %s" % c)
    for c in (w + "wake --seat BENCH --full", w + "status", "cat seat_restart.py"):
        check(CW.cap(event("x" * 20000, c), d) is not None, "capped: %s" % c)


def t_the_hook_reads_an_event_and_never_fails_the_command():
    env = dict(os.environ, TMPDIR=os.path.join(TMP, "hook"), PYTHONDONTWRITEBYTECODE="1")
    prog = [sys.executable, os.path.join(HERE, "conductor_window.py"), "cap"]

    def run(text):
        return subprocess.run(prog, input=text, env=env, capture_output=True, text=True, timeout=300)  # budget: class=selftest
    r = run(json.dumps(event("x" * 20000)))
    check(r.returncode == 0 and json.loads(r.stdout)["hookSpecificOutput"]["hookEventName"] == "PostToolUse",
          "a long result is answered", r.stdout[:300] + r.stderr)
    for text in (json.dumps(event("short")), "not json"):
        r = run(text)
        check(r.returncode == 0 and r.stdout == "", "`%s` changes nothing" % text[:20], r.stdout[:300] + r.stderr)
    cmd = CW.settings(*reversed(fixture()))["hooks"]["PostToolUse"][0]
    check(cmd["matcher"] == "Bash" and cmd["hooks"][0]["command"].endswith('conductor_window.py" cap'),
          "the settings register the hook for Bash", cmd)


def main():
    tests = (t_the_window_starts_without_the_tools_it_does_not_use,
             t_only_the_kept_skills_are_listed_and_none_is_switched_off,
             t_every_skill_a_conductor_page_names_is_kept,
             t_every_door_to_the_window_passes_the_settings_and_no_other_seat_gets_them,
             t_a_kept_skill_the_window_will_not_have_is_named,
             t_a_window_with_no_settings_file_still_starts_and_says_so,
             t_a_long_result_keeps_its_start_its_end_and_a_path_to_the_whole,
             t_a_result_is_left_alone_when_a_cut_would_lose_or_gain_nothing,
             t_the_wake_page_and_his_words_are_never_cut,
             t_the_hook_reads_an_event_and_never_fails_the_command)
    try:
        for fn in tests:
            try:
                fn()
            except Exception as e:  # noqa: BLE001 - a test that raises is a failed promise, named
                check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("%s: %d failed" % ("FAIL" if FAILS else "ALL PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
