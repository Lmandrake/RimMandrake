#!/usr/bin/env python3
"""sitting_step.py - the sitting stepper: load a mod's saved test scene, say what is about to be tested, run the scene's
checks as the pipeline runs them, one named step at a time, and end PAUSED in place (the user's order of 2026-12-14).

    python3 src/RimMandrake/Utils/sitting_step.py list  <Mod> [--no-remote]
    python3 src/RimMandrake/Utils/sitting_step.py load  <Mod> <scene> --game <G> [--with-owner "<his words>"]
    python3 src/RimMandrake/Utils/sitting_step.py run   <Mod> <scene> --game <G> [--step] [--with-owner "<his words>"]
    python3 src/RimMandrake/Utils/sitting_step.py next  <Mod> <scene> --game <G> [--with-owner "<his words>"]
    python3 src/RimMandrake/Utils/sitting_step.py time  <Mod> <scene> --game <G> pause|1|2|3
    python3 src/RimMandrake/Utils/sitting_step.py reset <Mod> <scene> --game <G> [--with-owner "<his words>"]

<scene> is a keeper save name (SITTING_<Mod>_<n>_<scenario>[_<scene>], GSS_SITTING_<n>_... for Gimme Some Slack), its
part after the prefix, or its scene part (`switch_light`). `run --step` runs one step and ends paused; `next` runs the
next one. `run` and `next` never load: only `load` and `reset` do. Each step appends one line to
Transient/sitting/<Mod>/<save>.md. The checks run by the command that design/concepts/<Mod>/version/test_table.json
names, through `game_lock.py run` (the pipeline's aim and lock).

Exit codes: 0 every step read PASS (load: the scene stands, paused, in view) · 1 a step read FAIL · 2 a step read
UNMEASURED or CANNOT LOOK, or the tool could not look · 3 refused (an unknown scene, a held game, a missing mod).

Page: design/specs/2026-12-14-sitting-stepper/boundary.md. Tests: selftest_sitting_step.py (a fake driver).
"""
import argparse
import datetime
import glob
import json
import os
import re
import shlex
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(os.path.dirname(HERE), "rimflow")
for _p in (HERE, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)

GAME_LOCK = os.path.join(RIMFLOW, "game_lock.py")
# play zoom: the live-review skill's pawn zoom, 14-18 (rootSize 11 draws a forbidden icon full-screen, 24 is ~149 cells)
PLAY_ZOOM = 18
# the pause check: two tick reads this far apart, as walk_stage.py's pause check
PAUSE_GAP_S = 2.0
PASS, FAIL, UNMEASURED, CANNOT = "PASS", "FAIL", "UNMEASURED", "CANNOT LOOK"
EXIT = {PASS: 0, FAIL: 1, UNMEASURED: 2, CANNOT: 2, "REFUSED": 3}
EXIT_VERDICT = {0: (PASS, "exit 0"),
                1: (FAIL, "exit 1: the runner reads not every row PASS; its rows are in the output above"),
                2: (UNMEASURED, "exit 2: the runner refused or could not look"),
                3: (CANNOT, "exit 3: the runner refused before its run (a proof build or a REFUSED line)")}
STATUS_RE = re.compile(r"(?<![A-Za-z_])(PASS|FAIL|UNMEASURED|MISSING)(?![A-Za-z_])")
# what a pipeline command does to the scene, where the stepper has read it; any other command is printed as not read
GRAIN = ((re.compile(r"scene_runner\.py|knockback_runner\.py"),
          "saves before and reloads after its run (scene_runner.py docstring): the scene is NOT left as the test left it"),
         (re.compile(r"range_live\.py\s+visit"),
          "loads the saved range itself and reads its saved bays (design/specs/2026-12-10-quiet-range/boundary.md)"),
         (re.compile(r"proof_all\.py"),
          "loads the clean saved site itself and runs the named block on it: the map in view is NOT the one whose rows it reads"))
GRAIN_UNREAD = "stages, acts and reads inside one pipeline command; what it does to the map is not read by the stepper"
# one row of a runner's table: `<id> <STATUS> ...` or `<STATUS> <id> ...` (the status word is a whole word)
ROWS_OF_RE = re.compile(r"^ROWS_OF (\S+) (PASS|FAIL|UNMEASURED)\b")
ROW_LINE_RE = re.compile(r"^\s*(?:[A-Za-z][\w.*-]*\s+(PASS|FAIL|UNMEASURED|COULD NOT LOOK|MISSING)\b|(PASS|FAIL|UNMEASURED|COULD NOT LOOK|MISSING)\s+[A-Za-z0-9_])")
WINDOWS_PYTHON_RE = re.compile(r"Re-run under Windows Python:\s+python\.exe\s+(.+)")
INTERPRETERS = ("python3", "python", "python.exe", "py")
PLACEHOLDER_RE = re.compile(r"<(free[ -]game|game|G|Game)>")
REMOTE = {"archmagi": "mandrake@stevedesktop-wsl", "stevedesktop": "mandrake@archmagi-wsl"}


def remote_dirs():
    """-> the shell globs of the other machine's Saves folders: its named games' (the instances root, the same path on
    both machines) and its first game's (this machine's Saves path from game_paths, with any Windows user)."""
    import game_paths
    saves = re.sub(r"^(/mnt/[a-z]/Users/)[^/]+/", r"\1*/", game_paths.win_to_wsl(game_paths.SAVES))
    head, _, tail = saves.partition("/Users/*/")
    return ("/mnt/d/ClaudeWork/rimmandrake/instances/*/Saves",
            head + "/Users/*/" + "/".join(shlex.quote(x) for x in tail.split("/")))
LS_OK = "SITTING-LS-OK"


class Refusal(Exception):
    """The call was wrong or the game is not ours: nothing was changed; the text says the repair."""


# ---------------------------------------------------------------------------------------------------------------------
# the plan, read offline
# ---------------------------------------------------------------------------------------------------------------------

