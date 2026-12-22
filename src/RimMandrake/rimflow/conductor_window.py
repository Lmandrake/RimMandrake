#!/usr/bin/env python3
"""The Conductor window's own Claude Code settings: fewer tools, a short skill list, and a cap on one command's output.

  conductor_window.py settings   write the settings file for this window and print its path (claude_bounded.sh passes it as
                                 `--settings <path>` when the Conductor window starts; no other seat or run gets it)
  conductor_window.py cap        the PostToolUse hook that the settings file registers for Bash: a long result becomes its
                                 start, its end and the path of the whole output

Boundary: design/specs/2026-12-22-conductor-window-small/boundary.md. Nothing is deleted: a skill that is not in
KEEP_SKILLS still runs when the user types its /name, and its SKILL.md still reads by path."""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))

# Each takes room in every call of the window, and no window of the last 40 (2026-12-20 to 12-22) used one. `Agent` is
# refused to this window (.claude/hooks/block_conductor_agent.py). A timed wake (ScheduleWakeup, last used 2026-12-16) is
# still there as CronCreate, which costs only its name until it is loaded.
DROP_TOOLS = ("Agent", "Workflow", "ScheduleWakeup", "ReportFindings", "NotebookEdit")

# A skill stays listed when the Conductor's transcripts of the last weeks show it in use, or when CONDUCTOR.md or a
# conductor card names it.
KEEP_SKILLS = frozenset((
    "question-card", "handoff", "night-shift-orchestration", "effort-high", "effort-medium", "effort-low",
    "rimflow-operations", "using-rimflow", "clone-landing-commits", "using-stevedesktop", "rimworld-review-sheets",
    "deciding-and-superseding", "clear-findings"))

# The skills inside Claude Code itself: no folder lists them (read from the skill listing of 2.1.352).
BUNDLED = ("dataviz", "update-config", "keybindings-help", "code-review", "simplify", "ship-local", "steward",
           "fewer-permission-prompts", "claude-approvals", "loop", "schedule", "eval-builder", "claude-api",
           "workflow-authoring", "run", "plugin-authoring", "init", "security-review")

OUTPUT_CAP = 8000            # characters of one Bash result in the window; the rest goes to a file, so nothing is lost
HEAD_N, TAIL_N = 5000, 2300  # the end is kept too: a command says its verdict last
# The wake page and his words print whole: the page keeps its own budget, and his messages are never cut.
WHOLE = re.compile(r"seat_restart\.py\s+(?:wake|words|last-reply)\b(?!.*--full)|handoff\.py\s+--wake\b")


def _names(folder, md=False):
    """-> the skill names in a folder: a folder with a SKILL.md, or (md) a command file. An absent folder has none."""
    try:
        got = sorted(os.listdir(folder))
    except OSError:
        return []
    if md:
        return [n[:-3] for n in got if n.endswith(".md")]
    return [n for n in got if os.path.isfile(os.path.join(folder, n, "SKILL.md"))]


def _folders(folder):
    try:
        return [os.path.join(folder, n) for n in sorted(os.listdir(folder)) if os.path.isdir(os.path.join(folder, n))]
    except OSError:
        return []


def _already_set(repo, config_dir):
    """-> the skills that a settings file sets already. This window's file outranks those files, and `off` there must not
    become `user-invocable-only` here."""
    out = set()
    for path in (os.path.join(config_dir, "settings.json"), os.path.join(repo, ".claude", "settings.json"),
                 os.path.join(repo, ".claude", "settings.local.json")):
        try:
            with open(path, encoding="utf-8") as f:
                out |= set((json.load(f).get("skillOverrides") or {}))
        except (OSError, ValueError, AttributeError):
            continue
    return out


