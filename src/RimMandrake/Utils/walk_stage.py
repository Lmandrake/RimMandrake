#!/usr/bin/env python3
r"""walk_stage.py - stage a mod's walk on a named game in ONE command; READY only after a fresh judge looked.

    python3 src/RimMandrake/Utils/walk_stage.py <Mod> --game ArchSmall [--rebuild] [--spec PATH] [--out DIR] [--despite-hold WHY] [--stage-only] [--keep-guard]
    python3 src/RimMandrake/Utils/walk_stage.py accept <Mod> --game ArchSmall     the item's live acceptance, recorded
    python3 src/RimMandrake/Utils/walk_stage.py verify <Mod>                       read that record (the item's check)
    python3 src/RimMandrake/Utils/walk_stage.py joint <Mod> <Mod>... --game ArchSmall [--rebuild] [--save NAME] [--despite-hold WHY]
                                       one walk of several mods: the union of their small lists, each mod's stations
    python3 src/RimMandrake/Utils/walk_stage.py joint-offer                         the mods at his_walk, when two or more

Owner, 2026-11-24, after a model helper took 42 minutes to stage the Gimme Some Slack walk: "Boy it feels like writing a
testing environment should just be a Python call -> BRIDGE -> done in under a minute. What are all the delays as it
works? Why are LLM calls being used to set up a testing environment for GSS?" Page, with where those 42 minutes went:
design/specs/2026-11-26-one-call-walk-stage/boundary.md.

The steps, each timed and printed as one `step` line:
  list      the mod's small list (design/concepts/<Mod>/version/small_list.json: its tier, resolved by modset_builder on
            THIS game's install). A needed mod that is not installed stops here, before the game is touched: exit 1,
            and the line names the mod. Every packageId in the spec's `requires` and `also` must be on the list.
  lock      the game's driver lock (game_lock.run): this process holds it, and it frees when this process ends.
  deploy    deploy_custom_mods.py --mod <Mod> --instance <game>: a plan first; --apply only when the plan differs.
  game      start or reuse: a game that is up, runs this list (jawa/running_mods) and ran no older build, is reused;
            else it is stopped by pid, ModsConfig is written (modset_builder --tier T --apply) and it is launched.
  save      walk_stage.json's `save`: loaded when its header's mods are the list (a list that only adds harness mods,
            such as the zoom mod or Character Editor, is the same list: the load is re-saved once as <save>_SMALL);
            else, or with --rebuild, its `rebuild` steps run and the result is saved as a new keeper.
            A save that names a class of ours the source no longer holds (save_classes.py) is never loaded: the walk
            save is rebuilt, and a save the rebuild loads (a {load} before its first run step, a run step's `loads`)
            stops the staging at decide, naming the save.
  hostiles  jawa/kill_hostiles (corpses too), then a read: 0 hostile pawns.
  provision provision.provide: survival meals (and fresh-water bottles when a colonist has FlowWorks thirst) for 7 days
            near the colonists, their needs full, read back; short or unread is NOT READY. walk_stage.json
            "provision": "off: <why>" keeps a walk that shows hunger, thirst or scarcity bare.
  pause     paused, and the tick does not move over 2 s.
  windows   each load window answered by quiet_site's modal broker (VEF's new-faction dialog: "Don't ask for this faction again"); a window
            still open over the map is NOT READY, since it would cover every capture.
  labels    one jawa/review_label label per station, tag walk_station: STATION <n>: <NAME>, then LOOK (`look`), TEST NOW
            (`test_now`) and OPEN (each deciding test-table row that is not PASS, and `open`); the save READY names gets
            them in its sign sidecar. A station with no test_now is a `note:` line, never NOT READY; a stale test_now
            (the mod's source changed after the commit that wrote it) is named on the READY line.
  capture   one picture per station of walk_stage.json, into the capture folder, and close tiles of each station
            (walk_look.plan: at most 12 x 9 cells at 96 px a cell, each one shot, under look/); the count printed is
            the count of files on disk.
  exception the first exception of the session (jawa/first_exception, armed before the load of the kept save; a rebuild
            re-arms it at its own load step) and of Player.log after a
            launch. One exception is not READY.
  look      a fresh judge (walk_look.py judge) reads the close tiles of every station with its LOOK and TEST NOW lines;
            an absent tile, a station with no verdict or one fault is NOT READY, each fault named with its tile, and
            the verdicts go beside the captures (walk_look.json, walk_look.md). --stage-only skips this step and ends
            on `STAGED`, never READY. Page: design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md.
The last line is `READY <Mod> on <game>: save <name> | list <n> mods (<tier>) | captures <folder> | grid key <file> |
labels <n> placed[; <k> note(s) above][; <Mod> TEST NOW is stale: ...] | ... | guard OFF ...` with
exit 0 (the launch guard is off for his look: launch_behind.pause; it resumes at `pipe on game:<name>` or his hold's release;
`--keep-guard`, the pipeline's own look before his walk (maturation_dispatch.walk_look_worker), leaves it on), or
`NOT READY <Mod> on <game>: <step>: <why>` with exit 1 (a fault), 2 (could not look) or 75 (the game is held).

Bridge calls run in python.exe (RimBridge binds Windows loopback; WSL2 has no route), as a child of this process:
`walk_stage.py --bridge-phase <job.json>`. No staging step starts a model; the look step is the one model call.
Selftest: selftest_walk_stage.py.
"""
import argparse
import datetime
import glob
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(os.path.dirname(HERE), "rimflow")
for _p in (HERE, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import every_list_mods  # noqa: E402
import time_budget  # noqa: E402

EX_OK, EX_FAULT, EX_BLIND, EX_HELD = 0, 1, 2, 75
HARNESS = ("brrainz.rimbridgeserver", "ray1203.simplecamerasetting", "brrainz.cameraplus", "void.charactereditor",
           *every_list_mods.ADDED)    # the launch adds them; a save from before them loads and is saved again with them
HELD_ENV = "RM_WALK_STAGE_HELD"
DESPITE_ENV = "RM_DESPITE_HOLD"   # the --despite-hold WHY, given to each rebuild child (scene.Session passes the pipe hold with it)
# budget: danger=a hung deploy or modset write holds the game's lock for ever; measured need 180 s (deploy, 2026-11-24
# budget: 09:06-09:09 PST); 10x
STEP_S = 1800
# budget: danger=a hung rebuild script holds the game's lock for ever; measured need 175 s (human_review.py --build
# budget: --fresh-map, 2026-11-24 09:17 PST); 10x and more
REBUILD_S = 2400
# budget: danger=a bridge phase that never returns holds the lock for ever; measured need about 60 s (load, sweep, 38
# budget: captures); 10x and more, plus the rebuild's own
PHASE_S = 3600 + REBUILD_S
# budget: danger=a judge look that never returns holds the game's lock for ever; each ask has its own time_budget.JUDGE_S
# budget: hang guard, and up to 1 + judge.malformed_limit (2) asks run: four of them bound the whole; the passes run
# budget: side by side (walk_look.pool_workers): two looks of FlowWorks run at once took 15 min each (2026-12-13)
LOOK_S = 4 * time_budget.JUDGE_S

WSL_FLAG = "/proc/sys/fs/binfmt_misc/WSLInterop"
WSL_SOCKET = "/run/WSL/1_interop"
WIN_PROBE = "/mnt/c/Windows/System32/cmd.exe"
WIN_PYTHON_GLOBS = (
    "/mnt/c/Users/*/AppData/Local/Microsoft/WindowsApps",
    "/mnt/c/Users/*/AppData/Local/Programs/Python/Python*",
    "/mnt/c/Program Files/Python*",
    "/mnt/c/Python*",
)


def _interop_works(sock, timeout=5):  # budget: danger=a dead interop socket holds the launch 37 s before it fails; evidence=SteveDesktop 2026-12-13, /run/WSL/1_interop failed cmd.exe after 37.1 s, live sockets ran it in 0.05-0.06 s; longest=0.06s (one measured run)
    """True when a Windows exe runs through this interop socket."""
    try:
        r = subprocess.run([WIN_PROBE, "/c", "exit 0"], env=dict(os.environ, WSL_INTEROP=sock), cwd="/",
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def windows_python(path=None, wsl=None, isdir=os.path.isdir, globber=None, which=None):
    """-> (python.exe path or None, repaired: bool). Searches PATH first; on WSL with a bare PATH (systemd unit,
    bare shell), searches Windows Python install dirs so a missing PATH entry is repaired in place."""
    find = which or shutil.which
    base = os.environ.get("PATH", "") if path is None else path
    exe = find("python.exe", path=base)
    if exe:
        return exe, False
    on_wsl = os.path.exists(WSL_FLAG) if wsl is None else wsl
    if not on_wsl:
        return None, False
    gl = globber or glob.glob
    extra = []
    for pat in WIN_PYTHON_GLOBS:
        for d in sorted(gl(pat)):
            if isdir(d) and d not in extra:
                extra.append(d)
    if not extra:
        return None, False
    exe = find("python.exe", path=":".join(extra))
    return (exe, True) if exe else (None, False)


def windows_interop(environ=None, wsl=None, exists=os.path.exists, works=None, globber=None):
    """-> (working WSL_INTEROP socket or None, repaired: bool). Keeps a live WSL_INTEROP untouched; repairs an unset
    or dead socket on WSL by picking the first working /run/WSL/*_interop socket (oldest first)."""
    on_wsl = os.path.exists(WSL_FLAG) if wsl is None else wsl
    if not on_wsl:
        return None, False
    env = os.environ if environ is None else environ
    probe = works or _interop_works
    cur = env.get("WSL_INTEROP")
    if cur and exists(cur) and probe(cur):
        return cur, False
    cands, seen = [WSL_SOCKET], {cur} if cur else set()
    others = [p for p in (globber or glob.glob)("/run/WSL/*_interop") if p not in cands and p not in seen]
    try:
        others.sort(key=os.path.getmtime)
    except OSError:
        others.sort()
    for v in cands + others:
        if not v or v in seen:
            continue
        seen.add(v)
        if exists(v) and probe(v):
            return v, True
    return None, False


def deploy_args(mods, folded=None, root=REPO):
    """-> deploy_custom_mods.py's mod flags. A mod folded into the composed Biomes mod deploys only through
    `--compose biomes` (deploy_custom_mods refuses `--mod` on it); other repo mods on each mod's small list
    (small_list.json -> build_match.list_repo_mods) ride alongside via `--with` (or `--mod` when no Biomes
    member is present). When `folded` is explicitly passed, only `mods` and `folded` are consulted."""
    if folded is not None:
        inside = [m for m in mods if m in folded]
        if not inside:
            return [a for m in mods for a in ("--mod", m)]
        return ["--compose", "biomes"] + [a for m in mods if m not in folded for a in ("--with", m)]
    import biomes_compose
    import build_match as BM
    folded = biomes_compose.folded_sources(os.path.join(root, "src"))
    plain, any_composed = [], False
    for m in mods:
        if m in folded:
            any_composed = True
        try:
            entries = BM.list_repo_mods(root, m)
        except BM.ListUnreadable:
            entries = [{"mod": m, "composed": m in folded}]
        if BM.composed_into(root, m):
            any_composed = True
        for rec in entries:
            if rec.get("composed") or rec["mod"] in folded:
                any_composed = True
            elif rec["mod"] not in plain:
                plain.append(rec["mod"])
    if any_composed:
        return ["--compose", "biomes"] + [a for n in plain for a in ("--with", n)]
    return [a for n in plain for a in ("--mod", n)]

class Stop(Exception):
    """A step that cannot go on: code is EX_FAULT, EX_BLIND or EX_HELD; step names it."""

    def __init__(self, step, why, code=EX_FAULT):
        super().__init__("%s: %s" % (step, why))
        self.step, self.why, self.code = step, why, code


def norm(p):
    p = str(p or "").strip().lower()
    return p[:-len("_steam")] if p.endswith("_steam") else p


# --- pure parts (selftest_walk_stage.py) ----------------------------------------------------------------------------
def config_path(mod, root=REPO):
    return os.path.join(root, "design", "concepts", mod, "version", "walk_stage.json")


def load_config(mod, path=None, root=REPO):
    """-> the mod's walk_stage.json: {save, rebuild: {steps, save_as}, stations: [{name, rect}]}. Raises Stop."""
    p = path or config_path(mod, root)
    try:
        with open(p, encoding="utf-8") as f:
            c = json.load(f)
    except FileNotFoundError:
        raise Stop("config", "%s has no walk_stage.json (%s): write one (its save, rebuild steps and stations)" % (mod, p))
    except (OSError, ValueError) as e:
        raise Stop("config", "%s: %s" % (p, e), EX_BLIND)
    if not isinstance(c, dict):
        raise Stop("config", "%s: holds %s, not a JSON object {save, rebuild, stations}" % (p, type(c).__name__))
    bad = []
    if not str(c.get("save") or "").strip():
        bad.append("no `save`")
    st = c.get("stations")
    if not isinstance(st, list) or not st:
        bad.append("no `stations`")
    else:
        for i, s in enumerate(st):
            r = s.get("rect") if isinstance(s, dict) else None
            if not (isinstance(s, dict) and str(s.get("name") or "").strip() and isinstance(r, list) and len(r) == 4
                    and all(isinstance(v, int) for v in r) and r[2] > 0 and r[3] > 0):
                bad.append("station %d needs a name and rect [x, z, w, h]" % i)
            h = s.get("holds") if isinstance(s, dict) else None
            if h is not None and not (isinstance(h, list) and h and all(isinstance(d, str) and d.strip() for d in h)):
                bad.append("station %d's `holds` must be a list of def names its scene stages in its rect" % i)
            at = s.get("label_at") if isinstance(s, dict) else None
            if at is not None and not (isinstance(at, list) and len(at) == 2 and all(type(v) is int for v in at)):
                bad.append("station %d `label_at` must be [x, z] in whole cells" % i)
        names = [s.get("name") for s in st if isinstance(s, dict)]
        dup = sorted({n for n in names if names.count(n) > 1})
        if dup:
            bad.append("station names repeat: %s" % ", ".join(map(str, dup)))
        numbers = [s.get("number", i) for i, s in enumerate(st, 1) if isinstance(s, dict)]
        if any(type(n) is not int or n < 1 for n in numbers) or len(set(numbers)) != len(numbers):
            bad.append("station numbers must be positive and unique")
    rb = c.get("rebuild")
    if rb is not None:
        steps = rb.get("steps") if isinstance(rb, dict) else None
        if not isinstance(steps, list) or not steps or not str(rb.get("save_as") or "").strip():
            bad.append("`rebuild` needs steps and save_as")
        else:
            for i, s in enumerate(steps):
                if not isinstance(s, dict) or not ((isinstance(s.get("run"), str) and isinstance(s.get("args", []), list)) or
                                                   isinstance(s.get("ticks"), int) or
                                                   (isinstance(s.get("load"), str) and s["load"].strip())):
                    bad.append("rebuild step %d is neither {run, args} nor {ticks} nor {load: <save>}" % i)
                elif "run" in s and not (isinstance(s.get("loads"), list) and all(isinstance(n, str) and n.strip()
                                                                                  for n in s["loads"])):
                    # danger: a save a run step loads unseen is not read for removed classes at decide (Pyrelands
                    # 2026-12-13: northstar_site.py reloaded a site of 2026-11-29); [] says it loads none
                    bad.append("rebuild step %d (run) needs `loads`: the saves it loads that it did not write, [] for "
                               "none" % i)
    decl = c.get("declared")
    if decl is not None:
        import site_watch as SW
        if not isinstance(decl, list):
            bad.append("`declared` must be a list of site_watch declarations")
        else:
            bad += ["declared: %s" % e for e in SW.check_declared(decl)]
    if bad:
        raise Stop("config", "%s: %s" % (p, "; ".join(bad)))
    if c.get("layout"):
        import walk_order
        try:
            c = walk_order.plan(c)
        except (ValueError, KeyError, TypeError) as e:
            raise Stop("config", "%s: %s" % (p, e))
        if not c["stations"]:
            raise Stop("config", "%s: no station decides a bar or open issue" % p)
    return c


def list_verdict(spec, ordered, missing, refusals):
    """-> (the list, []) or ([], [one line per fault, each naming its mod]). `ordered`, `missing` and `refusals` are
    modset_builder.resolve_tier's answer for the spec's tier on this game's install."""
    faults = ["%s is not installed on this game (a mod the small list needs)" % m for m in missing or []]
    faults += [str(r) for r in refusals or []]
    have = [norm(x) for x in ordered or []]
    named = list(spec.get("requires") or []) + list((spec.get("also") or {}).keys())
    for pid in named:
        word = re.compile(r"(?<![\w.])%s(?![\w.])" % re.escape(norm(pid)))     # x.a is not named by a fault on x.abc
        if norm(pid) not in have and not any(word.search(f) for f in faults):
            faults.append("%s is named by small_list.json but is not on the resolved list (not installed, or not in "
                          "tier %s)" % (norm(pid), spec.get("tier")))
    return ([], faults) if faults else (have, [])


def save_mods(path, head=4 << 20):
    """-> the packageIds in a save's meta header, in order, or None when the file has no readable header."""
    try:
        with open(path, "rb") as f:
            text = f.read(head).decode("utf-8", "replace")
    except OSError:
        return None
    m = re.search(r"<modIds>(.*?)</modIds>", text, re.S)
    if not m:
        return None
    return [norm(x) for x in re.findall(r"<li>\s*([^<]+?)\s*</li>", m.group(1))]


def _gone(path):
    """-> the classes of ours that a save names and the source does not hold (save_classes.py); [] when unreadable."""
    import save_classes
    return save_classes.absent(path)[1]


def rebuild_stamp_path(saves_dir, save_name):
    """Sidecar storing the rebuild_digest that produced `<save_name>.rws`."""
    return os.path.join(saves_dir, "%s.walk_rebuild.sha256" % save_name)


def read_rebuild_stamp(saves_dir, save_name):
    try:
        with open(rebuild_stamp_path(saves_dir, save_name), encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def write_rebuild_stamp(saves_dir, save_name, digest):
    if not digest:
        return
    os.makedirs(saves_dir, exist_ok=True)
    with open(rebuild_stamp_path(saves_dir, save_name), "w", encoding="utf-8") as f:
        f.write(digest + "\n")


def rebuild_digest(cfg, root=REPO):
    """-> sha256 hex digest of cfg['rebuild'] and the bytes of every step['run'] script it invokes, or None when cfg
    has no rebuild block. Danger it guards: walk_stage.py reused an older keeper .rws whose mod list still matched after
    a builder edited walk_build.py (Pyrelands arrival 3, 2026-12-14), silently dropping every staging fix."""
    rb = (cfg or {}).get("rebuild") if isinstance(cfg, dict) else None
    if not isinstance(rb, dict) or not rb.get("steps"):
        return None
    h = hashlib.sha256()
    h.update(json.dumps(rb, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    for st in rb.get("steps") or []:
        run = st.get("run") if isinstance(st, dict) else None
        if not run:
            continue
        h.update(b"\0" + str(run).encode("utf-8") + b"\0")
        p = os.path.join(root, run)
        try:
            with open(p, "rb") as f:
                h.update(f.read())
        except OSError:
            h.update(b"<MISSING>")
    return h.hexdigest()


def save_decision(want, saves_dir, save, rebuild=False, gone=_gone, rebuild_hash=None, names=None):
    """-> (action, name, why). action: load (the save is on the list), load_resave (it lacks only harness mods: load
    it, save it once as <save>_SMALL), or rebuild. A <save>_SMALL already on the list is loaded first. A save that names a
    class the source no longer holds is never loaded: its load logs an exception, which is NOT READY (rebuild). When
    `rebuild_hash` is given, a save whose `.walk_rebuild.sha256` sidecar records a different digest is rebuilt.
    An absent stamp alone says nothing about a legacy standing save's compatibility. `names` checks only those
    candidate names when discovery must keep a foreign SMALL twin from choosing a different local file."""
    w = set(want)
    if rebuild:
        return "rebuild", None, "asked (--rebuild)"
    for name in (names if names is not None else (save + "_SMALL", save)):
        path = os.path.join(saves_dir, name + ".rws")
        mods = save_mods(path)
        if mods is None:
            continue
        s = set(mods)
        lack, more = w - s, s - w
        if s == w or (not more and lack and all(m in HARNESS for m in lack)):
            stale = gone(path)
            if stale:
                why = "%s.rws names %d class(es) the source no longer holds (%s): its load would log an exception" % (
                    name, len(stale), ", ".join(stale))
                continue
            if rebuild_hash:
                got_stamp = read_rebuild_stamp(saves_dir, name)
                if got_stamp and got_stamp != rebuild_hash:
                    why = "%s.rws predates the current rebuild inputs (stamp %s != %s)" % (
                        name, (got_stamp or "none")[:12], rebuild_hash[:12])
                    continue
        if s == w:
            return "load", name, "its header holds the list (%d mods)" % len(w)
        if not more and lack and all(m in HARNESS for m in lack):
            return "load_resave", name, "its header lacks only harness mods: %s" % ", ".join(sorted(lack))
        why = "the header of %s.rws differs from the list: lacks %s; has also %s" % (
            name, ", ".join(sorted(lack)) or "none", ", ".join(sorted(more)) or "none")
    else:
        why = locals().get("why") or "%s.rws is not in %s" % (save, saves_dir)
    return "rebuild", None, why


def rebuild_loads(rebuild, game=None):
    """-> the saves a rebuild loads that it did not write: each {load} step before its first run step, and each run
    step's `loads` ({game} is the staged game's name). A {load} after a run step loads what that step wrote."""
    out, ran = [], False
    for st in (rebuild or {}).get("steps") or []:
        if "run" in st:
            ran = True
            out += [str(n).replace("{game}", game or "{game}") for n in st.get("loads") or []]
        elif "load" in st and not ran:
            out.append(st["load"])
    return out


def check_loads(names, saves_dir):
    """-> one row per save the staging will load; Stop(EX_FAULT) naming each save that names a class the source no
    longer holds (the walk would stop at its load after the whole rebuild: Pyrelands, 2026-12-13). A save not on this
    game is a COULD NOT READ row, not a fault: the step that loads it names its absence itself."""
    import save_classes
    rows, bad = [], []
    for n in names:
        v, gone, k = save_classes.absent(os.path.join(saves_dir, n + ".rws"))
        if v == "ABSENT":
            bad.append("%s.rws names %s" % (n, ", ".join(gone)))
        rows.append("%s %s%s" % (v, n, "" if v != "CLEAN" else " (%d class(es) of ours, each in the source)" % k))
    if bad:
        raise Stop("save", "the rebuild loads a save made before the build removed a class: %s. Make it again on the "
                   "current build (rebuild it, or load and save it once), never a filter: "
                   "python3 src/RimMandrake/Utils/save_classes.py check <its .rws>" % "; ".join(bad))
    return rows


def resave_name(save):
    """-> the one name a load_resave saves under: <save>_SMALL of the config's save, never of the loaded file (a
    <save>_SMALL that lacks a harness mod is saved again as itself, not as <save>_SMALL_SMALL)."""
    return save + "_SMALL"


def on_game(rebuild, game):
    """-> the rebuild config with each step's `--game X` (or `--game=X`) naming `game`: a rebuild runs on the game the
    walk is staged on, whatever game walk_stage.json was written on (Ignition visit 3, 2026-12-05: a step pinned to
    ArchSmall was refused NO_GAME while the walk was staged on ArchBig). The config itself is not changed."""
    if not isinstance(rebuild, dict) or not game:
        return rebuild
    steps = []
    for st in rebuild.get("steps") or []:
        st = dict(st)
        args, out, i = list(st.get("args") or []), [], 0
        while i < len(args):
            a = args[i]
            if a == "--game" and i + 1 < len(args):
                out += ["--game", game]
                i += 2
                continue
            out.append("--game=%s" % game if isinstance(a, str) and a.startswith("--game=") else a)
            i += 1
        if "args" in st:
            st["args"] = out
        steps.append(st)
    return dict(rebuild, steps=steps)


def stamped(rebuild, stamp):
    """-> the rebuild with `{stamp}` in each run step's args and each {load} name replaced by this rebuild's stamp (the
    suffix of its save_as): a step's own save under a fixed name meets the save of an earlier rebuild, and the keeper
    refuses a name in use (Pyrelands --rebuild, ArchBig, 2026-12-13 22:42 PST)."""
    if not isinstance(rebuild, dict):
        return rebuild
    steps = []
    for st in rebuild.get("steps") or []:
        st = dict(st)
        if isinstance(st.get("args"), list):
            st["args"] = [a.replace("{stamp}", stamp) if isinstance(a, str) else a for a in st["args"]]
        if isinstance(st.get("load"), str):
            st["load"] = st["load"].replace("{stamp}", stamp)
        steps.append(st)
    return dict(rebuild, steps=steps)


def stage_job(cfg, action, name, mod, game=None, despite=None):
    """-> the stage phase's job for save_decision's (action, name); its rebuild steps run on `game` (on_game).
    despite: the --despite-hold WHY; each rebuild child gets it in DESPITE_ENV, so a scene it runs passes the same
    pipe hold (scene.Session reads it; the Ignition 0.2.0 walk's rebuild was refused OWNER_HOLD on 2026-12-11)."""
    import walk_order
    post = walk_order.signpost(mod, cfg)
    stamp = _now()
    return {"do": "stage", "action": action, "save": name, "resave": resave_name(cfg["save"]),
            "signposts": cfg.get("signposts") or ([post] if post else []),
            "rebuild": stamped(on_game(cfg.get("rebuild"), game), stamp), "stations": cfg["stations"], "mod": mod,
            "declared": list(cfg.get("declared") or []),
            "provision": cfg.get("provision"),
            "save_as": "%s_%s" % ((cfg.get("rebuild") or {}).get("save_as") or cfg["save"], stamp),
            "despite": despite.strip() if isinstance(despite, str) and despite.strip() else None}


def userdata(letter):
    """-> a game's save-data folder (Saves, JawaBenchReviewSigns, Player.log of a named game)."""
    import game_instance as G
    return os.path.dirname(G.a_saves_dir()) if letter == "a" else G.data_dir(letter)


def copy_walk_save(name, here, source_saves, labels, copy=shutil.copy2):
    """Copy a keeper and its sidecars under its own name; never replace an existing save."""
    dest = os.path.join(here, "Saves")
    src = os.path.join(source_saves, name + ".rws")
    if os.path.exists(os.path.join(dest, name + ".rws")):
        return []
    os.makedirs(dest, exist_ok=True)
    copy(src, os.path.join(dest, name + ".rws"))
    done = [src]
    for src, dst in ((rebuild_stamp_path(source_saves, name), rebuild_stamp_path(dest, name)),
                     (os.path.join(labels, name + ".txt"),
                      os.path.join(here, "JawaBenchReviewSigns", name + ".txt"))):
        if os.path.exists(src) and not os.path.exists(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            copy(src, dst)
            done.append(src)
    return done


def bring_save(names, here, others, copy=shutil.copy2):
    """Copy the first missing named save from another game, with labels and rebuild stamp."""
    for name in names:
        if os.path.exists(os.path.join(here, "Saves", name + ".rws")):
            return []
        for other in others:
            if os.path.exists(os.path.join(other, "Saves", name + ".rws")):
                return copy_walk_save(name, here, os.path.join(other, "Saves"),
                                      os.path.join(other, "JawaBenchReviewSigns"), copy)
    return []


def recover_walk_save(want, save, mod, here, others, rebuild=False, rebuild_hash=None):
    """Find a compatible exact or dated keeper before rebuilding, then copy it from games or stores if needed.
    Candidate checks use save_decision; unrelated names and incompatible saves never become the standing walk."""
    local = os.path.join(here, "Saves")
    decision = save_decision(want, local, save, rebuild, rebuild_hash=rebuild_hash)
    if rebuild or decision[0] != "rebuild":
        return decision, []
    import rmpaths
    folders = [(os.path.join(d, "Saves"), os.path.join(d, "JawaBenchReviewSigns")) for d in [here] + others]
    folders += [(rmpaths.rm_str("range_saves", mod), None),
                (os.path.join(REPO, "design", "concepts", mod, "version", "range_saves"), None)]
    family = re.compile(re.escape(save) + r"(?:_SMALL|_\d{8}_\d{6}(?:_SMALL)?)?$")
    for folder, labels in folders:
        paths = glob.glob(os.path.join(folder, save + "*.rws")) + glob.glob(os.path.join(folder, save + "*.rws.gz"))
        candidates = []
        for path in paths:
            name = os.path.basename(path).removesuffix(".gz").removesuffix(".rws")
            if family.fullmatch(name):
                candidates.append((name, path))
        # Exact names first, then dated keepers newest first; try the next candidate when one cannot load.
        candidates.sort(key=lambda row: (row[0] in (save, save + "_SMALL"), row[0]), reverse=True)
        for name, path in candidates:
            dest = os.path.join(local, name + ".rws")
            if os.path.exists(dest) and os.path.abspath(path) != os.path.abspath(dest):
                continue                        # a foreign copy never overwrites the named game's own save
            with tempfile.TemporaryDirectory(prefix="walk-save-") as tmp:
                source = folder
                if path.endswith(".gz"):
                    source = tmp
                    with gzip.open(path, "rb") as src, open(os.path.join(tmp, name + ".rws"), "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    stamp = rebuild_stamp_path(folder, name)
                    if os.path.exists(stamp):
                        shutil.copy2(stamp, rebuild_stamp_path(tmp, name))
                picked = save_decision(want, source, name, rebuild_hash=rebuild_hash, names=[name])
                if picked[0] == "rebuild":
                    continue
                copied = copy_walk_save(name, here, source, labels or os.path.join(folder, "JawaBenchReviewSigns"))
                if copied:
                    copied = [path if p.endswith(".rws") else os.path.join(folder, os.path.basename(p))
                              if os.path.dirname(p) == tmp else p for p in copied]
                return picked, copied
    return decision, []


def restart_why(want, running, deployed_changed):
    """-> None when a running game can be reused, else why it restarts. running: its packageIds (None: down)."""
    if running is None:
        return "the game is down"
    if deployed_changed:
        return "the deploy wrote new files: a running game keeps the old defs and DLL"
    r, w = [norm(x) for x in running], list(want)
    if set(r) != set(w):
        return "it runs another list: lacks %s; has also %s" % (", ".join(sorted(set(w) - set(r))) or "none",
                                                               ", ".join(sorted(set(r) - set(w))) or "none")
    return None


FIT_REFUSED = "does not fit in the viewport"


def shoot_rect(call, x, z, w, h, name):
    """-> the bridge's reply for one station picture. rimworld/screenshot_cell_rect shoots at the camera's zoom and refuses
    a rect wider or taller than that view ("Requested cell rectangle does not fit in the viewport at the selected camera
    root size": GSS wall_lamps_four_looks, 66 cells wide, gave no picture on Steve1 in visit 3 and on ArchBig at 7:21 AM
    2026-12-15). A refused rect is shot again zoomed out: at the root size the refusal names (requiredRootSize), else a
    quarter larger each time, up to the camera's largest (its sizeRange max, a bound of the game); then the camera's zoom
    is put back, so the later stations are shot as close as before. A rect that fits is shot once, unchanged."""
    args = dict(x=x, z=z, width=w, height=h, paddingCells=1, fileName=name, suppressMessage=True)
    r = call("rimworld/screenshot_cell_rect", **args) or {}
    if FIT_REFUSED not in str(r.get("message") or r.get("error") or ""):
        return r
    cam = call("rimworld/get_camera_state") or {}
    rng = cam.get("sizeRange") or {}
    try:
        was = float(cam.get("rootSize") or 0)
        root, top = was or 11.0, float(rng.get("max") or 60)
    except (TypeError, ValueError):
        return r
    try:
        while root < top:
            need = r.get("requiredRootSize")    # the refusal names the zoom the rect needs (bridge reply, Steve1 2026-12-15)
            nxt = need * 1.02 if isinstance(need, (int, float)) and need > root else max(root + 1, root * 1.25)
            root = min(top, nxt)
            r = call("rimworld/screenshot_cell_rect", rootSize=root, **args) or {}
            if FIT_REFUSED not in str(r.get("message") or r.get("error") or ""):
                break
    finally:
        if was:
            call("rimworld/set_camera_zoom", rootSize=was)
    return r


def clamp_rect(rect, sx, sz):
    """-> rect (x, z, w, h) cut to the map's cells [0, sx) x [0, sz), or None when no cell of it is on the map. A
    station drawn to the map's edge (GSS station 18, MAP EDGE, ends at cell 250 of a 250 map) is refused whole by
    rimworld/screenshot_cell_rect, so it is cut first (live, ArchSmall, 2026-11-26)."""
    x, z, w, h = rect
    x0, z0, x1, z1 = max(0, x), max(0, z), min(sx, x + w), min(sz, z + h)
    if x1 <= x0 or z1 <= z0:
        return None
    return (x0, z0, x1 - x0, z1 - z0)


def first_log_exception(text):
    """-> the first exception line of a Player.log text, or None. A 1.7 (Waylith) cold launch prints engine OnGUI
    exceptions before Verse's own "RimWorld 1.7.x revN" banner, when no mod has loaded: those lines are skipped. Only the
    cold load is read, up to the first "Loading game from file": a game load after it (a rebuild's stage map that holds
    another mod list's map components) is judged by the session tap, armed at the load of the kept save."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.search(r"\[Verse\] RimWorld \d+\.\d+\.\d+ rev\d+", line):
            lines = lines[i:]
            break
    for i, line in enumerate(lines):
        if "[Verse] Loading game from file " in line:
            lines = lines[:i]
            break
    for line in lines:
        if re.search(r"\b\w*Exception\b(:| in | was thrown)", line) and "LogException" not in line:
            return line.strip()
    return None


# --- the joint walk: one walk of several mods (owner 2026-11-28; design/specs/2026-11-28-joint-walk/boundary.md) --------
def joint_spec(specs):
    """[(mod, small_list.json), ...] -> one spec: the joint__ tier of their tiers, and their `requires` and `also`."""
    import modset_builder as MB
    also = {}
    for _m, sp in specs:
        also.update(sp.get("also") or {})
    return {"tier": MB.joint_tier_name([sp["tier"] for _m, sp in specs]), "mods": [m for m, _sp in specs], "also": also,
            "requires": list(dict.fromkeys(r for _m, sp in specs for r in sp.get("requires") or []))}


def grid_key(cfgs):
    """[(mod, walk_stage.json), ...] -> one row per station, {mod, n, name, rect}: the mods in the order named, the
    stations of one mod together. A subset can give each station's original number. By default the first is 1."""
    return [dict({"mod": m, "n": s.get("number", i), "name": s["name"], "rect": list(s["rect"])},
                 **({"holds": list(s["holds"])} if s.get("holds") else {}))
            for m, c in cfgs for i, s in enumerate(c["stations"], 1)]


def grid_key_md(rows, save, labels=None):
    """-> the grid key of a walk save as a page he reads: which station of which mod is where on the map, then the text
    of each station's label (LOOK, TEST NOW, OPEN) when `labels` (walk_labels) are given."""
    L = ["# Grid key of %s" % save, "", "| mod | station | name | cells (x, z, w, h) |", "|---|---|---|---|"]
    L += ["| %s | %d | %s | %s |" % (r["mod"], r["n"], r["name"], ", ".join(map(str, r["rect"]))) for r in rows]
    for lb in labels or []:
        L += ["", "## %s (%s)" % (lb["title"], lb["mod"]), ""]
        L += ["- LOOK: %s" % (lb.get("look") or "(no look text)"),
              "- TEST NOW: %s" % (lb.get("test_now") or "(none written: see the note in the READY output)")]
        L += ["- OPEN: %s" % o for o in lb.get("open") or []] or ["- OPEN: none"]
    return "\n".join(L) + "\n"


def _overlap(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def joint_config(cfgs, save=None):
    """[(mod, walk_stage.json), ...] -> the joint walk's config: {save, stations (each with its mod and n), rebuild,
    mods}. Raises Stop for fewer than two mods, a mod named twice, stations of two mods that share a cell, or a later
    mod's rebuild step that makes a fresh map (it would erase the stations of the mods before it)."""
    mods = [m for m, _c in cfgs]
    if len(mods) < 2:
        raise Stop("config", "a joint walk names two or more mods (got %s)" % (", ".join(mods) or "none"))
    dup = sorted({m for m in mods if mods.count(m) > 1})
    if dup:
        raise Stop("config", "a joint walk names each mod once: %s is named twice" % ", ".join(dup))
    rows = grid_key(cfgs)
    for i, r in enumerate(rows):
        for o in rows[i + 1:]:
            if o["mod"] != r["mod"] and _overlap(r["rect"], o["rect"]):
                raise Stop("config", "stations overlap on the map: %s %s %s and %s %s %s; move one mod's stations" % (
                    r["mod"], r["name"], r["rect"], o["mod"], o["name"], o["rect"]))
    rebuild = None
    if all(c.get("rebuild") for _m, c in cfgs):
        steps = []
        for k, (m, c) in enumerate(cfgs):
            for s in c["rebuild"]["steps"]:
                if k and (any("fresh-map" in str(x) for x in s.get("args") or []) or "load" in s):
                    raise Stop("config", "%s's rebuild step %s %s, which would erase the stations of %s; "
                                         "name %s first, or stage it without a fresh map" % (
                                             m, s.get("run") or s.get("load"),
                                             "loads a save" if "load" in s else "makes a fresh map",
                                             ", ".join(mods[:k]), m))
                steps.append(dict(s))
        rebuild = {"steps": steps, "save_as": "JOINT_%s_REBUILT" % "_".join(mods)}
    import walk_order
    posts = [p for m, c in cfgs if (p := walk_order.signpost(m, c))]
    declared = [dict(d) for _m, c in cfgs for d in (c.get("declared") or [])]
    out = {"save": save or "JOINT_%s_WALK" % "_".join(mods), "mods": mods, "rebuild": rebuild, "signposts": posts,
           "stations": [dict({"mod": r["mod"], "n": r["n"], "name": r["name"], "rect": r["rect"]},
                             **({"holds": r["holds"]} if r.get("holds") else {})) for r in rows]}
    if declared:
        out["declared"] = declared
    return out


def joint_offer(stages):
    """{mod: stage} -> the mods at his_walk when two or more stand there, else []. Nothing waits on it."""
    at = sorted(m for m, s in stages.items() if s == "his_walk")
    return at if len(at) >= 2 else []


# --- station labels (the user, 2026-12-06: "title the stations and what is needed at each for testing purposes";
# design/specs/2026-11-26-one-call-walk-stage/boundary.md, "Station labels") ------------------------------------------
LABEL_TAG = "walk_station"
LABEL_SIZES = ("tiny", "small", "medium")       # what jawa/review_label draws; any other size is refused there
LABEL_SIZE = "medium"
LABEL_COLOUR = "#ffd27f"
SIGN_BREAK = "\\n"          # the two characters backslash + n: one line break in a drawn sub (modcheck/reviewmap.py)
SIGN_WIDTH = 60
OPEN_ROW_CHARS = 100        # a row's `observes` is cut here on a label (the grid key holds the same cut text)


def _wrap(text, width=SIGN_WIDTH):
    out, cur = [], ""
    for w in str(text).split():
        if cur and len(cur) + 1 + len(w) > width:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return out + ([cur] if cur else [])


def _one_line(text):
    return " ".join(str(text or "").split())


def row_status(tid, row, carried):
    """-> the result word of one deciding row: an offline row's runs_today result, an in-game row's carried verdict;
    UNRUN when no run speaks for it, UNMEASURED when the in-game rows could not be read (carried None)."""
    if (row or {}).get("kind") == "offline":
        v = ((row or {}).get("runs_today") or {}).get("result")
    elif carried is None:
        return "UNMEASURED"
    else:
        v = (carried.get(tid) or {}).get("verdict")
    return str(v).upper() if v else "UNRUN"


def open_lines(station, tt, carried):
    """-> the station's OPEN lines: one for each test-table row that decides one of its `bars` and is not PASS (the
    walk's own look row excepted: the walk is that look), then each line of its `open` field."""
    bars = {b.get("id"): b for b in (tt or {}).get("bars") or [] if isinstance(b, dict)}
    tests = (tt or {}).get("tests") or {}
    seen, out = set(), []
    for bid in station.get("bars") or []:
        b = bars.get(bid) or {}
        held = set(b.get("held") or [])
        for tid in list(b.get("decides") or []) + list(b.get("offline_decides") or []):
            row = tests.get(tid) or {}
            if tid in seen or tid in held or row.get("kind") == "look":
                continue
            seen.add(tid)
            st = row_status(tid, row, carried)
            import to_his_eye as E
            import live_kinds as LK
            standing = (carried or {}).get(tid) or {}
            if LK.outcome(standing)[0] == LK.TO_HIS_EYE:
                out.extend(E.walk_lines(tid, standing["to_his_eye"]))
                continue
            import conductor_assert as CA
            if CA.is_asserted(standing):        # he knows which stations rest on an earlier pass (2026-12-10)
                out.append("%s ASSERTED: asserted by the Conductor, not run again (passed on %s at %s)" % (
                    tid, str(((standing["asserted"].get("carried_from") or {}).get("build")) or "?")[:12],
                    CA.pac((standing["asserted"].get("carried_from") or {}).get("at"))))
                continue
            if st != "PASS":
                obs = _one_line(row.get("observes"))
                if len(obs) > OPEN_ROW_CHARS:
                    obs = obs[:OPEN_ROW_CHARS - 3].rstrip() + "..."
                out.append("%s %s%s" % (tid, st, (": " + obs) if obs else ""))
    return out + [_one_line(x) for x in station.get("open") or [] if _one_line(x)]


def read_rows(mod, root=REPO):
    """-> (test_table, carried rows, None) or (table or None, carried or None, why it could not be read)."""
    p = os.path.join(root, "design", "concepts", mod, "version", "test_table.json")
    rel = os.path.relpath(p, root)
    try:
        with open(p, encoding="utf-8") as f:
            tt = json.load(f)
    except FileNotFoundError:
        return None, None, "no %s" % rel
    except (OSError, ValueError) as e:
        return None, None, "%s cannot be read: %s" % (rel, e)
    if not isinstance(tt, dict) or not isinstance(tt.get("tests"), dict) or not isinstance(tt.get("bars"), list):
        return None, None, "%s holds no tests object and bars list" % rel
    try:
        import build_match as BM
        return tt, BM.carried_rows(root, mod), None
    except Exception as e:  # noqa: BLE001 - any failure to read the in-game rows is said on the label, never silence
        return tt, None, "the in-game rows of %s cannot be read: %s: %s" % (mod, type(e).__name__, e)


def walk_labels(cfgs, read=read_rows, joint=False):
    """[(mod, walk_stage.json), ...] -> (labels, notes). One label per station: {mod, n, name, x, z, title, sub, size,
    look, test_now, open}, at the middle of the station's north edge, 2 cells out (or at the station's `label_at`
    [x, z], where a cluster of stations would otherwise stack their labels on each other). A note is a fault of form (no
    test_now, a size that is not tiny/small/medium): the label is still made."""
    labels, notes = [], []
    for mod, cfg in cfgs:
        size = cfg.get("label_size") or LABEL_SIZE
        if size not in LABEL_SIZES:
            notes.append("%s: label_size %r is not one of %s: %s is used" % (mod, size, "/".join(LABEL_SIZES), LABEL_SIZE))
            size = LABEL_SIZE
        tt, carried, why = read(mod)
        for i, s in enumerate(cfg["stations"], 1):
            n = s.get("number", i)
            look, now = _one_line(s.get("look")), _one_line(s.get("test_now"))
            opened = open_lines(s, tt, carried) if tt is not None else open_lines(
                {"open": s.get("open")}, None, None)
            if why:
                opened = ["UNMEASURED: %s" % why] + opened
            if not now:
                notes.append("%s station %d %s has no test_now: its label is written from its name; write what "
                             "changed since his last walk in walk_stage.json" % (mod, n, s["name"]))
            lines = []
            for head, body in [("QUESTION", _one_line(s.get("question"))), ("LOOK", look), ("TEST NOW", now)] + [("OPEN", o) for o in opened]:
                if body:
                    lines += _wrap("%s: %s" % (head, body))
            x, z, w, h = s["rect"]
            lx, lz = (s["label_at"] if s.get("label_at") else (x + w // 2, z + h + 2))
            labels.append({"mod": mod, "n": n, "name": s["name"], "x": lx, "z": lz,
                           "title": "STATION %d: %s%s" % (n, s["name"].upper(), " (%s)" % mod if joint else ""),
                           "sub": SIGN_BREAK.join(l.replace("|", "/") for l in lines), "size": size,
                           "look": look, "test_now": now, "open": opened})
    return labels, notes


def label_ops(labels, sx, sz):
    """-> one jawa/review_label op per label, 'x|z|title|sub|colour|size|tag', its cell moved onto the sx x sz map and
    its size one of LABEL_SIZES (any other is sent as LABEL_SIZE: never a size the drawer refuses)."""
    clean = lambda t: str(t).replace("|", "/").replace("\n", " ").replace("\r", " ")  # noqa: E731
    out = []
    for l in labels:
        x, z = min(max(int(l["x"]), 0), sx - 1), min(max(int(l["z"]), 0), sz - 1)
        size = l.get("size") if l.get("size") in LABEL_SIZES else LABEL_SIZE
        out.append("%d|%d|%s|%s|%s|%s|%s" % (x, z, clean(l["title"]), clean(l.get("sub") or ""), LABEL_COLOUR, size,
                                             LABEL_TAG))
    return out


def _git(root, *args):
    r = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True,
                       timeout=120)  # budget: danger=a hung git holds the game's lock; evidence=a hung robocopy held a seat 4 h (2026-11-02); longest=3.8s (the longest of 225 git calls, time_budget.py class call, 2026-11-24)
    return r.returncode, r.stdout


def test_now_stale(root, mod, path=None):
    """-> None, or one line for READY: the commits that changed src/RimMandrake/<mod> after the commit that last wrote a
    `test_now` line of the mod's walk_stage.json (its TEST NOW text may not say what is being tested now)."""
    p = path or config_path(mod, root)
    try:
        with open(p, encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError) as e:
        return "%s TEST NOW staleness UNMEASURED: %s is unreadable: %s" % (mod, p, e)
    if not any(isinstance(s, dict) and s.get("test_now") for s in cfg.get("stations") or []):
        return None
    rel = os.path.relpath(os.path.abspath(p), root)
    src = os.path.join("src", "RimMandrake", mod)
    if rel.startswith("..") or not os.path.isdir(os.path.join(root, src)):
        return "%s TEST NOW staleness UNMEASURED: %s" % (mod, "its walk_stage.json is outside the repo" if
                                                         rel.startswith("..") else "no source folder %s" % src)
    try:
        rc, wrote = _git(root, "log", "-1", "--format=%H", "-G", '"test_now"', "--", rel)
        if rc != 0:
            return "%s TEST NOW staleness UNMEASURED: git log of %s failed" % (mod, rel)
        if not wrote.strip():
            return "%s TEST NOW staleness UNMEASURED: no commit wrote its test_now yet" % mod
        rc, after = _git(root, "log", "--format=%h", "%s..HEAD" % wrote.strip(), "--", src)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "%s TEST NOW staleness UNMEASURED: %s" % (mod, e)
    shas = after.split()
    if rc != 0 or not shas:
        return None if rc == 0 else "%s TEST NOW staleness UNMEASURED: git log of %s failed" % (mod, src)
    return "%s TEST NOW is stale: %s changed after %s, in %s%s: write what is tested now in walk_stage.json" % (
        mod, src, wrote.strip()[:10], ", ".join(shas[:8]), " (+%d more)" % (len(shas) - 8) if len(shas) > 8 else "")


def labels_part(placed, notes, stale):
    """-> the READY line's label part: the count placed, the count of notes, each stale TEST NOW line."""
    part = "labels %d placed" % placed + ("; %d note(s) above" % len(notes) if notes else "")
    return part + "".join("; " + x for x in ([stale] if isinstance(stale, str) else stale or []) if x)


def capture_line(shots, have):
    """-> the capture step's line, counted on disk: the station pictures that exist, then the look's tile pictures that
    exist of those planned (2026-12-13: the count must be the count of picture files, never of the calls' answers)."""
    on_disk = sum(1 for p in (shots or {}).values() if p and os.path.isfile(p))
    return "%d station picture(s) on disk; %d of %d close tile picture(s) on disk" % (
        on_disk, (have or {}).get("files", 0), (have or {}).get("planned", 0))


def look_entries(cfg, labels, joint=False):
    """-> the look's station list for the bridge phase: each station's key, mod, number, name, rect, LOOK and TEST NOW
    (from its label). Nothing else of the walk goes to the judge: no OPEN line, test row or note."""
    by = {(l.get("mod"), l.get("name")): l for l in labels or []}
    by_name = {l.get("name"): l for l in labels or []}
    out = []
    for i, s in enumerate(cfg["stations"], 1):
        l = by.get((s.get("mod"), s["name"])) or (by_name.get(s["name"]) if not joint else None) or {}
        out.append({"key": "%s/%s" % (s["mod"], s["name"]) if joint and s.get("mod") else s["name"],
                    "mod": s.get("mod") or l.get("mod"), "n": s.get("n") or s.get("number") or l.get("n") or i,
                    "name": s["name"], "rect": list(s["rect"]), "look": l.get("look") or "",
                    "test_now": l.get("test_now") or "", "joint": bool(joint)})
    return out


def summary(rows):
    return "\n".join("step %-9s %6.1fs  %s" % (r["step"], r["s"], r["what"]) for r in rows)


# --- the WSL orchestrator ------------------------------------------------------------------------------------------
def _now():
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")


class Run:
    def __init__(self, mod, game, out, spec_path=None, rebuild=False, config=None, mods=None, despite=None):
        self.mods = list(mods or [])            # a joint walk: the mods; self.mod is then "A+B"
        self.mod, self.game, self.out = mod, game, out
        self.spec_path, self.rebuild, self.config_path = spec_path, rebuild, config
        self.despite = despite.strip() if isinstance(despite, str) and despite.strip() else None
        self.rows = []
        self.t = time.time()

    def row(self, step, what, s=None):
        """One timed step line. s: the step's own seconds, measured where it ran (a bridge-phase step)."""
        now = time.time()
        self.rows.append({"step": step, "s": round(now - self.t, 1) if s is None else s, "what": what})
        self.t = now
        print("step %-9s %6.1fs  %s" % (step, self.rows[-1]["s"], what), flush=True)

    def sh(self, step, argv, timeout=STEP_S):
        try:
            p = subprocess.run(argv, cwd=REPO, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise Stop(step, "%s did not end in %d s (the hang guard)" % (" ".join(argv[:3]), timeout), EX_BLIND)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    # list ---------------------------------------------------------------------------------------------------------
    def the_list(self):
        import small_list as SL
        import modset_builder as MB
        try:
            if self.mods:
                specs = [(m, SL.load_spec(REPO, m)) for m in self.mods]
                none = [m for m, sp in specs if not sp]
                if none:
                    raise Stop("list", "%s has no small_list.json with a tier" % ", ".join(none))
                spec = joint_spec(specs)
            else:
                spec = json.load(open(self.spec_path, encoding="utf-8")) if self.spec_path else SL.load_spec(REPO, self.mod)
        except (OSError, ValueError, SL.CouldNotLook) as e:
            raise Stop("list", "the small list cannot be read: %s" % e, EX_BLIND)
        if not spec or not str(spec.get("tier") or "").strip():
            raise Stop("list", "%s has no small_list.json with a tier (%s)" % (self.mod, SL.spec_path(REPO, self.mod)))
        try:
            installed = SL.scan()
        except SL.CouldNotLook as e:
            raise Stop("list", "the installed mods cannot be read: %s" % e, EX_BLIND)
        if MB.tier_def(spec["tier"], installed) is None:
            raise Stop("list", "modset_builder has no tier %s" % spec["tier"])
        ordered, missing, refusals = MB.resolve_tier(spec["tier"], installed)
        want, faults = list_verdict(spec, ordered, missing, refusals)
        if faults:
            raise Stop("list", "; ".join(faults))
        self.spec, self.want = spec, want
        self.row("list", "%d mods, tier %s" % (len(want), spec["tier"]))

    # deploy -------------------------------------------------------------------------------------------------------
    def deploy(self):
        base = [sys.executable, os.path.join(HERE, "deploy_custom_mods.py")] + deploy_args(self.mods or [self.mod])
        base += ["--instance", self.game]
        rc, text = self.sh("deploy", base)
        if rc == 0 and "Everything in sync" in text:
            self.deployed_changed = False
            self.row("deploy", "in sync, nothing written")
            return
        if rc not in (0, 1):
            raise Stop("deploy", "the plan failed (exit %d): %s" % (rc, text.strip().splitlines()[-1:] or ""))
        apply_cmd = base + ["--apply"] + (["--despite-hold", self.despite] if self.despite else [])
        rc, text = self.sh("deploy", apply_cmd)
        if "locked by the running" in text:
            self.stop_game("the deploy needs the DLL the game holds")
            rc, text = self.sh("deploy", apply_cmd)
        if rc != 0:
            raise Stop("deploy", "--apply failed (exit %d): %s" % (rc, " | ".join(text.strip().splitlines()[-3:])))
        self.deployed_changed = True
        self.row("deploy", "applied")

    # game ---------------------------------------------------------------------------------------------------------
    def gi(self, *args, timeout=STEP_S):
        return self.sh("game", [sys.executable, os.path.join(HERE, "game_instance.py")] + list(args), timeout=timeout)

    def is_up(self):
        rc, text = self.gi("pid", self.letter)
        return rc == 0 and text.strip().isdigit()

    def stop_game(self, why):
        if not self.is_up():
            return
        args = ["stop", "--force", "--instance", self.letter, "--for", "walk_stage %s: %s" % (self.mod, why)]
        if self.despite:
            args += ["--despite-hold", self.despite]
        rc, text = self.gi(*args)
        if rc != 0:
            raise Stop("game", "the stop failed (exit %d): %s" % (rc, text.strip()), EX_BLIND if rc == 2 else EX_FAULT)
        self.row("stop", "stopped: %s" % why)

    def modsconfig(self):
        import game_paths as GP
        import xml.etree.ElementTree as ET
        try:
            a = ET.parse(GP.MODS_CONFIG).getroot().find("activeMods")
            return [norm(li.text) for li in a.findall("li")] if a is not None else []
        except (OSError, ET.ParseError):
            return None

    def game_up(self):
        running = None
        if self.is_up():
            running = self.phase({"do": "probe"}).get("running")
            if running is None:
                raise Stop("game", "the game is up and its running mods cannot be read through the bridge", EX_BLIND)
        why = restart_why(self.want, running, self.deployed_changed)
        if why is None:
            self.launched = False
            self.row("game", "reused: up on the list")
            return
        self.stop_game(why)
        if self.modsconfig() != list(self.want):
            rc, text = self.sh("game", [sys.executable, os.path.join(HERE, "modset_builder.py"), "--tier",
                                        self.spec["tier"], "--apply"])
            got = self.modsconfig()
            if rc != 0 or got is None or set(got) != set(self.want):
                raise Stop("game", "ModsConfig is not the list after modset_builder --apply (exit %d): %s" % (
                    rc, " | ".join(text.strip().splitlines()[-3:])))
        import game_instance as G
        self.log_mark = 0
        launch_args = ["launch", self.letter, "--wait"] + (["--despite-hold", self.despite] if self.despite else [])
        rc, text = self.gi(*launch_args, timeout=STEP_S + G.WAIT_S)
        if rc != 0:
            raise Stop("game", "the launch failed (exit %d): %s" % (rc, text.strip()))
        self.launched = True
        self.row("game", "launched (%s): %s" % (why, text.strip().splitlines()[-1]))

    # bridge phase -------------------------------------------------------------------------------------------------
    def phase(self, job):
        """Run one bridge job in python.exe -> its result dict. Raises Stop on a phase that did not answer."""
        os.makedirs(self.out, exist_ok=True)
        jf = os.path.join(self.out, "job_%s.json" % job["do"])
        rf = os.path.join(self.out, "result_%s.json" % job["do"])
        job = dict(job, result=_win(rf), repo=_win(REPO), out=_win(self.out))
        with open(jf, "w", encoding="utf-8") as f:
            json.dump(job, f, indent=1)
        if os.path.exists(rf):
            os.remove(rf)
        exe, repaired_path = windows_python()
        if not exe:
            raise Stop(job["do"], "no python.exe on PATH or in Windows Python install dirs: the bridge is reachable only from Windows Python", EX_BLIND)
        env = dict(os.environ)
        if repaired_path:
            import form_fault as FF
            exe_dir = os.path.dirname(exe)
            env["PATH"] = "%s:%s" % (env["PATH"], exe_dir) if env.get("PATH") else exe_dir
            FF.repaired("python.exe absent from PATH", "found %s in Windows install dirs and added %s to PATH" % (exe, exe_dir))
        soc, repaired_soc = windows_interop(env)
        if soc and repaired_soc:
            import form_fault as FF
            env["WSL_INTEROP"] = soc
            FF.repaired("WSL_INTEROP unset or dead", "using live socket %s" % soc)
        try:
            p = subprocess.run([exe, _win(os.path.abspath(__file__)), "--bridge-phase", _win(jf)], cwd=REPO,
                               env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=PHASE_S)
        except subprocess.TimeoutExpired:
            raise Stop(job["do"], "the bridge phase did not end in %d s (the hang guard)" % PHASE_S, EX_BLIND)
        with open(os.path.join(self.out, "phase_%s.log" % job["do"]), "w", encoding="utf-8") as f:
            f.write((p.stdout or "") + (p.stderr or ""))
        try:
            with open(rf, encoding="utf-8") as f:
                r = json.load(f)
        except (OSError, ValueError):
            raise Stop(job["do"], "the bridge phase wrote no result (exit %d): %s" % (
                p.returncode, " | ".join(((p.stdout or "") + (p.stderr or "")).strip().splitlines()[-4:])), EX_BLIND)
        return r

    def stage(self, cfg):
        import game_instance as G
        here = userdata(self.letter)
        saves = os.path.join(here, "Saves")
        others = [userdata(n) for n in G.instances() if n != self.letter]
        rb_hash = rebuild_digest(cfg, REPO)
        (action, name, why), got = recover_walk_save(self.want, cfg["save"], self.mod, here, others,
                                                     self.rebuild, rebuild_hash=rb_hash)
        if got:
            self.row("bring", "copied standing walk: %s" % ", ".join(_win(x) for x in got))
        if action == "rebuild" and not cfg.get("rebuild"):
            raise Stop("save", "%s cannot be loaded (%s) and walk_stage.json has no rebuild steps" % (cfg["save"], why))
        self.row("decide", "%s %s: %s" % (action, name or "", why))
        if action == "rebuild":
            loads = rebuild_loads(cfg["rebuild"], self.game)
            for n in loads:
                got = bring_save([n], here, others)
                if got:
                    self.row("bring", "copied from the other game: %s" % ", ".join(_win(x) for x in got))
            self.row("classes", "; ".join(check_loads(loads, saves)) or "the rebuild loads no save it did not write")
        job = stage_job(cfg, action, name, self.mod, game=self.game, despite=self.despite)
        job["labels"] = getattr(self, "labels", None) or []
        job["look"] = look_entries(cfg, job["labels"], joint=bool(self.mods))
        t0 = time.time()
        r = self.phase(job)
        self.phase_result = r
        for s in r.get("steps") or []:
            self.row(s["step"], s["what"], s.get("s"))
        self.t = time.time()
        if r.get("steps"):
            self.row("bridge", "the phase's own start and finish (python.exe, connect, write)",
                     round(time.time() - t0 - sum(s.get("s") or 0 for s in r["steps"]), 1))
        if not r.get("ok"):
            raise Stop(r.get("step") or "stage", r.get("why") or "the bridge phase did not say why",
                       EX_BLIND if r.get("blind") else EX_FAULT)
        self.result = r
        if action != "load":                    # a new keeper: on disk, under its name, before READY names it
            f = os.path.join(saves, "%s.rws" % r.get("save"))
            for _ in range(30):
                if os.path.exists(f) and os.path.getsize(f) > 0:
                    break
                time.sleep(1)
            else:
                raise Stop("save", "save_game answered, but %s is not on disk" % f)
            if rb_hash:
                write_rebuild_stamp(saves, r.get("save"), rb_hash)
                cfg_save_path = os.path.join(saves, "%s.rws" % cfg["save"])
                if action == "rebuild" and os.path.exists(cfg_save_path) and os.path.getmtime(cfg_save_path) >= t0 - 2:
                    write_rebuild_stamp(saves, cfg["save"], rb_hash)
        if getattr(self, "launched", False):
            text = ""
            try:
                text = open(G.log_path(self.letter) if self.letter != "a" else _a_log(), encoding="utf-8",
                            errors="replace").read()
            except OSError:
                pass
            ex = first_log_exception(text)
            if ex:
                raise Stop("exception", "the cold load logged an exception: %s" % ex)
        return r

    # look ---------------------------------------------------------------------------------------------------------
    def look(self):
        """The judge's look at the close tiles (walk_look.py, a separate process: the staging above starts no model).
        -> the READY line's look part; Stop("look") with each fault printed first (exit 1), or COULD NOT LOOK (exit 2)."""
        rc, text = self.sh("look", [sys.executable, os.path.join(RIMFLOW, "walk_look.py"), "judge", self.out,
                                    "--mod", self.mod], timeout=LOOK_S)
        with open(os.path.join(self.out, "walk_look.log"), "w", encoding="utf-8") as f:
            f.write(text)
        try:
            with open(os.path.join(self.out, "walk_look.json"), encoding="utf-8") as f:
                rec = json.load(f)
        except (OSError, ValueError) as e:
            raise Stop("look", "COULD NOT LOOK: the look wrote no record (exit %d): %s; %s" % (
                rc, e, " | ".join(text.strip().splitlines()[-3:])), EX_BLIND)
        table = _win(os.path.join(self.out, "walk_look.md"))
        state = rec.get("state")
        if state == "READY" and rc == 0:
            self.row("look", "a fresh judge (%s) looked at every tile: no fault" % rec.get("model"))
            return "look READY (%s)" % table
        for line in rec.get("lines") or []:
            print(line, flush=True)
        if state == "NOT READY":
            import walk_look as WL      # the look's size: its defects by named_by, never a fault count to compare
            raise Stop("look", "%s (each above; %s)" % (WL.look_summary(rec), table), EX_FAULT)
        raise Stop("look", "COULD NOT LOOK: %s (%s)" % (rec.get("why") or "exit %d" % rc, table), EX_BLIND)


def _win(p):
    """A WSL path in its Windows spelling (python.exe reads it): /mnt/<d>/... -> D:\\..., the clone -> \\\\wsl.localhost\\..."""
    if not p.startswith("/"):
        return p
    import game_paths as GP
    if p.startswith("/mnt/"):
        return GP.wsl_to_win(p)
    try:
        r = subprocess.run(["wslpath", "-w", p], capture_output=True, text=True, timeout=60)  # budget: danger=a hung wslpath holds the walk's path step; evidence=none of a hang; longest=0.1s (3 runs of wslpath -w, SteveDesktop, 2026-12-10: 0.00 s each)
    except subprocess.TimeoutExpired:
        raise Stop("path", "wslpath -w %s did not answer" % p, EX_BLIND)
    if r.returncode != 0 or not r.stdout.strip():
        raise Stop("path", "wslpath -w %s: %s" % (p, (r.stderr or "").strip()), EX_BLIND)
    return r.stdout.strip()


def _a_log():
    import game_paths as GP
    return GP.PLAYER_LOG


AIMED_ENV = "RM_WALK_STAGE_AIMED"
LIST_ENV = "RM_WALK_STAGE_LIST"


def stage_main(a):
    """Three processes, one command: (1) aim this shell at the game and re-exec; (2) the list check, before the game is
    touched, then game_lock.run of (3) the staging itself, which holds the game's lock for its life."""
    import game_lock
    import game_names
    try:
        letter = game_lock.check_game(a.game)
    except Exception as e:  # noqa: BLE001 - an unknown name is refused by name
        print("NOT READY %s on %s: game: %s" % (a.mod, a.game, _one_line(e)))
        return EX_FAULT
    game = game_names.show(letter)
    if os.environ.get(AIMED_ENV) != letter:
        env = game_lock.aim_env(letter, dict(os.environ))
        exe, repaired_path = windows_python(env.get("PATH", ""))
        if exe and repaired_path:
            import form_fault as FF
            exe_dir = os.path.dirname(exe)
            env["PATH"] = "%s:%s" % (env["PATH"], exe_dir) if env.get("PATH") else exe_dir
            FF.repaired("python.exe absent from PATH", "found %s in Windows install dirs and added %s to PATH" % (exe, exe_dir))
        soc, repaired_soc = windows_interop(env)
        if soc and repaired_soc:
            import form_fault as FF
            env["WSL_INTEROP"] = soc
            FF.repaired("WSL_INTEROP unset or dead", "using live socket %s" % soc)
        env[AIMED_ENV] = letter
        env.pop(LIST_ENV, None)
        env.pop(HELD_ENV, None)
        sys.stdout.flush()
        os.execve(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:], env)
    mods = getattr(a, "mods", None) or []
    despite = getattr(a, "despite", None)
    despite = despite.strip() if isinstance(despite, str) and despite.strip() else None
    out = a.out or os.path.join(_showings(), "walk_stage_%s_%s" % (re.sub(r"\W+", "_", a.mod), _now()))
    R = Run(a.mod, game, out, a.spec, a.rebuild, a.config, mods=mods, despite=despite)
    R.letter = letter
    try:
        if mods:
            cfgs = [(m, load_config(m)) for m in mods]
            cfg = joint_config(cfgs, getattr(a, "save", None))
        else:
            cfg = load_config(a.mod, a.config)
            cfgs = [(a.mod, cfg)]
        R.grid = grid_key(cfgs)
        if os.environ.get(HELD_ENV) != "1":
            R.the_list()
            os.environ[LIST_ENV] = json.dumps({"want": R.want, "spec": R.spec, "rows": R.rows})
            os.environ[HELD_ENV] = "1"
            rc = game_lock.run(letter, "walk_stage %s (one-call walk staging)" % a.mod,
                               [sys.executable, os.path.abspath(__file__)] + sys.argv[1:] + ["--out", out],
                               despite=despite)
            if rc == game_lock.EX_HELD:
                print("NOT READY %s on %s: lock: the game is held (game_lock.py query %s); take another game" % (
                    a.mod, game, game), flush=True)
                return EX_HELD
            if rc == game_lock.EX_HIS:
                hint = "" if despite else '; if staging under pipe off game:%s, pass --despite-hold "<why>"' % game
                print("NOT READY %s on %s: lock: the game is under his hold (game_lock.py query %s)%s; take another game" % (
                    a.mod, game, game, hint), flush=True)
                return EX_HELD
            return rc
        got = json.loads(os.environ[LIST_ENV])
        R.want, R.spec, R.rows = got["want"], got["spec"], got["rows"]
        R.row("lock", "held: %s" % game)
        R.labels, R.notes = walk_labels(cfgs, joint=bool(mods))
        R.stale = [test_now_stale(REPO, m, None if mods else a.config) for m, _c in cfgs]
        R.deploy()
        R.game_up()
        r = R.stage(cfg)
        if getattr(a, "stage_only", False):
            _write_record(out, R, ok=True, result=r)
            print("STAGED %s on %s (no look; never shown to him as READY): save %s | captures %s" % (
                a.mod, game, r.get("save"), _win(out)), flush=True)
            return EX_OK
        looked = R.look()
        guard = KEPT_GUARD if getattr(a, "keep_guard", False) else guard_off(letter)
    except Stop as e:
        fe = (getattr(R, "phase_result", None) or {}).get("first_exception")
        if fe:
            print("first exception: %s" % fe, flush=True)
        print("NOT READY %s on %s: %s: %s" % (a.mod, game, e.step, _one_line(e.why)), flush=True)
        _write_record(out, R, ok=False, why="%s: %s" % (e.step, e.why))
        return e.code
    total = sum(x["s"] for x in R.rows)
    _write_record(out, R, ok=True, result=r)
    gk = os.path.join(out, "grid_key.md")
    with open(gk, "w", encoding="utf-8") as f:
        f.write(grid_key_md(R.grid, r.get("save"), R.labels))
    for note in R.notes:
        print("note: %s" % note, flush=True)
    print("READY %s on %s: save %s | list %d mods (%s) | captures %s | grid key %s | %s | %s | %.0f s | %s" % (
        a.mod, game, r.get("save"), len(R.want), R.spec["tier"], _win(out), _win(gk),
        labels_part(r.get("labels") or 0, R.notes, R.stale), looked, total, guard), flush=True)
    return EX_OK


# the READY line's guard part under --keep-guard: the pipeline's look before his walk (design/specs/2026-12-13-walk-brief-
# card-needs-the-look/boundary.md, the-pipeline-staging-keeps-the-guard); the walk is not offered to him yet
KEPT_GUARD = "guard kept on (--keep-guard: the pipeline's look; the walk is not offered to him yet)"


def guard_off(letter, pause=None):
    """A walk is for HIS look: the launch guard (it sinks every new game window and undoes a foreground steal) goes OFF
    for this game before READY -> the line READY prints. The owner, 2026-12-05: "update the machinery to understand a
    human walk review needs it off, and it should resume once the walk is complete and the game is released". It comes
    back at `./pipe on game:<name>` or the release of his OWNER hold (launch_behind.resume). A guard that cannot be
    shown off is not READY: Stop(EX_FAULT), or Stop(EX_BLIND) when the guard or the process could not be looked at."""
    if pause is None:
        import launch_behind
        pause = launch_behind.pause
    got = pause(letter)
    if not got["off"]:
        raise Stop("guard", got["line"], EX_BLIND if got["unknown"] else EX_FAULT)
    return got["line"] + "; it comes back at `./pipe on game:%s` or the release of his hold" % letter


def _showings():
    from rmpaths import rm_str
    return rm_str("showings")


def _write_record(out, R, ok, result=None, why=None):
    os.makedirs(out, exist_ok=True)
    rec = {"mod": R.mod, "mods": R.mods or [R.mod], "grid_key": getattr(R, "grid", None), "game": R.game, "ok": ok,
           "why": why, "rows": R.rows, "list": getattr(R, "want", None),
           "tier": (getattr(R, "spec", None) or {}).get("tier"), "result": result,
           "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    with open(os.path.join(out, "walk_stage.json"), "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1, default=str)


# --- the bridge phase (python.exe) ---------------------------------------------------------------------------------
def bridge_phase(job_path):
    job = json.load(open(job_path, encoding="utf-8"))
    res = {"ok": False, "steps": []}
    t = [time.time()]

    def step(name, what):
        now = time.time()
        res["steps"].append({"step": name, "s": round(now - t[0], 1), "what": what})
        t[0] = now

    def done():
        with open(job["result"], "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1, default=str)

    try:
        import bridge_concurrency_guard as BCG
        import rimbridge_client as rbc
        BCG.export_lineage()
        host, port, token = rbc.resolve_endpoint()
        B = rbc.RimBridge(host=host, port=port, token=token, timeout=time_budget.CALL_S).connect()
        call = lambda tool, **kw: B.call(tool, kw, check=False) or {}  # noqa: E731
        if job["do"] == "probe":
            rm = call("jawa/running_mods", details=False)
            mods = rm.get("packageIds")
            if isinstance(mods, list):
                res["running"] = [norm(m.get("packageId") if isinstance(m, dict) else m) for m in mods]
            res["ok"] = res.get("running") is not None
            res["raw_keys"] = sorted(rm)
            return done()
        _stage(job, call, res, step)
    except Exception as e:  # noqa: BLE001 - every failure is said in the result, never lost
        res.update(ok=False, blind=True, step=res.get("step") or "bridge", why="%s: %s" % (type(e).__name__, e))
    done()


def _stage(job, call, res, step):
    def fail(s, why, blind=False):
        res.update(ok=False, step=s, why=why, blind=blind)
        try:                                    # NOT READY prints the session's first exception beside its cause
            first = ((call("jawa/first_exception").get("session") or {}).get("firstException") or {})
            res["first_exception"] = str(first.get("text") or "") or None
        except Exception:  # noqa: BLE001 - the cause above is the answer; this is a courtesy read
            pass
        raise _Done()

    try:
        call("jawa/first_exception", action="arm", label="walk_stage %s" % job["mod"])
        act = job["action"]
        if act in ("load", "load_resave"):
            r = call("rimworld/load_game_ready", saveName=job["save"])
            if r.get("success") is False:
                fail("save", "load_game_ready %s refused: %s" % (job["save"], r.get("message") or r.get("error")))
            name = job["save"]
            step("load", "loaded %s" % name)
        else:
            name = _rebuild(job, call, step, fail)
        hs = (call("jawa/companion_handshake").get("game") or {})
        if hs.get("programState") != "Playing":
            fail("save", "after the load the game reads %s, not Playing" % hs.get("programState"), blind=True)
        res["handshake_save"] = hs.get("save")
        if act != "rebuild" and hs.get("save") != job["save"]:
            fail("save", "the bridge reads save %r loaded, not %s" % (hs.get("save"), job["save"]))
        # A load already known to have thrown cannot yield a ready walk. Refuse before the station work and
        # captures; keep the final tap below for exceptions raised while staging or shooting.
        fe = call("jawa/first_exception")
        first = (fe.get("window") or {}).get("firstException") or {}
        if fe.get("state") == "SEEN" and first:
            res["exception_state"] = fe["state"]
            fail("exception", "%s (tick %s)" % (first.get("text"), first.get("tick")))
        # a stage whose every station is bare is no walk (Ignition visit 3, 2026-12-05: the rebuild kept the map that its
        # scene had cleared at the scenario's end, and the judge's look found bare ground at every station)
        held = {}
        for s in job["stations"]:
            got = call("jawa/list_things", rect=",".join(str(int(v)) for v in s["rect"]), includePawns=True, limit=1)
            held[s["name"]] = got.get("countMatched")
        res["station_things"] = held
        if held and all(v == 0 and isinstance(v, int) for v in held.values()):     # a count not read decides nothing
            fail("stations", "every station is bare (no thing in any station rect): the save holds no staged scene%s" % (
                "; a rebuild that runs its scene to the end clears it: load the save the scene wrote with a step "
                "{\"load\": NAME}" if act == "rebuild" else ""))
        # a station that names what its scene stages must hold it: a hand-pinned rect goes stale when the stage map's
        # allocator moves the scene (Ignition visit 1, 2026-12-11: the Red sky rect showed the incoming-fire station)
        for s in job["stations"]:
            for d in s.get("holds") or []:
                got = call("jawa/list_things", rect=",".join(str(int(v)) for v in s["rect"]), defName=d,
                           includePawns=True, limit=1)
                n = got.get("countMatched") if got.get("success") is not False else None
                if n == 0 and isinstance(n, int):                                    # a count not read decides nothing
                    fail("stations", "station %s holds no %s in its rect %s: the rect is not where its scene staged it; "
                         "read the scene's origin in the rebuild's readings.json (members.<scene>.origin) and fix the "
                         "rect in walk_stage.json" % (s["name"], d, s["rect"]))
        step("stations", "things per station: %s" % held)
        k = call("jawa/kill_hostiles", destroyCorpses=True)
        if k.get("success") is False:
            fail("hostiles", "kill_hostiles refused: %s" % (k.get("message") or k.get("error")))
        ps = call("jawa/list_pawns", limit=2000).get("pawns")
        if not isinstance(ps, list):
            fail("hostiles", "list_pawns gave no list", blind=True)
        hostile = [p for p in ps if p.get("hostile") and not p.get("dead")]
        res["hostiles"] = len(hostile)
        if hostile:
            fail("hostiles", "%d hostile pawn(s) left after kill_hostiles: %s" % (
                len(hostile), [p.get("label") or p.get("def") for p in hostile[:5]]))
        step("hostiles", "0 hostile pawns (%s killed)" % k.get("killed"))
        # the walk's crew gets food and water and full needs (WreckedMachines review 005, WM5-1: no drink, every Jawa
        # dehydrated by morning and one in a psychotic break on his showcase); walk_stage.json "provision": "off: <why>"
        # keeps a walk that shows hunger, thirst or scarcity bare
        import provision
        pv = job.get("provision")
        off = pv.split(":", 1)[1].strip() if isinstance(pv, str) and pv.strip().lower().startswith("off:") else None
        if pv not in (None, True) and not off:
            fail("provision", "walk_stage.json provision is %r: absent, or \"off: <the hunger, thirst or scarcity the walk "
                 "shows>\"" % (pv,))
        rep = provision.provide(call, off=off)
        res["provision"] = rep
        if rep["state"] not in (provision.PROVISIONED, provision.OFF, provision.NO_COLONISTS):
            fail("provision", provision.line(rep), blind=rep["state"] == provision.COULD_NOT_LOOK)
        step("provision", provision.line(rep))
        call("rimworld/pause_game", pause=True)
        a = call("rimworld/get_game_info").get("ticksGame")
        time.sleep(2)
        b = call("rimworld/get_game_info").get("ticksGame")
        if a is None or a != b:
            fail("pause", "ticksGame %s -> %s over 2 s" % (a, b), blind=a is None)
        res["tick"] = b
        step("pause", "paused at tick %s" % b)
        # a window over the map spoils every capture (ArchSmall 2026-12-11: VEF's "New faction: Rough outlander union" covered
        # all 34 station pictures and the stage still said READY). VEF opens them a few frames after the load, so they are
        # answered here, after the 2 s pause read, each with its one approved answer (quiet_site.MODAL_HANDLERS)
        answered, left = answer_load_windows(call)
        res["load_windows"] = answered
        if left:
            fail("windows", "a window still covers the map: %s" % "; ".join(left))
        step("windows", "answered %d load window(s)" % len(answered) if answered else "no load window open")
        labels = (job.get("labels") or []) + (job.get("signposts") or [])
        if labels:
            _place_labels(labels, call, res, fail)
            step("labels", "%d station labels placed (tag %s)%s" % (res["labels"], LABEL_TAG, (
                "; %d older sign(s) restating a station removed" % res["superseded"]) if res.get("superseded") else ""))
        if act == "load_resave" or act == "rebuild":
            keep = job["resave"] if act == "load_resave" else job["save_as"]
            name = _keeper(call, keep, fail) or name
            step("save", "saved %s" % name)
        res["save"] = name
        if labels:                              # the save that READY names carries its labels: a later load shows them
            sc = call("jawa/review_label", action="save_sidecar", saveName=name)
            got = sc.get("added")
            if sc.get("success") is False or not isinstance(got, int) or got < res["labels"]:
                fail("labels", "the sign sidecar of %s holds %s label(s), not the %d station labels: %s" % (
                    name, got, res["labels"], sc.get("message") or sc.get("error") or sc.get("sidecarError") or "no why"))
            res["sidecar"] = got
        call("jawa/clear_ui")
        mi = call("jawa/map_info")
        sx, sz = mi.get("sizeX"), mi.get("sizeZ")
        if not (isinstance(sx, int) and isinstance(sz, int)):
            fail("capture", "jawa/map_info gave no map size (%s, %s)" % (sx, sz), blind=True)
        # Hide floating review_label banners while capturing whole.png and close tiles so adjacent station signs
        # never occlude a station picture or leak OPEN lines to the judge, then restore them for the owner's walk.
        call("jawa/review_label", action="hide")
        try:
            shots, missing = {}, []
            for s in job["stations"]:
                rc = clamp_rect(s["rect"], sx, sz)
                if rc is None:
                    missing.append("%s (its rect %s is off the %dx%d map)" % (s["name"], s["rect"], sx, sz))
                    continue
                x, z, w, h = rc
                r = shoot_rect(call, x, z, w, h, "walkstage_%s_%d" % (re.sub(r"\W+", "_", s["name"]), time.time_ns() // 1000000))
                src = r.get("path") or r.get("filePath")
                folder = os.path.join(job["out"], s["mod"]) if s.get("mod") else job["out"]     # a joint walk: per mod
                os.makedirs(folder, exist_ok=True)
                key = "%s/%s" % (s["mod"], s["name"]) if s.get("mod") else s["name"]
                dst = os.path.join(folder, re.sub(r"[^\w.-]+", "_", s["name"]) + (os.path.splitext(src)[1] if src else ".png"))
                if src and os.path.exists(src):
                    shutil.copyfile(src, dst)
                    shots[key] = dst
                else:
                    missing.append("%s (%s)" % (key, r.get("message") or r.get("error") or "no file: %s" % src))
            res["captures"] = shots
            if missing:
                fail("capture", "%d station(s) gave no picture: %s" % (len(missing), ", ".join(missing[:6])), blind=True)
            # the close captures for the judge's look (walk_look.py; design/specs/2026-12-13-walk-needs-a-judged-look): each
            # station shot in tiles of at most CAPTURE_W x CAPTURE_H cells at a measured CAPTURE_PPC px a cell
            # (modcheck/play_zoom.py: a probe learns the zoom, each shot is checked on its reply), which walk_look cuts into
            # the crops its judge reads; each station's own picture goes to its judge as the whole view. A tile that is not
            # shot stays absent: walk_look reads it as a staging fault, never a pass.
            import walk_look as WL
            mc = os.path.join(HERE, "modcheck")
            if mc not in sys.path:
                sys.path.insert(0, mc)
            import play_zoom
            entries = [dict(e, overview=os.path.relpath(shots[e["key"]], job["out"]).replace("\\", "/"))
                       if e.get("key") in shots else e for e in job.get("look") or []]
            cal, session = play_zoom.Calibration(), _Session(call)
            # each tile is one shot: the zoom and the screen are learned first, and the tiles shrink to what one shot
            # holds (a stitched tile has seams that the judge reads as faults: Steve2, GimmeSomeSlack look arrival 2)
            size, probe = None, next((c for c in (clamp_rect(e["rect"], sx, sz) for e in entries) if c), None)
            if probe:
                try:
                    play_zoom.calibrate(session, cal, (probe[0], probe[1], min(probe[2], WL.CAPTURE_W),
                                                       min(probe[3], WL.CAPTURE_H)), "walklook_zoom", _TileFail)
                    size = WL.tile_size(*play_zoom.fit(cal, WL.CAPTURE_PPC))
                except _TileFail as e:      # each tile's own shot probes again and names its failure
                    res["zoom"] = str(e)
            doc = WL.plan(entries, sx, sz, size)
            for st in doc["stations"]:
                for t in st["tiles"]:
                    fname = "walklook_%s_%s_%d" % (re.sub(r"\W+", "_", st["key"]), t["name"], time.time_ns() // 1000000)
                    try:
                        src = play_zoom.local_path(play_zoom.shoot(session, cal, t["rect"], WL.PADDING, WL.CAPTURE_PPC, fname,
                                                                   _TileFail, one_shot=True))
                    except _TileFail as e:
                        t["error"] = str(e)
                        continue
                    dst = os.path.join(job["out"], t["file"])
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    if src and os.path.exists(src):
                        shutil.copyfile(src, dst)
            # the quiet reading of every map, taken with the tiles (site_watch.py): walk_look judges it before any judge
            # starts, and a breach makes the look SITE (RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED)
            import site_watch as SW
            doc["site"] = SW.census(lambda tool, params: call(tool, **params), trigger="walk_stage capture")
            doc["declared"] = list(WL.WALK_DECLARED) + list(job.get("declared") or [])
            WL.write_stations(job["out"], doc)
            have = WL.present(job["out"], doc)
            res["tiles"] = {k: have[k] for k in ("files", "planned")}
            step("capture", capture_line(shots, have))
        finally:
            call("jawa/review_label", action="show")
        c = call("rimworld/get_game_info").get("ticksGame")
        if c != b:
            fail("pause", "the game moved during the captures: tick %s -> %s" % (b, c))
        fe = call("jawa/first_exception")
        win = fe.get("window") or {}
        first = win.get("firstException") or {}
        res["exception_state"] = fe.get("state")
        if fe.get("state") == "SEEN" and first:
            fail("exception", "%s (tick %s)" % (first.get("text"), first.get("tick")))
        if fe.get("state") not in ("NONE_SEEN", "SEEN"):
            fail("exception", "the first-exception tap reads %s: %s" % (fe.get("state"), fe.get("blind")), blind=True)
        step("exception", "none seen since the load")
        res["ok"] = True
    except _Done:
        pass


class _TileFail(Exception):
    """play_zoom.shoot's failure: a tile it could not shoot at the measured zoom stays absent (a staging fault)."""


class _Session(object):
    """play_zoom.shoot's session over the bridge phase's call(tool, **kw)."""

    def __init__(self, call):
        self._call = call

    def call(self, tool, **kw):
        return self._call(tool, **kw)


class _Done(Exception):
    pass


def answer_load_windows(call):
    """-> (answered, left): each known load window (quiet_site.MODAL_HANDLERS: VEF's Dialog_NewFactionSpawning -> "Don't
    ask for this faction again", the save's world stays as it is) answered, and what still covers the map (an unknown force-pause window, or
    a handler that failed). The same broker as scene.py's load settle."""
    md = os.path.join(HERE, "modcheck")
    if md not in sys.path:
        sys.path.append(md)
    import quiet_site

    class _Hands(object):
        def call(self, tool, **args):
            return call(tool, **args)

    qs = quiet_site.QuietSite(_Hands(), controls=["modal_broker"])
    got = qs.modals()
    answered = ["%s -> %s" % (h["type"].rsplit(".", 1)[-1], h["handler"].split(" ", 1)[-1]) for h in got["handled"]]
    return answered, list(qs.problems)


def superseded_signs(listed, labels):
    """-> (dropped, kept): the labels of `listed` (jawa/review_label list rows) that an older sign layer left on the map
    and that only restate a station of `labels` (their text or sub holds a station's name), and the other old labels. A
    label of the station layer itself (tag LABEL_TAG) is neither. A keeper save built before walk_stage.json carried the
    stations has one such sign per station, drawn over the station labels (UtilityCreatures walk_v6: seven)."""
    names = [str(lb["name"]).lower() for lb in labels if lb.get("name")]
    dropped, kept = [], []
    for row in listed:
        if not isinstance(row, dict) or row.get("tag") == LABEL_TAG:
            continue
        text = ("%s %s" % (row.get("text") or "", row.get("sub") or "")).lower()
        (dropped if any(re.search(r"\b%s\b" % re.escape(n), text) for n in names) else kept).append(row)
    return dropped, kept


def _place_labels(labels, call, res, fail):
    """Clear this map's walk_station labels and the older signs that only restate a station, add one label per station
    (label_ops), read back one per station. -> res["labels"], res["superseded"]."""
    mi = call("jawa/map_info")
    sx, sz = mi.get("sizeX"), mi.get("sizeZ")
    if not (isinstance(sx, int) and isinstance(sz, int)):
        fail("labels", "jawa/map_info gave no map size (%s, %s)" % (sx, sz), blind=True)
    ops = label_ops(labels, sx, sz)
    call("jawa/review_label", action="clear", tag=LABEL_TAG)
    old_rows = call("jawa/review_label", action="list").get("labels")
    dropped, kept = superseded_signs(old_rows if isinstance(old_rows, list) else [], labels)
    res["superseded"] = len(dropped)
    if dropped:         # the tool clears by tag only: clear the map's labels, put back the ones that restate no station
        call("jawa/review_label", action="clear", tag="")
        back = ["%d|%d|%s|%s|#ffd27f|medium|%s" % (
            row["x"], row["z"], str(row.get("text") or "").replace("|", "/"),
            str(row.get("sub") or "").replace("|", "/"), row.get("tag") or "") for row in kept]
        if back:
            call("jawa/review_label", action="add", ops="\n".join(back))
    r = call("jawa/review_label", action="add", tag=LABEL_TAG, ops="\n".join(ops))
    if r.get("installed") is False:
        fail("labels", "the label drawer is not installed: %s" % r.get("installError"), blind=True)
    if r.get("refused"):
        fail("labels", "%d station label(s) refused: %s" % (len(r["refused"]), "; ".join(map(str, r["refused"][:3]))))
    got = call("jawa/review_label", action="list").get("labels")
    if not isinstance(got, list):
        fail("labels", "jawa/review_label list gave no list", blind=True)
    n = len([lb for lb in got if isinstance(lb, dict) and lb.get("tag") == LABEL_TAG])
    left = superseded_signs(got, labels)[0]
    if left:
        fail("labels", "%d older sign(s) that restate a station are still on the map: %s" % (
            len(left), "; ".join(str(lb.get("text"))[:40] for lb in left[:3])))
    if n != len(ops):
        fail("labels", "%d station label(s) on the map for %d stations" % (n, len(ops)))
    res["labels"] = n


def _rebuild_tail(text, limit=3):
    """-> last `limit` non-empty lines of a failed rebuild child's output, skipping trailing `[scene-telemetry]` and
    `[bridge split]` footer lines when substantive lines (such as `REFUSED: ...`) precede them."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    body = [ln for ln in lines if not ln.startswith(("[scene-telemetry]", "[bridge split]"))]
    return (body or lines)[-limit:]


def _rebuild(job, call, step, fail):
    rb = job["rebuild"]
    for s in rb["steps"]:
        if "ticks" in s:
            call("rimworld/step_game_ticks", ticks=int(s["ticks"]))
            step("rebuild", "%d ticks" % s["ticks"])
            continue
        if "load" in s:                 # the save a scene step wrote mid-run (a scene clears its stations at its end)
            # the exception window opens at the load of the save that is kept: the scene's own load of its stage map
            # (another mod list's map components) is the scene's to judge (Ignition rebuild, ArchSmall, 2026-12-11)
            call("jawa/first_exception", action="arm", label="walk_stage rebuild load %s" % s["load"])
            r = call("rimworld/load_game_ready", saveName=s["load"])
            if r.get("success") is False:
                fail("rebuild", "load_game_ready %s refused: %s" % (s["load"], r.get("message") or r.get("error")))
            step("rebuild", "loaded %s" % s["load"])
            continue
        argv = [sys.executable, os.path.join(job["repo"], s["run"])] + [a.replace("{out}", job["out"]) for a in s.get("args", [])]
        env = {k: v for k, v in os.environ.items() if k != DESPITE_ENV}
        if job.get("despite"):
            env[DESPITE_ENV] = job["despite"]
        try:
            p = subprocess.run(argv, cwd=job["repo"], capture_output=True, text=True, timeout=REBUILD_S, env=env)
        except subprocess.TimeoutExpired:
            fail("rebuild", "%s did not end in %d s (the hang guard)" % (s["run"], REBUILD_S), blind=True)
        combined = (p.stdout or "") + (p.stderr or "")
        with open(os.path.join(job["out"], "rebuild_%s.log" % os.path.basename(s["run"])), "w", encoding="utf-8") as f:
            f.write(combined)
        if p.returncode != 0:
            fail("rebuild", "%s exit %d: %s" % (s["run"], p.returncode, " | ".join(_rebuild_tail(combined))))
        step("rebuild", "%s ok" % os.path.basename(s["run"]))
    return job["save_as"]


def _keeper(call, name, fail):
    r = call("rimworld/save_game", saveName=name)
    if r.get("success") is False:
        fail("save", "save_game %s refused: %s" % (name, r.get("message") or r.get("error")))
    return name


# --- the item's acceptance -------------------------------------------------------------------------------------------
ACCEPT = "walk_stage_accept.json"


def _children_claude(root_pid):
    """-> pids of claude processes that descend from root_pid (read from /proc, or ps where /proc is absent)."""
    kids, found = {}, []
    if os.path.isdir("/proc"):
        for d in os.listdir("/proc"):
            if not d.isdigit():
                continue
            try:
                with open("/proc/%s/stat" % d) as f:
                    st = f.read()
                comm = st[st.index("(") + 1:st.rindex(")")]
                ppid = int(st[st.rindex(")") + 2:].split()[1])
                with open("/proc/%s/cmdline" % d, "rb") as f:
                    cmd = f.read().replace(b"\0", b" ").decode("utf-8", "replace")
            except (OSError, ValueError, IndexError):
                continue
            kids.setdefault(ppid, []).append((int(d), comm, cmd))
    else:
        # budget: danger=a hung ps holds the walk's game-process check; evidence=none of a hang; longest=0.1s (3 runs of ps -axo, SteveDesktop, 2026-12-10: 0.01 s each)
        r = subprocess.run(["ps", "-axo", "pid=,ppid=,args="], capture_output=True, text=True, check=True, timeout=30)
        for line in (r.stdout or "").splitlines():
            parts = line.strip().split(None, 2)
            if len(parts) < 3:
                continue
            try:
                pid, ppid = int(parts[0]), int(parts[1])
            except ValueError:
                continue
            cmd = parts[2]
            comm = os.path.basename(cmd.split(" ", 1)[0]) if cmd else ""
            kids.setdefault(ppid, []).append((pid, comm, cmd))
    todo = [root_pid]
    while todo:
        p = todo.pop()
        for pid, comm, cmd in kids.get(p, []):
            first = os.path.basename(cmd.split(" ", 1)[0]) if cmd else ""
            if comm == "claude" or first in ("claude", "claude.exe", "codex", "codex.exe"):
                found.append((pid, cmd))
            todo.append(pid)
    return found


def _watched(argv, log):
    """Run argv; poll its process tree for a model process every 0.2 s. -> (exit code, output, [model processes])."""
    seen = {}
    with open(log, "w", encoding="utf-8") as f:
        p = subprocess.Popen(argv, cwd=REPO, stdout=f, stderr=subprocess.STDOUT, text=True)
        while p.poll() is None:
            for pid, cmd in _children_claude(p.pid):
                seen[pid] = cmd
            time.sleep(0.2)
    return p.returncode, open(log, encoding="utf-8", errors="replace").read(), sorted(seen.items())


def accept_main(a):
    """The item's acceptance on a free game: a planted missing mod is refused by name; the real run is READY; then a
    fresh bridge read shows the save loaded, paused and 0 hostiles; a capture file per station; no model process."""
    import tempfile
    rec = {"mod": a.mod, "game": a.game, "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    import small_list as SL
    spec = SL.load_spec(REPO, a.mod)
    planted = dict(spec, requires=list(spec.get("requires") or []) + ["mandrake.rm.walkstageplantedmissing"])
    d = tempfile.mkdtemp(prefix="walk_stage_accept_")
    sp = os.path.join(d, "small_list.json")
    json.dump(planted, open(sp, "w"))
    me = [sys.executable, os.path.abspath(__file__), a.mod, "--game", a.game]
    rc, text, model = _watched(me + ["--spec", sp, "--out", os.path.join(d, "planted")], os.path.join(d, "planted.log"))
    rec["planted"] = {"exit": rc, "names_mod": "mandrake.rm.walkstageplantedmissing" in text.splitlines()[-1] if text else False,
                      "last": (text.strip().splitlines() or [""])[-1], "model_processes": model}
    rc, text, model = _watched(me + ["--stage-only"] + (["--rebuild"] if a.rebuild else []), os.path.join(d, "real.log"))
    last = (text.strip().splitlines() or [""])[-1]
    if rc == EX_HELD:                           # the game was taken between the caller's look and the claim: no record
        print("ACCEPT %s: COULD NOT RUN, %s is held: %s" % (a.mod, a.game, last))
        return EX_HELD
    m = re.search(r"captures (\S+)", last)
    out = m.group(1) if m else None
    rec["real"] = {"exit": rc, "last": last, "model_processes": model, "steps": [l for l in text.splitlines() if l.startswith("step ")]}
    if out:
        import game_paths as GP
        wout = GP.win_to_wsl(out)
        try:
            r = json.load(open(os.path.join(wout, "walk_stage.json"), encoding="utf-8"))
            cfg = load_config(a.mod)
            caps = (r.get("result") or {}).get("captures") or {}
            rec["captures"] = {s["name"]: (caps.get(s["name"]) if caps.get(s["name"]) and os.path.exists(
                GP.win_to_wsl(caps[s["name"]])) else None) for s in cfg["stations"]}
            rec["record"] = os.path.join(out, "walk_stage.json")
        except (OSError, ValueError, Stop) as e:
            rec["captures_error"] = str(e)
        # the fresh read, a separate process: save, paused, hostiles
        R = Run(a.mod, a.game, wout)
        import game_lock
        R.letter = game_lock.check_game(a.game)
        try:
            rec["read"] = game_lock_run_read(R)
        except Stop as e:
            rec["read"] = {"error": str(e)}
    rec["verdict"] = verdict(rec, load_config(a.mod))
    path = os.path.join(REPO, "design", "concepts", a.mod, "version", ACCEPT)
    json.dump(rec, open(path, "w", encoding="utf-8"), indent=1, default=str)
    print("ACCEPT %s: %s (%s)" % (a.mod, rec["verdict"]["result"], path))
    for k, v in rec["verdict"]["rows"]:
        print("  %-28s %s" % (k, v))
    return 0 if rec["verdict"]["result"] == "PASS" else 1


def game_lock_run_read(R):
    """A fresh bridge read under the game's lock: {save, programState, paused, hostiles}."""
    import game_lock
    job = os.path.join(R.out, "job_read.json")
    rf = os.path.join(R.out, "result_read.json")
    json.dump({"do": "read", "result": _win(rf)}, open(job, "w"))
    if os.path.exists(rf):
        os.remove(rf)
    exe, _ = windows_python()
    if not exe:
        raise Stop("read", "no python.exe on PATH or in Windows Python install dirs: the bridge is reachable only from Windows Python", EX_BLIND)
    rc = game_lock.run(R.letter, "walk_stage accept: a fresh read", [exe, _win(os.path.abspath(__file__)),
                                                                     "--bridge-phase", _win(job)])
    try:
        return dict(json.load(open(rf, encoding="utf-8")), exit=rc)
    except (OSError, ValueError):
        raise Stop("read", "the fresh read wrote nothing (exit %s)" % rc, EX_BLIND)


def verdict(rec, cfg):
    p, r, rd = rec.get("planted") or {}, rec.get("real") or {}, rec.get("read") or {}
    caps = rec.get("captures") or {}
    rows = [
        ("planted_exits_nonzero", p.get("exit") not in (None, 0)),
        ("planted_names_the_mod", bool(p.get("names_mod"))),
        ("real_exits_0_ready", r.get("exit") == 0 and str(r.get("last", "")).startswith(("READY", "STAGED"))),
        ("read_save_loaded", bool(rd.get("save")) and rd.get("programState") == "Playing"),
        ("read_paused", rd.get("paused") is True),
        ("read_zero_hostiles", rd.get("hostiles") == 0),
        ("capture_per_station", bool(caps) and len(caps) == len(cfg["stations"]) and all(caps.values())),
        ("no_model_process", not p.get("model_processes") and not r.get("model_processes")),
    ]
    return {"result": "PASS" if all(v for _, v in rows) else "FAIL", "rows": [(k, "PASS" if v else "FAIL") for k, v in rows]}


def verify_main(a):
    """The item's check: the committed acceptance record reads PASS, and its captures exist on this machine."""
    path = os.path.join(REPO, "design", "concepts", a.mod, "version", ACCEPT)
    try:
        rec = json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        print("FAIL: no acceptance record %s (run: walk_stage.py accept %s --game <free game>)" % (path, a.mod))
        return 1
    except (OSError, ValueError) as e:
        print("COULD NOT LOOK: %s: %s" % (path, e))
        return 2
    v = verdict(rec, load_config(a.mod))
    import game_paths as GP
    gone = [n for n, c in (rec.get("captures") or {}).items() if not c or not os.path.exists(GP.win_to_wsl(c))]
    ok = v["result"] == "PASS" and not gone
    print("%s %s: acceptance of %s%s" % ("PASS" if ok else "FAIL", a.mod, rec.get("at"),
                                        "; captures missing on disk: %s" % gone[:5] if gone else ""))
    return 0 if ok else 1


def _read_phase(job, call, res):
    hs = call("jawa/companion_handshake").get("game") or {}
    a = call("rimworld/get_game_info").get("ticksGame")
    time.sleep(2)
    b = call("rimworld/get_game_info").get("ticksGame")
    ps = call("jawa/list_pawns", limit=2000).get("pawns")
    if not hs:      # an empty answer is a game not read, never a game that is up with no save
        res.update(ok=False, why="jawa/companion_handshake gave no game: the game state was not read")
        return
    res.update(ok=True, save=hs.get("save"), programState=hs.get("programState"), paused=(a is not None and a == b),
               tick=b, hostiles=len([p for p in ps if p.get("hostile") and not p.get("dead")]) if isinstance(ps, list) else None)


def joint_offer_main(root=REPO):
    """Print the joint walk the pipeline offers now: the mods at his_walk when two or more stand there. Exit 0."""
    import glob
    stages = {}
    for p in sorted(glob.glob(os.path.join(root, "design", "concepts", "*", "version", "stage_record.json"))):
        try:
            stages[os.path.basename(os.path.dirname(os.path.dirname(p)))] = json.load(open(p, encoding="utf-8")).get("stage")
        except (OSError, ValueError) as e:
            print("COULD NOT LOOK: %s: %s" % (p, e))
            return 2
    at = joint_offer(stages)
    if at:
        print("JOINT WALK OFFERED: %s stand at his_walk: walk_stage.py joint %s --game <free game>" % (
            ", ".join(at), " ".join(at)))
    else:
        print("no joint walk: %d mod(s) at his_walk (a joint walk needs two)" % len(
            [m for m, s in stages.items() if s == "his_walk"]))
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--bridge-phase"]:
        job = json.load(open(argv[1], encoding="utf-8"))
        if job["do"] == "read":
            import rimbridge_client as rbc
            res = {}
            try:
                host, port, token = rbc.resolve_endpoint()
                B = rbc.RimBridge(host=host, port=port, token=token, timeout=time_budget.CALL_S).connect()
                _read_phase(job, lambda tool, **kw: B.call(tool, kw, check=False), res)
            except Exception as e:  # noqa: BLE001
                res.update(ok=False, why="%s: %s" % (type(e).__name__, e))
            json.dump(res, open(job["result"], "w"), default=str)
            return 0
        bridge_phase(argv[1])
        return 0
    if argv[:1] == ["tweaks"]:
        ap = argparse.ArgumentParser(prog="walk_stage.py tweaks", description="show optional Tweak looks")
        ap.add_argument("mod")
        a = ap.parse_args(argv[1:])
        import tweak
        try:
            print("\n".join(tweak.walk_lines(REPO, a.mod)) or "No gathered visual Tweaks")
        except (OSError, ValueError, tweak.Refused, Stop) as e:
            print(f"UNMEASURED: {e}", file=sys.stderr)
            return 2
        return 0
    if argv[:1] == ["joint-offer"]:
        return joint_offer_main()
    if argv[:1] == ["joint"]:
        ap = argparse.ArgumentParser(prog="walk_stage.py joint", description="stage one walk of several mods: the union "
                                     "of their small lists, each mod's stations (design/specs/2026-11-28-joint-walk/boundary.md)")
        ap.add_argument("mods", nargs="+")
        ap.add_argument("--game", required=True, help="ArchBig or ArchSmall (any letter case)")
        ap.add_argument("--rebuild", action="store_true", help="rebuild the joint map even when the save is on the list")
        ap.add_argument("--save", default=None, help="the joint save's name (default JOINT_<Mod>_<Mod>_WALK)")
        ap.add_argument("--out", default=None, help="the capture folder")
        ap.add_argument("--despite-hold", dest="despite", metavar="WHY", default=None,
                        help="stage onto a game held by `pipe off game:<g>`, on purpose: why")
        a = ap.parse_args(argv[1:])
        a.mod, a.spec, a.config = "+".join(a.mods), None, None
        return stage_main(a)
    if argv[:1] in (["accept"], ["verify"]):
        ap = argparse.ArgumentParser(prog="walk_stage.py " + argv[0])
        ap.add_argument("mod")
        ap.add_argument("--game", default="ArchSmall")
        ap.add_argument("--rebuild", action="store_true")
        a = ap.parse_args(argv[1:])
        return accept_main(a) if argv[0] == "accept" else verify_main(a)
    ap = argparse.ArgumentParser(prog="walk_stage.py", description=__doc__.split("\n")[0])
    ap.add_argument("mod")
    ap.add_argument("--game", required=True, help="ArchBig or ArchSmall (any letter case)")
    ap.add_argument("--rebuild", action="store_true", help="rebuild the walk map even when the save is on the list")
    ap.add_argument("--spec", default=None, help="a small_list.json to read instead of the mod's own (a test plants here)")
    ap.add_argument("--config", default=None, help="a walk_stage.json to read instead of the mod's own")
    ap.add_argument("--out", default=None, help="the capture folder (default: <data root>/showings/walk_stage_<Mod>_<time>)")
    ap.add_argument("--despite-hold", dest="despite", metavar="WHY", default=None,
                    help="stage onto a game held by `pipe off game:<g>`, on purpose: why")
    ap.add_argument("--stage-only", action="store_true",
                    help="stage with no judge's look and print STAGED, never READY (the stager's own acceptance)")
    ap.add_argument("--keep-guard", action="store_true",
                    help="leave the launch guard on at READY (the pipeline's look before his walk; not offered to him)")
    return stage_main(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