def read_plan(root, mod):
    """-> {"scenarios": [{name, runs, bars, pass, fail}], "tests": {check: test}} of the mod's version."""
    import live_plan
    vdir = os.path.join(root, "design", "concepts", mod, "version")
    try:
        with open(os.path.join(vdir, "live_plan.md"), encoding="utf-8") as f:
            plan = live_plan.parse(f.read())
    except OSError as e:
        raise Refusal("no live plan for %s (%s): the stepper reads the scenarios from it" % (mod, e))
    try:
        with open(os.path.join(vdir, "test_table.json"), encoding="utf-8") as f:
            tests = json.load(f).get("tests") or {}
    except (OSError, ValueError) as e:
        raise Refusal("no readable test table for %s (%s): the stepper reads each check's command from it" % (mod, e))
    # version/sitting_steps.json (optional, written by the mod's own tool): for a save whose scene part is a key of "parts",
    # the checks and commands of that part replace the test table's (a block keeper of a dense proof has no command of its own)
    try:
        with open(os.path.join(vdir, "sitting_steps.json"), encoding="utf-8") as f:
            parts = json.load(f).get("parts") or {}
    except OSError:
        parts = {}
    except ValueError as e:
        raise Refusal("version/sitting_steps.json of %s does not parse (%s): REPAIR: rewrite it with the mod's own tool "
                      "(its `doc` line names it)" % (mod, e))
    return {"scenarios": plan.get("scenarios") or [], "tests": tests, "parts": parts}


def save_prefixes(mod):
    return ["SITTING_%s_" % mod] + (["GSS_SITTING_"] if mod == "GimmeSomeSlack" else [])


def parse_save(mod, name, scenario_names):
    """-> {save, n, scenario, part, after} for a keeper save name of `mod`, or None. The scenario is the longest scenario
    name that the rest begins with; part is what follows it ('' for the scenario's own save)."""
    for pre in save_prefixes(mod):
        if not name.startswith(pre):
            continue
        rest = name[len(pre):]
        m = re.match(r"(\d+)_(.*)$", rest)
        if not m:
            return None
        n, rest = int(m.group(1)), m.group(2)
        after = rest.endswith("_AFTER")
        if after:
            rest = rest[:-len("_AFTER")]
        for sc in sorted(scenario_names, key=len, reverse=True):
            if rest == sc or rest.startswith(sc + "_"):
                return {"save": name, "n": n, "scenario": sc, "part": rest[len(sc) + 1:].lstrip("_"), "after": after}
        return None
    return None


def _stem(command):
    m = re.search(r"([A-Za-z0-9_]+)\.py\b", str(command or "").replace("\\", "/"))
    return m.group(1) if m else None


def pick_checks(part, runs, tests):
    """-> (checks, how): the checks of a scenario (`runs`) that the save's scene part names. A part that names none
    gives every check of the scenario, and `how` says so."""
    if not part:
        return list(runs), "the scenario's save: every check of the scenario"
    p = part.lower()
    for want, how in ((lambda c: c.lower() in (p, "sc_" + p), "the check it names"),
                      (lambda c: c.lower().startswith(p) or c.lower().startswith("sc_" + p), "the check whose id starts with it"),
                      (lambda c: p.startswith(c.lower()[3:] if c.lower().startswith("sc_") else c.lower()),
                       "the check whose id it starts with"),
                      (lambda c: _stem((tests.get(c) or {}).get("command")) and p.startswith(
                          _stem((tests.get(c) or {}).get("command")).lower()), "the checks of the command it names"),
                      (lambda c: set(p.split("_")) <= set(c.lower().split("_")), "the check holding each word of it"),
                      (lambda c: set(w for w in c.lower().split("_") if w != "sc") <= set(p.split("_")),
                       "the check whose words it holds")):
        got = [c for c in runs if want(c)]
        if got:
            return got, how
    return list(runs), "the scene part %r names no check: every check of the scenario" % part


def normalize_command(text, game, entry=None, root=REPO, out_base=None, out_dir=None):
    """-> (argv or None, note): the pipeline's command as the test table writes it, made runnable: a trailing note in
    brackets dropped, `<free game>` made the game, an output placeholder (`<json>`, `<out.json>`, `<out dir>`, `<stamp>`)
    made a path under `out_base`, backslashes made slashes, and a bare
    script given its `--scene <entry>` when the script takes the entry by that flag. None when it is not a command, or
    when it would run the script's offline tier (the script has a --live flag that the command does not pass)."""
    t = str(text or "").strip()
    if not t:
        return None, "the test table names no command"
    if t.startswith("bridge:"):
        return None, "the test table names a bridge function (%s), not a command that runs" % t
    note = ""
    m = re.search(r"\s+\(([^()]*)\)\s*(;[^()]*)?$", t)     # a bracket note, and a `; clause` after it (prose, never an argument)
    if m:
        note, t = "; ".join(x.strip(" ;") for x in (m.group(1), m.group(2) or "") if x.strip(" ;")), t[:m.start()].strip()
    t = PLACEHOLDER_RE.sub(game, t).replace("\\", "/")
    if out_base:
        base = out_base.replace("\\", "/")
        t = t.replace("<out dir>", (out_dir or base + "_out").replace("\\", "/"))
        t = re.sub(r"<(?:json|out\.json|out)>", base + ".json", t)
        t = re.sub(r"<captures\.json>", base + "_captures.json", t)
        t = t.replace("<stamp>", time.strftime("%Y%m%dT%H%M%S"))
    left = re.search(r"<[^>]+>", t)
    if left:
        return None, "the command holds a placeholder %s that the stepper cannot fill: %s" % (left.group(0), t)
    try:
        argv = shlex.split(t)
    except ValueError as e:
        return None, "the command does not parse (%s): %s" % (e, t)
    if not argv or os.path.basename(argv[0]) not in INTERPRETERS:
        return None, "the test table names `%s`, not a command that runs the check" % t
    if len(argv) == 2 and argv[1].endswith(".py"):
        try:
            src = open(os.path.join(root, argv[1]), encoding="utf-8").read()
        except OSError:
            src = ""
        takes = lambda flag: re.search(r"add_argument\(\s*['\"]%s['\"]" % re.escape(flag), src)  # noqa: E731
        if entry and takes("--scene") and re.search(r"['\"]%s['\"]" % re.escape(entry), src):
            argv = argv + ["--scene", entry]
            note = "; ".join(x for x in (note, "the stepper added `--scene %s`: the table names the script and its entry "
                                         "%s, and the script runs one scene by that flag" % (entry, entry)) if x)
        elif takes("--live"):
            return None, ("`%s` with no flag runs the script's offline tier (it takes --live), not the live check%s" % (
                " ".join(argv), "; the table's entry is %s" % entry if entry else ""))
    return argv, note