def settings(repo=REPO, config_dir=None):
    """-> the settings of this window, from the skills that stand on this machine now: a new skill is hidden at the next
    start until KEEP_SKILLS names it."""
    config_dir = config_dir or os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    names = set(BUNDLED) | set(_names(os.path.join(config_dir, "skills")))
    names |= set(_names(os.path.join(repo, ".claude", "skills")))
    names |= set(_names(os.path.join(repo, ".claude", "commands"), md=True))
    for d in _folders(os.path.join(config_dir, "skills", "synced")):
        names |= {"anthropic-skills:" + n for n in _names(d)}
    hide = names - KEEP_SKILLS - _already_set(repo, config_dir)
    # skillOverrides does not reach a plugin's skill: a plugin that holds skills and no tool server or hook is off here
    plugins = {}
    for d in _folders(os.path.join(config_dir, "plugins", "synced")):
        for p in _folders(d):
            has = set(os.listdir(p))
            if "skills" in has and not has & {".mcp.json", "hooks"}:
                plugins[os.path.basename(p) + "@synced"] = False
    cap = 'python3 "%s" cap' % os.path.join(repo, "src", "RimMandrake", "rimflow", "conductor_window.py")
    return {"permissions": {"deny": list(DROP_TOOLS)},
            "skillOverrides": {n: "user-invocable-only" for n in sorted(hide)},
            "enabledPlugins": plugins,
            "hooks": {"PostToolUse": [{"matcher": "Bash", "hooks": [
                # budget: danger=a hung hook holds the window's turn; longest=0.1s, evidence=measured 2026-12-22
                {"type": "command", "command": cap, "timeout": 30}]}]}}


def settings_path():
    sys.path.insert(0, HERE)
    import doorbell
    return os.path.join(doorbell.state_dir(), "conductor_window.settings.json")


def write_settings(path=None, **kw):
    path = path or settings_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(settings(**kw), f, indent=1)
    os.replace(tmp, path)
    return path


def out_dir():
    """The seat's own temp folder: its files age out after three days (claude_bounded.sh, header)."""
    return os.path.join(os.environ.get("TMPDIR") or os.path.expanduser("~/.seat-tmp/BENCH"), "bash_out")


def cap(event, folder=None):
    """-> the hook's answer for one Bash result, or None to leave the result as it is: a short one, one Claude Code already
    put in a file, a wake page, or one whose file could not be written (a long result beats a lost one)."""
    r = event.get("tool_response")
    if not isinstance(r, dict) or r.get("isImage") or r.get("persistedOutputPath"):
        return None
    if WHOLE.search(str((event.get("tool_input") or {}).get("command") or "")):
        return None
    out, err = r.get("stdout") or "", r.get("stderr") or ""
    text = out + ("\n" + err if err else "")
    if len(text) <= OUTPUT_CAP:
        return None
    folder = folder or out_dir()
    path = os.path.join(folder, "%s.txt" % re.sub(r"\W", "_", str(event.get("tool_use_id") or os.getpid())))
    try:
        os.makedirs(folder, exist_ok=True)
        with open(path, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write(text)
    except (OSError, UnicodeError):
        return None
    head, tail = text[:HEAD_N], text[-TAIL_N:]
    head = head[:head.rfind("\n") + 1] or head if "\n" in head[HEAD_N // 2:] else head      # end on a whole line
    tail = tail[tail.find("\n") + 1:] if "\n" in tail[:TAIL_N // 2] else tail
    said = ("\n[%d of %d characters are left out here (conductor_window.py). The whole output is in %s : read the part you "
            "need with Read, grep or sed -n.]\n" % (len(text) - len(head) - len(tail), len(text), path))
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                   "updatedToolOutput": dict(r, stdout=head.rstrip("\n") + said + tail, stderr="")}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("verb", choices=("settings", "cap"))
    if ap.parse_args(argv).verb == "settings":
        print(write_settings())
        return 0
    try:
        got = cap(json.load(sys.stdin))
    except Exception as e:  # noqa: BLE001 - a hook never costs the window a result: said on stderr, the result stands
        sys.stderr.write("conductor_window cap: %s: %s\n" % (type(e).__name__, e))
        return 0
    if got:
        print(json.dumps(got))
    return 0


if __name__ == "__main__":
    sys.exit(main())
