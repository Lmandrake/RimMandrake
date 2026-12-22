#!/usr/bin/env python3
"""maturation.py: the Maturation Pipeline's spine. Where each mod version stands, what its next step is, and the one
door it moves through.

Item RIMMANDRAKE_BUILD_MATURATION_SPINE_WHILE_DESIGN_STILL_MOVES; plan design/plans/2026-11-14-maturation-pipeline-build.md
(slice 1); spec design/specs/2026-11-13-maturation-pipeline.md. The owner, 2026-11-14: "I suspect it would be wise to start
a builder on the maturation pipeline even as we develop its components together now. Just so it's ready faster."

    python3 src/RimMandrake/rimflow/maturation.py seed [MOD ...]      write version/stage_record.json for each mod that has
                                                                      none, from its journal, VERSION.json and the detached-run
                                                                      records (--no-live: not the run records); never overwrites
    python3 src/RimMandrake/rimflow/maturation.py show MOD            the record, and spend per stage
    python3 src/RimMandrake/rimflow/maturation.py next MOD [--json]   the current stage's exit tests, its hand steps, one NEXT
    python3 src/RimMandrake/rimflow/maturation.py advance MOD --to STAGE --by SEAT --why "..."
            [--steward-confirms "..."] [--conductor-decision "..."] [--owner-said "..."] [--waits-on "..."] [--json]
    python3 src/RimMandrake/rimflow/maturation.py next-version MOD --by SEAT --why "..."   the record of VERSION.json's new version
    python3 src/RimMandrake/rimflow/maturation.py spend MOD --stage STAGE --tokens N [--usd X] [--wall-s S] --source RUN
            [--estimate]
    python3 src/RimMandrake/rimflow/maturation.py owner-row MOD --test CHECK --verdict PASS|FAIL --owner-said "<his words>"
            [--by-card C] [--visit N] [--dry-run]   the user's own verdict on a check: one new row after its newest, by OWNER, the
                                                                      run's facts kept, `overrules` naming the old row; no gate holds it
                                                                      (design/specs/2026-12-14-owner-row/boundary.md)
        --root DIR   read and write design/concepts under DIR instead of this repo (the selftest's temp tree)

Stages are words, the spec's numbers beside them: intake, designer (Stage 1), preflight (2), offline_build (3),
blind_challenge (Stages 4 and 5, one stage, tests first), in_game (6), pre_human (7), his_walk (8), passed.

advance refuses (exit 1) an out-of-order move (forward one stage, back only along the spec's roads), a move while the
journal holds the stage (a "kind hold" intervention line with no later "kind release" for it), a record whose version is
not VERSION.json's, a failing exit test, a missing hand step, and a second blind round in one version without
--conductor-decision (one round per version, new tests only: round_scope). Every refusal is a refusal-contract verdict (refusal_contract.check runs on it before it is printed;
a malformed one exits 3). A move writes the record, appends one dated entry to the journal's history (what moved, why,
what was confirmed, the "Stage now" and "Waiting on" lines it replaced) and writes a new "Stage now" line that
maturation_now.py reads back to the same stage. --conductor-decision also writes the spec §5 intervention line.

    python3 src/RimMandrake/rimflow/maturation.py brief MOD [--out F]  slice 4: the mechanical half of an offline-build
                                                                      brief (refusals, bars not runnable, UNRUN scenes, the
                                                                      journal's Waiting on / Next, standing rules)
    python3 src/RimMandrake/rimflow/maturation.py launch MOD --budget-usd X --item ID [--model opus] [--seat BENCH]
            one capped detached builder on an offline-build mod with build work owed (detached_helper.py launch)

At the blind challenge (item RIMMANDRAKE_BUILD_BLIND_CHALLENGE_LAUNCHER_FOUR_MODS_PARKED): one round per version, on the
bars new or changed since the previous version (round_scope). `brief` writes a blind-challenge brief for cycle N (N = the record's cycles.total; the cycle_N folder is its record), from the mod's own test table and
files, its sealed "Steward's decisions" from the journal's intervention lines since the last cycle; `next` reads cycle
N's exit block and checks it against the record's files (read_exit; FORMAT_NOTES.md), names the launch when no cycle_N
folder exists, and keeps steward_confirms a hand step; `launch` launches one judge (opus or fable) when cycle N is owed.

At in-game acceptance (item RIMMANDRAKE_BUILD_IN_GAME_STAGE_LAUNCHER_PYRELANDS_ARRIVED_FIRST): `brief` writes the live
driver's brief for visit N (N = the moves into in_game; the visit_N folder is its record): every stage-6 check of the
test table with its exact command, what the newest blind cycle left owed to Stage 6, the bridge rules; `next` reads
visit N's exit block against its files (read_ingame_exit) and names the launch when no visit_N folder exists; `launch`
launches one live driver (opus) when visit N is owed and `rimflow bridge idle` says the bridge is takeable, and never
takes the bridge itself.

What is settled and tested here, and what stays a hand step (the open question named), is the plan's section 3 table.
This program has no timer and never retries; `launch` is the only way it starts work, through detached_helper.py with
--budget-usd (no default cap). Its caller on a timer is maturation_dispatch.py (the Dispatch step, its guard rails).
A blank "Steward's decisions" section does not refuse an offline-build launch (the owner, 2026-11-14 ~9 PM PST); the
brief carries a standing default, or version/steward_decisions.md when the Conductor writes one. MATURATION_DETACHED_HELPER
names a stand-in launcher (the selftest's fake). Holds are read from the journal only; a hold written only in a ledger
note is not seen (slice 2).
MATURATION_CLOCK (a unix time) pins the clock for the selftest. Selftest: selftest_maturation.py.
"""
import argparse
import datetime as dt
import glob
import inspect
import json
import os
import re
import shutil
import subprocess
import time
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import control_settings as CS
import fulltext  # noqa: E402
import maturation_now as MN     # noqa: E402  the journal readers: one parser, never a second one
import raid_pause as RP          # noqa: E402  raid tests are paused (owner, 2026-11-23)
import scene_size as SZ          # noqa: E402  an oversized live scene carries its evidence (owner, 2026-11-24)
import live_kinds as LK          # noqa: E402  the kinds of a live scene and the outcomes of its runs
import scene_verdicts as SV      # noqa: E402  the scene verdict ledger: a receipt is not a verdict (Bridge v2)
import refusal_contract as RC   # noqa: E402
import fixer_rule                # noqa: E402  the one fixer statement and test-2 list (fixer_rule.py)
import judge_certificate as JC   # noqa: E402  the pre-judgement certificate (PRE_JUDGEMENT_CERTIFICATE)
import own_cgroup               # noqa: E402  a history read is file cache outside the tick's memory limit
import build_match as BM         # noqa: E402  the Stage 6 exit's build match (owner, 2026-11-17)
import conductor_assert as CA     # noqa: E402  the Conductor's assertion that a passed check passes again (2026-12-10)
import look_notes as LN          # noqa: E402  his pinned passes that a fix moved (rule 2e, his card 2026-11-12)

UNM = "UNMEASURED"
RECORD = "version/stage_record.json"
# his Evidence-for-Ask ruling (2026-11-15): a new mod's first Design Version is 0.1.0 unless recorded evidence says
# otherwise, and the pipeline locks it itself (locked_by "pipeline", per_ruling this id)
EVIDENCE_FOR_ASK = "RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME"
# RIMMANDRAKE_COUNT_ADVANCE_REFUSALS_SO_A_LOOP_RINGS: the one brief `advance` judges with, and the family file
# infrastructure/state/judge_calibration/maturation_advance.json defines for it.
# ALARM-ONLY (RIMMANDRAKE_TUNE_ADVANCE_REFUSAL_ALARM_BLOCKS_NOTHING_AS_CODED): a trip tells the Conductor; `advance`
# never asks refusal_contract.may_judge, so it blocks nothing.
# Its counts run in a rolling 24 h and skip hand steps waiting on a person (refusal_contract.FAMILY_TUNING)
ADVANCE_FAMILY = "maturation_advance"
PAC = MN.PAC

# (word, maturation_now column, the spec's number, plain name, the words a "Stage now" line uses)
STAGES = (
    ("intake", "intake", "Intake", "ideas waiting", "Intake, ideas waiting"),
    ("designer", "1", "Stage 1", "Designer", "Stage 1, the Designer"),
    ("preflight", "2", "Stage 2", "Preflight", "Stage 2, preflight"),
    ("offline_build", "3", "Stage 3", "Offline build", "Stage 3, offline build"),
    ("blind_challenge", "4+5", "Stages 4 and 5", "Blind challenge, tests first",
     "Stages 4 and 5, the blind challenge (tests first)"),
    ("in_game", "6", "Stage 6", "In-game acceptance", "Stage 6, in-game acceptance"),
    ("pre_human", "7", "Stage 7", "Walk brief", "Stage 7, the walk brief"),
    ("his_walk", "8", "Stage 8", "His live walk", "Stage 8, his live walk"),
    ("passed", "passed", "Passed", "Version passed", "Version passed on his word"),
)
WORDS = [s[0] for s in STAGES]
COL = {s[0]: s[1] for s in STAGES}
WORD_OF_COL = {s[1]: s[0] for s in STAGES}
NUM = {s[0]: s[2] for s in STAGES}
NAME = {s[0]: s[3] for s in STAGES}
LINE = {s[0]: s[4] for s in STAGES}
# The roads back the spec draws (§3 map; rule 2 of validation_map_and_rules.md, carried). Forward is one stage only.
# Stage 7 has none: it writes his walk brief and judges nothing (owner, 2026-11-17, RIMMANDRAKE_FOLD_STAGE_SEVEN_INTO_WALK_
# BRIEF_NO_VETO); what it notices goes into the brief or onto a ticket.
ROADS_BACK = {
    "preflight": ("designer",),
    "blind_challenge": ("blind_challenge",),
    # in_game -> in_game: a failed line only the game can show stays Stage 6 work and opens the next visit (spec Stage 6
    # road back, "the lowest stage that can show the fault"; RIMMANDRAKE_CLOSE_OFFLINE_STAGE_ITEMS_OFFLINE_GAME_WAS_DEMANDED)
    "in_game": ("offline_build", "blind_challenge", "in_game"),
}
# "Offline stages never wait for a game" (spec §5). Only a Stage 6 record's runs may take the bridge or the game (Stage 8
# is his walk on his machine); every other stage's holder, fixer and steward is offline
# (RIMMANDRAKE_CLOSE_OFFLINE_STAGE_ITEMS_OFFLINE_GAME_WAS_DEMANDED).
OFFLINE_STAGES = ("intake", "designer", "preflight", "offline_build", "blind_challenge")
LIVE_NEEDS = ("game-up", "bridge")      # the model.NEEDS windows only a live game opens


def came_from_stage6(rec):
    """-> True when the stage record holds a move from in_game (this version's record: a road back from Stage 6 brought
    it to an offline stage), False when it holds none, None when there is no record to read. The `game_only` clause of
    a move and the tick's game-only exit read this one rule (RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_TEN:
    a road back of Pyrelands 0.2.0 outlived the version, and the tick took the exit on 0.3.0, refused every tick)."""
    if not isinstance(rec, dict):
        return None
    return any(isinstance(m, dict) and m.get("from") == "in_game" for m in rec.get("moves") or [])


def game_takeable(stage):
    """True only at in-game acceptance (Stage 6): the one stage whose runs get the live holder brief for game-only items.
    The Stage 3 builder takes a free game only for the live pass of a landed live plan (LIVE_IN_RUN_RULE); a fixer runs
    no live test (FIXER_LIVE_RULE)."""
    return stage == "in_game"


def game_only_cmd(mod, ids):
    """-> the move that returns a record parked at an offline stage to Stage 6 when its open road-back items are all
    faults only the game can show."""
    return ("python3 src/RimMandrake/rimflow/maturation.py advance %s --to in_game --game-only %s --by <SEAT> --why "
            "\"every open road-back item is a fault only the game can show\"" % (mod, ",".join(ids)))


# Blind rounds per version. His card of 11:58 PM PST 2026-11-29 (OWNER:1796025599905464933): "One round, new tests only
# (Recommended)"; it replaced his 2026-11-13 limit of three cycles per visit. Past it the Conductor decides (clause
# one_round); `pipe add <Mod> blind_cycles_total -1` grants one more.



def label(w):
    return "%s (%s)" % (NAME[w], NUM[w]) if w in NAME else str(w)


def col_of(w):
    return COL.get(w, UNM)


def now_ts():
    v = os.environ.get("MATURATION_CLOCK")
    return float(v) if v else dt.datetime.now(dt.timezone.utc).timestamp()


def iso(t):
    return dt.datetime.fromtimestamp(t, PAC).isoformat(timespec="seconds")


def pac_heading(t):
    d = dt.datetime.fromtimestamp(t, PAC)
    return "%s %s %s" % (d.strftime("%Y-%m-%d"), d.strftime("%I:%M %p").lstrip("0"), d.strftime("%Z"))


def mod_dir(root, mod):
    return os.path.join(root, "design", "concepts", mod)


def rel(mod, p):
    return "design/concepts/%s/%s" % (mod, p)


SRC_TIERS = ("RimMandrake", "RimStarWars", "RimUtinni")      # src/<tier>/<Mod>: the shipping tiers (NAMING_SCHEME_PLAN)


def _csproj_outputs(folder):
    """-> [(csproj path, its OutputPath resolved)] for each C# project under `folder` whose OutputPath lands in an
    Assemblies folder of the mod (the game-side assembly; a test project builds elsewhere)."""
    folder = os.path.abspath(folder)        # a relative root ("./src/...") would never match its normalized OutputPath
    out = []
    for dirpath, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in ("bin", "obj", ".git") and not d.startswith(".")]
        for fn in files:
            if not fn.endswith(".csproj"):
                continue
            p = os.path.join(dirpath, fn)
            with open(p, encoding="utf-8", errors="replace") as f:
                m = re.search(r"<OutputPath>([^<]+)</OutputPath>", f.read())
            if not m:
                continue
            dest = os.path.normpath(os.path.join(dirpath, m.group(1).strip().replace("\\", "/")))
            if os.path.basename(dest) == "Assemblies" and (dest + os.sep).startswith(folder.rstrip(os.sep) + os.sep):
                out.append((p, dest))
    return out


def game_build(root, mod):
    """-> {"state": "built" | "none" | UNM, "folder", "why"}: does the mod's source folder hold what a game can load?
    built: About/About.xml, and a DLL in each Assemblies folder that one of its C# projects builds into, or (no such
    project) Defs or Patches XML. none: no folder in any tier, no About.xml, a project's Assemblies folder with no DLL,
    or neither code nor XML. UNM: the folder could not be read (never built). Item
    RIMMANDRAKE_FIX_STAGE_THREE_EXIT_PASSES_WITH_NO_RUNTIME: Ignition 0.1.0 left Stage 3 with no DLL. A mod built inside
    other mods' folders is read in each folder that design/concepts/<Mod>/code_home.json names (mod_built.code_homes):
    built only when every one is (item RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER)."""
    import mod_built as MBT
    root = os.path.abspath(root)

    def read(rel):
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return None
        except OSError as e:
            return "{unreadable: %s}" % e        # read by code_homes as a file that does not parse: never a pass
    homes, problem = MBT.code_homes(mod, read, lambda rel: os.path.isdir(os.path.join(root, rel)))
    if problem:
        return {"state": "none", "folder": None, "why": problem}
    if not homes:
        return {"state": "none", "folder": None, "why": "no source folder src/<%s>/%s" % ("|".join(SRC_TIERS), mod)}
    if len(homes) == 1:
        return _game_build_folder(root, os.path.join(root, homes[0]["folder"]))
    each = [_game_build_folder(root, os.path.join(root, h["folder"])) for h in homes]
    for want in (UNM, "none"):
        bad = [g for g in each if g["state"] == want]
        if bad:
            return {"state": want, "folder": bad[0]["folder"], "why": "; ".join(g["why"] for g in bad)}
    return {"state": "built", "folder": each[0]["folder"], "why": "every home of %s is built: %s" % (
        mod, "; ".join(g["why"] for g in each))}


def _game_build_folder(root, folder):
    shown = os.path.relpath(folder, root)
    try:
        if not os.path.isfile(os.path.join(folder, "About", "About.xml")):
            return {"state": "none", "folder": shown, "why": "%s has no About/About.xml" % shown}
        projects = _csproj_outputs(folder)
        empty = [(p, d) for p, d in projects
                 if not any(f.lower().endswith(".dll") for f in (os.listdir(d) if os.path.isdir(d) else []))]
        if empty:
            return {"state": "none", "folder": shown, "why": "; ".join(
                "its C# project %s builds into %s, which holds no DLL" % (os.path.relpath(p, root), os.path.relpath(d, root))
                for p, d in empty)}
        if projects:
            return {"state": "built", "folder": shown, "why": "%s holds the DLL of each C# project (%s)" % (
                shown, ", ".join(os.path.relpath(d, root) for _p, d in projects))}
        xml = [p for p in glob.glob(os.path.join(folder, "**", "*.xml"), recursive=True)
               if {"Defs", "Patches"} & set(os.path.relpath(p, folder).split(os.sep)[:-1])]
        dll = glob.glob(os.path.join(folder, "Assemblies", "*.dll")) + glob.glob(os.path.join(folder, "*", "Assemblies",
                                                                                              "*.dll"))
        if xml or dll:
            return {"state": "built", "folder": shown, "why": "%s holds %d Defs or Patches XML file(s) and %d DLL(s)"
                    % (shown, len(xml), len(dll))}
        return {"state": "none", "folder": shown, "why": "%s holds no DLL and no Defs or Patches XML" % shown}
    except OSError as e:
        return {"state": UNM, "folder": shown, "why": "%s could not be read: %s: %s" % (shown, type(e).__name__, e)}


def read_text(root, mod, p):
    try:
        with open(os.path.join(mod_dir(root, mod), p), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def read_json(root, mod, p):
    t = read_text(root, mod, p)
    if t is None:
        return None, "no file"
    try:
        return json.loads(t), None
    except ValueError:
        return None, "unreadable JSON"


def write_text(root, mod, p, text):
    path = os.path.join(mod_dir(root, mod), p)
    tmp = path + ".tmp"
    os.makedirs(os.path.dirname(path), exist_ok=True)   # a concept seeded before its Lock has no version/ yet
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def dump(rec):
    return json.dumps(rec, indent=2, ensure_ascii=False) + "\n"


def load(root, mod):
    rec, _ = read_json(root, mod, RECORD)
    return rec


# ---- seeding: the record from what the hand-runs already wrote ------------------------------------------------------

def _since(hist, col):
    """-> (iso or UNMEASURED, how it was read): the earliest dated journal heading naming the stage, else the newest one
    naming the stage before it (that stage's end), else UNMEASURED."""
    named = [(t, h) for t, h in hist if col in MN.stages_named(h)]
    if named:
        t, h = min(named, key=lambda x: x[0])
        return t.isoformat(timespec="seconds"), "the earliest journal heading naming it: %s" % h
    i = WORDS.index(WORD_OF_COL[col]) if col in WORD_OF_COL else 0
    if i > 0:
        prev = COL[WORDS[i - 1]]
        named = [(t, h) for t, h in hist if prev in MN.stages_named(h)]
        if named:
            t, h = max(named, key=lambda x: x[0])
            return t.isoformat(timespec="seconds"), "the end of the stage before it, journal heading: %s" % h
    return UNM, "no dated journal heading names it"


# The token unit of a spend row is role_launch.stored_unit's, the one reader of a stored figure's unit
# (design/specs/2026-11-22-run-spend-and-model-alias/boundary.md).
TOKEN_UNIT = "weighted_v2"
UNSTATED = "unstated"


def row_unit(row):
    """-> the token unit of a spend row: its token_unit, else weighted_v1 (role_launch.stored_unit)."""
    import role_launch as RL
    return RL.stored_unit(row)


def _spend_row(r, stages):
    """One detached run (a maturation_now run view, which carries its record's token_unit) -> its spend entry, under
    the stage words it worked in, in its run's own unit (row_unit)."""
    import role_launch as RL
    usd = r.get("usd") if isinstance(r.get("usd"), (int, float)) else r.get("said_usd")
    return {"stage": stages[0], "stages": stages, "token_unit": row_unit(r),
            "model": r.get("model") or UNM, "tokens": r.get("tokens") if isinstance(
        r.get("tokens"), int) else UNM, "usd": usd if isinstance(usd, (int, float)) else UNM,
        "usd_from": "run record" if isinstance(r.get("usd"), (int, float)) else
        ("the run's own words" if isinstance(r.get("said_usd"), (int, float)) else UNM),
        "wall_s": round(r["wall_s"]) if isinstance(r.get("wall_s"), (int, float)) else UNM,
        "cap_tokens": RL.list_usd_to_weighted(r["cap"]) if isinstance(r.get("cap"), (int, float))
        and not isinstance(r.get("cap"), bool) else UNM,     # the record's budget_usd, as weighted tokens (2026-11-26)
        "unit": r.get("unit"), "source": "detached run %s (item %s)" % (r.get("unit"), r.get("item")),
        "kind": "measured"}


def _run_spend(m):
    """The detached runs maturation_now placed on this mod's stages -> spend entries (one per run, never twice)."""
    out, seen = [], set()
    for col, box in sorted((m.get("boxes") or {}).items()):
        for r in box.get("runs") or []:
            u = r.get("unit")
            if not u or u in seen:
                continue
            seen.add(u)
            stages = [WORD_OF_COL[c] for c in (r.get("stages") or [col]) if c in WORD_OF_COL] or [WORD_OF_COL.get(col)]
            out.append(_spend_row(r, stages))
    return out


def _designer_seed_row(v, mod):
    """VERSION.json's tokens_spent -> the seed's designer spend row, in the unit VERSION.json names, else unstated (the
    Designer's stage.json budget names no unit)."""
    u = v.get("token_unit")
    return {"stage": "designer", "stages": ["designer"], "tokens": v["tokens_spent"],
            "token_unit": u if isinstance(u, str) and u else UNSTATED, "usd": UNM,
            "wall_s": UNM, "source": rel(mod, "version/VERSION.json") + " tokens_spent",
            "kind": "mixed: measured and estimated charges, see VERSION.json measured_from"}


def seed_mod(root, mod, live=True, gathered=None):
    """-> (record, made). An existing record is returned untouched (made False): seeding never retypes state. One that
    exists but cannot be read raises ValueError and is left as it is
    (RIMMANDRAKE_KEEP_UNREADABLE_RECORD_WHEN_SEEDING_SAYS_NEVER)."""
    have = load(root, mod)
    if have is not None:
        return have, False
    if not _absent(os.path.join(mod_dir(root, mod), RECORD)):
        raise ValueError("%s: %s exists or cannot be looked at, and cannot be read; seeding writes over no record"
                         % (mod, rel(mod, RECORD)))
    m = None
    if gathered is not None:
        m = next((x for x in gathered.get("mods", []) if x["name"] == mod), None)
    if m is None:
        m = MN.read_mod(root, mod, MN.designer_names())
    col = m.get("column")
    if col not in WORD_OF_COL:
        raise ValueError("%s: its stage cannot be read (%s); write the journal's Stage now line first" % (mod, col))
    jtext = read_text(root, mod, "journal.md")
    hist = MN.parse_journal(jtext)["history"] if jtext else []
    since, since_from = _since(hist, col)
    v, _ = read_json(root, mod, "version/VERSION.json")
    v = v or {}
    t = now_ts()
    rec = {
        "schema": 1, "mod": mod, "version": m.get("version", UNM), "stage": WORD_OF_COL[col],
        "stage_label": label(WORD_OF_COL[col]), "since": since, "since_from": since_from,
        "at_door": bool(m.get("at_door")),
        "seeded": {"at": iso(t), "by": "maturation.py seed", "stage_read_from": m.get("stage_from", UNM),
                   "stage_line": m.get("stage_text", UNM)},
        "cycles": {"visit": 0, "total": 0}, "pre_human_arrivals": 0, "moves": [], "spend": [],
    }
    if isinstance(v.get("tokens_spent"), int):
        rec["spend"].append(_designer_seed_row(v, mod))
    if live:
        rec["spend"] += _run_spend(m)
        rec["seeded"]["run_records"] = "read" if isinstance(m.get("runs"), list) else UNM
    else:
        rec["seeded"]["run_records"] = "not read (--no-live)"
    lk = _mod_lock(root, mod)
    try:        # a record another process wrote while this one gathered its facts is returned, never written over
        have = load(root, mod)
        if have is not None:
            return have, False
        if not _absent(os.path.join(mod_dir(root, mod), RECORD)):
            raise ValueError("%s: %s appeared meanwhile and cannot be read; seeding writes over no record"
                             % (mod, rel(mod, RECORD)))
        write_text(root, mod, RECORD, dump(rec))
    finally:
        lk.close()
    return rec, True


# ---- the journal: holds, the Stage now line, the history entry -----------------------------------------------------

def held(jtext, stage):
    """True when the journal's last hold or release line for the stage is a hold (spec §5 item 5)."""
    ivs, _ = MN.parse_interventions(jtext or "", "journal")
    last = None
    for iv in ivs:
        if iv["stage"] == col_of(stage) and iv["kind"] in ("hold", "release"):
            last = iv["kind"]
    return last == "hold"


def _bullet(text, field):
    """-> (start, end) line indexes of the "- **<field>:**" bullet and its indented continuation, or None."""
    lines = text.split("\n")
    rx = re.compile(r"^\s*-\s*\*\*%s[^*]*:?\*\*" % re.escape(field))
    for i, ln in enumerate(lines):
        if rx.match(ln):
            j = i + 1
            while j < len(lines) and lines[j].startswith("  ") and not lines[j].lstrip().startswith("- **"):
                j += 1
            return i, j
    return None


def replace_bullet(text, field, new):
    """-> (text, the old bullet's text or None). A missing bullet is added under "## The mod as it stands"."""
    lines = text.split("\n")
    span = _bullet(text, field)
    if span:
        i, j = span
        old = " ".join(x.strip() for x in lines[i:j])
        return "\n".join(lines[:i] + [new] + lines[j:]), old
    for i, ln in enumerate(lines):
        if ln.startswith("## The mod as it stands"):
            k = i + 1
            while k < len(lines) and not lines[k].strip():
                k += 1
            return "\n".join(lines[:k] + [new] + lines[k:]), None
    return new + "\n" + text, None


def add_intervention(text, line):
    """The line goes at the end of the "### Conductor interventions" list (the first part of the history)."""
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        if ln.startswith("### Conductor interventions"):
            j, last = i + 1, i
            while j < len(lines) and not lines[j].startswith("#"):
                if lines[j].strip():
                    last = j
                j += 1
            at = last + 1
            pad = [""] if last == i else []
            return "\n".join(lines[:at] + pad + [line] + lines[at:])
    return text.rstrip("\n") + "\n\n### Conductor interventions\n\n" + line + "\n"


# ---- the exit tests --------------------------------------------------------------------------------------------------

LOCKED_BARS = "version/locked_bars.json"
PASS_RECORD_DIR = "version/passes"          # <version>.json, written once by the move to passed (spec section 3.7)


def locked_bars(root, mod, v=None):
    """-> (ids, None) from version/locked_bars.json, the bar ids recorded at Lock (maturation.py lock-bars); (None, None)
    when it is absent (a version locked before the record existed reads as before); (None, why) when it is unreadable or
    is another version's than VERSION.json's."""
    lb, err = read_json(root, mod, LOCKED_BARS)
    if lb is None:
        return None, (None if err == "no file" else "%s: %s" % (LOCKED_BARS, err))
    ids = lb.get("ids") if isinstance(lb, dict) else None
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i for i in ids) or len(set(ids)) != len(ids):
        return None, "%s holds no list of unique bar ids" % LOCKED_BARS
    if isinstance(v, dict) and lb.get("version") != v.get("version"):
        return None, ("%s records version %s's bars; VERSION.json names %s: record them with `maturation.py lock-bars "
                      "%s`" % (LOCKED_BARS, lb.get("version"), v.get("version"), mod))
    return ids, None


RUNNABLE_FLAGS = ("every_decider_runnable_today", "offline_green_today", "any_test_runnable_today")
MISSING_RUNNABLE_FLAGS_ERROR = "a bar lacks a true/false every_decider_runnable_today"


def _table_runnable(tt, v=None, locked=None):
    bars = tt.get("bars") if isinstance(tt, dict) else None
    if not isinstance(bars, list) or not bars:
        return None, "the table has no bars list"
    # RIMMANDRAKE_DERIVE_CHECKS_FROM_LOCKED_BARS: the table holds the locked version's bars, each once, and when the
    # lock recorded them (locked_bars.json) exactly those: a table that drops or invents a bar is no table of the version
    ids = [b.get("id") for b in bars if isinstance(b, dict)]
    if len(set(ids)) != len(ids) or None in ids:
        return None, "the table's bar ids are not unique (or one has none)"
    if locked is not None:
        miss, extra = [i for i in locked if i not in ids], [i for i in ids if i not in locked]
        if miss or extra:
            return None, ("the table's bars are not the %d locked bars: missing %s, not locked %s; remake the table from "
                          "the locked bars, or when his card changed them, `maturation.py lock-bars <Mod> --add/--remove "
                          "<id> --source OWNER:<tsn>`" % (len(locked), ", ".join(miss) or "none",
                                                           ", ".join(extra) or "none"))
    flags = [b.get("every_decider_runnable_today") for b in bars if isinstance(b, dict)]
    if len(flags) != len(bars) or not all(isinstance(f, bool) for f in flags):
        return None, MISSING_RUNNABLE_FLAGS_ERROR
    return [b.get("id", "?") for b in bars if b.get("every_decider_runnable_today") is not True], len(bars)


def _str_list(v):
    if isinstance(v, str):
        return [v]
    if isinstance(v, list):
        return [x for x in v if isinstance(x, str)]
    return []


def _tests_map(tt):
    raw = tt.get("tests") if isinstance(tt, dict) else None
    if isinstance(raw, list):
        return {x["id"]: x for x in raw if isinstance(x, dict) and isinstance(x.get("id"), str)}
    if isinstance(raw, dict):
        return {k: v for k, v in raw.items() if isinstance(v, dict)}
    return {}


def _test_runnable_today(t, root=None, runs=None):
    """-> True when a test row of test_table.json is runnable today (offline: ran and passed; live: built with its
    entry present; new or look: False)."""
    if not isinstance(t, dict) or t.get("new"):
        return False
    kind = str(t.get("kind") or "")
    rt = t.get("runs_today") if isinstance(t.get("runs_today"), dict) else {}
    if kind == "offline":
        if rt.get("ran") is True:
            return rt.get("result") == "PASS" if "result" in rt else rt.get("rc") == 0
        if isinstance(runs, dict):
            f = t.get("file")
            cmd = str(t.get("command") or ("python3 " + f if isinstance(f, str) and f.endswith(".py") else ""))
            r = runs.get(cmd)
            if isinstance(r, dict):
                return r.get("result") == "PASS"
        return False
    if kind.startswith("live"):
        if "offline_decision" in rt:
            return rt.get("offline_decision") == "PASS" and bool(rt.get("entry_exists", True))
        if isinstance(rt.get("entry_written"), bool):
            return rt["entry_written"] and bool(t.get("tier_defined", True))
        if isinstance(rt.get("entry_exists"), bool):
            return rt["entry_exists"] and bool(t.get("tier_defined", True))
        if isinstance(t.get("entry_exists"), bool):
            return t["entry_exists"] and bool(t.get("tier_defined", True))
        if isinstance(t.get("entry_written"), bool):
            return t["entry_written"] and bool(t.get("tier_defined", True))
        f = t.get("file")
        if root and isinstance(f, str) and f.strip():
            rel_f = f.split("::", 1)[0].strip()
            if rel_f.startswith("./"):
                rel_f = rel_f[2:]
            p = os.path.join(root, rel_f)
            if not os.path.isfile(p):
                return False
            entry = t.get("entry")
            if not entry:
                return bool(t.get("tier_defined", True))
            with open(p, encoding="utf-8", errors="replace") as fh:
                src = fh.read()
            esc = re.escape(str(entry))
            found = bool(re.search(r"^\s*def %s\(|[\"']%s[\"']" % (esc, esc), src, re.M))
            return found and bool(t.get("tier_defined", True))
        return False
    return False


def compute_runnable_flags(tt, root=None, runs=None):
    """Fill missing or non-boolean runnable-today flags on bar objects in `tt` (in place) from `tt["tests"]`,
    optional preflight `runs`, and `root`. Bars that already carry valid boolean RUNNABLE_FLAGS are untouched.
    -> ([repaired bar ids], None) or ([], error)."""
    if not isinstance(tt, dict):
        return [], "test_table.json is not an object"
    bars = tt.get("bars")
    if not isinstance(bars, list) or not bars or not all(isinstance(b, dict) for b in bars):
        return [], "test_table.json has no list of bar objects"
    tests = _tests_map(tt)
    repaired = []
    for b in bars:
        if all(isinstance(b.get(k), bool) for k in RUNNABLE_FLAGS):
            continue
        dec = _str_list(b.get("decides"))
        sup = _str_list(b.get("supports"))
        offd = [d for d in dec if isinstance(tests.get(d), dict) and tests[d].get("kind") == "offline"]
        dec_ok = {d: _test_runnable_today(tests.get(d), root=root, runs=runs) for d in dec}
        sup_ok = {s: _test_runnable_today(tests.get(s), root=root, runs=runs) for s in sup}
        every = bool(dec) and all(dec_ok[d] for d in dec)
        off_green = bool(offd) and all(dec_ok[d] for d in offd)
        any_dec = any(dec_ok[d] for d in dec)
        any_test = any_dec or any(sup_ok[s] for s in sup)
        not_run = [d for d in dec if not dec_ok[d]]
        if not isinstance(b.get("offline_decides"), list):
            b["offline_decides"] = offd
        if not isinstance(b.get("offline_green_today"), bool):
            b["offline_green_today"] = off_green
        if not isinstance(b.get("every_decider_runnable_today"), bool):
            b["every_decider_runnable_today"] = every
        if not isinstance(b.get("any_decider_runnable_today"), bool):
            b["any_decider_runnable_today"] = any_dec
        if not isinstance(b.get("any_test_runnable_today"), bool):
            b["any_test_runnable_today"] = any_test
        if not isinstance(b.get("not_runnable_today"), list):
            b["not_runnable_today"] = not_run
        repaired.append(b.get("id", "?"))
    return repaired, None


def repair_missing_runnable_flags(root, mod, runs=None):
    """Compute and atomically write missing runnable-today flags into design/concepts/<mod>/version/test_table.json.
    RIMMANDRAKE_FIX_PREFLIGHT_PASSED_TEST_TABLE_TICK_CANNOT_READ: a fault of form repaired where it is found."""
    tt, err = read_json(root, mod, "version/test_table.json")
    if tt is None:
        return {"ok": False, "changed": False, "repaired": [], "why": "version/test_table.json: %s" % err}
    repaired, ferr = compute_runnable_flags(tt, root=root, runs=runs)
    if ferr:
        return {"ok": False, "changed": False, "repaired": [], "why": ferr}
    if not repaired:
        return {"ok": True, "changed": False, "repaired": [], "tt": tt}
    tp = os.path.join(mod_dir(root, mod), "version", "test_table.json")
    tmp = tp + ".tmp.%d" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(tt, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, tp)
    return {"ok": True, "changed": True, "repaired": repaired, "tt": tt}


def owed_scene_parts(root, mod, tt):
    """-> {bar id: [item ids]} for bars a scene decides whose scenes.json entry names an owed_parts_item still open on
    the ledger (not closed, dropped or superseded): those reads are not built yet, so the table's stored
    every_decider_runnable_today cannot say the check runs (RIMMANDRAKE_REFUSE_EXIT_ON_OWED_SCENE_PARTS_STALE_FLAG)."""
    sc, _ = read_json(root, mod, "scenes.json")
    scenes = sc.get("scenes") if isinstance(sc, dict) else None
    owes = {}
    for s in scenes if isinstance(scenes, list) else []:
        v = s.get("owed_parts_item") if isinstance(s, dict) else None
        ids = [v] if isinstance(v, str) else [x for x in v if isinstance(x, str)] if isinstance(v, list) else []
        if ids and s.get("id"):
            owes[s["id"]] = ids
    if not owes or not isinstance(tt, dict):
        return {}
    ended = ledger_ended(root, {i for ids in owes.values() for i in ids})
    out = {}
    for b in tt.get("bars") or []:
        if isinstance(b, dict) and b.get("id"):
            open_ = sorted({i for d in b.get("decides") or [] for i in owes.get(d, []) if i not in ended})
            if open_:
                out[b["id"]] = open_
    return out


def _str_head(node):
    """-> (the literal text a message expression starts with, whether that is the whole message), or None: "x", f"x{y}",
    "x" + "y", "x" + y, "x %s" % y, "x{}".format(y). Any other expression has no known head."""
    import ast
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value, True
    if isinstance(node, ast.JoinedStr):
        acc = ""
        for v in node.values:
            if not (isinstance(v, ast.Constant) and isinstance(v.value, str)):
                return acc, False
            acc += v.value
        return acc, True
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _str_head(node.left)
        if left is None or not left[1]:
            return left
        right = _str_head(node.right)
        return (left[0] + right[0], right[1]) if right else (left[0], False)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        left = _str_head(node.left)
        return (left[0].split("%")[0], False) if left else None
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        left = _str_head(node.func.value)
        return (left[0].split("{")[0], False) if left else None
    return None


def _is_missing_tool(node):
    """True when the raise's first message argument provably starts "MISSING TOOL"."""
    import ast
    if not isinstance(node, ast.Call):
        return False
    args = list(node.args) + [k.value for k in node.keywords]
    head = _str_head(args[0]) if args else None
    return bool(head) and head[0].lstrip().startswith("MISSING TOOL")


def _missing_tool_scan(path):
    """-> ({function key: [line of each `raise ...("MISSING TOOL...")` in its own body]}, {function key: keys it calls}),
    read with ast, nothing imported or run; raises OSError/SyntaxError/ValueError when the file cannot be read. A key is a
    module-level function's name (or a nested one's "outer.inner"); an edge is a name called, or passed to a call as a
    callback, that resolves to a nested function in scope or a module-level one. A lambda's body is its enclosing
    function's; a class body is not read. A module-level `name = f(..., helper)` is a key whose edges are its arguments."""
    import ast
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), filename=path)
    fdefs = (ast.FunctionDef, ast.AsyncFunctionDef)
    top = {n.name for n in tree.body if isinstance(n, fdefs)}
    raises, edges = {}, {}

    def named(call):
        return [x.id for x in [call.func] + list(call.args) + [k.value for k in call.keywords] if isinstance(x, ast.Name)]

    def visit(fn, key, scope):
        local, nested, lines, calls = dict(scope), [], [], set()
        a = fn.args     # a parameter or a local binding shadows a module-level function of that name
        bound = {x.arg for x in a.posonlyargs + a.args + a.kwonlyargs + [a.vararg, a.kwarg] if x is not None}
        stack = list(ast.iter_child_nodes(fn))
        while stack:
            n = stack.pop()
            if isinstance(n, fdefs):
                nested.append(n)
                local[n.name] = key + "." + n.name
                continue
            if isinstance(n, ast.ClassDef):
                continue
            if isinstance(n, ast.Raise) and _is_missing_tool(n.exc):
                lines.append(n.lineno)
            if isinstance(n, ast.Call):
                calls.update(named(n))
            elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                bound.add(n.id)
            stack.extend(ast.iter_child_nodes(n))
        raises[key] = lines
        edges[key] = {local.get(c) or (c if c in top and c not in bound else None) for c in calls} - {None}
        for n in nested:
            visit(n, local[n.name], local)

    for n in tree.body:
        if isinstance(n, fdefs):
            visit(n, n.name, {})
        elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
            for t in n.targets:
                if isinstance(t, ast.Name) and t.id not in raises:
                    raises[t.id], edges[t.id] = [], {c for c in named(n.value) if c in top}
    return raises, edges


def undeclared_stops(root, mod, tt, ended=None):
    """-> {bar id: [reason, ...]} for bars an in-game scene decides whose entry (or a function of the same file it reaches
    by name) raises "MISSING TOOL..." with no open owed_parts_item in scenes.json to say so: the scene stops at a missing
    probe, so its check cannot run (RIMMANDRAKE_REFUSE_MISSING_TOOL_SCENES_GRAFFITI_READS_READY). A scene whose declared
    item is open is owed_scene_parts' to count; one whose every item is in `ended` (default: the ledger) with the raise
    still there is listed. Only .py entry files are read. A file that cannot be read or parsed is reported under
    "__did_not_run__" and lists no bar."""
    tests = tt.get("tests") if isinstance(tt, dict) else None
    if not isinstance(tests, dict) or not tests:
        return {}
    sc, serr = read_json(root, mod, "scenes.json")
    if serr and serr != "no file":     # the declarations could not be read: an absent owed item is not established
        return {"__did_not_run__": ["%s: %s" % (rel(mod, "scenes.json"), serr)]}
    owes = {}
    for s in (sc.get("scenes") if isinstance(sc, dict) else None) or []:
        v = s.get("owed_parts_item") if isinstance(s, dict) else None
        ids = [v] if isinstance(v, str) else [x for x in v if isinstance(x, str)] if isinstance(v, list) else []
        if ids and s.get("id"):
            owes[s["id"]] = ids
    if ended is None:
        ended = ledger_ended(root, {i for ids in owes.values() for i in ids})
    scans, stops, dnr = {}, {}, []
    for tid, t in sorted(tests.items()):
        if not isinstance(t, dict) or not t.get("file") or not t.get("entry") or not str(t["file"]).endswith(".py"):
            continue    # a C# proof method or a look is no Python scene this scan reads
        f = t["file"]
        if f not in scans:
            try:
                scans[f] = _missing_tool_scan(os.path.join(root, f))
            except (OSError, SyntaxError, ValueError) as e:
                scans[f] = None
                dnr.append("%s: %s" % (f, type(e).__name__ if not str(e) else str(e).splitlines()[0]))
        if scans[f] is None:
            continue
        raises, edges = scans[f]
        seen, todo, lines = set(), [t["entry"]], []
        while todo:
            n = todo.pop()
            if n in seen or n not in raises:
                continue
            seen.add(n)
            lines += raises[n]
            todo += sorted(edges.get(n, ()))
        if not lines:
            continue
        where = "%s:%d stops at MISSING TOOL" % (f, min(lines)) + (
            " (and %d more)" % (len(set(lines)) - 1) if len(set(lines)) > 1 else "")
        items = owes.get(tid, [])
        if not items:
            stops[tid] = "%s; declare owed_parts_item in scenes.json or build the probe" % where
        elif all(i in ended for i in items):
            stops[tid] = "%s; its owed item %s is closed but the raise remains" % (where, ", ".join(items))
    out = {}
    for b in tt.get("bars") or []:
        if isinstance(b, dict) and b.get("id"):
            why = ["%s: %s" % (d, stops[d]) for d in b.get("decides") or [] if d in stops]
            if why:
                out[b["id"]] = why
    if dnr:
        out["__did_not_run__"] = dnr
    return out


def bar_fingerprints(tt):
    """-> {bar id: hash of its deciders' test entries}: a refused bar that turns runnable with its checks unchanged is a
    flag flipped, not progress (RIMMANDRAKE_DERIVE_CHECKS_FROM_LOCKED_BARS)."""
    import hashlib
    tests = (tt or {}).get("tests") or {} if isinstance(tt, dict) else {}
    out = {}
    for b in (tt or {}).get("bars") or [] if isinstance(tt, dict) else []:
        if isinstance(b, dict) and b.get("id"):
            ds = sorted(str(x) for x in (b.get("decides") or []))
            out[b["id"]] = hashlib.sha256(json.dumps([ds, [tests.get(x) for x in ds]], sort_keys=True,
                                                     default=str).encode()).hexdigest()[:16]
    return out


def _walk_deciders(tt, bar_ids):
    """-> the bars among bar_ids that a stage-8 look (his walk) decides. The throwaway table scripts disagree on such a
    look: Pyrelands' leaves it out of "runnable", Gimme Some Slack's counts it as never runnable, so such a bar's false
    flag cannot tell whether its other deciders run. Those bars are a hand step, never a refusal or a guess."""
    tests = (tt or {}).get("tests") or {}
    looks = {k for k, t in tests.items() if isinstance(t, dict) and t.get("kind") == "look" and str(t.get("stage")) == "8"}
    out = []
    for b in tt.get("bars") or []:
        if isinstance(b, dict) and b.get("id") in bar_ids and looks & set(b.get("decides") or []):
            out.append(b["id"])
    return out


def _ledger_ix(root):
    """-> the tick scope's ledger_index.Index of root's ledger, or None outside a tick scope (tick_scope.py), or when
    the index cannot be built (then the line scan reads, and raises, as it always did)."""
    import tick_scope as TS
    if not TS.active():
        return None
    try:
        import ledger_index as LI
        ix = LI.index(root)
    except (OSError, UnicodeDecodeError):
        ix = None       # not "no events": the caller's line scan then reads, and raises, as it always did
    return ix


def _shard_events(root, keep_line):
    """The events of every shard under infrastructure/state/ledger/events/, in scan order (sorted names, file order).
    In a tick scope they come from the one index (ledger_index.py: every event the questions below read, parsed once
    in the tick); else each line keep_line keeps is parsed here (a line that is not JSON is passed over). The
    questions read the events the same way from either (design/specs/2026-12-11-dispatch-tick-reads/boundary.md,
    ledger-questions-from-one-index)."""
    ix = _ledger_ix(root)
    if ix is not None:
        yield from ix.events()
        return
    d = os.path.join(root, "infrastructure", "state", "ledger", "events")
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not f.endswith(".jsonl"):
            continue
        with open(os.path.join(d, f), encoding="utf-8") as fh:
            for ln in fh:
                if not keep_line(ln):
                    continue
                try:
                    e = json.loads(ln)
                except ValueError:
                    continue
                yield e


def ledger_implemented(root, ids):
    """-> {id: sha} for these ledger items whose newest `implemented` event (rimflow refuses one whose sha is not on
    origin/main) has no later reopen (a `live` event with result broken), in time order as ledger_needs reads."""
    want, seen = set(ids), []
    for e in _shard_events(root, lambda ln: '"implemented"' in ln or '"live"' in ln) if want else ():
        k, i = e.get("event"), e.get("id")
        if i in want and (k == "implemented" and e.get("sha") or k == "live" and e.get("result") == "broken"):
            seen.append((str(e.get("ts") or ""), e.get("tsn") or 0, i, e.get("sha") if k == "implemented" else None))
    out = {}
    for _, _, i, sha in sorted(seen, key=lambda x: (x[0], x[1])):
        if sha:
            out[i] = sha
        else:
            out.pop(i, None)
    return out


def live_known_red_owed(root, tt, bar_ids):
    """-> {bar id: [(test id, known-red item, why)]} for the bars among bar_ids whose only unrunnable deciders are live
    stage-6 checks whose entry exists and whose known red is cured (closed) or implemented with a remainder that needs
    the live game (ledger needs game-up or bridge). Such a check runs: it is UNRUN with its command and owed to Stage 6
    unless a builder or fixer ran it live on a free game (RIMMANDRAKE_ROUTE_LIVE_ONLY_DECIDER_STAGE_THREE_NO_ROAD; the
    owner's 2026-11-13 rule, an unrun live test is recorded UNRUN with its command). Any decider of another shape, an offline known red, an
    unlanded fix or an offline remainder keeps the bar refused: the bar itself is never loosened."""
    tests = (tt or {}).get("tests") or {} if isinstance(tt, dict) else {}
    bars = {b.get("id"): b for b in (tt or {}).get("bars") or [] if isinstance(b, dict)} if isinstance(tt, dict) else {}
    reds = {t.get("known_red") for t in tests.values() if isinstance(t, dict) and isinstance(t.get("known_red"), str)}
    if not reds or not bar_ids:
        return {}
    need, ended, impl = ledger_needs(root, reds), ledger_ended(root, reds), ledger_implemented(root, reds)
    out = {}
    for bid in bar_ids:
        dec, owe, fine = (bars.get(bid) or {}).get("decides") or [], [], True
        for d in dec:
            t = tests.get(d)
            if not isinstance(t, dict):
                fine = False
            elif t.get("kind") == "offline":
                rt = t.get("runs_today") or {}
                fine = fine and not t.get("known_red") and rt.get("ran") is True and rt.get("result") == "PASS"
            elif t.get("kind") in ("live_minimal", "live_full") and str(t.get("stage")) == "6" \
                    and t.get("entry_exists") is True:
                k = t.get("known_red")
                if not k:
                    continue
                if k in ended:
                    owe.append((d, k, "closed"))
                elif k in impl and need.get(k) in LIVE_NEEDS:
                    owe.append((d, k, "implemented at %s, needs %s" % (impl[k], need[k])))
                else:
                    fine = False
            else:
                fine = False
        if dec and fine and owe:
            out[bid] = owe
    return out


def _reached(root, stage):
    """Mods (other than none) whose record has ever stood at `stage`, in any Design Version: next_version keeps the old
    record as version/stage_record_<version>.json and starts a fresh one, so the current record alone forgets every
    stage an earlier version reached (RIMMANDRAKE_REPAIR_UTILITYCREATURES_FORM_REFUSAL_AT_THE_RUN_TWO). An unreadable
    record counts as no reach."""
    out = []
    croot = os.path.join(root, "design", "concepts")
    for f in sorted(os.listdir(croot)) if os.path.isdir(croot) else []:
        kept = sorted(os.path.relpath(p, mod_dir(root, f)).replace(os.sep, "/")
                      for p in glob.glob(os.path.join(mod_dir(root, f), "version", "stage_record_*.json")))
        for p in [RECORD] + kept:
            r, _ = read_json(root, f, p)
            if isinstance(r, dict) and (r.get("stage") == stage or any(
                    isinstance(mv, dict) and mv.get("to") == stage for mv in r.get("moves") or [])):
                out.append(f)
                break
    return out


PASS_REFUSED = re.compile(r"\b(not|n't|never|don'?t|do not)\b[^.]{0,30}\bpass", re.I)


CONDUCTOR_ACTS = "RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS"     # = conductor_acts.RULING


def _conductor_lock_problem(root, v):
    """None when VERSION.json's lock is the Conductor window's act (owner 2026-11-19, conductor_acts.lock_problem)."""
    import concept_tree as CT
    import conductor_acts as CA
    return CA.lock_problem(v, CT.owner_events(root, REPO))


def design_version_locked(root, version):
    state = str((version or {}).get("state") or "")
    by = (version or {}).get("locked_by")
    return bool(re.match(r"^locked(\s|$)", state)) and (
        by == "owner" or (by == "pipeline" and version.get("per_ruling") == EVIDENCE_FOR_ASK)
        or (by == "conductor" and _conductor_lock_problem(root, version) is None))


def owner_event(root, owner, may_refuse_pass=False):
    """RIMMANDRAKE_REQUIRE_OWNER_EVENT_TO_PASS: --owner-said for a pass is OWNER:<tsn>, an event of his on the OWNER
    shard carrying byCard or ownerSaid that does not refuse the pass. -> (event, observed) or (None, why not).
    may_refuse_pass: the event ends a walk that did not pass (walk_result), so words refusing the pass are his answer."""
    import concept_tree as CT
    m = re.match(r"^OWNER:(\d+)$", str(owner or "").strip())
    if not m:
        return None, "%r is not OWNER:<tsn> (his event on the OWNER shard)" % (owner or "none")
    ev = CT.owner_events(root, REPO).get(m.group(1))
    if not isinstance(ev, dict):
        return None, "OWNER:%s is not on the OWNER shard" % m.group(1)
    words = str(ev.get("ownerSaid") or ev.get("byCard") or "").strip()
    if not words:
        return None, "OWNER:%s carries no byCard or ownerSaid" % m.group(1)
    if PASS_REFUSED.search(words) and not may_refuse_pass:
        return None, "OWNER:%s's words refuse the pass: %r" % (m.group(1), words[:80])
    return ev, "OWNER:%s: %s" % (m.group(1), words[:80])


def _record_time(root, mod, base):
    """-> the newest time the evidence under base (a cycle or visit folder) was written: its last commit, or the mtime of
    a file of it git sees changed or new; None when nothing can be read. A reading is as new as its newest file."""
    d = os.path.join(mod_dir(root, mod), base)
    if not os.path.isdir(d):
        return None
    times = []
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%ct", "--", "."], cwd=d, capture_output=True, text=True,
                           timeout=60)
        if r.returncode == 0 and r.stdout.strip().isdigit():
            times.append(float(r.stdout.strip()))
        st = subprocess.run(["git", "status", "--porcelain", "-z", "--untracked-files=all", "--", "."], cwd=d,
                            capture_output=True, timeout=60)
        if st.returncode != 0:
            raise OSError("git status rc %s" % st.returncode)
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=d, capture_output=True, text=True, timeout=60)
        for e in st.stdout.decode("utf-8", "surrogateescape").split("\0"):
            fp = os.path.join(top.stdout.strip(), e[3:]) if len(e) > 3 else None
            if fp:      # a changed file counts at its mtime; one deleted (or unreadable) since, at this moment
                times.append(_mtime_or_now(fp))
    except (OSError, subprocess.SubprocessError):     # no git here: every file's mtime, the newest counts
        times = [_mtime_or_now(os.path.join(a, f)) for a, _, fs in os.walk(d) for f in fs]
    return max(times) if times else None


def _mtime_or_now(fp):
    try:
        return os.path.getmtime(fp)
    except OSError:
        return time.time()


def owner_override(root, mod, owner, opened, base, what):
    """The one rule by which his OWNER event overrides a stage reading (the clauses exit_met, build_match and
    walk_checks_stand): the event
    is his on the OWNER shard (owner_event), no launched run wrote it (no role_unit), and it is newer than the reading
    (the newest of `opened`, the cycle or visit's opening, and the evidence files under `base`). -> (event, how) when it
    overrides, else (None, why not). design/specs/2026-11-29-his-word-passes-build-match/boundary.md,
    his-newer-word-passes-build-match and his-newer-word-passes-walk-checks-stand."""
    ev, ohow = owner_event(root, owner)
    if ev is not None and str(ev.get("role_unit") or "").strip():
        return None, "%s; a launched run wrote it (%s), so it is not his word" % (ohow, ev["role_unit"])
    t_ev = int(ev["tsn"]) / 1e9 if ev is not None and str(ev.get("tsn") or "").isdigit() else None
    try:
        t_rec = _record_time(root, mod, base) if base else None
    except Exception:  # noqa: BLE001  the evidence's time cannot be read: then nothing can be shown older
        t_rec = time.time()
    t_read = [t for t in (_ts(opened), t_rec) if t is not None]
    if ev is None:
        return None, ohow
    if t_ev is None:
        return None, "%s; its time cannot be read, so it cannot be shown newer than %s's reading" % (ohow, what)
    if not t_read:     # no opening and no evidence: no dated reading for his word to predate
        return ev, "%s (%s has no dated evidence)" % (ohow, what)
    if t_ev <= max(t_read):
        return None, "%s; it predates %s's reading (newest evidence %s)" % (
            ohow, what, dt.datetime.fromtimestamp(max(t_read), dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    return ev, ohow


def his_word_move(rec):
    """-> the newest move of this arrival (the last move into pre_human, or the move from it into his_walk) that passed
    the build match or walk_checks_stand on his word, or None (no such move, or the record stands before pre_human)."""
    if (rec or {}).get("stage") not in ("pre_human", "his_walk", "passed"):
        return None
    moves = rec.get("moves") or []
    at = [k for k, m in enumerate(moves) if m.get("to") == "pre_human"]
    mv = [m for m in moves[at[-1]:] if m.get("to") in ("pre_human", "his_walk") and m.get("build_match_on_his_word")
          ] if at else []
    return mv[-1] if mv else None


def his_word_line(rec):
    """-> one line naming the checks that nobody ran on the walked build, because a move of this arrival (the last move
    into pre_human, or the move from it into his_walk) passed the build match or walk_checks_stand on his word
    (move-records-checks-standing-on-his-word, move-records-walk-checks-standing-on-his-word); the newest such move
    speaks. None when no move of this arrival did, or the record stands before pre_human again."""
    mv = his_word_move(rec)
    if mv is None:
        return None
    hw = mv["build_match_on_his_word"]
    runs = hw.get("to_run") or []
    what = "%d check(s) nobody ran on the walked build: %s" % (len(runs), ", ".join(runs) or "none listed")
    if not runs and hw.get("unread"):
        what = "the checks owed on the walked build could not be read"
    clause = hw.get("clause") or "build_match"
    return "%s on his word (%s, %s): %s; reading: %s" % (
        "build match" if clause == "build_match" else clause, hw.get("owner_event"), mv.get("at"), what,
        hw.get("reading"))


def exit_met_clause(root, mod, rec, cur, owner, clause, rec_ref, req_ref, game_only_bars=None, conductor=None):
    """RIMMANDRAKE_BIND_ADVANCE_TO_EXIT_READINGS: a forward move out of the blind challenge or the in-game stage needs
    the program's exit reading met (read_exit of the current cycle, read_ingame_exit of the current visit) with nothing
    blocking it; a steward's word alone no longer moves a mod past either. The only override is his OWNER event
    (--owner-said OWNER:<tsn>) newer than the reading it overrides (the newest of the cycle or visit's opening and its
    evidence files). A reading that cannot be made is not met; a reader that is itself wrong is repaired, never waved
    past. The Conductor window's own decision (--conductor-decision, from the window: conductor_decides) passes the clause
    too, recorded as the Conductor's act (owner, 2026-12-06, item
    RIMMANDRAKE_ENACT_CONDUCTOR_ADVANCES_PAST_GATES_LATER_PHASE_NEVER_HOLDS: "Of COURSE you can advance something past
    gates... that's literally one of your functions!"); no helper, steward run or tick gains this. game_only_bars ({bar: [item ids]}, given only when the move is game-only and its `game_only` clause passed)
    reads the blind exit the game-only way (read_exit; RIMMANDRAKE_UNBLOCK_GAME_ONLY_ADVANCE_AT_BLIND_EXIT)."""
    tt, terr = read_json(root, mod, "version/test_table.json")
    blocked = [] if tt is not None else ["version/test_table.json: %s" % terr]
    try:
        if cur == "blind_challenge":
            bf = blind_facts(root, mod)
            n, ex, opened = bf.get("cycle"), bf.get("exit") or {}, bf.get("opened")
            blocked += [b for b in bf.get("blocked") or [] if not b.startswith("version/test_table.json")]
            if bf.get("owed") == "resume":
                blocked.append(void_resume_text(bf))
            if game_only_bars is not None and n is not None and not bf.get("round_not_opened"):
                ex = read_exit(root, mod, n, tt, game_only_bars=game_only_bars, scope=bf.get("scope"))
            what, reader, base = "blind cycle %s" % n, "read_exit", "%s/cycle_%s" % (BLIND_DIR, n)
        else:
            n = max(1, len(ingame_openings(rec)))
            ex, opened = read_ingame_exit(root, mod, n, tt), ingame_openings(rec).get(n)
            what, reader, base = "in-game visit %d" % n, "read_ingame_exit", "%s/visit_%d" % (INGAME_DIR, n)
    except Exception as e:  # noqa: BLE001  evidence the reader cannot parse: no reading, so not met
        n, ex, opened, base = None, {"state": "unreadable", "why": ["the exit reader raised %s: %s" % (
            type(e).__name__, str(e))]}, None, None
        what, reader = "the %s exit" % cur, "the exit reader"
    met = ex.get("state") == "met" and not blocked
    over, ohow = owner_override(root, mod, owner, opened, base, what) if not met and owner else (
        None, "none in the request")
    cond, chow = conductor_decides(conductor) if not met and over is None else (False, "not asked")
    clause("exit_met", "the stage's exit reading (%s, a program check) is met with nothing blocking it, or his OWNER "
           "event newer than that reading overrides it, or the Conductor window decides with its evidence" % reader,
           met or over is not None or cond, [rec_ref, req_ref],
           observed="%s exit %s: %s%s; owner override: %s; Conductor's decision: %s" % (
               what, ex.get("state"), reasons_said(ex.get("why")) or "no reading",
               "; blocked: %s" % "; ".join(blocked) if blocked else "", ohow, chow),
           would_pass="maturation.py next %s reads %s's exit met, or --owner-said OWNER:<tsn> naming his event newer "
                      "than its reading, or (from the Conductor window) --conductor-decision \"<the decision and its "
                      "evidence>\"" % (mod, what),
           fix="work the reading's listed gaps through the stage's own road (a new cycle or visit); a reader that is "
               "wrong is repaired as a Convergent fix of the reader", cost="rerun",
           why_sound="decision of 2026-11-15 under RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME: a "
                     "not-met exit goes back, it does not go forward (spec section 4, his Stage 4/5 words)")
    return ex if cur == "in_game" and ex.get("state") != "unreadable" else None


def conductor_decides(text, env=None):
    """-> (ok, how): the Conductor window's own decision passes a stage exit that reads not met. ok only when the
    decision has text and the caller is the Conductor window (conductor_acts.conductor_window: its own seat key, no
    RM_ROLE_UNIT); a helper, a steward run or the tick never is. A window check that cannot look is not the window."""
    if not str(text or "").strip():
        return False, "none in the request"
    try:
        import conductor_acts
        ok, why = conductor_acts.conductor_window(env)
    except Exception as e:  # noqa: BLE001 - could not look: never the window
        return False, "the Conductor window check could not look (%s: %s)" % (type(e).__name__, e)
    return (True, "the Conductor window decided: %s" % str(text).strip()) if ok else (
        False, "refused, not the Conductor window (%s)" % why)


def certificate(root, mod, to="blind_challenge"):
    """judge_certificate.certify, never raising: a guard that cannot look says did not run and lets the work through."""
    try:
        return JC.certify(root, mod, to)
    except Exception as e:  # noqa: BLE001
        return {"ok": True, "rows": [], "to": to, "mod": mod,
                "did_not_run": ["the certificate did not run: %s: %s; the mod goes through on this guard" % (
                    type(e).__name__, e)]}


def read_preflight_exit(root, mod, version):
    """Read the preflight's program record and the routes it gives its refusals."""
    pf, err = read_json(root, mod, "version/preflight.json")
    if not isinstance(pf, dict) or str(pf.get("version")) != str(version):
        return False, "preflight.json for %s: %s" % (version, err or "another version")
    if pf.get("verdict") == "pass":
        return True, "preflight passes"
    if pf.get("verdict") != "refuse":
        return False, "preflight.json has no pass or refuse verdict"
    failures = pf.get("refusals")
    if not isinstance(failures, list):
        failures = []
        for check in pf.get("checks") or []:
            if not isinstance(check, dict) or check.get("verdict") != "refuse":
                continue
            for r in check.get("refusals") or [check]:
                failures.append({"id": check.get("id"), "route": (
                    (r.get("route") or r.get("return_to") if isinstance(r, dict) else None)
                    or check.get("route") or check.get("return_to"))})
    def stage3(f):
        route = str(f.get("return_to") or f.get("route") or "").strip().lower()
        return bool(re.match(r"^(stage +)?3(?:\s|$)", route))
    if failures and all(isinstance(f, dict) and stage3(f) for f in failures):
        return True, "preflight routes all %d remaining refusals to offline build" % len(failures)
    return False, "preflight has refusals outside offline build or no recorded route"

def _blind_cycles_per_version(mod):
    import pipeline_control as PC
    return PC.limit(mod, "blind_cycles_total", CS.setting("mod_pipeline.blind_cycles_per_version"))


def evaluate(root, mod, to, steward=None, conductor=None, owner=None, by=None, why=None, check_by=False, game_only=None):
    """-> {"ok", "verdict", "hand_steps"}: every clause of the move, passed or refused, as a refusal-contract verdict."""
    rec = load(root, mod) or {}
    cur = rec.get("stage", UNM)
    request = ("advance %s from %s to %s by %s; why: %s; steward_confirms: %s; conductor_decision: %s; owner_said: %s"
               % (mod, cur, to, by or "none", why or "none", steward or "none", conductor or "none", owner or "none"))
    rec_ref, req_ref = rel(mod, RECORD), "request"
    inputs = {req_ref: request, rec_ref: dump(rec)}
    crit, passed, refusals, hand = {}, [], [], []
    walk_id = None                  # the walk build a pass was validated on: advance() writes exactly this reading
    his_word_bm = None              # the build match passed on his OWNER event: advance() records it on the move
    revision = (rec.get("stage"), rec.get("version"), len(rec.get("moves") or []))     # what was evaluated

    def refs(*names):
        for n in names:
            if n not in inputs:
                p = n.split("design/concepts/%s/" % mod, 1)[-1]
                inputs[n] = read_text(root, mod, p) or "(no file at %s)" % n
        return list(names)

    def clause(cid, text, good, evidence, observed=None, would_pass=None, fix=None, cost="edit", attainable="yes",
               why_sound=None):
        crit[cid] = text
        if good:
            passed.append({"clause": cid, "evidence": refs(*evidence)})
            return
        refusals.append({
            "clause": cid, "criterion_hash": RC.criterion_hash(text), "evidence": refs(*evidence),
            "observed": observed, "would_pass": would_pass,
            "smallest_fix": {"what": fix, "attainable": attainable, "cost": cost},
            "criterion_verdict": "sound", "criterion_why": why_sound or "it is the spec's settled rule for this move",
            "new_since": "first"})

    # Order for machine-read exits. His pass is recorded by owner-pass.
    i_cur = WORDS.index(cur) if cur in WORDS else -1
    forward = i_cur >= 0 and to in WORDS and WORDS.index(to) == i_cur + 1
    back = to in ROADS_BACK.get(cur, ())
    # the game-only road: a record sent to an offline stage from Stage 6 goes back to Stage 6 when every open item of its
    # road back is a fault only the game can show (its `game_only` clause below checks the items)
    back = back or bool(game_only and to == "in_game" and cur in OFFLINE_STAGES)
    # Stage 7 judges nothing and has no road back of its own; a check that a landed change owes a game sends it back to
    # Stage 6 (design/specs/2026-11-24-walk-owes-its-checks/boundary.md)
    wo = walk_owed(root, mod, rec) if cur == "pre_human" and to in ("his_walk", "in_game") else None
    back = back or bool(wo and wo["owed"] and to == "in_game")
    nxt = WORDS[i_cur + 1] if 0 <= i_cur < len(WORDS) - 1 else None
    clause("order", "a mod moves forward one stage at a time, or back only along a road the spec draws",
           forward or back, [req_ref, rec_ref],
           observed="asked %s to %s; the record stands at %s" % (cur, to, cur),
           would_pass="advance --to %s (the next stage)%s" % (nxt or "nothing", (" or back to " + ", ".join(
               ROADS_BACK[cur])) if cur in ROADS_BACK else ""),
           fix="run advance with --to %s, finishing %s first" % (nxt or cur, label(cur)),
           why_sound="the eight stages, their order and the roads back are his and carried rulings (spec §3)")
    go_bars = None      # {bar: [item ids]} once the game_only clause below passes; the blind exit reads it (read_exit)
    if game_only and to == "in_game" and cur in OFFLINE_STAGES:
        ids = [str(i) for i in game_only]
        need, ended = ledger_needs(root, ids), ledger_ended(root, ids)
        offline = [i for i in ids if need.get(i) not in LIVE_NEEDS]
        shut = [i for i in ids if i in ended]
        was6 = came_from_stage6(rec) is True
        # every open sibling (same caused_by) is named: an offline item of the same road back keeps the record here
        unnamed = [x["id"] for x in ledger_items_caused_by(root, sorted(set(ledger_caused_by(root, ids).values())))
                   if x["id"] not in ids]
        go_ok = bool(ids) and not offline and not shut and not unnamed and was6
        if go_ok:
            go_bars = bars_named_by(root, mod, ids)
        clause("game_only", "every item the move names is open and needs the live game (ledger needs game-up or "
               "bridge), it names every open item of its road back, and the record came to this stage from Stage 6",
               go_ok, [req_ref, rec_ref],
               observed="items %s; needs %s; closed %s; open and not named %s; a move from in_game on the record: %s"
               % (", ".join(ids), ", ".join("%s=%s" % (i, need.get(i)) for i in ids), ", ".join(shut) or "none",
                  ", ".join(unnamed) or "none", was6),
               would_pass="--game-only naming every open item of the road back, each with needs game-up or bridge, on "
                          "a record sent here from Stage 6",
               fix="work an item an offline test can show here (its offline test first, its in-game check recorded "
                   "UNRUN with `maturation.py unrun`), or set its needs (`rimflow needs <ID> game-up`) only when no "
                   "offline test can show it", cost="edit",
               why_sound="the spec's Stage 6 road back: a failed line goes to the lowest stage that can show it, and "
                         "offline stages never wait for a game")
    # by: RIMMANDRAKE_REQUIRE_OWNER_EVENT_TO_PASS: the move names the seat that makes it (a ledger seat's name)
    if check_by:     # a move (advance) names its mover; next and brief ask what a move needs, by no seat
        clause("by", "the move names the seat that makes it", bool(re.match(r"^[A-Z][A-Z0-9_]{2,}$", str(by))),
               [req_ref], observed="advance %s from %s to %s by %s" % (mod, cur, to, by or "nobody"),
               would_pass="--by naming a ledger seat in capitals (BENCH, CONDUCTOR, RUNNER)",
               fix="pass --by with the seat that makes the move", cost="edit")
    # version: the record is for the Design Version VERSION.json names
    v, verr = read_json(root, mod, "version/VERSION.json")
    vv = (v or {}).get("version", UNM)
    clause("version", "the stage record is for the Design Version that version/VERSION.json names",
           v is not None and vv == rec.get("version"), [rec_ref, rel(mod, "version/VERSION.json")],
           observed="the record says version %s; VERSION.json says %s" % (rec.get("version"), vv if v else verr),
           would_pass="a stage_record.json whose version field equals VERSION.json's version %s" % vv,
           fix="open the new version with `maturation.py next-version`, which seeds a fresh stage record for it; a next "
               "Design Version opens only on his recorded answer to its scope proposal page, which the Conductor brings "
               "him (VERSION.json scope_answer, owner 2026-11-26)", cost="edit")
    # hold: the journal holds the stage
    jref = rel(mod, "journal.md")
    jtext = read_text(root, mod, "journal.md") or ""
    clause("hold", "no Conductor hold stands on the current stage (a kind hold line with no later kind release)",
           not held(jtext, cur), [jref],
           observed="the journal's last hold or release line for stage %s is a hold" % col_of(cur),
           would_pass="a CONDUCTOR INTERVENED line of kind release for stage %s after the hold" % col_of(cur),
           fix="the Conductor writes the release line in the journal's Conductor interventions list when the hold's "
               "reason has ended", cost="owner", why_sound="a hold stands until its release (the Conductor's rule, spec §5 item 5)")
    # road_back_items: a mod sent back to this stage leaves it only when the repair items of that road back are ended
    # (RIMMANDRAKE_HOLD_MOD_AT_ROAD_BACK_STAGE_AND_LET_BUNDLE_BRIEF_START; design/specs/2026-11-25-road-back-holds-stage-exit)
    rbh = road_back_hold(root, mod, rec, cur) if forward else None
    if rbh is not None:
        held_ids = [x["id"] for x in rbh["open"]]
        clause("road_back_items", "a mod sent back to this stage down a road back leaves it only when every repair item "
               "of that road back that this stage can work is closed or dropped", not held_ids and not rbh["unread"],
               [rec_ref],
               observed="road back %s -> %s (%s) from %s; open: %s%s%s" % (
                   rbh["move"].get("from"), rbh["move"].get("to"), rbh["move"].get("at"),
                   ", ".join(rbh["sources"]) or "no item named",
                   ", ".join("%s (needs %s)" % (x["id"], x["needs"] or "unset") for x in rbh["open"]) or "none",
                   ("; Stage 6 work, not held at this offline stage: %s" % ", ".join(x["id"] for x in rbh["stage6"]))
                   if rbh["stage6"] else "",
                   ("; could not look: %s" % "; ".join(rbh["unread"])) if rbh["unread"] else ""),
               would_pass="each open item above closed or dropped in the ledger (rimflow close/drop), and every source "
                          "of the road back readable",
               fix="work each open item of the road back to its close (`./pipe bundle %s` runs them together)" % mod,
               why_sound="a road back sends a mod to the stage that repairs its faults; it leaves that stage when the "
                         "repairs are done, not when the stage's other exit tests pass")

    if forward:
        if cur == "intake":
            walked = _reached(root, "his_walk")
            # his words in the request admit this one mod before any walk (owner, 2026-11-15)
            clause("intake_closed", "no mod enters the Designer until one of the advancing mods has reached his walk, "
                   "unless his words in the request admit it", bool(walked) or bool(owner), [req_ref],
                   observed="no stage record has reached his_walk and owner_said is empty; this request is for %s" % mod,
                   would_pass="one of the advancing mods has a record that reached his_walk, or --owner-said quoting "
                              "his order to add this mod", fix="wait for a walk, or pass his words admitting the mod",
                   attainable="yes", cost="rerun", why_sound="his card of 2026-11-14: wait for one full pass; "
                   "his order of 2026-11-15 adds a mod when the pipeline is not busy")
            # after the first walk a waiting mod enters in queue order with no ask: his card of 2026-11-14 picked only
            # "Wait for one full pass" (the "asked again then" was our note), so nothing argues against the obvious
            # answer (his Evidence-for-Ask ruling, 2026-11-15)
        elif cur == "designer":
            st = str((v or {}).get("state") or "")
            # RIMMANDRAKE_REQUIRE_OWNER_EVENT_TO_PASS: "locked" as a word (a date may follow), locked by him, or by the
            # pipeline under his Evidence-for-Ask ruling (a new mod's 0.1.0 with no recorded evidence against it)
            by_ = str((v or {}).get("locked_by") or "")
            lk = design_version_locked(root, v)
            clause("locked", "the Design Version is locked (VERSION.json state locked, by him or by the pipeline "
                   "under the Evidence-for-Ask ruling)",
                   lk, [rel(mod, "version/VERSION.json")],
                   observed="VERSION.json state is %s, locked_by %s" % (st or UNM, by_ or UNM),
                   would_pass="VERSION.json state reads locked, locked_by owner (his words in owner_words), "
                              "locked_by pipeline with per_ruling %s, or locked_by conductor with per_ruling %s and "
                              "conductor_event OWNER:<tsn> (the Conductor window's act, owner 2026-11-19)"
                              % (EVIDENCE_FOR_ASK, CONDUCTOR_ACTS),
                   fix="finish the Designer pass; the Dispatch step then locks a new mod at 0.1.0 itself, or asks him "
                       "with the recorded evidence against 0.1.0", cost="rerun",
                   why_sound="the Design Versions ruling, and his Evidence-for-Ask ruling of 2026-11-15 (the obvious "
                             "answer is taken unless evidence says otherwise)")
        elif cur == "preflight":
            pf, perr = read_json(root, mod, "version/preflight.json")
            pref = rel(mod, "version/preflight.json")
            clause("preflight_record", "a preflight record exists for this Design Version",
                   pf is not None and str(pf.get("version")) == str(rec.get("version")), [req_ref, rec_ref],
                   observed="the request moves from preflight; version/preflight.json: %s"
                   % (perr or "for version %s" % pf.get("version")),
                   would_pass="version/preflight.json written by a preflight run for version %s" % rec.get("version"),
                   fix="run the mod's preflight program and write version/preflight.json", cost="rerun",
                   why_sound="Stage 2 is a Python check of the build spec before a token is spent (carried)")
            if pf is not None and not read_preflight_exit(root, mod, rec.get("version"))[0]:
                hand.append("steward_confirms")
                clause("steward_confirms", "when the preflight refuses, the steward says the refusals left are "
                       "offline-build work, not a spec fault", bool(steward), [pref, req_ref],
                       observed="preflight verdict %s with %s refusals; steward_confirms: none in the request"
                       % (pf.get("verdict"), pf.get("refusals")),
                       would_pass="--steward-confirms naming each remaining refusal as unbuilt check or behaviour",
                       fix="the Conductor reads the preflight's refusals and passes --steward-confirms, or sends the "
                           "spec back to the Designer", cost="owner",
                       why_sound="no common preflight marks build work apart from spec faults (plan, open question 2)")
        elif cur == "offline_build":
            tt, terr = read_json(root, mod, "version/test_table.json")
            tref = rel(mod, "version/test_table.json")
            lk, lerr = locked_bars(root, mod, v)
            res = (None, lerr) if lerr else _table_runnable(tt, v, lk) if tt is not None else (None, terr)
            bad, n = res
            walk = _walk_deciders(tt, bad) if isinstance(bad, list) else []
            owed = {}
            live_red = {}
            stops, stops_dnr = {}, []
            if isinstance(bad, list):
                bad = [x for x in bad if x not in walk]
                live_red = live_known_red_owed(root, tt, bad)
                bad = [x for x in bad if x not in live_red]
                owed = {b: i for b, i in owed_scene_parts(root, mod, tt).items() if b not in bad}
                bad += sorted(owed)
                stops = undeclared_stops(root, mod, tt)
                stops_dnr = stops.pop("__did_not_run__", [])
                bad += sorted(b for b in stops if b not in bad)
            owed_txt = ("; the table flags these runnable but a deciding scene in scenes.json still owes script parts "
                        "to an open item: %s" % "; ".join("%s (%s)" % (b, ", ".join(i)) for b, i in sorted(owed.items()))
                        ) if owed else ""
            owed_txt += ("; a deciding scene stops at MISSING TOOL with no open owed item: %s"
                         % "; ".join("%s (%s)" % (b, " | ".join(r)) for b, r in sorted(stops.items()))) if stops else ""
            owed_txt += ("; the MISSING TOOL scan did not run on %s" % "; ".join(stops_dnr)) if stops_dnr else ""
            owed_txt += ("; counted runnable, UNRUN and owed to Stage 6 (a live known red with its fix landed): %s"
                         % "; ".join("%s (%s)" % (b, ", ".join("%s: %s %s" % x for x in r))
                                     for b, r in sorted(live_red.items()))) if live_red else ""
            clause("every_bar_has_a_check_that_runs", "every bar has every deciding check runnable "
                   "(an in-game scene may be UNRUN with its command, not with its script parts still owed)",
                   isinstance(bad, list) and not bad,
                   [tref] + ([rel(mod, "scenes.json")] if owed or stops else []),
                   observed=("%d of %d bars not runnable: %s%s" % (len(bad), n, ", ".join(bad), owed_txt))
                   if isinstance(bad, list) else "test_table.json: %s" % n,
                   would_pass="a test table whose every bar reads every_decider_runnable_today true",
                   fix="build the missing checks or scene entries for the listed bars, then remake the test table" + (
                       "; for a scene that owes script parts, work and close the owed item (%s)"
                       % ", ".join(sorted({i for ids in owed.values() for i in ids})) if owed else "") + (
                       "; for a scene that stops at MISSING TOOL, build the probe and drop the raise, or name its "
                       "probe ticket as the scene's owed_parts_item in scenes.json" if stops else ""),
                   cost="new instrument",
                   why_sound="the lock rule (his, by agreement 2026-11-14): no mod moves past Stage 3 until every bar "
                             "has a check that runs")
            if stops_dnr and passed and passed[-1]["clause"] == "every_bar_has_a_check_that_runs":
                passed[-1]["did_not_run"] = "the MISSING TOOL scan did not run on %s" % "; ".join(stops_dnr)
            if walk:
                hand.append("walk_bars_confirmed")
                clause("walk_bars_confirmed", "for a bar his walk decides, the steward says its other deciding checks "
                       "run (the table's flag counts his walk itself)", bool(steward), [tref, req_ref],
                       observed="bars decided in part by his stage-8 look and flagged not runnable: %s; "
                                "steward_confirms: none in the request" % ", ".join(walk),
                       would_pass="--steward-confirms saying each listed bar's scene entry exists and only the look waits",
                       fix="the Conductor reads those bars' deciders in the test table and passes --steward-confirms",
                       cost="owner", why_sound="the table scripts disagree on whether a stage-8 look counts as "
                                               "runnable (plan, open question 3)")
            # the Stage 3 outputs are "code, defs, art" with their checks (spec §4 Stage 3): checks alone, every in-game
            # one UNRUN because no game can load the mod, are no exit (RIMMANDRAKE_FIX_STAGE_THREE_EXIT_PASSES_WITH_NO_RUNTIME)
            gb = game_build(root, mod)
            clause("game_side_build", "the mod has a game-side build a game can load (About.xml, and the DLL its C# "
                   "project builds, or its Defs and Patches XML), so its in-game checks can run",
                   gb["state"] == "built", [tref],
                   observed="no loadable game-side build: %s" % gb["why"] if gb["state"] == "none" else
                   "could not look at the game-side build: %s" % gb["why"],
                   would_pass="the mod's source folder holds what a game loads: the DLL in each Assemblies folder its "
                              "C# project builds into (committed with its .srchash), or Defs or Patches XML",
                   fix="build the mod itself (code, defs, DLL) to the plan and the runtime surface its checks read, "
                       "build its DLL (`python3 src/RimMandrake/Utils/winbuild.py %s`) and commit it; then run the "
                       "in-game checks on a free game" % mod, cost="new instrument",
                   why_sound="spec §4 Stage 3: its outputs are code, defs and art with each bar's checks; an in-game "
                             "check of a mod no game can load decides nothing")
            # the mod is built to its plan, read by a program (RIMMANDRAKE_GATE_LOOKS_AND_LIVE_ON_MOD_BUILT_CARD_PASSED_UNBUILT;
            # design/specs/2026-12-03-mod-built-check/boundary.md): Ignition 0.1.0 left Stage 3 on simulated state
            import mod_built as MBUILT
            try:
                mb = MBUILT.read(root, mod)
            except Exception as e:      # noqa: BLE001  could not look is never built
                mb = {"state": MBUILT.CNL, "faults": [], "why": "%s: %s" % (type(e).__name__, e)}
            clause("mod_built", "a program reads the mod built: its build_state.md (a census by a run that did not "
                   "write the code) is newer than its Source and Defs, holds no row that is not built and a row for each "
                   "locked bar and contract, each where resolves; About.xml, the DLL with its matching .srchash, Defs "
                   "that parse, each bar's test files and the runtime surface's names exist",
                   mb.get("state") == MBUILT.BUILT, [tref, rel(mod, MBUILT.PAGE)],
                   observed=MBUILT.summary(mb, mod), would_pass="`python3 src/RimMandrake/rimflow/mod_built.py check "
                   "%s` reads BUILT (exit 0)" % mod,
                   fix=MBUILT.path_to_pass(mb, mod) if mb.get("state") == MBUILT.NOT_BUILT else
                   "read again when the cause clears: %s" % mb.get("why"), cost="new instrument",
                   why_sound="owner, 2026-12-03: 'there was no deterministic check that a MOD EXISTS before it went "
                             "into testing?!'")
            clause("table_version", "the test table is for this Design Version",
                   tt is not None and str(tt.get("version")) == str(rec.get("version")), [tref],
                   observed="test_table.json version %s" % ((tt or {}).get("version") or terr),
                   would_pass="test_table.json remade with version %s" % rec.get("version"),
                   fix="remake the test table for this Design Version", cost="rerun")
        elif cur in ("blind_challenge", "in_game"):
            hand.append("steward_confirms")
            what = {"blind_challenge": "the blind judge's cycle record (maturation.py next reads its exit block; "
                                       "the exit itself is a proposal)",
                    "in_game": "the visit's in-game record (maturation.py next reads its exit block; the exit "
                               "itself is carried plus a proposal)"}[cur]
            clause("steward_confirms", "the steward has read %s and says the stage's exit is met" % what,
                   bool(steward), [req_ref], observed="steward_confirms: none in the request",
                   would_pass="--steward-confirms naming the run and the verdict read",
                   fix="the Conductor reads the stage's evidence and passes --steward-confirms", cost="owner",
                   why_sound="the stage's exit is not settled as a program check (plan section 3)")
            ingame_reading = None
            if forward:
                ingame_reading = exit_met_clause(root, mod, rec, cur, owner, clause, rec_ref, req_ref,
                                                 game_only_bars=go_bars, conductor=conductor)
            if cur == "in_game":
                # the BUILD MATCH (owner, 2026-11-17, narrowed 2026-11-21): a row counts on the build he walks when its
                # game build matches and neither the mod-list change nor the source change touches what it reads or
                # exercises (build_match.py, read by read_ingame_exit)
                n = max(1, len(ingame_openings(rec)))
                reading = ingame_reading if ingame_reading is not None else read_ingame_exit(root, mod, n)
                bm = reading.get("build_match")
                bm_blind = bool(((bm or {}).get("walk") or {}).get("could_not_look")) or any(
                    str(w).startswith(BLIND_MATCH) for w in reading.get("why") or [])
                if reading.get("builder_rows"):
                    bm_read = reasons_said(reading["why"])
                    bm_good = reading["state"] == "met"
                else:
                    bm_read = BM.summary(bm) if bm else "visit %d has no Exit block to read" % n
                    bm_good = bool(bm) and bm["read"] > 0 and not bm["rerun"] and not bm.get("deploy") and not bm.get("walk_why")
                    if not bm_good and bm_blind and BLIND_MATCH not in bm_read:
                        bm_read = "%s(%s)" % (BLIND_MATCH, bm_read)
                bm_how = "none in the request"
                if not bm_good and owner:   # his word passes it under exit_met's own rule (owner_override)
                    ev, bm_how = owner_override(root, mod, owner, ingame_openings(rec).get(n),
                                                "%s/visit_%d" % (INGAME_DIR, n), "in-game visit %d" % n)
                    if ev is not None:
                        bm_good = True
                        his_word_bm = {"owner_event": owner, "clause": "build_match",
                                       "to_run": list(bm["rerun"]) if bm else [],
                                       "deploy": (bm or {}).get("deploy") or None, "reading": bm_read}
                clause("build_match", "every in-game check's last row counts on the build he walks: its game build "
                       "equals the walk's, a membership change to its reference list adds or drops no mod it reads, "
                       "and its mod hash equals the walk's or the change since its commit touches nothing it "
                       "reads or exercises; the walk folder is the current source (build_match.py)",
                       bm_good, [rec_ref], observed="%s; owner override: %s" % (bm_read, bm_how),
                       would_pass="python3 src/RimMandrake/rimflow/build_match.py check --mod %s --visit %d exits 0, "
                                  "or --owner-said OWNER:<tsn> naming his event newer than the visit's reading"
                       % (mod, n),
                       fix="run only the listed checks on the walk build (each row carrying the fields `build_match.py "
                           "identity` prints)%s" % ("; first %s" % bm["deploy"] if bm and bm.get("deploy") else ""),
                       cost="rerun",
                       why_sound="his ruling of 2026-11-17 (RIMMANDRAKE_FOLD_STAGE_SEVEN_INTO_WALK_BRIEF_NO_VETO), "
                                 "narrowed by his of 2026-11-21 (RIMMANDRAKE_RERUN_ONLY_CHECKS_THE_CHANGE_TOUCHES_NOT_ALL_203): "
                                 "only the checks the change touches run again")
                tt6_, _ = read_json(root, mod, "version/test_table.json")
                known6 = dict(ingame_tests(tt6_))
                uo = [u for u in unrun_owed(root, mod, tt6_) if u.get("check") in known6]
                uref = rel(mod, UNRUN_FILE)
                clause("unrun_run", "every in-game check recorded UNRUN has run on a commit that holds its change",
                       not uo, [uref, rec_ref], observed="still UNRUN: %s" % "; ".join(
                           "%s (%s)" % (r.get("check"), r.get("owed_why")) for r in uo),
                       would_pass="a row for each on a commit that contains its UNRUN row's sha",
                       fix="run only these checks (%s) and write their rows" % ", ".join(
                           dict.fromkeys(str(r.get("check")) for r in uo)), cost="rerun",
                       why_sound="spec Stage 3 exit: an in-game check that no free game could take is UNRUN until a live run of it")
        elif cur == "pre_human":
            wc_read = "; ".join(["owed: %s (%s)" % (t, w) for t, w in wo["owed"].items()] +
                                ["could not look: %s" % w for w in wo["why"]])
            wc_good, wc_how = not wo["owed"] and not wo["why"], "none in the request"
            if not wc_good and owner:   # his word passes it under the one rule of exit_met and build_match
                n = max(1, len(ingame_openings(rec)))
                ev, wc_how = owner_override(root, mod, owner, ingame_openings(rec).get(n),
                                            "%s/visit_%d" % (INGAME_DIR, n), "in-game visit %d" % n)
                if ev is not None:      # move-records-walk-checks-standing-on-his-word
                    wc_good = True
                    his_word_bm = {"owner_event": owner, "clause": "walk_checks_stand", "to_run": list(wo["owed"]),
                                   "unread": list(wo["why"]), "deploy": None, "reading": wc_read}
            clause("walk_checks_stand", "no in-game check is owed on the build he walks: no UNRUN row is left, and no "
                   "change since a check's last row touches it or cannot be related to it (walk_owed), or his OWNER "
                   "event newer than the visit's reading overrides it", wc_good, [rec_ref, rel(mod, UNRUN_FILE)],
                   observed="%s; owner override: %s" % (wc_read, wc_how),
                   would_pass="python3 src/RimMandrake/rimflow/build_match.py check --mod %s names no check to run, or "
                              "--owner-said OWNER:<tsn> naming his event newer than the visit's reading" % mod,
                   fix="the tick sends the mod back to Stage 6 for only these checks (autovisit); by hand: maturation.py "
                       "advance %s --to in_game" % mod if wo["owed"] else "repair what could not be read, then advance again",
                   cost="rerun", why_sound="root CLAUDE.md, After a change, only the checks that the change touches run "
                   "again: those checks run before he walks the build (Pyrelands, 2026-11-24)")
            wb = read_walk_brief(root, mod, rec)
            clause("walk_brief", "the walk brief for this arrival is written from the records",
                   not wb["why"], [wb["path"], rec_ref],
                   observed="; ".join(wb["why"]) or "the brief %s is written by %s" % (wb["path"], wb.get("by")),
                   would_pass="%s with its walk, delta and gaps" % wb["path"],
                   fix="write it with maturation.py walk-brief %s --out %s" % (mod, wb["path"]), cost="edit")
            if to == "his_walk":
                # RIMMANDRAKE_STAGE_PYRELANDS_WALK_ON_ARCHSMALL_PENS_SMOKE_UNREAD: Pyrelands and FlowWorks reached his walk
                # with no walk_stage.json, so walk_stage.py could not stage the walk in one command
                wsp, wsw = rel(mod, "version/walk_stage.json"), walk_stage_why(root, mod)
                clause("walk_stage", "his walk is staged by one command: version/walk_stage.json (its save, rebuild steps "
                       "and stations) reads as walk_stage.py needs it", not wsw, [wsp, rec_ref],
                       observed=wsw or "%s reads" % wsp,
                       would_pass="python3 src/RimMandrake/Utils/walk_stage.py %s --game ArchSmall reads READY" % mod,
                       fix="write %s after design/concepts/GimmeSomeSlack/version/walk_stage.json: the walk save, the "
                           "steps that rebuild it, one station per sign" % wsp, cost="edit",
                       why_sound="his words of 2026-11-24 (walk_stage.py's docstring): staging a walk is one Python call "
                                 "to the bridge, with no model call")
                # RIMMANDRAKE_GATE_HIS_WALK_ON_STAGED_WALK_AND_JUDGED_LOOK: the walk is staged and a fresh judge's look reads
                # READY on the build of now; no OPEN line is read (OPEN also holds his picks and questions)
                wl = walk_look_read(root, mod, rec)
                inputs[wl["path"]] = json.dumps({k: wl[k] for k in ("state", "lines", "build_now", "why")}, sort_keys=True)
                clause("walk_look", "the walk was staged and a fresh judge's look at close captures of every station reads "
                       "READY on the build of now (this arrival's walk look record)", wl["ready"], [wl["path"], rec_ref],
                       observed="; ".join(wl["why"]),
                       would_pass="%s reads state READY and names the build of HEAD" % wl["path"],
                       fix="the tick's walk-look unit stages the walk on a free game and lands the record (by hand: %s); "
                           "a NOT READY look's faults are fixed by the mod's builder, then it looks again" % (WALK_LOOK_CMD % mod),
                       cost="rerun", why_sound="the Conductor's decision of 2026-12-13 after the Gimme Some Slack walk: "
                       "\"should not have been shown to me like this ... This is not what I am for, ok?\" (page "
                       "design/specs/2026-12-13-walk-brief-card-needs-the-look/boundary.md)")
            # RIMMANDRAKE_ROUTE_FLOWWORKS_WALK_TWO_FINDINGS_BACK_ELEVEN_FILED: his last walk's findings close first
            wo = walk_items_open(root, mod)
            wref = wo["path"] or rel(mod, WALK_BRIEF_DIR)
            inputs[wref] = json.dumps(wo, sort_keys=True)
            clause("walk_items_closed", "every item his last walk sent back (its walk result's fix, pick and scene "
                   "lists) is closed, dropped or superseded before he walks again", not wo["why"] and not wo["open"],
                   [wref, rec_ref],
                   observed="; ".join(wo["why"]) or "open from %s: %s" % (wo["path"], ", ".join(wo["open"])),
                   would_pass="each item of %s's fix, pick and scene lists closed on the ledger" % wref,
                   fix="the road back's fixers close the fix and scene items; a pick item closes on his pick",
                   cost="rerun", why_sound="spec Stage 8 road back: his objection stays in this version until fixed; "
                   "the walk of 2026-11-22 came back to him with his 2026-11-20 findings unfixed")
        elif cur == "his_walk":
            hand.append("owner_said")
            oe, owhy = owner_event(root, owner)
            clause("owner_said", "the version passes on his words alone", oe is not None, [req_ref],
                   observed="owner_said: %s" % owhy,
                   would_pass="--owner-said OWNER:<tsn>, his event on the OWNER shard passing the version",
                   fix="his walk ends with his words; pass them verbatim", cost="owner",
                   why_sound="the pass is his alone (carried, spec Stage 8)")
            if to == "passed":
                wid = walk_id = walk_identity(root, mod, rec)
                inputs["walk_build"] = json.dumps(wid, sort_keys=True)      # the reading the clause rests on
                clause("walk_build", "the pass names the one build he walked: the visit's mod source sha, the deployed "
                       "folder hash, the active mod list in order and the game build (build_match.py)", not wid["why"],
                       ["walk_build", rec_ref], observed="; ".join(wid["why"]) or "walk build: %s" % ", ".join(
                           "%s %s" % (k, str(wid.get(k))[:40]) for k in WALK_FIELDS),
                       would_pass=("the walk reading %s names one build with %s (his word passed this arrival's "
                                   "build match, so no visit names it)" % (wid["walk_reading"], ", ".join(WALK_FIELDS))
                                   if wid.get("walk_reading") else
                                   "the last in-game visit's rows name one mod_sha and build_match.py reads the walk "
                                   "savegame's mod hash, game build and mod list on %s" % BM.WALK_HOST),
                       fix=("write the walk reading of the staged walk: %s" % (WALK_READING_CMD % mod)
                            if wid.get("walk_reading") else
                            "read the walk build on the walk machine (build_match.py check --mod %s); a visit whose "
                            "rows name no single build is re-run" % mod), cost="rerun",
                       why_sound="RIMMANDRAKE_BIND_STAGE_EVIDENCE_TO_ONE_BUILD: a pass record names the build it passed "
                                 "(skeptical review 2026-11-15, claims_checked.md A12)")
                tt6, _ = read_json(root, mod, "version/test_table.json")
                rb_ok, rb_why = raid_bars_decided(root, mod, max(1, len(ingame_openings(rec))), tt6, conductor)
                clause("raid_bars_decided", "no bar that a raid scene decides is open when the version passes", rb_ok,
                       [req_ref, rec_ref], observed=rb_why,
                       would_pass="the raid scene, or the cheaper test that replaces it, passes; or --conductor-decision "
                                  "names each open bar and says what becomes of it",
                       fix="lift the raid pause when the tools can hold a raid still, and run the scene", cost="rerun",
                       why_sound="his ruling of 2026-11-23: raid tests wait for the tools; a paused scene is no pass "
                                 "(standing_rulings.md, The cheapest test that decides the bar)")
                prp = "%s/%s.json" % (PASS_RECORD_DIR, rec.get("version"))
                clause("pass_record_new", "this version has no pass record yet (a pass record is written once, never "
                       "rewritten)", not os.path.lexists(os.path.join(mod_dir(root, mod), prp)), [rec_ref, rel(mod, prp)],
                       observed="%s %s version %s already has %s" % (
                           mod, rec.get("stage"), rec.get("version"), rel(mod, prp)),
                       would_pass="no %s" % rel(mod, prp), fix="a passed version opens its next version instead, on "
                       "his recorded scope answer (maturation.py next-version)", cost="owner",
                       why_sound="Design Versions draft section 3.7: the pass record of each passed version")
    if forward and to == "blind_challenge" or (back and cur == to == "blind_challenge"):
        # one round per version (his card of 2026-11-29; design/specs/2026-11-30-one-blind-round-new-tests/boundary.md):
        # rounds are counted over the version (cycles.total), and a move opens one unless no_round_why says it opens
        # none (a re-entry after the round, or nothing new), or it is a self-move before any judge recorded the round
        total = (rec.get("cycles") or {}).get("total") or 0
        if cur != "blind_challenge":
            opens = not no_round_why(root, mod, rec)
        else:
            opens = not (total >= 1 and not os.path.isdir(os.path.join(mod_dir(root, mod), BLIND_DIR,
                                                                         "cycle_%d" % total)))
        import pipeline_control as PC       # the one control store (`pipe add <Mod> blind_cycles_total -1`)
        done, lim = PC.used(mod, "blind_cycles_total", total), _blind_cycles_per_version(mod)
        if opens and done >= lim:
            hand.append("conductor_decision")
        clause("one_round", "the version round allowance is in ./pipe settings mod_pipeline.blind_cycles_per_version; "
               "a round beyond that allowance needs the Conductor's decision", not opens or done < lim or bool(conductor), [rec_ref, req_ref],
               observed="rounds of version %s: %d of %d; this move opens %s; conductor_decision: none in the request"
                        % (rec.get("version"), done, lim, "one" if opens else "none"),
               would_pass="--conductor-decision saying what the Conductor chose (one more round, a road back to "
                          "offline build through a game-only item, a repaired criterion, or a deferred bar)",
               fix="bring the Conductor the round's SUMMARY.md and pass its decision", cost="owner",
               why_sound="his card of 11:58 PM PST 2026-11-29: one round, new tests only (OWNER:1796025599905464933)")
    if forward and cur in ("offline_build", "blind_challenge") or (back and cur == to == "blind_challenge"):
        # PRE_JUDGEMENT_CERTIFICATE (RIMMANDRAKE_CERTIFY_BARS_BEFORE_JUDGE_RED_TEST_WENT_IN): no judge or visit goes in
        # while a program can see a bar's offline decider unregistered, run on another build, or red
        cv = certificate(root, mod, to)
        ref = [r for r in cv["rows"] if r["status"] == "REFUSED"]
        clause("judge_certificate", "every bar's offline deciders are registered, ran on this build and are green "
               "(maturation.py certificate)", cv["ok"], [rel(mod, "version/test_table.json")],
               observed="%s%s" % (JC.summary(cv), "".join("; %s/%s %s: %s" % (r["bar"], r["test"], r["clause"],
                                                                               r["observed"]) for r in ref[:3])),
               would_pass="maturation.py certificate %s --to %s exits 0" % (mod, to),
               fix=JC.first_fix(cv), cost="rerun",
               why_sound="his question of 2026-11-15: no reason to send it in knowing it will fail (spec "
                         "2026-11-15-cheap-guards-at-every-door.md section 4)")
    sha = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True,
                         timeout=60).stdout.strip()
    # the family is the brief, not the move: the calibration registry is an exact lookup, so a family carrying the
    # transition could never match a calibrated row (the transition stays in `request`, and in from/to below)
    verdict = {"item": "%s@%s" % (mod, rec.get("version")), "family": ADVANCE_FAMILY,
               "sha": sha or UNM, "given": {"criteria": crit, "inputs": inputs}, "passed": passed,
               "refusals": refusals}
    return {"ok": not refusals, "verdict": verdict, "hand_steps": hand, "from": cur, "to": to, "walk_identity": walk_id,
            "build_match_on_his_word": his_word_bm, "revision": revision, "road_back": rbh}


# ---- the move --------------------------------------------------------------------------------------------------------

def ledger_stage_move(root, mod, cur, to, by, move=None, at=None):
    """A mod that has a ledger keeps its stage equal to the stage record's: one DISPATCH stage.accepted per move (a
    backfill alone left ExplosiveKnockback's ledger at offline_build after it moved to in_game). -> the event id, or
    None for a mod with no ledger."""
    import modledger
    if not os.path.isdir(os.path.join(root, "design", "concepts", mod, "ledger")) and not modledger.read(root, mod):
        return None
    # move (its number on the record) and at keep a transition made a second time from reading as a duplicate of the
    # first: the idempotency key is derived from the body (FlowWorks his_walk -> in_game, 2026-11-21 and 2026-11-22)
    body = {"from": cur, "to": to, "by": by}
    if move is not None:
        body.update(move=move, at=at)
    return modledger.append(root, mod, "DISPATCH", "stage.accepted", "stage", body=body, env_writer=None)


def ledger_version_open(root, mod, new, by, why):
    """A mod that has a ledger opens each new Design Version in it when next-version opens the record: one DISPATCH
    version.open (RIMMANDRAKE_OPEN_MOD_LEDGER_VERSION_WITH_ITS_NEXT_VERSION: GimmeSomeSlack's ledger still read 0.1.0
    after 0.1.1 opened, so its 0.1.1 stage moves were tagged 0.1.0). -> the event id, or None for a mod with no ledger."""
    import modledger
    if not os.path.isdir(os.path.join(root, "design", "concepts", mod, "ledger")) and not modledger.read(root, mod):
        return None
    return modledger.append(root, mod, "DISPATCH", "version.open", "version",
                            body={"version": str(new), "text": fulltext.fit("opened by next-version (%s): %s" % (by, why),
                                                                            modledger.std()["caps"]["text"])},
                            version=str(new), env_writer=None)


def tag_new_since(verdict):
    """RIMMANDRAKE_COUNT_ADVANCE_REFUSALS_SO_A_LOOP_RINGS: say what is new in each refusal since the item's earlier
    counted ones, MEASURED from the contract's counters (as coverage_judge.tag_gaps does), never guessed; the record
    the gate builds says "first", which the contract refuses once a refusal is counted. -> the prior refused count.
    Raises OSError/ValueError when the counters cannot be read: an unknown prior is not a prior of zero."""
    it = RC.counters()["items"].get(verdict["item"]) or {}
    prior, seen = int(it.get("refused") or 0), it.get("clauses") or {}
    for rec in verdict["refusals"]:
        c = rec["clause"]
        # `late` is never written: the gate reads every clause of the move every time, so it cannot miss one and
        # then bring it late
        rec["new_since"] = "first" if not prior else (
            "unfixed:%s" % c if seen.get(c) else "regression:%s" % c)
    return prior


def submit_line(res):
    """One line saying what the refusal contract did with this verdict, or None when it was not submitted at all.
    Four answers, never collapsed: counted / submitted but not counted (with why) / the count could not be written
    (which is not a count of zero) / malformed (the caller prints that one)."""
    if res.get("submit_error"):
        return "COUNT NOT WRITTEN: %s. The refusal count is UNREADABLE, not zero: the %s alarm cannot ring until " \
               "the store is reachable again." % (res["submit_error"], RC.ALARM_ID)
    s = res.get("submit")
    if not s:
        return None
    if s.get("counted"):
        why = ["counted: %s" % res["verdict"]["item"]]
        if s.get("repair_due"):
            why.append("clause %s refused %d times: criteria repair due" % (", ".join(s["repair_due"]),
                                                                            RC.CLAUSE_REPAIR_AT))
        for a in s.get("alarms") or []:
            why.append("%s raised on %s: %s" % (RC.ALARM_ID, a.get("subject"), a.get("why")))
        return "; ".join(why)
    why = ("the brief %s is %s, so a refusal is stored and shown only" % (res["verdict"]["family"],
                                                                          s.get("calibration"))
           if s.get("advisory") else "nothing has changed since the stored refusal of clause %s"
           % ", ".join(s.get("cached") or []))
    return "SUBMITTED BUT NOT COUNTED (%s)" % why


def advance(root, mod, to, by, why, steward=None, conductor=None, owner=None, waits_on=None, game_only=None,
            first_files=None, confirmed_extra=None, expect_stage=None):
    """first_files {path: text}: NEW files written once in the move's locked write (a walk result); confirmed_extra:
    more fields for the move's `confirmed`; expect_stage: refuse unless the record stands there (walk_result)."""
    if expect_stage is not None:
        here = load(root, mod)
        if here is None or here.get("stage") != expect_stage:
            return {"ok": False, "why": "the record stands at %s, not %s" % (
                "no stage record" if here is None else here.get("stage"), expect_stage), "verdict": {"refusals": []}}
    res = evaluate(root, mod, to, steward=steward, conductor=conductor, owner=owner, by=by, why=why, check_by=True,
                   game_only=game_only)
    res["submit"], res["submit_error"], prior, errs = None, None, 0, []
    try:
        prior = tag_new_since(res["verdict"])
    except (OSError, ValueError) as e:
        # the count could not be LOOKED at: with the prior unknown the new_since tags cannot be trusted, so nothing
        # is submitted (a submit would store a malformed row and alarm the brief for the store's own fault)
        res["submit_error"] = "the refusal counters could not be read (%s: %s)" % (type(e).__name__, e)
    if not res["submit_error"]:
        try:
            sub = RC.submit(res["verdict"], now=now_ts())
        except (OSError, ValueError) as e:
            res["submit_error"] = "the refusal store could not be written (%s: %s)" % (type(e).__name__, e)
        else:
            res["submit"] = {k: sub.get(k) for k in ("ok", "counted", "cached", "advisory", "calibration",
                                                     "repair_due", "alarms", "may_judge", "pointer")}
            errs = sub["errors"]
    if res["submit"] is None:
        # the store is unreachable: the verdict is still checked here, against the prior the counters gave (0 when
        # they could not be read), so a malformed verdict is never excused by the store's silence
        errs = RC.check(res["verdict"], prior=prior)
    if errs:
        res["malformed"] = errs
        res["ok"] = False
        return res
    if not res["ok"]:
        return res
    return _write_advance(root, mod, to, by, why, res, steward, conductor, owner, waits_on, game_only,
                          first_files, confirmed_extra)


def _write_advance(root, mod, to, by, why, res, steward=None, conductor=None, owner=None, waits_on=None,
                   game_only=None, first_files=None, confirmed_extra=None, owner_pass=None):
    rec = load(root, mod)
    cur, t = (rec or {}).get("stage"), now_ts()
    rec = rec or {}
    if (cur, rec.get("version"), len(rec.get("moves") or [])) != res["revision"]:
        # another move landed between the evaluation and this write: what was checked is not what would be moved
        res["ok"], res["moved_meanwhile"] = False, "the record is %s now, not the %s evaluated" % (
            (cur, rec.get("version"), len(rec.get("moves") or [])), res["revision"])
        return res
    when = pac_heading(t)
    uncounted = None
    not_opened = no_round_why(root, mod, rec) if to == "blind_challenge" and cur != "blind_challenge" else None
    if to == "blind_challenge":
        c = rec.setdefault("cycles", {"visit": 0, "total": 0})
        k = c.get("total") or 0
        if not_opened:
            pass        # one round per version: a re-entry, or a version with nothing new, opens no round
        elif cur == "blind_challenge" and k >= 1 and not os.path.isdir(os.path.join(mod_dir(root, mod), BLIND_DIR,
                                                                                    "cycle_%d" % k)):
            # RIMMANDRAKE_SEND_FIXES_TO_NEW_BLIND_JUDGE: the counter counts judge runs; cycle k has no record yet
            uncounted = "cycle %d has no record (no judge ran it), so the cycle counter stays at %d" % (k, k)
        else:
            c["visit"] = c["visit"] + 1 if cur == "blind_challenge" else 1
            c["total"] += 1
    if to == "pre_human":
        rec["pre_human_arrivals"] = rec.get("pre_human_arrivals", 0) + 1
    # the detached or role run that made the move; a move with no unit was made by a hand (maturation_hands.py)
    move = {"from": cur, "to": to, "at": iso(t), "by": by, "why": why, "unit": os.environ.get("RM_ROLE_UNIT") or None,
            "item": move_item(),
            "confirmed": {k: v for k, v in (("steward_confirms", steward), ("conductor_decision", conductor),
                                            ("owner_said", owner), ("game_only", ", ".join(game_only or ()))) if v},
            "checks_passed": [p["clause"] for p in res["verdict"]["passed"]]}
    move["confirmed"].update(confirmed_extra or {})
    if res.get("build_match_on_his_word"):     # move-records-checks-standing-on-his-word
        move["build_match_on_his_word"] = res["build_match_on_his_word"]
    if uncounted:
        move["cycle_not_counted"] = uncounted
        res["cycle_not_counted"] = uncounted
    if not_opened:
        move["round_not_opened"] = not_opened
        res["round_not_opened"] = not_opened
    table_repair = None
    if to == "offline_build":
        tt_pre, _ = read_json(root, mod, "version/test_table.json")
        if isinstance(tt_pre, dict):
            rep_ids, rep_err = compute_runnable_flags(tt_pre, root=root)
            if not rep_err and rep_ids:
                table_repair = (rep_ids, tt_pre)
                move["table_flags_repaired"] = len(rep_ids)
                res["table_flags_repaired"] = rep_ids
    rec.setdefault("moves", []).append(move)
    rec["stage"], rec["stage_label"], rec["since"], rec["since_from"] = to, label(to), iso(t), "advance by %s" % by
    rec["at_door"] = False
    jtext = read_text(root, mod, "journal.md")
    if jtext is not None:
        jtext, old_stage = replace_bullet(jtext, "Stage now", "- **Stage now:** %s, since %s (`%s`)."
                                          % (LINE[to], when, RECORD))
        jtext, old_wait = replace_bullet(jtext, "Waiting on", "- **Waiting on:** %s" % (
            waits_on or "not yet written for this stage; the steward writes it (the earlier line is in the history "
                        "entry of %s)." % when))
        if conductor:
            jtext = add_intervention(jtext, "- CONDUCTOR INTERVENED (stage %s, %s, kind decision): %s. Source: "
                                            "maturation.py advance by %s, cycle %d." % (
                                                col_of(to), when, conductor.rstrip("."), by, rec["cycles"]["visit"]))
        entry = ["### %s, stage change: %s to %s (by %s)" % (when, label(cur), label(to), by), "",
                 "- Why: %s" % why,
                 "- Checks passed: %s." % ", ".join(move["checks_passed"])]
        for k, v in move["confirmed"].items():
            entry.append("- %s: %s" % (k.replace("_", " ").capitalize(), v))
        hw_line = his_word_line(dict(rec, stage=to))
        if hw_line:
            entry.append("- %s." % hw_line)
        if to == "blind_challenge" and not_opened:
            entry.append("- No blind round opens: %s." % not_opened)
        elif to == "blind_challenge":
            entry.append("- Blind cycle %d of this visit (%d in all)." % (rec["cycles"]["visit"], rec["cycles"]["total"]))
        if table_repair:
            entry.append("- Form repair: computed missing runnable flags on %d bar(s) of version/test_table.json."
                         % len(table_repair[0]))
        entry.append("- Was, \"Stage now\": %s" % (old_stage or "none"))
        entry.append("- Was, \"Waiting on\": %s" % (old_wait or "none"))
        entry.append("- Record: `%s`." % RECORD)
        jtext = jtext.rstrip("\n") + "\n\n" + "\n".join(entry) + "\n"
    first = None
    if owner_pass:
        prp, pr = pass_record(root, mod, rec, owner, owner_pass["commit"], t, owner_pass["build"])
        pr.update(owner_said=owner_pass["authority"], unchecked=owner_pass["unchecked"])
        first = {prp: dump(pr)}
        res["pass_record"] = rel(mod, prp)
    elif cur == "his_walk" and to == "passed":
        # RIMMANDRAKE_BIND_STAGE_EVIDENCE_TO_ONE_BUILD: the pass record goes in the same lock, written BEFORE the stage
        # record (a stage that reads passed always has its record) and only where no file stands yet
        wid = res.get("walk_identity")
        if not wid or wid.get("why"):
            res["ok"] = False
            res["moved_meanwhile"] = "no validated walk build to record: %s" % ((wid or {}).get("why") or "none read")
            return res
        taken = pass_tag_taken(root, mod, rec.get("version"))
        if taken:      # RIMMANDRAKE_TAG_EACH_PASSED_MOD_VERSION_PIPELINE_DOES_IT: refused before any write
            res["ok"], res["tag_taken"] = False, taken
            return res
        prp, pr = pass_record(root, mod, rec, owner, res["verdict"].get("sha"), t, wid)
        first = {prp: json.dumps(pr, indent=1, sort_keys=True) + "\n"}
        res["pass_record"] = rel(mod, prp)
    try:
        new_files = {}
        for part in (first, first_files):
            if part:
                new_files.update(part)
        commit_move(root, mod, rec, jtext, first=new_files if new_files else None, expect=res["revision"])
    except (MovedMeanwhile, FileExistsError) as e:
        res["ok"], res["moved_meanwhile"] = False, str(e)
        return res
    if table_repair:
        tp = os.path.join(mod_dir(root, mod), "version", "test_table.json")
        tmp = tp + ".tmp.%d" % os.getpid()
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(table_repair[1], fh, indent=1, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp, tp)
    ledger_stage_move(root, mod, cur, to, by, move=len(rec["moves"]), at=move["at"])
    if first:
        # the pass is made and stays made; landing and tagging it can only add res["tag"] or res["untagged"]
        res.update(tag_pass(root, mod, rec.get("version"), paths=pass_paths(root, mod, list(first),
                                                                             jtext is not None),
                            slender=bool(owner_pass)))
    return res


def _mod_lock(root, mod):
    import fcntl
    os.makedirs(mod_dir(root, mod), exist_ok=True)
    f = open(os.path.join(mod_dir(root, mod), ".stage_move.lock"), "w")
    fcntl.flock(f, fcntl.LOCK_EX)
    return f


class MovedMeanwhile(RuntimeError):
    """The record on disk is not the one the move was evaluated on: another move landed first."""


def _absent(path):
    """True only when the path is measured absent; a stat that fails any other way is not absence."""
    try:
        os.lstat(path)
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


class RollbackIncomplete(OSError):
    """A move's write failed and at least one put-back failed too: the files named are left as the move wrote them."""


def commit_move(root, mod, rec, jtext=None, extra=None, first=None, expect=None):
    """RIMMANDRAKE_WRITE_STAGE_MOVES_ATOMICALLY: one move is one locked write. Under the mod's lock the record is
    written first (a failed record write leaves no journal line), then the journal and any extra {path: text}; a later
    write that fails puts every file already written back as it was and raises; every put-back is tried even when one
    fails, and then RollbackIncomplete names each file left unrestored. An existing file that cannot be read is never
    written over (its old text could not be put back). `first` {path: text} are NEW files
    written before the record (a pass record): one that already exists, even unreadable, raises before any write.
    expect (stage, version, number of moves): the record on disk must still read so under the lock, else
    MovedMeanwhile before any write."""
    lk = _mod_lock(root, mod)
    try:
        if expect is not None:
            now = load(root, mod) or {}
            got = (now.get("stage"), now.get("version"), len(now.get("moves") or []))
            if got != tuple(expect):
                raise MovedMeanwhile("the record is %s under the lock, not the %s evaluated" % (got, tuple(expect)))
        for p in sorted(first or {}):
            if os.path.lexists(os.path.join(mod_dir(root, mod), p)):
                raise FileExistsError("%s already exists: it is written once, never replaced" % rel(mod, p))
        todo = sorted((first or {}).items())
        if rec is not None:
            todo.append((RECORD, dump(rec)))
        if jtext is not None:
            todo.append(("journal.md", jtext))
        todo.extend(sorted((extra or {}).items()))
        done = []
        try:
            for p, text in todo:
                was = read_text(root, mod, p)
                if was is None and not _absent(os.path.join(mod_dir(root, mod), p)):
                    raise OSError("%s exists or cannot be looked at, and cannot be read: its text could not be put "
                                  "back" % rel(mod, p))
                write_text(root, mod, p, text)
                done.append((p, was))
        except Exception as e:
            left = []
            for p, was in reversed(done):
                try:
                    if was is None:
                        try:
                            os.remove(os.path.join(mod_dir(root, mod), p))
                        except FileNotFoundError:
                            pass
                    else:
                        write_text(root, mod, p, was)
                except Exception as be:
                    left.append("%s (%s)" % (rel(mod, p), be))
            if left:
                raise RollbackIncomplete("the move failed (%s) and %d file(s) are left as it wrote them: %s"
                                         % (e, len(left), "; ".join(left))) from e
            raise
    finally:
        lk.close()


def _semver(v):
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?$", str(v or ""))
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4) is None) if m else None


def _git_show(root, commit, path):
    r = subprocess.run(["git", "-C", root, "show", "%s:%s" % (commit, path)], capture_output=True, text=True, timeout=120)
    if r.returncode:
        return None
    try:
        return json.loads(r.stdout)
    except ValueError:
        return None


def _git_has_commit(root, commit):
    r = subprocess.run(["git", "-C", root, "cat-file", "-e", "%s^{commit}" % commit], capture_output=True, text=True,
                       timeout=1800)  # budget: class=call
    return r.returncode == 0


LOCK_PINNED = ("tree.json", "sheet.md", "scenes.json", "floor.json", "exam.json", "record.json", "plan.md", "stage.json",
               "coverage_verdict.json")


def _git_blob(root, commit, path):
    r = subprocess.run(["git", "-C", root, "rev-parse", "%s:%s" % (commit, path)], capture_output=True, text=True,
                       timeout=120)
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def pin_bars_md(root, mod, v, ids, blob=None):
    """RIMMANDRAKE_PIN_BARS_MD_WHEN_PIPELINE_LOCKS_A_MOD: write version/bars.md, the git blob of each locked file at
    VERSION.json's locked_from_commit, when no bars.md exists (a hand lock wrote one; the pipeline's lock did not, and
    the re-pin rule, the judges' inputs and every preflight's pin check read it). Never rewrites one pinned at this lock.
    RIMMANDRAKE_PIN_BARS_MD_AT_EACH_VERSION_LOCK_NOT_ONLY_FIRST: a bars.md that does not name this lock commit holds an
    earlier lock's pins (a next version found the last version's file); it is kept as previous/<its version>/bars.md
    (never over another file) and this version's pins are written. -> path or None."""
    bp = os.path.join(mod_dir(root, mod), "version", "bars.md")
    c = v.get("locked_from_commit")
    if os.path.exists(bp):
        with open(bp, encoding="utf-8", errors="replace") as f:
            old = f.read()
        if not c or ("`%s`" % c) in old:
            return None
        m = re.match(r"#\s+\S+\s+([0-9][0-9A-Za-z.+-]*)", old)
        was = m.group(1) if m and m.group(1) != str(v.get("version")) else "before_%s" % v.get("version")
        keep = os.path.join(mod_dir(root, mod), "version", "previous", was, "bars.md")
        if os.path.exists(keep):
            with open(keep, encoding="utf-8", errors="replace") as f:
                same = f.read() == old
            if not same:
                keep = os.path.join(os.path.dirname(keep), "bars.before_%s.md" % str(c)[:10])
        if not os.path.exists(keep):
            write_text(root, mod, os.path.relpath(keep, mod_dir(root, mod)), old)
    blob = blob or (lambda c, p: _git_blob(root, c, p))
    rows = [(f, blob(c, rel(mod, f))) for f in LOCK_PINNED]
    rows = [(f, b) for f, b in rows if b]
    L = ["# %s %s: the bars, locked as they stood on %s" % (mod, v.get("version"), v.get("locked_on") or "UNMEASURED"),
         "", "Locked by %s (%s). Nothing here edits a bar: this file points at the bars and pins their bytes. State: %s."
         % (v.get("locked_by") or "UNMEASURED", v.get("per_ruling") or v.get("why") or "no ruling recorded",
            v.get("state")), "",
         "Lock commit: `%s`. Written by `maturation.py lock-bars` with the first record of the locked bars." % c, "",
         "## The locked files", "", "| file | git blob at the lock commit | role |", "|---|---|---|"]
    L += ["| `%s` | `%s` | locked input |" % (rel(mod, f), b) for f, b in rows]
    L += ["", "## Counts at the lock", "", "- Bars: **%d**, the ids in `locked_bars.json`." % len(ids),
          "- A locked file changed after the lock ONLY in test text, check wording or bookkeeping fields is re-pinned "
          "here with a journal line; a changed bar is his card (re-pin rule, 2026-11-14).", ""]
    write_text(root, mod, "version/bars.md", "\n".join(L))
    return rel(mod, "version/bars.md")


def lock_bars(root, mod, by, why, add=(), remove=(), source=None, show=None, blob=None):
    """RIMMANDRAKE_DERIVE_CHECKS_FROM_LOCKED_BARS: record the locked version's bar ids in version/locked_bars.json, the
    list the test table is compared with. The first record derives them from the lock itself: coverage_judge's
    required_ids (record.json inventory, then tree.json leaves) at VERSION.json's locked_from_commit, less
    bars_moved_to_next_version, plus bars_added_after_lock. Any --add/--remove (a bar his card added or moved) cites his
    event, OWNER:<tsn>, or the Conductor window's act under the user-acts ruling (owner 2026-11-19; a removal names
    lost: and undo:); an agent never changes a bar on its own word. -> {"ok", "why", "ids"}."""
    import concept_tree as CT
    from_git = show is None     # a test's show reads no clone, so no clone says whether its commit exists
    show = show or (lambda c, p: _git_show(root, c, p))
    v, verr = read_json(root, mod, "version/VERSION.json")
    if not isinstance(v, dict):
        return {"ok": False, "why": "version/VERSION.json: %s" % verr}
    if not str(v.get("state") or "").startswith("locked"):
        return {"ok": False, "why": "VERSION.json state is %r: the bars are recorded at Lock" % v.get("state")}
    add, remove = [x for x in add if x], [x for x in remove if x]
    if add or remove:
        m = re.match(r"^OWNER:(\d+)$", str(source or "").strip())
        ev = CT.owner_events(root, REPO).get(m.group(1)) if m else None
        his = isinstance(ev, dict) and bool(str(ev.get("ownerSaid") or ev.get("byCard") or "").strip())
        if not his:
            # owner 2026-11-19: the Conductor window may add a bar, and remove one mindfully (lost: / undo: in its why)
            import conductor_acts as CA
            ok, cwhy = CA.is_conductor_event(ev, act="loosen a bar" if remove else "add a bar")
            if not ok:
                return {"ok": False, "why": "--source %r is neither one of his OWNER events with his words nor the "
                        "Conductor's act under %s (%s): an agent never changes a bar on its own word"
                        % (source, CA.RULING, cwhy)}
    cur, _ = read_json(root, mod, LOCKED_BARS)
    hist = list(cur.get("history") or []) if isinstance(cur, dict) else []
    if isinstance(cur, dict) and cur.get("version") == v.get("version") and isinstance(cur.get("ids"), list):
        ids, how = list(cur["ids"]), "changed by his card"
        if not add and not remove:
            return {"ok": False, "why": "%s already records %d bars for %s; a change needs --add/--remove with --source "
                    "OWNER:<tsn>" % (LOCKED_BARS, len(ids), v.get("version"))}
    else:
        c = v.get("locked_from_commit")
        if not c:
            return {"ok": False, "why": "VERSION.json has no locked_from_commit to derive the locked bars from"}
        rec, tree = show(c, rel(mod, "record.json")), show(c, rel(mod, "tree.json"))
        if not isinstance(tree, dict):
            if from_git and not _git_has_commit(root, c):
                # another cause than a commit with no tree.json, so another answer (2026-11-27: the tick had stamped
                # a HEAD that never landed, and each helper clone read "tree.json at ... cannot be read")
                return {"ok": False, "why": "VERSION.json locked_from_commit %s is not a commit in this clone: the lock "
                        "named a commit that never reached origin/main. Set locked_from_commit to the commit of "
                        "origin/main that holds the same locked files, with a journal line" % c}
            return {"ok": False, "why": "tree.json at %s cannot be read" % c}
        rows = ((rec or {}).get("inventory") or [] if isinstance(rec, dict) else []) + (tree.get("leaves") or [])
        ids = list(dict.fromkeys(x["id"] for x in rows if isinstance(x, dict) and isinstance(x.get("id"), str)))
        moved = [x for x in v.get("bars_moved_to_next_version") or [] if isinstance(x, str)]
        later = [x for x in v.get("bars_added_after_lock") or [] if isinstance(x, str)]
        how = ("required_ids at locked_from_commit %s (%d), less bars_moved_to_next_version (%d), plus "
               "bars_added_after_lock (%d)" % (c, len(ids), len(moved), len(later)))
        ids = [i for i in ids if i not in moved] + [a for a in later if a not in ids]
    gone = [r for r in remove if r not in ids]
    if gone:
        return {"ok": False, "why": "--remove %s: not a locked bar" % ", ".join(gone)}
    ids = [i for i in ids if i not in remove] + [a for a in add if a not in ids]
    hist.append({"at": dt.datetime.fromtimestamp(now_ts(), dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "by": by, "why": why, "how": how, "source": source, "added": add, "removed": remove,
                 "count": len(ids)})
    out = {"schema": 1, "mod": mod, "version": v.get("version"), "locked_from_commit": v.get("locked_from_commit"),
           "ids": ids, "history": hist}
    write_text(root, mod, LOCKED_BARS, json.dumps(out, indent=1) + "\n")
    if not (isinstance(cur, dict) and cur.get("version") == v.get("version") and isinstance(cur.get("ids"), list)):
        pin_bars_md(root, mod, v, ids, blob)
    else:
        # RIMMANDRAKE_RECOUNT_BARS_MD_ON_CARD_CHANGE_SAID_FIFTYONE: a card's add or remove keeps the count
        # that bars.md states level with the record (Pyrelands 0.2.0's read 51 against 50 locked ids); the pins stay
        bp = os.path.join(mod_dir(root, mod), "version", "bars.md")
        if os.path.exists(bp):
            with open(bp, encoding="utf-8", errors="replace") as f:
                old = f.read()
            new = re.sub(r"- Bars: \*\*\d+\*\*, the ids in `locked_bars.json`\.",
                         "- Bars: **%d**, the ids in `locked_bars.json`." % len(ids), old)
            if new != old:
                write_text(root, mod, "version/bars.md", new)
    total = None
    n0 = v.get("bars_total")
    if isinstance(n0, int) and not isinstance(n0, bool) and n0 != len(ids):
        # VERSION.json counts the version's bars: a record that adds or removes one keeps the count level (Gimme Some
        # Slack 0.2.0 read 57 against the 59 his order of 2026-11-24 locked, and its ledger readiness test failed)
        v2 = dict(v, bars_total=len(ids))
        if isinstance(v.get("measured_from"), (dict, type(None))):
            v2["measured_from"] = dict(v.get("measured_from") or {}, bars_total="the %d ids of %s (lock-bars, %s; was %d)"
                                       % (len(ids), LOCKED_BARS, hist[-1]["at"], n0))
        write_text(root, mod, "version/VERSION.json", json.dumps(v2, indent=1, ensure_ascii=False) + "\n")
        total = {"was": n0, "now": len(ids)}
    return {"ok": True, "why": how, "ids": ids, "bars_total": total, "ledger": ledger_bars_sync(root, mod)}


def ledger_bars_sync(root, mod):
    """A mod that has a ledger takes each lock record's bars into it (modledger_backfill.sync_bars): lock-bars wrote
    Explosive Knockback 0.2.0's 73 ids to locked_bars.json while its ledger kept 0.1.0's 59, and the readiness test
    stopped the tick's holder (RIMMANDRAKE_REPAIR_KNOCKBACK_LEDGER_READINESS_STOPS_TICK_HOLDER). After the record is
    written: a ledger that cannot take it never rolls the lock back, and says why. -> sync_bars' result, None for a
    mod with no ledger, or {"ok": False, "why"} when the sync raised."""
    import modledger_backfill
    try:
        return modledger_backfill.sync_bars(root, mod)
    except Exception as e:      # noqa: BLE001  the lock stands; the ledger's refusal is said, never swallowed
        return {"ok": False, "why": "the mod ledger did not take the lock record (%s: %s); run modledger_backfill.py "
                "bars --mod %s" % (type(e).__name__, e, mod)}


def scope_page(version):
    """The Designer's scope proposal page of a next Design Version (it opens and locks nothing)."""
    return "version/next_version/scope_proposal_%s.md" % version


def scope_answer_problem(root, mod, v, new):
    """RIMMANDRAKE_CARRY_HIS_WORD_NEXT_VERSION_SCOPE_IS_HIS_REVIEW (owner, 2026-11-26): a mod's next Design Version
    opens only on his answer to its scope. -> None when VERSION.json's scope_answer is OWNER:<tsn> naming his recorded
    answer (an OWNER event carrying ownerSaid or byCard) or the Conductor window's act; else the fault and its repair:
    what is missing (his answer) and who brings it (the Conductor)."""
    import concept_tree as CT
    import conductor_acts as CA
    page = rel(mod, scope_page(new))
    has_page = not _absent(os.path.join(mod_dir(root, mod), scope_page(new)))
    repair = ("The Designer writes %s (%s; it opens and locks nothing). The Conductor brings it to him and records "
              "his answer (`rimflow note <item> --owner-said \"<his words>\"` or `--by-card`), then writes "
              "\"scope_answer\": \"OWNER:<tsn of that event>\" into %s and runs next-version again."
              % (page, "it exists" if has_page else "absent: write it first", rel(mod, "version/VERSION.json")))
    sa = str(v.get("scope_answer") or "").strip()
    if not sa:
        return ("%s %s is a next Design Version: it opens only on his answer to its scope, and VERSION.json names no "
                "scope_answer. Missing: his answer. %s" % (mod, new, repair))
    m = re.fullmatch(r"OWNER:([0-9]+)", sa)
    if not m:
        return "VERSION.json scope_answer %r is not OWNER:<tsn> (his recorded answer). %s" % (sa[:60], repair)
    events = CT.owner_events(root, REPO)
    ev = events.get(m.group(1))
    if not isinstance(ev, dict):
        if getattr(events, "unread", False):
            return "COULD NOT LOOK: no OWNER shard could be read, so scope_answer %s is unread. %s" % (sa, repair)
        return "VERSION.json scope_answer %s is not on the OWNER shard. %s" % (sa, repair)
    if str(ev.get("ownerSaid") or ev.get("byCard") or "").strip():
        return None
    ok, _ = CA.is_conductor_event(ev, act="open a next design version")
    if ok:
        return None
    return ("VERSION.json scope_answer %s carries no byCard or ownerSaid and is not the Conductor window's act. %s"
            % (sa, repair))


def next_version(root, mod, by, why, *, confirmed=None):
    """RIMMANDRAKE_WRITE_STAGE_MOVES_ATOMICALLY: open the record of the version VERSION.json now names. Allowed when the
    record's version has passed, or VERSION.json names a newer version (the Designer opened it; locked or not). The old
    record is kept as version/stage_record_<version>.json; the new one starts at the Designer, or at preflight when
    VERSION.json is already locked (Stage 1's exit). -> {"ok", "why", "from", "to", "stage"}."""
    rec = load(root, mod)
    if rec is None:
        return {"ok": False, "why": "%s has no stage record; seed it first" % mod}
    v, verr = read_json(root, mod, "version/VERSION.json")
    if not isinstance(v, dict):
        return {"ok": False, "why": "version/VERSION.json: %s" % verr}
    old, new = rec.get("version"), v.get("version")
    a, b = _semver(old), _semver(new)
    if b is None:
        return {"ok": False, "why": "VERSION.json names no semantic version (%r)" % new}
    if a is not None and b <= a:
        return {"ok": False, "why": "VERSION.json says %s, not newer than the record's %s: the Designer writes the "
                "scope page %s; the next version opens in VERSION.json only on his recorded answer" % (
                    new, old, rel(mod, "version/next_version/scope_proposal_<version>.md"))}
    if rec.get("stage") != "passed" and a is not None and b[:3] == a[:3]:
        return {"ok": False, "why": "the record's %s has not passed" % old}
    if not CT_txt(why):
        return {"ok": False, "why": "a version move says why"}
    if a is not None and b[:3] > a[:3]:
        gap = scope_answer_problem(root, mod, v, new)
        if gap:
            return {"ok": False, "why": gap, "owed": "his scope answer", "who": "Conductor"}
    gated = {"scope_answer": str(v.get("scope_answer")).strip()} if a is not None and b[:3] > a[:3] else {}
    t = now_ts()
    stage = "preflight" if str(v.get("state", "")).startswith("locked") else "designer"
    keep = "version/stage_record_%s.json" % re.sub(r"[^0-9A-Za-z.-]", "_", str(old))
    nrec = {"schema": 1, "mod": mod, "version": new, "stage": stage, "stage_label": label(stage), "since": iso(t),
            "since_from": "next-version by %s" % by, "at_door": False,
            "seeded": {"at": iso(t), "by": "maturation.py next-version", "from_version": old, "previous": keep},
            "cycles": {"visit": 0, "total": 0}, "pre_human_arrivals": 0, "spend": [],
            "moves": [{"from": "%s at %s" % (old, rec.get("stage")), "to": stage, "at": iso(t), "by": by, "why": why,
                       "version_from": old, "version_to": new}]}
    if confirmed or gated:
        # the scope answer that gated the opening rides on the move: his recorded act, not a hand's (maturation_hands)
        nrec["moves"][0]["confirmed"] = dict(confirmed or {}, **gated)
    # the old version's numbered evidence is set aside first: the new counters start at 0, and a cycle_2 or visit_1
    # left in place reads as the new version's (design/specs/2026-11-19-maturation-record/boundary.md)
    aside = "%s/%s" % (PREVIOUS_DIR, re.sub(r"[^0-9A-Za-z.-]", "_", str(old)))
    moves = [(p, aside + "/" + p[len("version/"):]) for p in numbered_evidence(root, mod)]
    taken = [b for _, b in moves if not _absent(os.path.join(mod_dir(root, mod), b))]
    if taken:
        return {"ok": False, "why": "the previous version's evidence cannot be set aside: %s already exist(s)"
                % ", ".join(rel(mod, b) for b in taken)}
    unheld = not_on_disk(root, [rel(mod, a) for a, _ in moves])
    if unheld:
        return {"ok": False, "why": "%d tracked file(s) of the previous version's evidence are not on disk (a slim clone "
                "skips media), so setting the folders aside would leave them at the old paths: %s. Repair: python3 "
                "src/RimMandrake/Utils/scratch_clone.py shape %s --full, then run next-version again; nothing moved"
                % (len(unheld), ", ".join(unheld[:5]) + (" ..." if len(unheld) > 5 else ""), root),
                "owed": "a full checkout", "who": "the caller"}
    jtext = read_text(root, mod, "journal.md")
    if jtext is not None:
        when = pac_heading(t)
        jtext, was = replace_bullet(jtext, "Stage now", "- **Stage now:** %s, since %s (`%s`)." % (LINE[stage], when,
                                                                                                    RECORD))
        jtext = jtext.rstrip("\n") + "\n\n" + "\n".join([
            "### %s, version change: %s to %s (by %s)" % (when, old, new, by), "", "- Why: %s" % why,
            "- The %s record (at %s) is kept as `%s`." % (old, label(rec.get("stage")), keep)] + (
            ["- Its numbered evidence (%d cycle, visit and arrival paths) is set aside in `%s`: %s." % (
                len(moves), aside, ", ".join("`%s`" % a for a, _b in moves))] if moves else []) + [
            "- Was, \"Stage now\": %s" % (was or "none"), "- Record: `%s`." % RECORD]) + "\n"
    done = []
    try:
        for a, b in moves:
            os.makedirs(os.path.dirname(os.path.join(mod_dir(root, mod), b)), exist_ok=True)
            os.rename(os.path.join(mod_dir(root, mod), a), os.path.join(mod_dir(root, mod), b))
            done.append((a, b))
        commit_move(root, mod, nrec, jtext, extra={keep: dump(rec)},
                    expect=(rec.get("stage"), rec.get("version"), len(rec.get("moves") or [])))
    except Exception as e:
        left = []
        for a, b in reversed(done):
            try:
                os.rename(os.path.join(mod_dir(root, mod), b), os.path.join(mod_dir(root, mod), a))
            except OSError as be:
                left.append("%s (%s)" % (rel(mod, b), be))
        if left:
            raise OSError("next-version failed (%s) and %d set-aside path(s) could not be moved back: %s"
                          % (e, len(left), "; ".join(left))) from e
        if isinstance(e, MovedMeanwhile):
            return {"ok": False, "why": "the record moved meanwhile, so nothing changed: %s" % e}
        raise
    ledger_version_open(root, mod, new, by, why)   # after the record is committed: never rolls the move back
    return {"ok": True, "why": why, "from": old, "to": new, "stage": stage, "kept": rel(mod, keep),
            "archived": [rel(mod, a) for a, _ in moves], "aside": rel(mod, aside) if moves else None}


PREVIOUS_DIR = "version/previous"


def numbered_evidence(root, mod):
    """-> the version's numbered evidence present (paths under the mod's folder): blind cycle folders, in-game visit
    folders, the early rows file (each row names the visit it joins) and walk-brief arrival files, each numbered by a
    record counter next_version starts again at 0. The rows set aside stay rows of the mod: build_match.
    earlier_version_rows reads them, so the change relation, not the version move, decides which checks run again."""
    out = []
    for d, rx in ((BLIND_DIR, r"cycle_\d+$"), (INGAME_DIR, r"visit_\d+$|early_rows\.jsonl$"),
                  (WALK_BRIEF_DIR, r"(?:arrival_\d+\.md|walk_build_arrival_\d+\.json|walk_\d+_result\.(?:json|md))$")):
        full = os.path.join(mod_dir(root, mod), d)
        out += ["%s/%s" % (d, f) for f in sorted(os.listdir(full) if os.path.isdir(full) else []) if re.match(rx, f)]
    return out


def not_on_disk(root, paths):
    """-> the tracked files under paths that the index marks skip-worktree and the disk does not hold (a slim clone's
    media), which a folder rename would leave behind. [] when root is not a git work tree (no index, nothing to leave).
    Raises OSError when root is a work tree and git cannot list it: could not look is never 'none'."""
    if not paths:
        return []
    top = subprocess.run(["git", "-C", root, "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True,
                         timeout=1800)      # budget: class=call
    if top.returncode != 0 or top.stdout.strip() != "true":
        return []
    r = subprocess.run(["git", "-C", root, "ls-files", "-v", "-z", "--"] + list(paths), capture_output=True, text=True,
                       timeout=1800)        # budget: class=call
    if r.returncode != 0:
        raise OSError("git ls-files under %s failed (rc %s): %s" % (root, r.returncode, r.stderr.strip()))
    out = []
    for row in r.stdout.split("\0"):
        if len(row) > 2 and row[0] == "S" and not os.path.lexists(os.path.join(root, row[2:])):
            out.append(row[2:])
    return out


def CT_txt(x):
    return isinstance(x, str) and bool(x.strip())


# ---- spend -----------------------------------------------------------------------------------------------------------

def add_spend(root, mod, stage, tokens, usd=None, wall_s=None, source=None, estimate=False):
    if stage not in WORDS:
        raise ValueError("no stage %r; stages are %s" % (stage, ", ".join(WORDS)))
    lk = _mod_lock(root, mod)     # read, change and write under the lock: a move landing in between is never erased
    try:
        rec = load(root, mod)
        if rec is None:
            raise ValueError("%s has no stage record; run seed first" % mod)
        rec.setdefault("spend", []).append({
            "stage": stage, "stages": [stage], "tokens": tokens if isinstance(tokens, int) else UNM,
            "token_unit": TOKEN_UNIT,
            "usd": usd if isinstance(usd, (int, float)) else UNM, "wall_s": wall_s if isinstance(wall_s, (int, float))
            else UNM, "source": source or UNM, "kind": "estimate" if estimate else "measured", "at": iso(now_ts())})
        write_text(root, mod, RECORD, dump(rec))
    finally:
        lk.close()
    return rec


RUN_SPEND = "version/run_spend.jsonl"


def _unit_of(row):
    u = row.get("unit")
    if u:
        return str(u)
    m = re.match(r"detached run (\S+)", str(row.get("source") or ""))
    return m.group(1) if m else None


def read_run_spend(root, mod):
    """-> the spend rows the Dispatch step wrote for ended runs (RUN_SPEND, one JSON object a line; a bad line skipped)."""
    out = []
    for line in (read_text(root, mod, RUN_SPEND) or "").splitlines():
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if isinstance(x, dict):
            out.append(x)
    return out


def spend_rows(root, mod, rec):
    """-> the record's spend entries plus the Dispatch step's run rows for units the record does not already hold."""
    rows = list((rec or {}).get("spend") or [])
    have = {_unit_of(x) for x in rows} - {None}
    for x in read_run_spend(root, mod):
        u = _unit_of(x)
        if u and u not in have:
            have.add(u)
            rows.append(x)
    return rows


def version_spend_rows(root, mod, rec):
    """-> spend_rows scoped to this version: the record's own entries, plus the Dispatch run rows that ended on or
    after the record's seeded.at. RUN_SPEND outlives next-version and its rows name no version, so an earlier
    version's runs would otherwise count as this one's (RIMMANDRAKE_SCOPE_RUN_SPEND_TO_VERSION_OLD_RUNS_LINGER). Every
    place spend is REPORTED reads this; record_run_spend reads spend_rows whole, so an old unit is never re-added."""
    own = len((rec or {}).get("spend") or [])
    since = _instant(((rec or {}).get("seeded") or {}).get("at"))
    rows = spend_rows(root, mod, rec)
    # compared as instants: iso() writes Pacific time with its offset, so strings misorder the fall-back hour
    return rows[:own] + [x for x in rows[own:] if since is None or (_instant(x.get("at")) or -1e18) >= since]


def _instant(s):
    """An ISO time (any offset, or Z) -> epoch seconds, or None when absent or unreadable."""
    try:
        t = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return (t if t.tzinfo else t.replace(tzinfo=PAC)).timestamp()


def record_run_spend(root, mod, runs, stage_of):
    """RIMMANDRAKE_RESERVE_CAP_BEFORE_LAUNCH: write one spend row per ENDED run on this mod that neither the record nor
    RUN_SPEND holds yet (the blind and in-game stages had none: one blind reconcile measured 3,013,781 tokens and was
    never recorded). runs: maturation_now run views; stage_of(run) -> its stage words, [] to skip. RUN_SPEND has one
    writer (the Dispatch step), so landing it never overwrites a steward's record. -> the rows written."""
    rec = load(root, mod)
    if rec is None:
        return []
    have = {_unit_of(x) for x in spend_rows(root, mod, rec)} - {None}
    new = []
    for r in runs or []:
        u = r.get("unit")
        if not u or u in have or r.get("live") or not isinstance(r.get("end"), (int, float)):
            continue
        stages = stage_of(r)
        if not stages:
            continue
        have.add(u)
        new.append(dict(_spend_row(r, stages), at=iso(r["end"])))
    if new:
        text = read_text(root, mod, RUN_SPEND) or ""
        if text and not text.endswith("\n"):
            text += "\n"
        write_text(root, mod, RUN_SPEND, text + "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in new))
    return new


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def spend_by_stage(rec):
    """-> {stage: {tokens, tokens_other, unit, usd, wall_s, entries, estimates, unmeasured}}. A run that worked in
    several stages is counted once, under the joined key ("designer+preflight"), never split by a guess. tokens, usd and
    wall_s are each UNMEASURED when no entry of that stage measured it, never 0. tokens sums weighted_v2 rows only;
    tokens_other sums every other unit apart, by unit (row_unit), never converted or mixed in
    (design/specs/2026-11-19-maturation-record/boundary.md)."""
    out, known = {}, {}
    for s in rec.get("spend") or []:
        key = "+".join(s.get("stages") or [s.get("stage")])
        t = out.setdefault(key, {"tokens": 0, "tokens_other": {}, "unit": TOKEN_UNIT, "usd": 0.0, "wall_s": 0,
                                 "entries": 0, "estimates": 0, "unmeasured": 0})
        kn = known.setdefault(key, set())
        t["entries"] += 1
        if s.get("kind") == "estimate":
            t["estimates"] += 1
        for k in ("tokens", "usd", "wall_s"):
            if not _num(s.get(k)):
                t["unmeasured"] += 1
            elif k == "tokens" and row_unit(s) != TOKEN_UNIT:
                u = row_unit(s)
                t["tokens_other"][u] = t["tokens_other"].get(u, 0) + s[k]
            else:
                t[k] += s[k]
                kn.add(k)
    for key, t in out.items():
        for k in ("tokens", "usd", "wall_s"):
            if k not in known[key]:
                t[k] = UNM
    return out


# ---- tuning tripwire T1: a builder diff that changes only numbers -----------------------------------------------------
#
# RIMMANDRAKE_FLAG_NUMBER_ONLY_DIFFS_IN_MATURATION_NEXT (the owner, 2026-11-16; Slack had 21 of 37 edits that changed only
# numbers). `next`, which every builder runs on itself before it stops (SELF_CHECK_RULE), prints a note; it never refuses.
# Page: design/specs/2026-11-19-maturation-tripwires/boundary.md.

NUM_RX = re.compile(r"(?<![A-Za-z_])[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?[fFdDmM]?(?![A-Za-z_])")
NAME_RX = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*(?:=|:)(?!=)")
TAG_RX = re.compile(r"<([A-Za-z_][A-Za-z0-9_.]*)[^>]*>")
TRIPWIRE_NOTE = ("this diff changes only numbers in %d constants; this item has had %d such diffs on the same check. Map "
                 "where each bar holds before the next one.")


def _const_name(line, lineno):
    m = NAME_RX.search(line)
    if m:
        return m.group(1)
    m = TAG_RX.search(line)
    return m.group(1) if m else "line %d" % lineno


def number_only_constants(diff):
    """A unified diff -> the sorted "file:NAME" keys it changes when every changed line differs from its pair only in
    numeric literals; None when any change is more (a line added or removed alone, a word changed); [] when it changes
    nothing. NAME: the identifier before = or :, else the XML tag, else the line number."""
    keys, path, minus, plus, newline = set(), None, [], [], 0

    def flush():
        if len(minus) != len(plus):
            return False
        for (_, a), (n, b) in zip(minus, plus):
            if a == b or NUM_RX.sub("#", a) != NUM_RX.sub("#", b):
                return False
            keys.add("%s:%s" % (path, _const_name(b, n)))
        minus.clear()
        plus.clear()
        return True
    for ln in str(diff or "").splitlines():
        if ln.startswith("+++ "):
            path = ln[4:].strip()
            path = path[2:] if path.startswith("b/") else path
            continue
        if ln.startswith("--- ") or ln.startswith("diff ") or ln.startswith("index "):
            continue
        if ln.startswith("@@"):
            if not flush():
                return None
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", ln)
            newline = int(m.group(1)) if m else 0
            continue
        if ln.startswith("-"):
            minus.append((newline, ln[1:]))
        elif ln.startswith("+"):
            plus.append((newline, ln[1:]))
            newline += 1
        else:
            if not flush():
                return None
            newline += 1
    return sorted(keys) if flush() else None


def tripwire_history(item):
    import doorbell
    return os.path.join(doorbell.state_dir(), "maturation", "number_diffs", "%s.jsonl" % re.sub(r"[^\w.-]", "_", item))


def tripwire(diff, item, hist):
    """-> None for a diff that is not number-only (nothing recorded), else {"constants", "count", "note"}: count is the
    number-only diffs this item has had on any of the same constants, this one included, each diff once (by its
    hash) however often `next` reads it. hist: the item's history file (tripwire_history)."""
    import hashlib
    keys = number_only_constants(diff)
    if not keys:
        return None
    h = hashlib.sha256(str(diff).encode("utf-8")).hexdigest()[:16]
    rows = []
    try:
        with open(hist, encoding="utf-8") as f:
            for ln in f:
                try:
                    rows.append(json.loads(ln))
                except ValueError:
                    continue
    except FileNotFoundError:
        pass
    if not any(r.get("hash") == h for r in rows):
        rows.append({"hash": h, "constants": keys, "at": iso(now_ts())})
        os.makedirs(os.path.dirname(hist), exist_ok=True)
        with open(hist, "a", encoding="utf-8") as f:
            f.write(json.dumps(rows[-1]) + "\n")
    n = sum(1 for r in rows if set(r.get("constants") or []) & set(keys))
    return {"constants": keys, "count": n, "note": TRIPWIRE_NOTE % (len(keys), n)}


def run_diff(root, mod):
    """-> (the diff of MOD's files since this detached run began, item) or (None, cause): read from RM_DETACHED_UNIT's
    record (its launch time and item) against the last origin/main commit before it. (None, None) outside a run."""
    unit = os.environ.get("RM_DETACHED_UNIT")
    if not unit:
        return None, None
    try:
        import detached_helper as DH
        rec = DH.read_record(unit)
    except Exception as e:  # noqa: BLE001
        return None, "the run record of %s could not be read: %s" % (unit, e)
    if not isinstance(rec, dict):
        return None, "no readable run record for %s" % unit
    at, item = rec.get("at"), rec.get("item")
    if not isinstance(at, (int, float)) or not item:
        return None, "the run record of %s names no launch time or item" % unit
    import rerun_relation as RR      # a mod built inside other mods' folders: its own code there (code_home.json)
    paths = list(RR.mod_scopes(mod, root)) + ["design/concepts/%s" % mod]
    try:
        base = subprocess.run(["git", "-C", root, "rev-list", "-1", "--before=@%d" % int(at), "origin/main"],
                              capture_output=True, text=True, timeout=60).stdout.strip()
        if not base:
            return None, "no origin/main commit before the run began"
        # errors="replace": a diffed evidence log may hold Windows bytes (a cp1252 dash), which must not kill the reader
        r = subprocess.run(["git", "-C", root, "diff", base, "--"] + paths, capture_output=True, text=True, encoding="utf-8",
                           # budget: class=call
                           errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "git could not run: %s" % e
    if r.returncode:
        return None, "git diff failed: %s" % (r.stderr.strip()[:200] or r.returncode)  # cut-ok: terminal display
    return r.stdout, item


# ---- next ------------------------------------------------------------------------------------------------------------

def next_step(root, mod, now=None, src=None):
    """-> what MOD does next and whether it may run now: mod_next.next_for, the one home
    (design/specs/2026-11-22-mod-next/boundary.md). gate_step below is its stage-record part."""
    import mod_next     # imported late: it imports us
    return mod_next.next_for(root, mod, now=now, src=src)


def gate_step(root, mod, _reread=False):
    """-> the stage record's next step alone (its exit tests): no hold, switch, pause or tick reading. Read through
    next_step (mod_next.next_for) for what may run."""
    rec = load(root, mod)
    if rec is None:
        return {"mod": mod, "stage": UNM, "next": "NEXT (automatic: the Dispatch tick seeds a Designer concept's record): maturation.py seed %s" % mod, "refusals": []}
    cur = rec["stage"]
    if cur == "passed":
        return {"mod": mod, "stage": cur, "refusals": [], "hand_steps": [],
                "next": "NEXT (OWNER, through the Conductor): he reviews the scope of the next version on the Designer's "
                        "page version/next_version/scope_proposal_<version>.md before it opens (owner 2026-11-26); "
                        "nothing here opens one"}
    if cur == "his_walk":
        return {"mod": mod, "version": rec.get("version"), "stage": cur, "stage_label": label(cur),
                "since": rec.get("since"), "to": "passed", "passed": [], "refusals": [], "hand_steps": ["owner_said"],
                "cycles": rec.get("cycles"), "spend": spend_by_stage({"spend": version_spend_rows(root, mod, rec)}),
                "launch": "none at his walk",
                "next": "NEXT (OWNER): after his pass, run maturation.py owner-pass %s --owner-event OWNER:<tsn>" % mod}
    to = WORDS[WORDS.index(cur) + 1]
    res = evaluate(root, mod, to, by="next", why="what is the next step")
    prog = [r for r in res["verdict"]["refusals"] if r["clause"] not in res["hand_steps"]]
    hand = [r for r in res["verdict"]["refusals"] if r["clause"] in res["hand_steps"]]
    blind = blind_facts(root, mod) if cur == "blind_challenge" else None
    ing = ingame_facts(root, mod) if cur == "in_game" else None
    moved = [f["stage"] for f in (blind, ing) if f is not None and f.get("stage") != cur]
    if moved:   # a move landed between the two loads (design/specs/2026-11-21-next-step-stage-moved/boundary.md)
        if not _reread:
            return gate_step(root, mod, _reread=True)
        return {"mod": mod, "stage": UNM, "refusals": [], "hand_steps": [],
                "next": "NEXT (read again): the stage record moved during the read twice (%s, then %s); "
                        "maturation.py next %s reads it again" % (cur, moved[0], mod)}
    if ing and ing.get("owed") == "blocked":
        nxt = "NEXT (PAUSED, OPS_MATURATION_MOD_PAUSED): in-game acceptance is blocked: %s" % "; ".join(ing["blocked"])
    elif ing and ing.get("owed") == "run":
        import maturation_dispatch as MD
        nxt = ("NEXT (automatic: the Dispatch tick launches it when the game is free, queued fairly): in-game visit %d (maturation.py launch %s --budget-usd <cap> --item "
               "RIMMANDRAKE_DRIVE_%s_IN_GAME_ACCEPTANCE_VISIT_%s, filed first; or the Dispatch step); its record goes "
               "in %s" % (ing["visit"], mod, mod.upper(), MD.nword(ing["visit"]), ing["exit"]["record"]))
    elif ing and ing.get("owed") == "fix":
        import maturation_autonomy as MA
        item = MA.item_name({"mod": mod, "stage": "in_game", "visit": ing["visit"], "steward_kind": "batch_fix"}, set())
        nxt = ("NEXT (automatic: the Dispatch tick launches ONE batch-fix run, item %s): "
               "visit %d's counted pass waits: %s; the run fixes them all, test first, closes each ticket "
               "with its sha and resolves his early look; the visit then runs only the scenes the fix touched "
               "(build_match check %s)" % (item, ing["visit"], ing.get("batch_fix"), mod))
    elif ing and ing.get("owed") == "no exit block" and (ing.get("exit") or {}).get("no_summary") is True:
        nxt = ("NEXT (automatic: the Dispatch tick launches its driver when the game is free, unless its own launch for "
               "this visit already ran, then PAUSED): visit %d's folder %s holds other writers' files and no SUMMARY.md, "
               "so no driver has run it" % (ing["visit"], ing["exit"]["record"]))
    elif ing and ing.get("owed") == "no exit block":
        nxt = ("NEXT (wait on its live run, else PAUSED): visit %d is recorded without an exit block: its run writes one, "
               "or (nothing live) the mod is PAUSED until someone reads %s/SUMMARY.md" % (ing["visit"], ing["exit"]["record"]))
    elif ing and ing.get("owed") == "exit met":
        nxt = ("NEXT (automatic): visit %d: exit met (%s); the program completes the card and moves it "
               "to the walk brief (advance --to pre_human)" % (ing["visit"], ing["exit"]["why"][0]))
    elif ing:
        nxt = ("NEXT (automatic: one steward run, then one fixer for all its items): visit %d: exit not met (%s); the steward reads "
               "%s/SUMMARY.md, files a named item for each mod-wrong line (and each wrong check a bar needs that the driver "
               "could not repair) and sends the mod down its road back only for those or an undecided bar (maturation.py "
               "advance %s --to offline_build or --to blind_challenge, or --to in_game for a check only to re-run, as "
               "one made on another build than his walk's); the next visit launches when they close" % (
                   ing["visit"], reasons_said(ing["exit"]["why"]), ing["exit"]["record"], mod))
    elif blind and blind.get("owed") == "blocked":
        nxt = "NEXT (PAUSED, OPS_MATURATION_MOD_PAUSED): the blind challenge is blocked: %s" % "; ".join(blind["blocked"])
    elif blind and blind.get("owed") == "cycle":
        nxt = ("NEXT (automatic: the Dispatch tick launches it): blind cycle %d (maturation.py launch %s --budget-usd <cap> --item <ID>, or the Dispatch "
               "step); its record goes in %s" % (blind["cycle"], mod, blind["exit"]["record"]))
    elif blind and blind.get("owed") == "resume":
        nxt = "NEXT (automatic: the Dispatch tick resumes it): %s" % void_resume_text(blind)
    elif blind and blind.get("owed") == "no exit block":
        nxt = ("NEXT (wait on its live run, else PAUSED): cycle %d is recorded without an exit block: its run writes one, "
               "or (nothing live) the mod is PAUSED until someone reads %s/SUMMARY.md" % (blind["cycle"], blind["exit"]["record"]))
    elif blind and blind.get("owed") == "exit met":
        nxt = ("NEXT (automatic): cycle %d: exit met (%s); the program completes the card and moves it "
               "to in-game acceptance (advance --to in_game)" % (blind["cycle"], blind["exit"]["why"][0]))
    elif blind:
        import pipeline_control as PC       # the same count and limit the advance reads (`pipe show <Mod>`)
        at_limit = (PC.used(mod, "blind_cycles_total", blind.get("total") or 0)
                    >= PC.limit(mod, "blind_cycles_total", CS.setting("mod_pipeline.blind_cycles_per_version")))
        nxt = ("NEXT (%s): cycle %d: exit not met (%s); the steward reads %s/SUMMARY.md, files the failures as named "
               "items and opens the next blind cycle (maturation.py advance %s --to blind_challenge%s) or another road" % (
                   "PAUSED: the version round allowance is spent, the Conductor decides" if at_limit else
                   "automatic: one steward run", blind["cycle"], reasons_said(blind["exit"]["why"]), blind["exit"]["record"], mod,
                   " --conductor-decision \"...\": configured version round limit" if at_limit else ""))
    elif cur == "preflight":
        ready, why = read_preflight_exit(root, mod, rec.get("version"))
        nxt = "NEXT (%s): %s" % ("automatic" if ready else "preflight", why)
    elif cur == "pre_human" and not [r for r in prog if r["clause"] != "walk_brief"]:
        nxt = "NEXT (automatic): the program writes the walk brief and reads the exit to his walk"
    elif prog:
        tag = ("OWNER or the Designer's own launcher: maturation_dispatch.py status says which" if cur in (
                   "intake", "designer") else
               "automatic: the Dispatch tick launches a capped builder" if prog[0]["clause"] in BUILD_CLAUSES else
               "PAUSED, OPS_MATURATION_MOD_PAUSED: %s refuses it" % prog[0]["clause"])
        nxt = "NEXT (%s): %s; then maturation.py advance %s --to %s (%s refuses it now: %s)" % (
            tag, prog[0]["smallest_fix"]["what"], mod, to, prog[0]["clause"], prog[0]["observed"])
    elif hand:
        flag = {"steward_confirms": "--steward-confirms", "walk_bars_confirmed": "--steward-confirms",
                "owner_said": "--owner-said",
                "conductor_decision": "--conductor-decision"}
        nxt = "NEXT (%s): %s; then maturation.py advance %s --to %s --by <SEAT> --why \"...\" %s \"...\"" % (
            "OWNER, a card in the Conductor log" if hand[0]["clause"] == "owner_said" else
            "PAUSED: the version round allowance is spent, the Conductor decides" if hand[0]["clause"] ==
            "conductor_decision" else
            "automatic: one steward run", hand[0]["smallest_fix"]["what"], mod, to, flag.get(hand[0]["clause"], ""))
    else:
        nxt = ("NEXT (automatic: one steward run advances it): maturation.py advance %s --to %s --by <SEAT> --why \"...\" "
               "(every exit test passes)" % (mod, to))
    return {"mod": mod, "version": rec.get("version"), "stage": cur, "stage_label": label(cur),
            "since": rec.get("since"), "to": to, "passed": [p["clause"] for p in res["verdict"]["passed"]],
            "refusals": [{k: r[k] for k in ("clause", "observed", "would_pass", "smallest_fix")} for r in prog + hand],
            "hand_steps": res["hand_steps"], "cycles": rec.get("cycles"),
            "spend": spend_by_stage({"spend": version_spend_rows(root, mod, rec)}),
            "launch": ("maturation.py launch %s --budget-usd <cap> --item <ID> (or the Dispatch step, "
                       "maturation_dispatch.py)" % mod) if cur == "offline_build" and prog else
            ("maturation.py launch %s --budget-usd <cap> --item <ID> (blind cycle %d; or the Dispatch step, "
             "maturation_dispatch.py)" % (mod, blind["cycle"])) if blind and blind.get("owed") == "cycle" else
            ("the Dispatch step resumes blind cycle %d: %s" % (blind["cycle"], void_resume_text(blind)))
            if blind and blind.get("owed") == "resume" else
            ("none: blind cycle %d is %s" % (blind["cycle"], blind.get("owed"))) if blind else
            ("maturation.py launch %s --budget-usd <cap> --item <ID naming IN_GAME_ACCEPTANCE> (in-game visit %d, "
             "a live driver, opus; refused "
             "while the bridge is held; or the Dispatch step, maturation_dispatch.py, when ingame_enabled)" % (
                 mod, ing["visit"])) if ing and ing.get("owed") == "run" else
            ("none: in-game visit %s is %s" % (ing.get("visit"), ing.get("owed"))) if ing else "none at this stage",
            "blind": blind, "ingame": ing, "next": nxt}


# ---- slice 4: the offline-build brief and its capped launch ---------------------------------------------------------
#
# The owner, 2026-11-14 ~9 PM PST, at the keyboard: "So can we wire up Operations/Dispatch such that they do advance on
# these offline builders? ... As long as we don't have automated loops rejecting/cycling things, we can't get into too
# much trouble." So a blank "Steward's decisions" section no longer refuses an offline-build launch: the brief carries
# the standing default below, and the Conductor's decisions, when written, go in version/steward_decisions.md.

OWNER_WIRE = ("So can we wire up Operations/Dispatch such that they do advance on these offline builders? This was pretty "
              "inefficient and pointlessly it seems, if I'm reading correctly. As long as we don't have automated loops "
              "rejecting/cycling things, we can't get into too much trouble.")
# The owner's self-fixing ruling (2026-11-15, item RIMMANDRAKE_HARDEN_PIPELINE_WHERE_HANDS_CLEANED_UP): the one line every
# brief this pipeline launches carries (builder, blind judge, in-game driver here; steward and fixer in
# maturation_autonomy). Written once; the full text lives in standing_rulings.md. selftest_self_fix_rule.py.
SELF_FIX_RULE = ("- The pipeline fixes its own defects (owner, 2026-11-15): a defect you find in the pipeline itself (its "
                 "code, tools, records, tests, status page) with a clear cause and a known fix is yours: fix it in this "
                 "run, tests first, with no ticket, publish, and name the sha in "
                 "your report. " + fixer_rule.text() + " Write that evidence and what you tried on the hand-off ticket. Never "
                 "work around it by hand. A mod's unbuilt bars still go through the stages. A mod fault that your run "
                 "can fix, you fix in your run. Full text: `design/RimMandrake/standing_rulings.md` §The pipeline fixes "
                 "its own defects.")
# The owner's rulings of 2026-11-20 (RIMMANDRAKE_ENACT_WRONG_CHECK_FIXED_IN_SITTING_NOT_RETURNED and
# RIMMANDRAKE_RESUME_WRONG_CHECK_WORKER_WITH_MOD_FIX_EXTENSION): a wrong check is repaired or removed in the sitting, a
# mod fault the judge or driver can fix is fixed there with one fresh reader of the fix, and any role takes a free game.
# Carried by the blind judge, the in-game driver, the steward (router) and the road-back fixer; read_ingame_exit and
# read_exit enforce it. Full text: standing_rulings.md §Touching code has a cost. selftest_wrong_check_fixed_in_sitting.py.
# The red-seen proof had no owner (measured 2026-11-20: two fixers edited Gimme Some Slack's deciding test file, saw
# planted faults go red, and did not record it; the certificate refused 18 bars on red_seen and the mod sat about 2.5 h).
# Carried by every brief whose run may edit a deciding test: builder, certificate builder, fixer, blind judge, driver.
RED_SEEN_RULE = (
    "- **A run that edits a deciding test records its red run before it closes:** `python3 "
    "src/RimMandrake/rimflow/maturation.py red-seen <Mod> <test id> --patch <the planted fault's patch>`, for each decider "
    "in a file you changed (one edit to a shared test file invalidates every decider in it). A certificate refuses an "
    "edited decider with no recorded red run, and the mod waits until one is recorded.")
# Any role that needs the live game to finish a fix takes it when it is free (owner, 2026-11-20: "if a live game is
# available, of course a judge (or any role!) should be able to just grab it"). Carried by the briefs whose fix can need
# the game: the in-game driver, the blind judge and the live fixer (maturation_autonomy.live_rules). The pipeline-defect
# fixer may take a free game for a live check of its fix (the Conductor's ruling, 2026-11-25).
# A visit's checks may run on more games than the driver's (design/specs/2026-11-28-visit-share-free-game/boundary.md):
# the test lane's rows, and a share run the Dispatch step launches on a free game beside the driver (maturation_dispatch
# decide_share). 2026-11-28: the ArchBig driver of FlowWorks visit 14 ran again the 20 checks Steve1 had already PASSED in
# that visit (rows 6:35-6:55 PM PST), because to_run subtracts rows of earlier visits only.
SHARE_SKIP_RULE = (
    "- **Another game may run part of this visit.** The test lane, and a share run that the Dispatch step starts on a "
    "free game beside you, append rows to this visit's `rows.jsonl`. Before each check, read `rows.jsonl` again: skip a "
    "check that already has a PASS or FAIL row of this visit from another game or run, unless a change you made in the "
    "sitting touches it (`rerun_relation.py --mod <Mod>` names those). Read `rows.jsonl` once more before you write the exit "
    "block, so the block counts every row recorded by then; the exit reading reads the rows themselves.")


def share_lines(mod, n, checks, game, beside):
    """-> the opening section of a share run's brief (launch_mod share=): the checks it runs, and what it never writes."""
    utils = os.path.join(os.path.dirname(HERE), "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import game_names as GN
    vdir = "design/concepts/%s/%s/visit_%s" % (mod, INGAME_DIR, n)
    return ["## You are a SHARE run of in-game visit %s: read this first; it overrides the brief below" % n, "",
            "The visit's own driver (%s) runs this visit on another game. You run a share of its checks on %s, so that a "
            "free game is not idle (design/specs/2026-11-28-visit-share-free-game/boundary.md). The brief below is the "
            "visit's brief; follow it for how to take the game, deploy, load the tier and run and class a check, with "
            "these limits:" % (", ".join(beside) or "-", GN.show(game)), "",
            "- Run ONLY these %d checks, in this order: %s." % (len(checks), ", ".join("`%s`" % c for c in checks)),
            "- Before each, read `%s/rows.jsonl`: skip a check that already has a PASS or FAIL row of this visit (the "
            "driver or the lane reached it first)." % vdir,
            "- Append one row per run to `%s/rows.jsonl` (the row form below; `game` names %s) with `python3 "
            "src/RimMandrake/rimflow/maturation.py visit-row %s --visit %s --row <a file holding the row's JSON>`, which "
            "stamps the row with the time it was written; commit it by explicit path and land it with `./publish` after "
            "each check, so the driver sees it." % (vdir, GN.show(game), mod, n),
            "- Never write `SUMMARY.md`, the exit block, the savegame for his walk, `strange.jsonl` or any other file of "
            "the visit folder; never run `maturation.py advance`. The visit's driver writes those.",
            "- A mod fault you find: file it as the brief says, with its evidence; fix it only when the fix touches no "
            "check the driver runs.",
            "- When your checks are done, release %s (the bridge and the game lock) at once, write a note on your item "
            "naming each check and its row, and end." % GN.show(game), ""]


FREE_GAME_RULE = (
    "- **A fix that needs the live game takes it when it is free** (owner, 2026-11-20): there are several games, each "
    "with its own bridge holder: ArchBig (Steam's install on Archmagi), ArchSmall (its own install on "
    "Archmagi), and Steve1 and Steve2 on Guardian. Take any game whose bridge is free, ours, or stale by the "
    "45-minute rule, with `python3 "
    "src/RimMandrake/rimflow/cli.py bridge take --idle-ok --for \"<what>\" --seat BENCH` and `./game --idle-ok --why "
    "\"<what>\" up`; for ArchSmall run `eval \"$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)\"` first (a bare `RM_GAME_INSTANCE=b` does not reach a `python.exe` tool, which then drives ArchBig; deploy with `--instance ArchSmall`) and start it if "
    "it is down (`python3 src/RimMandrake/Utils/game_instance.py launch ArchSmall --wait`). If ArchBig is busy or held, use "
    "ArchSmall; no check needs one game rather than another. Release it the moment the "
    "work stops (`python3 src/RimMandrake/rimflow/cli.py bridge release --seat BENCH`). His OWNER hold, the `./bridge` "
    "override, and never fullscreen or focus a game still bind. A mod does not wait a stage for a game "
    "that sits unused, and no line says \"waiting for the live game\": name the game and why no other game can take "
    "the work.")


# The one command that reads and deploys every repo mod of a mod's small list, with the game down for a DLL
# (design/specs/2026-11-29-deploy-small-list-mods/boundary.md, the-brief-deploys-the-list): FlowWorks visit 14 reran
# sc_canal_fire at 12:13 AM PST 2026-11-29 on an ArchBig whose Pyrelands DLL was older than main.
LIST_DEPLOY = ("`python3 src/RimMandrake/rimflow/maturation.py game-repair %(mod)s --game <ArchBig|ArchSmall> --kind "
               "visit --purpose \"<what for>\"` (it deploys each repo mod of the small list that differs from the repo, "
               "Baroque Biomes included, stops the game for a DLL and starts it again; its last line is the verdict: "
               "`\"state\": \"ok\"`, or the file left unwritten and why, and then you do not run the check)")

# Owner, about 9:05 AM PST 2026-12-03 (item RIMMANDRAKE_ENACT_BUILD_FINISHES_THEN_OFFLINE_THEN_DENSE_LIVE_PLAN_BEFORE_ANY_
# LIVE_TEST; design/specs/2026-12-03-live-plan-before-live-card/): "The build should completely finish. Then the offline
# tests should completely finish. Then live testing." His ruling of 2026-11-24 ("that builder should have deployed it
# and tested it right away") now binds the pass: when the plan is landed and a game is free, the pass runs at once.
# In the Stage 3 builder's brief; %(mod)s is the mod.
LIVE_IN_RUN_RULE = (
    "- **Live tests come last: build, then offline tests, then a landed live plan, then one live pass** (owner, "
    "2026-12-03: \"These two processes shouldn't even be coupled. The build should completely finish. Then the offline "
    "tests should completely finish. Then live testing.\"). Never run a live test beside a change. Never fix the mod and "
    "run live again inside one pass. In order: (1) the build of every bar is complete; (2) every offline test is green; "
    "(3) the live plan is landed: `design/concepts/%(mod)s/version/live_plan.md` (its frame: `python3 "
    "src/RimMandrake/rimflow/live_plan.py draft %(mod)s`), the smallest set of dense, overlapping scenarios that decides "
    "every locked bar, never one scenario for each bar, each scenario with its PASS and FAIL readings written before the "
    "run, and `python3 src/RimMandrake/rimflow/live_plan.py check %(mod)s` reads OK; (4) the live pass, only when `python3 "
    "src/RimMandrake/rimflow/report_cards.py live-gate %(mod)s` reads OPEN (the Offline build and Blind challenge cards "
    "complete and the plan landed; `maturation.py live-row` refuses a row before that).\n"
    "- **The pass.** Read `python3 src/RimMandrake/rimflow/game_lock.py query all` (ArchBig, ArchSmall) and the Guardian "
    "test lane (Steve1, Steve2: `infrastructure/stevedesktop/RUNBOOK.md`). When any game is free, take it at once (the "
    "free game rule below), deploy every repo mod of its small list once (`python3 src/RimMandrake/Utils/small_list.py "
    "show %(mod)s` prints the tier and its mods; " + LIST_DEPLOY % {"mod": "%(mod)s"} + "), and run every scenario of "
    "the plan once, each with its exact command. Class each non-pass (the mod is wrong, the check is wrong, or the scene "
    "is wrong) and record it; the mod does not change inside the pass. After the pass, make all the repairs offline as "
    "one batch, test first; the next pass runs only the scenarios whose inputs the repairs touch.\n"
    "- Record each live run, a pass or not, as the row a Stage 6 driver writes in `rows.jsonl`: `python3 "
    "src/RimMandrake/rimflow/maturation.py live-row %(mod)s --item <your item> --row <a file holding the row's JSON> "
    "--identity \"$(python3 src/RimMandrake/rimflow/build_match.py identity --mod %(mod)s --tier <the tier you "
    "loaded>)\"`, and land `design/concepts/%(mod)s/version/in_game/early_rows.jsonl` with your work. Stage 6 reads it "
    "as a row of its next visit, through the same outcome classes, build match and change relation, and does not run "
    "that check again while nothing it reads or exercises changes. Release the game the moment you stop.\n"
    "- Record an in-game check UNRUN with its exact command (`maturation.py unrun`, which stamps who held each game) "
    "only when no game could take the pass, and name in your last note which run held each game. A busy game never "
    "blocks your exit: Stage 3 accepts UNRUN.\n"
    "- His OWNER hold and `./pipe off game:<name>` bind; never put a game in fullscreen or in focus; stage no raid while "
    "the raid pause is on (`python3 src/RimMandrake/rimflow/raid_pause.py show`). A flyer's flight is fast and hard to "
    "capture: stills show its airborne state, track and speed, not animation smoothness.")

# In every offline-closing fixer's brief (maturation_autonomy OFFLINE_CLOSE): a fix is one repair of the batch after a
# live pass; it runs no live test; the next pass runs the scenarios that the repairs touch (owner, 2026-12-03).
# NO_LIVE_MARK opens it: left_open_continue reads a brief that holds it as one that may not run the live work it left
# (live_work_only; design/specs/2026-11-19-run-end-continue/boundary.md).
NO_LIVE_MARK = "**Run no live test in this run**"
FIXER_LIVE_RULE = (
    "- " + NO_LIVE_MARK + " (owner, 2026-12-03: \"These two processes shouldn't even be coupled.\"). Your fix "
    "is one repair of the offline batch after a live pass. The next live pass runs only the scenarios of the live plan "
    "(`design/concepts/%(mod)s/version/live_plan.md`) whose inputs the repairs touch, after the build and the offline "
    "tests are complete (`python3 src/RimMandrake/rimflow/report_cards.py live-gate %(mod)s`). If your fix adds or "
    "changes an in-game check, put it in the scenario of the plan that stages its place.\n"
    "- Record the in-game check that your change touches UNRUN with its exact command (`maturation.py unrun`, which "
    "stamps who held each game), so that the next pass owes it.\n"
    "- His OWNER hold and `./pipe off game:<name>` bind; never put a game in fullscreen or in focus; stage no raid while "
    "the raid pause is on (`python3 src/RimMandrake/rimflow/raid_pause.py show`). A flyer's flight is fast and hard to "
    "capture: stills show its airborne state, track and speed, not animation smoothness.")


def _gn(game):
    """-> the name people read for game letter `game` on this machine: ArchBig, ArchSmall (game_names.py, the one map)."""
    import game_names
    return game_names.show(game)


WRONG_CHECK_RULE = "\n".join([
    "**Class each failed or UNMEASURED line first** (owner, 2026-11-20; `design/RimMandrake/standing_rulings.md` "
    "§Touching code has a cost): mod wrong (`class` MOD: the mod's code, defs or settings), check wrong (`class` HARNESS: "
    "the script, the instrument, the criterion) or scene wrong (`class` SITE: the staged scene). Then:",
    "- Test 1, the worth of the touch: a wrong check or scene is worth repair only if a bar would go undecided without "
    "it. \"A failure happened\" does not make it worth the touch by itself: the failure was the check's. A check that no "
    "bar needs is not kept: remove it from the test table (and delete it when nothing else names it), with one line on "
    "the polish list that starts `record:` as the record of the removal. No ticket. A needless check left in place meets the next judge again.",
    "- Test 2, if you see it, do it: the agent that classes a check or scene wrong repairs it in the same sitting and runs "
    "it again. \"My verdict must stay independent\" and a long task do not excuse a wrong check or scene: its repair "
    "does not touch the mod.",
    "- A decider that ran on a held site is a wrong scene (`class` SITE): its row's `held` list switches off or locks the "
    "mechanic that its bar claims (a \"no ordinary rain\" bar run with the weather locked to Clear). Repair the scene so "
    "the mechanic runs in ordinary conditions, and run it again. If the repaired scene still fails for no reason you can "
    "name, the item goes to a Test Pilot sitting (`rimflow pilot`), not to a rescue (Conductor ruling 2026-11-25, item "
    "RIMMANDRAKE_COMPARE_TEST_PILOT_WITH_FABLE_RESCUER_ONE_MAY_HOLD_BOTH: this replaces the rescue proposer's C5).",
    "- The guard: a repaired check counts only after it is seen to FAIL on a planted fault (or on a state known bad) and "
    "PASS on the real build, in that sitting, with both readings recorded beside the row. A needed check whose repair "
    "cannot be shown both ways stays not counted (UNMEASURED), never PASS, and keeps an owner: this run, or a filed item "
    "with the evidence. To plant, use what exists: a planted case of the blind challenge (`lane2/planted_faults.json`, "
    "`plant_faults.py`), the check's own `--old` or mutant switch, or a save or state known bad. Build no new framework.",
    "- A repair never weakens what the check observes, and never touches the mod.",
    "- **Mod wrong, and you can fix it: fix it in the sitting.** Write a before/after test (red on the parent, green on "
    "the fix), fix the mod, and show the check passing on the fixed build. Then one fresh reader, a run that did not "
    "make the fix, reads only that fix, once (owner, 2026-11-20). Only a mod fault you could not fix in the sitting goes "
    "down the road back, with the evidence why (no tools; the cause still unknown after a sincere attempt, with each "
    "thing tried; another run holds the files; it needs one "
    "of his acts or a north-star bar).",
    RED_SEEN_RULE,
    "- A wrong check or scene never sends the mod back a stage. Only a mod wrong line not fixed in the sitting, or a bar "
    "left undecided, does."])
# What a run finds, it fixes in the sitting (owner, 2026-11-25: "I want Option (3) absolutely."; item
# RIMMANDRAKE_REFUSE_OWN_MOD_HANDOFF_DRIVER_RENAMED_NOTHING: Explosive Knockback's visit-1 driver left a known fix of its
# own mod, the rename of 12 defNames, to a ticket filed as other-mod). Carried by the in-game driver's brief and the
# steward's brief (maturation_autonomy.steward_brief); selftest_wrong_check_fixed_in_sitting.py reads both as rendered.
FIX_IN_SITTING_RULE = "\n".join([
    "**What you find, you fix in this sitting: three duties** (owner, 2026-11-25: \"I want Option (3) absolutely.\"; "
    "root CLAUDE.md §Touching code has a cost, \"Fix a fault in the sitting\").",
    "- **The pass comes first** (owner, 2026-12-03: \"These two processes shouldn't even be coupled.\"): run every "
    "scenario of this pass and record each row before any fix; the mod does not change inside the pass. Then make the "
    "fixes below as one batch, test first, redeploy once, and run again only the checks that the batch touches.",
    "- **Give the game back while you repair offline** (measured 2026-12-13: run holds sat 21.9 h idle in three days "
    "while their runs repaired with the game held; design/specs/2026-12-13-held-game-use/measurement.md). Before the "
    "offline batch, a tip check or a fresh read, run `python3 src/RimMandrake/rimflow/game_lock.py give-back <Game> "
    "--mod <Mod> --why \"<the batch>\"`: it releases the game and keeps it for this mod for 30 min. For the rerun, run "
    "`python3 src/RimMandrake/rimflow/game_lock.py take-back <Game> --mod <Mod> --for \"<the rerun>\"`. If the "
    "reservation lapsed and another run took the game, take another free game, or record the checks UNRUN. A scene "
    "staged for a judge (`judge_beside.py`) is not given back before the judge decides.",
    "- **A mod fault with a known fix is fixed in the sitting**, whatever showed it (a failed check, a log line, a config "
    "error, a strange thing): first a test that is red on the parent build and green on the fix, then the fix, then run "
    "again the checks that the fix touches (`rerun_relation.py --mod <Mod>` names them). A fault of the mod of this "
    "run is never filed as `other-mod`: the filing gate refuses it.",
    "- **A behaviour that no check sees gets its check in the sitting.** Write the check, show that it FAILS on a planted "
    "fault (or on a state known bad) and PASSES on the real build, with both readings beside its row, and add it to the "
    "test table as a decider of its bar. Do not file the gap in place of the check.",
    "- **A fault goes back only after a sincere attempt at its cause**: experiments in the sitting, one change each. Its "
    "row (`unfixed`) and its item name each thing that was tried and what each showed, and it goes back with its red "
    "deciding test, or with its open hunt item when it shows only sometimes (a Kind C hunt). An undecided bar goes back "
    "the same way. A fault with a known fix that is left unfixed is a defect of the visit, not a road back."])
# The three kinds of live test and the eight outcomes of a run (owner, 2026-11-23; standing_rulings.md §Live tests have
# three kinds). Carried by the in-game driver's brief. live_kinds.py reads the kinds and the outcomes at the exit.
LIVE_KINDS_RULE = "\n".join([
    "Full text: `design/RimMandrake/standing_rulings.md` §Live tests have three kinds. How to write each row: "
    "`skills/live-debugging-proof-harness/SKILL.md` §The scene contract.",
    "- The cheapest test that decides the bar is the test, and no run stages a raid (standing_rulings.md §The cheapest test "
    "that decides the bar). A scene that turns out to stage a raid gets no row: tag its test-table entry `stages_raid` (what "
    "it stages), say in its `cheaper_why` why a cheaper test cannot decide the bar, or write that cheaper test.",
    "- A scene with no tag is kind A: one valid run decides PASS or FAIL. Never repeat an unchanged run to get a PASS.",
    "- Kind B (stochastic) and kind C (an intermittent hunt) carry their evidence on the scene. Kind B passes on one "
    "SUCCESS, with no MOD FAILURE and no UNRESOLVED run on the same claim and build. A result that is random by design "
    "passes on its written X of Y. Mark `x_of_y_mark` as `needed` (shortfall does not pass) or `guard` (shortfall is "
    "recorded and the scene's other readings decide) before the first run; only an unmarked shortfall asks the Conductor, "
    "and nobody else changes X or Y. All budgeted runs done with no SUCCESS: the verdict is INCONCLUSIVE. A hunt is never "
    "part of the exit. The tag is on the scene in the test table: `test_kind` (\"A\", \"B\", \"C\"; absent is A), "
    "`tag_evidence`, `budget` (runs, kind B), `x_of_y` ([X, Y], a result that is random by design) and `x_of_y_mark` "
    "(\"needed\" or \"guard\").",
    "- Write `outcome` on every row: SUCCESS, MOD FAILURE, RANDOM MISS, ENVIRONMENT FAULT, APPARATUS FAULT, UNRESOLVED or "
    "COULD NOT LOOK or TO HIS EYE. Only SUCCESS speaks for the mod. No other outcome needs a later pass to cancel it. One row per run. "
    "Beside it: `spoiled_by` on an ENVIRONMENT FAULT (what spoiled the run, and the record that shows it) and "
    "`forbidden` (the list of forbidden effects seen; `[]` for none). SUCCESS goes with verdict PASS. MOD FAILURE goes "
    "with FAIL and class MOD. TO HIS EYE goes with verdict TO HIS EYE and needs an independent grant (to_his_eye.py). Every other outcome goes with UNMEASURED; add class HARNESS or SITE to an APPARATUS FAULT "
    "only when the check or the scene itself is wrong.",
    "- TO HIS EYE records completion of the program's part, with the bar owed at his walk. The driver records "
    "`built_by` (the check and scene maker run identities), `program_readings` (nonempty id, verdict, evidence objects), "
    "`open_errors: []` and `cause_known: true` on the source row. Only an independent judge or the Conductor grants "
    "the outcome with `to_his_eye.py grant`; the grant supplies one yes-or-no question, measurements, leaning, "
    "runs, hours and pictures. See design/specs/2026-12-10-to-his-eye/boundary.md.",
    "- ENVIRONMENT FAULT only when the record shows that something outside the tested behaviour spoiled the opportunity. "
    "If the mod could have spoiled it: UNRESOLVED. A forbidden effect is a MOD FAILURE in any run. An UNRESOLVED run "
    "holds the scene's pass until someone classes it: that person adds to the row `classed`: `{\"outcome\", \"why\" (six "
    "words at least), \"by\"}`.",
    "- A serious fault (one sighting), or a fault seen again, opens a hunt. A hunt never opens silently: a note "
    "`HUNT OPENED:` on your item and a line in the Conductor log. One command writes both: `python3 "
    "src/RimMandrake/rimflow/hunt_open.py <your item> --what ... --why-it-matters ... --next-step ... --cost ...`.",
    "- When a run names a thing that spoiled it, try to remove that thing. Lean towards building the control.",
    "- The first live pass runs every scenario once; the Stage 6 exit counts each check's newest standing verdict from any visit and never asks for every scene in one visit, or for one scene several times in a row."])
# What the Gimme Some Slack and Pyrelands rescues taught (2026-11-16; owner: "let's make these changes to the
# builder/fixers so they act better from now on too"): green on the suite's examples was taken for green everywhere,
# builders tuned between bars that want opposite things, and a rescue ended with open cases as a footnote. Carried by
# every builder and fixer brief: the offline build (brief_text), the certificate (maturation_dispatch.cert_brief) and the
# road-back fixer (maturation_autonomy.fixer_brief). The positive steps are the owner's words, kept verbatim.
# selftest_bar_holds_rule.py. Page: D:\ClaudeWork\rimmandrake\conductor\role_prompt_upgrades_20261116.md.
HOW_A_BAR_HOLDS = "\n".join([
    "## How a bar is shown to hold (owner, 2026-11-16)",
    "",
    "Hunt parameter regimes and regions, not examples. A bar holds over every situation the game can produce for it, "
    "not over the scenes in the suite.",
    "",
    "- Before you change any code, write down that whole range of situations: what the game can vary for this bar "
    "(what the thing connects to, what surrounds it, the player's settings, seeds and time), the regimes and regions "
    "those make, and what you leave out and why. Read that whole range with the bar's own check. A sweep that shows any "
    "failure is swept again densely around those failures before you conclude anything from it.",
    "- Every check you run or write prints its worst value, its limit and how many cases it read. A pass by a hair, "
    "where one more seed or frame could flip it, is a finding to explain, not a pass to bank.",
    "- Before you change a check or the code it reads, search the tests for every check that reads the same thing, and "
    "run them all after each change. A fix that turns one green and another red is two bars in conflict, not a bug in "
    "either.",
    "- The tuning tripwire: the second time you nudge the same number, or when a check you had made pass fails again, "
    "stop tuning. Two bars want different things in the same place. Map where each bar holds across the range of "
    "situations you wrote down, and why; then resolve the two into one thing, or invent something that satisfies both. "
    "In every \"it cannot be done\" claim, tag each limit \"bar\" (the owner's) or \"our own rule\" (code, habit, an "
    "earlier builder's choice), and challenge our own rules first. Relaxing a bar is never yours: it is a question to "
    "the Conductor, with the map and a picture you have looked at.",
    "- The owner's positive steps: Get inventive. Innovate; do not just tune, and do not just diagnose: provide or "
    "repair what is broken. Provide bars where they are missing: that is not cheating, it is making it harder on "
    "yourself. Create instruments to prove your diagnoses. Think outside the box: collapse classes into one or invent new ones as needed to find a way "
    "around the problem.",
    "- Every number you add says where it comes from: a bar, or a fact you measured.",
    "- An old check that turns red when you change something is evidence about your change: find out why. Never edit "
    "it to pass.",
    "- You may not end with open cases. A case your own notes or report list as failing, unlaid, untested but testable "
    "offline, or unexplained is fixed; or proved unreachable by a check you land; or written as a question to the "
    "Conductor with its picture. Only what truly needs the live game or the owner may stay open, each with its command "
    "or its question.",
    RP.RULE,
])
# The offline model, from a mod's first build (owner, 2026-11-17 ~10:50 AM PST: "it feels like the Fable Rescuer again
# found that offline modeling is REALLY informative and useful. Sounds like something that should be instructed to the
# mod builder in general, yes, from the get-go?"). One source: the marked block in roles/builder.md (the one builder
# role), which a builder run reads in place; the offline build (brief_text) and the road-back fixer (maturation_autonomy.fixer_brief)
# carry it read from there. Item RIMMANDRAKE_TEACH_OFFLINE_MODEL_FIRST_BUILD; selftest_offline_model_rule.py.
OFFLINE_MODEL_SOURCE = os.path.join(HERE, "roles", "builder.md")


def read_offline_model(path=OFFLINE_MODEL_SOURCE):
    """-> the text between the offline-model markers in builder.md. A missing file or marker gives a pointer to
    the file instead (the selftest goes red on that; a brief is never refused for it)."""
    try:
        with open(path, encoding="utf-8") as fh:
            t = fh.read()
        a = t.index("-->", t.index("<!-- offline-model: begin")) + 3     # the begin comment spans two lines
        return t[a:t.index("<!-- offline-model: end -->", a)].strip()
    except (OSError, ValueError):
        return ("**The offline model.** Read `src/RimMandrake/rimflow/roles/builder.md` (the block "
                "\"The offline model\") before any fix or tuning.")


# The fresh judge beside the live game (owner, 2026-12-01: "That's perfectly valid so long as the new judge doesn't
# consort with the builder until after his decision."). One source: the marked block in roles/builder.md; the Stage 3
# builder (brief_text), the fixers (maturation_autonomy OFFLINE_CLOSE and live_rules), the in-game driver
# (ingame_brief_text) and the fast add (fast_add.brief_ctx) carry it read from there. Item
# RIMMANDRAKE_SEAT_FRESH_JUDGE_BESIDE_LIVE_GAME_BUILDER_REACTS_LIVE; selftest_fresh_judge_beside_game.py.


def read_fresh_judge(path=OFFLINE_MODEL_SOURCE):
    """-> the text between the fresh-judge markers in builder.md. A missing file or marker gives a pointer to the file
    instead (the selftest goes red on that; a brief is never refused for it)."""
    try:
        with open(path, encoding="utf-8") as fh:
            t = fh.read()
        a = t.index("-->", t.index("<!-- fresh-judge: begin")) + 3     # the begin comment spans three lines
        return t[a:t.index("<!-- fresh-judge: end -->", a)].strip()
    except (OSError, ValueError):
        return ("**The fresh judge beside the game.** Read `src/RimMandrake/rimflow/roles/builder.md` (the block "
                "\"The fresh judge beside the game\") before you release a game with a scene staged.")



def __getattr__(name):
    """OFFLINE_MODEL and FRESH_JUDGE, read from builder.md on first use and kept. Read at import, they tied every test
    that imports this module to every edit of builder.md at the publish door (150 tests; item
    RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED). Code in this module calls the readers."""
    readers = {"OFFLINE_MODEL": read_offline_model, "FRESH_JUDGE": read_fresh_judge}
    if name not in readers:
        raise AttributeError("module %r has no attribute %r" % (__name__, name))
    value = globals()[name] = readers[name]()
    return value
# The night of 2026-11-14 three judges' records read "not met" for format alone (a missing file, a key spelled another
# way, a placeholder command) and each cost a reconcile run (one measured 3.0M tokens). The run that wrote the record
# reads it with the pipeline's own reader before it stops. In the blind judge's and the in-game driver's briefs.
SELF_CHECK_RULE = ("**Before you stop, read your own record the way the pipeline will:** run `python3 "
                   "src/RimMandrake/rimflow/maturation.py next %s` and read every reason it gives. A reason about "
                   "FORM (a missing file, a key it cannot find, a row with no command, a placeholder, a result saved in "
                   "the wrong folder) is yours to repair now: fix the record's format, never a verdict, a row's "
                   "result or a bar, and rerun it. A reason about SUBSTANCE (a FAIL, an open Problem, an UNMEASURED "
                   "row) stays exactly as it is. Paste the reader's last lines into your report.")
STEWARD_FILE = "version/steward_decisions.md"
STANDING_DEFAULT_BUILD = ("No Conductor decisions are written for this run, so the standing default holds: build the "
                          "mod itself (code, defs, DLL) and the missing checks for the bars listed above. Do not change "
                          "a bar, its wording, the Design Version or the stage. Run the in-game checks on a free game "
                          "(`python3 src/RimMandrake/rimflow/game_lock.py query all`) once the mod loads.")
STANDING_DEFAULT = ("No Conductor decisions are written for this run, so the standing default holds: build the missing "
                    "checks for the bars listed above, offline, and nothing else. Do not change a bar, its wording, the "
                    "Design Version or the stage. A bar that cannot get a check offline gets a live check: take a free "
                    "game (`python3 src/RimMandrake/rimflow/game_lock.py query all`) and build it there, never guessed "
                    "around (CLAUDE.md §The bridge is passed through one file).")
BUILD_CLAUSES = ("every_bar_has_a_check_that_runs", "table_version", "game_side_build", "mod_built")    # a builder works these off
NON_BAR_REFUSALS = ("table_version", "game_side_build", "mod_built")     # build work in refused_ids that names no bar


def build_facts(root, mod):
    """-> what the offline-build stage owes, read through evaluate(): refused_bars (not runnable, his-walk bars left
    out: those are a hand step), build_refusals, hand_steps, other_refusals (a hold, a version mismatch: not build
    work), and owed: "build" | "hand step" | "blocked" | "ready to advance". Any other stage: stage only."""
    rec = load(root, mod)
    if rec is None:
        return {"mod": mod, "stage": UNM, "why": "no stage record"}
    cur = rec["stage"]
    out = {"mod": mod, "version": rec.get("version"), "stage": cur, "since": rec.get("since")}
    if cur != "offline_build":
        return out
    res = evaluate(root, mod, "blind_challenge", by="maturation.py brief", why="what the offline build owes")
    refs = res["verdict"]["refusals"]
    tt, _ = read_json(root, mod, "version/test_table.json")
    v, _ = read_json(root, mod, "version/VERSION.json")
    lk, lerr = locked_bars(root, mod, v)
    bad, n = (None, lerr) if lerr else _table_runnable(tt, v, lk) if tt is not None else (None, None)
    if bad is None and n:
        out["table_error"] = n
    out["bar_fp"] = bar_fingerprints(tt)
    walk = _walk_deciders(tt, bad) if isinstance(bad, list) else []
    live_red = live_known_red_owed(root, tt, [b for b in bad if b not in walk]) if isinstance(bad, list) else {}
    stops, owed = {}, {}
    if isinstance(bad, list):     # a scene that stops at MISSING TOOL undeclared is build work too (as evaluate counts it)
        stops = {k: v for k, v in undeclared_stops(root, mod, tt).items() if k != "__did_not_run__"}
        # a scene still owing script parts to an open item refuses its bar past the walk and live-red exemptions, as
        # evaluate counts it (design/specs/2026-11-19-maturation-record/boundary.md)
        owed = owed_scene_parts(root, mod, tt)
        bad = bad + sorted(b for b in set(stops) | set(owed) if b not in bad)
    out.update({
        "refused_bars": [b for b in bad if b in stops or b in owed or b not in walk and b not in live_red]
        if isinstance(bad, list) else UNM,
        "owed_scene_parts": owed,
        "live_red_owed": sorted(live_red),
        "bars_total": n if isinstance(n, int) else UNM, "walk_bars": walk,
        "build_refusals": [r["clause"] for r in refs if r["clause"] in BUILD_CLAUSES],
        "hand_steps": [r["clause"] for r in refs if r["clause"] in res["hand_steps"]],
        "other_refusals": [r["clause"] for r in refs if r["clause"] not in BUILD_CLAUSES
                           and r["clause"] not in res["hand_steps"] and r["clause"] != "judge_certificate"],
        "observed": {r["clause"]: r["observed"] for r in refs}})
    cert = [r for r in refs if r["clause"] == "judge_certificate"]
    if cert:    # PRE_JUDGEMENT_CERTIFICATE: its own wait, with its path to pass (a stale build is one command away)
        out["certificate_why"] = cert[0]["observed"]
        out["certificate_fix"] = cert[0]["smallest_fix"]["what"]
    if "road_back_items" in out["other_refusals"]:
        out["road_back_hold"] = road_back_facts(root, res.get("road_back"))
    out["owed"] = ("blocked" if out["other_refusals"] else "build" if out["build_refusals"] else
                   "certificate" if cert else "hand step" if out["hand_steps"] else "ready to advance")
    return out


def road_back_facts(root, rbh, now=None):
    """-> the road-back hold that refused the exit, as the Dispatch tick reads it: open, stage6, unread, the move's time
    (at, move_at) and waits {id: "until <date>: <reason>"} for its items on a dated wait. None when there is no hold
    reading (the tick says could not look). design/specs/2026-11-25-tick-launches-road-back-hold/boundary.md"""
    if not isinstance(rbh, dict):
        return None
    mv = rbh.get("move") or {}
    out = {"open": list(rbh.get("open") or []), "stage6": list(rbh.get("stage6") or []),
           "unread": list(rbh.get("unread") or []), "at": mv.get("at"), "move_at": _ts(mv.get("at")), "waits": {}}
    ids = [x["id"] for x in out["open"] + out["stage6"]]
    try:
        out["waits"] = ledger_waits(root, ids, now)
    except (OSError, UnicodeDecodeError) as e:
        out["unread"].append("the dated waits of the road-back items (%s: %s)" % (type(e).__name__, e))
    return out


def refused_ids(f):
    """The refusals a builder can work off, as one comparable list (None when the table cannot be read)."""
    if not isinstance(f.get("refused_bars"), list):
        return None
    return sorted(f["refused_bars"]) + [c for c in NON_BAR_REFUSALS if c in f.get("build_refusals", [])]


def _bar_lines(tt, ids):
    tests = (tt or {}).get("tests") or {}
    out = []
    for b in (tt or {}).get("bars") or []:
        if not isinstance(b, dict) or b.get("id") not in ids:
            continue
        out.append("- **%s** (%s, proves at stage %s)" % (b["id"], b.get("kind", "?"), b.get("proves_at", "?")))
        for d in b.get("decides") or []:
            t = tests.get(d) or {}
            r = t.get("runs_today")
            # the table's own runnable rule (make_table.py): ran today, or an in-game entry written and recorded UNRUN
            if r is True or (isinstance(r, dict) and (r.get("ran") or r.get("entry_exists"))):
                continue
            out.append("  - decider `%s` (%s, stage %s) does not run today: %s" % (
                d, t.get("kind", "no entry in the table"), t.get("stage", "?"),
                ("command `%s`" % t["command"]) if t.get("command") else "no command written"))
    return out


def early_look_lines(root, mod, version, visit):
    """-> the early-look lines of a brief (early_look.py; design/specs/2026-11-30-early-look/boundary.md): his words
    as findings once he looked, and at in-game acceptance (visit given) the ask for the keeper save while a marked
    version has none. Never a gate: a fault reading it is one line, and the brief goes on."""
    try:
        import early_look as EL
        return EL.findings_lines(root, mod, version) + (EL.save_lines(root, mod, version, visit) if visit else [])
    except Exception as e:  # noqa: BLE001  an early look holds nothing: the brief says it could not look
        return ["", "(The early look could not be read: %s: %s.)" % (type(e).__name__, e)]


def brief_text(root, mod, cap_usd=None, bars=None):
    """-> (the mechanical half of an offline-build brief, build_facts). Never refuses for a blank steward section.
    A mod at the blind challenge gets blind_brief_text instead, one at in-game acceptance ingame_brief_text. bars: this
    run's batch of the refused bars (the Dispatch step's split, RIMMANDRAKE_SIZE_DISPATCH_BUILDS_THIRTY_THREE_BARS_ONE_RUN);
    only those are listed as the run's work, the rest named as later runs'."""
    stage = (load(root, mod) or {}).get("stage")
    if stage == "blind_challenge":
        return blind_brief_text(root, mod, cap_usd)
    if stage == "in_game":
        return ingame_brief_text(root, mod, cap_usd)
    f = build_facts(root, mod)
    tt, _ = read_json(root, mod, "version/test_table.json")
    jtext = read_text(root, mod, "journal.md") or ""
    when = pac_heading(now_ts())
    L = ["# Offline build (Stage 3): %s %s" % (mod, f.get("version", UNM)), "",
         "Written by `maturation.py brief %s` at %s: the mechanical half (plan "
         "design/plans/2026-11-14-maturation-pipeline-build.md, slice 4; spec §4 Stage 3)." % (mod, when), "",
         "The owner, 2026-11-14 ~9 PM PST: \"%s\"" % OWNER_WIRE, "",
         "## What the exit tests refuse now", ""]
    for k, v in sorted((f.get("observed") or {}).items()):
        L.append("- `%s`: %s" % (k, v))
    if not f.get("observed"):
        L.append("- nothing (stage %s, owed: %s)" % (f.get("stage"), f.get("owed", UNM)))
    runtime = "game_side_build" in (f.get("build_refusals") or [])
    if runtime:
        L += ["", "## The mod has no loadable game-side build", "",
              "No game can load %s, so every in-game check of it is UNRUN and decides nothing. This run builds the mod "
              "itself, not only its checks (spec §4 Stage 3: the outputs are code, defs and art with each bar's "
              "checks):" % mod, "",
              "- Build the code, the defs and the DLL to the locked plan (`design/concepts/%s/plan.md`) and to every "
              "name the checks read (`design/concepts/%s/version/runtime_surface.md` where it exists; the scenes and "
              "the test table otherwise)." % (mod, mod),
              "- Build the DLL with `python3 src/RimMandrake/Utils/winbuild.py %s` and commit it with its `.srchash`. "
              "Finish the whole build and every offline test first; then land the live plan and run it as one pass on "
              "a free game with the small list (`design/concepts/%s/version/small_list.json`), each run recorded with "
              "`maturation.py live-row` (the standing rules below)." % (mod, mod),
              "- Keep the decision logic offline-testable (the offline model, below). The exit test `game_side_build` "
              "passes when the source folder holds the DLL each C# project builds, or Defs or Patches XML."]
    if "mod_built" in (f.get("build_refusals") or []):
        L += ["", "## A program does not yet read the mod built", "",
              "The exit test `mod_built` (`python3 src/RimMandrake/rimflow/mod_built.py check %s`) reads the census "
              "page `design/concepts/%s/version/build_state.md` and the mod's existence facts; each FAULT line names "
              "its path to pass. You do not write the census: start it beside your run as `src/RimMandrake/rimflow/"
              "roles/builder.md` says (the block \"The census beside the build\"), then build each row it reads not "
              "built, test first." % (mod, mod)]
    ids = f.get("refused_bars") if isinstance(f.get("refused_bars"), list) else []
    mine = [b for b in ids if b in set(bars)] if bars else list(ids)
    if len(mine) < len(ids):
        L += ["", "## Bars with a deciding check that does not run (this run's batch: %d of the %d refused; %s bars in "
              "the table)" % (len(mine), len(ids), f.get("bars_total", UNM)), ""]
        L += _bar_lines(tt, set(mine)) or ["- none"]
        L += ["", "Left for later runs, not yours (the Dispatch step launches the next batch once this run ends and "
              "has resolved at least one refused bar): %s." % ", ".join("`%s`" % b for b in ids if b not in mine)]
    else:
        L += ["", "## Bars with a deciding check that does not run (%d of %s)" % (len(ids), f.get("bars_total", UNM)), ""]
        L += _bar_lines(tt, set(ids)) or ["- none"]
    sp = {b: i for b, i in (f.get("owed_scene_parts") or {}).items() if b in set(mine)}
    if sp:
        L += ["", "Of these, a deciding scene still owes script parts to an open item (scenes.json `owed_parts_item`); "
              "work and close it: %s." % "; ".join("`%s` (%s)" % (b, ", ".join(i)) for b, i in sorted(sp.items()))]
    if f.get("walk_bars"):
        L += ["", "Bars his Stage 8 walk helps decide (a hand step for the Conductor, not yours): %s."
              % ", ".join(f["walk_bars"])]
    live = sorted(k for k, t in ((tt or {}).get("tests") or {}).items()
                  if isinstance(t, dict) and str(t.get("kind", "")).startswith("live"))
    L += ["", "## In-game checks: %d in the table" % len(live), "",
          "Each in-game check you write has its exact command. Do not run them beside your changes: they run as one "
          "pass of the landed live plan, after the build and every offline test are complete, by the standing rules "
          "below; record one UNRUN with its command only when no game could take the pass."]
    L += ["", "## The journal says", ""]
    for field in ("Waiting on", "Next"):
        span = _bullet(jtext, field)
        L.append(" ".join(x.strip() for x in jtext.split("\n")[span[0]:span[1]]) if span else "- %s: (no line)" % field)
    L += early_look_lines(root, mod, f.get("version"), None)
    steward = (read_text(root, mod, STEWARD_FILE) or "").strip()
    L += ["", "## Steward's decisions", "", steward or (STANDING_DEFAULT_BUILD if runtime else STANDING_DEFAULT)]
    L += ["", "## Standing rules for this build", "",
          "- Offline first. The bridge, a game, a deploy and a ModsConfig change are only for the live pass, by the "
          "next rules.",
          LIVE_IN_RUN_RULE % {"mod": mod},
          FREE_GAME_RULE,
          "- The test is built with the item (owner, 2026-11-13): each missing check is watched failing where the "
          "behaviour is missing, then passing; an in-game check is written with its exact command and joins a scenario "
          "of the live plan. It runs in the live pass, and is recorded UNRUN only when no game could take the pass.",
          "- Every offline test you add or edit that decides a bar is proven able to fail before the judge: plant a "
          "fault it must catch and run `python3 src/RimMandrake/rimflow/maturation.py red-seen %s <TEST> --patch "
          "<fault.patch>` (applied, run, reversed; recorded only when it goes red), then commit "
          "`version/evidence/red_seen.json`." % mod,
          "- Remake `design/concepts/%s/version/test_table.json` with the table's own maker (its `made_by` names it) "
          "and run `python3 src/RimMandrake/rimflow/maturation.py next %s`; say the count of bars not runnable "
          "before (%d) and after in your last note." % (mod, mod, len(ids)),
          "- Never run `maturation.py advance`, never judge or send the mod back: the Conductor moves stages.",
          "- One dated line in the journal's history for what you built. Every file you touch stays DIRTY until "
          "`code_review_status.py check` says CLEAN.",
          "- Never guess a defName, field or namespace (RimSage, the def, or `measure`).",
          SELF_FIX_RULE, "", HOW_A_BAR_HOLDS, "", RED_SEEN_RULE, "", read_offline_model(), "", read_fresh_judge()]
    import report_cards     # one source: a stage is a report card, and the run goes on across the cards
    L += ["", report_cards.CARDS_RULE.replace("<Mod>", mod)]
    return "\n".join(L) + "\n", f


def detached_helper_path():
    return os.environ.get("MATURATION_DETACHED_HELPER") or os.path.join(HERE, "detached_helper.py")


def brief_dir():
    d = os.environ.get("MATURATION_BRIEF_DIR")
    if not d:
        import doorbell
        d = os.path.join(doorbell.state_dir(), "maturation", "briefs")
    os.makedirs(d, exist_ok=True)
    return d


def resume_text(f, unit):
    """The section a relaunch after a KILLED run puts at the top of its brief (RIMMANDRAKE_RETRY_RUN_KILLED_BY_ACCOUNT_SWITCH_
    CYCLE_KEPT): the same cycle or visit, begun by a run killed from outside before it finished."""
    blind = f.get("stage") == "blind_challenge"
    what = "cycle %s" % f.get("cycle") if blind else "visit %s" % f.get("visit")
    rec = (f.get("exit") or {}).get("record") or "its record folder"
    return ["## Resume: this %s was begun by a run that was killed" % what.split()[0], "",
            "Run `%s` worked on %s and was killed from outside before it finished (an account switch stops every Claude "
            "process; it wrote no result). This is the SAME %s, not a new one. What it committed and published stands; "
            "nothing it did not commit exists." % (unit, what, what), "",
            "- If `%s` exists on origin/main, read its SUMMARY.md and the files beside it first, then continue from the "
            "first step not recorded there. Do not redo a recorded step%s." % (
                rec, " (a recorded lane 1 stays as it is: you are past the blind part, so the blind list below no "
                     "longer binds you)" if blind else ""),
            "- If it holds nothing recorded, do the whole %s as written below." % what, ""]


def resumed_text(mod, session):
    """The opening of a resumed holder's brief (spec §3.4, Option B): the ledger, not its memory, is the truth."""
    return ("**You are %s's holder, resumed (session %s).** Your conversation so far is yours, but the ledger wins any "
            "disagreement with it: re-read `python3 src/RimMandrake/rimflow/modledger.py packet --mod %s` before you "
            "act; never chase a cause it lists as refuted, never re-ask a question it lists as answered. The stage's "
            "instructions follow.\n" % (mod, session, mod))


def judge_resumed_text(f, session):
    """The opening of a voided blind judge's own session, resumed: the same judge continues its own cycle (no blind
    boundary is crossed), and its run counted nothing."""
    rec = (f.get("exit") or {}).get("record") or "the cycle record"
    return ("**You are the same blind judge, resumed (session %s).** Your run on cycle %s was killed from outside by a "
            "system fault and voided: it spent no trial, and the exit block you left in %s/SUMMARY.md is interim, no "
            "verdict. Your clone is new, from origin/main: what you published stands; check what did not land. Continue "
            "from where you stopped, finish the cycle, and replace the interim block with your final exit block. Your "
            "ledger shard is reopened for your own lines.\n" % (session, f.get("cycle"), rec))


def fresh_cycle_text(f, void):
    """The section a FRESH judge's brief opens with when a voided judge's session cannot be resumed: the old run's
    record is moved aside unread, and this judge starts with no context of it."""
    rec = (f.get("exit") or {}).get("record") or "the cycle record"
    tag = str((void or {}).get("unit") or "void").rsplit("-", 1)[-1]
    return ["## First: open cycle %s fresh" % f.get("cycle"), "",
            "A judge run on this cycle was voided (a system fault; it gave no verdict), and its session cannot be "
            "resumed (%s). Its record is in `%s`. Do NOT open or read it. First move it aside unread: `git mv %s "
            "%s.void-%s`, commit and publish that path alone. Then do the whole cycle as written below, blind." % (
                (void or {}).get("why") or "-", rec, rec, rec, tag), ""]


def reconcile_text(mod, why):
    """The reconcile step a killed or lost holder run owes before anything resumes (spec §3.4, Option B)."""
    return ("**Reconcile first: %s.** Before any other work: (1) in this clone, `git status` and `git log "
            "origin/main..HEAD`; publish what the ledger and tests support, else drop it, and say which in a `note`; "
            "(2) `python3 src/RimMandrake/rimflow/cli.py bridge who`: release a hold your earlier run left; (3) re-read "
            "`python3 src/RimMandrake/rimflow/modledger.py packet --mod %s` for what landed while it was down. Repeat "
            "nothing it already did.\n" % (why, mod))


def _takes_kw(fn, name):
    """Does stand-in fn take keyword `name`? (a selftest's (root, mod) deployed stand-in predates the game.)"""
    return any(p.name == name or p.kind == p.VAR_KEYWORD for p in inspect.signature(fn).parameters.values())


def takes_game(fn):
    """Can this bridge reading name a game (a `game` parameter)? A stand-in that cannot reads game a only."""
    try:
        return "game" in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


COMPANION_ENV = "MATURATION_COMPANION_DLL"     # names the companion DLL to read instead of the game folder's (selftests)
COMPANION_FIX = ("rebuild and deploy it while the game is down: `python3 src/RimMandrake/bridgetools/build.py --gm` "
                 "(plan), then `python3 src/RimMandrake/bridgetools/build.py --gm --apply`")
COMPANION_BUILD_ENV = "MATURATION_COMPANION_BUILD"  # a command run in place of bridgetools/build.py (selftests)


def _companion_cmd(game):
    """The companion rebuild COMPANION_FIX names, for the visit's game: build.py --gm --apply --instance <game>."""
    return (os.environ.get(COMPANION_BUILD_ENV, "").split() or [
        sys.executable, os.path.join(os.path.dirname(HERE), "bridgetools", "build.py")]) + [
        "--gm", "--apply", "--instance", game or "a"]


# A staged companion: a DLL that the test lane's stager built from this tree's companion sources and left in its inbox
# (SteveDesktop: testq.STEVE1_HOME/companion, or TESTQ_COMPANION_INBOX). The repair installs a FRESH staged copy with the
# game down, as the lane's worker does (infrastructure/stevedesktop/worker.py, companion()), and builds nothing. Why: on
# 2026-12-05 `game-repair Graffiti --game Steve2` failed at the rebuild (SteveDesktop has no .NET 10 SDK) while the inbox
# held a FRESH copy. "" names none (the selftests); a stand-in build (COMPANION_BUILD_ENV) reads no default inbox.
COMPANION_STAGED_ENV = "MATURATION_COMPANION_STAGED"


def _companion_dll(game):
    """-> the path of `game`'s JawaBench companion DLL (COMPANION_ENV in the selftests), readable from here."""
    bt = os.path.join(os.path.dirname(HERE), "bridgetools")
    if bt not in sys.path:
        sys.path.insert(0, bt)
    import companion_identity as CI
    dll = os.environ.get(COMPANION_ENV)
    if dll:
        return dll
    utils = os.path.join(os.path.dirname(HERE), "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import game_instance
    return os.path.join(game_instance._native(game_instance.game_dir(game or "a")), "BridgeTools", "JawaBench",
                        CI.DLL_NAME)


def _staged_companion():
    """-> the path of a staged companion DLL, or None when this machine names none."""
    p = os.environ.get(COMPANION_STAGED_ENV)
    if p is not None:
        return p or None
    if os.environ.get(COMPANION_BUILD_ENV):
        return None
    inbox = os.environ.get("TESTQ_COMPANION_INBOX")
    if not inbox:
        tq = os.path.join(os.path.dirname(HERE), "Utils", "testq")
        try:
            if tq not in sys.path:
                sys.path.insert(0, tq)
            import testq
            inbox = os.path.join(testq.STEVE1_HOME, "companion")
        except Exception:   # noqa: BLE001  no lane here: no staged copy, the build runs as before
            return None
    return os.path.join(inbox, "JawaBench.BridgeTools.dll")


def _staged_verdict(path):
    """-> (fresh, why): does the staged DLL at `path` hold this tree's companion sources (companion_identity, cover)?"""
    bt = os.path.join(os.path.dirname(HERE), "bridgetools")
    if bt not in sys.path:
        sys.path.insert(0, bt)
    import companion_identity as CI
    v = CI.verdict(path, REPO, "HEAD", cover=True)
    return v.get("state") == "FRESH", CI.describe(v)


def _install_staged(game):
    """With the game down: install a FRESH staged companion over `game`'s DLL. -> (installed, text); not installed when
    there is no staged copy, or it is not FRESH, or the copy failed (each named in text)."""
    staged = _staged_companion()
    if not staged or not os.path.isfile(staged):
        return False, "no staged companion"
    fresh, why = _staged_verdict(staged)
    if not fresh:
        return False, "the staged companion is not fresh: %s" % why
    target = _companion_dll(game)
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        tmp = target + ".repair.part"
        shutil.copy2(staged, tmp)
        os.replace(tmp, target)
    except OSError as e:
        return False, "installing the staged companion over %s failed: %s" % (target, e)
    return True, "the staged companion installed (%s; %s)" % (staged, why)


def companion_current(game="a"):
    """-> (current, why): does the game folder's JawaBench companion hold the companion sources of this tree's HEAD?
    (RIMMANDRAKE_REFUSE_INGAME_VISIT_ON_STALE_COMPANION: on 2026-11-17 GSS visit 2 was owed with the walk's fixed checks
    committed but the deployed DLL STALE, and nothing refused it.) companion_identity.verdict with cover on (a clean build of
    a later commit holding the same sources counts); anything but FRESH (STALE, UNSTAMPED, MISSING, UNMEASURED) is not
    current. game: whose companion; each game has its own install, so a named game's DLL is under its own BridgeTools
    (game_instance.game_dir; RIMMANDRAKE_SPLIT_SECOND_GAME_MODS_FOLDER_SHARED_WITH_FIRST)."""
    dll = _companion_dll(game)
    import companion_identity as CI
    v = CI.verdict(dll, REPO, "HEAD", cover=True)
    return v.get("state") == "FRESH", CI.describe(v)


DEPLOY_PLAN_ENV = "MATURATION_DEPLOY_PLAN"     # a command run in place of deploy_custom_mods.py (selftests)
# A launch refused for a cause that ends by itself (a held bridge, his hold on the game): the tick waits, counts no
# fault and spends no try (maturation_autonomy.wait_refusal; design/specs/2026-11-20-launch-refusal-wait-and-deploy)
WAIT_MARK = "REFUSED (a wait, not a fault):"
# The parts of a mod folder RimWorld reads at load: About, LoadFolders.xml, and in each load folder these folders.
# A drift line outside them (a .sh, Source/, a README) cannot change what the game plays.
LOADED_DIRS = ("about", "assemblies", "defs", "patches", "languages", "textures", "sounds", "assetbundles")
ASSET_DIRS = ("textures", "sounds")
# budget: danger=a game that ignores its close holds the repair (it is stopped with /F after this); never reached in the 14 days
# budget: to 2026-11-24; no record of its run
REPAIR_STOP_S = 120     # the boundary page's LIMITS: a game that ignores the close is stopped with /F after this


def _plan_cmd(args):
    return (os.environ.get(DEPLOY_PLAN_ENV, "").split() or [
        sys.executable, os.path.join(os.path.dirname(HERE), "Utils", "deploy_custom_mods.py")]) + list(args)


def _loaded_part(rel):
    """-> the loaded folder a plan path lies in ("defs", "textures", ...; "loadfolders" for LoadFolders.xml), or None
    for a file the game never reads."""
    parts = [x.lower() for x in rel.replace("\\", "/").split("/") if x]
    if parts and parts[-1] == "loadfolders.xml":
        return "loadfolders"
    return next((x for x in parts[:-1] if x in LOADED_DIRS), None)


def _asset_names(rel):
    """-> the paths a def or C# would name for a texture or sound file: its path under Textures/Sounds without the
    extension (and without a facing or mask suffix), and its folder (a Graphic_Random's texPath)."""
    parts = rel.replace("\\", "/").split("/")
    i = next(i for i, x in enumerate(parts) if x.lower() in ASSET_DIRS)
    sub = parts[i + 1:]
    stem = "/".join(sub)[:-len(os.path.splitext(sub[-1])[1]) or None]
    out = {stem, re.sub(r"_(north|south|east|west|m|northm|southm|eastm|westm)$", "", stem)}
    if len(sub) > 1:
        out.add("/".join(sub[:-1]))
    return sorted(x for x in out if x)


def _named_in_repo(names, runner=subprocess.run):
    """-> (the subset of names some def, patch or C# file in the repo names as a whole path, None) or (None, cause).
    A path counts as named when it stands between > < or quotes, as a texPath or a C# string does. One pass reads every
    such token and the names are matched in this process: one `-e` per name timed out at 120 s on SteveDesktop's Baroque
    Biomes copy, thousands of game-only textures, 2026-11-29 (one pass: 4 s, 484289 tokens)."""
    if not names:
        return set(), None
    try:
        q = "\"'"           # POSIX ERE: no escapes inside a bracket; grep reads line by line
        r = runner(["git", "-C", REPO, "grep", "-h", "-o", "-E", "[>%s][^<>%s]+[<%s]" % (q, q, q), "--", "src/*.xml",
                    "src/*.cs"], capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "%s: %s" % (type(e).__name__, e)
    if r.returncode not in (0, 1):
        return None, "git grep exited %s: %s" % (r.returncode, (r.stderr or "").strip())
    tokens = {t[1:-1] for t in (r.stdout or "").splitlines() if len(t) > 2}
    return set(names) & tokens, None


def list_deploy_args(root, mod):
    """-> (the deploy plan's arguments for every repo mod of mod's small list, None), or (None, why) when the list cannot
    be read. Baroque Biomes on the list, or mod composed into it: `--compose biomes --with <each other>`; else `--mod
    <each>`. On 2026-11-28 FlowWorks visit 14 reran on an ArchBig whose Pyrelands DLL (inside Baroque Biomes, on the
    FlowWorks list) was older than main, because the plan read `--mod FlowWorks` alone."""
    try:
        mods = BM.list_repo_mods(root, mod)
    except BM.ListUnreadable as e:
        return None, "the small list of %s could not be read, so which mods its game copy holds is unknown: %s" % (mod, e)
    plain = [m["mod"] for m in mods if not m["composed"]]
    if BM.composed_into(root, mod) or any(m["composed"] for m in mods):
        return ["--compose", "biomes"] + [x for n in plain for x in ("--with", n)], None
    return [x for n in plain for x in ("--mod", n)], None


def deploy_state(root, mod, runner=subprocess.run, game="a"):
    """-> {state, why, loaded, ignored, args, fix}: the deploy plan of the game's copy of `mod` read for what the game
    LOADS (design/specs/2026-11-20-launch-refusal-wait-and-deploy/boundary.md). deploy_custom_mods.py's plan (never
    --apply), for Baroque Biomes when Biomes.compose.json composes the mod, with --instance <game> for a named game.
    state: current (no drift line in a loaded folder; lines outside one, and game-only textures or sounds no repo
    file names, are `ignored`), drift (loaded drift a plain --apply cures: +, ~, and - lines the repo deleted), stuck
    (a game-only loaded file the repo never deleted: --pull or --prune is a hand's choice), could_not_look (the plan
    did not run, printed neither last line, or the name search failed). The plan reads every repo mod of the mod's
    small list (list_deploy_args; design/specs/2026-11-29-deploy-small-list-mods/boundary.md)."""
    args, lwhy = list_deploy_args(root, mod)
    if args is None:
        return {"state": "could_not_look", "loaded": [], "ignored": [], "args": [], "fix": "", "why": lwhy}
    if game and game != "a":
        args += ["--instance", game]
    fix = "python3 src/RimMandrake/Utils/deploy_custom_mods.py %s --apply" % " ".join(args)
    out = {"state": "could_not_look", "loaded": [], "ignored": [], "args": args, "fix": fix}
    try:
        r = runner(_plan_cmd(args), capture_output=True, text=True, timeout=10800, stdin=subprocess.DEVNULL)  # budget: class=deploy
    except (OSError, subprocess.SubprocessError) as e:
        return dict(out, why="the deploy plan could not read the game copy (%s: %s)" % (type(e).__name__, e))
    text = ((r.stdout or "") + (r.stderr or "")).strip()
    if r.returncode == 0 and "Everything in sync." in text:
        return dict(out, state="current", why="the game's copy of %s matches the repo" % mod)
    if "Drift found." not in text:
        return dict(out, why="the deploy plan could not read the game copy (exit %s: %s)" % (
            r.returncode, (text.splitlines() or ["no output"])[-1]))
    lines = [x.strip() for x in text.splitlines() if x.strip()[:3] in ("~  ", "+  ", "-  ")]
    loaded, ignored, stuck, assets = [], [], [], {}
    for ln in lines:
        sign, rest = ln[0], ln[3:].strip()
        rel, _, note = rest.partition("   (")
        rel = rel.strip()
        part = _loaded_part(rel)
        if part is None:
            ignored.append(ln)
        elif sign == "-" and part in ASSET_DIRS:
            assets[ln] = (rel, note)
        else:
            loaded.append(ln)
            if sign == "-" and "--apply prunes it" not in note:
                stuck.append(rel)
    if assets:
        names = {ln: _asset_names(rel) for ln, (rel, _) in assets.items()}
        named, err = _named_in_repo(sorted({n for v in names.values() for n in v}))
        if named is None:
            return dict(out, why="game-only textures or sounds (%s) could not be checked against the repo's defs: %s"
                        % (", ".join(sorted(rel for rel, _ in assets.values())), err))
        for ln, (rel, note) in assets.items():
            if set(names[ln]) & named:
                loaded.append(ln)
                if "--apply prunes it" not in note:
                    stuck.append(rel)
            else:
                ignored.append(ln)
    out.update(loaded=loaded, ignored=ignored)
    say = lambda xs: "%s%s" % (", ".join(xs[:4]), " and %d more" % (len(xs) - 4) if len(xs) > 4 else "")  # noqa: E731
    if not loaded:
        return dict(out, state="current", why="the game's copy of %s matches the repo in every file the game loads "
                    "(not loaded or named by nothing, so ignored: %s)" % (mod, say(ignored)))
    if stuck:
        return dict(out, state="stuck", why="the game's copy of %s holds loaded files the repo does not ship and never "
                    "deleted (%s): rescue them with `deploy_custom_mods.py --pull <Mod>` or delete them with `%s "
                    "--prune`, a hand's choice" % (mod, say(stuck), fix))
    return dict(out, state="drift", why="the game's copy of %s differs from the repo in files the game loads (%s); %s"
                % (mod, say(loaded), fix))


def mod_deployed(root, mod, runner=subprocess.run, game="a"):
    """-> (current, why): does the game's copy of `mod` match the repo in every file the game loads? (deploy_state.)
    (2026-11-19: GSS visit 2 was owed with the game's DLL and .srchash older than the repo build; the brief told the
    driver to deploy, and nothing in code checked. 2026-11-20: Pyrelands visit 2 was refused three times on a dev
    script of another member mod and nine textures no def names.) game: whose copy; the plan runs with --instance
    <game>, so game b's own Mods folder is read, never a's."""
    st = deploy_state(root, mod, runner=runner, game=game)
    return st["state"] == "current", st["why"]


def _game_ops():
    utils = os.path.join(os.path.dirname(HERE), "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import game_instance
    return game_instance


def _STANDIN_LOCK(game, purpose, seat):
    """A stand-in game (the selftests' game_ops) is never guarded by a real game's lock."""
    return "ok", "stand-in game: no real lock", lambda: None


def _repair_lock(game, purpose, seat, mod=None):
    """-> (state, text, release): hold game `game`'s driver lock for this process for a repair's game-down window
    (RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_EIGHT: on 2026-11-22 at 21:07 PST the tick read ArchBig free,
    stopped it and began the companion rebuild without holding it; another run claimed the free lock mid-rebuild, and
    build.py then refused the deploy under that hold). state: ok (held, or no lock on this machine: none to hold), held
    (another live run or his hold: a wait), blind (the lock could not be looked at: a fault). The holder is this
    process, never its parent: the systemd tick's parent never exits, and its hold would never free. While held, this
    process and its children carry RM_HOST_GUARD_GEN (host_guard's inherited take), RM_DRIVER_PID (driver_lock's owner
    of a take) and a seat, so game_instance.stop, build.py and the deploy read the take as their own. release() frees what this call took, and restores the env."""
    import game_lock as GL
    import driver_lock as DL
    try:
        path = GL.lock_path(game)
    except Exception as e:  # noqa: BLE001
        return "blind", "could not find %s's driver lock (%s: %s)" % (_gn(game), type(e).__name__, e), lambda: None
    if not path:
        return "ok", "no driver lock for %s on this machine: none to hold" % _gn(game), lambda: None
    me = dict(DL.my_identity(), pid=os.getpid(), start=DL._proc_start(os.getpid())) if os.name != "nt" else None
    r = GL.claim(game, purpose, seat=seat, identity=me, path=path, for_mod=mod)
    if not r.get("ok"):
        return ("held" if r.get("code") in (GL.EX_HELD, GL.EX_HIS) else "blind"), r.get("line") or "", lambda: None
    keys = ("RM_HOST_GUARD_GEN", "RIMFLOW_SEAT", "RM_DRIVER_PID")
    was = {k: os.environ.get(k) for k in keys}
    os.environ["RM_HOST_GUARD_GEN"] = str(r.get("generation"))
    os.environ.setdefault("RIMFLOW_SEAT", seat)
    if not r.get("reentrant") and me:
        # driver_lock's owner of a take: `rimflow bridge idle` (game_instance.stop's gate) and build.py compare it with
        # the holder; measured 2026-11-22: without it, the stop's gate called this process's own take NOT TAKEABLE
        os.environ["RM_DRIVER_PID"] = str(os.getpid())

    def release():
        for k, v in was.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if not r.get("reentrant"):          # a take this tree already held (its window's) is not ours to free
            GL.release(game, seat=seat, path=path)
    release.took = not r.get("reentrant")       # game_repair keeps the game for its visit only when this call took it
    return "ok", r.get("line") or "", release


def deploy_repair(root, mod, game, reading, gi, purpose, runner=subprocess.run, sleep=time.sleep, clock=time.time,
                  seat="BENCH", companion=None, lock=None):
    """Holds the game's driver lock across the whole repair (lock: a _repair_lock stand-in, the selftests'); a lock
    another run holds is a wait, nothing done. Then _deploy_repair_held."""
    held = gi.hold_refusal(game)
    if held:
        what = " and ".join(x for x in ("the game copy of %s needs a deploy" % mod if reading else "",
                                         "its JawaBench companion needs a rebuild" if companion else "") if x)
        return "wait", "%s %s and %s" % (WAIT_MARK, what, held.splitlines()[0])
    state, ltxt, release = (lock or _repair_lock)(game, purpose, seat)
    if state == "held":
        return "wait", "%s %s is held by another run, so it cannot go down for the repair: %s" % (
            WAIT_MARK, _gn(game), ltxt)
    if state != "ok":
        return "fail", "could not hold %s for the repair: %s; nothing done" % (_gn(game), ltxt)
    try:
        return _deploy_repair_held(root, mod, game, reading, gi, purpose, runner, sleep, clock, seat, companion)
    finally:
        release()


def _deploy_repair_held(root, mod, game, reading, gi, purpose, runner=subprocess.run, sleep=time.sleep,
                        clock=time.time, seat="BENCH", companion=None):
    """-> (state, text): cure a deploy_state reading of `drift`, a stale JawaBench companion, or both, before an in-game
    visit launches. state: ok (repaired, read again current), wait (his hold on the game: WAIT_MARK, nothing done), fail
    (the cause named). Game down first when it is up (a DLL cannot be written under a running game, and a def is only
    read at startup), the companion rebuild (_companion_cmd) when `companion` (its reader) is given, the plan's --apply
    for the visit's game when `reading` is given, the game up again when it was up, and each read again: one stop and
    one start for both. seat: the launch's, handed to the stop's bridge reading (the tick's env names none)."""
    held = gi.hold_refusal(game)
    if held:
        what = " and ".join(x for x in ("the game copy of %s needs a deploy" % mod if reading else "",
                                         "its JawaBench companion needs a rebuild" if companion else "") if x)
        return "wait", "%s %s and %s" % (WAIT_MARK, what, held.splitlines()[0])
    try:
        was_up = gi.running(game)
    except Exception as e:  # noqa: BLE001  Blind: could not look, nothing is done on a guess
        return "fail", "could not read whether %s is running (%s: %s); nothing deployed" % (_gn(game), type(e).__name__, e)
    done = []
    if was_up:
        try:
            # The wait reads the stopped pids by pid: a closing game reads an empty command line, and pids() raised
            # Blind on our own stopped game (RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_SIX). The /F stop
            # still goes through stop(), which attributes again.
            stopped = gi.pids(game)
            rc, txt = gi.stop(name=game, purpose=purpose, seat=seat)
            t0 = clock()
            while gi.alive(stopped) and clock() - t0 < REPAIR_STOP_S:
                sleep(2)
            if gi.alive(stopped):
                rc, txt = gi.stop(name=game, purpose=purpose, force=True, seat=seat)
                sleep(3)
            if gi.alive(stopped):
                return "fail", "%s did not stop for the deploy (%s)" % (_gn(game), txt)
        except Exception as e:  # noqa: BLE001  Refused (a hold or a bridge read) or Blind
            msg = "%s: %s" % (type(e).__name__, e)
            if "held" in str(e) or "TAKEABLE" in str(e):
                return "wait", "%s %s could not be stopped for the deploy: %s" % (WAIT_MARK, _gn(game), msg)
            return "fail", "%s could not be stopped for the deploy: %s" % (_gn(game), msg)
        done.append("%s stopped" % _gn(game))

    def run(cmd):
        try:
            r = runner(cmd, capture_output=True, text=True, timeout=10800, stdin=subprocess.DEVNULL)  # budget: class=deploy
            return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
        except (OSError, subprocess.SubprocessError) as e:
            return 1, "%s: %s" % (type(e).__name__, e)
    if companion:
        staged, stxt = _install_staged(game)
        if staged:
            done.append(stxt)
        else:
            cmd = _companion_cmd(game)
            rc, txt = run(cmd)
            if rc:
                last = [x.strip() for x in txt.splitlines() if x.strip()]
                bad = [x for x in last if x.startswith(("CANNOT", "REFUSING", "DEPLOY", "ERROR", "error", "FAIL"))]
                return "fail", "the JawaBench companion rebuild failed (`%s`, exit %s: %s; %s)%s" % (
                    " ".join(cmd[-5:]), rc, "; ".join(bad[:3]) or (last or ["no output"])[-1], stxt,
                    "; %s, left down" % done[0] if done else "")
            done.append("companion rebuilt and deployed (build.py --gm --apply --instance %s)" % game)
    if reading:
        rc, txt = run(_plan_cmd(reading["args"] + ["--apply"]))
        if rc:
            bad = [x.strip() for x in txt.splitlines() if x.strip().startswith(("!", "STILL", "NOTHING", "DEF GUARD"))]
            return "fail", "the deploy failed (`%s`, exit %s: %s)%s" % (
                reading["fix"], rc, "; ".join(bad[:3]) or (txt.splitlines() or ["no output"])[-1],
                "; %s, left down" % done[0] if done and not done[0].startswith("companion") else "")
        done.append("deployed (%s)" % reading["fix"])
    if was_up:
        try:
            rc, txt = gi.launch(name=game, wait=False)
        except Exception as e:  # noqa: BLE001
            rc, txt = 1, "%s: %s" % (type(e).__name__, e)
        if rc:
            return "fail", "deployed, but %s did not start again: %s" % (_gn(game), txt)
        done.append("%s started (%s)" % (_gn(game), txt))
    if companion:
        cur, cwhy = companion(game=game)
        if not cur:
            return "fail", "after the rebuild the JawaBench companion is still not current: %s" % cwhy
    if reading:
        again = deploy_state(root, mod, runner=runner, game=game)
        if again["state"] != "current":
            return "fail", "after the deploy the game copy of %s still differs: %s" % (mod, again["why"])
    return "ok", "; ".join(done)


def deploy_paths(root, mod):
    """-> the repo paths whose change makes a deploy of `mod` old: the folder of each repo mod of its small list (for
    Baroque Biomes on the list, or a composed mod, every folder Biomes.compose.json folds in), and the companion's
    sources (design/specs/2026-11-24-game-deploy-own-unit; design/specs/2026-11-29-deploy-small-list-mods)."""
    base, comp = "src/RimMandrake/", BM.composed_into(root, mod)
    try:
        mods = BM.list_repo_mods(root, mod)
    except BM.ListUnreadable:
        return ["src"]          # which mods the list holds is unknown: any source change makes it old
    plain = sorted({os.path.relpath(BM._src_dir(root, m["mod"]), root).replace(os.sep, "/") for m in mods
                    if not m["composed"]})
    if comp is None and not any(m["composed"] for m in mods):
        return plain + [base + "bridgetools"]
    try:
        with open(BM.compose_file(root), encoding="utf-8") as f:
            d = json.load(f)
        names = {e["source"] for e in d.get("entries") or ()} | {(d.get("shell") or {}).get("source") or mod, mod}
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        return ["src"]          # which folders are composed is unknown: any source change makes it old
    return sorted(set(plain) | {base + n for n in names} | {base + "Biomes.compose.json"}) + [base + "bridgetools"]


def game_repair(root, mod, game, kind, purpose, seat="BENCH", game_ops=None, companion=None, lock=None):
    """The body of the Dispatch step's deploy unit (game_deploy_worker runs it as `game-repair`), so that the plan, the
    --apply and the second plan hold no tick. kind: visit (the companion, when not current, is rebuilt too; a copy that
    is current needs nothing) or walk (the walk build's deploy, for drift only). The game's driver lock is held from
    before the first plan until the game is up again. -> {state: ok | wait | fail, text, game, kind, sha (of this tree),
    generation (of the hold), paths}."""
    gi = game_ops or _game_ops()
    out = {"mod": mod, "game": game, "kind": kind, "generation": None, "sha": None, "paths": deploy_paths(root, mod)}
    try:
        r = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=1800)  # budget: class=call
        r.check_returncode()
    except (OSError, subprocess.SubprocessError) as e:
        return dict(out, state="fail", text="could not read this tree's commit, so nothing is deployed: %s: %s" % (
            type(e).__name__, e))
    out["sha"] = r.stdout.strip()
    held = gi.hold_refusal(game)
    if held:
        return dict(out, state="wait", text="%s the game copy of %s needs a reading and %s" % (
            WAIT_MARK, mod, held.splitlines()[0]))
    state, ltxt, release = lock(game, purpose, seat) if lock else _repair_lock(game, purpose, seat, mod=mod)
    if state == "held":
        return dict(out, state="wait", text="%s %s is held by another run, so the deploy of %s cannot start: %s" % (
            WAIT_MARK, _gn(game), mod, ltxt))
    if state != "ok":
        return dict(out, state="fail", text="could not hold %s for the deploy: %s; nothing done" % (_gn(game), ltxt))
    try:
        res = _game_repair_held(root, mod, game, kind, purpose, seat, gi, companion, out)
        if res["state"] == "ok" and kind == "visit" and getattr(release, "took", False):
            # the game passes to the mod this deploy served, so no driver that waited on the lock takes it in the gap
            # before that mod's visit (LeaningScrub, 2026-12-13, 2:17:59 to 2:19 AM PST). A record that cannot be
            # written leaves the tick's one-tick claim (game_deploy_first) and says so.
            try:
                import game_lock as GL
                GL.reserve(game, mod, purpose, unit=os.environ.get("RM_DETACHED_UNIT"))
            except Exception as e:      # noqa: BLE001  the deploy stands; the visit is only less certain
                res["text"] += "; the game could not be kept for the visit (%s: %s)" % (type(e).__name__, e)
        return res
    finally:
        release()


def _game_repair_held(root, mod, game, kind, purpose, seat, gi, companion, out):
    """The body of game_repair that runs while the game's lock is held. -> the result dict."""
    gen = os.environ.get("RM_HOST_GUARD_GEN")
    out["generation"] = int(gen) if gen and gen.isdigit() else None
    creader = (companion or companion_current) if kind == "visit" else None
    ccur, cwhy = creader(game=game) if creader else (True, "")
    reading = deploy_state(root, mod, game=game)
    if reading["state"] not in ("current", "drift"):
        return dict(out, state="fail", text=reading["why"])
    if kind == "walk" and reading["state"] != "drift":
        return dict(out, state="fail", text=reading["why"])
    if reading["state"] == "current" and ccur:
        return dict(out, state="ok", text="nothing to deploy: %s" % reading["why"])
    state, text = _deploy_repair_held(root, mod, game, reading if reading["state"] == "drift" else None, gi, purpose,
                                      seat=seat, companion=None if ccur else creader)
    return dict(out, state=state, text=text)


def game_brief(game, full_list=None):
    """The brief's section naming the run's game: game_instance.brief (RIMMANDRAKE_LAUNCH_BOTH_GAMES_STEAM_REFUSES_A_BESIDE_B);
    full_list: the visit's full-list checks, which a run on a named game records UNMEASURED. Another machine's game
    ('stevedesktop.b') is briefed as that machine's (its letter there), with the game-repair its driver runs first."""
    utils = os.path.join(os.path.dirname(HERE), "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import game_instance
    far = _far_game(game)
    if not far:
        return game_instance.brief(game, full_list)
    return game_instance.brief(far[1], full_list, mach=far[0])


def far_repair_text(mod, game, visit):
    """The brief's line for a driver on another machine's game: the deploy and the companion are read and repaired
    there, by the driver, before its first scene (the tick's deploy unit reads only this machine's games)."""
    name = _gn(game)
    return ("- **Before your first scene**, on this machine (%s is a game of it, not of the machine that launched you): "
            "`python3 src/RimMandrake/rimflow/maturation.py game-repair %s --game %s --kind visit --purpose \"%s in-game "
            "acceptance visit %s\"`. It reads, deploys and reads again %s's copy of each repo mod of the small list and "
            "its companion. Its last line is the verdict: on `\"state\": \"ok\"` go on; on any other, record each check "
            "of the visit UNMEASURED with that line as its cause, and end." % (name, mod, name, mod, visit, name))


def live_twins(mod, stage, item, status=None):
    """-> (the live detached runs a launch of MOD's STAGE under ITEM would twin, None) or (None, cause) when the
    record folder cannot be listed (could not look is never "no twin"). A twin: a launching or running record
    (detached_helper.live_status) whose env names this mod and stage, or whose item is this item. [] is looked, none
    (design/specs/2026-11-19-maturation-launch-twin/boundary.md)."""
    import detached_helper as DH
    status = status or DH.live_status
    try:
        d = DH.runs_dir()
        names = sorted(os.listdir(d))
    except OSError as e:
        return None, "%s: %s" % (type(e).__name__, e)
    out = []
    for u in filter(None, map(DH.record_unit, names)):     # run records by name, never another writer's file
        rec = DH.read_record(u)
        if not DH.is_record(rec, u):
            continue
        env = rec.get("env") if isinstance(rec.get("env"), dict) else {}
        same = env.get("RM_CONTROL_MOD") == mod and env.get("RM_CONTROL_STAGE") == stage
        if (same or (item and rec.get("item") == item)) and status(rec) in ("launching", "running"):
            out.append({"unit": rec["unit"], "stage": env.get("RM_CONTROL_STAGE") or UNM, "item": rec.get("item") or UNM,
                        "at": rec.get("at")})
    return out, None


def launcher(runner):
    """The runner of a launch's `detached_helper.py launch` child. A real launch (the default runner, subprocess.run)
    runs it through own_cgroup.run, so its ~380 MB (Archmagi, 2026-12-05) is not charged to the tick's 1G cgroup; the
    helper's own unit is a systemd-run unit of its own, so the scope's end does not end it. A test's runner is used as
    given."""
    return own_cgroup.run if runner is subprocess.run else runner


def _twins_reader(runner, twins):
    """The twin reader a launch uses: the one given, else live_twins for a real launch; a stand-in runner starts no
    unit, so it has no twin to guard against and reads no records."""
    if twins is not None:
        return twins
    return live_twins if runner is subprocess.run else None


def _visit_repair(root, mod, f, game, seat, companion, deployed, game_ops, repair_lock):
    """A hand launch's companion reading, deploy plan and repair before an in-game visit (launch_mod's own arguments; the
    Dispatch step's run in their own unit and reach launch_mod as `repaired`). -> None when the game plays the repo, else
    the refusal."""
    creader = companion or companion_current
    ccur, cwhy = creader(game=game)
    # a stale companion is cured as drift is (RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_FOUR): the real
    # game, or a stand-in game_ops; a companion stand-in or fixture DLL with no game_ops refuses as before
    cfix = not ccur and (game_ops or (companion is None and not os.environ.get(COMPANION_ENV)))
    if not ccur and not cfix:
        return ("REFUSED: %s's in-game visit %s would drive an old JawaBench companion, so its checks would not be "
                "the ones committed: %s; %s" % (mod, f.get("visit"), cwhy, COMPANION_FIX))
    if deployed:
        cur, dwhy = deployed(root, mod) if not _takes_kw(deployed, "game") else deployed(root, mod, game=game)
        reading = None
    else:
        reading = deploy_state(root, mod, game=game)
        cur, dwhy = reading["state"] == "current", reading["why"]
    dfix = not cur and reading and reading["state"] == "drift" and (game_ops or not os.environ.get(DEPLOY_PLAN_ENV))
    if not cur and not dfix:
        return "REFUSED: %s's in-game visit %s would play a game copy not checked against the repo: %s" % (
            mod, f.get("visit"), dwhy)
    if dfix or cfix:
        # the launch cures what --apply cures, and a stale companion, for the game the visit drives, in one game-down
        # window (design question 3 of RIMMANDRAKE_DEPLOY_BEFORE_GAME_VISIT_PYRELANDS_REFUSED_THRICE)
        what = " and ".join(x for x in ("deploy %s" % mod if dfix else "", "rebuild the companion" if cfix else "")
                            if x)
        state, rwhy = deploy_repair(root, mod, game, reading if dfix else None, game_ops or _game_ops(),
                                    "%s before its in-game visit %s" % (what, f.get("visit")), seat=seat,
                                    companion=creader if cfix else None,
                                    lock=repair_lock or (_STANDIN_LOCK if game_ops else None))
        if state == "wait":
            return rwhy
        if state != "ok":
            return "REFUSED: %s's in-game visit %s needed a repair first (%s), and it failed: %s" % (
                mod, f.get("visit"), what, rwhy)
    return None


def hand_game(root, mod, named=None, seat="BENCH", place=None):
    """-> (game, "") for a hand launch of `mod`'s in-game visit, placed as the Dispatch tick places its driver
    (maturation_dispatch.hand_place: ArchBig, ArchSmall, then SteveDesktop's games), or (None, why) with the wait mark
    and every game's reason. named: `--game`, the one game read. place: a stand-in for hand_place.
    design/specs/2026-12-13-stage-six-pauses-records-decide/boundary.md, a-hand-launch-places-like-the-tick."""
    import game_names as GN
    import maturation_dispatch as MD
    only = None
    if named:
        try:
            only = GN.game_id(named)
        except GN.GameNameError as e:
            return None, "REFUSED: --game %s names no game: %s" % (named, e)
    f = ingame_facts(root, mod)
    game, whys = (place or MD.hand_place)(dict(MD.load_cfg(), seat=seat), mod, f.get("visit"), f, only_game=only)
    if game:
        return game, ""
    return None, "%s no game is free for %s's in-game visit %s: %s" % (WAIT_MARK, mod, f.get("visit"),
                                                                       "; ".join(whys) or UNM)


def launch_mod(root, mod, budget_usd, item, model=None, seat="BENCH", runner=subprocess.run, bridge=None,
               resume=None, bars=None, preface=None, env=None, session=None, reconcile=None, game=None, companion=None,
               deployed=None, twins=None, game_ops=None, continue_on_cap=0, repair_lock=None, fresh_of=None,
               repaired=None, share=None, host=None, put_file=None):
    """-> (exit code, text, unit or None). Refuses (2) a missing or non-positive cap, a missing item, a mod at neither
    the offline build nor the blind challenge, one with no build work owed, and at the blind challenge a model below
    opus or a cycle already recorded or blocked, and at in-game acceptance a model other than opus, a visit already
    recorded or blocked, or a bridge `rimflow bridge idle` does not call takeable (bridge: a stand-in for bridge_idle);
    otherwise writes the brief and calls detached_helper.py launch --budget-usd <cap>. It launches nothing else and
    never retries; it never takes the bridge itself (the launched driver does, with --idle-ok). resume (a killed run's
    unit, from the Dispatch step's retry): the cycle or visit that run began may already have a record with no exit
    block; it is resumed, the brief opening with resume_text. bars: an offline build's batch of its refused bars (the
    Dispatch step's split); a bar not refused now is refused. preface (a pilot mod's ledger packet and holder lines,
    modledger.launch): the brief opens with it, then the stage's own brief; env: RM_ variables the run's unit carries
    (the holder's RM_MODLEDGER_WRITER). session: the mod's holder session to resume
    (modledger.resume_plan, `--resume`); reconcile: why the last run was killed or lost, so the brief opens with the
    reconcile step (RIMMANDRAKE_RESUME_HOLDER_SESSIONS_TO_400K_KILL_AND_RESUME). game: the game an in-game run drives
    (the Dispatch step's free choice): it reaches the unit as RM_GAME_INSTANCE and the brief, and the bridge read is
    that game's. companion: a stand-in for companion_current (an in-game visit refuses a companion not current);
    deployed: a stand-in for mod_deployed (an in-game visit refuses a game copy of the mod that differs from the repo).
    twins: a stand-in for live_twins: a live run on the same mod and stage, or the same item, refuses the launch
    (RIMMANDRAKE_GUARD_HAND_LAUNCH_AGAINST_DISPATCHER_TWIN_RUN: a hand launch twinned the Dispatch step's cycle 6).
    game_ops: a stand-in for game_instance (running, hold_refusal, stop, pids, alive, launch) for the deploy before a visit
    (deploy_repair); with a stand-in deploy plan (MATURATION_DEPLOY_PLAN) and none given, drift refuses as before. A
    refusal whose cause ends by itself (the bridge not takeable, his hold on the game) starts with WAIT_MARK. At the
    blind challenge, a session (a voided judge's own, the Dispatch step's judge_resume) opens with
    judge_resumed_text, and fresh_of (a voided judge whose session cannot resume) opens with fresh_cycle_text; either
    launches on owed "resume" (design/specs/2026-11-23-resume-voided-blind-judge/boundary.md). repaired: the result of
    the deploy unit the Dispatch step ran for this visit (game_repair's); with it, an in-game launch reads no plan, deploys
    nothing and rebuilds nothing here (design/specs/2026-11-24-game-deploy-own-unit/boundary.md). share: a share run of
    an open visit beside its live driver ({checks, beside}; maturation_dispatch.decide_share): it launches on owed `exit
    not met` or `no exit block` only, its brief opens with share_lines, and a live run beside it on the same mod and
    stage is no twin; a twin with the same item still refuses
    (design/specs/2026-11-28-visit-share-free-game/boundary.md). host: the run starts there (detached_helper.py launch
    --host; stage_host placed it), and a blind judge's sealed section is written there (put_file, run_host.put_file)
    and named by its path on the host; an in-game visit goes to a host only to drive that host's game (game: its key,
    'stevedesktop.b'; RIMMANDRAKE_LET_MODEL_DRIVERS_HOLD_STEVEDESKTOP_GAMES), else never (design/specs/2026-11-29-stage-host)."""
    import role_models as RM
    model = model or RM.model("builder")     # the role's model, read from the store at launch
    if game:
        env = dict(env or {}, RM_GAME_INSTANCE=game)
    game = (env or {}).get("RM_GAME_INSTANCE") or "a"
    far = _far_game(game)
    if far:     # another machine's game: the run starts there and drives its game by its letter there
        env = dict(env, RM_GAME_INSTANCE=far[1])
    unresumed = None
    if far and session:
        # a holder session is a transcript of this machine, and detached_helper refuses --resume beside --host: the
        # driver starts on its game's machine fresh from the packet (RIMMANDRAKE_REPAIR_GIMMESOMESLACK_FORM_REFUSAL_AT_THE_RUN_SIX)
        unresumed, session = session, None
    if not isinstance(budget_usd, (int, float)) or isinstance(budget_usd, bool) or budget_usd <= 0:
        return 2, "REFUSED: a spend cap is required (--budget-usd > 0); there is no default", None
    if not item:
        return 2, "REFUSED: --item is required (a ledger item filed on origin/main)", None
    text, f = brief_text(root, mod, budget_usd, bars=bars)
    ok_owed = ("cycle", "run") + (("no exit block",) if resume else ()) + (("resume",) if resume or fresh_of else ())
    if f.get("stage") == "in_game" and f.get("owed") == "no exit block" and (f.get("exit") or {}).get("no_summary") is True:
        # a visit folder with no SUMMARY.md has no driver's record: its driver is owed (read_ingame_exit no_summary;
        # the Dispatch step's fence against a second launch is its own launch record, decide_ingame)
        ok_owed += ("no exit block",)
    if fresh_of and f.get("stage") == "blind_challenge":
        head, _, rest = text.partition("\n\n")
        text = "\n".join([head, ""] + fresh_cycle_text(f, fresh_of)) + "\n" + rest
    elif resume and f.get("stage") in ("blind_challenge", "in_game"):
        head, _, rest = text.partition("\n\n")
        text = "\n".join([head, ""] + resume_text(f, resume)) + "\n" + rest
    if f.get("stage") == "blind_challenge":
        if model not in JUDGE_MODELS:
            return 2, "REFUSED: a blind judge is a judging role; %s is below the floor (opus or fable)" % model, None
        if f.get("owed") not in ok_owed:
            return 2, "REFUSED: %s owes no blind cycle: cycle %s is %s (%s)" % (
                mod, f.get("cycle"), "recorded" if f.get("owed") != "blocked" else "blocked",
                "; ".join(f.get("blocked") or (f.get("exit") or {}).get("why") or [f.get("owed", UNM)])), None
    elif f.get("stage") == "in_game":
        if share:
            ok_owed = ("exit not met", "no exit block")
            if not share.get("checks"):
                return 2, "REFUSED: a share run of %s names no checks" % mod, None
            head, _, rest = text.partition("\n\n")
            text = "\n".join([head, ""] + share_lines(mod, f.get("visit"), list(share["checks"]), game,
                                                       list(share.get("beside") or []))) + "\n" + rest
        if model not in LIVE_MODELS:
            return 2, "REFUSED: a live driver runs on %s (Agent_Policy.md, rm-bridge); not %s" % (
                " or ".join(LIVE_MODELS), model), None
        if f.get("owed") not in ok_owed:
            return 2, "REFUSED: %s owes no in-game visit: visit %s is %s (%s)" % (
                mod, f.get("visit"), "recorded" if f.get("owed") != "blocked" else "blocked",
                "; ".join(f.get("blocked") or (f.get("exit") or {}).get("why") or [f.get("owed", UNM)])), None
        attempt = (env or {}).get("RM_ATTEMPT_ID")
        read, purpose = bridge or bridge_idle, "%s in-game acceptance visit %s" % (mod, f.get("visit"))
        if takes_game(read):
            go, why = read(purpose, seat, game=game,
                           **({"attempt": attempt} if attempt and _takes_kw(read, "attempt") else {}))
        else:
            go, why = read(purpose, seat) if game == "a" else (False, "this bridge reading cannot name %s" % _gn(game))
        if not go:
            return 2, "%s the bridge of %s is not takeable for %s's in-game visit %s: %s" % (
                WAIT_MARK, _gn(game), mod, f.get("visit"), why), None
        if far:
            repaired = repaired or {"state": "ok", "far": True}     # its driver repairs it there (far_repair_text)
        if repaired is not None:
            if repaired.get("state") != "ok":
                why = str(repaired.get("text") or UNM)
                return 2, why if why.startswith(WAIT_MARK) else (
                    "REFUSED: %s's in-game visit %s needed its game copy read or deployed first, and it failed: %s" % (
                        mod, f.get("visit"), why)), None
        else:
            why = _visit_repair(root, mod, f, game, seat, companion, deployed, game_ops, repair_lock)
            if why:
                return 2, why, None
        text = text.rstrip("\n") + "\n\n" + game_brief(game, f.get("full_list"))
        if far:
            text = text.rstrip("\n") + "\n" + far_repair_text(mod, game, f.get("visit")) + "\n"
    elif f.get("stage") != "offline_build":
        return 2, ("REFUSED: %s stands at %s; only an offline build, a blind challenge or an in-game acceptance "
                   "launches from here" % (mod, f.get("stage"))), None
    elif f.get("owed") != "build":
        return 2, "REFUSED: %s owes no build work (%s)" % (mod, f.get("owed")), None
    elif bars and set(bars) - set(f.get("refused_bars") or []):
        return 2, "REFUSED: the batch names bars %s is not refusing: %s" % (
            mod, ", ".join(sorted(set(bars) - set(f.get("refused_bars") or []))[:6])), None
    read = _twins_reader(runner, twins)
    if read is not None:
        got, why = read(os.path.basename(os.path.normpath(mod)), f.get("stage"), item)
        if got is None:
            return 2, ("REFUSED: could not read the detached run records, so a twin run of %s's %s cannot be ruled out: "
                       "%s" % (mod, f.get("stage"), why)), None
        if got and share:       # a share runs beside the visit's driver by design: only its own item twins it
            got = [x for x in got if x.get("item") == item]
        if got:
            return 2, ("REFUSED: %s's %s already has a live run: %s; launch again when it ends (or stop it)" % (
                mod, f.get("stage"), "; ".join("%s (stage %s, item %s)" % (x["unit"], x["stage"], x["item"])
                                               for x in got))), None
    if f.get("stage") == "offline_build":     # Stage 3 obeys mod_pipeline.build_provider; never start Claude under gemini/codex
        import maturation_dispatch as MD
        bp_ans = MD.read_build_provider()
        if not bp_ans.ok:
            return 2, ("REFUSED: mod_pipeline.build_provider could not be read (%s); not starting a Claude Stage 3 "
                       "builder" % bp_ans.cause), None
        bp_val = bp_ans.value if bp_ans.kind == "value" else None
        prov = MD.build_provider({"build_provider": bp_val}, mod)
        if prov != MD.DEFAULT_BUILD_PROVIDER:
            return 2, ("REFUSED: mod_pipeline.build_provider is %s; Stage 3 offline builds for %s go to %s as whole "
                       "jobs, not Claude\nREPAIR: send it as a %s whole job (the dispatcher tick does this itself: "
                       "maturation_dispatch.decide orders the route to %s); to build it on Claude instead: ./pipe set "
                       "mod_pipeline.build_provider claude --why \"...\"" % (prov, mod, prov, prov, prov)), None
        import mod_model as MM
        text = MM.with_fanout(text, model)
    if f.get("stage") == "blind_challenge" and not session:
        # Fresh blind cycles obey mod_pipeline.blind_provider; resuming a voided Claude judge session stays Claude.
        import maturation_dispatch as MD
        bl_ans = MD.read_blind_provider()
        if not bl_ans.ok:
            return 2, ("REFUSED: mod_pipeline.blind_provider could not be read (%s); not starting a Claude blind "
                       "judge" % bl_ans.cause), None
        bl_val = bl_ans.value if bl_ans.kind == "value" else None
        blprov = MD.blind_provider({"blind_provider": bl_val}, mod)
        if blprov != MD.DEFAULT_BUILD_PROVIDER:
            return 2, ("REFUSED: mod_pipeline.blind_provider is %s; blind cycles for %s go to %s as whole jobs, not "
                       "Claude\nREPAIR: send it as a %s whole job (the dispatcher tick does this itself: "
                       "maturation_dispatch.decide_blind orders the route to %s); to run it on Claude instead: "
                       "./pipe set mod_pipeline.blind_provider claude --why \"...\""
                       % (blprov, mod, blprov, blprov, blprov)), None
    if f.get("stage") == "in_game" and not session:
        # Fresh in-game visits obey mod_pipeline.in_game_provider; resuming a Claude session stays Claude.
        import maturation_dispatch as MD
        ig_ans = MD.read_in_game_provider()
        if not ig_ans.ok:
            return 2, ("REFUSED: mod_pipeline.in_game_provider could not be read (%s); not starting a Claude in-game "
                       "driver" % ig_ans.cause), None
        ig_val = ig_ans.value if ig_ans.kind == "value" else None
        igprov = MD.in_game_provider({"in_game_provider": ig_val}, mod)
        if igprov != MD.DEFAULT_BUILD_PROVIDER:
            return 2, ("REFUSED: mod_pipeline.in_game_provider is %s; in-game visits for %s go to %s as whole jobs "
                       "on Archmagi, not Claude\nREPAIR: let the dispatcher tick send it (maturation_dispatch."
                       "decide_ingame routes to %s); to run it on Claude instead: "
                       "./pipe set mod_pipeline.in_game_provider claude --why \"...\""
                       % (igprov, mod, igprov, igprov)), None
    if preface:
        text = preface.rstrip("\n") + "\n\n---\n\n" + text
    if reconcile:
        text = reconcile_text(mod, reconcile) + "\n" + text
    if session:
        text = (judge_resumed_text(f, session) if f.get("stage") == "blind_challenge" else
                resumed_text(mod, session)) + "\n" + text
    if unresumed:
        text = ("**You start fresh on %s's game machine, from the packet:** the holder session %s is a transcript of the "
                "machine that launched you, so it is not resumed. The ledger packet is your memory.\n\n" % (
                    mod, unresumed)) + text
    if far and f.get("stage") == "in_game":
        import game_names as GN
        if host and (GN.machine_key(host) or host) != far[0]:
            return 2, "REFUSED: an in-game visit on %s starts on its machine %s, never on %s" % (
                _gn(game), GN.show_machine(far[0]), GN.show_machine(host)), None
        host = far[0]
    elif host and f.get("stage") == "in_game":
        import game_names as GN
        return 2, "REFUSED: an in-game visit drives a game of this machine; it never starts on %s" % GN.show_machine(host), None
    path = os.path.join(brief_dir(), "%s-%d.md" % (mod, int(now_ts())))
    place, kept = None, []
    if host:
        def place(name, sealed_text):
            """The sealed file on the host; one that cannot be written there keeps the run here, sealed here."""
            import run_host
            got, why = (put_file or run_host.put_file)(host, name, sealed_text)
            if got:
                return got
            kept.append(why)
            local = os.path.join(os.path.dirname(path), name)
            with open(local, "w", encoding="utf-8") as fh:
                fh.write(sealed_text)
            return local
    text, sealed = seal_steward(text, path, expect=f.get("stage") == "blind_challenge", place=place)
    if text is None:
        return 2, sealed, None
    import game_names
    kept = ("stage_host: the run starts on this machine: its sealed section could not be written on %s (%s)\n" % (
        game_names.show_machine(host), kept[0])) if kept else ""
    host = None if kept else host
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    argv = [sys.executable, detached_helper_path(), "launch", "--by-program", "maturation", "--seat", seat, "--item", item, "--brief-file", path,
            "--model", model, "--budget-usd", "%g" % budget_usd] + (["--resume", session, "--planned-resume"] if session else []) + (
        # a run stopped by its spend cap gets detached_helper's own continuation, this many times (left_open_continue)
        ["--continue-on-cap", str(int(continue_on_cap))] if continue_on_cap else []) + (["--host", host] if host else [])
    env = dict(env or {}, RM_CONTROL_MOD=os.path.basename(os.path.normpath(mod)),
               **({"RM_CONTROL_STAGE": f["stage"]} if f.get("stage") else {}),
               **({"RM_CONTROL_ROLE": "builder"} if f.get("stage") == "offline_build" else {}))     # admission's scopes (control.py)
    for k, v in sorted((env or {}).items()):
        argv += ["--env", "%s=%s" % (k, v)]
    r = launcher(runner)(argv, capture_output=True, text=True, timeout=10800, stdin=subprocess.DEVNULL)  # budget: class=launch
    out = kept + ((r.stdout or "") + (r.stderr or "")).strip()
    m = re.search(r"^DETACHED (\S+)", r.stdout or "", re.M)
    return r.returncode, out, (m.group(1) if m and not r.returncode else None)


# ---- the blind challenge (Stages 4 and 5): brief, exit reading, launch ---------------------------------------------
#
# Item RIMMANDRAKE_BUILD_BLIND_CHALLENGE_LAUNCHER_FOUR_MODS_PARKED. Measured 2026-11-14 11:37 PM PST: four mods sat at the
# blind challenge with nothing running, because `next` said "launch: none at this stage" and `brief` wrote a Stage 3
# brief; the Conductor wrote four briefs by hand. This half writes what those hand briefs said, per mod, from the mod's
# own files, and reads the exit the pilot's FORMAT_NOTES.md proposes from the newest cycle record. The exit stays the
# steward's to confirm (spec Stages 4 and 5, Exit: PROPOSAL); this reading is evidence for that confirmation, never a move.

BLIND_DIR = "version/blind_challenge"
FORMAT_NOTES = "design/concepts/ExplosiveKnockback/version/blind_challenge/FORMAT_NOTES.md"
OFFLINE_PROVES = ("2", "4-5")       # FORMAT_NOTES: the offline bars are those proving at stage 2 or 4-5
JUDGE_MODELS = ("opus", "fable")    # a judging role: Agent_Policy.md forbids a cheaper tier
# RIMMANDRAKE_SEAL_STEWARD_SECTION_BLIND_JUDGE_READ_IT_FIRST (design/specs/2026-11-28-seal-steward-section/boundary.md):
# a detached run's launch line orders it to read its whole brief file, so the blind judge of FlowWorks cycle 5 read the
# sealed section before lane 1 (2026-11-27). At launch the section goes to its own file beside the brief, named in it.
SEAL_MARK = "## Steward's decisions (SEALED: read only after lane 1 is committed)"
SEAL_RULE = ("## Steward's decisions (SEALED)", "",
             "The Conductor's decisions as steward for this cycle are in `%s`. They are not in this brief, so that "
             "reading this whole brief keeps you blind. Open that file only after lane 1 is committed; then read it "
             "whole, before lane 2.")


def seal_steward(text, brief_path, expect, place=None):
    """-> (handed text, sealed text or None), or (None, refusal). The sealed section, from its marker (and the `---`
    rule just before it) to the end, is cut from the text and written to <brief_path>.sealed.md; the handed text ends
    with SEAL_RULE naming that file. No marker: unchanged when none is expected; a refusal naming the marker when one
    is (expect: the blind challenge, whose brief always carries it). place(name, sealed) -> path: the run starts on
    another host, so place writes the file where the run will read it, and the rule names that path."""
    i = text.rfind(SEAL_MARK)      # the last: the section ends the stage's brief; a prepended packet may quote it
    if i < 0:
        if expect:
            return None, ("REFUSED: the blind judge's brief has no sealed section marker `%s`, so its Steward's decisions "
                          "cannot be kept out of the brief file; nothing launched (fix blind_brief_text)" % SEAL_MARK)
        return text, None
    head, sealed = text[:i].rstrip("\n"), text[i:]
    if head.endswith("\n---"):
        head = head[:-len("\n---")]
    sp = brief_path + ".sealed.md"
    if place:
        sp = place(os.path.basename(sp), sealed)
    else:
        with open(sp, "w", encoding="utf-8") as fh:
            fh.write(sealed)
    handed = head.rstrip("\n") + "\n\n---\n\n" + "\n".join(SEAL_RULE) % sp + "\n"
    return handed, sealed


BLIND_DEFAULT = ("No Conductor decisions are written for this cycle, so the standing default holds: judge every bar as "
                 "locked, fix each Problem in place red first, write every bar or criterion you believe wrong up as "
                 "NOTED_FOR_CONDUCTOR, and build no verdict on it. Nothing here asks you to change a bar, its wording, "
                 "the Design Version or the stage.")
EXIT_KEYS = ("offline_bars", "problems_open", "exit_met")
LANE1_AFTER_FIX = "lane2/lane1_rows_after_fix.jsonl"   # lane 1 rerun at the fix sha, same rows; lane1_rows.jsonl stays blind


def cycle_numbers(root, mod):
    d = os.path.join(mod_dir(root, mod), BLIND_DIR)
    out = []
    for f in os.listdir(d) if os.path.isdir(d) else []:
        m = re.match(r"cycle_(\d+)$", f)
        if m and os.path.isdir(os.path.join(d, f)):
            out.append(int(m.group(1)))
    return sorted(out)


def offline_bars(tt):
    """-> [(bar id, [deciders])] for the bars that prove offline (proves_at 2 or 4-5)."""
    out = []
    for b in (tt or {}).get("bars") or []:
        if isinstance(b, dict) and str(b.get("proves_at")) in OFFLINE_PROVES:
            out.append((b.get("id", "?"), list(b.get("offline_decides") or b.get("decides") or [])))
    return out


# ---- one blind round per version, new tests only -------------------------------------------------------------------
# RIMMANDRAKE_TRIM_BLIND_CHALLENGE_ONE_ROUND_NEW_TESTS_ONLY (design/specs/2026-11-30-one-blind-round-new-tests/
# boundary.md). His card of 11:58 PM PST 2026-11-29: "One round, new tests only (Recommended)". Each version gets one
# round; the round challenges the checks of the bars that are new or changed since the previous version's pass tag
# (every bar for a first version). A failure to read the previous version narrows nothing.
WORD_KEYS = ("experience", "text", "statement", "criterion", "what")    # where a bar's words sit on its source node
# `what`: a record.json inventory node (ExplosiveKnockback 0.3.0, 2026-12-06: without it 43 bars reached the blind judge
# as their bare id, and the round missed two bars whose words changed)
TEST_SIG_KEYS = ("kind", "stage", "file", "command", "reads")   # what makes a check the same check


def _tag_show(rev, path):
    """-> the text of path at rev in this repo, or raises OSError naming why. A selftest replaces it."""
    import time_budget      # the call class: a hang guard, never a speed bar
    r = subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (rev, path)], capture_output=True, text=True,
                       timeout=time_budget.CALL_S)
    if r.returncode != 0:
        raise OSError("git show %s:%s: %s" % (rev, path, (r.stderr or "").strip() or "rc %d" % r.returncode))
    return r.stdout


def _node_words(doc, bid):
    """-> the words of the node whose id is bid in a bar source (tree.json leaves, record.json inventory), or None."""
    todo = [doc]
    while todo:
        o = todo.pop()
        if isinstance(o, dict):
            if o.get("id") == bid:
                for k in WORD_KEYS:
                    if isinstance(o.get(k), str):
                        return o[k].strip()
                return None
            todo.extend(o.values())
        elif isinstance(o, list):
            todo.extend(o)
    return None


def _sources(b):
    return [s.strip() for s in str((b or {}).get("source") or "").split("+") if s.strip()]


def _test_sig(t):
    t = t if isinstance(t, dict) else {}
    return json.dumps({k: t.get(k) for k in TEST_SIG_KEYS}, sort_keys=True, default=str)


def round_scope(root, mod, tt=None, rec=None):
    """-> {"first", "previous", "tag", "in": [bar ids], "out": [bar ids], "why": {bar: reason}, "could_not_look"}: the
    bars whose checks the version's one blind round challenges. A first version (no seeded.from_version): every bar. A
    next version: a bar absent from the previous version's table, whose words changed, whose proves_at or deciders
    changed, or one of whose deciders is new or changed (TEST_SIG_KEYS). The previous table unreadable: every bar, and
    could_not_look names why."""
    if tt is None:
        tt, _ = read_json(root, mod, "version/test_table.json")
    if rec is None:
        rec = load(root, mod) or {}
    bars = [b for b in (tt or {}).get("bars") or [] if isinstance(b, dict) and b.get("id")]
    tests = (tt or {}).get("tests") or {}
    prev = ((rec or {}).get("seeded") or {}).get("from_version")
    if prev == UNM:
        prev = None
    out = {"first": not prev, "previous": prev, "tag": PASS_TAG % (mod, prev) if prev else None, "in": [], "out": [],
           "why": {}, "could_not_look": None}

    def every(reason):
        out["in"], out["out"] = [b["id"] for b in bars], []
        out["why"] = {b["id"]: reason for b in bars}
        return out
    if not prev:
        return every("first version: every bar is new")
    base = "design/concepts/%s/" % mod
    try:
        ptt = json.loads(_tag_show(out["tag"], base + "version/test_table.json"))
        if not isinstance(ptt, dict):
            raise ValueError("the previous test table is not an object")
    except (OSError, ValueError) as e:
        out["could_not_look"] = "%s: %s" % (type(e).__name__, e)
        return every("the previous version's table could not be read (%s): every bar is challenged"
                     % out["could_not_look"])
    pbars = {b["id"]: b for b in ptt.get("bars") or [] if isinstance(b, dict) and b.get("id")}
    ptests = ptt.get("tests") or {}
    docs = {}

    def doc(where, name):
        k = (where, name)
        if k not in docs:
            try:
                txt = _tag_show(out["tag"], base + name) if where == "prev" else read_text(root, mod, name)
                docs[k] = json.loads(txt) if txt else None
            except (OSError, ValueError):
                docs[k] = None
        return docs[k]
    for b in bars:
        bid, pb = b["id"], pbars.get(b["id"])
        why = None
        if pb is None:
            why = "new in %s (absent from %s)" % ((rec or {}).get("version") or "this version", prev)
        else:
            for s in sorted(set(_sources(b)) | set(_sources(pb))):
                now_w, was_w = _node_words(doc("now", s), bid), _node_words(doc("prev", s), bid)
                if now_w != was_w:
                    why = "its words in %s changed since %s" % (s, prev) if now_w and was_w else (
                        "its words in %s could not be compared with %s's" % (s, prev))
                    break
            if why is None and (str(b.get("proves_at")) != str(pb.get("proves_at"))
                                or sorted(map(str, b.get("decides") or [])) != sorted(map(str, pb.get("decides") or []))
                                or sorted(map(str, b.get("offline_decides") or []))
                                != sorted(map(str, pb.get("offline_decides") or []))):
                why = "its stage or deciders changed since %s" % prev
            if why is None:
                for t in sorted(set(map(str, (b.get("decides") or []) + (b.get("offline_decides") or [])))):
                    if t not in ptests:
                        why = "its check %s is new since %s" % (t, prev)
                        break
                    if _test_sig(tests.get(t)) != _test_sig(ptests.get(t)):
                        why = "its check %s changed since %s" % (t, prev)
                        break
        if why:
            out["in"].append(bid)
            out["why"][bid] = why
        else:
            out["out"].append(bid)
    return out


def scoped_offline_bars(tt, scope):
    """-> offline_bars(tt) less the bars the round's scope leaves out."""
    keep = set((scope or {}).get("in") or [])
    return [x for x in offline_bars(tt) if scope is None or x[0] in keep]


def left_blind_forward(rec):
    """-> the newest move of this version out of the blind challenge forward (to in_game), or None: the version's
    one round is done."""
    ms = [m for m in (rec or {}).get("moves") or [] if m.get("from") == "blind_challenge" and m.get("to") == "in_game"]
    return ms[-1] if ms else None


def no_round_why(root, mod, rec, tt=None):
    """-> why a move into the blind challenge from another stage opens no round, or None when it opens one: the
    version's round is done (it left the stage forward once), or the version's scope holds no bar."""
    done = left_blind_forward(rec)
    if done:
        n = ((rec or {}).get("cycles") or {}).get("total") or 0
        return ("the version's blind round is complete (cycle %d; the stage was left forward at %s): a re-entry opens "
                "no new round (his card of 2026-11-29, one round per version)" % (n, done.get("at")))
    sc = round_scope(root, mod, tt, rec)
    if not sc["first"] and not sc["could_not_look"] and not sc["in"]:
        return ("no bar is new or changed since %s (%s): the version's round has no check to challenge"
                % (sc["previous"], sc["tag"]))
    return None


def round_not_opened(rec):
    """-> the newest move into the blind challenge's round_not_opened text when that move opened no round, else None."""
    ms = [m for m in (rec or {}).get("moves") or [] if m.get("to") == "blind_challenge"]
    return ms[-1].get("round_not_opened") if ms else None


def _jsonl(path):
    """-> list of rows, or None when the file is absent. A line that is not JSON is kept as {"_bad": line}."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = [x for x in f.read().splitlines() if x.strip()]
    except OSError:
        return None
    out = []
    for x in lines:
        try:
            out.append(json.loads(x))
        except ValueError:
            out.append({"_bad": x[:120]})  # cut-ok: in-memory marker of a bad line
    return out


def _rcs(v):
    """-> the rcs of a fixes.jsonl `red` or `green`: one run {`rc`: n or [n, ...]} or a list of runs, one rc each (a run
    with no rc counts as None, so a green list with one unrecorded run is not green)."""
    if isinstance(v, list):
        return [c for x in v for c in (_rcs(x) if isinstance(x, dict) and "rc" in x else [None])]
    v = v.get("rc") if isinstance(v, dict) else None
    return v if isinstance(v, list) else [v] if v is not None else []


# a fixes.jsonl command naming a stand-in for a path (`<parent Source>`, `<copy with Flame 0.7>`) cannot be rerun
PLACEHOLDER = re.compile(r"<[A-Za-z][\w .,/-]*>")


def fault_class(x):
    """-> a faults.json record's class: `class`, or `cls` (FlowWorks cycle 1 wrote it so); '' when neither is set."""
    return str(x.get("class") or x.get("cls") or "")


def _polish_rows(faults, ids):
    """-> {lane-1 row id: Polish fault id} for each row of ids that a Polish fault names in its `evidence`."""
    out = {}
    for x in faults:
        if isinstance(x, dict) and fault_class(x).startswith("Polish"):
            ev = " ".join(str(e) for e in (x.get("evidence") if isinstance(x.get("evidence"), list) else [x.get("evidence")]))
            for i in ids:
                if i not in out and re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(str(i)), ev):
                    out[i] = x.get("id", "?")
    return out


def _cmds(fx):
    """-> every command string of a fixes.jsonl row's red and green runs (`cmd`, or the older `command`)."""
    out = []
    for side in ("red", "green"):
        v = fx.get(side)
        for run in v if isinstance(v, list) else [v]:
            if isinstance(run, dict):
                out += [str(run[k]) for k in ("cmd", "command") if run.get(k)]
    return out


def _side_cmds(fx, side):
    """-> True when every run of a fixes.jsonl row's red or green side names its command (`cmd` or `command`)."""
    v = fx.get(side)
    runs = [r for r in (v if isinstance(v, list) else [v]) if r is not None]
    return bool(runs) and all(isinstance(r, dict) and any(str(r.get(k) or "").strip() for k in ("cmd", "command"))
                              for r in runs)


LANE1_OK = ("PASS", "INFO")


def _lane1_deferred(r, tt, named=None):
    """A lane-1 row the blind exit defers to Stage 6 (not a pass, not a block): a `not_kernel` UNSETTLED row naming at
    least one bar, every one of them in the test table and proving outside OFFLINE_PROVES. The blind brief asks lane 1 to
    write a game-side bar this way; it proves live through its stage-6 checks (ingame_debts carries it there). A row
    naming an offline bar, or a bar the table does not hold, still blocks (RIMMANDRAKE_DEFER_BLIND_EXIT_STAGE_SIX_ROWS_
    NEVER_OFFLINE; the loophole ef6a38dbb6 closed stays closed). named ({bar: [item ids]}, a game-only move's bars that
    its items name) also defers an offline bar that a named game-only item carries to Stage 6."""
    if not isinstance(r, dict) or "_bad" in r or str(r.get("kind", "")).lower() != "not_kernel" or \
            str(r.get("verdict", "")).upper() != "UNSETTLED":
        return False
    at = {b.get("id"): str(b.get("proves_at")) for b in (tt or {}).get("bars") or [] if isinstance(b, dict)}
    bars = _split_bars(r.get("bars"))
    return bool(bars) and all(b in at and (at[b] not in OFFLINE_PROVES or bool((named or {}).get(b))) for b in bars)


def _planted_caught(r):
    """A planted_results.jsonl row caught its fault: `caught` true at the top, on any suite/result, or by deciders/lane 1."""
    if any(r.get(k) is True for k in ("caught", "caught_by_deciders", "caught_by_lane1")):
        return True
    for k in ("results", "suites"):
        v = r.get(k)
        if isinstance(v, dict) and any(isinstance(x, dict) and x.get("caught") is True for x in v.values()):
            return True
    return False


def _is_baseline(r):
    return "baseline" in r or str(r.get("id", "")).lower() == "baseline"


def exit_block(summary):
    """-> ({key: value} for the keys found in the SUMMARY.md Exit section, or None when it has no Exit heading)."""
    lines = (summary or "").split("\n")
    start = next((i for i, ln in enumerate(lines) if re.match(r"^##\s+Exit\b", ln)), None)
    if start is None:
        return None
    end = next((j for j in range(start + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    sec = "\n".join(lines[start + 1:end])
    got = {}
    m = re.search(r"offline_bars\s*[:=]\s*\{([^}]*)\}", sec)
    if m:
        got["offline_bars"] = {k: v.lower() for k, v in re.findall(
            r"[`\"']?([A-Za-z0-9_]+)[`\"']?\s*:\s*[`\"']?(green|red|GREEN|RED)\b", m.group(1))}
    m = re.search(r"problems_open\s*[:=]\s*`?(\d+)", sec)
    if m:
        got["problems_open"] = int(m.group(1))
    m = re.search(r"problems_later_stage\s*[:=]\s*`?(\d+)", sec)
    if m:
        got["problems_later_stage"] = int(m.group(1))
    m = re.search(r"exit_met\s*[:=]\s*`?(true|false)\b", sec, re.I)
    if m:
        got["exit_met"] = m.group(1).lower() == "true"
    return got


JUDGE_SAYS_FALSE = "the judge's block says exit_met false"
AGAINST_WRONG = ("check", "scene")
LATER_STAGE_CLASS = "Problem_stage6"
LATER_STAGE_CLASSES = ("problem_stage6", "problem (stage 6)", "problem_later_stage")
LATER_STAGE_VALUES = ("6", "stage 6", "stage6", "in_game")
HIS_WALK_CLASS = "HIS_WALK"
HIS_WALK_STAGES = ("8", "stage 8", "stage8", "his_walk")


def _fault_bars(x):
    """-> unique bar ids named on a faults.json record (from both `bars` and `bar`, preserving order)."""
    out = []
    for raw in (x.get("bars"), x.get("bar")):
        for b in _split_bars(raw):
            if b not in out:
                out.append(b)
    return out


def _is_later_stage_marked(x):
    """-> True when faults.json record x is marked as a Problem decided at a later stage (Stage 6)."""
    if not isinstance(x, dict):
        return False
    cls = fault_class(x).strip().lower()
    if cls in LATER_STAGE_CLASSES:
        return True
    return cls.startswith("problem") and str(x.get("decided_at") or "").strip().lower() in LATER_STAGE_VALUES


def _open_ledger_ids(root, ids):
    """-> (set of open item ids among ids, error or None). An unreadable ledger returns (None, why), never empty."""
    want = [str(i).strip() for i in ids if ITEM_RE.match(str(i or "").strip())]
    if not want:
        return set(), None
    try:
        return {x["id"] for x in ledger_items_caused_by(root, [], named=want)}, None
    except (OSError, ValueError) as e:
        return None, "%s: %s" % (type(e).__name__, e)


def later_stage_problem(root, x, tt, open_items=None, ledger_err=None):
    """-> (True, info) when open Problem x can only be decided at Stage 6 and carries a named open ledger item (and
    `plant` when against check or scene), else (False, why). Every bar x names must exist in test_table.json and prove
    outside OFFLINE_PROVES, and any check x names must not be offline (owner 2026-12-06,
    RIMMANDRAKE_FIX_BLIND_EXIT_COUNTS_LATER_STAGE_PROBLEM_AS_OPEN)."""
    at = {b.get("id"): str(b.get("proves_at")) for b in (tt or {}).get("bars") or [] if isinstance(b, dict) and b.get("id")}
    bars = _fault_bars(x)
    if not bars:
        return False, "names no bar, so whether the offline round can decide it is unknown"
    unknown = [b for b in bars if b not in at]
    if unknown:
        return False, "bar(s) %s are not in version/test_table.json" % ", ".join(unknown)
    off = [b for b in bars if at[b] in OFFLINE_PROVES]
    if off:
        return False, "bar(s) %s prove offline (%s), so the offline round can decide it" % (
            ", ".join(off), ", ".join(sorted({at[b] for b in off})))
    tests = (tt or {}).get("tests") or {}
    named_checks = []
    for key in ("check", "checks", "test", "tests"):
        for cid in _split_bars(x.get(key)):
            if cid not in named_checks:
                named_checks.append(cid)
    for cid in named_checks:
        t = tests.get(cid)
        if isinstance(t, dict) and (str(t.get("kind") or "").lower() == "offline"
                                    or str(t.get("stage") or "") in OFFLINE_PROVES):
            return False, "check %s is an offline check, so the offline round can decide it" % cid
    item = str(x.get("item") or "").strip()
    if not ITEM_RE.match(item):
        return False, "names no rimflow item (`item`: %r)" % (item or None)
    if open_items is None and ledger_err is None:
        open_items, ledger_err = _open_ledger_ids(root, [item])
    if ledger_err is not None:
        return False, "the ledger could not be read to verify item %s (%s)" % (item, ledger_err)
    if item not in open_items:
        return False, "named item %s is not an open item on the ledger" % item
    plant = str(x.get("plant") or "").strip()
    if str(x.get("against") or "").strip().lower() in AGAINST_WRONG and not plant:
        return False, "against %s with no `plant` naming the fault Stage 6 must plant to show it both ways" % x.get("against")
    return True, {"id": x.get("id", "?"), "item": item, "plant": plant or None, "bars": bars,
                  "against": x.get("against"), "decided_at": "6"}


def _commit_paths(root, sha):
    """-> a probe_result answer: the paths commit sha changed (value), none (empty), or could_not_look naming why."""
    import probe_result as PR
    try:
        p = subprocess.run(["git", "-C", root, "diff-tree", "--no-commit-id", "--name-only", "-r", str(sha)],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return PR.could_not_look("git diff-tree %s: %s" % (sha, e))
    if p.returncode != 0:
        return PR.could_not_look("git diff-tree %s exited %d: %s" % (sha, p.returncode, p.stderr.strip()))
    paths = [x for x in p.stdout.split("\n") if x.strip()]
    return PR.value(paths) if paths else PR.empty()


EDIT_KEYS = ("edited", "tests_edited")      # the brief names no shape; both keys are on disk (EK cycle 6 wrote the second)


def edit_rows(te):
    """-> the edits list of a tests_edited.json: a list, or a dict's "edited" or "tests_edited" list; None when it holds
    none. Reading either key is the fault-of-form rule: a shape the brief never fixed is read, never refused
    (RIMMANDRAKE_READ_TESTS_EDITED_KEY_JUDGE_NAMED_ITS_OWN)."""
    if isinstance(te, list):
        return te
    if isinstance(te, dict):
        for k in EDIT_KEYS:
            if isinstance(te.get(k), list):
                return te[k]
    return None


def _edited_paths(te):
    rows = edit_rows(te)
    return {str(x.get("path") if isinstance(x, dict) else x) for x in rows or [] if x}


def check_repair(root, x, fx, edited):
    """-> (True, None) when FIXED Problem x is a wrong check or scene repaired, not a mod fix: `against` check or scene,
    its fixes.jsonl row fx names its `plant` (red: the repaired check on that plant; green: on the real build; read_exit
    checks the rcs), and the fix commit changes only paths in tests_edited.json or the cycle's record. Else (False, why):
    a mod fix, which owes one fresh reader. A commit git cannot read counts as a mod fix, and why names the cause
    (owner, 2026-11-20, RIMMANDRAKE_ENACT_WRONG_CHECK_FIXED_IN_SITTING_NOT_RETURNED)."""
    if str(x.get("against", "")).lower() not in AGAINST_WRONG:
        return False, "against %s, not check or scene" % (x.get("against") or "nothing")
    if not isinstance(fx, dict) or not str(fx.get("plant") or "").strip():
        return False, "its fixes.jsonl row names no plant"
    sha = fx.get("sha") or (str(x.get("status", "")).split() + [""])[1]
    if not sha:
        return False, "no fix sha"
    paths = _commit_paths(root, sha)
    if not paths.ok:
        return False, str(paths)
    if not paths:
        return False, "commit %s changed no file" % sha
    rec = "design/concepts/%s/%s/" % (x.get("_mod", ""), BLIND_DIR)
    other = [p for p in paths if p not in edited and not p.startswith(rec)]
    return (False, "commit %s changes %s, not in tests_edited.json" % (sha, ", ".join(other[:3]))) if other else (True,
                                                                                                                  None)


def read_exit(root, mod, n, tt=None, game_only_bars=None, scope=None, *, verdict_root=None):
    """-> {cycle, state, why[], claimed, checks}: the program's reading of cycle n's exit (_read_exit). When the
    Conductor asserted the Blind challenge card and the assertion stands on the commit now (conductor_assert.standing),
    a reading that is not met reads met with the assertion's words, and the reading it overrules is kept as `overruled`
    (the user, 2026-12-10: "overruling the judge and the testing scenarios")."""
    out = _read_exit(root, mod, n, tt, game_only_bars, scope, verdict_root=verdict_root)
    if out.get("state") == "met":
        return out
    try:
        a = CA.standing(root, mod, "blind_challenge", CA.commit_now(root), tt=tt)
    except Exception:   # noqa: BLE001  an assertion that cannot be read stands for nothing: the reading stays
        a = None
    if a:
        out["overruled"] = {"state": out.get("state"), "why": list(out.get("why") or [])}
        out.update(state="met", asserted=CA.words(a), why=["the Blind challenge card is %s; the reading it overrules: "
                                                         "%s: %s" % (CA.words(a), out["overruled"]["state"],
                                                                     "; ".join(out["overruled"]["why"]) or "none")])
    return out


def _read_exit(root, mod, n, tt=None, game_only_bars=None, scope=None, *, verdict_root=None):
    """-> {cycle, state, why[], claimed, checks}: the program's reading of cycle n's exit.

    state: absent (no cycle_n folder) | no_exit_block (no Exit block with the three keys yet: a cycle in progress, or
    one that ended without writing it) | met | not_met. met needs the judge's block to say exit_met true AND every file
    check of FORMAT_NOTES to agree: each offline bar green in the block and each of its deciders PASS on the cycle's own
    rerun (reruns_after_fix.jsonl rows over reruns.jsonl), no Problem whose status is not FIXED, a fixes.jsonl row for
    each FIXED Problem shown red (an rc non-zero) then green (every rc zero), no FAIL row in lane 1, tests_edited.json
    present, and the planted-fault results ending tree_clean_after true. A lane-1 FAIL (recorded blind, before the
    fixes) clears only when LANE1_AFTER_FIX has no FAIL and shows it PASS, or when a Polish fault names that row in its
    evidence (Polish is not part of passing; the reading prints each such row for the steward to confirm). Every fault
    must carry a class, Problem or Polish: an unclassed one could hide an open Problem. Any doubt reads not_met. A
    FIXED Problem that is a check repair (check_repair) owes nothing more; a FIXED mod Problem owes one fresh reader's
    sound review in lane2/fix_reviews.jsonl (review_sound), and with every review sound and every other file check
    agreeing, a judge's exit_met false is read as that owed reader (owner, 2026-11-20).

    game_only_bars ({bar: [item ids]}): given only for a game-only move whose `game_only` clause passed. Then two
    things do not count, and nothing else changes: a lane-1 not_kernel UNSETTLED row whose every bar a named game-only
    item carries (_lane1_deferred), and the fresh reader owed only for the cycle's own FIXED Problems (with every
    file check agreeing, the judge's exit_met false is that owed reader). An unfixed Problem, any other file check, or a
    judge's false in a cycle that fixed nothing still reads not_met (RIMMANDRAKE_UNBLOCK_GAME_ONLY_ADVANCE_AT_BLIND_EXIT).

    scope (round_scope; read here when not given): only the offline bars in the version's round scope are checked, the
    one round, new tests only (RIMMANDRAKE_TRIM_BLIND_CHALLENGE_ONE_ROUND_NEW_TESTS_ONLY)."""
    if tt is None:
        tt, _ = read_json(root, mod, "version/test_table.json")
    if scope is None:
        scope = round_scope(root, mod, tt)
    base = "%s/cycle_%d" % (BLIND_DIR, n)
    d = os.path.join(mod_dir(root, mod), base)
    out = {"cycle": n, "record": rel(mod, base), "why": [], "checks": {}}
    if not os.path.isdir(d):
        out["state"] = "absent"
        return out
    summary_text = read_text(root, mod, base + "/SUMMARY.md")
    blk = exit_block(summary_text)
    out["claimed"] = blk
    if not blk or not all(k in blk for k in EXIT_KEYS):
        out["state"] = "no_exit_block"
        out["why"].append("%s/SUMMARY.md has no Exit block with offline_bars, problems_open and exit_met%s" % (
            rel(mod, base), "" if blk is None else " (found: %s)" % (", ".join(sorted(blk)) or "none")))
        return out
    why = out["why"]
    if not blk["exit_met"]:
        why.append(JUDGE_SAYS_FALSE)
    bars = scoped_offline_bars(tt, scope)
    out["checks"]["round_scope"] = {"in": len(scope["in"]), "out": len(scope["out"]), "previous": scope["previous"],
                                    "could_not_look": scope["could_not_look"]}
    # zero offline bars is a locked table whose every bar proves live (Graffiti 0.1.0): "every offline bar green" holds
    # with nothing to rerun, and the exit rests on the Problems and the file checks below. It was a block, so such a
    # version could never leave the stage (RIMMANDRAKE_PASS_BLIND_EXIT_ZERO_OFFLINE_BARS_GRAFFITI_STUCK)
    out["checks"]["offline_bars"] = len(bars)
    for b, _ in bars:
        v = blk["offline_bars"].get(b)
        if v != "green":
            why.append("offline bar %s reads %s in the block" % (b, v or "nothing (left out)"))
    reruns = {}
    rr = _jsonl(os.path.join(d, "lane2", "reruns.jsonl"))
    if rr is None:
        why.append("lane2/reruns.jsonl is missing")
    for r in (rr or []) + (_jsonl(os.path.join(d, "lane2", "reruns_after_fix.jsonl")) or []):
        t = r.get("test") or r.get("id")
        if t:
            v = str(r.get("result", "")).upper()
            # a PASS counts only with its run: the command rerun and its rc 0 (a bare "result" is the worker's word)
            if v == "PASS" and not str(r.get("command") or r.get("cmd") or "").strip():
                v = "PASS with no command"
            elif v == "PASS" and not (r.get("rc") == 0 and not isinstance(r.get("rc"), bool)):
                v = "PASS with rc %s (a rerun PASS needs its rc 0)" % r.get("rc", "unrecorded")
            reruns[t] = v
    tests = (tt or {}).get("tests") or {}
    judged_commit = None
    if isinstance(summary_text, str):
        first_line = summary_text.splitlines()[:1]
        m_jc = re.fullmatch(r"Judged commit: ([0-9a-f]{40})", first_line[0]) if first_line else None
        if m_jc:
            judged_commit = m_jc.group(1)
    prior_passed = None
    used_prior = set()
    for b, deciders in bars:
        missing = [t for t in deciders if reruns.get(t) != "PASS"]
        if missing and judged_commit and all(t not in reruns for t in missing):
            if prior_passed is None:
                import judge_beside as JB
                prior_passed = JB.prior_blind_passed_bars(verdict_root or root, mod, judged_commit, tt)
            if b in prior_passed:
                used_prior.add(b)
                continue
        for t in missing:
            x = tests.get(t) if isinstance(tests.get(t), dict) else {}
            why.append("decider %s of offline bar %s %s on this cycle's rerun%s" % (
                t, b, ("reads " + reruns[t]) if t in reruns else "has no row",
                "; it is a record with no command to rerun: give it one in test_table.json (a check that the "
                "record is still there, unchanged: rimflow/record_check.py), then rerun it" if x.get("kind") == "record"
                and not x.get("command") else ""))
    if used_prior:
        out["checks"]["prior_look_passed_bars"] = sorted(used_prior)
    fj, ferr = read_json(root, mod, base + "/lane2/faults.json")
    faults = (fj.get("faults") if isinstance(fj, dict) else fj) if fj is not None else None
    if not isinstance(faults, list):
        why.append("lane2/faults.json: %s" % (ferr or "no faults list"))
        faults = []
    fixes = {}
    for r in _jsonl(os.path.join(d, "lane2", "fixes.jsonl")) or []:
        if r.get("fault"):
            fixes[r["fault"]] = r
    unclassed = [x.get("id", "?") if isinstance(x, dict) else repr(x)[:40] for x in faults
                 if not (isinstance(x, dict) and re.match(r"(Problem|Polish)", fault_class(x)))]
    if unclassed:
        why.append("%d fault(s) in lane2/faults.json have no class Problem or Polish: %s (an unclassed fault is never "
                   "counted, so it could hide an open Problem)" % (len(unclassed), ", ".join(unclassed[:8])))
    problems = [x for x in faults if isinstance(x, dict) and fault_class(x).startswith("Problem")]
    not_fixed = [x for x in problems if not str(x.get("status", "")).startswith("FIXED")]
    ls_cands = [str(x.get("item") or "").strip() for x in not_fixed if _is_later_stage_marked(x)]
    ls_open, ls_err = _open_ledger_ids(root, ls_cands) if ls_cands else (set(), None)
    open_, later_stage = [], []
    for x in not_fixed:
        if _is_later_stage_marked(x):
            ok_ls, res_ls = later_stage_problem(root, x, tt, open_items=ls_open, ledger_err=ls_err)
            if ok_ls:
                later_stage.append(res_ls)
            else:
                open_.append(x.get("id", "?"))
                why.append("Problem %s marked later-stage cannot defer to Stage 6 (%s)" % (x.get("id", "?"), res_ls))
        else:
            open_.append(x.get("id", "?"))
    out["checks"]["problems_open"] = len(open_)
    if later_stage:
        out["checks"]["problems_later_stage"] = later_stage
    if open_:
        why.append("%d Problem(s) not FIXED: %s" % (len(open_), ", ".join(open_)))
    if blk["problems_open"] != len(open_):
        why.append("the block says problems_open %d; faults.json has %d" % (blk["problems_open"], len(open_)))
    if "problems_later_stage" in blk and blk["problems_later_stage"] != len(later_stage):
        why.append("the block says problems_later_stage %d; faults.json has %d" % (
            blk["problems_later_stage"], len(later_stage)))
    for x in problems:
        if str(x.get("status", "")).startswith("FIXED"):
            fx = fixes.get(x.get("id"))
            red, green = _rcs((fx or {}).get("red")), _rcs((fx or {}).get("green"))
            if not fx or not any(isinstance(c, int) and c != 0 for c in red) or not green or any(c != 0 for c in green):
                inverted = bool(red) and bool(green) and all(c == 0 for c in red) and all(
                    isinstance(c, int) and c != 0 for c in green)
                why.append("FIXED Problem %s has no fixes.jsonl row shown red (an rc non-zero) then green (rc 0)%s"
                           % (x.get("id"), "; its row is inverted (red rc 0, green rc non-zero: a check whose rc 0 is "
                              "the failure): rerun it on the parent and the fix as a test whose rc 0 means the fix "
                              "holds (for a test that must catch a planted fault: the catching run, rc 0 when caught)"
                              if inverted else ""))
            elif not _side_cmds(fx, "red") or not _side_cmds(fx, "green"):
                why.append("FIXED Problem %s: its fixes.jsonl row names no command for its %s run(s) (an rc with no "
                           "command cannot be rerun)" % (x.get("id"), " and ".join(
                               k for k in ("red", "green") if not _side_cmds(fx, k))))
            else:
                held = sorted({m for c in _cmds(fx) for m in PLACEHOLDER.findall(c)})
                if held:
                    why.append("FIXED Problem %s: its fixes.jsonl command holds the placeholder %s, not a rerunnable "
                               "record: name the path and run it at both shas" % (x.get("id"), ", ".join(held)))
    l1 = _jsonl(os.path.join(d, "lane1", "lane1_rows.jsonl"))
    if l1 is None:
        why.append("lane1/lane1_rows.jsonl is missing")
    if l1 is not None and not l1:
        why.append("lane1/lane1_rows.jsonl has no rows (lane 1 judged nothing)")
    # UNSETTLED (or any verdict but PASS and INFO) is not a pass: it clears the way a FAIL does, except a not_kernel row
    # on Stage-6-or-later bars only, which is deferred to Stage 6 (_lane1_deferred)
    named = game_only_bars or {}
    deferred = sorted({r.get("id", "?") for r in l1 or [] if _lane1_deferred(r, tt, named)})
    fails = [r.get("id", "?") for r in l1 or [] if (str(r.get("verdict", "")).upper() not in LANE1_OK or "_bad" in r)
             and not _lane1_deferred(r, tt, named)]
    by_item = {r.get("id", "?"): sorted({i for b in _split_bars(r.get("bars")) for i in named.get(b) or ()})
               for r in l1 or [] if _lane1_deferred(r, tt, named) and not _lane1_deferred(r, tt)}
    if deferred:
        out["checks"]["lane1_deferred_to_stage6"] = deferred
    if by_item:
        out["checks"]["lane1_deferred_to_game_only_items"] = by_item
    if l1 and not fails:
        out["checks"]["lane1_fail_cleared_after_fix"] = True     # nothing to clear: no row blocks
    if fails:
        # lane 1 is recorded blind, before the fixes, and stays as recorded: a FAIL there is how a Problem is found. It
        # clears only when lane 1 rerun after the fixes (LANE1_AFTER_FIX) has no FAIL and shows each of those rows PASS.
        after = _jsonl(os.path.join(d, LANE1_AFTER_FIX))
        bad_after = [r.get("id", "?") for r in after or [] if (str(r.get("verdict", "")).upper() not in LANE1_OK
                     or "_bad" in r) and not _lane1_deferred(r, tt, named)]
        passed = {r.get("id") for r in after or [] if str(r.get("verdict", "")).upper() == "PASS"}
        # a FAIL a Polish fault owns is not passing's; a row that PASSes after the fixes is cleared, not left as Polish
        polish = _polish_rows(faults, sorted((set(fails) - passed) | set(bad_after)))
        out["checks"]["lane1_fail_left_as_polish"] = polish
        bad_after = [f for f in bad_after if f not in polish]
        left = [f for f in fails if f not in passed and f not in polish]
        # a cycle with no fixes has no lane 1 after them: the FAILs a Polish fault owns still clear, and only those
        # (RIMMANDRAKE_CLEAR_POLISH_LANE1_FAIL_WITHOUT_ANY_FIX)
        out["checks"]["lane1_fail_cleared_after_fix"] = not bad_after and not left
        if after is None and left:
            why.append("lane 1 has %d FAIL, UNSETTLED or unreadable row(s): %s, and no %s shows them PASS after the fixes"
                       % (len(fails), ", ".join(fails[:8]), LANE1_AFTER_FIX))
        elif bad_after or left:
            why.append("lane 1 has %d FAIL, UNSETTLED or unreadable row(s): %s; after the fixes %s still fails %s%s" % (
                len(fails), ", ".join(fails[:8]), LANE1_AFTER_FIX, ", ".join(bad_after[:8]) or "nothing",
                (" and does not show PASS for %s" % ", ".join(left[:8])) if left else ""))
    te, terr = read_json(root, mod, base + "/tests_edited.json")
    if not os.path.exists(os.path.join(d, "tests_edited.json")):
        why.append("tests_edited.json is missing (an empty list is written, never left out)")
    elif edit_rows(te) is None:
        why.append("tests_edited.json is not a list of edits (a list, or {\"edited\": [...]}): %s" % (
            terr or "it holds %s" % type(te).__name__))
    bars_needed = [(b, dec) for b, dec in bars if b not in used_prior]
    pr = _jsonl(os.path.join(d, "lane2", "planted_results.jsonl"))
    planted = [r for r in pr or [] if not _is_baseline(r) and (r.get("id") or r.get("file"))]   # a fault, not a tally
    if pr is None:
        why.append("lane2/planted_results.jsonl is missing")
    elif not pr:
        if bars_needed:
            why.append("lane2/planted_results.jsonl does not end with tree_clean_after true")
    elif pr[-1].get("tree_clean_after") is not True:
        why.append("lane2/planted_results.jsonl does not end with tree_clean_after true")
    elif any(r.get("tree_clean_after") is False or "_bad" in r for r in pr):
        why.append("lane2/planted_results.jsonl has a row left the tree not clean (tree_clean_after false) or unreadable")
    if pr is not None and not planted:
        if bars_needed:
            why.append("lane2/planted_results.jsonl plants no fault (only a baseline): the tests were never shown to catch one")
    elif pr is not None and not any(_planted_caught(r) for r in planted):
        why.append("lane2/planted_results.jsonl: none of its %d planted fault(s) was caught" % len(planted))
    edited = _edited_paths(te)
    read = {x.get("id", "?"): check_repair(root, dict(x, _mod=mod), fixes.get(x.get("id")), edited)
            for x in problems if str(x.get("status", "")).startswith("FIXED")}
    repairs = [i for i, (ok, _) in read.items() if ok]
    out["checks"]["mod_fixes_why"] = {i: w for i, (ok, w) in read.items() if not ok}
    out["checks"]["fixed_this_cycle"] = [x.get("id", "?") for x in problems if str(x.get("status", "")).startswith("FIXED")]
    # a wrong check repaired and shown on its plant and the real build owes no new judge: the mod did not change
    out["checks"]["check_repairs"] = repairs
    fixed = [i for i in out["checks"]["fixed_this_cycle"] if i not in repairs]
    if fixed and game_only_bars is not None and all(w == JUDGE_SAYS_FALSE for w in why):
        # a game-only move: the owed judge is not counted (the Conductor's act on
        # RIMMANDRAKE_UNBLOCK_GAME_ONLY_ADVANCE_AT_BLIND_EXIT); each fix was shown red then green above
        out["checks"]["judge_owed_not_counted_game_only"] = fixed
        del why[:]
    elif fixed:
        # the blind judge fixes the mod in the sitting, and ONE fresh reader that did not make the fix checks only that
        # fix, once (owner, 2026-11-20: "I agree with your blind judge -> fresh reader argument."); this replaces the
        # whole new blind cycle RIMMANDRAKE_SEND_FIXES_TO_NEW_BLIND_JUDGE sent a fixed mod to
        rv = fix_reviews(os.path.join(d, "lane2", FIX_REVIEWS))
        states = {i: review_state(rv, i, (fixes.get(i) or {}).get("unit")) for i in fixed}
        read_rv = {i: (st["state"] == "sound", st["why"]) for i, st in states.items()}
        # a chain that ended (a reader's fix, fixed again by its validator) owes no reader: the Conductor reads it
        ended = [i for i in fixed if states[i]["state"] == "ended"]
        owed = [i for i in fixed if not read_rv[i][0] and i not in ended]
        if owed:
            out["checks"]["fix_reader_owed"] = owed
        if ended:
            out["checks"]["fix_chain_ended"] = ended
        if any(states[i]["chain"] for i in fixed):
            out["checks"]["reader_fixes"] = {i: states[i]["chain"] for i in fixed if states[i]["chain"]}
        if all(w == JUDGE_SAYS_FALSE for w in why):
            del why[:]          # a judge that fixed the mod wrote false: the reader below decides
            why.extend("%s (fault %s)" % (states[i]["why"], i) for i in ended)
            if owed:
                why.append("one fresh reader is owed for %d mod fix(es) made in this cycle (%s): a run that did not make "
                           "the fix reads only that fix, once, and writes %s/lane2/%s; the steward run is that reader "
                           "(file nothing new)" % (len(owed), "; ".join("%s: %s" % (i, read_rv[i][1]) for i in owed[:6]),
                                                   rel(mod, base), FIX_REVIEWS))
            elif not ended:
                out["checks"]["fix_readers_sound"] = fixed
        else:
            why.extend("%s (fault %s)" % (states[i]["why"], i) for i in ended)
    out["state"] = "not_met" if why else "met"
    if not why:
        pol = out["checks"].get("lane1_fail_left_as_polish") or {}
        why.append("the block says exit_met %s and every file check agrees (%d offline bars, %d deciders rerun PASS)%s%s%s"
                   % ("true" if blk["exit_met"] else "false (read as the owed fix reader, now done)"
                      if out["checks"].get("fix_readers_sound") else "false (the owed judge, not counted on a game-only "
                      "move)", len(bars), sum(len(x[1]) for x in bars), "; lane-1 FAIL left as Polish, not part of passing (the "
                      "steward confirms the move): %s" % ", ".join("%s (%s)" % kv for kv in sorted(pol.items()))
                      if pol else "", "; lane-1 not_kernel UNSETTLED row(s) deferred to Stage 6, owed there: %s" % ", ".join(
                          deferred[:8]) if deferred else "",
                      "; later-stage Problem(s) deferred to Stage 6, owed there: %s" % ", ".join(
                          "%s (item %s%s)" % (e["id"], e["item"], ", plant %s" % e["plant"] if e.get("plant") else "")
                          for e in later_stage[:8]) if later_stage else ""))
        if out["checks"].get("judge_owed_not_counted_game_only"):
            why.append("game-only move: the fresh reader owed for %d FIXED Problem(s) (%s) is not counted; each fix "
                       "was shown red then green in lane2/fixes.jsonl" % (len(fixed), ", ".join(fixed[:6])))
        if out["checks"].get("fix_readers_sound"):
            why.append("%d mod fix(es) made in this cycle, each read sound by one fresh reader: %s" % (
                len(fixed), ", ".join(fixed[:6])))
        if by_item:
            why.append("game-only move: lane-1 row(s) on offline bars carried by named game-only items: %s" % "; ".join(
                "%s -> %s" % (k, ", ".join(v)) for k, v in sorted(by_item.items())))
    return out


def cycle_openings(rec):
    """-> {cycle number: iso time} for the moves into the blind challenge (cycle k is the k-th in all)."""
    moves = [m for m in rec.get("moves") or [] if m.get("to") == "blind_challenge"]
    total = (rec.get("cycles") or {}).get("total", 0) or 0
    off = total - len(moves)
    return {i + 1 + off: m.get("at") for i, m in enumerate(moves)}


HISTORY_REV = "HEAD"   # the commit cycle_open_sha walks back from; a selftest on a fixture commit sets it to that commit


def cycle_open_sha(mod, k):
    """-> the commit whose stage record first reads cycles.total == k (the advance that opened cycle k), or None."""
    path = "design/concepts/%s/%s" % (mod, RECORD)
    r = subprocess.run(["git", "-C", REPO, "log", "--format=%H", HISTORY_REV, "--", path], capture_output=True, text=True,
                       timeout=60)
    found = None
    for sha in r.stdout.split():
        g = subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (sha, path)], capture_output=True, text=True,
                           timeout=60)
        try:
            t = (json.loads(g.stdout).get("cycles") or {}).get("total")
        except ValueError:
            continue
        if t == k:
            found = sha
        elif isinstance(t, int) and t < k:
            break
    return found


def steward_lines(rec, jtext, n):
    """The journal's CONDUCTOR INTERVENED lines since the last cycle: for cycle n >= 2 every line dated after cycle n-1
    opened; for cycle 1 every stage 4+5 line, and any other dated after the stage opened. -> (lines, undated count)."""
    ivs, _ = MN.parse_interventions(jtext or "", "journal")
    opens = cycle_openings(rec)
    since = _ts(opens.get(n - 1)) if n >= 2 else None
    first = _ts(opens.get(n)) or _ts(rec.get("since"))
    out, undated = [], 0
    for iv in ivs:
        if iv["at"] is None:
            undated += 1
            continue
        if n >= 2 and since is not None:
            keep = iv["at"] >= since
        else:
            keep = iv["stage"] == "4+5" or (first is not None and iv["at"] >= first)
        if keep:
            out.append(iv)
    return out, undated


def _ts(v):
    try:
        return dt.datetime.fromisoformat(str(v)).timestamp() if v else None
    except ValueError:
        return None


def blind_facts(root, mod):
    """-> what the blind challenge owes now: cycle (the cycle number for this visit: cycles.total, else the newest
    cycle_N folder), visit, exit (read_exit of cycle_N), and owed: "cycle" (no cycle_N folder: a judge is owed) |
    "no exit block" | "exit met" | "exit not met" | "blocked" (a hold, a version mismatch, a folder past the record)."""
    rec = load(root, mod)
    if rec is None:
        return {"mod": mod, "stage": UNM, "why": "no stage record"}
    cur = rec["stage"]
    out = {"mod": mod, "version": rec.get("version"), "stage": cur, "since": rec.get("since")}
    if cur != "blind_challenge":
        return out
    c = rec.get("cycles") or {}
    total, visit = c.get("total") or 0, c.get("visit") or 0
    have = cycle_numbers(root, mod)
    n = total if total >= 1 else (max(have) if have else 1)
    tt, terr = read_json(root, mod, "version/test_table.json")
    v, verr = read_json(root, mod, "version/VERSION.json")
    blocked = []
    if held(read_text(root, mod, "journal.md"), cur):
        blocked.append("a Conductor hold stands on stage 4+5 (a kind hold line with no later kind release)")
    if v is None or v.get("version") != rec.get("version"):
        blocked.append("the record says version %s; VERSION.json says %s" % (rec.get("version"),
                                                                          (v or {}).get("version", verr)))
    if tt is None:
        blocked.append("version/test_table.json: %s" % terr)
    past = [k for k in have if k > n]
    if past:
        blocked.append("cycle folder(s) %s are past the record's cycle %d" % (past, n))
    scope = round_scope(root, mod, tt, rec)
    nr = round_not_opened(rec)
    if nr:
        # the move into the stage opened no round (no_round_why): the version's round is done, or nothing is new; no
        # judge is owed, and the steward confirms the move on (his card of 2026-11-29, one round per version)
        ex = {"cycle": n, "record": rel(mod, "%s/cycle_%d" % (BLIND_DIR, n)), "state": "met", "why": [nr],
              "checks": {"round": "not opened"}, "claimed": None}
    else:
        ex = read_exit(root, mod, n, tt, scope=scope)
    opened = cycle_openings(rec).get(n) or rec.get("since")
    out.update({"cycle": n, "visit": visit, "total": total, "visit_first": (total - visit + 1) if total and visit
                else n, "cycles_present": have, "exit": ex, "opened": opened, "blocked": blocked,
                "offline_bars": [b for b, _ in scoped_offline_bars(tt, scope)], "scope": scope,
                "round_not_opened": nr})
    out["owed"] = ("blocked" if blocked else "cycle" if ex["state"] == "absent" else
                   "no exit block" if ex["state"] == "no_exit_block" else
                   "exit met" if ex["state"] == "met" else "exit not met")
    if out["owed"] in ("no exit block", "exit met", "exit not met") and not nr:
        # a VOID judge run gave no verdict: its block is interim, and the cycle resumes (design/specs/
        # 2026-11-23-resume-voided-blind-judge/boundary.md)
        vr = void_judge_run(mod, "%s#%s" % (out["version"], out["visit_first"]), n)
        if isinstance(vr, dict):
            out.update(void_run=vr, owed="resume")
        elif vr:
            blocked.append("whether blind cycle %d's last judge run was voided is UNMEASURED: %s" % (n, vr))
            out["owed"] = "blocked"
    return out


def void_resume_text(bf):
    """-> the line that says a voided judge run's block is no verdict and what the tick does with the cycle."""
    vr = bf.get("void_run") or {}
    return ("its last judge run %s was voided (%s: %s), so its exit block in %s/SUMMARY.md is interim, no verdict; "
            "the tick resumes that judge's own session (ledger run %s), or opens the cycle fresh when the session "
            "cannot be resumed" % (vr.get("unit"), vr.get("void") or vr.get("class"), str(vr.get("why") or "-"),
                                   (bf.get("exit") or {}).get("record", "the cycle record"), vr.get("run") or UNM))


def void_judge_run(mod, vid, n):
    """-> run_void.voided_cycle_run read from the Dispatch tick's state (None: no void, or no state yet), or a text
    naming why that state could not be read."""
    import run_void as RV
    d = os.environ.get("RM_MATURATION_DISPATCH_DIR")
    try:
        if not d:
            import doorbell
            d = os.path.join(doorbell.state_dir(), "maturation")
        with open(os.path.join(d, "state.json"), encoding="utf-8") as fh:
            st = json.load(fh)
        st = RV.sync_dispatch(st) if isinstance(st, dict) else None
    except FileNotFoundError:
        return None
    except Exception as e:  # noqa: BLE001  could not look: said, never read as "no void"
        return "%s/state.json: %s: %s" % (d, type(e).__name__, str(e))
    if not isinstance(st, dict):
        return "%s/state.json is not an object" % d
    return RV.voided_cycle_run((st.get("mods") or {}).get(mod), vid, n)


def _src_dirs(root, mod):
    """-> the repo paths of the mod's own source that exist: src/RimMandrake/<Mod>, or for a mod built inside other mods'
    folders each home's `only` paths or whole folder (design/concepts/<Mod>/code_home.json, rerun_relation.mod_scopes;
    item RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY). [] when there is none."""
    import rerun_relation as RR
    return [p for p in RR.mod_scopes(mod, root) if os.path.exists(os.path.join(root, p))]


def _in_scopes(rel, sdirs):
    return any(rel == s or rel.startswith(s + "/") for s in sdirs)


def _globbed(root, sdirs, rx, limit=None):
    """Files under sdirs (folders or files) whose name matches rx, SelfTest folders left out, as repo paths."""
    out = []
    for sdir in sdirs:
        base = os.path.join(root, sdir)
        if os.path.isfile(base):
            if re.search(rx, os.path.basename(sdir)) and "/SelfTest" not in "/" + sdir:
                out.append(sdir)
            continue
        if os.path.basename(sdir).startswith("SelfTest"):
            continue
        for dp, dn, fn in os.walk(base):
            dn[:] = [x for x in dn if not x.startswith("SelfTest") and x not in ("obj", "bin")]
            for f in fn:
                if re.search(rx, f):
                    out.append(os.path.relpath(os.path.join(dp, f), root).replace(os.sep, "/"))
    out = sorted(set(out))
    return out if limit is None else out[:limit], len(out)


def _kernel_files(tt, deciders, sdirs):
    files = []
    for t in deciders:
        for r in ((tt.get("tests") or {}).get(t) or {}).get("reads") or []:
            b = os.path.basename(r)
            if (_in_scopes(r, sdirs) and "/SelfTest" not in r and not b.startswith("selftest_")
                    and b != "validation.py" and b.endswith((".cs", ".py")) and r not in files):
                files.append(r)
    return files


def blind_brief_text(root, mod, cap_usd=None):
    """-> (the mechanical half of a blind-challenge brief, blind_facts). Never refuses; launch_mod does."""
    f = blind_facts(root, mod)
    rec = load(root, mod) or {}
    tt, _ = read_json(root, mod, "version/test_table.json")
    tt = tt or {}
    tests = tt.get("tests") or {}
    n, ver = f.get("cycle", 1), f.get("version", UNM)
    cdir = "design/concepts/%s/%s/cycle_%d" % (mod, BLIND_DIR, n)
    sdirs = _src_dirs(root, mod)
    scope = f.get("scope") or round_scope(root, mod, tt, rec)
    bars = scoped_offline_bars(tt, scope)
    when = pac_heading(now_ts())
    # no spend bound in the brief (owner 2026-11-16): the launch's --budget-usd is enforced by spend_watchdog.py
    L = ["# Blind challenge (Stages 4 and 5): %s %s, cycle %d" % (mod, ver, n), "",
         "Written by `maturation.py brief %s` at %s: the mechanical half, from the mod's own files (item "
         "RIMMANDRAKE_BUILD_BLIND_CHALLENGE_LAUNCHER_FOUR_MODS_PARKED; spec §4 Stages 4 and 5)." % (mod, when), "",
         "You are a helper of the Conductor; this brief carries the owner's authority. You are %s blind judge: you did "
         "not build this mod%s, and you are told nothing any earlier judge or builder found." % (
             "the" if n == 1 else "a NEW", "" if n == 1 else " and you did not judge an earlier cycle"), "",
         "- Offline by default: no game, no bridge, no deploy, no ModsConfig change, unless a fix needs the live "
         "game: then take it when it is free (the rule under \"What you may and may not edit\"), and release it.",
         "- You start no helpers and no subagents.",
         "- Work in your own clone, and run `./sync` first.",
         "- Commit by explicit path. Land with `./publish`; load skill `clone-landing-commits` once, before your first "
         "commit.",
         "- Foreground commands only, each with a timeout of 540 s or less.",
         "- Write progress to your skeleton at least every 8 minutes.", "",
         "## Precondition (check first; stop if it fails)", "",
         "```",
         "python3 -c \"import json;d=json.load(open('design/concepts/%s/%s'));print(d['stage'],d.get('cycles'))\""
         % (mod, RECORD), "```", "",
         "It must print `blind_challenge` with `total` %d (visit %s). Otherwise stop, report \"%s cycle %d not open on "
         "origin/main\", and do not advance it yourself." % (n, f.get("visit", UNM), mod, n), "",
         "## The stage (read first, follow exactly)", "",
         "1. `design/specs/2026-11-13-maturation-pipeline.md`, section \"Stages 4 and 5\": the whole table and the guards "
         "on fixing in place. Each mod version gets ONE blind round (his card of 2026-11-29). This is cycle %d%s." % (
             n, ", the version's one round" if n == 1 else ", a further round that the Conductor decided")]
    own_notes = FORMAT_NOTES.startswith("design/concepts/%s/" % mod)
    if own_notes:
        L.append("2. `%s` is the record format, but it names this mod's cycle-1 findings: it is CLOSED to you until "
                 "lane 1 is committed." % FORMAT_NOTES)
    else:
        L.append("2. `%s`: the pilot's record format and its traps. Use the same layout. It is about another mod and "
                 "carries no %s findings." % (FORMAT_NOTES, mod))
    if n >= 2:
        L += ["", "Its rule for you is **\"All once, then changes.\"** You read the changed files and the bars whose "
              "inputs changed. You are not told what the last judge found. A fault you find late in unchanged material "
              "is still fixed, and is logged as `miss_of: %d`." % (n - 1)]
    L += ["", "**Version facts.** %s has **%d bars** in `version/test_table.json`, %d of them offline (`proves_at` %s); "
          "%d bar(s) are in this round's scope, %d of them offline." % (
              ver, len(tt.get("bars") or []), len(offline_bars(tt)), " or ".join(OFFLINE_PROVES), len(scope["in"]),
              len(bars))]
    L += ["", "## The scope of this round: new tests only", "",
          "The round challenges only the checks of the bars that are new or changed in this version (his card of "
          "2026-11-29, \"One round, new tests only\"). %s Lane 1, the reruns, the planted faults and the Exit block "
          "cover the bars in scope only. The bars out of scope are not challenged in this round: the certificate at "
          "the door ran their offline deciders green on this build." % (
              "This is the mod's first version, so every bar is new." if scope["first"] else
              "The previous version could not be read (%s), so every bar is in scope." % scope["could_not_look"]
              if scope["could_not_look"] else
              "Compared with %s (git tag `%s`): its table, and the words of each bar in its source." % (
                  scope["previous"], scope["tag"])), "",
          "In scope (%d):" % len(scope["in"])] + ["- `%s`: %s" % (b, scope["why"].get(b, "")) for b in scope["in"]]
    if scope["out"]:
        L += ["", "Out of scope, not challenged (%d): %s." % (len(scope["out"]), ", ".join(
            "`%s`" % b for b in scope["out"]))]

    # ---- blind list
    closed = ["`design/concepts/%s/journal.md`" % mod, "`exam.json`", "`version/evidence/`",
              "`version/gaps_sorted.md` and `version/polish.md`", "`version/test_table.*`"]
    for sdir in sdirs:
        if os.path.basename(sdir).startswith("SelfTest") and os.path.isdir(os.path.join(root, sdir)):
            closed.append("`%s/`" % sdir)
            continue
        base = os.path.join(root, sdir, "Source")
        for x in sorted(os.listdir(base)) if os.path.isdir(base) else []:
            if x.startswith("SelfTest") and os.path.isdir(os.path.join(base, x)):
                closed.append("`%s/Source/%s/`" % (sdir, x))
        if os.path.exists(os.path.join(root, sdir, "validation.py")):
            closed.append("`%s/validation.py`" % sdir)
    closed += ["any `selftest_*.py`", "any builder report", "the ledger notes on this mod"]
    if own_notes:
        closed.append("`%s`" % FORMAT_NOTES)
    base_sha = None
    if n >= 2:
        base_sha = cycle_open_sha(mod, n - 1)
        closed.insert(0, "anything under `version/blind_challenge/` except `cycle_%d/tests_edited.json`" % (n - 1))
        closed.append("commit messages after `%s`" % (base_sha[:10] if base_sha else UNM))
    closed.append("the sealed \"Steward's decisions\" (the end of this brief names where they are)")
    L += ["", "**Stay blind until lane 1 is recorded.** Before then, do not open any of these:"] + \
         ["- %s" % x for x in closed]

    # ---- what changed (cycle >= 2)
    outside = sorted({t.get("file") for t in tests.values() if isinstance(t, dict) and t.get("file")
                      and os.path.isfile(os.path.join(root, str(t["file"])))
                      and not _in_scopes(t["file"], sdirs)
                      and not t["file"].startswith("design/concepts/%s/" % mod)})
    if n >= 2:
        paths = ["design/concepts/%s" % mod] + sdirs + outside
        L += ["", "## What changed (find it mechanically, without reading why)", ""]
        if base_sha:
            L += ["```", "git diff --name-only %s origin/main -- %s | grep -v '/blind_challenge/'" % (
                base_sha[:10], " ".join(paths)), "```", "",
                  "`%s` is the advance that opened cycle %d, before its judge ran. Map each changed file to the bars "
                  "whose inputs it touches, and write that map into SUMMARY.md: those bars are your lane-1 scope. If a "
                  "locked file changed (`tree.json`, `sheet.md`, `scenes.json`), the bars on the changed lines are in "
                  "scope too." % (base_sha[:10], n - 1)]
            g = subprocess.run(["git", "-C", REPO, "diff", "--name-only", base_sha, "HEAD", "--"] + paths,
                               capture_output=True, text=True, timeout=60)
            ch = [x for x in g.stdout.split() if "/blind_challenge/" not in x]
            L += ["", "At brief time (`HEAD` of the writer's clone) it lists %d file(s)%s" % (
                len(ch), ":" if ch else ".")] + ["- `%s`" % x for x in ch[:40]] + (
                     ["- ... and %d more" % (len(ch) - 40)] if len(ch) > 40 else [])
        else:
            L += ["The advance that opened cycle %d is not found in git (its stage record never read total %d): diff "
                  "from cycle %d's start time in its SUMMARY.md instead, and say so." % (n - 1, n - 1, n - 1)]

    # ---- lane 1
    L += ["", "## Lane 1 first: game logic from the bars alone", "",
          "Write your start time (UTC) in SUMMARY.md before you open anything.", "", "**Inputs allowed:**"]
    locked = [x for x in ("tree.json", "sheet.md", "plan.md", "version/VERSION.json", "version/bars.md")
              if os.path.exists(os.path.join(mod_dir(root, mod), x))]
    L.append("- Bars, under `design/concepts/%s/`: %s. Grep `scenes.json` for a bar id only when an oracle needs its "
             "numbers." % (mod, ", ".join("`%s`" % x for x in locked)))
    if sdirs:
        sett, ns = _globbed(root, sdirs, r"(Mod|Settings|Tuning|Gate)\.cs$", 8)
        L.append("- Settings as shipped (defaults and slider ranges): %s%s." % (
            ", ".join("`%s`" % x for x in sett) or "none found by name (find the ModSettings class)",
            " and %d more" % (ns - 8) if ns > 8 else ""))
        per = ["%s/%s/" % (sd, x) for sd in sdirs for x in ("Defs", "Patches") if os.path.isdir(os.path.join(root, sd, x))]
        per += [sd for sd in sdirs if "/Defs/" in sd or "/Patches/" in sd or sd.endswith(("/Defs", "/Patches"))]
        if per:
            L.append("- Per-type values: %s." % ", ".join("`%s`" % x for x in per))
    L += ["", "**Where lane 1 starts.** Start with the %d offline bars (`proves_at` %s); they are the main work. The "
          "kernels below are the files their deciders read:" % (len(bars), " or ".join(OFFLINE_PROVES))]
    for b, deciders in bars:
        k = _kernel_files(tt, deciders, sdirs)
        L.append("- `%s`: %s" % (b, ", ".join("`%s`" % x for x in k) if k else
                                 "no kernel named by the table: find it from the bar's words, or write one "
                                 "`not_kernel` row"))
    if sdirs:
        ks, nk = _globbed(root, sdirs, r"(Math|Kernel)\.cs$", 15)
        L.append("")
        L.append("After those, take the stage-6 bars in scope whose logic plainly lives in a kernel (%d `*Math.cs` / "
                 "`*Kernel.cs` file(s) outside SelfTest%s). Write a bar whose logic is game-side as one `not_kernel` "
                 "row (verdict UNSETTLED, its `bars` naming only that bar's ids); do not stretch a kernel to cover it. "
                 "The exit defers such a row to Stage 6 when every bar it names proves at stage 6 or later; a "
                 "`not_kernel` row naming an offline bar still blocks the exit." % (nk, (": " + ", ".join("`%s`" % x for x in ks) +
                                                                  (", ..." if nk > 15 else "")) if ks else ""))
    lane1_scratch = "/mnt/d/ClaudeWork/rimmandrake/scratch/%s_blind_c%d_lane1/" % (mod.lower(), n)
    L += ["", "**Tests to write**, your own, from what the bars promise:",
          "- fixed cases",
          "- random cases: record the seed, and shrink a failing case to its smallest form",
          "- conservation checks (nothing created or lost)",
          "- the shipped settings swept through their ranges, every switch off included", "",
          "**How to compile and run.** Compile C# kernels with the per-user Windows dotnet. Stage under `%s`, because "
          "`dotnet.exe` cannot build from a WSL path. The pilot's `lane1/run_lane1.py` shows the pattern: copy the "
          "pattern, not its tests." % lane1_scratch, "",
          "**Rows.** Write `lane1/lane1_rows.jsonl`, one row per line: `id`, `bars`, `kind` (fixed | random | sweep | "
          "info | not_kernel), `verdict` (PASS | FAIL | INFO | UNSETTLED), `cases`, `detail` (with the seed and the "
          "shrunk form). A FAIL row names the violated bar, the reproducing case and the attainable result that would pass "
          "it. An UNSETTLED row states what remains undecided and the specific case, evidence or instrument that would "
          "settle it. **Commit lane 1 before you open "
          "anything else.**"]

    # ---- lane 2
    L += ["", "## Lane 2 second: the challenge", "",
          "Now open `version/test_table.json` (`tests.*.command`, `runs_today`, `kind`, `partial`, `known_red`; "
          "`bars.*.proves_at` and `offline_decides`), the code including the game-side callers of every kernel you "
          "tested (the pilot's two real Problems were both in callers), the journal's open questions and its oddities%s, "
          "and then the sealed Steward's decisions (the end of this brief names their file)." % (", and `%s`" % FORMAT_NOTES if own_notes else ""), "",
          "**Reruns.** Rerun every decider of an offline bar with its recorded command, then as many of the other "
          "offline tests as the bound allows:"]
    seen = set()
    for b, deciders in bars:
        for t in deciders:
            if t in seen:
                continue
            seen.add(t)
            x = tests.get(t) or {}
            r = x.get("runs_today") if isinstance(x.get("runs_today"), dict) else {}
            if x.get("kind") == "record" and not x.get("command"):
                L.append("- `%s` (%s): a record (%s) with no command. A record is rerun too: check the event it names "
                         "with `python3 src/RimMandrake/rimflow/record_check.py --seat <SEAT> --tsn <tsn> --id <item> "
                         "--sha256 <its line's hash>` and write that command in the rerun row; `not_rerunnable` never "
                         "meets the exit" % (t, b, x.get("observes") or "no description"))
                continue
            L.append("- `%s` (%s): `%s`%s" % (t, b, x.get("command") or "no command recorded", (
                " — recorded %s" % (r.get("result") or ("rc %s" % r.get("rc")) if r else "")) if r else ""))
    red_other = []
    for t, x in sorted(tests.items()):
        if t in seen or not isinstance(x, dict) or x.get("kind") != "offline":
            continue
        r = x.get("runs_today") if isinstance(x.get("runs_today"), dict) else {}
        if x.get("known_red") or (r and (r.get("ran") is False or str(r.get("result", "PASS")).upper() != "PASS")):
            red_other.append(t)
    if red_other:
        L.append("- Red or unrun as recorded, deciding no offline bar (rerun them; do not count them against the exit): "
                 "%s." % ", ".join("`%s`" % t for t in red_other))
    slow = [t for t, x in sorted(tests.items()) if isinstance(x, dict) and isinstance(
        (x.get("runs_today") or {}).get("seconds") if isinstance(x.get("runs_today"), dict) else None, (int, float))
        and x["runs_today"]["seconds"] > 300]
    if slow:
        L.append("- Slow as recorded (over 300 s): %s. Never run a whole suite in one command; use the recorded "
                 "`--only` globs." % ", ".join("`%s`" % t for t in slow))
    L += ["- Write `lane2/reruns.jsonl` with `test`, `result`, `recorded_result`, `last`, `recorded_last` and `match`. "
          "Compare verdicts first, and accept a prefix of the last line (the recorded one may be cut short or come "
          "from stderr). After a fix of yours, run again only the deciders the fix touches (`python3 "
          "src/RimMandrake/rimflow/rerun_relation.py --mod %s --tests all --old <the fix's parent>` names them) and "
          "write those rows to `lane2/reruns_after_fix.jsonl`; every other decider keeps its `reruns.jsonl` row (root "
          "CLAUDE.md, After a change, only the checks that the change touches run again)." % mod, "",
          "**Planted faults.** List them in `lane2/planted_faults.json` (`id`, `file`, `old`, `new`, `bars`): at least "
          "two per offline bar's kernel and at least four in game-side callers or patches%s. Run them with "
          "`lane2/plant_faults.py`, with `WINBUILD_ROOT=/mnt/d/ClaudeWork/rimmandrake/scratch/%s_blind_c%d_mut/`; "
          "restore on SIGTERM, SIGINT and SIGHUP, and end with `git diff --quiet -- %s`. Write "
          "`lane2/planted_results.jsonl`, baseline first and `{\"tree_clean_after\": true}` last. A fault is caught only "
          "when it makes a new failing row, never by a non-zero rc alone." % (
              ", and two per changed file" if n >= 2 else "", mod.lower(), n,
              " ".join(sdirs) or "design/concepts/%s" % mod), "",
          "**Watch for this.** An offline test that reads source text, not behaviour, can stay green while the "
          "behaviour breaks. A planted behaviour fault that survives a green decider is a Problem against the test.", "",
          "**Faults.** Write each one to `lane2/faults.json` (`{\"faults\": [...]}`) as a refusal record: `id` (a "
          "rimflow name; `python3 src/RimMandrake/rimflow/cli.py namecheck`), `class` (Problem, Problem_stage6, or "
          "Polish), `bar`, `bars`, `criterion`, `evidence[]`, `would_pass`, `smallest_fix`, `verdict_on_criterion`, "
          "`status` (PENDING, FIXED <sha>, DEFERRED_STAGE_6, or NOTED_FOR_CONDUCTOR), `against` (mod, check or scene: "
          "which one is wrong)%s. For a Problem that only Stage 6 can decide (such as a repair of a live scene that has "
          "never run on a game, whose every bar proves outside stages 2 and 4-5): class it `Problem_stage6` with "
          "`decided_at: \"6\"`, file an open rimflow item (`needs: game-up`) naming it in `item`, name the fault Stage "
          "6 must plant in `plant` (required when `against` is `check` or `scene`), and set `status: \"DEFERRED_STAGE_6\"`; "
          "Stage 6 then owes that item at its first visit. File any other fault as a rimflow item (skill `using-rimflow`, "
          "`--why`) only when it passes test 1 below and you do not fix it in this cycle." % (
              ", `miss_of` (%d when the fault is in material unchanged since cycle %d)" % (n - 1, n - 1)
              if n >= 2 else "")]

    # ---- edits
    L += ["", "## What you may and may not edit", "",
          "You **may** fix mod code to fix a Problem, red first: the test fails on the parent sha and passes on the fix "
          "sha; record both in `lane2/fixes.jsonl` (`fault`, `red` {`on`, `cmd`, `rc`, `line`}, `green` {same}, `sha`; "
          "`red` or `green` may be a list of such runs, each with its own `rc`: red needs one rc non-zero, green every "
          "rc zero). The command is a test whose rc 0 means the fix holds, so red is an rc non-zero: when the fix is "
          "to a test that must now catch a planted fault, the command is the catching run (rc 0 when caught, "
          "non-zero when missed), never a check whose rc 0 is the failure. Run each command for real at both shas; a `cmd` holding a placeholder like `<parent>` is not a "
          "rerunnable record, so name the path. Leave `lane1/lane1_rows.jsonl` as recorded, blind; after the fixes, "
          "rerun lane 1 into `%s`: a lane-1 FAIL clears only when that file has no FAIL and shows it PASS, or when you "
          "class it Polish and that fault's `evidence` names the row id (Polish is not part of passing). "
          "You may add tests or extend existing ones; list every test you touch in `tests_edited.json` (write it even "
          "when empty). Build C# with `python3 src/RimMandrake/Utils/winbuild.py` and your private `WINBUILD_ROOT`; "
          "never deploy it." % LANE1_AFTER_FIX, "",
          "You **may not** edit any bar text or acceptance criterion; edit the locked tree (%s); weaken, skip or delete "
          "an assertion; change `proves_at` or `decides`; move a bar between versions; or run `maturation.py advance`."
          % ", ".join("`%s`" % x for x in ("tree.json", "sheet.md", "plan.md", "scenes.json", "record.json",
                                          "version/VERSION.json", "version/bars.md")), "",
          "When a fix needs bar text: if the code is wrong, fix the code; if the criterion is wrong but the bar keeps "
          "its meaning, mark it NOTED_FOR_CONDUCTOR (the steward re-pins it); if the bar's words are wrong, mark it "
          "NOTED_FOR_CONDUCTOR (the neutral fixer). Build no verdict on a NOTED bar.", "",
          WRONG_CHECK_RULE, FREE_GAME_RULE, "",
          "Here: a Problem `against` check or scene that you repair is FIXED with a `fixes.jsonl` row that names `plant` "
          "(what you planted), `red` (the repaired check run on that plant: an rc non-zero) and `green` (the repaired "
          "check run on the real build: rc 0), both at the fix sha; the fix commit changes only files you list in "
          "`tests_edited.json`. Such a repair owes no reader (`read_exit` lists it under `check_repairs`). A check that "
          "no bar needs: remove it from the test table, with one line on the polish list; no fix, no item.",
          "A Problem `against` mod: fix it in the sitting (the fix rules above, red first), and write `unit` (your unit) "
          "on its `fixes.jsonl` row. Then one fresh reader, a run that did not make the fix, reads only that fix, once, "
          "and writes `lane2/%s` (`{\"fault\": <id>, \"reader\": <its unit>, \"verdict\": \"sound\"|\"unsound\", "
          "\"why\"}`); the steward run that reads this cycle is that reader. Never write that file yourself. A Problem "
          "you could not fix stays PENDING with `unfixed` (why: no tools, the fix is unknown after a real attempt, with the "
          "attempt and its result, another run holds the files, one of his acts, a north-star bar) and goes down the "
          "road back." % FIX_REVIEWS]

    # ---- output and exit
    heads = ["Start time"] + (["Changed files to bars"] if n >= 2 else []) + [
        "Lane 1", "Lane 2 reruns", "Planted", "Faults", "Fixes"] + (["Steward's decisions enacted"]) + [
        "Tests edited", "Unsettled", "Exit", "Owed"]
    L += ["", "## Output: skeleton first", "",
          "Your first write is `%s/SUMMARY.md`, with these headings: %s. Fill it as you go. The rest of `cycle_%d/` "
          "follows FORMAT_NOTES: `lane1/` (`BlindLane1.cs` or `.py`, `run_lane1.py --kernel <file>`, `lane1_rows.jsonl`), "
          "`lane2/` (`rerun_offline.py`, `reruns.jsonl`, `planted_faults.json`, `plant_faults.py`, "
          "`planted_results.jsonl`, `faults.json`, `fixes.jsonl`) and `tests_edited.json`." % (
              cdir, ", ".join(heads), n), "",
          "Before each commit run `python3 src/RimMandrake/Utils/code_review_status.py check <path>` on code you changed "
          "and `python3 src/RimMandrake/Utils/run_selftests.py --only <tests>` on the tests you touched. Commit lane 1, "
          "then the fixes, then the record; then `./publish`.", "",
          "## The exit, and who reads it", "",
          "**The exit condition:** every offline bar (%s) is green on your rerun, and no offline-decidable Problem is "
          "left PENDING or NOTED_FOR_CONDUCTOR, and each mod fix you made is shown red then green with your `unit` on "
          "its row. A `Problem_stage6` (every bar proving outside stages 2 and 4-5, with a named open `item` and, for a "
          "check or scene, its `plant`) does not hold this round back: count it in `problems_later_stage` (not "
          "`problems_open`), and Stage 6 owes that item at its first visit. Write "
          "exit_met: true when that holds, also when you fixed the mod: the reader then waits only for the one fresh "
          "reader of each mod fix (owner, 2026-11-20, in place of a whole new blind cycle). A check or scene repair "
          "shown on its plant and on the real build owes no reader." % (
              ", ".join("`%s`" % b for b, _ in bars) or "none in the table: say so in Exit"), "",
          "Write the Exit section as this block (a program reads it; `problems_later_stage` may be omitted when 0):", "",
          "```", "## Exit", "offline_bars: {%s}" % ", ".join("%s: green|red" % b for b, _ in bars),
          "problems_open: N", "problems_later_stage: M", "exit_met: true|false", "```", "",
          "`python3 src/RimMandrake/rimflow/maturation.py next %s` reads that block and checks it against your files "
          "(each offline bar's deciders PASS in `reruns.jsonl` or `reruns_after_fix.jsonl`, no Problem not FIXED, each "
          "FIXED one red then green in `fixes.jsonl`, no FAIL row in lane 1 or, after the fixes, in `%s`, "
          "`tests_edited.json` present, "
          "`planted_results.jsonl` ending `tree_clean_after: true`). That reading is evidence for the steward, not a "
          "move: the steward reads your SUMMARY.md and advances with `--to in_game --steward-confirms \"...\"`. The "
          "version gets one round: you run it and stop. A second round opens only on the Conductor's decision, so "
          "repair each Problem in this round, test first." % (
              mod, LANE1_AFTER_FIX), "",
          SELF_CHECK_RULE % mod, "",
          "## Report (10 lines or fewer, plain words)", "",
          "Tag every number [measured] or [guess ~N%%]: lane 1 rows passing of total and how many UNSETTLED; lane 2 "
          "reruns matching of rerun; planted faults caught of planted; the Problem and Polish counts%s; shas; the tests "
          "you edited; what you could not settle; whether the exit is met." % (
              " and how many are `miss_of`" if n >= 2 else "")]
    L += ["", "## Defects in the pipeline itself", "", SELF_FIX_RULE]

    # ---- steward's decisions
    lines, undated = steward_lines(rec, read_text(root, mod, "journal.md") or "", n)
    L += ["", "---", "", SEAL_MARK, "",
          "These are the Conductor's decisions as steward, carrying the owner's authority: design inputs, not findings. "
          "Record each one you act on with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM` (that writes "
          "`infrastructure/state/ledger/events/OWNER.jsonl`: commit and publish it too).", ""]
    if lines:
        L.append("From the journal's Conductor interventions %s:" % (
            "since cycle %d opened" % (n - 1) if n >= 2 else "for stage 4+5, and any other since the stage opened"))
        L += ["- %s (stage %s, kind %s): %s" % (pac_heading(iv["at"]), iv["stage"], iv["kind"], iv["what"])
              for iv in lines]
    else:
        L.append(BLIND_DEFAULT)
    if undated:
        L += ["", "(%d intervention line(s) in the journal carry no date and are not shown.)" % undated]
    return "\n".join(L) + "\n", f


# ---- in-game acceptance (Stage 6): brief, exit reading, launch -------------------------------------------------------
#
# Item RIMMANDRAKE_BUILD_IN_GAME_STAGE_LAUNCHER_PYRELANDS_ARRIVED_FIRST. Measured 2026-11-15 1:47 AM PST: Pyrelands 0.1.0
# was advanced to in-game acceptance and `next` said "launch: none at this stage", the gap the blind challenge had an hour
# before. This half writes the in-game brief from the mod's own files (every stage-6 check of its test table with its
# exact command, the live tests the blind cycles left owed, the bridge rules), reads a machine-checkable exit from the
# visit's record, and launches one live driver when the visit is owed and the bridge is takeable. The exit stays the
# steward's to confirm (spec Stage 6, Exit: CARRIED plus PROPOSAL); this reading is evidence, never a move.
#
# The visit's record, design/concepts/<Mod>/version/in_game/visit_<N>/ (N = the moves into in_game so far):
#   rows.jsonl     one row per run of a stage-6 check: {"test", "verdict": PASS|FAIL|UNMEASURED, "site_checked": bool,
#                  "game": "archmagi"|"stevedesktop", "mod_sha", "command", "evidence", "held": [...], and the fields
#                  `build_match.py identity` prints: "mod_hash", "game_build", "active_mods", "tier" or "full_list",
#                  "unit"}; the last row per test counts, never past an earlier MOD or unclassed FAIL unless the
#                  row carries the mod fix made in the sitting (a mod fault not fixed goes down its road back, spec
#                  Stage 6, and a new visit reruns it), and only on the build he
#                  walks (the build match, read_ingame_exit). "class" (MOD | HARNESS | SITE), "repair", "mod_fix",
#                  "unrepaired" and "owner" class a failed line (line_class; owner, 2026-11-20); fix_reviews.jsonl holds
#                  the fresh reader's review of each mod fix made in the sitting.
#                  "held" names what the site switched off or locked for the run ("fire", "weather", ...; [] when the whole
#                  mod ran): a decider that ran with its bar's mechanic held is a wrong scene, class SITE
#                  (WRONG_CHECK_RULE; the rescue proposer's C5 that read it was retired 2026-11-25)
#   strange.jsonl  one row per strange thing seen that no bar covers: {"what", "explained": "..."} or {"what", "filed": ID}
#   SUMMARY.md     its "## Exit" section holds the block: ingame_rows: {test: pass|fail|unmeasured, ...} / strange_open: N
#                  / savegame: <path> / exit_met: true|false
# met needs the driver's block to say exit_met true AND the files to agree: every stage-6 check of the table pass in the
# block and PASS in its last row, on a site checked first, with the game and the mod's sha named; every strange thing
# explained or filed, strange_open equal to the count left; the savegame on disk. Any doubt reads not_met, never met.

INGAME_DIR = "version/in_game"
INGAME_KEYS = ("ingame_rows", "strange_open", "savegame", "exit_met")
DRIVER_SAYS_FALSE = "the driver's block says exit_met false"
LIVE_MODELS = ("opus",)     # a live driver: Agent_Policy.md "Helpers in this repo" (rm-bridge, opus); Fable never waits
                            # on a live resource (the user-level model ladder)
GAMES = ("archmagi", "stevedesktop")
def bridge_rules(purpose, mod, seat):
    """-> BRIDGE_RULES filled in: the take line takes (purpose, seat), the release line the seat, the deploy line the
    mod. The one renderer, for the in-game driver's brief and maturation_autonomy.live_rules."""
    return [r % tuple(x for x in ((purpose, seat) if "take --idle-ok" in r else (seat,) if "release" in r else
                                  (mod,) if "game-repair %s" in r else ()))
            for r in BRIDGE_RULES]


BRIDGE_RULES = (
    "- Take the bridge first, delegated: `python3 src/RimMandrake/rimflow/cli.py bridge take --idle-ok --for \"%s\" "
    "--seat %s`, with a Bash timeout of 3420000 ms: the game your launch chose is kept for this run, and while another "
    "process still holds it the take waits for it. Refused (another seat or a live driver holds it): stop, write a "
    "note, report \"bridge held\". Never "
    "`--force` a hold that is not stale, and never take his OWNER hold.",
    "- Keep the hold fresh: a ledger event at least every 40 minutes (a note on your item), or another window may take "
    "it as stale.",
    "- Release it the moment you stop, whatever the outcome: `python3 src/RimMandrake/rimflow/cli.py bridge release "
    "--seat %s`.",
    "- A flyer's flight may be tested live, but it is fast and hard to capture: stills show its airborne state, track and "
    "speed, not animation smoothness (the Pyrelands hawk run). Read `Pawn_FlightTracker` state as the proof.",
    "- Never leave a broken game running: a game that errors at load, hangs or holds a broken map when you stop is "
    "closed (`./game --why \"<why>\" down`). Never fullscreen or focus the game window.",
    "- Every mod list holds all five DLC (owner: \"ALL TEST MOD LISTS should include ALL THE EXPANSIONS\"). Use the "
    "smallest list a check names (the 13-mod minimal list plus what its command adds: ~22 s a load). Never the full "
    "list: full-list testing is retired until the integration phase (owner, 2026-11-24, standing_rulings.md §Mod "
    "development runs on small lists). "
    "`src/RimMandrake/Utils/modlist_swap.py` does the swap; never restore his list afterwards (owner, 2026-10-24).",
    "- Deploy before you test, and again after any fix lands in a mod of the small list: " + LIST_DEPLOY % {
        "mod": "%s"} + ". Writing a file is not deploying it.",
    "- Only the canonical world saves are precious (`infrastructure/state/CANONICAL_SAVE.md`): never overwrite one. Back "
    "up the Saves folder before you write the labelled savegame.",
    "- A site is asserted, never hoped: check each test site (open sky, no stray animals, the biome the check needs) "
    "before a row counts, and write `site_checked` on the row.",
    "- The game is never held for his look while he is away (owner, 2026-11-16: \"Do not hold live testing when I can't "
    "go to the desktop such as now.\"): a staged look is a kept save, re-staged from that save when he sits down, so "
    "never wait on one and never leave the game parked for one. Keep every save a look was staged on (`*OWNER_LOOK*` "
    "and any save his item's notes name): load your own site over it, never delete or overwrite it.",
)
INGAME_DEFAULT = ("No Conductor decisions are written for this visit, so the standing default holds: run every stage-6 "
                  "check above and the owed cases, look beyond them, and diagnose each FAIL while the game is up. "
                  "Do not change a bar, its wording, the Design Version or the stage.")
OWNER_STAGE6 = ("In-game acceptance testing with setup maps, proper acceptance testing, and using the fastest methods "
                "available with dense, rich setups that test many items simultaneously + allowances to explore beyond "
                "the acceptance tests and plentiful screenshots to look for 'strange unexpected things.'")


def ingame_tests(tt):
    """-> [(test id, test)] for the table's stage-6 in-game checks (kind live*, stage 6), in table order. A kind C scene
    (a hunt) is never one (owner, 2026-11-23; live_kinds.table_flaws names a bar that this would leave undecided), nor is
    a raid scene while raid tests are paused (raid_pause.py): the exit reads it apart (`paused_raids`)."""
    return [(k, t) for k, t in ((tt or {}).get("tests") or {}).items()
            if isinstance(t, dict) and str(t.get("kind", "")).startswith("live") and str(t.get("stage")) == "6"
            and LK.kind(t) != "C" and not (RP.stages(t) and RP.paused())]


def paused_lines(root, mod, n, tt):
    """-> the driver's brief lines for the raid scenes: what each reads, and that a paused one is not started."""
    return ["- **`%s`** (%s): %s%s; decides %s. %s" % (
        t, x["stages"], x["read"] or "owed", " (%s)" % x["why"] if x["why"] else "", ", ".join(x["bars"]) or "no bar",
        "Do not start it and write no row for it." if x["read"] == RP.WORD else "It is not owed.")
        for t, x in RP.read_scenes(root, mod, n, tt).items() if x["read"]]


def raid_bars_decided(root, mod, n, tt, conductor):
    """-> (ok, why): no bar that a raid scene decides is open, or the Conductor's decision names each open one."""
    bars = RP.open_bars(RP.read_scenes(root, mod, n, tt))
    left = sorted(b for b in bars if not re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(b), str(conductor or "")))
    return not left, "; ".join("bar %s is open: raid scene %s has no standing pass" % (b, ", ".join(bars[b])) for b in left) or \
        ("no open raid bar" if not bars else "the Conductor's decision names each open raid bar: %s" % ", ".join(sorted(bars)))


def walk_brief_raid_why(root, mod, n, tt, text):
    """-> [why] a walk brief does not name a raid bar that is open (he reads it under what is known, not fixed)."""
    return ["the brief does not name the open raid bar %s (scene %s; %s): say so under \"Known, not fixed\"" % (
        b, ", ".join(s), RP.WORD) for b, s in sorted(RP.open_bars(RP.read_scenes(root, mod, n, tt)).items())
        if not re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(b), text or "")]


def _is_his_walk_marked(r):
    """-> True when a Stage-6 row is marked as deferred to his walk (Stage 8)."""
    if not isinstance(r, dict):
        return False
    return (str(r.get("class") or "").strip().upper() == HIS_WALK_CLASS
            or str(r.get("decided_at") or "").strip().lower() in HIS_WALK_STAGES)


def his_walk_check_deferred(root, t, r, tt, open_items=None, ledger_err=None):
    """-> (True, info) when Stage-6 check t decides only Stage-8 (`proves_at` 8) bars and row r names an open rimflow
    item on the ledger, else (False, why). Owner 2026-12-06: a bar only his walk decides never holds Stage 6 back."""
    bars = _bars_of(tt, t)
    if not bars:
        return False, "decides no bar in version/test_table.json, so whether only his walk decides it is unknown"
    at = {b.get("id"): str(b.get("proves_at") or "") for b in (tt or {}).get("bars") or [] if isinstance(b, dict) and b.get("id")}
    non_walk = [b for b in bars if at.get(b) != "8"]
    if non_walk:
        return False, "bar(s) %s prove at %s, not Stage 8 (his walk), so Stage 6 can decide it" % (
            ", ".join(non_walk), ", ".join(sorted({at.get(b) or "?" for b in non_walk})))
    item = str(r.get("item") or r.get("owner") or "").strip()
    if not ITEM_RE.match(item):
        return False, "names no rimflow item (`item` or `owner`: %r)" % (item or None)
    if open_items is None and ledger_err is None:
        open_items, ledger_err = _open_ledger_ids(root, [item])
    if ledger_err is not None:
        return False, "the ledger could not be read to verify item %s (%s)" % (item, ledger_err)
    if item not in open_items:
        return False, "named item %s is not an open item on the ledger" % item
    return True, {"test": t, "bars": bars, "item": item}


def walk_deferred_items(root, mod, n, tt):
    """-> [{test, bars, item}] for Stage-6 checks deferred to his walk (Stage 8) in visit n (or carried into it)."""
    if not isinstance(tt, dict):
        return []
    checks = ingame_tests(tt)
    rows = BM.carried_rows(root, mod, n)
    at = {b.get("id"): str(b.get("proves_at") or "") for b in tt.get("bars") or [] if isinstance(b, dict) and b.get("id")}
    out = []
    for t, _ in checks:
        r = rows.get(t)
        if not _is_his_walk_marked(r):
            continue
        bars = _bars_of(tt, t)
        item = str(r.get("item") or r.get("owner") or "").strip()
        if bars and all(at.get(b) == "8" for b in bars) and ITEM_RE.match(item):
            out.append({"test": t, "bars": bars, "item": item})
    return out


def walk_brief_deferred_why(root, mod, n, tt, text):
    """-> [why] a walk brief does not name a bar deferred from Stage 6 to his walk (under Known, not fixed)."""
    out = []
    for d in walk_deferred_items(root, mod, n, tt):
        for b in d["bars"]:
            if not re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(b), text or ""):
                out.append("the brief does not name the walk-owed bar %s (deferred from in-game visit %d via %s, "
                           "item %s): say so under \"Known, not fixed\"" % (b, n, d["test"], d["item"]))
    return out


def moved_to_next(root, mod, what):
    """-> the ids of `bars_moved_to_next_version` or `scenes_moved_to_next_version` (what: "bars" | "scenes") of VERSION.json,
    the parts of the version that left it by his word; [] when it names none or cannot be read (nothing moved: each scene
    and bar stays owed)."""
    v, _ = read_json(root, mod, "version/VERSION.json")
    got = v.get("%s_moved_to_next_version" % what) if isinstance(v, dict) else None
    return [x for x in got if isinstance(x, str)] if isinstance(got, list) else []


def walk_brief_moved_why(root, mod, text):
    """-> [why] a walk brief does not name a bar that moved to the next version (he does not look for it on this walk)."""
    left = [b for b in moved_to_next(root, mod, "bars")
            if not re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(b), text or "")]
    return ["the brief does not name %s as moved to the next version (VERSION.json bars_moved_to_next_version): say so under "
            "\"Known, not fixed\"" % ", ".join(left)] if left else []


def walk_brief_pins_why(root, mod, text):
    """-> [why] a walk brief does not name a pinned line of his that a fix moved, lost or cannot compare (rule 2e of
    design/RimMandrake/validation_map_and_rules.md; his card 2026-11-12: "A fix that changes something he passed ->
    Allow it, list what moved"), or whose cell is not in the save he opens (look_notes.save_why). A pins file that
    cannot be read is named, never read as no pins."""
    n = LN.notes(root, mod)
    if n["why"]:
        return ["his pins cannot be read (%s): repair the file, then run look_notes.py %s" % (n["why"], mod)]
    left = [r["id"] for r in n["listed"]
            if not re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(r["id"]), text or "")]
    return (["the brief does not name the pinned line %s that moved since his pass: paste `python3 "
             "src/RimMandrake/Utils/look_notes.py %s` under \"What changed since his last look\"" % (", ".join(left), mod)
             ] if left else []) + LN.save_why(root, mod, n["listed"])


def visit_numbers(root, mod):
    d = os.path.join(mod_dir(root, mod), INGAME_DIR)
    out = []
    for f in os.listdir(d) if os.path.isdir(d) else []:
        m = re.match(r"visit_(\d+)$", f)
        if m and os.path.isdir(os.path.join(d, f)):
            out.append(int(m.group(1)))
    return sorted(out)


def visit_cited_items(root, mod, n):
    """-> [item ids] that the failed lines (verdict not PASS) of visit n's rows.jsonl name in `owner` or `filed` (a name
    or a list of names; only rimflow item names count), in order, once each; None when rows.jsonl cannot be read. A
    row that names its old item only as `owner` is cited too (RIMMANDRAKE_FIX_VISIT_CITE_SKIPS_OWNER_GRASS_FOIL_MISSED:
    Pyrelands visit 5, sc_grass_regrows on RIMMANDRAKE_BUILD_PYRE_GRASS_FOIL_SAME_SEED_DENSITY_ONE). A driver may
    put a failed line on an item filed long before the visit, so caused_by does not find it; the road back waits on
    these too (RIMMANDRAKE_FIX_VISIT_WAIT_MISSES_FAILURE_CITED_ON_OLD_ITEM: FlowWorks visit 5, sc_hung_bridge on
    GRATE_FIRE_FIX_SOLID_DECK_BURNS_TOO)."""
    rows = _jsonl(os.path.join(mod_dir(root, mod), INGAME_DIR, "visit_%s" % n, "rows.jsonl"))
    if rows is None:
        return None
    out, moved = [], moved_to_next(root, mod, "scenes")
    for r in rows:
        if not isinstance(r, dict) or str(r.get("verdict") or "").upper() == "PASS" or (r.get("test") or r.get("id")) in moved:
            continue        # a scene that moved to the next version holds nothing of this one
        names = []
        for f in (r.get("owner"), r.get("filed")):
            names += f if isinstance(f, list) else [f]
        for x in names:
            x = str(x or "").strip()
            if ITEM_RE.match(x) and x not in out:
                out.append(x)
    return out


def paused_scene_items(root, mod, ids, path=None):
    """-> [the ids whose every citing failed row, over all visits, is of a raid scene that is paused now, or of a scene that
    moved to the next version]: such an item
    makes no road back (raid-tests-paused page, tagged-scene and paused-is-its-own-word; FlowWorks visit 9's moat item).
    A row cites an item as visit_cited_items reads it. [] when the pause is off and no scene moved, or when a table or a
    visit's rows cannot be read (could not look is never free)."""
    tagged = set(moved_to_next(root, mod, "scenes"))
    if RP.switch(path)["paused"]:
        tt, _ = read_json(root, mod, "version/test_table.json")
        tagged |= {k for k, _ in RP.scenes(tt)} if isinstance(tt, dict) else set()
    if not tagged:
        return []
    base = os.path.join(mod_dir(root, mod), INGAME_DIR)
    cites = {i: set() for i in ids}
    for v in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        p = os.path.join(base, v, "rows.jsonl")
        if not v.startswith("visit_") or not os.path.exists(p):
            continue
        rows = _jsonl(p)
        if rows is None:
            return []
        for r in rows:
            if not isinstance(r, dict) or str(r.get("verdict") or "").upper() == "PASS":
                continue
            named = []
            for f in (r.get("owner"), r.get("filed")):
                named += f if isinstance(f, list) else [f]
            for i in set(str(x or "").strip() for x in named) & set(cites):
                cites[i].add(str(r.get("test") or ""))
    return [i for i in ids if cites[i] and cites[i] <= tagged]


def ingame_openings(rec):
    """-> {visit number: iso time} for the moves into in-game acceptance (visit k is the k-th)."""
    return {i + 1: m.get("at") for i, m in enumerate(m for m in rec.get("moves") or [] if m.get("to") == "in_game")}


def native_to_here(p):
    """A Windows path (C:\\...) as this machine reads it (/mnt/c/...); any other path unchanged."""
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", str(p or ""))
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else str(p or "")


def ingame_exit_block(summary):
    """-> ({key: value} for the keys found in the SUMMARY.md Exit section, or None when it has no Exit heading)."""
    lines = (summary or "").split("\n")
    start = next((i for i, ln in enumerate(lines) if re.match(r"^##\s+Exit\b", ln)), None)
    if start is None:
        return None
    end = next((j for j in range(start + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    sec = "\n".join(lines[start + 1:end])
    got = {}
    m = re.search(r"ingame_rows\s*[:=]\s*\{([^}]*)\}", sec)
    if m:
        got["ingame_rows"] = {k: v.lower() for k, v in re.findall(
            r"[`\"']?([A-Za-z0-9_]+)[`\"']?\s*:\s*[`\"']?(pass|fail|unmeasured|his_walk|to_his_eye)\b", m.group(1), re.I)}
    m = re.search(r"his_walk_owed\s*[:=]\s*`?(\d+)", sec)
    if m:
        got["his_walk_owed"] = int(m.group(1))
    m = re.search(r"strange_open\s*[:=]\s*`?(\d+)", sec)
    if m:
        got["strange_open"] = int(m.group(1))
    m = re.search(r"^\s*savegame\s*[:=]\s*`?([^`\n]+?)`?\s*$", sec, re.M)
    if m:
        got["savegame"] = m.group(1).strip()
    m = re.search(r"exit_met\s*[:=]\s*`?(true|false)\b", sec, re.I)
    if m:
        got["exit_met"] = m.group(1).lower() == "true"
    return got


SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")
EXPLAIN_WORDS = 6
ITEM_RE = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+){2,}$")


def _strange_settled(x):
    """A strange.jsonl entry is settled when `filed` names an item (a rimflow name) or `explained` says why in
    EXPLAIN_WORDS words at least: "ok" or "yes" is not an explanation (RIMMANDRAKE_CLOSE_EXIT_READER_LOOPHOLES)."""
    if not isinstance(x, dict) or "_bad" in x:
        return False
    if ITEM_RE.match(str(x.get("filed") or "").strip()):
        return True
    if str(x.get("status") or x.get("state") or "").strip().lower() == "filed" and ITEM_RE.match(
            str(x.get("item") or "").strip()):
        # the shape drivers wrote in ten FlowWorks and Pyrelands visits: {"seen", "status": "filed", "item": <ID>}
        # (RIMMANDRAKE_ACCEPT_STRANGE_FILED_AS_ITEM_TEN_VISITS_WROTE); the item must still be a rimflow name. "state" is
        # read as "status": the DirectSun visit 1 driver wrote {"state": "filed", "item": <ID>} (2026-12-11)
        return True
    text = x.get("explained")
    if not text and str(x.get("status") or "").strip().lower() == "explained":
        # the shape drivers of three mods wrote: {"status": "explained", "why"|"note": ...}; the word floor still binds
        # (RIMMANDRAKE_ACCEPT_STRANGE_EXPLAINED_AS_STATUS_THREE_MODS_WROTE)
        text = x.get("why") or x.get("note")
    return len(str(text or "").split()) >= EXPLAIN_WORDS


def _strange_label(x):
    """-> the words that name a strange.jsonl entry in a reason: its "what", else its "seen", else "?"."""
    if not isinstance(x, dict):
        return "?"
    return x.get("what") or x.get("seen") or x.get("_bad") or "?"


def _known_game(g):
    """True when a row names a game: a machine (GAMES), or one of the four games by name or key (game_names.py)."""
    t = str(g or "").strip().lower()
    import game_names as GN
    return t in GAMES or any(t in (n.lower(), k) for n, k, _m, _l in GN.GAMES)


def _site_shown(root, r):
    """site_checked is backed by a non-empty `site` reading or an `evidence` file on disk (repo-relative or native).
    An evidence string may name several paths joined by ';', and a path may be a glob: any one file on disk shows it
    (selftest_site_shown_evidence_list.py)."""
    if isinstance(r.get("site"), dict) and r["site"]:
        return True
    ev = r.get("evidence")
    for e in ev if isinstance(ev, list) else [ev]:
        if not isinstance(e, str):
            continue
        for part in e.split(";"):
            if not part.strip():
                continue
            p = native_to_here(part.strip())
            p = p if os.path.isabs(p) else os.path.join(root, p)
            if os.path.isfile(p) or any(os.path.isfile(g) for g in glob.glob(p)):
                return True
    return False


def _is_savegame(path):
    """An .rws file whose first 4 KB hold XML and a <savegame> element."""
    if not path.lower().endswith(".rws"):
        return False
    try:
        with open(path, "rb") as f:
            head = f.read(4096)
    except OSError:
        return False
    head = head[3:] if head.startswith(b"\xef\xbb\xbf") else head    # RimWorld writes a UTF-8 BOM
    return head.lstrip().startswith(b"<") and b"<savegame" in head


WALK_FIELDS = ("mod_sha", "mod_hash", "game_build", "active_mods")


WALK_READING = "version/walk_brief/walk_build_arrival_%d.json"     # under WALK_BRIEF_DIR; build_match.py walk-reading
WALK_READING_CMD = ("python3 src/RimMandrake/rimflow/build_match.py walk-reading --mod %s --savegame <the walk savegame> "
                    "(on the walk machine; it reads files only, never the bridge)")


def walk_reading_identity(root, mod, rec, mv, out):
    """walk_identity when his word passed the build match of this arrival (mv, his_word_move): the walk build is the
    walk reading of this arrival (WALK_READING, written by build_match.py walk-reading from the staged walk's files),
    which must name one build with all of WALK_FIELDS; a reading absent, unreadable or of two builds names none.
    design/specs/2026-11-29-his-word-passes-build-match/boundary.md, his-word-walk-build-reads-the-walk-reading."""
    p = WALK_READING % (rec.get("pre_human_arrivals") or 0)
    out.update(walk_reading=rel(mod, p), on_his_word=(mv.get("build_match_on_his_word") or {}).get("owner_event"))
    cmd = WALK_READING_CMD % mod
    d, err = read_json(root, mod, p)
    if d is None:
        out["why"].append("his word passed this arrival's build match, and no walk reading names the walk build (%s: "
                          "%s): write it with %s" % (rel(mod, p), err, cmd))
        return out
    rs = d.get("readings") if isinstance(d, dict) else None
    if not isinstance(rs, list) or not rs or not all(isinstance(r, dict) for r in rs):
        out["why"].append("the walk reading %s holds no readings: write one with %s" % (rel(mod, p), cmd))
        return out
    builds = {json.dumps([r.get(k) for k in WALK_FIELDS], sort_keys=True) for r in rs}
    if len(builds) > 1:
        out["why"].append("the walk reading %s names %d builds, so which one he walked is not known: delete it and "
                          "write one reading of the staged walk with %s" % (rel(mod, p), len(builds), cmd))
        return out
    r = rs[-1]
    for k in WALK_FIELDS + ("game", "deployed_folder", "savegame", "standin"):
        if r.get(k) is not None:
            out[k] = r[k]
    out["walk_reading_at"] = r.get("at")
    out["why"].extend("the walk reading %s: %s" % (rel(mod, p), w) for w in r.get("why") or [])
    out["why"].extend("the walk reading %s names no %s: write it again with %s" % (rel(mod, p), k, cmd)
                      for k in WALK_FIELDS if not out.get(k))
    return out


def walk_identity(root, mod, rec):
    """The build he walked, for the pass record: the last in-game visit's one mod_sha (read_ingame_exit's `build`) and
    the walk savegame's mod hash, game build and mod list in order (build_match.walk_build); when his word passed this
    arrival's build match (his_word_move), the walk reading instead (walk_reading_identity). -> {fields..., visit,
    visit_record, savegame, game, standin, why[]}; why non-empty: no build identity, so no pass."""
    n = max(1, len(ingame_openings(rec)))
    out = {"visit": n, "visit_record": rel(mod, "%s/visit_%d" % (INGAME_DIR, n)), "why": []}
    mv = his_word_move(rec)
    if mv is not None:
        return walk_reading_identity(root, mod, rec, mv, out)
    try:
        ex = read_ingame_exit(root, mod, n)
    except Exception as e:      # a reading that cannot run names no build
        out["why"].append("the walk build could not be read (%s: %s)" % (type(e).__name__, e))
        return out
    out["savegame"] = (ex.get("claimed") or {}).get("savegame")
    out["mod_sha"] = ex.get("build")
    bm = ex.get("build_match")
    walk = dict((bm or {}).get("walk") or {}, why=(bm or {}).get("walk_why") or [])   # the reading the match checked
    if not bm or not bm.get("read"):
        out["why"].append("visit %d's build match did not run, so its mod_sha is not known to be the walk build" % n)
    elif bm.get("rerun"):
        # a change since Stage 6 that touches checks: only those run again (owner, 2026-11-21)
        out["why"].append("visit %d's checks %s do not count on the walk build as deployed now (%s): run only those on "
                          "it" % (n, ", ".join(bm["rerun"][:12]), bm.get("worst")))
    elif bm.get("deploy"):
        out["why"].append("%s%s" % (STALE_WALK, bm["deploy"]))
    for k in ("mod_hash", "game_build", "active_mods", "game", "standin", "deployed_folder"):
        if walk.get(k) is not None:
            out[k] = walk[k]
    out["why"].extend(walk.get("why") or [])
    if not out["mod_sha"]:
        out["why"].append("visit %d's rows name no single mod_sha (the build it ran)" % n)
    out["why"].extend("the walk build names no %s" % k for k in WALK_FIELDS[1:] if not out.get(k)
                      and "the stand-in names no %s" % k not in out["why"])
    return out


def pass_cost(root, mod, rec):
    """A pass's cost: this version's spend rows (the record's and the Dispatch run rows since it was seeded, spend_rows)
    in weighted tokens. Tokens no row measured read UNMEASURED, never 0."""
    rows = version_spend_rows(root, mod, rec)     # an earlier version's Dispatch run rows are its cost, not this one's
    known = [x["tokens"] for x in rows if _num(x.get("tokens")) and row_unit(x) == TOKEN_UNIT]
    other = {}
    for x in rows:
        if _num(x.get("tokens")) and row_unit(x) != TOKEN_UNIT:
            other[row_unit(x)] = other.get(row_unit(x), 0) + x["tokens"]
    return {"weighted_tokens": sum(known) if known else UNM, "tokens_other": other, "entries": len(rows),
            "tokens_unmeasured": sum(1 for x in rows if not _num(x.get("tokens"))),
            "by_stage": spend_by_stage({"spend": rows}), "unit": TOKEN_UNIT}


def pass_record(root, mod, rec, owner, sha, t, wid):
    """The pass record of a version (Design Versions draft section 3.7): date, commit, his words, bars, evidence, cost
    in weighted tokens, cycles and the build he walked (wid: the walk_identity evaluate() validated, never a second
    reading). -> (relative path under the mod, dict)."""
    ev, _ = owner_event(root, owner)
    ids, ierr = locked_bars(root, mod)
    wb = "%s/arrival_%d.md" % (WALK_BRIEF_DIR, rec.get("pre_human_arrivals") or 0)
    return "%s/%s.json" % (PASS_RECORD_DIR, rec.get("version")), {
        "mod": mod, "version": rec.get("version"), "passed_on": iso(t), "commit": sha or UNM,
        "owner_said": {"event": str(owner), "tsn": str((ev or {}).get("tsn") or ""), "words": (ev or {}).get("ownerSaid")
                       or (ev or {}).get("byCard")},
        "bars": {"locked": ids, "read": ierr or ("no %s" % LOCKED_BARS if ids is None else None),
                 "record": rel(mod, LOCKED_BARS)},
        "evidence": [rel(mod, RECORD), wid["visit_record"], rel(mod, wb), rel(mod, "version/test_table.json")],
        "cost": pass_cost(root, mod, rec),
        "cycles": dict(rec.get("cycles") or {}, pre_human_arrivals=rec.get("pre_human_arrivals", 0)),
        "build": {k: v for k, v in wid.items() if k not in ("why",)}}


def pass_evidence(root, mod, rec, wid):
    """Read missing evidence on the walked build without launching checks."""
    tt, err = read_json(root, mod, "version/test_table.json")
    tests = (tt or {}).get("tests") or {}
    bars, bars_err = locked_bars(root, mod)
    bars = set(bars or ()) | {b["id"] for b in (tt or {}).get("bars") or [] if b.get("id")}
    notes = list(wid.get("why") or [])
    if err or bars_err:
        notes.extend(w for w in (err, bars_err) if w)
    checks = {k for k, t in tests.items() if t.get("kind") != "look"}
    checks.update(k for b in (tt or {}).get("bars") or [] for k in b.get("decides") or []
                  if (tests.get(k) or {}).get("kind") != "look")
    ran, certified = set(), set()
    old = wid.get("mod_sha")
    if old and SHA_RE.fullmatch(old):
        try:
            for t, runs in BM.check_runs(root, mod).items():
                if t not in tests or not str(tests[t].get("kind", "")).startswith("live"):
                    continue
                if any(LK.same_build(row, wid) and not LK.spoiled(row)
                       and str(row.get("verdict", "")).upper() in ("PASS", "FAIL")
                       and all(not wid.get(f) or wid[f] == row.get(f) for f in WALK_FIELDS[1:])
                       for _, row in runs):
                    ran.add(t)
            # Offline stamps hash their inputs in the current tree. Credit them only on matching mod files.
            if _g(root, "diff", "--quiet", old, "--", BM.RR.mod_root(mod)).returncode == 0:
                for k, t in tests.items():
                    if t.get("kind") != "offline":
                        continue
                    build = JC.test_build(root, t)
                    stamp = JC.effective_stamp(root, mod, k, t, build)
                    if build and stamp.get("ran") and stamp.get("build") == build and (
                            stamp.get("command") in (None, t.get("command"))):
                        ran.add(k)
                cv = certificate(root, mod)
                refused = {r["bar"] for r in cv["rows"] if r["status"] == "REFUSED"}
                stamps = [r for r in cv["rows"] if r["clause"] == "ran_on_this_build" and r["status"] == "PASS"]
                ran.update(r["test"] for r in stamps if r.get("test"))
                if "*" not in refused:
                    certified = {r["bar"] for r in stamps} - refused
                notes.extend(cv.get("did_not_run") or [])
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            notes.append("check evidence could not be read: %s" % e)
    return {"checks": sorted(checks - ran), "bars_without_certificate": sorted(bars - certified), "notes": notes}


def record_owner_pass(root, mod, *, words=None, event=None, by="BENCH", why="His pass of this version",
                      confirmed=None, evidence_note=None):
    """Record his pass without consulting stage order or requesting machine evidence."""
    rec = load(root, mod)
    if not rec or not _semver(rec.get("version")):
        return {"ok": False, "why": "%s has no versioned stage record" % mod}
    ev = None
    if event:
        ev, reason = owner_event(root, event)
        if ev is None:
            return {"ok": False, "why": reason}
        words = ev.get("ownerSaid") or ev.get("byCard")
    if not words or not words.strip() or PASS_REFUSED.search(words):
        return {"ok": False, "why": "supply his words passing this version or their OWNER event"}
    prp = "%s/%s.json" % (PASS_RECORD_DIR, rec["version"])
    if rec["stage"] == "passed":
        # A retry uses the existing record and completes any interrupted publish or tag.
        saved, _ = read_json(root, mod, prp)
        if not saved:
            return {"ok": False, "why": "%s is already passed but its pass record could not be read" % mod}
        paths = None
        if not _not_own_repo(root):
            pending = _g(root, "status", "--porcelain", "--", rel(mod, prp)).stdout
            unpublished = _g(root, "log", "--format=%H", "origin/main..HEAD", "--", rel(mod, prp)).stdout
            if pending or unpublished:
                paths = pass_paths(root, mod, [prp], read_text(root, mod, "journal.md") is not None)
        return dict(tag_pass(root, mod, rec["version"], paths=paths, slender=True), ok=True)
    tag_note = None
    try:
        taken = pass_tag_taken(root, mod, rec["version"], remote=True)
        if taken:
            return {"ok": False, "tag_taken": taken, "why": "a different commit already has tag %s" % taken}
    except (OSError, subprocess.SubprocessError) as e:
        tag_note = "the remote tag lookup could not be read before the pass (%s)" % e
    n = max(1, len(ingame_openings(rec)))
    wid = {"visit": n, "visit_record": rel(mod, "%s/visit_%d" % (INGAME_DIR, n)), "why": []}
    reading = WALK_READING % (rec.get("pre_human_arrivals") or 0)
    if read_text(root, mod, reading) is not None:
        wid = walk_reading_identity(root, mod, rec, {}, wid)
    elif rec["stage"] == "his_walk":
        wid = walk_identity(root, mod, rec)
        if wid["why"]:
            # Without a saved walk reading the last visit's source cannot identify the build he actually walked.
            wid.pop("mod_sha", None)
    if evidence_note:
        wid["why"].append(evidence_note)
        wid.pop("mod_sha", None)
    if not wid.get("mod_sha"):
        wid["why"].append("the recorded walk does not identify its source build")
    if tag_note:
        wid["why"].append(tag_note)
    try:
        gaps = pass_evidence(root, mod, rec, wid)
    except Exception as e:  # an unreadable evidence record is a pass note
        gaps = {"checks": [], "bars_without_certificate": [], "notes": ["evidence could not be read: %s" % e]}
    rev = _g(root, "rev-parse", "HEAD")
    res = {"ok": True, "from": rec["stage"], "to": "passed", "verdict": {"passed": []},
           "revision": (rec["stage"], rec["version"], len(rec.get("moves") or []))}
    return _write_advance(root, mod, "passed", by, why, res, owner=event or words,
                          waits_on="his next scope decision",
                          confirmed_extra=dict(confirmed or {}, pass_note=rel(mod, prp)),
                          owner_pass={"commit": rev.stdout.strip(), "build": wid, "unchecked": gaps,
                                      "authority": {"event": event, "tsn": str(ev["tsn"]) if ev else "", "words": words}})


# ---- the pass tag (owner, 2026-11-20: "Make sure we TAG each finished version of a mod so we can easily come precisely
# back to it, please. This should become policy."; item RIMMANDRAKE_TAG_EACH_PASSED_MOD_VERSION_PIPELINE_DOES_IT).
# Boundary: design/specs/2026-11-20-maturation-pass-tag/boundary.md. The pass is written once and never replaced, so a
# tag that cannot be made or pushed is RETRIED (`tag-pass`), reported as res["untagged"], never a silent success.

PASS_TAG = "mod/%s/v%s"


def _g(root, *a, timeout=120):  # budget: class=call
    return subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, timeout=timeout)


def _not_own_repo(root):
    """-> None when root is itself the top of a git clone, else why not (never a folder inside some other clone; a git
    that cannot run is named, so the untagged pass says so)."""
    try:
        r = _g(root, "rev-parse", "--show-toplevel", timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "git could not run in %s: %r" % (root, e)
    if r.returncode:
        return "%s is not inside a git clone" % root
    top = os.path.realpath(r.stdout.strip())
    return None if top == os.path.realpath(root) else "%s is inside the clone %s, not its top" % (root, top)


def pass_tag_taken(root, mod, version, *, remote=False):
    """Return the occupied tag name. Optionally check the remote for a tag this clone has never fetched."""
    name = PASS_TAG % (mod, version)
    if _not_own_repo(root):
        return None          # nothing to read: tag_pass then names the cause as untagged, step land
    ref = "refs/tags/" + name
    if _g(root, "rev-parse", "-q", "--verify", ref, timeout=30).returncode == 0:
        return name
    if remote:
        result = _g(root, "ls-remote", "--tags", "origin", ref)
        if result.returncode:
            raise OSError(result.stderr.strip() or "git ls-remote exit %s" % result.returncode)
        if result.stdout.strip():
            return name
    return None


def pass_paths(root, mod, first, journal):
    """The repo-relative files one pass move wrote: the pass record(s), the stage record, the journal, and the mod's
    own ledger/ files that changed (ledger_stage_move)."""
    base = os.path.join("design", "concepts", mod)
    out = [os.path.join(base, p) for p in sorted(first)] + [os.path.join(base, RECORD)]
    if journal:
        out.append(os.path.join(base, "journal.md"))
    if not _not_own_repo(root):
        st = _g(root, "status", "--porcelain", "-z", "--untracked-files=all", "--", os.path.join(base, "ledger"))
        out += [e[3:] for e in st.stdout.split("\0") if len(e) > 3 and e[3:] not in out] if st.returncode == 0 else []
    return out


def _remote_tag(root, name):
    """-> (commit the tag peels to on origin or None, error text or None), read with ls-remote."""
    try:
        r = _g(root, "ls-remote", "origin", "refs/tags/%s^{}" % name, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, repr(e)
    if r.returncode:
        return None, (r.stderr or "").strip()
    return (r.stdout.split()[0] if r.stdout.strip() else None), None


def tag_pass(root, mod, version, paths=None, *, slender=False):
    """Land (when paths are given) and tag one passed version: the annotated tag mod/<Mod>/v<version> on the commit
    that records the pass, pushed to origin and read back with ls-remote. -> {"tag": {name, commit, pushed}} (with
    "already": True when origin had it), or {"untagged": {name, step, why, retry}}, step land/tag/push/verify."""
    name = PASS_TAG % (mod, version)
    retry = "python3 src/RimMandrake/rimflow/maturation.py tag-pass %s --version %s" % (mod, version)

    def fail(step, why):
        return {"untagged": {"name": name, "step": step, "why": why, "retry": retry}}
    import visit_fix_reads as VFR
    try:
        paperwork = VFR.paperwork(root, mod)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return fail("paperwork", "visit paperwork could not be read: %s" % exc)
    if paperwork:
        return fail("paperwork", "; ".join(paperwork))
    why = _not_own_repo(root)
    if why:
        return fail("land", "%s: nothing is committed, tagged or pushed" % why)
    prp = os.path.join("design", "concepts", mod, PASS_RECORD_DIR, "%s.json" % version)
    if paths:
        pub = os.path.join(root, "publish")
        if not os.access(pub, os.X_OK):
            return fail("land", "no executable publish at %s" % pub)
        try:
            fetched = _g(root, "fetch", "-q", "origin", "main")
            if fetched.returncode:
                return fail("land", "git fetch: %s" % fetched.stderr.strip())
            subject = "%s %s PASSED: pass record, stage record and journal (maturation.py)" % (mod, version)
            if slender:
                subject = "slender: record " + subject
            r = subprocess.run([pub, "-m", subject] + list(paths), cwd=root, capture_output=True, text=True,
                               timeout=21600)  # budget: class=publish
        except (OSError, subprocess.TimeoutExpired) as e:
            return fail("land", "publish: %r" % (e,))
        m = re.search(r"^PUBLISHED ([0-9a-f]{7,40})", r.stdout or "", re.M)
        if r.returncode or not m:
            tail = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-3:]
            return fail("land", "publish exit %d: %s" % (r.returncode, " | ".join(tail)))
        sha = _g(root, "rev-parse", m.group(1) + "^{commit}").stdout.strip()
    else:
        # budget: class=call
        _g(root, "fetch", "-q", "origin", "main", timeout=180)     # best effort: a stale origin/main only misses
        added = _g(root, "log", "--diff-filter=A", "--format=%H", "origin/main", "--", prp)
        sha = (added.stdout.split() or [""])[0] if added.returncode == 0 else ""
        if not sha:
            return fail("land", "no commit on origin/main adds %s" % prp)
    if not sha:
        return fail("land", "the PUBLISHED commit could not be read back")
    have = _g(root, "rev-parse", "-q", "--verify", "refs/tags/%s^{commit}" % name)
    made = have.returncode != 0
    if not made and have.stdout.strip() != sha:
        return fail("tag", "the clone's tag %s names %s, not the pass commit %s" % (name, have.stdout.strip()[:10],
                                                                                    sha[:10]))
    if made:
        t = _g(root, "tag", "-a", "-m", "%s %s passed: the commit that records the pass (%s)" % (mod, version, prp),
               name, sha)
        if t.returncode:
            return fail("tag", "git tag: %s" % (t.stderr or "").strip())
    on, _ = _remote_tag(root, name)
    if on == sha:
        return {"tag": {"name": name, "commit": sha, "pushed": True}, "already": not made}
    if on:
        return fail("push", "origin's tag %s names %s, not the pass commit %s" % (name, on[:10], sha[:10]))
    try:
        # budget: danger=a hung push holds the pass; never reached in the 14 days to 2026-11-24; no record of its run
        p = _g(root, "push", "origin", "refs/tags/" + name, timeout=240)
    except (OSError, subprocess.TimeoutExpired) as e:
        return fail("push", repr(e))
    if p.returncode:
        return fail("push", " | ".join((p.stderr or "").strip().splitlines()[-3:]))
    on, err = _remote_tag(root, name)
    if on != sha:
        return fail("verify", "after the push origin shows %s for %s (%s)" % (on, name, err or "read"))
    return {"tag": {"name": name, "commit": sha, "pushed": True}}


def tag_line(res):
    """One line for a CLI, or None: TAGGED ..., or PASSED BUT NOT TAGGED ... with the retry command."""
    if res.get("untagged"):
        u = res["untagged"]
        return "PASSED BUT NOT TAGGED: %s, step %s: %s. Retry: %s" % (u["name"], u["step"], u["why"], u["retry"])
    if res.get("tag"):
        t = res["tag"]
        return "TAGGED %s on %s, on origin (ls-remote)%s" % (t["name"], t["commit"][:10],
                                                              ", already there" if res.get("already") else "")
    return None


# ---- a failed or unmeasured line is classed (owner, 2026-11-20, RIMMANDRAKE_ENACT_WRONG_CHECK_FIXED_IN_SITTING_NOT_
# RETURNED and RIMMANDRAKE_RESUME_WRONG_CHECK_WORKER_WITH_MOD_FIX_EXTENSION; standing_rulings §Touching code has a cost):
# the mod is wrong (MOD), the check is wrong (HARNESS) or the staged scene is wrong (SITE), the classes of skill
# live-debugging-proof-harness. A wrong check or scene a bar needs is repaired in the sitting and counts only when seen
# FAIL on a plant and PASS on the real build; one no bar needs is removed from the test table. A mod fault the driver
# can fix is fixed in the sitting with a before/after test, and one fresh reader checks that fix. Only a mod fault not
# fixed, or a bar left undecided, sends the mod back. Boundary: design/specs/2026-11-20-wrong-check-fixed-in-sitting/

WRONG_CLASSES = ("HARNESS", "SITE")
FIX_REVIEWS = "fix_reviews.jsonl"
STALE_WALK = "the walk build is not the current source: "   # the exit reason the tick's autodeploy act cures
BLIND_MATCH = "the build match could not look "   # a read that ends by itself (ENOMEM): the tick waits and reads again


def _commit_words(v):
    """-> the commit hashes in v (one, or several space- or comma-separated); [] when v is empty or any word is not a
    commit hash."""
    words = str(v or "").replace(",", " ").split()
    return words if words and all(SHA_RE.match(w) for w in words) else []


def repair_shown(r):
    """-> None when row r's `repair` shows the repaired check both ways: the repair commit, and a planted reading (what
    was planted, its command, verdict FAIL). The row's own verdict is the real-build reading. Else -> why not."""
    rp = r.get("repair")
    if not isinstance(rp, dict):
        return "its `repair` is not a record"
    pl = rp.get("planted") if isinstance(rp.get("planted"), dict) else {}
    miss = [w for w, bad in (
        ("class HARNESS (check wrong) or SITE (scene wrong)", str(rp.get("class", "")).upper() not in WRONG_CLASSES),
        # a repair made in two commits names both (RIMMANDRAKE_ACCEPT_REPAIR_RECORD_NAMING_TWO_COMMITS_NOT_ONE); every
        # word must still be a commit hash
        ("repair commit", not _commit_words(rp.get("commit"))),
        ("planted reading", not pl),
        ("plant (what was planted)", pl and not str(pl.get("plant") or "").strip()),
        ("command for the planted reading", pl and not str(pl.get("command") or "").strip()),
        ("planted reading that reads FAIL", pl and str(pl.get("verdict", "")).upper() != "FAIL")) if bad]
    return ("its repair names no %s" % ", no ".join(miss)) if miss else None


def reasons_said(why, n=3):
    """-> the first n of an exit's reasons whole, joined by '; ', and when more stand, how many more and the first words of
    each, so no reader takes the first n for the whole list (FlowWorks visit 14, 2026-11-29: five reasons, three shown,
    and the driver wrote that the exit waited only for two review lines; RIMMANDRAKE_COUNT_EXIT_REASONS_PAST_THE_FIRST_THREE)."""
    why = [str(w) for w in why or []]
    head = "; ".join(why[:n])
    rest = why[n:]
    if not rest:
        return head
    return "%s; and %d more: %s" % (head, len(rest), "; ".join(w if len(w) <= 90 else w[:90] + "..." for w in rest))


def mod_fix_shown(r):
    """-> None when row r's `mod_fix` shows the mod fixed in the sitting: its commit, and a before/after test (red: an rc
    non-zero, green: every rc 0, each side naming its command). Else -> why not."""
    mf = r.get("mod_fix")
    if not isinstance(mf, dict):
        return "its `mod_fix` is not a record"
    red, green = _rcs(mf.get("red")), _rcs(mf.get("green"))
    miss = [w for w, bad in (
        ("fix commit", not SHA_RE.match(str(mf.get("commit") or ""))),
        ("red run (an rc non-zero before the fix)", not any(isinstance(c, int) and c != 0 for c in red)),
        ("green run (rc 0 after the fix)", not green or any(c != 0 for c in green)),
        ("command for each run", not (_side_cmds(mf, "red") and _side_cmds(mf, "green")))) if bad]
    return ("its mod fix names no %s" % ", no ".join(miss)) if miss else None


FIX_CHAIN_ENDED = "the fix chain ends: "     # an exit reason: a reader's fix whose validator fixed again (no third read)
READER_FIXED = "fixed"              # a review verdict: the reader found a fault in the fix and fixed it itself
CONDUCTOR_READER = "CONDUCTOR"      # the reader name of the Conductor's own reading, the one read after a chain ends


def _names(x, key):
    """True when review row x is about fix `key`: its `fix` or blind `fault` equals key, or both are commits and one is a
    prefix of the other (a short sha in a review, the full one in a record)."""
    k = str(key or "").strip()
    for v in (x.get("fix"), x.get("fault")):
        v = str(v or "").strip()
        if k and v and (v == k or (SHA_RE.match(v) and SHA_RE.match(k) and (v.startswith(k) or k.startswith(v)))):
            return True
    return False


def run_lineage(unit):
    """-> the units of unit's run chain: itself, and the runs it carries on (`continued_from`, `continue_root` of its
    detached record). Just itself when no record reads: a run with no record continues nothing that this can see."""
    import detached_helper as DH
    u = str(unit or "").strip()
    out = {u} - {""}
    rec = DH.read_record(u) if u else None
    if not isinstance(rec, dict):
        # no detached record (a hand run, a fixture): the boundary page's a-validator-outside-the-records
        return out
    out |= {str(rec[k]).strip() for k in ("continued_from", "continue_root") if str(rec.get(k) or "").strip()}
    return out


def review_state(reviews, key, maker, lineage=None):
    """-> {"state": sound | unsound | owed | ended, "why", "chain"}: how fix `key` (its `fix` commit or blind `fault` id)
    stands on the `fix_reviews.jsonl` rows. One fresh reader that did not make the fix reads it once (owner, 2026-11-20:
    "I agree with your blind judge -> fresh reader argument."). A reader that sees a fault it can fix, fixes it (owner,
    2026-11-25: "A blind judge absolutely CAN fix and SHOULD fix! But it would then require a new blind judge run to
    validate its work thereafter."): its row reads `fixed` with `fixed_at` (its commit) and its `red`/`green`, and is no
    pass. One new fresh reader, a run that made neither fix and carries on neither run (`lineage`), reads that fix
    (rows keyed by `fixed_at`). When that validator fixes too, the chain ends: no third read; only a row by the Conductor
    (reader CONDUCTOR) on the last fix decides, and until one, the state is `ended`. `chain` lists each reader's fix."""
    lineage = lineage or run_lineage
    rows = [x for x in reviews or [] if isinstance(x, dict)]
    if not maker:
        return {"state": "owed", "why": "the fix names no unit, so its reader cannot be shown to be another", "chain": []}
    barred = set(lineage(maker)) | {str(maker).strip()}
    chain, cur = [], key
    for depth in (0, 1):
        mine = [x for x in rows if _names(x, cur)]
        valid = [x for x in mine if str(x.get("reader") or "").strip()
                 and not (set(lineage(str(x["reader"]).strip())) & barred)]
        if not valid:
            if not depth:
                why = ("no fresh reader has read it" if not mine else "its review names no reader, or the unit that "
                       "made the fix (%s)" % maker)
            else:
                f = chain[-1]
                why = ("its reader %s found a fault and fixed it at %s%s; that reading is no pass of its own fix: one "
                       "new fresh reader, a run that made neither fix and starts fresh, reads %s once%s" % (
                           f["reader"], f["fixed_at"], "" if f["shown"] else " (its red then green is not shown: %s; "
                           "the validator runs its test at the parent and at the fix)" % f["shown_why"], f["fixed_at"],
                           "" if not mine else " (a row on it by a run that made a fix is not counted)"))
            return {"state": "owed", "why": why, "chain": chain}
        x = valid[-1]
        reader, verdict = str(x["reader"]).strip(), str(x.get("verdict", "")).lower()
        if verdict == "sound":
            return {"state": "sound", "why": None if not chain else "read sound by %s after %s's fix at %s" % (
                reader, chain[-1]["reader"], chain[-1]["fixed_at"]), "chain": chain}
        if verdict != READER_FIXED:
            return {"state": "unsound", "why": "its reader %s read it %s: %s" % (
                reader, x.get("verdict") or "with no verdict", x.get("why") or "no reason given"), "chain": chain}
        at = str(x.get("fixed_at") or "").strip()
        if not SHA_RE.match(at):
            return {"state": "unsound", "why": "its reader %s found a fault (%s) and names no commit of its fix "
                    "(`fixed_at`): the fault stands" % (reader, x.get("why") or "no reason given"), "chain": chain}
        shown = mod_fix_shown({"mod_fix": {"commit": at, "red": x.get("red"), "green": x.get("green")}})
        chain.append({"reader": reader, "fixed_at": at, "shown": shown is None, "shown_why": shown,
                      "why": x.get("why")})
        barred |= set(lineage(reader)) | {reader}
        cur = at
    con = [x for x in rows if _names(x, cur) and str(x.get("reader") or "").strip().upper().startswith(CONDUCTOR_READER)]
    if con:
        v = str(con[-1].get("verdict", "")).lower()
        return {"state": "sound" if v == "sound" else "unsound", "why": "the Conductor read the last fix %s %s: %s" % (
            cur, con[-1].get("verdict") or "with no verdict", con[-1].get("why") or "no reason given"), "chain": chain}
    return {"state": "ended", "why": FIX_CHAIN_ENDED + "reader %s fixed this fix at %s, and its validator %s fixed again "
            "at %s; there is no third read: the Conductor reads %s and writes a row with reader %s (sound or unsound)" % (
                chain[0]["reader"], chain[0]["fixed_at"], chain[1]["reader"], chain[1]["fixed_at"], cur,
                CONDUCTOR_READER), "chain": chain}


def review_sound(reviews, key, maker, lineage=None):
    """-> (True, None) when fix key reads sound (review_state), else (False, why)."""
    r = review_state(reviews, key, maker, lineage)
    return (True, None) if r["state"] == "sound" else (False, r["why"])


def fix_reviews(path):
    """-> the rows of a fix_reviews.jsonl: [] when no reader has written the file yet (each fix then reads owed). A
    file that is there and cannot be read raises, so the exit reads not met by name (evaluate turns a raise into a
    refusal), never as "no review"."""
    if not os.path.exists(path):
        return []
    rows = _jsonl(path)
    if rows is None:
        raise ValueError("%s is there and cannot be read" % path)
    return rows


def _said(r, field):
    return len(str(r.get(field) or "").split()) >= EXPLAIN_WORDS


def line_class(r, earlier, tt=None):
    """-> how a check's last row r counts at the exit: pass | mod (the mod is wrong and not fixed in the sitting: the
    road back) | not_counted (a needed check or scene that is repaired and not shown both ways, or said unrepaired, and
    keeps an `owner`: it blocks through its undecided bar) | unclassed (a FAIL or UNMEASURED with no class) | unhandled
    (classed wrong, and neither repaired nor owned). read_ingame_exit turns a wrong line that no bar needs into
    needless. earlier: the classes of the check's earlier real FAIL rows (never HARNESS or SITE)."""
    v, cls = str(r.get("verdict", "")).upper(), str(r.get("class", "")).upper()
    if earlier:
        if set(earlier) == {"MOD"} and v == "PASS" and mod_fix_shown(r) is None:
            return "pass"           # fixed in the sitting; its fresh reader is read separately
        return "mod" if "MOD" in earlier else "unclassed"
    if "repair" in r:
        if v == "PASS" and repair_shown(r) is None:
            return "pass"
        return "not_counted" if str(r.get("owner") or "").strip() else "unhandled"
    if v == "PASS":
        return "pass"
    if cls == "MOD":
        return "mod"
    if cls in WRONG_CLASSES:
        return "not_counted" if _said(r, "unrepaired") and str(r.get("owner") or "").strip() else "unhandled"
    return "unclassed"


def _not_counted_why(r):
    if "repair" in r:
        return "repaired and not shown both ways: %s; owner %s" % (
            repair_shown(r) or "its re-run reads %s" % r.get("verdict"), r.get("owner"))
    return "unrepaired: %s; owner %s" % (r.get("unrepaired"), r.get("owner"))


LANE_ROWS_BY = "testq/visit_rows.py"    # the `by` that the test lane writes on its rows (Utils/testq/visit_rows.py)


# the early look's grid key (early_look.save_lines puts it in the visit folder): a note for him, never a driver's record.
# One written before visit 1 opened read the visit as driven (Ignition, 2026-12-03: 13 live rows went to visit 2).
EARLY_LOOK_KEY = "early_look_grid_key.md"


def lane_rows_only(d):
    """True when a visit folder holds no driver's record: nothing but the test lane's rows, the early look's grid key
    (EARLY_LOOK_KEY), a fresh reader's FIX_REVIEWS, or some of them. An empty folder is False. The lane may write its
    rows before any driver opens the visit, so the folder is no driver's record (FlowWorks visit 10, 2026-11-24: 3 rows
    from Steve1 read as a visit that ended without its exit block, and no driver launched). The reader of a mod fix on a
    builder's early row writes FIX_REVIEWS here because the exit tells it to (Ignition visit 1, 2026-12-04). A row of
    another writer, a torn row, another file: False."""
    names = os.listdir(d)
    rest = [x for x in names if x not in (EARLY_LOOK_KEY, FIX_REVIEWS)]
    if rest != ["rows.jsonl"]:
        return bool(names) and not rest
    rows = _jsonl(os.path.join(d, "rows.jsonl"))
    return bool(rows) and all(isinstance(r, dict) and r.get("by") == LANE_ROWS_BY for r in rows)


# Owner, 2026-11-24 ("go"): full-list testing is retired until the integration phase, and a walk save stands on the mod's small
# list. The rule binds a visit that opens after it: a save staged before keeps its list.
SMALL_LIST_FROM = "2026-11-24T10:20:00-08:00"      # the first briefs that say so landed at 9:55 AM (f99cf6b71e)


def walk_small_list_why(root, mod, n, walk):
    """-> None, or why the mod's small list lacks a mod it needs, or visit n's walk savegame is not on that list (small_list.py). A visit that opened before
    SMALL_LIST_FROM, a stand-in walk and a mod with no small_list.json are not judged; a list that cannot be read is said."""
    if not walk or walk.get("standin") or not walk.get("active_mods"):
        return None
    rec = load(root, mod)
    at = ingame_openings(rec).get(n) or rec.get("since")
    try:
        if dt.datetime.fromisoformat(at) < dt.datetime.fromisoformat(SMALL_LIST_FROM):
            return None
    except (TypeError, ValueError) as e:
        return "when visit %d opened could not be read (%r: %s), so the walk savegame's list is not checked" % (n, at, e)
    try:
        import small_list as SL
        faults = SL.list_faults(root, mod)
        return "; ".join(faults) if faults else SL.walk_save_why(root, mod, walk["active_mods"])
    except Exception as e:      # noqa: BLE001  (a list that cannot be read counts nothing)
        return "the mod's small list could not be read (%s: %s), so the walk savegame's list is not checked" % (
            type(e).__name__, e)


def walk_letter(root, mod):
    """-> the letter of the game he walks the mod on: the game that holds the last in-game visit's walk savegame
    (build_match.walk_letter), else "a"."""
    ns = visit_numbers(root, mod)
    for k in reversed(ns):
        blk = ingame_exit_block(read_text(root, mod, "%s/visit_%d/SUMMARY.md" % (INGAME_DIR, k)))
        if blk and blk.get("savegame"):
            return BM.walk_letter(blk["savegame"])
    return "a"


def ledger_build(r):
    """-> the build that the scene verdict ledger reads row r's check at: the repair commit when r reruns a repaired check
    or scene (its `repair` names the commit; the row keeps the deployed build's mod_sha), else r's mod_sha. The rerun ran
    the repaired scene, so it counts, and a run that the repair made wrong reads OTHER BUILD (Ignition visit 3,
    2026-12-05: sc_breathing's rerun at bc6367fed8d read OTHER BUILD against mod_sha d51d4b67e6e, NO VALID RUN)."""
    r = r or {}
    rp = r.get("repair") if isinstance(r.get("repair"), dict) else {}
    words = _commit_words(rp.get("commit")) if rp else []
    return words[-1] if words else r.get("mod_sha")


def _ledger_relation(root, mod, specs):
    """-> relation(scene, old build, new build) for scene_verdicts: True when the change does not touch what the scene
    reads (rerun_relation.py), False when it does, None when that cannot be read (the run then counts for nothing)."""
    def rel(scene, old, new):
        try:
            r = BM.RR.relate(root, mod, {scene: specs.get(scene) or {}}, {scene: {"mod_sha": old}}, new=new)
            st = (r["rows"].get(scene) or {}).get("state")
        except Exception:  # noqa: BLE001  an unreadable relation is unknown, and unknown never keeps a verdict
            return None
        return True if st == "untouched" else False if st == "touched" else None
    return rel


def _early_after_prev_visit(root, mod, n, early):
    """-> the rows of `early` (before_visit == n) not superseded in time by visit n-1's own rows.jsonl. An early row
    stamped before_visit == n while visit n-1 was still open has `at` earlier than visit n-1's rows and is already part
    of visit n-1's record, not a new builder run opening visit n. When visit n-1 has no readable timed rows, or a row
    has no readable `at`, the row stays (could not look: never drop)."""
    if n <= 1 or not early:
        return list(early or [])
    prev_rows = _jsonl(os.path.join(mod_dir(root, mod), INGAME_DIR, "visit_%d" % (n - 1), "rows.jsonl"))
    if not prev_rows:
        return list(early)
    prev_ts = [t for t in (BM._at(r) for r in prev_rows) if t is not None]
    if not prev_ts:
        return list(early)
    prev_max = max(prev_ts)
    return [r for r in early if CA.overrules_reading(r) or BM._at(r) is None or BM._at(r) >= prev_max]


def read_ingame_exit(root, mod, n, tt=None, *, deploy_stamp=False):
    """-> {visit, state, why[], claimed, rows}: the program's reading of visit n's exit. state: absent (no visit_n folder,
    or one that holds only the test lane's rows, lane_rows_only: its driver is still owed) | no_exit_block (no Exit block with the four keys: a visit in progress, or one that ended without writing it) | met |
    not_met. Dispatch can forecast with the composed deploy's stamp. See the record layout above this section."""
    if tt is None:
        tt, _ = read_json(root, mod, "version/test_table.json")
    base = "%s/visit_%d" % (INGAME_DIR, n)
    d = os.path.join(mod_dir(root, mod), base)
    out = {"visit": n, "record": rel(mod, base), "why": [], "paperwork_why": [], "rows": {}}
    summary = read_text(root, mod, base + "/SUMMARY.md")
    early, early_after, early_problem = [], [], None
    try:
        _all_early = BM.early_rows(root, mod)
        early = [dict(r, _early=True) for r in _all_early if r["before_visit"] == n]
        # n is the newest visit: an early row stamped for a later visit is newer than visit n's rows and decides its
        # check here (rows count across visits and games; owner, 2026-12-05; build_match._visit_rows)
        if n >= max(visit_numbers(root, mod) + [0]) and visit_open(root, mod, n):
            early_after = [dict(r, _early=True) for r in _all_early if r["before_visit"] > n]
        elif n >= max(visit_numbers(root, mod) + [0]):
            # the Conductor's assertion speaks for the mod now: it counts at the newest visit, open or closed
            early_after = [dict(r, _early=True) for r in _all_early if r["before_visit"] > n and CA.overrules_reading(r)]
    except ValueError as e:
        early_problem = str(e)
    visit_exists = os.path.isdir(d)
    lane_only = visit_exists and lane_rows_only(d)
    no_driver = not visit_exists or lane_only or not os.listdir(d)
    builder_rows = no_driver and not summary and bool(_early_after_prev_visit(root, mod, n, early) or early_problem)
    if (not visit_exists or lane_only) and not builder_rows:
        out["state"] = "absent"
        return out
    blk = ingame_exit_block(summary)
    out["claimed"] = blk
    if not builder_rows and (not blk or not all(k in blk for k in INGAME_KEYS)):
        out["state"] = "no_exit_block"
        # no SUMMARY.md at all: no driver opened the record, though other writers (a ticket's visit-row, its scripts/
        # and evidence/) may have put files here; the Dispatch step owes the visit's driver when it has no launch of
        # its own for the visit (maturation_dispatch.decide_ingame; Pyrelands visit 2, 2026-12-11)
        out["no_summary"] = not os.path.exists(os.path.join(d, "SUMMARY.md"))
        out["why"].append("%s/SUMMARY.md has no Exit block with %s%s" % (
            rel(mod, base), ", ".join(INGAME_KEYS), "" if blk is None else " (found: %s)" % (", ".join(sorted(blk))
                                                                                            or "none")))
        return out
    why = out["why"]
    if builder_rows:
        out.update(record=rel(mod, EARLY_FILE), builder_rows=True)
        blk = {"exit_met": True, "ingame_rows": {}, "strange_open": 0, "savegame": None}
    if not blk["exit_met"]:
        why.append(DRIVER_SAYS_FALSE)
    checks = ingame_tests(tt)
    if not checks:
        why.append("the test table names no stage-6 in-game check (kind live*, stage 6)")
    for t, f in LK.table_flaws(tt).items():
        why.append("%s%s: %s" % ("" if t.startswith("bar ") else "in-game check ", t, "; ".join(f)))
    rows_path = os.path.join(d, "rows.jsonl")
    rows = _jsonl(rows_path)
    if rows is None and (not builder_rows or os.path.lexists(rows_path)):
        why.append("rows.jsonl is missing or unreadable")
    if early_problem:
        why.append("%s: no run's outcome is known to be clear" % early_problem)
    own = BM._time_order_rows(list(rows or []) + early_after) if early_after else list(rows or [])
    rows = early + own
    # a check this visit did not run keeps the last row of the latest earlier visit that ran it (owner, 2026-11-21:
    # only the checks a change touches run again); the build match below decides whether that row still counts
    # (a spoiled run speaks for nobody: a check with only spoiled runs here keeps its earlier row too, live_kinds.py)
    ran_here = {r.get("test") or r.get("id") for r in rows or [] if not LK.spoiled(r)}
    here = {r.get("test") or r.get("id") for r in rows or []}
    # visit 1 of a new Design Version carries the rows of the earlier versions the same way (visit 0, _version)
    prev = BM.carried_rows(root, mod, n - 1)
    carried, carried_newer = {}, []
    for t, r in prev.items():
        if not t:
            continue
        if t not in ran_here and not (t in here and LK.spoiled(r)):
            carried[t] = r
        elif not LK.spoiled(r):
            tc = BM._at(r)
            here_t = [x for x in rows if (x.get("test") or x.get("id")) == t and not LK.spoiled(x)]
            if tc is not None and here_t and all(x.get("_early") and BM._at(x) is not None and BM._at(x) < tc
                                                 for x in here_t):
                carried_newer.append(r)
    # a check whose newest row is the earlier visit's, newer than every early row here, is carried as well
    carried_ids = set(carried) | {r.get("test") or r.get("id") for r in carried_newer}
    rows = [carried[t] for t in sorted(carried)] + list(rows or []) + carried_newer
    # an earlier row counts against its check only as a real FAIL: an UNMEASURED row (a run the 540 s command bound
    # split) or a FAIL the driver classed HARNESS or SITE (the check or the scene was wrong) spends nothing (standing_
    # rulings, No trial is spent by a system failure, and §Touching code has a cost); the last row decides (line_class)
    # what the kind of the scene and the outcomes of its runs say (live_kinds.py; None: old rows, read as they always were)
    last, earlier, sitting_fixes, specs = {}, {}, {}, dict(checks)
    for r in rows or []:
        t = r.get("test") or r.get("id")
        if t:
            p = LK.as_old(last.get(t) or {})
            if str(p.get("verdict", "")).upper() == "FAIL" and str(p.get("class", "")).upper() not in WRONG_CLASSES \
                    and LK.earlier_fail(p, specs.get(t)) and LK.later(p, r) is r:
                earlier.setdefault(t, []).append(str(p.get("class", "")).upper() or "unclassed")
            nxt = LK.later(last.get(t), r)
            # A PASS row with a valid mod_fix settles preceding MOD FAILs so a later PASS re-run in the same visit
            # (after another fix) keeps the pass, while sitting_fixes still holds every mod_fix for fresh review.
            if nxt is r and str(LK.as_old(r).get("verdict", "")).upper() == "PASS" and earlier.get(t) \
                    and set(earlier[t]) == {"MOD"} and mod_fix_shown(r) is None:
                sitting_fixes.setdefault(t, []).append((r["mod_fix"], r.get("unit")))
                earlier[t] = []
            last[t] = nxt
    try:
        runs = BM.check_runs(root, mod, n)
    except ValueError as e:     # not read: an UNRESOLVED run may stand there, so the exit is not met, by name
        runs = {}
        why.append("the rows of every visit could not be read (%s): no run's outcome is known to be clear" % e)
    kinds = {t: LK.reading(x, runs.get(t)) for t, x in checks}
    # a check whose deciding row is the Conductor's assertion counts as a pass: no kind reading, earlier FAIL or scene
    # verdict ledger holds it (conductor_assert.py; the user, 2026-12-10: "overruling the judge and the testing scenarios")
    asserted = {t for t, _ in checks if CA.overrules_reading(last.get(t))}
    for t in asserted:
        kinds[t] = None
        earlier.pop(t, None)
        sitting_fixes.pop(t, None)
    out["asserted"] = {t: CA.words(last[t]) for t in sorted(asserted)}
    out["paused_raids"] = RP.read_scenes(root, mod, n, tt)
    lines_ = out["lines"] = {}
    hw_cands = [str(last[t].get("item") or last[t].get("owner") or "").strip()
                for t, _ in checks if t in last and _is_his_walk_marked(last[t])]
    hw_open, hw_err = _open_ledger_ids(root, hw_cands) if hw_cands else (set(), None)
    his_walk_deferred, hw_errors = [], {}
    for t, _ in checks:
        r, k = last.get(t), kinds[t]
        if r is not None and k is not None:
            r = last[t] = LK.as_old(k["use"])
            if k["mod"] and "MOD" not in earlier.get(t, ()):
                earlier.setdefault(t, []).append("MOD")
        cnt = line_class(r, earlier.get(t)) if r is not None else "no_row"
        if k is not None and r is not None and k["count"] in LK.HOLDS and cnt != "mod":
            cnt = k["count"]
        if r is not None and LK.outcome(r)[0] == LK.TO_HIS_EYE and cnt != "mod" and cnt not in LK.HOLDS and not earlier.get(t):
            cnt = "to_his_eye"
        hw_item = None
        if r is not None and _is_his_walk_marked(r) and not earlier.get(t):
            ok_hw, res_hw = his_walk_check_deferred(root, t, r, tt, open_items=hw_open, ledger_err=hw_err)
            if ok_hw and cnt not in ("unresolved", "refused", "tag"):
                cnt = "his_walk"
                hw_item = res_hw["item"]
                his_walk_deferred.append(res_hw)
            elif not ok_hw:
                hw_errors[t] = res_hw
        rp = r.get("repair") if r is not None and isinstance(r.get("repair"), dict) else {}
        cls = str(r.get("class") or rp.get("class") or "").upper() if r is not None else ""
        lines_[t] = {"count": cnt, "class": cls or None, "bars": _bars_of(tt, t)}
        if t in asserted:
            lines_[t]["asserted"] = out["asserted"][t]
        if cnt == "to_his_eye":
            lines_[t]["to_his_eye"] = r["to_his_eye"]
        if hw_item:
            lines_[t]["item"] = hw_item
    if his_walk_deferred:
        out["his_walk_deferred"] = his_walk_deferred
    if cycle_numbers(root, mod):
        bdebts = ingame_debts(root, mod, tt)
        bls = bdebts.get("later_stage_problems") or []
        if bls:
            b_open, b_err = _open_ledger_ids(root, [e.get("item") for e in bls])
            if b_err is not None:
                why.append("blind cycle %s handed later-stage Problem(s) to Stage 6, and the ledger could not be read "
                           "(%s): whether their item(s) are closed is unknown" % (bdebts.get("cycle"), b_err))
            else:
                still_open = [e for e in bls if e.get("item") in b_open]
                if still_open:
                    out["blind_owed_items"] = still_open
                    for e in still_open:
                        why.append("blind cycle %s handed later-stage Problem %s to Stage 6 (item %s%s), and that item "
                                   "is still open on the ledger: show it both ways on this visit and close it" % (
                                       bdebts.get("cycle"), e.get("id"), e.get("item"),
                                       ", plant %s" % e["plant"] if e.get("plant") else ""))
    # the scene verdict ledger (scene_verdicts.py; Bridge v2 decision 12): a check whose scene has runs in
    # version/scene_runs.jsonl keeps its pass only when the ledger reads PASS (a tuned, tainted, uncompared, PROOF or
    # wrong-map run counts for nothing; an UNRESOLVED run holds). The ledger never turns any other line into a pass.
    veto, out["hunts"] = SV.exit_veto(root, mod, checks, {t: "pass" if ln["count"] == "to_his_eye" else ln["count"] for t, ln in lines_.items()},
                                      builds={t: ledger_build(last.get(t)) for t, _ in checks},
                                      relation=_ledger_relation(root, mod, dict(checks)))
    for t, (c, w) in veto.items():
        if t in asserted:
            continue
        lines_[t]["count"] = c
        why.append("in-game check %s: %s" % (t, w))
    # a wrong check or scene that no bar needs (every bar it decides has another decider that reads a counted PASS or a
    # MOD FAIL) is removed from the test table, never kept as not counted (owner, 2026-11-20: "How does that help if
    # there's a needless test present? The next judge will hit it again...")
    # a check a held owner statement names as its test is needed even when it decides no bar (FlowWorks visit 4,
    # 2026-11-21: OL_OWNER_LOOK_READS is the test of 31 held look approvals and read "needless")
    for t, ln in lines_.items():
        if ln["count"] in ("not_counted", "unhandled") and ln["class"] in WRONG_CLASSES and not _held_names(tt, t) and all(
                any(lines_[k]["count"] in ("pass", "mod") for k, _ in checks if k != t and b in _bars_of(tt, k))
                for b in ln["bars"]):
            ln["count"] = "needless"
    reviews = fix_reviews(os.path.join(d, FIX_REVIEWS))
    owed = out["fix_readers_owed"] = []
    sound = out["fix_readers_sound"] = []
    out["shortfalls"] = []
    out["guard_shortfalls"] = []
    try:
        for c in landed_at_walk(root, mod, load(root, mod), n):
            # the reader may have read it before this visit opened (ExplosiveKnockback db80fab783: visit 5's file)
            # every row, not only those on c: a reader that fixed c is validated by a row on its own fix (review_state)
            seen = [x for k in visit_numbers(root, mod) if k <= n for x in fix_reviews(os.path.join(
                mod_dir(root, mod), INGAME_DIR, "visit_%d" % k, FIX_REVIEWS))]
            rs = review_state(seen, c, "the run that landed %s" % c)
            good, rwhy = rs["state"] == "sound", rs["why"]
            if good:
                sound.append(c)
            elif rs["state"] == "ended":
                out.setdefault("fix_chain_ended", []).append(c)
                out["paperwork_why"].append(rwhy)
            else:
                owed.append({"check": None, "fix": c, "why": rwhy})
                if rs["state"] == "unsound":
                    out.setdefault("unsound_fix_reviews", []).append(c)
                (why if rs["state"] == "unsound" else out["paperwork_why"]).append("the mod change %s landed while the mod stood at his walk and owes one fresh reader (%s): a run "
                           "that did not make it reads only that commit, once, and writes %s/%s" % (
                               c, rwhy, rel(mod, base), FIX_REVIEWS))
    except OSError as e:
        why.append("the changes that landed while the mod stood at his walk could not be read (%s): whether a fresh "
                   "reader is owed is unknown" % e)
    repaired = {t: r for t, r in last.items() if t in specs and
                (r.get("repaired_by") == "builder" or r.get("builder_repaired"))}
    if repaired:
        import judge_beside as JB
        sealed = []
        try:
            sealed = [r for r in JB.read_sealed_verdicts(root, mod) if r.get("kind") == "repaired_check"
                      and r.get("seal_sha256") == JB._seal_digest(r)]
        except (OSError, UnicodeError) as e:
            why.append("the repaired checks' sealed verdicts could not be read (%s)" % e)
        for t, r in repaired.items():
            build = r.get("repair_commit") or r.get("mod_sha")
            matching = [v for v in sealed if build and LK.same_build(
                {"mod_sha": build}, {"mod_sha": v.get("commit")})]
            counts, detail = JB.repaired_check_row_counts(r, matching)
            if not counts:
                why.append("in-game check %s: %s" % (t, detail))
                lines_[t].update(count="unmeasured", why=detail)
    out["to_his_eye"] = [{"test": t, **ln["to_his_eye"]} for t, ln in lines_.items()
                         if ln["count"] == "to_his_eye"]
    out["carried"] = sorted(carried_ids)
    for t, _ in checks:
        claim = "pass" if builder_rows or t in asserted else blk["ingame_rows"].get(t)
        r = last.get(t)
        if claim is None and t in carried_ids and str((r or {}).get("verdict", "")).upper() == "PASS":
            claim = "pass"          # carried from visit r["_visit"]: this visit's block need not list it
        k = kinds[t]
        if k is not None and k["claim_free"] and lines_[t]["count"] == "pass":
            claim = "pass"          # the block writes the last run's word; that run does not decide this check
        v = str((r or {}).get("verdict", "")).upper()
        out["rows"][t] = v or "NO ROW"
        ln = lines_[t]
        cnt = ln["count"]
        if r is not None and isinstance(r.get("repair"), dict):
            ln["repair"], ln["real"] = r["repair"], v
        fixes_here = list(sitting_fixes.get(t) or [])
        if cnt == "pass" and earlier.get(t) and isinstance((r or {}).get("mod_fix"), dict):
            if not any(m is r["mod_fix"] for m, _ in fixes_here):
                fixes_here.append((r["mod_fix"], r.get("unit")))
        if cnt == "pass" and fixes_here:
            ln["mod_fix"] = fixes_here[-1][0]
            if len(fixes_here) > 1:
                ln["mod_fixes"] = [mf for mf, _ in fixes_here]
            bad_why = None
            for mf, unit in fixes_here:
                rs = review_state(reviews, mf.get("commit"), mf.get("unit") or unit)
                good, rwhy = rs["state"] == "sound", rs["why"]
                if not good and bad_why is None:
                    bad_why = rwhy
                if rs["chain"]:
                    ln.setdefault("reader_fixes", []).extend(rs["chain"])
                if good:
                    sound.append(mf.get("commit"))
                elif rs["state"] == "ended":
                    out.setdefault("fix_chain_ended", []).append(mf.get("commit"))
                    out["paperwork_why"].append("in-game check %s: %s" % (t, rwhy))
                else:
                    owed.append({"check": t, "fix": mf.get("commit"), "why": rwhy})
                    if rs["state"] == "unsound":
                        out.setdefault("unsound_fix_reviews", []).append(mf.get("commit"))
                    (why if rs["state"] == "unsound" else out["paperwork_why"]).append(
                        "in-game check %s: the mod fix %s made in the sitting owes one fresh reader (%s): a run that "
                        "did not make the fix reads only that fix, once, and writes %s/%s" % (
                            t, mf.get("commit"), rwhy, rel(mod, base), FIX_REVIEWS))
            ln["review"] = "sound" if bad_why is None else bad_why
        if k is not None:
            why.extend("in-game check %s: %s" % (t, w) for w in k["why"])
            if k["short"]:
                ln["shortfall"] = k["short"]
                if cnt == "inconclusive" and not k["short"].get("mark"):        # unmarked shortfall: the tick asks the Conductor
                    out["shortfalls"].append(dict(k["short"], test=t))
                elif k["short"].get("mark") == LK.GUARD:
                    out["guard_shortfalls"].append(dict(k["short"], test=t))
            if cnt in LK.HOLDS:     # nothing here sends the mod back, and no class is owed: the scene, or the words, are
                out["rows"][t] = k["rows"] or v
                ln["why"] = "; ".join(k["why"])
                continue
        if cnt == "his_walk":
            out["rows"][t] = "HIS_WALK"
            if claim == "pass":
                why.append("in-game check %s reads pass in the block, but it is deferred to his walk (item %s)" % (
                    t, ln.get("item")))
            elif not builder_rows and claim not in ("his_walk", "unmeasured"):
                why.append("in-game check %s reads %s in the block (expected his_walk or unmeasured)" % (
                    t, claim or "nothing (left out)"))
            continue
        if t in hw_errors:
            why.append("in-game check %s marked HIS_WALK cannot defer to his walk (%s)" % (t, hw_errors[t]))
        if cnt == "needless":
            why.append("in-game check %s is classed %s and no bar needs it (another check decides each of its bars "
                       "%s): remove it from the test table (and delete it when nothing else names it), with one line "
                       "on the polish list as the record" % (t, ln["class"], ", ".join(ln["bars"]) or "(none)"))
            continue
        if cnt == "not_counted":
            ln["why"] = _not_counted_why(r)
            out["rows"][t] = "UNMEASURED" if "repair" in r else v
            if claim == "pass":
                why.append("in-game check %s reads pass in the block, but it is not counted (%s)" % (t, ln["why"]))
            continue        # it decides nothing; its bars are read below
        if cnt == "to_his_eye":
            out["rows"][t] = LK.TO_HIS_EYE
            claim = "pass"  # automation completed; this does not decide the bar at his walk
        if claim != "pass":
            why.append("in-game check %s reads %s in the block" % (t, claim or "nothing (left out)"))
        if r is None:
            why.append("in-game check %s has no recorded row" % t if builder_rows else
                       "in-game check %s has no row in rows.jsonl" % t)
            continue
        if (v != "PASS" and cnt != "to_his_eye") or cnt == "unhandled":
            why.append("in-game check %s: its last row reads %s%s" % (t, v or "no verdict", {
                "mod": " (classed MOD: the mod is wrong; fix it in the sitting with a before/after test, or it goes "
                       "down its road back with the evidence why not)",
                "unclassed": " with no class: class it MOD (the mod is wrong), HARNESS (the check is wrong) or SITE "
                             "(the scene is wrong)",
                "unhandled": " (classed %s: the check or scene is wrong, and a bar needs it) and is neither repaired "
                             "(`repair`, seen FAIL on a plant and PASS on the real build) nor said `unrepaired` with "
                             "its `owner` (the run or the filed item that keeps it)" % ln["class"]}.get(cnt, "")))
        if earlier.get(t) and cnt != "pass":
            why.append("in-game check %s: an earlier row reads FAIL (classed %s); a later PASS does not hide it unless "
                       "the row carries the mod fix made in the sitting (`mod_fix`, red then green)" % (
                           t, ", ".join(earlier[t])))
        if r.get("site_checked") is not True:
            why.append("in-game check %s: its row does not say the site was checked first (site_checked)" % t)
        elif not _site_shown(root, r):
            why.append("in-game check %s: site_checked true with nothing to show it (a non-empty `site` reading, or an "
                       "`evidence` file on disk)" % t)
        if not _known_game(r.get("game")):
            why.append("in-game check %s: its row names no game (%s)" % (t, " or ".join(GAMES)))
        if not r.get("mod_sha"):
            why.append("in-game check %s: its row names no mod_sha (the build it ran)" % t)
        elif not SHA_RE.match(str(r.get("mod_sha"))):
            why.append("in-game check %s: its mod_sha %r is not a commit hash (7 to 40 hex)" % (t, r.get("mod_sha")))
    # a reader's fix in an earlier visit owes its validator here: the steward that fixed a mod fix sends the mod to a new
    # visit, whose rows carry no MOD line that names the fix (Ignition visits 1 and 2, 2026-12-04: b7f57b81). Its chain
    # reads on the reviews of every visit up to this one (review_state).
    try:
        done = [str(o.get("fix")) for o in owed] + [str(c) for c in sound] + list(out.get("fix_chain_ended") or [])
        ks = visit_numbers(root, mod)
        allrev = [x for k in ks if k <= n for x in fix_reviews(os.path.join(
            mod_dir(root, mod), INGAME_DIR, "visit_%d" % k, FIX_REVIEWS))]
        for k in ks:
            if k >= n:
                continue
            for x in fix_reviews(os.path.join(mod_dir(root, mod), INGAME_DIR, "visit_%d" % k, FIX_REVIEWS)):
                key = str(x.get("fix") or "").strip() if isinstance(x, dict) else ""
                if str(x.get("verdict", "")).lower() != READER_FIXED or not key or any(
                        _names({"fix": d}, key) for d in done):
                    continue
                done.append(key)
                rs = review_state(allrev, key, "the run that made %s" % key)
                if rs["state"] == "sound":
                    sound.append(key)
                elif rs["state"] == "ended":
                    out.setdefault("fix_chain_ended", []).append(key)
                    out["paperwork_why"].append(rs["why"])
                else:
                    owed.append({"check": None, "fix": key, "why": rs["why"]})
                    if rs["state"] == "unsound":
                        out.setdefault("unsound_fix_reviews", []).append(key)
                    (why if rs["state"] == "unsound" else out["paperwork_why"]).append("the mod fix %s was fixed by its reader in visit %d and owes one fresh validator (%s): a "
                               "run that made neither fix reads only that commit, once, and writes %s/%s" % (
                                   key, k, rs["why"], rel(mod, base), FIX_REVIEWS))
    except (OSError, ValueError) as e:
        why.append("the fix reviews of the earlier visits could not be read (%s): whether a validator is owed is "
                   "unknown" % e)
    # a check not counted sends nothing back unless its bar is left undecided: no other in-game check of that bar reads
    # a counted PASS or a MOD FAIL (a FAIL decides its bar too)
    undecided = {}
    for t, ln in lines_.items():
        if ln["count"] == "not_counted":
            for b in ln["bars"]:
                if not any(lines_.get(k, {}).get("count") in ("pass", "mod") for k, _ in checks
                           if k != t and b in _bars_of(tt, k)):
                    undecided.setdefault(b, []).append(t)
    out["undecided_bars"] = sorted(undecided)
    for b in sorted(undecided):
        why.append("bar %s is undecided: its in-game check(s) %s are not counted (%s) and no other in-game check of it "
                   "counts: repair one in the sitting, seen FAIL on a plant and PASS on the real build, and re-run it" % (
                       b, ", ".join(undecided[b]), "; ".join(lines_[t]["why"] for t in undecided[b])))
    if "his_walk_owed" in blk and blk["his_walk_owed"] != len(his_walk_deferred):
        why.append("the block says his_walk_owed %d; rows.jsonl defers %d" % (
            blk["his_walk_owed"], len(his_walk_deferred)))
    if DRIVER_SAYS_FALSE in why and out["to_his_eye"] and why == [DRIVER_SAYS_FALSE]:
        why.remove(DRIVER_SAYS_FALSE)
        out["driver_false_read_as_eye"] = True
    # RIMMANDRAKE_BIND_STAGE_EVIDENCE_TO_ONE_BUILD: a short hash agrees with a long one it starts
    # rows made on several builds (a check rerun after a change, beside rows carried from before it) are judged each from
    # its own commit by the build match below (owner, 2026-11-21); the build is then the mod's source now
    shas = sorted({str(last[t].get("mod_sha")) for t, _ in checks if t in last
                   and lines_[t]["count"] not in ("needless", "his_walk")
                   and SHA_RE.match(str(last[t].get("mod_sha") or ""))}, key=len)
    one = all(b.startswith(a) for i, a in enumerate(shas) for b in shas[i + 1:])
    out["build"] = shas[-1] if shas and one else None
    if builder_rows:
        # Stage 6 can finish before a walk save exists. Relate the recorded checks to the current source and tier,
        # then let the walk preparation path read its own save and grid.
        try:
            relation = BM.RR.relate(root, mod, dict(checks), last, compare_mod_lists=True)
            list_owed = BM.planned_list_owed(root, mod, checks, last, relation["new"])
            stale = out["builder_owed"] = {}
            for t, _ in checks:
                if t not in last or lines_[t]["count"] == "his_walk":
                    continue
                row = relation["rows"].get(t) or {}
                if row.get("state") != "untouched" or t in list_owed:
                    stale[t] = list_owed.get(t) or row.get("why") or "build relation unreadable"
                    why.append("in-game check %s needs a row on the current build (%s)" % (t, stale[t]))
                identity = last[t]
                missing = [k for k in WALK_FIELDS[1:] if not identity.get(k)]
                if missing:
                    why.append("in-game check %s has no recorded %s" % (t, ", ".join(missing)))
            unrun = unrun_owed(root, mod, tt, carried=BM.carried_rows(root, mod, n))
            why.extend("in-game check %s is still UNRUN (%s)" % (r["check"], r["owed_why"])
                       for r in unrun if r.get("check") in specs)
            if relation.get("new"):
                out["build"] = relation["new"]
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            why.append("the builder rows' build match could not be read: %s" % e)
        out["state"] = "not_met" if why else "met"
        if not why:
            why.append("recorded in-game rows cover %d checks on the current build" % len(checks))
            why.extend(_asserted_said(out))
        return out
    # the BUILD MATCH (owner, 2026-11-17, RIMMANDRAKE_FOLD_STAGE_SEVEN_INTO_WALK_BRIEF_NO_VETO): a check's last row counts
    # only when its game build matches, and any changes to the mod or its reference list leave the check untouched.
    try:
        bm = BM.check_visit(root, mod, n, tt, blk["savegame"], **({"deploy_stamp": True} if deploy_stamp else {}))
    except Exception as e:      # a build match that cannot run counts nothing
        bm = None
        why.append("%s(%s: %s): no in-game check counts until it does" % (
            BLIND_MATCH if BM.could_not_look(e) else "the build match could not run ", type(e).__name__, e))
    out["build_match"] = bm
    bm_rerun = [t for t in ((bm or {}).get("rerun") or []) if lines_.get(t, {}).get("count") != "his_walk"]
    if bm and not one and not bm_rerun and not bm.get("deploy") and not bm.get("walk_why"):
        out["build"] = BM.source_sha(root, mod)       # every row counts on the source now: that is the build
    elif not one and not bm:
        why.append("the rows name more than one build (mod_sha %s) and no build match read them" % ", ".join(shas))
    if bm and bm.get("deploy"):
        why.append("%s%s" % (STALE_WALK, bm["deploy"]))
    if bm and bm.get("walk_why"):
        head = BLIND_MATCH if (bm.get("walk") or {}).get("could_not_look") else "the walk build is unreadable "
        why.append("%s(%s): no in-game check counts until build_match.py reads it" % (
            head, "; ".join(bm["walk_why"])))
    elif bm:
        why.extend("in-game check %s does not count on the walk build (%s): re-run it" % (t, bm["rows"][t]["why"])
                   for t in bm_rerun)
    st = _jsonl(os.path.join(d, "strange.jsonl"))
    if st is None:
        why.append("strange.jsonl is missing (an empty file says nothing strange was seen)")
    left = [_strange_label(x) for x in st or [] if not _strange_settled(x)]
    out["strange_open"] = len(left)
    if left:
        why.append("%d strange thing(s) neither explained nor filed (an explanation of %d words at least, or a named "
                   "item): %s" % (len(left), EXPLAIN_WORDS, "; ".join(str(x)[:60]
                                                                                             for x in left[:3])))
    if st is not None and blk["strange_open"] != len(left):
        why.append("the block says strange_open %d; strange.jsonl leaves %d" % (blk["strange_open"], len(left)))
    sv = blk["savegame"]
    if not os.path.isfile(native_to_here(sv)):
        why.append("the savegame %s is not on disk" % sv)
    elif not _is_savegame(native_to_here(sv)):
        why.append("the savegame %s is not a RimWorld save (an .rws file whose head is XML holding <savegame>)" % sv)
    elif not (bm and bm.get("walk_why")):      # an unreadable walk is said above, once
        small = walk_small_list_why(root, mod, n, (bm or {}).get("walk"))
        if small:
            why.append(small)
    if os.path.isfile(native_to_here(sv)):          # owner, 2026-11-23: he compares before and after (walk_twins.py)
        import walk_twins as WT
        twins = WT.save_why(native_to_here(sv))
        if twins:
            why.append(twins)
    if DRIVER_SAYS_FALSE in why and (sound or owed or out.get("fix_chain_ended")) and not out.get("unsound_fix_reviews"):
        # A driver's false caused by fix paperwork does not hold walk preparation. Real failed checks and unsound
        # reviews retain their own reasons above. Pending reads hold the pass tag (lean visits, Part F).
        why.remove(DRIVER_SAYS_FALSE)
        out["driver_false_read_as_fix_reader"] = True
    out["state"] = "not_met" if why else "met"
    if not why:
        if out.get("driver_false_read_as_fix_reader"):
            why.append("the driver's exit_met false records fix paperwork: %d mod fix(es) read sound; %d read(s) "
                       "hold the pass tag" % (len(sound), len(owed)))
        nc = sorted(t for t, ln in lines_.items() if ln["count"] == "not_counted")
        hw = sorted(t for t, ln in lines_.items() if ln["count"] == "his_walk")
        eye = sorted(t for t, ln in lines_.items() if ln["count"] == "to_his_eye")
        if eye:
            why.append("TO HIS EYE %d: %s; bars remain owed at his walk" % (len(eye), ", ".join(eye)))
        rep = sorted(t for t, ln in lines_.items() if ln["count"] == "pass" and ln.get("repair"))
        why.append("%d of %d in-game checks PASS on checked sites%s%s%s; strange things all explained or filed; savegame %s%s"
                   % (len(checks) - len(nc) - len(hw) - len(eye), len(checks), "; repaired in the sitting and shown both ways: %s" % ", ".join(
                       rep) if rep else "", "; not counted, every bar still decided: %s" % ", ".join(
                       "%s (%s)" % (t, lines_[t]["why"]) for t in nc) if nc else "",
                      "; deferred to his walk, owed there: %s" % ", ".join(
                          "%s (item %s)" % (t, lines_[t].get("item")) for t in hw) if hw else "", sv,
                   "; " + RP.said(out["paused_raids"]) if RP.said(out["paused_raids"]) else ""))
        why.extend(_asserted_said(out))
    return out


def _asserted_said(ex):
    """-> the met exit's line naming the checks the Conductor asserted, or [] (conductor_assert.py)."""
    a = ex.get("asserted") or {}
    return ["%d of them stand on a ruling (the Conductor's assertion or the user's own verdict), not run again: %s" % (len(a), "; ".join(
        "%s (%s)" % kv for kv in sorted(a.items())[:8]) + (" and %d more" % (len(a) - 8) if len(a) > 8 else ""))] if a else []


# ---- the walk brief (Stage 7) ----------------------------------------------------------------------------------------
#
# Owner, 2026-11-17 (RIMMANDRAKE_FOLD_STAGE_SEVEN_INTO_WALK_BRIEF_NO_VETO): Stage 7 judges nothing. One fresh read, by an
# agent that made none of the evidence writes, writes his walk brief; it has no veto (what it notices goes into the brief
# or onto a ticket), so the brief written is the stage's only exit. Its role: src/RimMandrake/rimflow/roles/walk_brief.md.

WALK_BRIEF_DIR = "version/walk_brief"
WALK_BRIEF_HEADINGS = ("What to open", "What changed since his last look",
                       "Known, not fixed: you need not report these", "What I noticed first")


# ---- a Stage 8 walk that did not pass (design/specs/2026-11-22-walk-result/boundary.md) ----------------------------
WALK_RESULT_RX = re.compile(r"^walk_(\d+)_result\.json$")
WALK_LISTS = ("fix", "pick", "scene", "next_version")
WALK_HOLDS = ("fix", "pick", "scene")       # the lists that hold his next walk; next_version items never do


def walk_result_rel(n, ext="json"):
    """-> the mod-relative path of walk N's result (N = the walk brief arrival he walked)."""
    return "%s/walk_%d_result.%s" % (WALK_BRIEF_DIR, n, ext)


def read_walk_result(root, mod):
    """-> {path, data, why[]}: the newest version/walk_brief/walk_<N>_result.json. data None and why [] when no walk
    result exists (no walk sent this version back); why names the file when it cannot be listed, read or parsed, which
    is never read as no items."""
    d = os.path.join(mod_dir(root, mod), WALK_BRIEF_DIR)
    try:
        names = os.listdir(d)
    except FileNotFoundError:
        return {"path": None, "data": None, "why": []}
    except OSError as e:
        return {"path": rel(mod, WALK_BRIEF_DIR), "data": None,
                "why": ["%s cannot be listed (%s)" % (rel(mod, WALK_BRIEF_DIR), e)]}
    ns = sorted(int(m.group(1)) for m in (WALK_RESULT_RX.match(n) for n in names) if m)
    if not ns:
        return {"path": None, "data": None, "why": []}
    p = walk_result_rel(ns[-1])
    data, err = read_json(root, mod, p)
    if err or not isinstance(data, dict):
        return {"path": rel(mod, p), "data": None, "why": ["%s: %s" % (rel(mod, p), err or "not a JSON object")]}
    return {"path": rel(mod, p), "data": data, "why": []}


def walk_items_open(root, mod):
    """-> {path, open[], why[]}: the items of the newest walk result's fix, pick and scene lists still open on the
    ledger. why is non-empty when the result or the ledger cannot be read (could not look, never no items)."""
    wr = read_walk_result(root, mod)
    out = {"path": wr["path"], "open": [], "why": list(wr["why"])}
    if wr["why"] or not wr["data"]:
        return out
    ids = [str(i) for k in WALK_HOLDS for i in wr["data"].get(k) or []]
    try:
        live = {x["id"] for x in ledger_items_caused_by(root, [], named=ids)}
    except Exception as e:      # noqa: BLE001  a ledger that cannot be read is a refusal that says so
        out["why"].append("the ledger cannot be read (%s: %s)" % (type(e).__name__, e))
        return out
    out["open"] = [i for i in dict.fromkeys(ids) if i in live]
    return out


def _owner_words_by_item(root, ids):
    """-> {item: [his words, in ledger order]} from the OWNER shard; {} when it cannot be read."""
    import concept_tree as CT
    out = {i: [] for i in ids}
    evs = CT.owner_events(root, REPO)
    for _tsn, ev in sorted(evs.items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 0):
        w = str(ev.get("ownerSaid") or ev.get("byCard") or "").strip()
        if ev.get("id") in out and w and w not in out[ev["id"]]:
            out[ev["id"]].append(w)
    return out


def walk_result_md(mod, ver, n, data, titles, words):
    """-> the plain record of walk N for him and the next reader: the verdict, his passes, each list with each item's
    title and his own words quoted, and the fixer groups."""
    head = {"fix": "Code defects", "scene": "Scene defects",
            "pick": "Waiting for his pick: no fixer runs; each holds his next walk",
            "next_version": "Next version: not this one; holds nothing"}
    L = ["# %s %s: walk %d result, NOT PASSED" % (mod, ver, n), "",
         "- Walked: %s." % data.get("walked", "not written"),
         "- His words ending the walk: \"%s\" (OWNER:%s)." % (data["owner_said"].get("words"),
                                                             data["owner_said"].get("tsn"))
         if data.get("owner_said") else "- Ended by a Conductor decision: %s." % data.get("conductor_decision"),
         "- Findings recorded at %s on %s by %s." % (label("his_walk"), data["at"], data["by"]),
         "- Route item: `%s`." % data.get("item"), "- Why: %s" % data.get("why"), ""]
    if data.get("passes"):
        L += ["## Passes he stated", ""] + ["- %s" % p for p in data["passes"]] + [""]
    for k in ("fix", "scene", "pick", "next_version"):
        if not data.get(k):
            continue
        L += ["## %s" % head[k], ""]
        for i in data[k]:
            L.append("- `%s`: %s" % (i, (titles.get(i) or "").strip()))
            for w in words.get(i) or []:
                L.append("  - He said: \"%s\"" % w.replace("\n", " "))
        L.append("")
    if data.get("groups"):
        L += ["## Fixer groups (one run fixes and closes every item of its group)", ""]
        L += ["- %s" % " + ".join("`%s`" % i for i in g) for g in data["groups"]] + [""]
    return "\n".join(L)


def walk_result(root, mod, to, by, why, owner=None, conductor=None, item=None, fix=(), pick=(), scene=(),
                next_version=(), groups=(), passes=(), walked=None, joint=None):
    """Record the findings and words from a walk in a locked write. Keep the legacy requested route as a note."""
    rec = load(root, mod)
    if rec is None or rec.get("stage") != "his_walk":
        return {"ok": False, "why": "%s stands at %s, not his_walk: only a Stage 8 walk has a walk result" % (
            mod, "no stage record" if rec is None else rec.get("stage"))}
    n = int(rec.get("pre_human_arrivals") or 0)
    lists = {"fix": list(fix or ()), "pick": list(pick or ()), "scene": list(scene or ()),
             "next_version": list(next_version or ())}
    ids = list(dict.fromkeys([i for k in WALK_LISTS for i in lists[k]] + [i for g in groups or () for i in g]))
    if not [i for k in WALK_HOLDS for i in lists[k]]:
        return {"ok": False, "why": "a walk that did not pass names at least one fix, pick or scene item"}
    stray = [i for g in groups or () for i in g if i not in lists["fix"] + lists["scene"]]
    if stray:
        return {"ok": False, "why": "a fixer group takes only fix or scene items: %s" % ", ".join(stray)}
    try:
        known = {x["id"]: x for x in ledger_items_caused_by(root, [], ended_too=True, named=ids + ([item] if item
                                                                                                    else []))}
    except Exception as e:      # noqa: BLE001
        return {"ok": False, "why": "the ledger cannot be read (%s: %s): nothing written" % (type(e).__name__, e)}
    unknown = [i for i in ids + ([item] if item else []) if i not in known]
    if unknown:
        return {"ok": False, "why": "no ledger event names %s: file each item first" % ", ".join(unknown)}
    ev = None
    if owner:
        ev, owhy = owner_event(root, owner, may_refuse_pass=True)
        if ev is None:
            return {"ok": False, "why": "his walk ends on his event: %s" % owhy}
    elif not conductor:
        return {"ok": False, "why": "a walk result needs --owner-said OWNER:<tsn> (his words ending the walk), or the "
                                    "Conductor's route: --per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM, or "
                                    "--conductor-decision"}
    p = walk_result_rel(n)
    if not _absent(os.path.join(mod_dir(root, mod), p)):
        return {"ok": False, "why": "%s already exists: a walk result is written once" % rel(mod, p)}
    t = now_ts()
    data = dict(lists, schema=1, mod=mod, version=rec.get("version"), arrival=n, verdict="not_passed", at=iso(t),
                by=by, why=why, to="his_walk", requested_route=to, item=item, walked=walked, passes=list(passes or ()),
                groups=[list(g) for g in groups or ()], conductor_decision=conductor, joint_walk=joint,
                owner_said={"tsn": str(owner).split(":", 1)[-1], "words": str(ev.get("ownerSaid") or ev.get("byCard"))}
                if ev else None)
    md = walk_result_md(mod, rec.get("version"), n, data, {i: known[i].get("title") for i in known},
                        _owner_words_by_item(root, ids))
    expect = (rec["stage"], rec.get("version"), len(rec.get("moves") or []))
    try:
        commit_move(root, mod, None, first={p: dump(data), walk_result_rel(n, "md"): md}, expect=expect)
    except (MovedMeanwhile, FileExistsError) as e:
        return {"ok": False, "why": str(e)}
    return {"ok": True, "path": rel(mod, p), "stage": "his_walk"}


# --- the joint walk: one walk of several mods (owner 2026-11-28, "You may use more than one mod at a time to do a human
# walk."; design/specs/2026-11-28-joint-walk/boundary.md). Each mod keeps its own verdict and its own build check.
JOINT_VERDICTS = ("passed", "not_passed", "pending")


def joint_build_why(root, mod, save, identity=None, walk_build=None):
    """-> None when the mod's build in the joint savegame is the build its own walk identity names (the walk build match,
    read for this mod alone), else why not."""
    identity = identity or walk_identity
    walk_build = walk_build or BM.walk_build
    rec = load(root, mod)
    if rec is None:
        return "%s has no stage record" % mod
    wid = identity(root, mod, rec)
    if wid.get("why"):
        return "%s's walk build is not known: %s" % (mod, "; ".join(wid["why"]))
    got = walk_build(root, mod, save)
    if got.get("why"):
        return "%s's build in the joint savegame %s cannot be read: %s" % (mod, save, "; ".join(got["why"]))
    if got.get("mod_hash") != wid.get("mod_hash"):
        return "%s's build in the joint savegame (%s) is not the build that passed its tests (%s)" % (
            mod, got.get("mod_hash"), wid.get("mod_hash"))
    return None


def joint_walk(root, save, verdicts, by, why, walked=None, advance_fn=None, build_why=None):
    """Record one walk of several mods: verdicts {mod: {verdict: passed|not_passed|pending, owner, conductor, ...}}.
    Each mod keeps its own verdict and findings. A build mismatch is written as evidence on the pass."""
    build_why = build_why or joint_build_why
    mods = list(verdicts)
    joint = {"save": save, "mods": mods}
    out = {}
    if len(mods) < 2:
        return {m: {"ok": False, "why": "a joint walk names two or more mods"} for m in mods}
    for mod in mods:
        v = dict(verdicts[mod] or {})
        kind = v.get("verdict")
        try:
            if kind not in JOINT_VERDICTS:
                out[mod] = {"ok": False, "why": "verdict %r is none of %s" % (kind, ", ".join(JOINT_VERDICTS))}
            elif kind == "pending":
                out[mod] = {"ok": True, "pending": True, "why": "no verdict yet: the mod stays at his_walk"}
            elif kind == "passed":
                try:
                    bw = build_why(root, mod, save)
                except Exception as e:
                    bw = "the joint walk build could not be read (%s)" % e
                authority = v.get("owner") or ""
                owner_ref = authority.strip() if authority.strip().startswith("OWNER:") else None
                if advance_fn:
                    out[mod] = advance_fn(root, mod, "passed", by, why, owner=authority,
                                          confirmed_extra={"joint_walk": joint})
                else:
                    out[mod] = record_owner_pass(root, mod, by=by, why=why, confirmed={"joint_walk": joint},
                                                 event=owner_ref, words=authority, evidence_note=bw)
            else:
                out[mod] = walk_result(root, mod, v.get("to") or "in_game", by, why, owner=v.get("owner"),
                                       conductor=v.get("conductor"), item=v.get("item"), fix=v.get("fix") or (),
                                       pick=v.get("pick") or (), scene=v.get("scene") or (),
                                       next_version=v.get("next_version") or (), groups=v.get("groups") or (),
                                       passes=v.get("passes") or (), walked=walked or v.get("walked"), joint=joint)
        except Exception as e:      # noqa: BLE001  one mod's error is that mod's refusal, never the other's
            out[mod] = {"ok": False, "why": "%s: %s" % (type(e).__name__, e)}
    return out


def evidence_writers(root, mod, rec):
    """The units (and, for a move no unit made, the seat) that wrote this version's evidence: every move's, and every
    in-game row's `unit`."""
    out = set()
    for m in rec.get("moves") or []:
        out.add(str(m.get("unit") or m.get("by") or "").strip().lower())
    for n in visit_numbers(root, mod):
        for r in _jsonl(os.path.join(mod_dir(root, mod), INGAME_DIR, "visit_%d" % n, "rows.jsonl")) or []:
            out.add(str(r.get("unit") or "").strip().lower())
    out.discard("")
    return out


def render_walk_brief(root, mod, *, spec=None, save=None):
    """Render the walk from stored records. It does not stage or interrogate the game."""
    import walk_stage as WS
    unread = []
    rec = load(root, mod)
    if rec is None:
        unread.append("- The stage record `%s` could not be read." % RECORD)
        rec = {}
    v, verr = read_json(root, mod, "version/VERSION.json")
    if not isinstance(v, dict):
        unread.append("- `version/VERSION.json` could not be read (%s)." % (verr or "not an object"))
        v = {}
    tt, terr = read_json(root, mod, "version/test_table.json")
    table_read = isinstance(tt, dict)
    if not table_read:
        unread.append("- `version/test_table.json` could not be read (%s)." % (terr or "not an object"))
        tt = {}
    version = rec.get("version") or v.get("version") or UNM
    n = max(1, len(ingame_openings(rec)))
    head = ["# %s %s walk brief" % (mod, version), "", "written_by: program", ""]
    try:
        cfg = WS.load_config(mod, path=spec, root=root)
        save = save or cfg["save"]
        grid = WS.grid_key_md(WS.grid_key([(mod, cfg)]), save).splitlines()[2:]
        opening = ["Open save `%s`." % save, "", "Grid key (x, z, width, height)", ""] + grid
    except WS.Stop as e:
        opening = ["The walk specification could not be read (%s)." % e.why]

    changes = []
    if v.get("scope"):
        changes.append("- Scope: %s" % v["scope"])
    for key, label_ in (("bars_new", "New bars"), ("bars_changed", "Changed bars"),
                        ("bars_added_after_lock", "Bars added after lock"), ("work_no_bar", "Other changes")):
        values = v.get(key)
        if isinstance(values, list) and values:
            changes.append("- %s: %s." % (label_, ", ".join(str(x) for x in values)))
    wr = read_walk_result(root, mod)
    if wr["data"]:
        changes.append("- Recorded walk findings: `%s`." % wr["path"])
    pins = LN.notes(root, mod)
    changes.extend("- Pin `%s`, cell `%s`: %s → %s (%s)." % (
        p["id"], p["cell"], p["old"], p["new"], p["why"] or p["state"]) for p in pins["listed"])

    gaps = ["- Bar `%s` is open; its raid scene is paused: %s." % (b, ", ".join(scenes))
            for b, scenes in sorted(RP.open_bars(RP.read_scenes(root, mod, n, tt)).items())]
    gaps += ["- Bar `%s` is owed at his walk (deferred from in-game visit %d via `%s`, item `%s`)." % (
        b, n, d["test"], d["item"]) for d in walk_deferred_items(root, mod, n, tt) for b in d["bars"]]
    gaps += ["- Bar `%s` moved to the next version." % b for b in moved_to_next(root, mod, "bars")]
    gaps += unread + ["- %s" % w for w in wr["why"]]
    if pins["why"]:
        gaps.append("- Pins could not be read (%s)." % pins["why"])
    import to_his_eye as E
    try:
        _, eye = E.current(root, mod)
        gaps.append("- %s %s TO HIS EYE: %d." % (mod, version, len(eye)))
        for check, grant in eye.items():
            gaps.extend("- " + line for line in E.walk_lines(check, grant))
            gaps.append("- Cost for `%s`: %s runs, %s hours. Pictures: %s." % (
                check, grant["runs"], grant["hours"], ", ".join(grant["pictures"])))
    except (OSError, ValueError) as e:
        gaps.append("- TO HIS EYE records could not be read (%s)." % e)
    try:
        stand = CA.standing_all(root, mod)
        if stand["why"]:
            gaps.append("- The Conductor's assertions could not be read (%s)." % stand["why"])
        gaps += ["- `%s` is asserted by the Conductor, not run again: %s." % (r.get("check") or r.get("card"), CA.words(r))
                 for r in stand["standing"]]
    except Exception as e:      # noqa: BLE001  the brief names what it could not read
        gaps.append("- The Conductor's assertions could not be read (%s: %s)." % (type(e).__name__, e))
    if table_read:
        try:
            left, _ = ingame_to_run(root, mod, n + (1 if n in visit_numbers(root, mod) else 0), tt)
            gaps.append("- Checks without a current passing row: %s." % (
                ", ".join("`%s`" % k for k in left) if left else "none recorded"))
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            gaps.append("- The program could not read which in-game checks still need a row (%s)." % e)
    passed, _ = read_json(root, mod, "%s/%s.json" % (PASS_RECORD_DIR, version))
    if passed and isinstance(passed.get("unchecked"), dict):
        gap = passed["unchecked"]
        gaps.append("- Walked-build evidence is recorded in `%s` (%d checks without evidence, %d bars without a certificate)."
                    % (rel(mod, "%s/%s.json" % (PASS_RECORD_DIR, version)), len(gap.get("checks") or []),
                       len(gap.get("bars_without_certificate") or [])))
    ids, ierr = locked_bars(root, mod)
    ids = ids or [x["id"] for x in tt.get("bars") or [] if isinstance(x, dict) and x.get("id")]
    by_bar = {x["id"]: x for x in tt.get("bars") or [] if isinstance(x, dict) and x.get("id")}
    bars = ["- `%s`%s" % (b, " — " + ", ".join(by_bar[b].get("decides") or []) if b in by_bar
                          and by_bar[b].get("decides") else "") for b in ids]
    if ierr:
        bars.append("- Locked bar record: %s." % ierr)
    sections = [opening, changes or ["No changes listed in the version record."],
                gaps or ["No gaps named in the records."], ["Use the grid key to find the stations in order."]]
    for title, content in zip(WALK_BRIEF_HEADINGS, sections):
        head += ["## " + title, ""] + content + [""]
    return "\n".join(head + ["## Bars and deciding checks", ""] + (bars or ["No bars recorded."]) + [""])


def walk_brief_rel(rec):
    return "%s/arrival_%d.md" % (WALK_BRIEF_DIR, rec.get("pre_human_arrivals") or 0)


def read_walk_brief(root, mod, rec):
    """-> {path, by, why[]}: this arrival's walk brief (version/walk_brief/arrival_<N>.md, N = pre_human_arrivals) with
    each heading of WALK_BRIEF_HEADINGS non-empty and a `written_by: <unit>` line naming no evidence writer."""
    p = walk_brief_rel(rec)
    out = {"path": rel(mod, p), "why": []}
    text = read_text(root, mod, p)
    if text is None:
        out["why"].append("no walk brief at %s" % out["path"])
        return out
    lines = text.split("\n")
    for h in WALK_BRIEF_HEADINGS:
        at = next((i for i, ln in enumerate(lines) if re.match(r"^##\s+%s\s*$" % re.escape(h), ln, re.I)), None)
        if at is None:
            out["why"].append("the brief has no heading \"## %s\"" % h)
            continue
        end = next((j for j in range(at + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
        if not "".join(lines[at + 1:end]).strip():
            out["why"].append("the brief's \"%s\" is empty" % h)
    m = re.search(r"^written_by:\s*`?([^`\s]+)`?\s*$", text, re.M)
    out["by"] = m.group(1) if m else None
    if not m:
        out["why"].append("the brief has no written_by: <unit> line")
    elif m.group(1).lower() != "program" and m.group(1).lower() in evidence_writers(root, mod, rec):
        out["why"].append("written_by %s made evidence writes for this version (a move or an in-game row): the brief "
                          "is a fresh read" % m.group(1))
    tt, _ = read_json(root, mod, "version/test_table.json")
    vn = max(1, len(ingame_openings(rec)))
    out["why"] += walk_brief_raid_why(root, mod, vn, tt, text)
    out["why"] += walk_brief_deferred_why(root, mod, vn, tt, text)
    out["why"] += walk_brief_moved_why(root, mod, text)
    out["why"] += walk_brief_pins_why(root, mod, text)
    return out


def _held_names(tt, tid):
    """-> the held owner statements whose test text names check tid as a whole word ("T_UNDERLIQUID + OL_... (row)")."""
    pat = re.compile(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(tid))
    return [h for h in (tt or {}).get("held_statements") or [] if isinstance(h, dict) and pat.search(str(h.get("test") or ""))]


def _bars_of(tt, tid):
    return [b.get("id") for b in (tt or {}).get("bars") or [] if isinstance(b, dict) and tid in (b.get("decides") or [])]


def _stage6_of_bars(tt, bars):
    """-> the stage-6 checks that decide any of the bars, table order; when none decides them (a bar proved offline),
    the stage-6 checks that support them, each marked "(supports)"."""
    ids = dict(ingame_tests(tt))
    want = set(bars)
    out, sup = [], []
    for b in (tt or {}).get("bars") or []:
        if isinstance(b, dict) and b.get("id") in want:
            out += [t for t in b.get("decides") or [] if t in ids and t not in out]
            sup += [t for t in b.get("supports") or [] if t in ids and t not in sup]
    return out or ["%s (supports)" % t for t in sup]


def _split_bars(v):
    return [x.strip() for x in (v if isinstance(v, list) else str(v or "").split(",")) if x.strip()]


def _section(text, head):
    """-> the body of a '## <head>' section of a markdown text, stripped, or ''."""
    lines = (text or "").split("\n")
    start = next((i for i, ln in enumerate(lines) if re.match(r"^##\s+%s\b" % re.escape(head), ln)), None)
    if start is None:
        return ""
    end = next((j for j in range(start + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    return "\n".join(lines[start + 1:end]).strip()


def move_item():
    """-> the ledger item of the run that makes a move (its run record, read through RM_ROLE_UNIT), None for a hand move
    or a record that cannot be read. Never raises: the road-back hold reads `unit` again when `item` is None."""
    unit = os.environ.get("RM_ROLE_UNIT")
    if not unit:
        return None
    try:
        import detached_helper as DH
        return (DH.read_record(unit) or {}).get("item") or None
    except Exception:  # noqa: BLE001
        return None


def road_back_hold(root, mod, rec, cur):
    """-> None when the record's newest move is not a road back (a move to an earlier stage) to the stage it stands at.
    Else {"move", "sources", "open", "stage6", "unread"}: the repair items of that road back that are not closed,
    dropped or superseded (a reopen counts as open). Its items: those filed caused_by the item of the run that made the
    move (the move's `item`, else its `unit`'s run record), and the ledger items that the move's why or steward words
    name. At an offline stage an item that needs the live game is Stage 6 work (`stage6`) and does not hold. `unread`
    names each source that could not be read: it holds, never a pass. design/specs/2026-11-25-road-back-holds-stage-exit."""
    moves = [m for m in rec.get("moves") or [] if isinstance(m, dict)]
    mv = moves[-1] if moves else None
    if not mv or mv.get("to") != cur or cur not in WORDS or mv.get("from") not in WORDS \
            or WORDS.index(cur) >= WORDS.index(mv["from"]):
        return None
    unread, sources = [], []
    item = mv.get("item")
    if not item and mv.get("unit"):
        try:
            import detached_helper as DH
            item = (DH.read_record(mv["unit"]) or {}).get("item")
        except Exception as e:  # noqa: BLE001
            unread.append("the run record of %s (%s: %s)" % (mv["unit"], type(e).__name__, e))
            item = None
        if not item and not unread:
            unread.append("the run record of %s, which made the move, names no item" % mv["unit"])
    if item:
        sources.append(item)
    text = " ".join(str(x or "") for x in (mv.get("why"), (mv.get("confirmed") or {}).get("steward_confirms")))
    named = [w for w in dict.fromkeys(re.findall(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+){2,}", text))
             if ITEM_RE.match(w) and w not in sources]
    out = {"move": mv, "sources": sources, "open": [], "stage6": [], "unread": unread}
    if not sources and not named:       # a hand move that names no item: nothing to read, nothing holds
        return out
    d = os.path.join(root, "infrastructure", "state", "ledger", "events")
    if not os.path.isdir(d):
        unread.append("the ledger folder %s" % os.path.relpath(d, root))
        return out
    try:
        got = ledger_items_caused_by(root, sources, ended_too=True, named=named)
        ended = ledger_ended(root, [x["id"] for x in got])
    except (OSError, UnicodeDecodeError) as e:
        unread.append("the ledger (%s: %s)" % (type(e).__name__, e))
        return out
    for x in got:
        if x["id"] in ended or x["id"] in sources:
            continue
        live = cur in OFFLINE_STAGES and x.get("needs") in LIVE_NEEDS
        out["stage6" if live else "open"].append(x)
    return out


_FOLDS = {}      # root -> (the ledger files' (path, size, mtime) key, {item: state}): one fold per ledger state


def ledger_fold_ended(root, ids):
    """-> the ids that the ledger's own fold (model.replay of this root's ledger) holds done, dropped or superseded.
    The event scans below cannot see two of those ends: a verify pass that reaches done with no close event, and a
    `live` kept that puts a reopened item back. The fold is kept per root while no ledger file changes. A ledger that
    the fold cannot read gives the empty set, so the scan's own answer stands."""
    want = set(ids)
    if not want:
        return set()
    try:
        import model as MO
        head = os.path.join(root, "infrastructure", "state", "ledger", "events.jsonl")
        files = MO.ledger_files(head)
        key = tuple((f, os.stat(f).st_size, os.stat(f).st_mtime_ns) for f in files)
        if _FOLDS.get(root, (None,))[0] != key:
            w = MO.replay_clone(head)
            _FOLDS.clear()
            _FOLDS[root] = (key, {i: it.state for i, it in w.items.items()})
        states = _FOLDS[root][1]
        return {i for i in want if states.get(i) in MO.TERMINAL}
    except Exception:   # noqa: BLE001 - a fold that cannot be read ends nothing: the scan's answer stands
        return set()


_END_KIND_RE = re.compile(r'"event"\s*:\s*"(?:close|drop|supersede|live|verify|implemented)"')
_ANY_ID_RE = re.compile(r'"id"\s*:\s*"([^"\\]*)"')
_CAUSED_BY_RE = re.compile(r'"caused_by"\s*:\s*"([^"\\]*)"')


def ledger_ended(root, ids):
    """-> the subset of ids whose newest close, drop, supersede or reopen (a `live` event with result broken) on any
    shard under infrastructure/state/ledger/events/ is not a reopen (ordered by tsn, file order where it is missing),
    and the ids that the ledger's own fold holds done, dropped or superseded (ledger_fold_ended). The fold is asked only
    about an id that has a verify, implemented or live line on a shard, or any line in the legacy head file
    (ledger/events.jsonl, which only the fold reads): in model's fold only those verbs end an item with no close, drop or
    supersede line, and the whole-ledger fold costs seconds per process (tip_red-20261205212252)."""
    want, last, n, foldable = set(ids), {}, 0, set()
    # two regex gates before the parse: of ~24k end-kind lines, only the wanted ids' are parsed
    for e in _shard_events(root, lambda ln: bool(_END_KIND_RE.search(ln)) and not want.isdisjoint(
            _ANY_ID_RE.findall(ln))) if want else ():
        kind, i = e.get("event"), e.get("id")
        if i not in want or kind not in ("close", "drop", "supersede", "live", "verify", "implemented"):
            continue
        if kind in ("verify", "implemented", "live"):
            foldable.add(i)
        if kind in ("verify", "implemented"):
            continue
        if kind == "live" and e.get("result") != "broken":
            continue
        n += 1
        key = (int(e["tsn"]) if str(e.get("tsn") or "").isdigit() else 0, n)
        if i not in last or key > last[i][0]:
            last[i] = (key, kind != "live")
    head = os.path.join(root, "infrastructure", "state", "ledger", "events.jsonl")
    if want - foldable and os.path.isfile(head):    # the legacy head file: the fold reads it, the scan above does not
        ix = _ledger_ix(root)
        if ix is not None and ix.head is not None:
            foldable.update(want & ix.head["head_ids"])
        else:
            with open(head, encoding="utf-8") as fh:
                for ln in fh:
                    foldable.update(want.intersection(_ANY_ID_RE.findall(ln)))
    scanned = {i for i, (_, done) in last.items() if done}
    return scanned | ledger_fold_ended(root, (want - scanned) & foldable)


def ledger_items_caused_by(root, ids, ended_too=False, named=()):
    """-> [{id, title, needs}] for the ledger items filed (file or spawn) with caused_by one of ids and not ended
    (ledger_ended: closed, dropped or superseded and not reopened since, or ended by the ledger's own fold; ended_too:
    those as well), read from every shard under
    infrastructure/state/ledger/events/. `needs` is the item's current window (ledger_needs), None when it never had
    one. named: item ids taken as well, whatever their caused_by, when any ledger event names them (the items a visit's
    failed lines cite, visit_cited_items; design/specs/2026-11-21-visit-wait-cited-items/boundary.md)."""
    want, filed, named = set(ids), {}, set(named or ())
    ix = _ledger_ix(root) if want or named else None
    if ix is not None:
        _caused_by_from_index(ix, want, named, filed)
    for e in (_shard_events(root, lambda ln: not want.isdisjoint(_CAUSED_BY_RE.findall(ln)) or bool(
            named and any(n in ln for n in named))) if (want or named) and ix is None else ()):
        # parse only a line caused by a wanted id or naming a named one
        if e.get("id") in named and (e.get("id") not in filed or e.get("event") in ("file", "spawn")):
            filed[e.get("id")] = e.get("title") or filed.get(e.get("id")) or ""
        if e.get("event") in ("file", "spawn") and e.get("caused_by") in want:
            filed[e.get("id")] = e.get("title") or ""
    ended = set() if ended_too else ledger_ended(root, list(filed))
    live = [k for k in sorted(filed) if k not in ended]
    needs = ledger_needs(root, live)
    homes = ledger_homes(root, live)
    return [dict({"id": k, "title": filed[k], "needs": needs.get(k)}, **({"home": homes[k]} if k in homes else {}))
            for k in live]


def _caused_by_from_index(ix, want, named, filed):
    """ledger_items_caused_by's fold, from the index: the same rules over the slim events in scan order. The index keeps
    no event that has no title and no verb a question reads (a plain note); for a named id such an event matters only
    when it is the id's first line (it puts the id in with no title), so the id's first line is asked of the index."""
    seen_first = set()
    for k, n, e in ix.placed():
        i = e.get("id")
        if i in named and i not in seen_first:
            seen_first.add(i)
            if ix.first(i) < (k, n) and i not in filed:     # an unkept line named it first: in, with no title yet
                filed[i] = ""
        if i in named and (i not in filed or e.get("event") in ("file", "spawn")):
            filed[i] = e.get("title") or filed.get(i) or ""
        if e.get("event") in ("file", "spawn") and e.get("caused_by") in want:
            filed[i] = e.get("title") or ""
    for i in named - seen_first:        # named only by unkept lines
        if ix.first(i) is not None and i not in filed:
            filed[i] = ""


def ledger_live_endings(root, ids):
    """-> {id: {"sat": tsn, "ends": [{"tsn", "unit"}]}} for these ledger items: the tsn of the item's last TESTPILOT_SAT
    note (0 when none) and its LEFT OPEN endings after it, one per run (a note's role_unit; a note with none, a hand
    note, counts alone), ordered by tsn; None when the ledger folder cannot be read (UNMEASURED, never zero endings).
    The Maturation tick's Test Pilot step counts these (RIMMANDRAKE_ROUTE_SPENT_LIVE_FIXER_PILOT_BY_HAND)."""
    d = os.path.join(root, "infrastructure", "state", "ledger", "events")
    if not os.path.isdir(d):
        return None
    want, notes = set(ids), {i: [] for i in ids}
    try:
        for e in _shard_events(root, lambda ln: '"note"' in ln and ("LEFT OPEN:" in ln or "TESTPILOT_SAT" in ln)) \
                if want else ():
            text = e.get("text") or ""
            if e.get("event") == "note" and e.get("id") in want and str(e.get("tsn") or "").isdigit() and \
                    text.startswith(("LEFT OPEN:", "TESTPILOT_SAT")):
                notes[e["id"]].append((int(e["tsn"]), text.startswith("TESTPILOT_SAT"), e.get("role_unit")))
    except (OSError, UnicodeDecodeError):     # a shard that cannot be read: no partial count
        return None
    out = {}
    for i, got in notes.items():
        got.sort()
        sat = max([t for t, is_sat, _ in got if is_sat] or [0])
        ends, seen = [], set()
        for t, is_sat, unit in got:
            if t > sat and not is_sat and (unit is None or unit not in seen):
                seen.add(unit) if unit else None
                ends.append({"tsn": t, "unit": unit})
        out[i] = {"sat": sat, "ends": ends}
    return out


def _tsn(e):
    return int(e["tsn"]) if str(e.get("tsn") or "").isdigit() else None


def ledger_hand_runs(root, runs):
    """-> {unit: {"settled": bool, "why": str}} for the hand runs of an in-game visit, runs {unit: {item, at}}, or None
    when the ledger folder cannot be read (could not look: no run is settled). A run is settled when its item's newest
    end (close, drop, supersede, or a reopen: a `live` event with result broken) is a close at or after the run's start,
    with a verify of result pass at or after the start, and every bridge it took (`bridge` events with its role_unit)
    was released by it later (design/specs/2026-12-13-stage-six-pauses-records-decide/boundary.md)."""
    d = os.path.join(root, "infrastructure", "state", "ledger", "events")
    if not os.path.isdir(d):
        return None
    units, items = set(runs), {r.get("item") for r in runs.values() if r.get("item")}
    bridge, ends, verified = {u: [] for u in units}, {}, {}
    try:
        for e in _shard_events(root, lambda ln: '"bridge"' in ln or bool(_END_KIND_RE.search(ln))):
            k, t = e.get("event"), _tsn(e)
            if t is None:
                continue
            if k == "bridge" and e.get("role_unit") in units:
                bridge[e["role_unit"]].append((t, e.get("state")))
            elif e.get("id") in items and (k in ("close", "drop", "supersede")
                                           or (k == "live" and e.get("result") == "broken")):
                if e["id"] not in ends or t > ends[e["id"]][0]:
                    ends[e["id"]] = (t, k)
            elif e.get("id") in items and k == "verify" and str(e.get("result") or "").lower() == "pass":
                verified[e["id"]] = max(verified.get(e["id"], 0), t)
    except (OSError, UnicodeDecodeError):
        return None
    out = {}
    for u, r in runs.items():
        start = int(float(r.get("at") or 0) * 1e9)
        item = r.get("item")
        taken = sorted(bridge[u])
        takes = [t for t, st in taken if st == "taken"]
        last_take = max(takes) if takes else None
        freed = [t for t, st in taken if st == "released" and last_take is not None and t > last_take]
        end = ends.get(item)
        if last_take is not None and not freed:
            why = "it took a game's bridge (ledger tsn %d) and the ledger holds no release by it" % last_take
        elif not end or end[1] != "close" or end[0] < start:
            why = "its item %s is not closed since the run began (%s)" % (
                item, "newest end: %s" % (end[1] if end[1] != "live" else "a reopen") if end else "no close")
        elif verified.get(item, 0) < start:
            why = "its item %s has no verify pass since the run began" % item
        else:
            out[u] = {"settled": True, "why": "its item %s is closed with a verify pass since it began%s" % (
                item, ", and it released every bridge it took" if taken else ", and it took no bridge")}
            continue
        out[u] = {"settled": False, "why": why}
    return out


def ledger_caused_by(root, ids):
    """-> {id: caused_by} for these ledger items, from their file or spawn event (an item filed with none is absent)."""
    want, out = set(ids), {}
    for e in _shard_events(root, lambda ln: '"caused_by"' in ln) if want else ():
        if e.get("id") in want and e.get("event") in ("file", "spawn") and e.get("caused_by"):
            out[e["id"]] = e["caused_by"]
    return out


def ledger_homes(root, ids):
    """-> {id: home} for these ledger items: the `home` of their last `home` event (`rimflow home`: mod:<folder>,
    pipeline:<part>, game:<need>, machine:<name>, fix:<Mod> or unplaced), in time order, the fold model.replay does for
    this one field. An item that never had one is absent: no home is no reading, never a home."""
    want, out, seen = set(ids), {}, []
    for e in _shard_events(root, lambda ln: '"home"' in ln) if want else ():
        if e.get("event") == "home" and e.get("id") in want and isinstance(e.get("home"), str):
            seen.append((str(e.get("ts") or ""), e.get("tsn") or 0, e["id"], e["home"]))
    for _, _, i, h in sorted(seen, key=lambda x: (x[0], x[1])):     # shards interleave: time order, not file order
        out[i] = h
    return out


def ledger_needs(root, ids):
    """-> {id: needs} for these ledger items: the `needs` of their file/spawn event, then of each later `needs` event
    (`to`) or `implemented` event that sets one, in shard order (the fold model.replay does for this one field).
    An item that never had one is absent. needs says which window an item's work needs (model.NEEDS)."""
    want, out, seen = set(ids), {}, []
    for e in _shard_events(root, lambda ln: '"needs"' in ln) if want else ():
        # a spawn event names its item in `name`, never `id` (model.py VERBS): the Dispatch step's in-game visit items
        # are spawned (RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_ELEVEN)
        i = e.get("name") if e.get("event") == "spawn" else e.get("id")
        if i not in want:
            continue
        n = e.get("to") if e.get("event") == "needs" else e.get("needs")
        if n and e.get("event") in ("file", "spawn", "needs", "implemented"):
            seen.append((str(e.get("ts") or ""), e.get("tsn") or 0, i, n))
    for _, _, i, n in sorted(seen, key=lambda x: (x[0], x[1])):     # shards interleave: time order, not file order
        out[i] = n
    return out


def ledger_waits(root, ids, now=None):
    """-> {id: "until <date>: <reason>"} for these ledger items whose newest wait or unwait event is a wait still ahead
    of now (model.py's dated wait); a wait date that cannot be read is named as such (the item stays out, never worked as
    free). Shards in time order, as ledger_needs folds them."""
    want, seen = set(ids), []
    for e in _shard_events(root, lambda ln: '"wait"' in ln or '"unwait"' in ln) if want else ():
        if e.get("id") in want and e.get("event") in ("wait", "unwait"):
            seen.append((str(e.get("ts") or ""), e.get("tsn") or 0, e))
    last = {}
    for _, _, e in sorted(seen, key=lambda x: (x[0], x[1])):
        last[e["id"]] = e
    now = time.time() if now is None else now
    out = {}
    for i, e in last.items():
        if e.get("event") != "wait":
            continue
        u = str(e.get("until") or "")
        t = _ts(u[:-1] + "+00:00" if u.endswith("Z") else u)
        if t is None:
            out[i] = "its wait date %r cannot be read" % u
        elif t > now:
            out[i] = "until %s: %s" % (u, e.get("reason") or "no reason given")
    return out


def ledger_titles(root, ids):
    """-> {id: title} for these ledger items: the title of the newest event that carries one (file, spawn or a later
    edit), in time order. An item with no titled event is absent."""
    want, seen = set(ids), []
    for e in _shard_events(root, lambda ln: '"title"' in ln) if want else ():
        if e.get("id") in want and e.get("title"):
            seen.append((str(e.get("ts") or ""), e.get("tsn") or 0, e["id"], str(e["title"])))
    return {i: t for _, _, i, t in sorted(seen, key=lambda x: (x[0], x[1]))}


def bars_named_by(root, mod, ids):
    """-> {bar: [item ids]}: each bar of the mod's test table whose id one of these items' ledger titles names as a
    whole word. The game-only blind exit reads it (read_exit); a bar no title names is absent."""
    tt, _ = read_json(root, mod, "version/test_table.json")
    titles = ledger_titles(root, ids)
    out = {}
    for b in (tt or {}).get("bars") or []:
        bid = b.get("id") if isinstance(b, dict) else None
        if not bid:
            continue
        pat = re.compile(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(str(bid)))
        got = sorted(i for i in ids if pat.search(titles.get(i, "")))
        if got:
            out[bid] = got
    return out


def ingame_debts(root, mod, tt=None):
    """-> what the newest blind cycle left owed to Stage 6, from its own files: fixed Problems never run live, scene
    Polish, planted faults no offline test caught, lane 1's UNSETTLED rows, open ledger items caused by its faults, and
    its SUMMARY's Owed and Unsettled sections verbatim. Each entry names its bars and their stage-6 checks."""
    if tt is None:
        tt, _ = read_json(root, mod, "version/test_table.json")
    have = cycle_numbers(root, mod)
    out = {"cycle": max(have) if have else None, "fixed_problems": [], "later_stage_problems": [], "scene_polish": [],
           "planted_misses": [], "lane1_unsettled": [], "items": [], "owed_text": "", "unsettled_text": ""}
    if not have:
        return out
    base = "%s/cycle_%d" % (BLIND_DIR, out["cycle"])
    d = os.path.join(mod_dir(root, mod), base)
    out["record"] = rel(mod, base)
    summ = read_text(root, mod, base + "/SUMMARY.md") or ""
    out["owed_text"], out["unsettled_text"] = _section(summ, "Owed"), _section(summ, "Unsettled")
    fj, _ = read_json(root, mod, base + "/lane2/faults.json")
    faults = fj if isinstance(fj, list) else (fj or {}).get("faults") or []
    for x in faults:
        if not isinstance(x, dict):
            continue
        bars = _fault_bars(x)
        e = {"id": x.get("id"), "bars": bars, "checks": _stage6_of_bars(tt, bars), "status": x.get("status"),
             "fix": x.get("smallest_fix") or ""}
        cls = fault_class(x)
        if cls.startswith("Problem") and str(x.get("status", "")).startswith("FIXED") and e["checks"]:
            out["fixed_problems"].append(e)
        elif _is_later_stage_marked(x) and not str(x.get("status", "")).startswith("FIXED"):
            out["later_stage_problems"].append(dict(
                e, item=str(x.get("item") or "").strip(), plant=str(x.get("plant") or "").strip(),
                against=x.get("against"), decided_at="6"))
        elif cls.startswith("Polish") and re.search(r"scene|live|stage 6", "%s %s" % (x.get("id"), e["fix"]), re.I):
            out["scene_polish"].append(e)
    pf, _ = read_json(root, mod, base + "/lane2/planted_faults.json")
    pf = {y.get("id"): y for y in (pf if isinstance(pf, list) else (pf or {}).get("faults") or [])
          if isinstance(y, dict)}
    for r in _jsonl(os.path.join(d, "lane2", "planted_results.jsonl")) or []:
        if r.get("id") and r.get("caught") is False:
            bars = _split_bars(r.get("bars") or (pf.get(r["id"]) or {}).get("bars"))
            out["planted_misses"].append({"id": r["id"], "file": r.get("file") or (pf.get(r["id"]) or {}).get("file"),
                                          "new": (pf.get(r["id"]) or {}).get("new"), "bars": bars,
                                          "checks": _stage6_of_bars(tt, bars)})
    l1 = _jsonl(os.path.join(d, "lane2", "lane1_rows_after_fix.jsonl"))
    for r in l1 if l1 is not None else _jsonl(os.path.join(d, "lane1", "lane1_rows.jsonl")) or []:
        if str(r.get("verdict", "")).upper() == "UNSETTLED":
            bars = _split_bars(r.get("bars"))
            out["lane1_unsettled"].append({"id": r.get("id"), "bars": bars, "detail": r.get("detail") or "",
                                           "checks": _stage6_of_bars(tt, bars)})
    ls_items = [e["item"] for e in out["later_stage_problems"] if ITEM_RE.match(e.get("item") or "")]
    out["items"] = ledger_items_caused_by(root, [x.get("id") for x in faults if isinstance(x, dict) and x.get("id")],
                                          named=ls_items)
    return out


UNRUN_FILE = INGAME_DIR + "/unrun.jsonl"


STEVE_NOT_READ = "Steve1, Steve2: through the Guardian test lane, not read from here"


def games_now():
    """-> [line]: who holds each game of this machine now (game_lock.py query_all), then SteveDesktop's games as not read.
    A reading that fails is one `could not look` line with its cause, never a free game."""
    try:
        import game_lock
        lines = [str(r.get("line") or "%s: %s" % (r.get("game"), r.get("state"))) for r in game_lock.query_all()]
    except Exception as e:      # noqa: BLE001  a lock that cannot be read is named, never read as free
        lines = ["could not look at the games of this machine (%s: %s)" % (type(e).__name__, e)]
    return lines + [STEVE_NOT_READ]


def record_unrun(root, mod, item, check, command, offline, sha, by="BENCH", games=None):
    """Appends one row to version/in_game/unrun.jsonl: road-back item `item` closed at an offline stage on its offline
    test (`offline`, green at `sha`); its in-game check `check` is UNRUN, with its exact `command`, because no free game
    could take it (spec §4 Stage 3 exit). `games`: who held each game (default: games_now(), read at the write). -> the
    row. Refuses (ValueError) a row missing any of them."""
    row = {"item": item, "check": check, "command": command, "offline": offline, "sha": sha, "result": "UNRUN",
           "by": by, "at": iso(now_ts()), "games": list(games) if games is not None else games_now()}
    gone = [k for k in ("item", "check", "command", "offline", "sha") if not str(row[k] or "").strip()]
    if gone:
        raise ValueError("an UNRUN record needs %s" % ", ".join(gone))
    p = os.path.join(mod_dir(root, mod), UNRUN_FILE)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


EARLY_FILE = INGAME_DIR + "/early_rows.jsonl"
EARLY_VERDICTS = ("PASS", "FAIL", "UNMEASURED")
IDENTITY_CMD = "python3 src/RimMandrake/rimflow/build_match.py identity --mod %s --tier <the tier you loaded>"


def early_visit(root, mod):
    """-> the visit an early row joins: the open visit while the mod is in in-game acceptance and that visit's driver has
    written nothing (no folder, or only the test lane's rows), else the next visit to open. Raises ValueError when the
    stage record cannot be read: which visit is next is then unknown."""
    rec, why = read_json(root, mod, RECORD)
    if not isinstance(rec, dict):
        raise ValueError("%s cannot be read (%s): which visit the row joins is unknown" % (RECORD, why))
    n = len(ingame_openings(rec))
    if rec.get("stage") == "in_game" and n:
        d = os.path.join(mod_dir(root, mod), INGAME_DIR, "visit_%d" % n)
        return n if not os.path.isdir(d) or not os.listdir(d) or lane_rows_only(d) else n + 1
    return n + 1


LIVE_GATE = None     # a test's planted complete gate; default: authorization for all rows, saved range for PASS


# where a row writer kept why it could not look, in the order read: the census of 2026-12-13 found 58 of 67 COULD NOT
# LOOK rows with an empty `detail` held their cause in one of these (design/RimMandrake/could_not_look_census_2026-12-13.md)
NO_LOOK_CAUSES = ("reading", "error", "why", "observed", "note", "spoiled_by", "unrepaired")


def no_look_cause(r):
    """A COULD NOT LOOK row (its outcome; with no outcome, its verdict COULD NOT LOOK or UNMEASURED) names its cause in
    `detail`, the one field a reader reads: an empty `detail` takes the first cause field that holds text
    ("<field>: <text>"). -> R.
    Raises ValueError when the row names no cause at all (9 rows of the census named none)."""
    o = LK.norm(r.get("outcome"))
    if o != LK.NO_LOOK and (o or str(r.get("verdict") or "").strip().upper() not in (LK.NO_LOOK, "UNMEASURED")):
        return r
    if str(r.get("detail") or "").strip():
        return r
    for k in NO_LOOK_CAUSES:
        v = r.get(k)
        if v not in (None, "", "None", [], {}):
            r["detail"] = "%s: %s" % (k, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
            return r
    raise ValueError("a COULD NOT LOOK row names its cause: put why it could not look in `detail` (what failed, and "
                     "the record that shows it)")


def record_early_row(root, mod, item, row, by="BENCH", tt=None):
    """Appends one live run that a builder or fixer made outside a visit to version/in_game/early_rows.jsonl (item
    RIMMANDRAKE_RUN_LIVE_CHECKS_IN_BUILDER_RUN_WHEN_GAME_FREE). `row` is the row a Stage 6 driver writes in rows.jsonl,
    merged with the identity line; it is stamped with item, by, at and before_visit (early_visit). The build match reads
    it as a row of that visit (build_match.carried_rows). -> the stamped row. Refuses (ValueError) a row that lacks a field
    a visit row needs, naming each one and the identity command; a refused row writes nothing."""
    if tt is None:
        tt, terr = read_json(root, mod, "version/test_table.json")
        if tt is None:
            raise ValueError("version/test_table.json cannot be read (%s): no check can be named" % terr)
    r = dict(row or {})
    bad = []
    if r.get("test") not in dict(ingame_tests(tt)):
        bad.append("test (a stage-6 in-game check of the test table; %r is not)" % r.get("test"))
    if str(r.get("verdict") or "").upper() not in EARLY_VERDICTS:
        bad.append("verdict (one of %s)" % ", ".join(EARLY_VERDICTS))
    if LK.norm(r.get("outcome")) not in LK.OUTCOMES:
        bad.append("outcome (one of %s)" % ", ".join(LK.OUTCOMES))
    for k in ("game", "mod_sha", "command", "evidence", "mod_hash", "game_build"):
        if not str(r.get(k) or "").strip():
            bad.append(k)
    if r.get("site_checked") not in (True, False):
        bad.append("site_checked (true or false)")
    if not isinstance(r.get("held"), list):
        bad.append("held (a list: what the site switched off or locked; [] when the whole mod ran)")
    if not isinstance(r.get("active_mods"), list) or not r.get("active_mods"):
        bad.append("active_mods (the parsed list)")
    if not r.get("tier") and r.get("full_list") is not True:
        bad.append("tier (or full_list true)")
    if not str(item or "").strip():
        bad.append("item")
    if bad:
        raise ValueError("a live row needs: %s. The identity fields are the JSON line `%s` prints after the deploy "
                         "(pass it as --identity)" % ("; ".join(bad), IDENTITY_CMD % mod))
    no_look_cause(r)
    r = _site_gated(r)
    r.update({"item": item, "by": by, "at": iso(now_ts()), "before_visit": early_visit(root, mod)})
    p = os.path.join(mod_dir(root, mod), EARLY_FILE)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return r


SITE_READER = None     # selftests: (game, since, until) -> site_watch readings, in place of this machine's journal


def _site_gated(row):
    """The quiet reading is the recorder's, never the row writer's word (RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_
    PASSED; design/RimMandrake/quiet_enforcement_2026-12-14.md): a PASS or FAIL row is read against the game's site_watch
    journal over the run, and a breach or an incomplete reading records it UNMEASURED. Raises ValueError (REFUSED, writes
    nothing) for a PASS or FAIL row with no run_started."""
    utils = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import site_watch
    row, refusal = site_watch.gate_row(row, reader=SITE_READER)
    if refusal:
        raise ValueError(refusal)
    return row


def record_visit_row(root, mod, n, row, by="BENCH"):
    """Appends one run of a Stage 6 driver or a share run to version/in_game/visit_<n>/rows.jsonl, stamped with `at` (the
    ISO time it was written, unless the row holds a readable one) and `by` (design/specs/2026-11-29-check-rows-carry-time/
    boundary.md: an untimed row cannot show a stalled visit after the fact). -> the stamped row. Refuses (ValueError) a
    row that is not one object or lacks `test` or `verdict`, and a visit the stage record has not opened; a refused row
    writes nothing."""
    import fcntl
    if not isinstance(row, dict):
        raise ValueError("the row is not one JSON object")
    rec, why = read_json(root, mod, RECORD)
    if not isinstance(rec, dict):
        raise ValueError("%s cannot be read (%s): which visits are open is unknown" % (RECORD, why))
    opened = ingame_openings(rec)
    if n not in opened:
        raise ValueError("visit %s is not opened (the stage record opened %s)" % (
            n, ", ".join("visit %d" % k for k in sorted(opened)) or "no visit"))
    bad = [k for k in ("test", "verdict") if not str(row.get(k) or "").strip()]
    if bad:
        raise ValueError("a visit row needs: %s" % ", ".join(bad))
    r = _site_gated(no_look_cause(dict(row)))
    if _ts(r.get("at")) is None:
        r["at"] = iso(now_ts())
    r.setdefault("by", by)
    p = os.path.join(mod_dir(root, mod), INGAME_DIR, "visit_%d" % n, "rows.jsonl")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a+", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        fh.seek(0)
        text = fh.read()
        fh.write(("\n" if text and not text.endswith("\n") else "") + json.dumps(r, ensure_ascii=False, sort_keys=True)
                 + "\n")
    if isinstance(r.get("mod_fix"), dict) or r.get("mod_fixes"):
        import visit_fix_reads as VFR
        try:
            VFR.start_enqueue(root, mod, n)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print("visit fix read enqueue failed: %s; retry: python3 src/RimMandrake/rimflow/visit_fix_reads.py sync %s" %
                  (exc, mod), file=sys.stderr)
    return r


OWNER_ROW_DROPS = ("asserted", "void_system", "repair", "unrepaired", "mod_fix", "mod_fixes", "to_his_eye", "classed",
                   "spoiled_by", "_early", "_visit", "_version")


def owner_row_base(root, mod, check, visit=None):
    """-> (visit k, the check's standing row, where it is): the row every reader takes as the check's newest (the order of
    build_match._visit_rows), of visit `visit` when given. where: "early" (early_rows.jsonl) or "visit" (visit_<k>/rows.jsonl).
    Raises ValueError, naming the repair, when the check has no row of this version or its newest row is an earlier
    version's (a row of this version's file is the one a ruling can follow)."""
    got = [(k, r) for k, r in BM._visit_rows(root, mod, None, strict=False)
           if (r.get("test") or r.get("id")) == check and (visit is None or k == visit)]
    if not got:
        raise ValueError("%s has no row for the check %s%s: a ruling follows a run. REPAIR: record the run first "
                         "(`maturation.py visit-row`/`live-row`), or name the right check (--test) and visit (--visit)" % (
                             mod, check, "" if visit is None else " in visit %d" % visit))
    k, r = got[-1]
    if k == 0:
        raise ValueError("the newest row of %s is of an earlier Design Version: REPAIR: run the check on this version, "
                         "then record the ruling" % check)
    return k, r, ("early" if r.get("_early") else "visit")


def owner_row(root, mod, check, verdict, owner_said=None, by_card=None, visit=None, tt=None, now=None):
    """-> the row of the user's own verdict on a check. It is the check's newest row, with its run's facts (build, game,
    evidence, command, mod_hash), `verdict` and the outcome and class that go with it, by OWNER, his words (`owner_said`)
    or his card (`by_card`), and `overrules` (the old row's time and verdict). It reads no scene and builds no map, so no
    live gate and no acceptance gate holds it (the user, 2026-12-14: recording a verdict reads no scene). The old row is
    never touched. Raises ValueError, with a REPAIR line, for no words, a verdict that is not PASS or FAIL, or a check with
    no row. Nothing is written (see record_owner_row)."""
    verdict = str(verdict or "").strip().upper()
    if verdict not in ("PASS", "FAIL"):
        raise ValueError("--verdict is PASS or FAIL, not %r. REPAIR: pass --verdict PASS or --verdict FAIL" % verdict)
    said, card = str(owner_said or "").strip(), str(by_card or "").strip()
    if not said and not card:
        raise ValueError("an owner row records the user's verdict and needs his words. REPAIR: re-run with --owner-said "
                         "\"<his words>\" (or --by-card <card> when a card of his holds it)")
    if tt is None:
        tt, terr = read_json(root, mod, "version/test_table.json")
        if tt is None:
            raise ValueError("version/test_table.json cannot be read (%s): no check can be named. REPAIR: seed the "
                             "mod's record" % terr)
    if check not in dict(ingame_tests(tt)):
        raise ValueError("%r is no stage-6 in-game check of the test table. REPAIR: name one of: %s" % (
            check, ", ".join(t for t, _ in ingame_tests(tt))))
    k, old, where = owner_row_base(root, mod, check, visit)
    r = {x: y for x, y in old.items() if x not in OWNER_ROW_DROPS}
    was = "%s %s" % (old.get("at") or "an unrecorded time", str(old.get("verdict") or "").upper())
    r.update(verdict=verdict, outcome=LK.SUCCESS if verdict == "PASS" else LK.MOD_FAILURE,
             **{"class": None if verdict == "PASS" else "MOD"})
    r.update(by="OWNER", at=iso(now_ts() if now is None else now), overrules=was)
    r.pop("owner_said", None)
    r.pop("by_card", None)
    if said:
        r["owner_said"] = said
    if card:
        r["by_card"] = card
    first = "THE USER RULED %s on the run of %s (it read %s). This row is his ruling on that run, not a new run; the row " \
            "of that run stays above it." % (verdict, old.get("at") or "an unrecorded time", str(old.get("verdict") or "").upper())
    r["note"] = first + (" Earlier note: %s" % old["note"] if str(old.get("note") or "").strip() else "")
    if where == "early":
        r["before_visit"] = old.get("before_visit", k)
    return k, where, r


def record_owner_row(root, mod, check, verdict, owner_said=None, by_card=None, visit=None, dry_run=False, now=None):
    """Appends owner_row's row to the file that holds the check's newest row (version/in_game/visit_<k>/rows.jsonl, or
    early_rows.jsonl), under the file's lock, after every row there. -> (the row, its file path relative to the mod
    folder). dry_run writes nothing. Raises ValueError as owner_row does."""
    import fcntl
    k, where, r = owner_row(root, mod, check, verdict, owner_said, by_card, visit, now=now)
    rel_ = EARLY_FILE if where == "early" else "%s/visit_%d/rows.jsonl" % (INGAME_DIR, k)
    if dry_run:
        return r, rel_
    p = os.path.join(mod_dir(root, mod), rel_)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a+", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        fh.seek(0)
        text = fh.read()
        fh.write(("\n" if text and not text.endswith("\n") else "") + json.dumps(r, ensure_ascii=False, sort_keys=True)
                 + "\n")
    return r, rel_


def read_unrun(root, mod):
    """-> the UNRUN rows of version/in_game/unrun.jsonl (record_unrun), oldest first; [] when there is none."""
    rows = _jsonl(os.path.join(mod_dir(root, mod), UNRUN_FILE)) or []
    rows = [r for r in rows if isinstance(r, dict) and "_bad" not in r]
    try:
        al = BM.check_aliases(root, mod)
    except ValueError:      # the rows readers raise on an unreadable alias file; here the rows read as recorded
        al = {}
    return [dict(r, check=al[r["check"]], _alias_of=r["check"]) if r.get("check") in al else r for r in rows]


def unrun_owed(root, mod, tt=None, carried=None, git=None):
    """-> the UNRUN rows still owed a run, each with `owed_why`. A row is met when its check's deciding row (carried_rows:
    {check: row}) ran on a commit that contains the UNRUN row's sha; when git cannot resolve either commit, when that row
    is of a visit that opened after the UNRUN row was written. design/specs/2026-11-24-walk-owes-its-checks/boundary.md."""
    rows = unrun_live(read_unrun(root, mod), tt if tt is not None else read_json(root, mod, "version/test_table.json")[0],
                      moved_to_next(root, mod, "scenes"))
    if not rows:
        return []
    last = BM.carried_rows(root, mod) if carried is None else carried
    rec = load(root, mod)
    opened = ingame_openings(rec) if rec else {}
    g = git or BM.RR.Git(root)
    held_, out = {}, []
    deciding = {u.get("check"): last.get(u.get("check")) for u in rows}
    g.revs([u.get("sha") for u in rows] + [(r or {}).get("mod_sha") for r in deciding.values()])     # one git call
    g.is_ancestor([(g.rev(u.get("sha")), g.rev(r.get("mod_sha"))) for u in rows for r in [deciding[u.get("check")]]
                   if r and not LK.spoiled(r) and g.rev(u.get("sha")) and g.rev(r.get("mod_sha"))])   # and one for all pairs
    for u in rows:
        r = last.get(u.get("check"))
        if not r or LK.spoiled(r):
            out.append(dict(u, owed_why="no run of it speaks for the mod"))
            continue
        a, b = g.rev(u.get("sha")), g.rev(r.get("mod_sha"))
        if a and b:
            if (a, b) not in held_:
                held_[(a, b)] = g.is_ancestor([(a, b)])[(a, b)]
            if not held_[(a, b)]:
                out.append(dict(u, owed_why="its last row ran on %s, which does not hold %s" % (
                    r.get("mod_sha"), u.get("sha"))))
            continue
        t_open, t_row = _ts(opened.get(r.get("_visit"))), _ts(u.get("at"))
        if t_open is None or t_row is None or t_open <= t_row:
            out.append(dict(u, owed_why="git cannot resolve %s or %s, and its last row is of no later visit" % (
                u.get("sha"), r.get("mod_sha"))))
    return out


def _git_log(root, since, until, path):
    """-> [(commit, [files])] oldest first, committed in (since, until] under path; raises OSError when git cannot say."""
    try:
        # --since ends git's walk: the whole history of a path reads 900 MB of pack. A day early, for commit clocks that
        # run back; the exact line is drawn below.
        r = own_cgroup.run(["git", "-C", root, "log", "--reverse", "--no-merges", "--format=%x00%H %ct", "--name-only",
                            "--since=%d" % (int(since) - 86400), "--", path], capture_output=True, text=True, timeout=120)
    except subprocess.SubprocessError as e:
        raise OSError("git cannot list the commits of %s: %s" % (path, e)) from e
    if r.returncode:
        raise OSError("git cannot list the commits of %s: %s" % (path, r.stderr.strip()[-200:]))  # cut-ok: exception message
    out = []
    for blk in r.stdout.split("\0")[1:]:
        head, _, names = blk.partition("\n")
        sha, t = head.split()
        if since < int(t) <= until:
            out.append((sha, [x for x in names.split("\n") if x]))
    return out


def landed_at_walk(root, mod, rec, n):
    """-> the commits that changed the mod's shipped C# or XML while it stood at Stage 7 or 8 before visit n opened: each
    owes one fresh reader (a fix made outside any sitting, which no other reader sees). [] when visit n opened from
    another stage, or by his walk's own result (its fixes come after it). Raises OSError when git cannot list them."""
    moves = [m for m in (rec or {}).get("moves") or [] if isinstance(m, dict)]
    into = [i for i, m in enumerate(moves) if m.get("to") == "in_game"]
    if n < 1 or n > len(into):
        return []
    mv = moves[into[n - 1]]
    if mv.get("from") not in ("pre_human", "his_walk") or (mv.get("confirmed") or {}).get("walk_result"):
        return []
    left = next((m for m in reversed(moves[:into[n - 1]]) if m.get("to") == "pre_human"), None)
    t1, t2 = _ts((left or {}).get("at")), _ts(mv.get("at"))
    if t1 is None or t2 is None:
        raise OSError("the moves around visit %d carry no time that reads" % n)
    base = BM.RR.mod_root(mod)
    log = _git_log(root, t1, t2, base + "/")
    if not log:
        return []
    ships = BM.RR.Relation(root, mod, {}).shipped_cs("HEAD")[0]
    from tweak import reviewed_commit
    return [sha for sha, files in log if any(f in ships or f.endswith(".xml") for f in files)
            and not reviewed_commit(root, mod, sha)]


def walk_stage_why(root, mod):
    """-> None when the mod's version/walk_stage.json reads as walk_stage.py needs it, else why not (one line)."""
    try:
        import walk_stage as WS
        WS.load_config(mod, root=root)
    except Exception as e:  # noqa: BLE001  walk_stage.Stop names the fault; anything else is a fault too
        return "%s" % (getattr(e, "why", None) or e)
    return None


# RIMMANDRAKE_GATE_HIS_WALK_ON_STAGED_WALK_AND_JUDGED_LOOK (design/specs/2026-12-13-walk-brief-card-needs-the-look/
# boundary.md): the Walk brief card stages the walk and needs a fresh judge's look READY on the build of now.
WALK_LOOK = "version/walk_brief/walk_look_arrival_%d.json"     # under WALK_BRIEF_DIR; only the walk-look unit writes it
WALK_LOOK_STATES = ("READY", "NOT READY", "COULD NOT LOOK")
WALK_LOOK_CMD = "python3 src/RimMandrake/rimflow/maturation_dispatch.py walk-look-unit %s --game <a free game> --seat BENCH"


def walk_look_rel(rec):
    return WALK_LOOK % int((rec or {}).get("pre_human_arrivals") or 0)


def _walk_rebuild_scripts(root, mod, cfg_blob, folders):
    """-> (paths[], None) or (None, why): repo-relative scripts under this mod's folders or design/concepts/<Mod>/
    named in version/walk_stage.json's rebuild.steps (run or args). Shared tools outside the mod are excluded."""
    try:
        r = subprocess.run(["git", "-C", root, "cat-file", "-p", cfg_blob], capture_output=True, text=True,
                           timeout=600, stdin=subprocess.DEVNULL)  # budget: danger=a hung git holds the tick; evidence=none of a hang; longest=0.02s (single walk_stage.json blob)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "git cat-file %s could not be read (%s: %s)" % (cfg_blob, type(e).__name__, e)
    if r.returncode:
        return None, "git cat-file %s exit %d: %s" % (cfg_blob, r.returncode, (r.stderr or "").strip())
    try:
        doc = json.loads(r.stdout or "{}")
    except ValueError:
        return [], None
    steps = ((doc.get("rebuild") or {}).get("steps") or []) if isinstance(doc, dict) else []
    prefixes = tuple(f.rstrip("/") + "/" for f in list(folders) + ["design/concepts/%s" % mod])
    found = set()
    for step in steps:
        if not isinstance(step, dict):
            continue
        cands = []
        if isinstance(step.get("run"), str):
            cands.append(step["run"])
        if isinstance(step.get("args"), list):
            cands.extend(a for a in step["args"] if isinstance(a, str))
        for raw in cands:
            norm = os.path.normpath(raw.replace("\\", "/"))
            if norm.startswith(prefixes):
                found.add(norm)
    return sorted(found), None


def walk_look_build(root, mod, rev="HEAD"):
    """-> (build, None) or (None, why): the hash of the git blobs at `rev` of the mod's shippable files (the deploy's own
    decider, deploy_custom_mods.shippable, under each code home of mod_built.code_homes), its version/walk_stage.json,
    its version/small_list.json, and any mod-local rebuild script named in version/walk_stage.json's rebuild.steps.
    A note, a selftest or C# source that ships no new DLL is not a new build."""
    import hashlib
    import mod_built as MBT
    import deploy_custom_mods as DCM

    def read(r):
        try:
            with open(os.path.join(root, r), encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return None
        except OSError as e:
            return "{unreadable: %s}" % e
    homes, problem = MBT.code_homes(mod, read, lambda r: os.path.isdir(os.path.join(root, r)))
    if problem:
        return None, "the mod's code homes could not be read: %s" % problem
    folders = [h["folder"].rstrip("/") for h in homes or []]
    cfg = [rel(mod, "version/walk_stage.json"), rel(mod, "version/small_list.json")]
    try:
        r = subprocess.run(["git", "-C", root, "ls-tree", "-r", rev, "--"] + folders + cfg, capture_output=True,
                           text=True, timeout=600, stdin=subprocess.DEVNULL)  # budget: danger=a hung git holds the tick; evidence=none of a hang; longest=0.12s (walk_look_build of GimmeSomeSlack, its git ls-tree 0.00 s in 3 runs, SteveDesktop, 2026-12-13)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "git ls-tree %s could not be read (%s: %s)" % (rev, type(e).__name__, e)
    if r.returncode:
        return None, "git ls-tree %s exit %d: %s" % (rev, r.returncode, (r.stderr or "").strip())
    entries = []
    cfg_blob = None
    for ln in (r.stdout or "").splitlines():
        meta, _, path = ln.partition("\t")
        blob = meta.split()[-1]
        entries.append((blob, path))
        if path == cfg[0]:
            cfg_blob = blob
    if cfg_blob is None:
        return None, "no %s at %s" % (cfg[0], rev)
    extra, ewhy = _walk_rebuild_scripts(root, mod, cfg_blob, folders)
    if extra is None:
        return None, ewhy
    extra_set = set(extra)
    lines = []
    for blob, path in entries:
        home = next((f for f in folders if path.startswith(f + "/")), None)
        if home is not None and path not in extra_set and not DCM.shippable(os.path.relpath(path, home)):
            continue
        lines.append("%s %s" % (blob, path))
    outside = [p for p in extra if not any(p.startswith(f + "/") for f in folders) and p not in cfg]
    if outside:
        try:
            r2 = subprocess.run(["git", "-C", root, "ls-tree", "-r", rev, "--"] + outside, capture_output=True,
                                text=True, timeout=600, stdin=subprocess.DEVNULL)  # budget: danger=a hung git holds the tick; evidence=none of a hang; longest=0.05s (extra rebuild scripts)
        except (OSError, subprocess.SubprocessError) as e:
            return None, "git ls-tree %s could not be read (%s: %s)" % (rev, type(e).__name__, e)
        if r2.returncode:
            return None, "git ls-tree %s exit %d: %s" % (rev, r2.returncode, (r2.stderr or "").strip())
        for ln in (r2.stdout or "").splitlines():
            meta, _, path = ln.partition("\t")
            lines.append("%s %s" % (meta.split()[-1], path))
    return hashlib.sha1("\n".join(sorted(set(lines))).encode()).hexdigest(), None


def walk_look_read(root, mod, rec=None, build=None):
    """-> {path, state, lines, record, build_now, ready, why[]}: this arrival's walk look record read against the build of
    HEAD. ready only when the record reads READY, every one of its passes (`pass_states`, when it has them) reads READY
    and it names the build of now; why says each reason it is not. It reads no
    station's OPEN line (OPEN also holds his picks and questions). It never raises."""
    rec = rec if rec is not None else (load(root, mod) or {})
    p = walk_look_rel(rec)
    out = {"path": rel(mod, p), "state": None, "lines": [], "record": None, "build_now": None, "ready": False, "why": []}
    try:
        bn, bwhy = build if build is not None else walk_look_build(root, mod)
    except Exception as e:      # noqa: BLE001  could not look is never READY
        bn, bwhy = None, "%s: %s" % (type(e).__name__, e)
    out["build_now"] = bn
    got, err = read_json(root, mod, p)
    if got is None:
        out["why"].append("no walk look record %s (%s)" % (out["path"], err))
    elif not isinstance(got, dict) or got.get("state") not in WALK_LOOK_STATES:
        out["why"].append("%s does not read as a walk look record (state %r)" % (
            out["path"], got.get("state") if isinstance(got, dict) else None))
    else:
        out.update(record=got, state=got["state"], lines=[str(x) for x in got.get("lines") or []])
        if got["state"] != "READY":
            out["why"].append("the look reads %s: %s" % (got["state"], "; ".join(out["lines"][:12]) or got.get("why")))
        elif isinstance(got.get("pass_states"), list) and (not got["pass_states"] or any(
                x != "READY" for x in got["pass_states"])):     # one clean pass decides nothing
            out["why"].append("the look reads READY but its passes read %s: READY needs every pass clean at every "
                              "station" % ", ".join(map(str, got["pass_states"])))
    if bn is None:
        out["why"].append("the build of now could not be read: %s" % bwhy)
    elif out["record"] is not None and out["record"].get("build") != bn:
        out["why"].append("the look was of build %s at %s; the build of now is %s" % (
            str(out["record"].get("build"))[:12], str(out["record"].get("sha"))[:10], bn[:12]))
    out["ready"] = not out["why"]
    return out


def walk_owed(root, mod, rec=None, *, deploy_stamp=False):
    """-> {owed: {check: why}, why: [cause]}: the in-game checks that must run before he walks (Stage 7 and 8). Owed: an
    UNRUN row not met, or a row the build match no longer counts because the change touches its check or cannot be related
    to it. why: what could not be read; then nothing is known to be clean. It never raises. The Dispatch tick passes
    deploy_stamp, as for read_ingame_exit."""
    out = {"owed": {}, "why": []}
    try:
        rec = rec or load(root, mod)
        tt, terr = read_json(root, mod, "version/test_table.json")
        if tt is None:
            out["why"].append("version/test_table.json: %s" % terr)
            return out
        tests, last = dict(ingame_tests(tt)), BM.carried_rows(root, mod)
        for u in unrun_owed(root, mod, tt, carried=last):
            if u.get("check") in tests:     # a check outside the table has no row a program knows: it holds nothing
                out["owed"].setdefault(u["check"], "UNRUN: %s" % u["owed_why"])
        # Read the source and tier changes first; only a source change that may touch a row needs the walk folder
        # (about 30 s of Windows reads for Pyrelands).
        rel_ = BM.RR.relate(root, mod, tests, {t: r for t, r in last.items() if t}, compare_mod_lists=True)
        for t, why in BM.planned_list_owed(root, mod, tests.items(), last, rel_["new"]).items():
            out["owed"].setdefault(t, why)
        if not (rel_["touched"] or rel_["unreadable"]):
            return out
        # an asserted check whose row the change since its commit leaves untouched is owed by no reading below
        # (conductor_assert.py: no reader holds the walk for an asserted check on the build it names)
        stands = {t for t, r in last.items() if t and CA.overrules_reading(r)
                  and ((rel_.get("rows") or {}).get(t) or {}).get("state") == "untouched"}
        n = max(1, len(ingame_openings(rec)))
        ex = read_ingame_exit(root, mod, n, tt, deploy_stamp=deploy_stamp)
        bm = ex.get("build_match")
        if ex.get("builder_rows"):
            out["owed"].update({t: w for t, w in (ex.get("builder_owed") or {}).items() if t not in stands})
            if ex["state"] != "met" and not out["owed"]:
                out["why"].extend(ex["why"])
        elif not bm:
            out["why"].append("visit %d gives no build match (its exit reads %s)" % (n, ex.get("state")))
        elif bm.get("walk_why"):
            out["why"].append("the walk build cannot be read: %s" % "; ".join(bm["walk_why"]))
        else:
            for t in bm["rerun"]:
                x = bm["rows"][t]
                if x.get("relation") in ("touched", "unreadable") and t not in stands:
                    out["owed"].setdefault(t, x["why"])
    except Exception as e:      # noqa: BLE001  a reading that cannot be made is named, never read as clean
        out["why"].append("the in-game checks owed could not be read (%s: %s)" % (type(e).__name__, e))
    return out


def unrun_lines(root, mod):
    """-> the Stage 6 brief's lines for the in-game checks still UNRUN (unrun_owed): a met one is not run again."""
    tt = read_json(root, mod, "version/test_table.json")[0]
    return unrun_lines_of(unrun_owed(root, mod, tt), tt, moved_to_next(root, mod, "scenes"))


def unrun_live(rows, tt, moved=()):
    """-> those UNRUN rows without the check of a paused raid scene, of one that another check of the table replaces, or
    of one that moved to the next version."""
    tests = (tt or {}).get("tests") or {}
    gone = {x for t in tests.values() if isinstance(t, dict) for x in t.get("replaces") or []} | set(moved)
    return [r for r in rows or [] if r.get("check") not in gone and not (RP.paused() and RP.stages(tests.get(r.get("check"))))]


def unrun_lines_of(rows, tt, moved=()):
    """-> those lines, one per row of unrun_live."""
    rows = unrun_live(rows, tt, moved)
    if not rows:
        return ["- none recorded"]
    return ["- Item `%s` (closed offline on `%s` at %s): in-game check `%s` is UNRUN; run `%s`." % (
        r.get("item"), r.get("offline"), r.get("sha"), r.get("check"), r.get("command")) for r in rows]


_VISIT_ITEM_RE = re.compile(r"IN_GAME_(ACCEPTANCE|VISIT)")
# the in-game stewards' own items (autonomy.item_name: route, confirm, complete, batch fix): the work, not a fault
# (a later batch fix before the same visit drops SET to fit: ..._OPEN_BEFORE_VISIT_<N>_RUN_<K>)
_STEWARD_ITEM_RE = re.compile(r"^RIMMANDRAKE_(?:ROUTE|CONFIRM|COMPLETE)_.*_VISIT_[A-Z]+(?:_|$)|_OPEN_(?:SET_)?BEFORE_VISIT_")


def _visit_cause_re(mod):
    """-> the pattern of the item names the mod's own in-game work runs under: a driver
    (RIMMANDRAKE_DRIVE_<MOD>_IN_GAME_ACCEPTANCE_VISIT_<N>), a share, a route or confirm steward (..._<MOD>_VISIT_<N>_...)
    and a batch fix (..._<MOD>_OPEN_SET_BEFORE_VISIT_<N>). The mod is written whole, or shortened as the tick's namer
    shortens it (maturation_dispatch.short_mod: a prefix and 4 hex of its SHA-1)."""
    import hashlib
    words = [w for w in re.split(r"[^A-Z0-9]+", str(mod).upper()) if w]
    joined, h = "".join(words), hashlib.sha1(str(mod).encode("utf-8")).hexdigest()[:4].upper()
    alts = ["_".join(words)] + [re.escape(joined[:k] + h) for k in range(len(joined))]
    return re.compile(r"^RIMMANDRAKE_[A-Z]+_(?:%s)_(?:[A-Z0-9]+_)*VISIT_[A-Z]+(?:_|$)" % "|".join(alts))


def _ledger_visit_causes(root, mod):
    """-> the ids that file or spawn events under infrastructure/state/ledger/events/ name as caused_by and that are the
    mod's own in-game work (_visit_cause_re). Raises OSError when a shard cannot be read."""
    pat, out = _visit_cause_re(mod), set()
    for e in _shard_events(root, lambda ln: '"caused_by"' in ln):
        c = e.get("caused_by")
        if e.get("event") in ("file", "spawn") and isinstance(c, str) and pat.match(c):
            out.add(c)
    return out


def visit_open(root, mod, n):
    """True when visit n is the mod's open in-game visit: the stage is in_game and n is its newest opening. Only then
    does a row run early for a later visit count for visit n (a closed visit keeps its own rows; the next visit counts
    the early rows). A record that is absent or not JSON is not open (read_json gives None)."""
    rec, _ = read_json(root, mod, RECORD)
    return isinstance(rec, dict) and rec.get("stage") == "in_game" and n == max(1, len(ingame_openings(rec)))


def open_fix_set(root, mod, n, ex, version, tt=None, *, deploy_stamp=False):
    """-> {items, blocking, unread}: the open faults of the mod that one fix run takes ALL of before visit n's counted
    pass (owner, 2026-12-05: "gather more than one fault, then sit and fix them ALL at the same time before the next
    judging"; design/specs/2026-12-05-batch-fix-before-counted-pass/boundary.md). Each item is {source, what, ref,
    blocks}. The sources:
    - fresh_read: a mod fix that no fresh reader has read (read_ingame_exit's fix_readers_owed of visit n, else of
      visit n-1);
    - early_look: each fault he named at an early look with no resolve after it, one item per fault
      (early_look.open_faults; a ready save, a skip and a look with no words hold nothing);
    - ticket: an open ledger item filed caused by the mod's own in-game work (_visit_cause_re), or cited by a failed
      line of a visit up to n (visit_cited_items), less the visit items themselves, an item placed off the mod (its
      home) and an item a paused or moved scene alone cites. One whose window is `owner` is listed and holds nothing:
      it waits for his act. One whose window is the live game (LIVE_NEEDS) is listed and holds nothing: no offline
      batch fix can close it, and the visit's driver carries it.
    A scene edited since its last green run is not a source here: the visit runs that scene again (ingame_to_run), so
    holding the visit for it would hold it for good. A source that cannot be read goes to unread, and holds the pass
    (could not look is never free)."""
    items, unread = [], []
    try:
        owed = (ex or {}).get("fix_readers_owed")
        if owed is None and n > 1:
            owed = read_ingame_exit(root, mod, n - 1, tt, deploy_stamp=deploy_stamp).get("fix_readers_owed")
        for o in owed or []:
            items.append({"source": "fresh_read", "ref": "%s (%s)" % (o.get("fix"), o.get("check")), "blocks": False,
                          "what": "the mod fix %s of %s owes a fresh reader: %s" % (o.get("fix"), o.get("check"),
                                                                                     o.get("why"))})
    except Exception as e:      # noqa: BLE001  could not look is never free
        unread.append("fresh_read: the last visit's exit could not be read (%s: %s)" % (type(e).__name__, e))
    try:
        import early_look as EL
        for k, x in enumerate(EL.open_faults(EL.record_for(root, mod, version)), 1):
            items.append({"source": "early_look", "ref": "early look fault %d" % k, "blocks": True, "at": x["at"],
                          "what": "early look fault %d, which he named %s and no resolve closed: \"%s\"" % (
                              k, EL.pac(x["at"]), x["said"])})
    except Exception as e:      # noqa: BLE001
        unread.append("early_look: %s could not be read (%s: %s)" % ("version/early_look.json", type(e).__name__, e))
    try:
        cited = []
        for k in [v for v in visit_numbers(root, mod) if v <= n]:
            p = os.path.join(mod_dir(root, mod), INGAME_DIR, "visit_%s" % k, "rows.jsonl")
            if not os.path.exists(p):
                continue
            got = visit_cited_items(root, mod, k)
            if got is None:
                raise OSError("visit_%s/rows.jsonl cannot be read" % k)
            cited += [c for c in got if c not in cited]
        paused = set(paused_scene_items(root, mod, cited)) if cited else set()
        homes_ok = "mod:%s" % mod
        for x in ledger_items_caused_by(root, sorted(_ledger_visit_causes(root, mod)),
                                        named=[c for c in cited if c not in paused]):
            i = x["id"]
            h = x.get("home")
            if _VISIT_ITEM_RE.search(i) or _STEWARD_ITEM_RE.search(i) or i in paused or (isinstance(h, str) and h and h not in ("unplaced", homes_ok)):
                continue
            his = x.get("needs") == "owner"
            # a live-game item: the batch fix is offline and may take no game, so only the visit's driver can close it
            # (AUT._road_back hands it over as game_items); holding the visit on it held the visit for good
            live = x.get("needs") in LIVE_NEEDS
            items.append({"source": "ticket", "ref": i, "blocks": not (his or live),
                          "what": "open item %s (needs %s)%s" % (
                              i, x.get("needs") or "unset", ": his act, it holds nothing" if his else
                              ": the live game's, the visit carries it and it holds nothing" if live else "")})
    except Exception as e:      # noqa: BLE001
        unread.append("ticket: the ledger could not be read (%s: %s)" % (type(e).__name__, e))
    return {"items": items, "blocking": [x for x in items if x["blocks"]], "unread": unread}


def batch_fix_text(n, op):
    """-> the one line that names the batch fix owed before visit n's counted pass, and each thing it takes."""
    parts = [x["what"] if x["ref"] in x["what"] else "%s: %s" % (x["ref"], x["what"]) for x in op.get("blocking") or []]
    parts += ["could not look: %s" % u for u in op.get("unread") or []]
    return "fix the whole open set in one run before visit %d's counted pass (%d open): %s" % (
        n, len(parts), "; ".join(parts))


def ingame_facts(root, mod, *, deploy_stamp=False):
    """-> what in-game acceptance owes now: visit (the moves into in_game so far), exit (read_ingame_exit of visit_N),
    checks (the stage-6 ids), testq (those carrying a testq block: what SteveDesktop's queue may admit), and owed:
    "run" (no visit_N folder, or only the test lane's rows in it: a live driver is owed) | "no exit block" | "exit met" | "exit not met" | "blocked" (a
    hold, a version mismatch, an unreadable table, no stage-6 check, a folder past the record) | "fix" (a run or a met
    exit while the open set holds: one batch-fix run takes it all first; open_set, batch_fix)."""
    rec = load(root, mod)
    if rec is None:
        return {"mod": mod, "stage": UNM, "why": "no stage record"}
    cur = rec["stage"]
    out = {"mod": mod, "version": rec.get("version"), "stage": cur, "since": rec.get("since")}
    if cur != "in_game":
        return out
    n = max(1, len(ingame_openings(rec)))
    tt, terr = read_json(root, mod, "version/test_table.json")
    v, verr = read_json(root, mod, "version/VERSION.json")
    blocked = []
    if held(read_text(root, mod, "journal.md"), cur):
        blocked.append("a Conductor hold stands on stage 6 (a kind hold line with no later kind release)")
    if v is None or v.get("version") != rec.get("version"):
        blocked.append("the record says version %s; VERSION.json says %s" % (rec.get("version"),
                                                                          (v or {}).get("version", verr)))
    if tt is None:
        blocked.append("version/test_table.json: %s" % terr)
    checks = ingame_tests(tt)
    if tt is not None and not checks:
        blocked.append("the test table names no stage-6 in-game check")
    have = visit_numbers(root, mod)
    past = [k for k in have if k > n]
    if past:
        blocked.append("visit folder(s) %s are past the record's visit %d" % (past, n))
    ex = read_ingame_exit(root, mod, n, tt, deploy_stamp=deploy_stamp)
    out.update({"visit": n, "visits_present": have, "exit": ex, "opened": ingame_openings(rec).get(n) or rec.get("since"),
                "blocked": blocked, "checks": [k for k, _ in checks],
                "tag_flaws": LK.table_flaws(tt),
                "full_list": [k for k, t in checks if BM.is_full(t)],
                "testq": [k for k, t in checks if isinstance(t.get("testq"), dict)]})
    try:
        list_why = {}
        out["to_run"], out["counted_earlier"] = ingame_to_run(root, mod, n, tt, list_why=list_why)
        if list_why:
            out["to_run_why"] = "; ".join("%s: %s" % (k, why) for k, why in list_why.items())
    except Exception as e:      # a relation that cannot be read relates nothing: every check runs
        out["to_run"], out["counted_earlier"] = [k for k, _ in checks], []
        out["to_run_why"] = "the change relation could not be read (%s: %s)" % (type(e).__name__, e)
    out["owed"] = ("blocked" if blocked else "run" if ex["state"] == "absent" or (
                       ex.get("builder_rows") and ex["state"] != "met") else
                   "no exit block" if ex["state"] == "no_exit_block" else
                   "exit met" if ex["state"] == "met" else "exit not met")
    # the open set is gathered before a counted pass starts: while any of it is open the next act is ONE run that fixes
    # it all (owner, 2026-12-05; design/specs/2026-12-05-batch-fix-before-counted-pass/boundary.md)
    try:
        op = open_fix_set(root, mod, n, ex, rec.get("version"), tt, deploy_stamp=deploy_stamp)
    except Exception as e:      # noqa: BLE001  could not look is never free
        op = {"items": [], "blocking": [], "unread": ["the open set: %s: %s" % (type(e).__name__, e)]}
    out["open_set"] = op
    if out["owed"] in ("run", "exit met") and (op["blocking"] or op["unread"]):
        # a met exit waits too: the version never goes on to his walk past an open fault (his own findings first)
        out["owed"], out["batch_fix"] = "fix", batch_fix_text(n, op)
    return out


def bridge_idle(purpose, seat="BENCH", runner=subprocess.run, game=None, lock=None, attempt=None):
    """-> (takeable, text): may a NEW run take game `game` (None: a)? Read from the game's lock, the one record of who
    drives it (game_lock.py, RIMMANDRAKE_BUILD_ONE_GAME_LOCK_CLAIM_FOUR_RECORDS_DISAGREE): any live holder, this
    shell's own window included, is a hold; a holder whose process is gone holds nothing; a lock that cannot be read is
    not takeable. Only his OWNER lock, whose rule needs his interactions measured, and a
    machine with no lock readable here, ask `rimflow bridge idle` (the delegated take's own verdict, read-only).
    MATURATION_BRIDGE_IDLE names a stand-in command (the selftests'); a reading that fails is not takeable.
    lock: a game_lock.query stand-in (the selftests'). A game of another machine (Steve1, Steve2 read on Archmagi) is
    read from its lock on that machine, over its door (remote_idle)."""
    cmd = os.environ.get("MATURATION_BRIDGE_IDLE")
    if not cmd:
        import game_lock as GL
        g = game or "a"
        if _far_game(g):
            return remote_idle(g, runner=runner, attempt=attempt)
        path = GL.lock_path(g)
        if path or lock:
            r = (lock or GL.query)(g, pipe=False, path=path)
            if r["state"] == "UNKNOWN":
                return False, "NOT TAKEABLE  " + r["line"]
            if r.get("seat") != "OWNER":
                kept_mine = bool(r.get("kept_mine") or (attempt and (r.get("kept_for") or {}).get("attempt") == attempt))
                if r["state"] == "HELD" or (r.get("kept_for_run") and not kept_mine):
                    return False, "NOT TAKEABLE  " + r["line"]      # kept: a launch chose it for its run
                return True, "TAKEABLE  " + r["line"]
    argv = ([sys.executable, cmd] if cmd else [sys.executable, os.path.join(HERE, "cli.py")]) + [
        "bridge", "idle", "--for", purpose, "--seat", seat]
    import game_instance as GI
    env = GI.child_env(game or "a")
    if attempt:
        env["RM_ATTEMPT_ID"] = attempt
    try:
        r = runner(argv, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL, env=env)  # budget: class=rimflow
    except (OSError, subprocess.SubprocessError) as e:
        return False, "the bridge reading failed: %s" % e
    text = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
    line = next((x for x in reversed(text) if x.startswith(("TAKEABLE", "NOT TAKEABLE"))), text[-1] if text else "")
    go = r.returncode == 0 and line.startswith("TAKEABLE")
    if go and not cmd:      # seat BENCH reads another BENCH run's hold as ours: a live holder process is that run's
        import host_guard   # new_run: the question is for a NEW run, so this shell's own window hold is a hold too
        with host_guard.instance_env(game if game and game != "a" else None):
            held = host_guard.crossing(new_run=True)
        if held:
            return False, "NOT TAKEABLE  %s: %s" % (_gn(game or "a"), held)
    return go, line or "no reading (rc %s)" % r.returncode


def _far_game(game):
    """-> (machine, letter) when `game` is another machine's game ('stevedesktop.b' on Archmagi), else None."""
    import game_names
    return game_names.elsewhere(game)


# budget: danger=a hung ssh holds the Dispatch tick; ends no work: a game whose lock is not read in time reads NOT TAKEABLE
# and the visit waits one tick. Evidence: a lock query reads in about 50 ms on SteveDesktop (measured 2026-12-10).
REMOTE_LOCK_TIMEOUT_S = 120


def remote_idle(game, runner=subprocess.run, attempt=None):
    """-> (takeable, text) for another machine's game, read from its lock THERE: `game_lock.py query <name> --json` in
    the machine's seat clone, over its WSL door (run_host). That query reads his `pipe off game:` hold there too. FREE is
    takeable; HELD, his hold and a reading that fails are not (could not look is never free)."""
    import run_host
    far = _far_game(game)
    name = _gn(game)
    target = run_host.door(far[0]) if far else None
    if not target:
        return False, "NOT TAKEABLE  %s: no door to its machine %s (run_host.HOSTS)" % (name, far and far[0])
    argv = run_host._ssh(target, "cd %s && python3 src/RimMandrake/rimflow/game_lock.py query %s --json" % (
        run_host.BENCH, name))
    try:
        r = runner(argv, capture_output=True, text=True, timeout=REMOTE_LOCK_TIMEOUT_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return False, "NOT TAKEABLE  %s: its lock could not be read over %s: %s" % (name, target, e)
    lines = [x for x in (r.stdout or "").splitlines() if x.strip().startswith("{")]
    try:
        q = json.loads(lines[-1])
    except (IndexError, ValueError):
        return False, "NOT TAKEABLE  %s: its lock could not be read over %s (rc %s): %s" % (
            name, target, r.returncode, ((r.stderr or r.stdout or "").strip().splitlines() or ["no output"])[-1][:200])  # cut-ok: terminal display of the last line of a failed ssh read
    line = q.get("line") or "%s: %s" % (name, q.get("state"))
    import driver_lock as DL
    mine = attempt or DL.my_attempt()
    kept_mine = bool(mine and (q.get("kept_for") or {}).get("attempt") == mine)
    if q.get("state") == "FREE" and not q.get("pipe_hold") and (not q.get("kept_for_run") or kept_mine):
        return True, "TAKEABLE  " + line
    return False, "NOT TAKEABLE  " + line


def _check_lines(tt, ids, root):
    tests = (tt or {}).get("tests") or {}
    out = []
    for t in ids:
        x = tests.get(t) or {}
        out.append("- **`%s`** (%s; decides %s): %s" % (t, x.get("kind", "?"), ", ".join(_bars_of(tt, t)) or "no bar",
                                                       x.get("observes", "no observation written")))
        out.append("  - command: `%s`" % (x.get("command") or "NONE WRITTEN: the table owes one; record the row "
                                                              "UNMEASURED and say so"))
        f = x.get("file")
        if f:
            out.append("  - entry `%s` in `%s`%s" % (x.get("entry") or "?", f, "" if os.path.exists(
                os.path.join(root, f)) else " (NOT ON DISK in this tree)"))
        if x.get("why_full_list"):
            out.append("  - full list, because: %s" % x["why_full_list"])
        if x.get("cheaper_why"):
            out.append("  - no cheaper test decides it, because: %s" % x["cheaper_why"])
        if LK.kind(x) != "A":
            xy = LK.x_of_y(x)
            out.append("  - kind %s: budget %s run(s)%s; evidence: %s%s" % (
                LK.kind(x), LK.budget(x) or "NONE", "; passes on %d of %d" % xy if xy else "",
                x.get("tag_evidence") or "NONE", "".join("; NOT USABLE: %s" % w for w in LK.tag_flaws(x))))
    return out


def ingame_to_run(root, mod, n, tt, list_why=None, reasons=None):
    """-> (to_run, counted): the stage-6 checks visit n runs, and those it does not because an earlier visit's last row
    is a PASS that the change since its commit does not touch (rerun_relation.py; owner, 2026-11-21: only the checks a
    change touches run again). A check with no earlier row, a last row that is not a PASS (a spoiled or INCONCLUSIVE
    scene, live_kinds.py), a touched check and one whose relation cannot be read all run. list_why, when given, receives
    the reasons a list change owes rows. reasons, when given, receives {check: why it runs} for each check it runs
    (`./pipe why <Mod>` names them; owner, 2026-12-05). The Stage 6 exit's build match reads the walk build and decides
    for good."""
    checks = ingame_tests(tt or {})
    reasons = {} if reasons is None else reasons
    last, runs = BM.rows_before(root, mod, n)
    if not [t for t in last if t]:
        reasons.update((k, "no earlier row") for k, _ in checks)
        return [k for k, _ in checks], []
    rel = BM.RR.relate(root, mod, dict(checks), {t: r for t, r in last.items() if t}, compare_mod_lists=True)
    list_owed = BM.planned_list_owed(root, mod, checks, last, rel.get("new"))
    if list_why is not None:
        list_why.update(list_owed)
    unrun = {u.get("check") for u in unrun_owed(root, mod, tt, carried=last)}
    cand, eff = {}, {}
    for k, spec in checks:
        r = last.get(k)
        st = (rel["rows"].get(k) or {}).get("state")
        x = LK.reading(spec, runs.get(k)) if r and not CA.overrules_reading(r) else None
        if x is not None:       # the kind and the outcomes say whether the scene passes on its runs
            r = dict(x["use"], verdict="PASS" if x["passes"] else "FAIL")
        eff[k] = (r, st)
        if r and str(r.get("verdict", "")).upper() == "PASS" and r.get("site_checked") is True and st == "untouched" \
                and k not in unrun and k not in list_owed:
            cand[k] = "pass"
    # a check whose scene verdict ledger refuses its pass (scene_verdicts.py; Bridge v2 decision 12) does not keep its
    # PASS into the next visit unless the Conductor asserted it, matching read_ingame_exit so the brief and exit agree
    veto_checks = [(k, spec) for k, spec in checks if k in cand and not CA.overrules_reading(last.get(k))]
    veto = SV.exit_veto(root, mod, veto_checks, {k: "pass" for k, _ in veto_checks},
                        builds={k: ledger_build(eff[k][0]) for k, _ in veto_checks},
                        relation=_ledger_relation(root, mod, dict(checks)))[0] if veto_checks else {}
    run, counted = [], []
    for k, spec in checks:
        if k in cand and k not in veto:
            counted.append(k)
        else:
            run.append(k)
            r, st = eff[k]
            reasons[k] = veto[k][1] if k in veto else _run_reason(r, st, rel["rows"].get(k) or {}, k in unrun, list_owed.get(k))
    return run, counted


def _run_reason(r, st, rr, unrun, list_why):
    """-> why ingame_to_run runs a check, in a few words: its first cause, in the order the gate tests them."""
    if not r:
        return "no earlier row"
    v = str(r.get("verdict", "")).upper() or "no verdict"
    if v != "PASS":
        return "its last row is %s" % v
    if r.get("site_checked") is not True:
        return "its last PASS did not check its site"
    if st == "touched":
        names = sorted({os.path.basename(f) for f in rr.get("files") or []})
        return "the change since %s touches it (%s)" % (str(rr.get("old") or "?")[:10], ", ".join(names) or rr.get("why"))
    if st != "untouched":
        return "its change relation reads %s (%s)" % (st, rr.get("why") or "no reason given")
    if unrun:
        return "a recorded unrun owes it"
    return "the mod list changed (%s)" % (list_why or "no reason given")


def unclassed_lines(root, mod, n, tt):
    """-> the Stage 6 brief's lines for the runs of earlier visits that hold a check of the table under any later PASS: one
    that reads UNRESOLVED with no usable `classed`, or whose words cannot be read (live_kinds.reading). [] when none."""
    out = []
    try:
        runs = BM.rows_before(root, mod, n, strict=True)[1]
    except ValueError as e:
        return ["- could not look: %s" % e]
    for t, spec in ingame_tests(tt or {}):
        for v, r in runs.get(t) or []:
            w, why = LK.outcome(r, spec)
            if w in (LK.UNRESOLVED, LK.REFUSED):
                out.append("- `%s`: %s (%s, build %s, evidence `%s`) reads %s%s. Its row: `%s`." % (
                    t, "a live run before visit %d by item %s" % (v, r.get("item")) if r.get("_early") else
                    "a run of version %s" % r["_version"] if r.get("_version") else "a run of visit %d" % v, r.get("at") or "no time", str(r.get("mod_sha"))[:10],
                    r.get("evidence") or r.get("job") or "none named", w, " (%s)" % why if why else "",
                    rel(mod, EARLY_FILE if r.get("_early") else "%s/visit_%d/rows.jsonl" % (INGAME_DIR, v))))
    return out


def steve_mod_off():
    """-> why SteveDesktop's test lane takes no mod check now, or None: the host work switch (pipeline work only; testq
    pipeline_admit.switch_refusal refuses a mod's checks job; an unreadable switch file reads switched), or testq's
    fill.stop (testq/visit_feed.step stops on it). The queue home is TESTQ_QUEUE, as testq.py reads it. Item
    RIMMANDRAKE_SEND_PIPELINE_TICKETS_TO_STEVEDESKTOP_FIRST_IT_SAT_IDLE."""
    import host_work_switch as HWS
    if HWS.switched("SteveDesktop"):
        return ("the host work switch puts Guardian on pipeline work only, so testq refuses a mod's checks job "
                "(python3 src/RimMandrake/rimflow/host_work_switch.py show)")
    stop = os.path.join(os.environ.get("TESTQ_QUEUE", "/mnt/d/ClaudeWork/rimmandrake/testq"), "fill.stop")
    if os.path.exists(stop):
        return "the visit feed is stopped by %s" % stop
    return None


def ingame_brief_text(root, mod, cap_usd=None, seat="BENCH"):
    """-> (the mechanical half of an in-game acceptance brief, ingame_facts). Never refuses; launch_mod does."""
    f = ingame_facts(root, mod)
    rec = load(root, mod) or {}
    tt, _ = read_json(root, mod, "version/test_table.json")
    tt = tt or {}
    n, ver = f.get("visit", 1), f.get("version", UNM)
    vdir = "design/concepts/%s/%s/visit_%d" % (mod, INGAME_DIR, n)
    when = pac_heading(now_ts())
    # no spend bound in the brief (owner 2026-11-16): the launch's --budget-usd is enforced by spend_watchdog.py
    purpose = "%s in-game acceptance visit %d" % (mod, n)
    every = f.get("checks") or []
    checks = list(f["to_run"]) if f.get("to_run") is not None else list(every)     # ingame_facts read the relation
    counted = list(f.get("counted_earlier") or [])
    full = [k for k in checks if (tt.get("tests") or {}).get(k, {}).get("kind") == "live_full"]
    debts = ingame_debts(root, mod, tt)
    off = steve_mod_off() if f.get("testq") else None     # the feed sends none now (2026-11-25: the brief said it did)
    L = ["# In-game acceptance (Stage 6): %s %s, visit %d" % (mod, ver, n), "",
         "Written by `maturation.py brief %s` at %s: the mechanical half, from the mod's own files (item "
         "RIMMANDRAKE_BUILD_IN_GAME_STAGE_LAUNCHER_PYRELANDS_ARRIVED_FIRST; spec §4 Stage 6)." % (mod, when), "",
         "You are a helper of the Conductor; this brief carries the owner's authority. You are the live driver of one "
         "game for one visit. The owner's words for this stage: \"%s\"" % OWNER_STAGE6, "",
         "- You start no helpers and no subagents, except the fresh judge beside the game (its section "
         "below). Work in your own clone, and run `./sync` first.",
         "- Commit by explicit path. Land with `./publish`; load skill `clone-landing-commits` once, before your first "
         "commit. Load `live-debugging-proof-harness` and `rimbridge` before the first live call, "
         "`rimworld-live-review` before the first screenshot.",
         "- Foreground commands only, each with a timeout of 540 s or less. Never `pkill -f`.",
         "- Write progress to your skeleton (`%s/SUMMARY.md`) at least every 8 minutes, and a note on your item at "
         "least every 20." % vdir, "",
         "## Precondition (check first; stop if it fails)", "",
         "```",
         "python3 -c \"import json;d=json.load(open('design/concepts/%s/%s'));print(d['stage'],d['version'])\""
         % (mod, RECORD), "```", "",
         "It must print `in_game %s`. Otherwise stop, report \"%s visit %d not open on origin/main\", and do not "
         "advance it yourself." % (ver, mod, n), "",
         "## Where it runs", "",
         "The spec (§4 Stage 6, \"Which game runs what\"; his card of 2026-11-14, 18a): either game may give a bar's "
         "scripted verdict; exploring and screenshots run on the game you drive. Guardian's queue runs what a stage-6 entry's "
         "`testq` block names (modcheck chains, or the check's own script: `testq.py submit --checks`), unless the host "
         "work switch puts Guardian on pipeline work only or testq's fill.stop stops the feed "
         "(`src/RimMandrake/Utils/testq/pipeline_admit.py` also refuses a mod on his hold): %s." % (
             "%d of %d of this mod's checks carry one (%s), but Guardian takes none of them now: %s; run them all "
             "here" % (len(f.get("testq") or []), len(checks), ", ".join(f["testq"]), off)
             if f.get("testq") and off else
             "%d of %d of this mod's checks carry one (%s); queue those with `testq.py submit` if Guardian is "
             "free, and run the rest here" % (len(f.get("testq") or []), len(checks), ", ".join(f["testq"]))
             if f.get("testq") else "none of this mod's %d checks carries one, so this visit runs them all on your "
             "game, through its bridge" % len(checks)), "",
         "## The bridge and the game (rules; each one binds)", ""]
    L += bridge_rules(purpose, mod, seat)
    L += ["", "## The checks to run: %d of the %d stage-6 in-game checks of `design/concepts/%s/version/test_table.json`"
          % (len(checks), len(every), mod), "",
          "Only the checks a change touches run again (root CLAUDE.md, After a change, only the checks that the change "
          "touches run again). %s" % (
              "%d check(s) keep their PASS from an earlier visit, because the change since that row's commit touches "
              "nothing they read or exercise (`python3 src/RimMandrake/rimflow/rerun_relation.py --mod %s` names "
              "them and the change). Do not run them. If you change the mod in the sitting, run "
              "`python3 src/RimMandrake/rimflow/rerun_relation.py --mod %s` and run only the checks it names."
              % (len(counted), mod, mod) if counted else
              "This is the first visit, or no earlier row still counts, so every check runs. If you change the mod in "
              "the sitting, run `python3 src/RimMandrake/rimflow/rerun_relation.py --mod %s` and run again only "
              "the checks it names." % mod) + (" %s" % f["to_run_why"] if f.get("to_run_why") else ""), "",
          "The source relation reads the newest rows of this visit too. Keep failed or unrun checks owed separately. "
          "The walk build check is for the exit after the walk save exists; an unreadable walk orders no full pass. "
          "For a shared command, use its existing selectors to run the selected blocks. A shared command does not "
          "owe unrelated one-off checks. A site repair reruns only scenes that used the faulty site.", "",
          "Run each with its exact command. Batch them: one dense prepared map holds many checks at once (the mod's own "
          "proof script builds it). %s" % ("%d need%s the full list (%s); run %s last, in one load." % (
              len(full), "s" if len(full) == 1 else "", ", ".join(full), "it" if len(full) == 1 else "those")
              if full else "None needs the full list."), ""]
    L += _check_lines(tt, checks, root)
    L += ["", "## Owed from the blind challenge%s" % (" (cycle %d, `%s`)" % (debts["cycle"], debts["record"])
                                                      if debts.get("cycle") else ": no cycle on record"), "",
          "Each of these was proved offline at most; none has run in a game. Each is a case inside the check named, "
          "or a row of its own in `rows.jsonl` (`test` = its id) when no check covers it."]
    for e in debts["fixed_problems"]:
        L.append("- Problem `%s` (bars %s), %s, never run live: run %s and show the fixed behaviour in the game (%s)."
                 % (e["id"], ", ".join(e["bars"]), e["status"], ", ".join("`%s`" % c for c in e["checks"]),
                    e["fix"][:200]))  # cut-ok: report display line
    for e in debts["later_stage_problems"]:
        L.append("- Later-stage Problem `%s` (decided at Stage 6, item `%s`%s, bars %s): run %s, show it FAIL on the "
                 "plant and PASS on the build, and close `%s` (%s)."
                 % (e["id"], e.get("item") or "none", ", plant `%s`" % e["plant"] if e.get("plant") else "",
                    ", ".join(e["bars"]), ", ".join("`%s`" % c for c in e["checks"]) or "none named",
                    e.get("item") or "its item", e["fix"][:200]))  # cut-ok: report display line
    for e in debts["scene_polish"]:
        L.append("- Polish `%s` (bars %s): %s; scene %s." % (e["id"], ", ".join(e["bars"]), e["fix"][:200],  # cut-ok: report display line
                                                           ", ".join("`%s`" % c for c in e["checks"]) or "none named"))
    for e in debts["planted_misses"]:
        L.append("- Planted fault `%s` in `%s` (`%s`), missed by every offline test (bars %s): the in-game check %s "
                 "must see it. Say in its row whether it would have." % (
                     e["id"], e.get("file"), e.get("new"), ", ".join(e["bars"]),
                     ", ".join("`%s`" % c for c in e["checks"]) or "(none decides those bars: write the case)"))
    for e in debts["items"]:
        L.append("- Item `%s`: %s" % (e["id"], e["title"]))
    for e in debts["lane1_unsettled"]:
        L.append("- Lane 1 `%s` UNSETTLED (bars %s): %s; checks %s." % (
            e["id"], ", ".join(e["bars"]), e["detail"], ", ".join("`%s`" % c for c in e["checks"]) or "none"))
    if not any(debts[k] for k in ("fixed_problems", "later_stage_problems", "scene_polish", "planted_misses", "items",
                                  "lane1_unsettled")):
        L.append("- nothing read from the cycle's files")
    if debts.get("owed_text"):
        L += ["", "The cycle's SUMMARY.md, \"Owed\", as written:", ""] + ["> " + x for x in debts["owed_text"].split("\n")]
    if debts.get("unsettled_text"):
        L += ["", "Its \"Unsettled\", as written:", ""] + ["> " + x for x in debts["unsettled_text"].split("\n")]
    L += ["", "## Owed from the road back (UNRUN until this visit, `design/concepts/%s/%s`)" % (mod, UNRUN_FILE), "",
          "Each item below closed at an offline stage on its offline test; its in-game check never ran. Run each "
          "command and give it a row in `rows.jsonl`."] + unrun_lines(root, mod)
    held_runs = unclassed_lines(root, mod, n, tt)
    if held_runs:
        L += ["", "## Earlier runs nobody classed: each holds its check under any later PASS", "",
              "The exit of this visit cannot be met while one stands, whatever this visit reads. Class each in the sitting, from "
              "its evidence and from your own runs of that check: add to that row `classed`: `{\"outcome\": one of the other six, "
              "\"why\": six words at least, \"by\": your unit}` (a run whose words cannot be read: repair its words). When the evidence "
              "cannot tell what happened, leave the row, and write a note on your item that starts `CLASS OWED:` with the "
              "evidence for and against each cause: the Conductor classes it."] + held_runs
    raids = paused_lines(root, mod, n, tt)
    if raids:
        L += ["", "## Raid scenes: paused", "", "No run stages a raid (standing_rulings.md §The cheapest test that decides the "
              "bar). The bridge client refuses the calls."] + raids
    try:
        big = SZ.brief_lines(root, mod, tt)
    except Exception as e:  # noqa: BLE001 - a size that could not be read never stops a brief; the line says so
        big = ["- could not look at the scenes' size: %s: %s" % (type(e).__name__, e)]
    if big:
        L += ["", "## Oversized scenes: shrink one before you run it again", "", "Each of these owes its evidence that no "
              "cheaper test decides its bar (standing_rulings.md §The cheapest test that decides the bar; "
              "`src/RimMandrake/rimflow/scene_size.py`). A row that stands is not run again for this."] + big
    L += ["", "## Beyond the checks", "",
          "Explore past the bars on the same maps: plentiful screenshots (`src/RimMandrake/Utils/system_screenshot.py` "
          "for the desktop, the bridge's capture for the map), looked at, not only taken. Every strange thing no bar "
          "covers is a row of `strange.jsonl`: explained (what it is and why it is fine) or filed (a rimflow item, its "
          "id in the row). A mod fault among them with a known fix is fixed in the sitting first (the three duties "
          "below), and its row is explained with the fix's commit. Screenshots go in `%s/screenshots/` only if under 1 MB each; else name their paths." % vdir,
          "", "## A live test declares its kind", "", LIVE_KINDS_RULE,
          "", "## A FAIL is diagnosed and classed in the sitting", "",
          "A FAIL or UNMEASURED is not a verdict to carry home bare: diagnose it by experiment while the game is up "
          "(change one thing, watch the row), and class it.", "", FIX_IN_SITTING_RULE, "", WRONG_CHECK_RULE,
          FREE_GAME_RULE, SHARE_SKIP_RULE, "", "## The fresh judge beside the game", "", read_fresh_judge(), "",
          "What each class does here (`read_ingame_exit` reads these row fields):",
          "- **Mod wrong, and you can fix it** (`class: \"MOD\"` on the failed row): fix it in the sitting, after the "
          "pass, in one batch with the other fixes. Write the before/after test first and see it red on the parent, fix the mod, see it green, commit, redeploy, and re-run "
          "the checks that the fix touches on the fixed build (`python3 src/RimMandrake/rimflow/rerun_relation.py --mod %s` names them; every other row still "
          "counts). Write the re-run row of this check with `mod_fix`: `{\"commit\": <sha>, \"unit\": "
          "<your unit>, \"red\": {\"cmd\": ..., \"rc\": <non-zero>, \"on\": <parent>}, \"green\": {\"cmd\": ..., "
          "\"rc\": 0, \"on\": <sha>}}`. Then one fresh reader, a run that did not make the fix, reads only that fix, "
          "once, and writes `%s/%s` (`{\"fix\": <sha>, \"reader\": <its unit>, \"verdict\": \"sound\"|\"unsound\", "
          "\"why\"}`); the steward run that reads this visit is that reader. Never write that file yourself." % (
              mod, vdir, FIX_REVIEWS),
          "- **Mod wrong, and you cannot fix it in the sitting**: the row stays FAIL; say why on the row (`unfixed`: no "
          "tools; the cause still unknown after a sincere attempt, with each thing that you tried; another run holds "
          "the files; one of his acts; a north-star bar). A known fix is never a reason. It goes "
          "down its road back (spec Stage 6: the lowest stage that can show it, an offline test that fails on the old "
          "code first), and a new visit reruns it on the fixed build.",
          "- **Check or scene wrong, and a bar needs it** (`class: \"HARNESS\"` or `\"SITE\"` on the failed row): repair "
          "the check or the scene, commit the repair, keep the deployed build (the rows keep its `mod_sha`), plant the "
          "fault and run the repaired check on it, then run it on the real build. Write the re-run row with `repair`: "
          "`{\"class\": \"HARNESS\"|\"SITE\", \"commit\": <sha>, \"planted\": {\"plant\": <what you planted>, "
          "\"command\": ..., \"verdict\": \"FAIL\", \"evidence\": <path>}}`; that row's own PASS is the real-build "
          "reading. The earlier HARNESS or SITE row spends nothing. No item. When no plant exists, or you cannot repair "
          "it, the row says `unrepaired` (why) and `owner` (your item, or the item you file with the evidence): the "
          "check is not counted and its bar reads undecided.",
          "- **Check or scene wrong, and no bar needs it** (another check decides each of its bars): remove it from the "
          "test table (`design/concepts/%s/version/test_table.json`: the entry, and its id in each bar's `decides`), "
          "delete its code when nothing else names it, and write one line on `%s/polish.md` as the record. No item. The "
          "exit reads a needless check left in the table as not met." % (mod, vdir),
          "- **Bar that only his walk (Stage 8) decides** (`class: \"HIS_WALK\"`, `decided_at: \"8\"`, `item: <open "
          "rimflow item>`): a check whose every bar proves at Stage 8 (`proves_at: \"8\"`) never holds Stage 6 back. "
          "Write `class: \"HIS_WALK\"`, `decided_at: \"8\"`, `item: <open item>` on its row and `<check>: his_walk` "
          "(or `unmeasured`) in `ingame_rows` (with optional `his_walk_owed: N` in Exit); `read_ingame_exit` reads it "
          "met and hands the bar and item to his walk brief. A check deciding any Stage-6 or offline bar, or carrying "
          "no named open item, still reads not met.",
          "- A FAIL or UNMEASURED row with no class never passes: the exit reads it not met. A spoiled run needs no class and no "
          "later PASS: with no valid run beside it, its line reads `spoiled` and the scene runs again.",
          "- **File your own failures before you end**, while you hold them: each line that still goes back (a mod "
          "fault you could not fix, a needed check not counted) is one named rimflow item, `--caused-by` your item, with "
          "its acceptance test (red now, green on a fix) and what you found; write its id on the row as `filed`. The "
          "road back starts from your items; no router run rebuilds them.", "",
          "Run the remaining checks all the same.", "",
          "## The record (skeleton first: create it before the first live call)", "",
          "`%s/`:" % vdir,
          "- `rows.jsonl`: one row per run: `{\"test\": id, \"verdict\": \"PASS\"|\"FAIL\"|\"UNMEASURED\", "
          "\"outcome\": one of the seven, \"spoiled_by\": ..., \"forbidden\": [...], "
          "\"site_checked\": true, \"game\": \"archmagi\"|\"stevedesktop\", \"mod_sha\": <sha of the deployed source>, "
          "\"command\": ..., \"evidence\": <path>, \"held\": [what the site switched off or locked for this run, e.g. "
          "\"fire\", \"weather\"; [] when the whole mod ran]}`, merged with the one JSON line `python3 "
          "src/RimMandrake/rimflow/build_match.py identity --mod %s --tier <the tier you loaded>` prints, run on the game machine after the deploy and the list "
          "swap: `mod_hash` (the deployed folder), `game_build`, `active_mods` (ModsConfig.xml, parsed, in order), "
          "`tier`, `unit`. The BUILD MATCH (owner, 2026-11-17, narrowed 2026-11-21) counts a row when its "
          "game build equals the build he walks (on the game that holds the labelled savegame below), its list is the "
          "list modset_builder.py builds for its tier, and its mod hash equals the walk's or the change since its `mod_sha` touches nothing its check reads or "
          "exercises. A row without the fields, or one the change touches, runs again; no other row does. Redeploying "
          "changes the hash: identity again after every deploy. Write each row with `python3 "
          "src/RimMandrake/rimflow/maturation.py visit-row %s --visit %d --row <a file holding the row's JSON> --identity "
          "\"<that line>\"`, never by hand or with a script of your own: it stamps the row with the time it was written "
          "(`at`), so a stalled visit can be told from a working one." % (mod, mod, n),
          "- `strange.jsonl`: as above; an empty file when nothing strange was seen.",
          "- the labelled savegame for his walk (dense, labelled scenes; spec rule 5), its path in the block. Stage it on the "
          "mod's small list, never the full list (`python3 src/RimMandrake/Utils/small_list.py show %s` prints the tier and "
          "its mods); the game whose Saves folder holds it is the game he walks on, ArchBig or ArchSmall. "
          "A station that shows an aftermath (a blast, a collapse, a flood) has a START twin beside it: the same scene as it stood "
          "before the event, with what would set it off removed before any tick (owner, 2026-11-23: \"replicate their frozen initial "
          "states beside them so I can see before / after\"). Give both a sign book (`reviewmap.sign_book`) with one key and one "
          "name, and the tag AFTER or START as the last word of the name. `python3 src/RimMandrake/Utils/walk_twins.py check "
          "<save>` refuses an aftermath station without its twin, and so does this exit. A station he acts on himself needs none. Label each "
          "station or matrix cell whose inputs changed since his last look (owner card 2026-11-12, rule 2f: \"His look, as a "
          "labelled cell in the next save\"): give `look_changed_labels.label_cells(\"%s\", CELLS)` each cell's key, name and the "
          "files it is made from, put `sign_name(name, label)` on its sign, the `notes` (cells removed since his last look) on "
          "a notes sign, and call `record(\"%s\", <save>, CELLS)` once the save is written (`src/RimMandrake/Utils/look_changed_labels.py`)." % (mod, mod, mod),
          "- `SUMMARY.md`: what ran, what failed and what you did about it, the owed cases one by one, then this block "
          "(the program reads it):", "",
          "```", "## Exit", "```", "ingame_rows: {%s}" % ", ".join("%s: pass|fail|unmeasured|his_walk" % k for k in checks[:3])
          + (" ... every one of the %d" % len(checks) if len(checks) > 3 else ""),
          "strange_open: <count neither explained nor filed>", "savegame: <its full path>", "exit_met: true|false",
          "```", "```", "",
          "`python3 src/RimMandrake/rimflow/maturation.py next %s` reads it and checks it against the files: met needs "
          "every counted check pass in the block AND PASS in its last row with the site checked, the game and mod_sha "
          "named (a needed check not counted, said unrepaired or repaired and not shown both ways, reads unmeasured "
          "in the block and leaves its bar undecided; a mod fix made in the sitting needs its fresh reader's review), "
          "every row on the walk build (`build_match.py check --mod %s` reads that part alone), every strange thing "
          "explained or filed, and the savegame on disk. That reading is evidence for the steward, "
          "not a move: the Conductor reads your SUMMARY.md and advances with `--to pre_human --steward-confirms "
          "\"...\"`, or sends a line item down its road back. Never run `maturation.py advance`." % (mod, mod), "",
          SELF_CHECK_RULE % mod, "",
          "## Report (10 lines or fewer, plain words)", "",
          "Tag every number [measured] or [guess ~N%%]: checks PASS of %d, FAIL, UNMEASURED; each owed case's outcome; "
          "each failed line's class; each mod-wrong FAIL's filed item; each repaired check's commit and its planted and "
          "real readings; each mod fix made in the sitting and its before/after test; each check removed; each item you "
          "filed; strange things seen, explained, filed; the savegame path; the mod list "
          "and game; whether the exit is met; bridge released." % len(checks)]
    steward = (read_text(root, mod, STEWARD_FILE) or "").strip()
    L += early_look_lines(root, mod, ver, n)
    ivs, undated = MN.parse_interventions(read_text(root, mod, "journal.md") or "", "journal")
    first = _ts(f.get("opened"))
    lines = [iv for iv in ivs if iv["at"] is not None and (iv["stage"] == "6" or (first and iv["at"] >= first))]
    L += ["", "## Steward's decisions", "",
          "The Conductor's decisions as steward carry the owner's authority; record each one you act on with "
          "`--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`.", ""]
    if lines:
        L += ["- %s (stage %s, kind %s): %s" % (pac_heading(iv["at"]), iv["stage"], iv["kind"], iv["what"])
              for iv in lines]
    if steward:
        L += ["", "From `design/concepts/%s/%s`:" % (mod, STEWARD_FILE), "", steward]
    if not lines and not steward:
        L.append(INGAME_DEFAULT)
    L += ["", "## Defects in the pipeline itself", "", SELF_FIX_RULE]
    return "\n".join(L) + "\n", f


# ---- the command line ------------------------------------------------------------------------------------------------

def versioned(root):
    croot = os.path.join(root, "design", "concepts")
    return sorted(f for f in os.listdir(croot) if not f.startswith("_")
                  and os.path.exists(os.path.join(croot, f, "version", "VERSION.json"))) if os.path.isdir(croot) else []


def print_refusal(res):
    print("REFUSED: %s to %s" % (label(res["from"]), label(res["to"]) if res["to"] in WORDS else res["to"]))
    for r in res["verdict"]["refusals"]:
        print("- %s: %s" % (r["clause"], r["observed"]))
        print("  would pass: %s" % r["would_pass"])
        print("  smallest fix (%s, %s): %s" % (r["smallest_fix"]["cost"], "attainable" if
                                              r["smallest_fix"]["attainable"] == "yes" else "not attainable",
                                              r["smallest_fix"]["what"]))


def build_parser():
    """The parser of main(), apart so that brief_commands.py fills a run's command lines from it."""
    ap = argparse.ArgumentParser(description="The Maturation Pipeline's spine: stage record, next step, advance.")
    ap.add_argument("--root", default=REPO)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("seed")
    s.add_argument("mods", nargs="*")
    s.add_argument("--no-live", action="store_true")
    for c in ("show", "next"):
        p = sub.add_parser(c)
        p.add_argument("mod")
        p.add_argument("--json", action="store_true")
        if c == "next":     # tuning tripwire T1; inside a detached run both default to the run's own diff and item
            p.add_argument("--diff-file", help="a unified diff to read for the tuning tripwire")
            p.add_argument("--item", help="the item whose number-only diffs are counted")
    op = sub.add_parser("owner-pass", help="record his pass of the current version from any stage")
    op.add_argument("mod")
    op.add_argument("--by", default="BENCH")
    authority = op.add_mutually_exclusive_group(required=True)
    authority.add_argument("--owner-said", help="his pass in his own words")
    authority.add_argument("--owner-event", help="OWNER:<tsn> on the OWNER ledger")
    wb = sub.add_parser("walk-brief", help="render the walk brief from the recorded evidence")
    wb.add_argument("mod")
    wb.add_argument("--spec", help="a recorded walk configuration for this sitting")
    wb.add_argument("--save", help="the save name recorded by staging this sitting")
    wb.add_argument("--out", help="write this file instead of standard output")
    tp = sub.add_parser("tag-pass", help="tag a passed version again: mod/<Mod>/v<version> on the commit that "
                                         "records its pass, pushed (the retry of a PASSED BUT NOT TAGGED)")
    tp.add_argument("mod")
    tp.add_argument("--version", help="default: the stage record's version")
    a = sub.add_parser("advance")
    a.add_argument("mod")
    a.add_argument("--to", required=True, choices=WORDS)
    a.add_argument("--by", required=True)
    a.add_argument("--why", required=True)
    a.add_argument("--steward-confirms")
    a.add_argument("--conductor-decision")
    a.add_argument("--owner-said")
    a.add_argument("--per-ruling", help="CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM: the Conductor's instruction, carried as his words; --why holds its text")
    a.add_argument("--waits-on")
    a.add_argument("--game-only", help="ID[,ID...]: back to in_game from an offline stage; every named road-back item "
                                       "is open and needs the live game")
    a.add_argument("--json", action="store_true")
    w = sub.add_parser("walk-result", help="record findings from his walk")
    w.add_argument("mod")
    w.add_argument("--to", choices=("offline_build", "blind_challenge", "in_game"),
                   help="legacy route marker recorded with the finding")
    w.add_argument("--by", required=True)
    w.add_argument("--why", required=True)
    w.add_argument("--owner-said", help="OWNER:<tsn>, his event ending the walk")
    w.add_argument("--conductor-decision")
    w.add_argument("--per-ruling", help="CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM: the Conductor's instruction, carried as his words; --why holds its text")
    w.add_argument("--item", help="the route item that records the walk (the tick's road back is caused by it)")
    for k in ("fix", "pick", "scene", "next"):
        w.add_argument("--" + k, default="", help="ID[,ID...]")
    w.add_argument("--group", action="append", default=[], help="A+B[+C]: one fixer run for these fix/scene items")
    w.add_argument("--pass", dest="passes", action="append", default=[], help="a pass he stated (repeatable)")
    w.add_argument("--walked", help="when and where he walked")
    jw = sub.add_parser("joint-walk", help="record one walk of several mods: each mod's verdict by itself "
                                           "(design/specs/2026-11-28-joint-walk/boundary.md)")
    jw.add_argument("file", help="{save, walked, by, why, mods: {<Mod>: {verdict: passed|not_passed|pending, owner, "
                                 "conductor, to, item, fix, pick, scene, next_version, groups, passes}}}")
    lr = sub.add_parser("live-row", help="record one live run of an in-game check that a builder or fixer made outside a "
                        "visit (version/in_game/early_rows.jsonl): Stage 6 reads it as a row of its next visit")
    lr.add_argument("mod")
    lr.add_argument("--item", required=True, help="the item this run works")
    lr.add_argument("--row", required=True, help="the row a Stage 6 driver writes in rows.jsonl: its JSON, or a file "
                    "that holds it")
    lr.add_argument("--identity", default="", help="the JSON line `build_match.py identity --mod M --tier T` prints "
                    "after the deploy (merged into the row)")
    lr.add_argument("--by", default="BENCH")
    vr = sub.add_parser("visit-row", help="record one run of a Stage 6 driver or share run in its visit's rows.jsonl, "
                        "stamped with the time it was written")
    vr.add_argument("mod")
    vr.add_argument("--visit", type=int, required=True, help="the visit number (version/in_game/visit_<N>)")
    vr.add_argument("--row", required=True, help="the row (the visit brief's row form): its JSON, or a file that holds it")
    vr.add_argument("--identity", default="", help="the JSON line `build_match.py identity --mod M --tier T` prints "
                    "after the deploy (merged into the row)")
    vr.add_argument("--by", default="BENCH")
    ow = sub.add_parser("owner-row", help="record the user's own verdict on a check: a new row after the check's newest, "
                        "with that run's facts, by OWNER, his words and the row it overrules; no live gate holds it")
    ow.add_argument("mod")
    ow.add_argument("--test", required=True, help="the test table's stage-6 check id")
    ow.add_argument("--verdict", required=True, help="PASS or FAIL")
    ow.add_argument("--owner-said", default="", help="the user's words, whole")
    ow.add_argument("--by-card", default="", help="a card of his that holds the verdict, in place of his words")
    ow.add_argument("--visit", type=int, default=None, help="the visit whose row he judged (default: the newest row)")
    ow.add_argument("--dry-run", action="store_true", help="print the row and the file it would join; write nothing")
    u = sub.add_parser("unrun", help="record a road-back item's in-game check UNRUN for Stage 6 (it closed offline and "
                       "no free game could take it)")
    u.add_argument("mod")
    u.add_argument("--item", required=True)
    u.add_argument("--check", required=True, help="the test table's stage-6 check id")
    u.add_argument("--command", required=True, help="its exact live command")
    u.add_argument("--offline", required=True, help="the offline test it closed on")
    u.add_argument("--sha", required=True, help="the sha that test is green at")
    u.add_argument("--by", default="BENCH")
    g = sub.add_parser("gate", help="read-only: exit 0 when the move refuses nothing but its hand steps (a launch check)")
    g.add_argument("mod")
    g.add_argument("--to", required=True, choices=WORDS)
    p = sub.add_parser("lock-bars", help="record the locked version's bar ids (version/locked_bars.json)")
    p.add_argument("mod")
    p.add_argument("--by", required=True)
    p.add_argument("--why", required=True)
    p.add_argument("--add", action="append", default=[], help="a bar his card added (needs --source)")
    p.add_argument("--remove", action="append", default=[], help="a bar his card moved out (needs --source)")
    p.add_argument("--source", help="OWNER:<tsn>, his card that changed the bars")
    p = sub.add_parser("next-version")
    p.add_argument("mod")
    p.add_argument("--by", required=True)
    p.add_argument("--why", required=True)
    p = sub.add_parser("spend")
    p.add_argument("mod")
    p.add_argument("--stage", required=True, choices=WORDS)
    p.add_argument("--tokens", type=int, required=True)
    p.add_argument("--usd", type=float)
    p.add_argument("--wall-s", type=float)
    p.add_argument("--source", required=True)
    p.add_argument("--estimate", action="store_true")
    b = sub.add_parser("brief")
    b.add_argument("mod")
    b.add_argument("--out", help="write the brief here (default: print it)")
    c = sub.add_parser("certificate", help="read-only unless --run: exit 0 when every bar's offline deciders are "
                       "registered, ran on this build and green (PRE_JUDGEMENT_CERTIFICATE)")
    c.add_argument("mod")
    c.add_argument("--to", default="blind_challenge", choices=WORDS)
    c.add_argument("--run", action="store_true", help="rerun the offline deciders first and stamp their build (no tokens)")
    c.add_argument("--resume", action="store_true", help="with --run: the default since 2026-11-21, kept so old "
                   "callers still parse (a decider already green on its current build and command is kept, unrun)")
    c.add_argument("--all", metavar="WHY", help="with --run: a full pass, every offline test, as a named act with its "
                   "reason (owner, 2026-11-21: only the checks a change touches run again; a full pass is never a "
                   "default)")
    c.add_argument("--json", action="store_true")
    c.add_argument("--grandfather", action="store_true", help="write the mod's red_seen grandfather list once (every test "
                   "as it is now owes no red proof until edited); a list already written is never widened")
    rs = sub.add_parser("red-seen", help="prove a deciding test can fail: apply a planted fault, run it, want red, "
                        "reverse it; only a red run is recorded (version/evidence/red_seen.json)")
    rs.add_argument("mod")
    rs.add_argument("test", nargs="?")
    rs.add_argument("--patch", help="the planted fault, a unified diff applied with git apply in the root")
    rs.add_argument("--replay", action="store_true", help="replay each refused red_seen test whose stored patch in "
                    "version/evidence/red_seen.json still applies (git apply --check)")
    rs.add_argument("--to", default="blind_challenge", choices=WORDS)
    rs.add_argument("--json", action="store_true")
    la = sub.add_parser("launch")
    la.add_argument("mod")
    la.add_argument("--budget-usd", type=float, required=True, help="the spend cap; required, no default")
    la.add_argument("--item", required=True, help="the ledger item the run works under (filed on origin/main)")
    la.add_argument("--model", default=None, choices=("fable", "opus", "sonnet"),
                    help="default: the role builder of the control store (./pipe model builder)")
    la.add_argument("--seat", default="BENCH")
    la.add_argument("--game", default=None, help="at in-game acceptance: the one game to drive (ArchBig, ArchSmall, Steve1, "
                    "Steve2); default: the first free game of the Dispatch tick's own placement")
    gr = sub.add_parser("game-repair", help="the Dispatch step's deploy unit's body: read, deploy and read again a mod's "
                        "game copy under the game's driver lock (one JSON line; the Dispatch step reads it)")
    gr.add_argument("mod")
    gr.add_argument("--game", required=True)
    gr.add_argument("--kind", required=True, choices=("visit", "walk"))
    gr.add_argument("--purpose", required=True)
    gr.add_argument("--seat", default="BENCH")
    return ap


def main(argv=None):
    ap = build_parser()
    o = ap.parse_args(argv)
    root = os.path.abspath(o.root)

    if o.cmd == "seed":
        mods = o.mods or versioned(root)
        gathered = None
        if not o.no_live:
            gathered = MN.gather(root, live=True)
        bad = 0
        for mod in mods:
            try:
                rec, made = seed_mod(root, mod, live=not o.no_live, gathered=gathered)
            except ValueError as e:
                print("NOT SEEDED %s" % e)
                bad += 1
                continue
            print("%s %s %s: %s, since %s" % ("SEEDED" if made else "KEPT  ", mod, rec["version"],
                                              label(rec["stage"]), rec["since"]))
        return 1 if bad else 0
    if o.cmd == "show":
        rec = load(root, o.mod)
        if rec is None:
            print("%s: no stage record (maturation.py seed %s)" % (o.mod, o.mod))
            return 1
        if o.json:
            print(dump(rec), end="")
            return 0
        print("%s %s: %s since %s; blind cycles %s; arrivals at the walk brief %s; moves %d"
              % (o.mod, rec["version"], label(rec["stage"]), rec["since"], rec.get("cycles"),
                 rec.get("pre_human_arrivals"), len(rec.get("moves") or [])))
        hw_line = his_word_line(rec)
        if hw_line:
            print("  %s" % hw_line)
        for st, t in spend_by_stage({"spend": version_spend_rows(root, o.mod, rec)}).items():
            # weighted tokens only (the owner, 2026-11-16: "Please speak in terms of weighted tokens not money.")
            # weighted_v2 only in the sum; older units are labelled apart, never added in (RELABEL_SPEND_PRINTERS_STILL_V1)
            other = "".join(", plus %s %s tokens not converted" % (n, u) for u, n in sorted(t["tokens_other"].items()))
            print("  spend %s: %s weighted tokens (%s)%s, %s s wall, %d entries (%d estimates, %d unmeasured fields)"
                  % (" + ".join(label(x) for x in st.split("+")), t["tokens"], t["unit"], other,
                     round(t["wall_s"]) if isinstance(t["wall_s"], (int, float)) else t["wall_s"], t["entries"],
                     t["estimates"], t["unmeasured"]))
        return 0
    if o.cmd == "next":
        nx = next_step(root, o.mod)
        # tuning tripwire T1: a note, never a refusal; the exit code stays next's own
        if o.diff_file:
            try:
                with open(o.diff_file, encoding="utf-8", errors="replace") as fh:
                    dtext, item, dwhy = fh.read(), o.item, None
            except OSError as e:
                dtext, item, dwhy = None, o.item, "%s: %s" % (type(e).__name__, e)
        else:
            dtext, item = run_diff(root, o.mod)
            dwhy = item if dtext is None else None
            item = o.item or (item if dtext is not None else None)
        if dtext is not None:
            tw = tripwire(dtext, item, tripwire_history(item)) if item else None
            nx["tripwire"] = tw if tw else {"note": None, "read": True}
        elif dwhy:
            nx["tripwire"] = {"note": None, "read": False, "why": dwhy}
        nx["build_match_on_his_word"] = his_word_line(load(root, o.mod))
        if o.json:
            print(json.dumps(nx, indent=2, ensure_ascii=False))
            return 0
        print("%s %s: %s since %s; next stage %s" % (o.mod, nx.get("version", UNM), nx.get("stage_label", nx["stage"]),
                                                     nx.get("since", UNM), label(nx.get("to", UNM))))
        if nx.get("passed"):
            print("  exit tests passing: %s" % ", ".join(nx["passed"]))
        if nx.get("build_match_on_his_word"):
            print("  %s" % nx["build_match_on_his_word"])
        for r in nx["refusals"]:
            print("  refused %s: %s" % (r["clause"], r["observed"]))
        b = nx.get("blind")
        if b and b.get("exit"):
            print("  blind cycle %s (visit %s, total %s): exit %s: %s" % (b.get("cycle"), b.get("visit"), b.get("total"),
                                                                       b["exit"]["state"], "; ".join(b["exit"]["why"])
                                                                       or "no record yet"))
        g = nx.get("ingame")
        if g and g.get("exit"):
            print("  in-game visit %s: %d stage-6 checks (%d with a testq block); exit %s: %s" % (
                g.get("visit"), len(g.get("checks") or []), len(g.get("testq") or []), g["exit"]["state"],
                "; ".join(g["exit"]["why"][:4]) or "no record yet"))
            if g.get("to_run") is not None:
                print("  checks to run in visit %s: %d (%s); %d keep their PASS from an earlier visit (the change since "
                      "touches nothing they read or exercise)%s" % (
                          g.get("visit"), len(g["to_run"]), ", ".join(g["to_run"]) or "none",
                          len(g.get("counted_earlier") or []),
                          "; %s" % g["to_run_why"] if g.get("to_run_why") else ""))
        print("  launch: %s" % nx.get("launch", "none"))
        tw = nx.get("tripwire") or {}
        if tw.get("note"):
            print("  tuning tripwire: %s (%s)" % (tw["note"], ", ".join(tw["constants"])))
        elif tw.get("read") is False:
            print("  tuning tripwire: diff UNMEASURED (%s)" % tw.get("why"))
        print("  may run: %s (%s)" % (nx["may_run"]["result"], nx["may_run"]["why"]))
        print("  " + nx["tick"]["line"])
        print(nx["next"])
        return 0
    if o.cmd == "walk-brief":
        text = render_walk_brief(root, o.mod, spec=o.spec, save=o.save)
        if o.out:
            os.makedirs(os.path.dirname(os.path.abspath(o.out)), exist_ok=True)
            with open(o.out, "w", encoding="utf-8") as f:
                f.write(text)
        else:
            print(text, end="")
        return 0
    if o.cmd == "owner-pass" or (o.cmd == "advance" and o.to == "passed" and o.owner_said):
        event = o.owner_event if o.cmd == "owner-pass" else None
        words = o.owner_said
        if o.cmd == "advance" and words.strip().startswith("OWNER:"):
            event, words = words.strip(), None
        result = record_owner_pass(root, o.mod, words=words, event=event, by=o.by,
                                   why=getattr(o, "why", "His pass of this version"))
        if getattr(o, "json", False):
            print(json.dumps(result, indent=2, ensure_ascii=False))
        elif not result["ok"]:
            print("PASS COULD NOT BE RECORDED: %s" % (result.get("why") or result.get("moved_meanwhile")))
        else:
            if result.get("pass_record"):
                print("PASSED %s: %s" % (o.mod, result["pass_record"]))
            print(tag_line(result))
        return 5 if result.get("untagged") else 0 if result["ok"] else 1
    if o.cmd == "tag-pass":
        ver = o.version
        if not ver:
            rec = load(root, o.mod)
            ver = rec.get("version") if rec else None
        if not ver:
            print("REFUSED: %s has no stage record and no --version" % o.mod)
            return 1
        tr = tag_pass(root, o.mod, ver)
        print(tag_line(tr).replace("PASSED BUT NOT TAGGED", "NOT TAGGED"))
        return 5 if tr.get("untagged") else 0
    if o.cmd == "advance":
        if load(root, o.mod) is None:
            print("REFUSED: %s has no stage record; run maturation.py seed %s first" % (o.mod, o.mod))
            return 1
        if o.per_ruling == CONDUCTOR_ACTS:      # owner 2026-11-19: the Conductor window's act, never a helper's
            import conductor_acts as CA
            ok, txt = CA.check("advance %s" % o.mod, o.why)
            if not ok:
                print("REFUSED: %s" % txt)
                return 1
        res = advance(root, o.mod, o.to, by=o.by, why=o.why, steward=o.steward_confirms,
                      conductor=o.conductor_decision, owner=o.owner_said or (("per-ruling %s: %s" % (o.per_ruling, o.why)) if o.per_ruling else None), waits_on=o.waits_on,
                      game_only=[x.strip() for x in (o.game_only or "").split(",") if x.strip()] or None)
        if res.get("malformed"):
            print("MALFORMED REFUSAL (a bug in maturation.py): %s" % "; ".join(res["malformed"]))
            return 3
        said = submit_line(res)
        if o.json:
            v = dict(res["verdict"])
            v["given"] = {"criteria": v["given"]["criteria"], "inputs": sorted(v["given"]["inputs"])}
            print(json.dumps({"ok": res["ok"], "verdict": v, "submit": res.get("submit"),
                              "submit_error": res.get("submit_error"), "tag": res.get("tag"),
                              "untagged": res.get("untagged"), "tag_taken": res.get("tag_taken")},
                             indent=2, ensure_ascii=False))
        elif res["ok"]:
            print("ADVANCED %s: %s to %s; journal and %s written" % (o.mod, label(res["from"]), label(o.to), RECORD))
            if said:
                print("- refusal contract: %s" % said)
            if tag_line(res):
                print(tag_line(res))
        else:
            print_refusal(res)
            if res.get("tag_taken"):
                print("- the tag %s already exists, so this pass cannot be tagged; nothing was written"
                      % res["tag_taken"])
            if said:
                print("- refusal contract: %s" % said)
        if res["ok"] and res.get("untagged"):
            return 5        # passed, but not tagged: never the plain success code
        # a refusal nobody could count is not a refusal counted zero times: its own exit code, above the plain
        # refusal's 1, so a caller in a loop cannot read "not counted yet" as "counted and under the limit"
        if res.get("submit_error") and not res["ok"]:
            return 4
        return 0 if res["ok"] else 1
    if o.cmd == "walk-result":
        sp = lambda v: [x.strip() for x in (v or "").split(",") if x.strip()]    # noqa: E731
        res = walk_result(root, o.mod, o.to, o.by, o.why, owner=o.owner_said,
                          conductor=o.conductor_decision or (("per-ruling %s: %s" % (o.per_ruling, o.why)) if o.per_ruling else None),
                          item=o.item, fix=sp(o.fix), pick=sp(o.pick), scene=sp(o.scene), next_version=sp(o.next),
                          groups=[[x.strip() for x in g.split("+") if x.strip()] for g in o.group],
                          passes=o.passes, walked=o.walked)
        if res.get("ok"):
            print("WALK RECORDED %s: %s written at %s" % (o.mod, res["path"], label("his_walk")))
            return 0
        print("REFUSED: %s" % res.get("why"))
        return 1
    if o.cmd == "joint-walk":
        try:
            with open(o.file, encoding="utf-8") as fh:
                jd = json.load(fh)
        except (OSError, ValueError) as e:
            print("COULD NOT LOOK: %s: %s" % (o.file, e))
            return 2
        res = joint_walk(root, jd.get("save"), jd.get("mods") or {}, jd.get("by") or "BENCH", jd.get("why") or "joint walk",
                         walked=jd.get("walked"))
        for m, r in res.items():
            print("%s %s: %s" % ("RECORDED" if r.get("ok") else "REFUSED", m, "pending, stays at his_walk"
                                 if r.get("pending") else r.get("path") or r.get("pass_record") or r.get("why") or "moved"))
            if tag_line(r):
                print(tag_line(r))
        if any(r.get("untagged") for r in res.values()):
            return 5
        return 0 if res and all(r.get("ok") for r in res.values()) else 1
    if o.cmd in ("live-row", "visit-row"):
        try:
            txt = o.row
            if os.path.isfile(txt):
                with open(txt, encoding="utf-8") as fh:
                    txt = fh.read()
            row = json.loads(txt)
            if not isinstance(row, dict):
                raise ValueError("--row is JSON but not one object")
            if o.identity.strip():
                row.update(json.loads(o.identity))
            if o.cmd == "visit-row":
                r = record_visit_row(root, o.mod, o.visit, row, by=o.by)
            else:
                # the live card waits for the build, the offline cards and a landed live plan (owner, 2026-12-03;
                # design/specs/2026-12-03-live-plan-before-live-card/boundary.md). Authorized failed rehearsals
                # must remain recordable while their range is incomplete; only PASS claims saved-range acceptance.
                import report_cards as RCG
                # A row records a run that already happened: the standing-save reason (a live scene read would build a
                # fresh map) belongs where a scene read starts (range_live.py), so it never refuses the row.
                g = (LIVE_GATE or RCG.live_gate)(root, o.mod, check=row.get("test"), **({} if LIVE_GATE else {
                    "records_run": True}))
                if g["state"] == RCG.GATE_OPEN and str(row.get("verdict") or "").upper() == "PASS" and LIVE_GATE is None:
                    g = RCG.acceptance_gate(root, o.mod, check=row.get("test"), records_run=True)
                if g["state"] != RCG.GATE_OPEN:
                    print("REFUSED: the live card of %s is %s: %s\npath to pass: %s" % (
                        o.mod, "not open" if g["state"] == RCG.GATE_REFUSED else "unreadable (COULD NOT LOOK)",
                        "; ".join(g["why"]), g["path"]))
                    return 2
                r = record_early_row(root, o.mod, o.item, row, by=o.by)
        except ValueError as e:     # json.JSONDecodeError is one
            print("REFUSED: %s" % e)
            return 2
        if o.cmd == "visit-row":
            print("VISIT ROW %s %s: %s on %s at %s; visit %d, %s/visit_%d/rows.jsonl" % (
                o.mod, r["test"], r["verdict"], r.get("game"), r["at"], o.visit, INGAME_DIR, o.visit))
            return 0
        print("LIVE ROW %s %s: %s (%s) on %s at %s; a row of visit %d in %s" % (
            o.mod, r["test"], r["verdict"], r["outcome"], r["game"], r["mod_sha"], r["before_visit"], EARLY_FILE))
        return 0
    if o.cmd == "owner-row":
        try:
            r, rel_ = record_owner_row(root, o.mod, o.test, o.verdict, o.owner_said, o.by_card, o.visit, o.dry_run)
        except ValueError as e:
            print("REFUSED: %s" % e)
            return 2
        if o.dry_run:
            print("DRY RUN: this row would join %s (nothing written)\n%s" % (rel_, json.dumps(r, ensure_ascii=False, sort_keys=True)))
            return 0
        print("OWNER ROW %s %s: %s by the user's ruling, over the run of %s; joins %s; the run's own row stays above it" % (
            o.mod, o.test, r["verdict"], r["overrules"], rel_))
        return 0
    if o.cmd == "unrun":
        try:
            r = record_unrun(root, o.mod, o.item, o.check, o.command, o.offline, o.sha, by=o.by)
        except ValueError as e:
            print("REFUSED: %s" % e)
            return 2
        print("UNRUN %s %s: %s (closed offline on %s at %s); listed in %s; the games: %s" % (
            o.mod, r["check"], r["command"], r["offline"], r["sha"], UNRUN_FILE, " | ".join(r["games"])))
        return 0
    if o.cmd == "gate":     # GATE_FIRST (RIMMANDRAKE_RUN_LAUNCH_CHECKS_FIVE_STEWARDS_HIT_GATES): writes nothing
        if load(root, o.mod) is None:
            print("REFUSED: %s has no stage record; run maturation.py seed %s first" % (o.mod, o.mod))
            return 1
        res = evaluate(root, o.mod, o.to)
        prog = [r for r in res["verdict"]["refusals"] if r["clause"] not in res["hand_steps"]]
        if not prog:
            print("GATE OPEN %s: %s to %s%s" % (o.mod, label(res["from"]), label(o.to), "; the steward supplies: %s"
                                               % ", ".join(res["hand_steps"]) if res["hand_steps"] else ""))
            return 0
        print_refusal(dict(res, verdict=dict(res["verdict"], refusals=prog)))
        return 1
    if o.cmd == "red-seen":
        if o.replay:
            rp = JC.replay_red_seen(root, o.mod, tests=[o.test] if o.test else None)
            cv = certificate(root, o.mod, o.to)
            if o.json:
                print(json.dumps(dict(rp, certificate=cv), indent=2, ensure_ascii=False))
            else:
                print("RED SEEN REPLAY %s: replayed %d (%s); failed %d; skipped %d%s" % (
                    o.mod, len(rp["replayed"]), ", ".join(rp["replayed"]) or "none", len(rp["failed"]),
                    len(rp["skipped"]), "; %s" % rp["error"] if rp.get("error") else ""))
            return 2 if rp.get("error") else 1 if rp.get("failed") else 0
        if not o.test or not o.patch:
            ap.error("red-seen requires TEST and --patch FILE (or --replay)")
        r = JC.red_seen(root, o.mod, o.test, patch=o.patch)
        if r.get("plant") and r["plant"] not in r["why"]:
            print(r["plant"])   # a leftover plant of a red-seen that did not end, reversed first
        print(("RED SEEN %s %s: %s" % (o.mod, o.test, r["why"])) if r["ok"] else "NOT RECORDED %s %s: %s" % (
            o.mod, o.test, r["why"]))
        return 0 if r["ok"] else 2 if str(r["why"]).startswith("did not run") else 1
    if o.cmd == "certificate":
        ran = None
        g = JC.grandfather(root, o.mod) if o.grandfather else None
        if g is not None and not o.json:
            print("GRANDFATHER %s: %s" % (o.mod, g["why"]))
        # a leftover plant of a red-seen that did not end is reversed before any test runs on the tree; a stop
        # (not restored, could not look, running) runs nothing, and the certificate below refuses on it
        pl = JC.PR.check(root)
        if pl["line"]:
            print(pl["line"], file=sys.stderr if o.json else sys.stdout)
        if o.run and pl["state"] not in JC.PR.STOPS:
            t0 = time.time()
            # only the tests whose reads or file changed (or that are red or unstamped) run; --all is a named full pass
            ran = JC.run_offline(root, o.mod, resume=not o.all)
            if o.all:
                ran["full_pass_why"] = o.all
                print("FULL PASS (named act): %s" % o.all)
            ran["wall_s"] = round(time.time() - t0, 1)
        cv = certificate(root, o.mod, o.to)
        if o.json:
            if ran is not None:
                rows, none, unread = JC.margin_rows(JC.read_table(root, o.mod)[0] or {})
                ran["margins"] = {"thinnest_first": rows, "not_printed": none, "unmeasured": unread}
            print(json.dumps(dict(cv, run=ran, **({"grandfather": g} if g is not None else {})), indent=2,
                             ensure_ascii=False))
        else:
            if ran is not None:
                print("RAN %s: %d offline tests in %.1f s%s%s" % (o.mod, ran["ran"], ran["wall_s"], (
                    "; kept %d already green on this build" % ran["skipped"]) if ran.get("skipped") else "", (
                    "; failed: %s" % ", ".join(ran["failed"])) if ran["failed"] else "") + (
                    "; not run, command file missing (UNRUN): %s" % ", ".join(ran["unrun"]) if ran.get("unrun") else "") + (
                    "; %s" % ran["error"] if ran.get("error") else ""))
            JC.print_certificate(cv)
            if ran is not None:     # tuning tripwire T2: the thinnest margins first; the verdict above is unchanged
                tt, _ = JC.read_table(root, o.mod)
                rows, none, unread = JC.margin_rows(tt or {})
                print("MARGINS %s (thinnest first; |worst - limit| / |limit|):" % o.mod)
                for r in rows:
                    print("  %s: worst %s against limit %s over %d cases%s" % (
                        r["test"], r["worst"], r["limit"], r["cases"], (" (%s)" % r["name"]) if r.get("name") else ""))
                for t in none:
                    print("  %s: margin not printed" % t)
                for t in unread:
                    print("  %s: margin UNMEASURED (its run did not finish, or was kept from before margins were read)"
                          % t)
                if not (rows or none or unread):
                    print("  no offline test ran")
        if ran and ran.get("error"):
            return 2
        return 0 if cv["ok"] else 1
    if o.cmd == "lock-bars":
        r = lock_bars(root, o.mod, o.by, o.why, o.add, o.remove, o.source)
        print(("LOCKED BARS %s: %d recorded in %s (%s)" % (o.mod, len(r["ids"]), rel(o.mod, LOCKED_BARS), r["why"]))
              if r["ok"] else "REFUSED: %s" % r["why"])
        if r["ok"] and r.get("bars_total"):
            print("VERSION.json bars_total %d -> %d (the ids recorded); land also %s" % (
                r["bars_total"]["was"], r["bars_total"]["now"], rel(o.mod, "version/VERSION.json")))
        lg = r.get("ledger") if r["ok"] else None
        if lg:      # the mod ledger took the record (sync_bars): land its BACKFILL shard and views with the lock
            print("%s: %s; locked %s, deferred %s; land also design/concepts/%s/ledger/BACKFILL.jsonl and its views"
                  % ("LEDGER" if lg["ok"] else "LEDGER NOT LEVEL", lg["why"], lg.get("locked") or "none",
                     lg.get("deferred") or "none", o.mod))
        return (0 if not lg or lg["ok"] else 3) if r["ok"] else 2
    if o.cmd == "next-version":
        r = next_version(root, o.mod, o.by, o.why)
        print(("NEXT VERSION %s: %s -> %s, at %s (old record kept as %s%s)" % (
            o.mod, r["from"], r["to"], label(r["stage"]), r["kept"], "; evidence set aside in %s, land it and the old paths: %s" % (
                r["aside"], ", ".join(r["archived"])) if r["archived"] else "")) if r["ok"] else "REFUSED: %s" % r["why"])
        return 0 if r["ok"] else 2
    if o.cmd == "spend":
        add_spend(root, o.mod, o.stage, o.tokens, o.usd, o.wall_s, o.source, o.estimate)
        print("SPEND %s %s: %d tokens recorded" % (o.mod, label(o.stage), o.tokens))
        return 0
    if o.cmd == "brief":
        text, _ = brief_text(root, o.mod)
        if o.out:
            with open(o.out, "w", encoding="utf-8") as fh:
                fh.write(text)
            print("BRIEF %s written to %s" % (o.mod, o.out))
        else:
            sys.stdout.write(text)
        return 0
    if o.cmd == "game-repair":
        res = game_repair(root, o.mod, o.game, o.kind, o.purpose, seat=o.seat)
        print(json.dumps(res))
        return {"ok": 0, "wait": 75}.get(res["state"], 1)
    if o.cmd == "launch":
        game = None
        if (load(root, o.mod) or {}).get("stage") == "in_game":
            game, why = hand_game(root, o.mod, o.game, o.seat)
            if not game:
                print(why)
                return 2
        rc, text, _ = launch_mod(root, o.mod, o.budget_usd, o.item, model=o.model, seat=o.seat, game=game)
        print(text)
        return rc
    return 2


if __name__ == "__main__":
    sys.exit(main())