def grain_of(command_text):
    for rx, why in GRAIN:
        if rx.search(str(command_text or "")):
            return why
    return GRAIN_UNREAD


def range_scenes(root, mod):
    """-> the scene names of the mod's quiet range (design/concepts/<Mod>/version/range.json), or [] with none."""
    try:
        with open(os.path.join(root, "design", "concepts", mod, "version", "range.json"), encoding="utf-8") as f:
            return [x.get("name") for x in (json.load(f).get("scenes") or []) if isinstance(x, dict)]
    except (OSError, ValueError, AttributeError):
        return []


def command_groups(checks, tests, game, root=REPO, out_base=None, range_visit=None):
    """-> one group per distinct pipeline command of `checks`, in their order: {text, argv, note, grain, checks}.
    `range_visit` (mod, scenario): a check with no runnable command runs by the range visit of its scenario, the
    pipeline's live path for a mod with a quiet range."""
    groups, by = [], {}
    for c in checks:
        t = tests.get(c) or {}
        text = str(t.get("command") or "").strip()
        argv, note = normalize_command(text, game, t.get("entry") if isinstance(t.get("entry"), str) else None, root,
                                       "%s_%s" % (out_base, c) if out_base else None, out_dir=out_base)
        if argv is None and range_visit:
            note = "the stepper runs the range visit of scenario %s: %s" % (range_visit[1], note)
            text = "python3 src/RimMandrake/Utils/range_live.py visit %s --game %s --scene %s" % (range_visit[0], game,
                                                                                               range_visit[1])
            argv = shlex.split(text)
        key = " ".join(argv) if argv else "%s::%s" % (c, text)
        if key not in by:
            by[key] = {"text": text, "argv": argv, "note": note, "grain": grain_of(text) if argv else note, "checks": []}
            groups.append(by[key])
        by[key]["checks"].append(c)
        if argv and range_visit and argv[1:3] == ["src/RimMandrake/Utils/range_live.py", "visit"]:
            by[key]["grain"] = grain_of(text)
    return groups


def bars_of(checks, tests, scenario):
    out = []
    for c in checks:
        b = (tests.get(c) or {}).get("for_bar")
        for x in (b if isinstance(b, list) else [b] if b else []):
            if x not in out:
                out.append(x)
    return out or list(scenario.get("bars") or [])


# ---------------------------------------------------------------------------------------------------------------------
# saves and places
# ---------------------------------------------------------------------------------------------------------------------

def local_save_dirs():
    """-> [(game name, Saves folder)] of the games on this machine, with what could not be read."""
    import game_instance as gi
    import game_names
    out, blind = [], []
    for name in game_names.known().split(", "):
        try:
            letter = gi.check_name(name)
        except Exception:  # noqa: BLE001 - another machine's game
            continue
        try:
            d = gi.a_saves_dir() if letter == gi.DEFAULT else os.path.join(gi.data_dir(letter), "Saves")
            out.append((name, d))
        except Exception as e:  # noqa: BLE001 - said, never read as "no save"
            blind.append("%s: %s" % (name, e))
    return out, blind


def find_saves(mod, dirs, remote_lines=None):
    """-> {save name: [(where, path)]} for every keeper save of the mod in `dirs` [(game, folder)] and in `remote_lines`
    [(where, path)] (the other machine's listing)."""
    found = {}
    pres = tuple(save_prefixes(mod))
    for where, d in dirs:
        for p in glob.glob(os.path.join(glob.escape(d), "*.rws")):
            n = os.path.basename(p)[:-4]
            if n.startswith(pres):
                found.setdefault(n, []).append((where, p))
    for where, p in remote_lines or []:
        n = os.path.basename(p)[:-4]
        if n.startswith(pres) and p.endswith(".rws"):
            found.setdefault(n, []).append((where, p))
    return found


def remote_listing(run=subprocess.run):
    """-> ([(where, path)], blind or None): the keeper saves of the other machine's games, over ssh."""
    import game_names
    host = REMOTE.get(game_names.machine())
    if not host:
        return [], "no other machine is known from %s" % game_names.machine()
    script = "for d in %s; do [ -d \"$d\" ] && ls \"$d\" | grep '\\.rws$' | sed \"s|^|$d/|\"; done; echo %s" % (
        " ".join(remote_dirs()), LS_OK)
    try:
        # budget: danger=an ssh that never answers holds `list`; longest=1.4 s (Archmagi to SteveDesktop, 2026-12-14)
        r = run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", host, script], capture_output=True, text=True,
                timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        return [], "%s: %s" % (host, e)
    lines = r.stdout.splitlines()
    if not lines or lines[-1].strip() != LS_OK:
        return [], "%s gave no complete listing (exit %s): %s" % (host, r.returncode, (r.stderr or "").strip())
    other = "stevedesktop" if "steve" in host else "archmagi"
    out = []
    for line in lines[:-1]:
        m = re.search(r"/instances/([a-z])/Saves/", line)
        where = "%s %s" % (other, game_names.show(m.group(1), other) if m else game_names.show("a", other))
        out.append((where, line.strip()))
    return out, None


CAM_RE = re.compile(r"<rememberedCameraPos>\s*<rootPos>\(\s*([-\d.]+)\s*,\s*[-\d.]+\s*,\s*([-\d.]+)\s*\)</rootPos>\s*"
                    r"<rootSize>\s*([\d.]+)\s*</rootSize>")


def save_camera(path):
    """-> (x, z, rootSize) of the camera the save remembers (its first map), or None when the file has none."""
    try:
        with open(path, "rb") as f:
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return None
    m = CAM_RE.search(text)
    if not m:
        return None
    return int(float(m.group(1))), int(float(m.group(2))), float(m.group(3))


def save_mods(path):
    import walk_stage
    return walk_stage.save_mods(path)


def page_place(root, save):
    """-> the place cell of a staging page's table row that names `save` (design/RimMandrake/*scene_sitting*.md), or None."""
    for page in sorted(glob.glob(os.path.join(root, "design", "RimMandrake", "*scene_sitting*.md"))):
        try:
            lines = open(page, encoding="utf-8").read().splitlines()
        except OSError:
            continue
        head = None
        for line in lines:
            if not line.startswith("|"):
                head = None
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if head is None:
                head = [c.lower() for c in cells]
                continue
            if save in line and not set(line) <= set("|-: "):
                for i, h in enumerate(head):
                    if i < len(cells) and any(w in h for w in ("where", "place", "builds")):
                        return "%s (%s)" % (cells[i], os.path.basename(page))
    return None


def log_path(root, mod, save):
    return os.path.join(root, "Transient", "sitting", mod, save + ".md")


def state_path(root, mod, save):
    return os.path.join(root, "Transient", "sitting", mod, save + ".state.json")


def last_result(root, mod, save):
    try:
        lines = [x for x in open(log_path(root, mod, save), encoding="utf-8").read().splitlines() if x.startswith("| 20")]
    except OSError:
        return "no result recorded"
    return lines[-1].strip("| ").replace(" | ", "; ") if lines else "no result recorded"


# ---------------------------------------------------------------------------------------------------------------------
# the scene rows: list, and the one row a command acts on
# ---------------------------------------------------------------------------------------------------------------------

def rows(root, mod, plan, saves, game="<G>"):
    """-> one row per keeper save of the mod (the AFTER twin beside its scene), and one row per scenario with none."""
    names = [s["name"] for s in plan["scenarios"]]
    by_sc = {s["name"]: s for s in plan["scenarios"]}
    parsed = [p for p in (parse_save(mod, n, names) for n in sorted(saves)) if p]
    afters = {(p["scenario"], p["part"]) for p in parsed if p["after"]}
    ranged = set(range_scenes(root, mod))
    out = []
    for sc in plan["scenarios"]:
        mine = sorted((p for p in parsed if p["scenario"] == sc["name"] and not p["after"]), key=lambda p: (p["n"], p["part"]))
        for p in mine:
            tests = plan["tests"]
            part = (plan.get("parts") or {}).get(p["part"])
            if part:
                checks = [c for c in sc.get("runs") or [] if c in part]
                how = "the checks whose rows block %s makes (version/sitting_steps.json)" % p["part"][len("proof_all_"):]
                tests = dict(tests, **{c: dict(tests.get(c) or {}, command=part[c]) for c in checks})
            else:
                checks, how = pick_checks(p["part"], sc.get("runs") or [], tests)
            out.append(dict(p, scenario_row=by_sc[p["scenario"]], checks=checks, pick=how,
                            bars=bars_of(checks, tests, sc), where=saves[p["save"]],
                            after_twin=(p["scenario"], p["part"]) in afters,
                            groups=command_groups(checks, tests, game, root,
                                                  "Transient/sitting/%s/o" % mod,
                                                  (mod, p["scenario"]) if p["scenario"] in ranged else None)))
        if not mine:
            out.append({"save": None, "scenario": sc["name"], "scenario_row": sc, "checks": list(sc.get("runs") or []),
                        "bars": list(sc.get("bars") or []), "where": [], "groups": [],
                        "afters_only": sorted(p["save"] for p in parsed if p["scenario"] == sc["name"])})
    return out


def resolve(root, mod, scene, plan, saves, game):
    """-> the one row whose save `scene` names (a whole name, its part after the prefix, or its scene part)."""
    rs = [r for r in rows(root, mod, plan, saves, game) if r["save"]]
    s = scene.strip()
    for test in (lambda r: r["save"] == s,
                 lambda r: any(r["save"] == pre + s for pre in save_prefixes(mod)),
                 lambda r: r["part"] == s or ("sc_" + r["part"]) == s or r["part"] == "sc_" + s,
                 lambda r: not r["part"] and r["scenario"] == s):
        got = [r for r in rs if test(r)]
        if len(got) == 1:
            return got[0]
        if len(got) > 1:
            raise Refusal("%r fits %d saves of %s: %s. Name one save." % (scene, len(got), mod,
                                                                         ", ".join(r["save"] for r in got)))
    raise Refusal("no keeper save of %s is named %r. `sitting_step.py list %s` lists them." % (mod, scene, mod))


def print_list(mod, rs, blind, say=print, root=REPO):
    say("Keeper saves of %s (sitting_step.py; one row each)" % mod)
    for b in blind:
        say("  COULD NOT LOOK: %s" % b)
    for r in rs:
        if not r["save"]:
            say("- scenario %s: no keeper save found%s. Checks %s; bars %s" % (
                r["scenario"], " (only its AFTER saves: %s)" % ", ".join(r["afters_only"]) if r.get("afters_only") else "",
                ", ".join(r["checks"]) or "none", ", ".join(r["bars"]) or "none"))
            continue
        place = page_place(root, r["save"]) or "the camera the save remembers (read at load)"
        say("- %s%s" % (r["save"], "  (+ _AFTER twin)" if r.get("after_twin") else ""))
        say("    scenario %s; on %s" % (r["scenario"], "; ".join(w for w, _p in r["where"])))
        say("    checks: %s (%s)" % (", ".join(r["checks"]) or "none", r["pick"]))
        say("    bars: %s" % (", ".join(r["bars"]) or "none"))
        say("    place: %s" % place)
        for g in r["groups"]:
            say("    step `%s` for %s: %s" % (" ".join(g["argv"]) if g["argv"] else "(no command)",
                                             ", ".join(g["checks"]), g["grain"]))
        say("    last result: %s" % last_result(root, mod, r["save"]))
    return 0


# ---------------------------------------------------------------------------------------------------------------------
# the driver: the game, the clock, the commands (a fake one in the selftest)
# ---------------------------------------------------------------------------------------------------------------------

class CallError(Exception):
    pass


class RealDriver(object):
    """The named game of this machine through scene_world's bridge (the relay from WSL), its lock through game_lock."""

    def __init__(self, game):
        import game_instance as gi
        import game_names
        try:
            self.letter = gi.check_name(game)
        except Exception as e:  # noqa: BLE001
            raise Refusal("%s. A game of the other machine is driven there: run the stepper on it through "
                          "machine_route.py's route." % e)
        self.game = game_names.show(self.letter)
        self.gi, self.B = gi, None

    def call(self, tool, **kw):
        import scene_world
        try:
            if self.B is None:
                self.B = scene_world.bridge(self.letter)
            return self.B.call(tool, kw) or {}
        except Exception as e:  # noqa: BLE001 - every bridge failure is one CallError, said with its cause
            self.close()
            raise CallError("%s: %s: %s" % (tool, type(e).__name__, e))

    def claim(self, purpose, with_owner=None):
        import game_lock
        r = game_lock.claim(self.letter, purpose, with_owner=with_owner)
        return r["ok"], r["line"]

    def saves_dir(self):
        return self.gi.a_saves_dir() if self.letter == self.gi.DEFAULT else os.path.join(self.gi.data_dir(self.letter), "Saves")

    def fetch(self, src_where, src, dst):
        """Copy a save to `dst`: a local file by copy, the other machine's by ssh cat."""
        import shutil
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(src):
            shutil.copy2(src, dst)
            return
        import game_names
        host = REMOTE.get(game_names.machine())
        tmp = dst + ".part"
        with open(tmp, "wb") as f:
            # budget: danger=a stalled copy holds the load; a 7 MB save took under 5 s over Tailscale (2026-12-14)
            r = subprocess.run(["ssh", "-o", "BatchMode=yes", host, "cat " + shlex.quote(src)], stdout=f,
                               stderr=subprocess.PIPE, timeout=600)
        if r.returncode != 0:
            os.remove(tmp)
            raise CallError("ssh cat %s on %s: exit %s: %s" % (src, host, r.returncode, r.stderr.decode(errors="replace").strip()))
        os.replace(tmp, dst)

    def answer_windows(self):
        import walk_stage
        return walk_stage.answer_load_windows(lambda tool, **kw: self.call(tool, **kw))

    def command(self, argv, purpose, with_owner=None, say=print):
        """Run a pipeline command under `game_lock.py run` (its aim and lock), its output printed as it comes."""
        full = [sys.executable, GAME_LOCK, "run", self.game, "--for", purpose]
        if with_owner:
            full += ["--with-owner", with_owner]
        full += ["--"] + list(argv)
        out = []
        try:
            P = subprocess.Popen(full, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                 errors="replace")
        except OSError as e:
            return 127, "could not start: %s" % e
        for line in P.stdout:
            out.append(line.rstrip("\n"))
            say("    | " + line.rstrip("\n"))
        return P.wait(), "\n".join(out)

    def now(self):
        return time.monotonic()

    def sleep(self, s):
        time.sleep(s)

    def clock(self):
        return pacific_clock()

    def close(self):
        if self.B is not None:
            try:
                self.B.close()
            except Exception:  # noqa: BLE001
                pass
            self.B = None


def pacific_clock(now=None):
    try:
        from zoneinfo import ZoneInfo
        t = datetime.datetime.now(ZoneInfo("America/Los_Angeles")) if now is None else now
        return t.strftime("%-I:%M:%S %p %Z")
    except Exception:  # noqa: BLE001 - no zone database: UTC, named as UTC
        return datetime.datetime.utcnow().strftime("%H:%M:%S UTC")


# ---------------------------------------------------------------------------------------------------------------------
# the acts on the game
# ---------------------------------------------------------------------------------------------------------------------

def game_state(drv):
    """-> {tick, paused, save, epoch, state} as the game answers; a value that could not be read is None."""
    out = {"tick": None, "paused": None, "save": None, "epoch": None, "state": None}
    try:
        gi = drv.call("rimworld/get_game_info")
        out["tick"], out["paused"] = gi.get("ticksGame"), gi.get("isPaused")
    except CallError as e:
        out["why"] = str(e)
    try:
        hs = drv.call("jawa/companion_handshake").get("game") or {}
        out["save"], out["epoch"], out["state"] = hs.get("save"), hs.get("epoch"), hs.get("programState")
    except CallError as e:
        out["why"] = str(e)
    return out


def time_act(drv, act, say):
    """The tool's own act on the clock: 'pause', or a speed 1..3. One printed line: the act, the tick, the Pacific clock
    and the readback (two tick reads PAUSE_GAP_S apart). -> {act, tick, held, line}."""
    try:
        if act == "pause":
            drv.call("rimworld/pause_game", pause=True)
        else:
            drv.call("rimworld/set_time_speed", speed=int(act))
        a = drv.call("rimworld/get_game_info").get("ticksGame")
        drv.sleep(PAUSE_GAP_S)
        b = drv.call("rimworld/get_game_info").get("ticksGame")
    except CallError as e:
        line = "TIME %s at %s: COULD NOT LOOK: %s" % (act, drv.clock(), e)
        say(line)
        return {"act": act, "tick": None, "held": None, "line": line}
    if a is None or b is None:
        held, rb = None, "the tick could not be read (%s, %s)" % (a, b)
    elif act == "pause":
        held = a == b
        rb = "held: tick %s -> %s over %.0f s" % (a, b, PAUSE_GAP_S) if held else \
            "NOT HELD: tick %s -> %s over %.0f s" % (a, b, PAUSE_GAP_S)
    else:
        held = b > a
        rb = "running: tick %s -> %s over %.0f s" % (a, b, PAUSE_GAP_S) if held else \
            "NOT RUNNING: tick %s -> %s over %.0f s" % (a, b, PAUSE_GAP_S)
    line = "TIME %s at tick %s, %s: %s" % ("pause" if act == "pause" else "speed %s" % act, b, drv.clock(), rb)
    say(line)
    return {"act": act, "tick": b, "held": held, "line": line}


def camera_to(drv, place, say):
    """Put the camera on `place` (x, z) at play zoom. Return the failure line if placement cannot be verified."""
    if not place:
        line = "CAMERA: no place known; the camera stays where the save put it"
        say(line)
        return line
    x, z = place[0], place[1]
    try:
        try:
            drv.call("jawa/world_view", show=False)
        except CallError:
            pass                                    # an older companion: the jump below still says where it is
        drv.call("rimworld/jump_camera_to_cell", x=x, z=z)
        drv.call("rimworld/set_camera_zoom", rootSize=PLAY_ZOOM)
        cs = drv.call("rimworld/get_camera_state")
    except CallError as e:
        line = "CAMERA: COULD NOT LOOK: %s" % e
        say(line)
        return line
    vr = cs.get("viewRect") or {}
    line = "CAMERA on cell (%s, %s) at zoom %s; readback %s" % (
        x, z, PLAY_ZOOM, ("view %sx%s cells" % (vr.get("width"), vr.get("height"))) if vr else json.dumps(cs))
    say(line)
    return None


def say_claims(row, tests, say):
    sc = row["scenario_row"]
    say("ABOUT TO BE TESTED: scenario %s, save %s" % (row["scenario"], row["save"]))
    say("  The scenario's PASS reading: %s" % (sc.get("pass") or "none written"))
    say("  The scenario's FAIL reading: %s" % (sc.get("fail") or "none written"))
    for c in row["checks"]:
        t = tests.get(c) or {}
        say("  - %s (bar %s): what the player should see: %s" % (
            c, ", ".join(bars_of([c], tests, {})) or "of the scenario", t.get("observes") or "no observation written"))


# ---------------------------------------------------------------------------------------------------------------------
# load
# ---------------------------------------------------------------------------------------------------------------------

def norm_pid(p):
    p = str(p or "").strip().lower()
    return p[:-len("_steam")] if p.endswith("_steam") else p


def load(drv, root, mod, row, tests, with_owner=None, say=print, verb="load"):
    """Load the scene's save, pause, camera on the place, say the claims. -> exit code."""
    t0 = drv.now()
    parts = []

    def part(name, t):
        parts.append((name, drv.now() - t))

    save = row["save"]
    t = drv.now()
    ok, line = drv.claim("sitting_step %s %s" % (mod, save), with_owner)
    part("claim", t)
    if not ok:
        say("REFUSED: %s" % line)
        return EXIT["REFUSED"]
    t = drv.now()
    dst = os.path.join(drv.saves_dir(), save + ".rws")
    if not os.path.exists(dst):
        where, src = row["where"][0]
        try:
            drv.fetch(where, src, dst)
        except (CallError, OSError) as e:
            say("CANNOT LOOK: the save %s could not be copied from %s: %s" % (save, where, e))
            return EXIT[CANNOT]
        say("COPIED %s from %s to %s" % (save, where, drv.game))
    part("save copy", t)
    t = drv.now()
    want = save_mods(dst)
    try:
        rm = drv.call("jawa/running_mods", details=False).get("packageIds")
    except CallError as e:
        rm = None
        say("CANNOT LOOK: the running mod list: %s" % e)
        return EXIT[CANNOT]
    have = {norm_pid(m.get("packageId") if isinstance(m, dict) else m) for m in (rm or [])}
    if want is None or not rm:
        say("CANNOT LOOK: the mod list of the save (%s) or of the game (%s) could not be read" % (
            "read" if want is not None else "unread", "read" if rm else "unread"))
        return EXIT[CANNOT]
    missing = [m for m in want if norm_pid(m) not in have]
    part("mod check", t)
    if missing:
        say("REFUSED: %s lacks %d mod(s) that %s was saved with: %s. Set the list with the game down "
            "(python3 src/RimMandrake/Utils/modlist_swap.py --enable <mods> --apply, in that game's environment: "
            "game_instance.py env %s), then ./game --why \"sitting %s\" down, then up." % (
                drv.game, len(missing), save, ", ".join(missing), drv.game, mod))
        return EXIT["REFUSED"]
    t = drv.now()
    try:
        r = drv.call("rimworld/load_game_ready", saveName=save)
    except CallError as e:
        say("CANNOT LOOK: the load of %s: %s" % (save, e))
        return EXIT[CANNOT]
    part("load", t)
    if r.get("success") is False:
        say("CANNOT LOOK: load_game_ready %s refused: %s" % (save, r.get("message") or r.get("error")))
        return EXIT[CANNOT]
    t = drv.now()
    st = game_state(drv)
    if st["save"] != save or st["state"] != "Playing":
        say("CANNOT LOOK: after the load the bridge reads save %r in %s, not %s in Playing%s" % (
            st["save"], st["state"], save, " (%s)" % st["why"] if st.get("why") else ""))
        time_act(drv, "pause", say)
        return EXIT[CANNOT]
    try:
        answered, left = drv.answer_windows()
    except Exception as e:  # noqa: BLE001 - a window that could not be read is said, the load stands
        answered, left = [], ["the load windows could not be read: %s" % e]
    if answered:
        say("WINDOWS answered: %s" % "; ".join(answered))
    if left:
        say("WINDOWS left over the map: %s" % "; ".join(left))
    part("check", t)
    t = drv.now()
    p = time_act(drv, "pause", say)
    part("pause", t)
    t = drv.now()
    place = row.get("place") or save_camera(dst)
    camera_error = camera_to(drv, place, say)
    part("camera", t)
    t = drv.now()
    try:
        ps = drv.call("jawa/list_pawns", limit=2000).get("pawns")
        hostile = [x for x in ps if isinstance(x, dict) and x.get("hostile") and not x.get("dead")] if isinstance(ps, list) else None
    except CallError:
        hostile = None
    say("HOSTILES on the map: %s" % ("could not look" if hostile is None else len(hostile)))
    part("hostile read", t)
    say_claims(row, tests, say)
    total = drv.now() - t0
    say("SECONDS: %s; total %.1f s" % (
        ", ".join("%s %.1f" % (n, s) for n, s in parts), total))
    if camera_error:
        verdict, reading = CANNOT, camera_error
    elif not p["held"]:
        verdict, reading = UNMEASURED, p["line"]
    else:
        verdict, reading = PASS, "the scene stands in view at tick %s" % p["tick"]
    log(root, mod, save, drv.clock(), verb, reading, total, verdict)
    return EXIT[verdict]


# ---------------------------------------------------------------------------------------------------------------------
# run, step by step
# ---------------------------------------------------------------------------------------------------------------------

def steps_of(row):
    """-> the named steps of a scene's run: the check that the scene stands, then one per pipeline command."""
    out = [{"name": "the scene stands", "kind": "check",
            "call": "jawa/companion_handshake + rimworld/get_game_info",
            "expect": "the game holds save %s, in play, paused" % row["save"], "time": "none: reads only"}]
    for g in row["groups"]:
        ticks = re.search(r"--ticks\s+(\d+)", g["text"] or "")
        out.append({"name": "%s" % ", ".join(g["checks"]), "kind": "command", "argv": g["argv"], "text": g["text"],
                    "note": g["note"], "grain": g["grain"], "checks": g["checks"],
                    "expect": "each of %s reads PASS" % ", ".join(g["checks"]),
                    "time": ("the command runs the clock itself%s; the stepper reads the tick before and after and "
                             "pauses after" % (" (it asks for %s ticks)" % ticks.group(1) if ticks else ""))
                    if g["argv"] else "none: nothing runs"})
    return out


def verdict_of(rc, text, checks, argv):
    """-> (verdict, cause) of a command step: the output's lines that name a check with a status word; else the exit."""
    names = set(checks) | set(c[3:] for c in checks if c.startswith("sc_"))
    names |= set(a for a in (argv or []) if re.fullmatch(r"scene_[A-Za-z0-9_]+", a))
    for line in (text or "").splitlines():  # a runner's own ROWS_OF line (proof_all --rows-of) is its decision on that scene
        m = ROWS_OF_RE.match(line)
        if m and m.group(1) in checks:
            return {"PASS": PASS, "FAIL": FAIL}.get(m.group(2), UNMEASURED), line.strip()
    hits = []
    for line in (text or "").splitlines():
        if any(n and n in line for n in names):
            hits += [(w, line.strip()) for w in STATUS_RE.findall(line)]
    if hits:
        words = [w for w, _l in hits]
        if "FAIL" in words:
            return FAIL, next(l for w, l in hits if w == "FAIL")
        if all(w == "PASS" for w in words):
            return PASS, hits[-1][1]
        return UNMEASURED, next(l for w, l in hits if w != "PASS")
    # no line names the check: the rows that the output prints decide before the exit code does (a runner exits 1 when any row is
    # not PASS, an UNMEASURED judge-look row included, which is no FAIL)
    rows = [(m.group(1) or m.group(2), line.strip()) for line in (text or "").splitlines() for m in [ROW_LINE_RE.match(line)] if m]
    if any(w == "FAIL" for w, _l in rows):
        return FAIL, next(l for w, l in rows if w == "FAIL")
    if rows and rc == 1 and any(w != "PASS" for w, _l in rows):
        return UNMEASURED, ("exit 1 and no FAIL row: %s" % next(l for w, l in rows if w != "PASS"))
    if "Traceback (most recent call last)" in (text or ""):
        last = [x for x in (text or "").splitlines() if x.strip()][-1]
        return UNMEASURED, "the command raised: %s" % last.strip()
    v = EXIT_VERDICT.get(rc)
    return v if v else (UNMEASURED, "exit %s: the stepper has no meaning for it; read the output above" % rc)


def log(root, mod, save, clock, step, reading, seconds, verdict):
    p = log_path(root, mod, save)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    new = not os.path.exists(p)
    shown = str(reading).replace("|", "/").replace("\n", " ")[:400]  # cut-ok: a table row; the whole reading prints live
    with open(p, "a", encoding="utf-8") as f:
        if new:
            f.write("# Sitting steps of %s %s (sitting_step.py)\n\n| when | step | reading | seconds | verdict |\n"
                    "|---|---|---|---|---|\n" % (mod, save))
        f.write("| %s %s | %s | %s | %.1f | %s |\n" % (
            datetime.date.today().isoformat(), clock, step, shown,
            seconds, verdict))


def run_step(drv, root, mod, row, step, place, with_owner=None, say=print):
    """Run one step and return (verdict, cause, pause verified)."""
    say("")
    say("STEP %s" % step["name"])
    say("  does: %s" % (" ".join(step["argv"]) if step.get("argv") else step.get("call") or step.get("text") or "nothing"))
    if step.get("note"):
        say("  the table's note: %s" % step["note"])
    if step.get("grain"):
        say("  grain: %s" % step["grain"])
    say("  expects: %s" % step["expect"])
    say("  time: %s" % step["time"])
    t = drv.now()
    before = game_state(drv)
    if step["kind"] == "check":
        if before["save"] == row["save"] and before["state"] == "Playing":
            verdict, cause = PASS, "the game holds %s in play at tick %s" % (row["save"], before["tick"])
        else:
            verdict, cause = CANNOT, ("the game holds save %r (%s), not %s: load it first: python3 src/RimMandrake/Utils/"
                                      "sitting_step.py load %s %s --game %s" % (before["save"], before.get("why") or before["state"],
                                                                                row["save"], mod, row["save"], drv.game))
        camera_to(drv, place, say)
    elif not step.get("argv"):
        verdict, cause = CANNOT, step.get("note") or "no command"
    else:
        camera_to(drv, place, say)
        purpose = "sitting_step %s %s: %s" % (mod, row["save"], step["name"])
        rc, text = drv.command(step["argv"], purpose, with_owner, say)
        again = WINDOWS_PYTHON_RE.search(text or "")
        if again and step["argv"][0] != "python.exe":
            # a table command written `python3 ...` whose script reaches the bridge: rimbridge_client names the line that works
            # under WSL (the bridge binds Windows loopback). The refusal is no reading of the scene; run that line once.
            try:
                redo = ["python.exe"] + shlex.split(again.group(1))
            except ValueError:
                redo = None
            if redo:
                say("  the script asked for Windows Python: re-ran it under python.exe: %s" % " ".join(redo))
                rc, text = drv.command(redo, purpose, with_owner, say)
        verdict, cause = verdict_of(rc, text, step["checks"], step["argv"])
    p = time_act(drv, "pause", say)
    after = game_state(drv)
    secs = drv.now() - t
    moved = []
    if before.get("epoch") is not None and after.get("epoch") is not None and before["epoch"] != after["epoch"]:
        moved.append("the game's epoch moved %s -> %s: the command LOADED a map" % (before["epoch"], after["epoch"]))
    if before.get("save") and after.get("save") and before["save"] != after["save"]:
        moved.append("the save in play moved %s -> %s" % (before["save"], after["save"]))
    ticks = (after["tick"] - before["tick"]) if isinstance(after["tick"], int) and isinstance(before["tick"], int) else None
    say("  reading: %s" % cause)
    say("  ticks: %s -> %s (%s)%s" % (before["tick"], after["tick"], "%s passed" % ticks if ticks is not None else "not read",
                                    "; " + "; ".join(moved) if moved else ""))
    if p["held"] is not True:
        verdict = worst([verdict, UNMEASURED])
        cause = "%s; %s" % (p["line"], cause)
    say("  RESULT %s: %s in %.1f s" % (step["name"], verdict, secs))
    log(root, mod, row["save"], drv.clock(), step["name"], cause + ("; " + "; ".join(moved) if moved else ""), secs, verdict)
    return verdict, cause, p["held"] is True


def worst(verdicts):
    for v in (FAIL, CANNOT, UNMEASURED):
        if v in verdicts:
            return v
    return PASS if verdicts else UNMEASURED


def run(drv, root, mod, row, step_mode=False, with_owner=None, start=0, say=print):
    """Run the steps from `start`; under step_mode one step, its place written for `next`. -> exit code."""
    steps = steps_of(row)
    sp = state_path(root, mod, row["save"])
    ok, line = drv.claim("sitting_step %s %s" % (mod, row["save"]), with_owner)
    if not ok:
        say("REFUSED: %s" % line)
        return EXIT["REFUSED"]
    if start == 0:
        state = {"save": row["save"], "game": drv.game, "steps": [s["name"] for s in steps], "next": 0, "results": []}
    else:
        state = json.load(open(sp, encoding="utf-8"))
    place = row.get("place")
    if place is None:
        local = os.path.join(drv.saves_dir(), row["save"] + ".rws")
        place = save_camera(local) if os.path.exists(local) else None
    i = start
    paused = True
    while i < len(steps):
        verdict, cause, paused = run_step(drv, root, mod, row, steps[i], place, with_owner, say)
        state["results"].append({"step": steps[i]["name"], "verdict": verdict, "cause": cause})
        i += 1
        state["next"] = i
        if steps[i - 1]["kind"] == "check" and verdict != PASS:
            state["next"] = len(steps)          # no check runs on a scene that does not stand
            i = len(steps)
        if not paused or step_mode:
            break
    os.makedirs(os.path.dirname(sp), exist_ok=True)
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1)
    if not paused:
        say("STOPPED: the end pause was not verified.")
        return EXIT[worst([r["verdict"] for r in state["results"]])]
    if state["next"] < len(steps):
        say("")
        say("STOPPED PAUSED after step %d of %d. Next: python3 src/RimMandrake/Utils/sitting_step.py next %s %s --game %s"
            % (state["next"], len(steps), mod, row["save"], drv.game))
        return EXIT[state["results"][-1]["verdict"]]
    v = worst([r["verdict"] for r in state["results"]])
    say("")
    say("ALL STEPS DONE, PAUSED IN PLACE (no reload): %s. %s" % (v, "; ".join(
        "%s %s" % (r["step"], r["verdict"]) for r in state["results"])))
    say("The scene stays as the test left it. Load it again only with: python3 src/RimMandrake/Utils/sitting_step.py "
        "reset %s %s --game %s" % (mod, row["save"], drv.game))
    return EXIT[v]


def next_step(drv, root, mod, row, with_owner=None, say=print):
    sp = state_path(root, mod, row["save"])
    try:
        state = json.load(open(sp, encoding="utf-8"))
    except (OSError, ValueError):
        say("REFUSED: no step run of %s is open: start one with `sitting_step.py run %s %s --game %s --step`" % (
            row["save"], mod, row["save"], drv.game))
        return EXIT["REFUSED"]
    if state.get("game") != drv.game:
        say("REFUSED: the open step run of %s is on %s, not %s" % (row["save"], state.get("game"), drv.game))
        return EXIT["REFUSED"]
    if state["next"] >= len(state["steps"]):
        say("Every step of %s has run: %s. Run it again with `run`, or load it again with `reset`." % (
            row["save"], "; ".join("%s %s" % (r["step"], r["verdict"]) for r in state["results"])))
        return 0
    return run(drv, root, mod, row, step_mode=True, with_owner=with_owner, start=state["next"], say=say)


# ---------------------------------------------------------------------------------------------------------------------
# the command line
# ---------------------------------------------------------------------------------------------------------------------

def gather(mod, remote=True, root=REPO, dirs=None):
    plan = read_plan(root, mod)
    dirs, blind = (dirs, []) if dirs is not None else local_save_dirs()
    lines, why = remote_listing() if remote else ([], None)
    if why:
        blind.append("the other machine: %s" % why)
    return plan, find_saves(mod, dirs, lines), blind


def main(argv=None, driver=None, root=REPO, say=print, remote=True, dirs=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("verb", choices=("list", "load", "run", "next", "reset", "time"))
    ap.add_argument("mod")
    ap.add_argument("scene", nargs="?")
    ap.add_argument("act", nargs="?", help="time: pause, 1, 2 or 3")
    ap.add_argument("--game")
    ap.add_argument("--step", action="store_true")
    ap.add_argument("--with-owner", default=None)
    ap.add_argument("--no-remote", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.verb == "list":
            plan, saves, blind = gather(a.mod, remote and not a.no_remote, root, dirs)
            return print_list(a.mod, rows(root, a.mod, plan, saves), blind, say, root)
        if not a.scene or not a.game:
            raise Refusal("%s needs a scene and --game" % a.verb)
        drv = driver or RealDriver(a.game)
        plan, saves, blind = gather(a.mod, remote and not a.no_remote, root, dirs)
        for b in blind:
            say("COULD NOT LOOK: %s" % b)
        row = resolve(root, a.mod, a.scene, plan, saves, drv.game)
        if a.verb in ("load", "reset"):
            if a.verb == "reset":
                try:
                    os.remove(state_path(root, a.mod, row["save"]))
                except OSError:
                    pass
            return load(drv, root, a.mod, row, plan["tests"], a.with_owner, say, a.verb)
        if a.verb == "run":
            return run(drv, root, a.mod, row, a.step, a.with_owner, 0, say)
        if a.verb == "next":
            return next_step(drv, root, a.mod, row, a.with_owner, say)
        if a.act not in ("pause", "1", "2", "3"):
            raise Refusal("time takes pause, 1, 2 or 3")
        ok, line = drv.claim("sitting_step %s %s" % (a.mod, row["save"]), a.with_owner)
        if not ok:
            raise Refusal(line)
        r = time_act(drv, a.act, say)
        log(root, a.mod, row["save"], drv.clock(), "time %s" % a.act, r["line"], 0.0, PASS if r["held"] else UNMEASURED)
        return 0 if r["held"] else EXIT[UNMEASURED]
    except Refusal as e:
        say("REFUSED: %s" % e)
        return EXIT["REFUSED"]


if __name__ == "__main__":
    sys.exit(main())
