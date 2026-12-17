#!/usr/bin/env python3
"""maturation_now.py: the Maturation Pipeline's status page, regenerated from files with no model call.

The owner, 2026-11-14 ~11:25 AM PST: "I need MATURATION_NOW to be MUCH more beautiful, to the same level as the other
NOW.md. It's too coarse for me to get an intuitive understanding of the pipeline status and mod status."
Item RIMMANDRAKE_BUILD_MATURATION_PAGE_NO_TOKENS_SPENT; spec design/specs/2026-11-13-maturation-pipeline.md (§3 the map,
§6 what is tracked on each mod, §9 the pipeline's own bar 2: "He can see where every mod stands on one page that a
program regenerates without tokens").

Writes D:\\ClaudeWork\\rimmandrake\\conductor\\MATURATION_NOW.md (read in Typora) and MATURATION_NOW.html beside it: the
summary (the needs, the mod picture, the Workshop Pipeline picture, the graph of tickets by hour, every mod on one line).
MATURATION_DETAIL.md and .html hold the lists, the cards and what could not be read (the owner, 2026-11-23: "This is
supposed to be a summary page ... WAY less log noise").

    python3 src/RimMandrake/Utils/maturation_now.py            build and write both pages
    python3 src/RimMandrake/Utils/maturation_now.py --print    the Markdown page to stdout, write nothing
    python3 src/RimMandrake/Utils/maturation_now.py --print-detail    the MATURATION_DETAIL page to stdout, write nothing
    python3 src/RimMandrake/Utils/maturation_now.py --json     the gathered facts to stdout, write nothing
        --root DIR   read design/ from DIR instead of this repo (the selftest's temp copies)
        --no-live    do not read the ledger or the detached-run records (their fields print UNMEASURED)
        --out DIR    write the two pages to DIR

WHAT IT READS, per mod (a mod is a design/concepts/<Folder>/ holding version/VERSION.json; folders starting "_" skip):
  version/VERSION.json   Design Version, its state, bars total and met by the last judge, judge rounds, tokens
  stage.json             the Designer record: its inner step (0 Read .. 5 Lock), status, budget charges, history times
  journal.md             the steward's journal (spec §5): "**Stage now:**" and "**Open questions for him:**" lines in
                         "The mod as it stands", and the dated "### " history
  version/stage_record.json  the stage. "Waits on" and "Next" are mod_next.next_for's answer (no exit tests run here):
                         may it run now (an owner hold, a `pipe off`, a pause, the Dispatch tick's row), and the next act
  version/test_table.json  the bars-to-tests table (pilot row 2): runnable and green counts, the stage each bar proves at
  src/RimMandrake/<Folder>/About/About.xml   the display name (else the folder name split at its capitals)
Pipeline stage: the stage record when there is one; else the journal's "Stage now" line; else a locked VERSION.json places the mod at the door
of Stage 2 (Stage 1's exit is the lock) and a "not started" one holds it at intake; else UNMEASURED. The page says which.
Live reads (off with --no-live): owner_queue.needs_you() for the intake count (its first-touch rows) and for his open
questions, a question counting for a mod when its item id or its first word names the mod; detached_helper's run
records (with systemd's unit state, local) for which mods have a helper on them.
Pre-design concepts: design/pre_design_concepts/ through pre_design_concepts.read_store (the count of concepts that
wait and each plain name; UNMEASURED with its cause when the store cannot be read;
design/specs/2026-11-26-pre-design-concepts/boundary.md).
Held look statements: the Contents table of design/RimMandrake/validation_holding/README.md; a file there whose name ends
in a mod's name is that mod's; a file the table does not count leaves the total UNMEASURED.

Round 2 (the owner, 2026-11-14 ~12:25 PM PST: "Put some yellow arrows where Conductor has intervened along the process so
far. Make sure I can see what's operationally going on, and especially focus on any cycling or multiple restaging ...
I'm moving to the phone now, so communicate with me in phone-friendly ways."):
  - a box per stage on each mod's card: the live run on it (unit, since when), every run of that stage from the
    detached-run records (outcome, wall time, tokens, dollars where the out file still holds them), CYCLED xN when a
    stage ran more than once, the Designer's inner loop counts from stage.json, the last result in a few words;
  - a yellow arrow on every stage where the Conductor stepped in: "CONDUCTOR INTERVENED (stage N, <time>, kind K): ..."
    lines in the journal or in a ledger note (the form is the spec's §5), plus one derived relaunch per extra run;
  - "Needs Mandrake" and "Needs Conductor" at the top. Needs Conductor holds only an act the Conductor can do now and
    has not done; conductor_needs decides it (design/specs/2026-11-22-needs-conductor-list/boundary.md). History,
    spend and void records go on the mod's card; an unreadable intervention line is a page defect;
  - phone images (PIL, local, no network): MATURATION_NOW_phone/00_overview.png and <Mod>.png, 1080 px wide portrait.
    --no-phone skips them. MATURATION_NOW_CLOCK (a unix time) pins the clock, for the selftest's two-run check.

Rules. Anything it cannot read prints UNMEASURED, never a guess or a zero. Two runs on an unchanged tree differ only in
the "**Measured" line: no "minutes ago", only Pacific clock times. Typora: every HTML block is ONE line with no blank line
in it (a blank line ends the block and spills the rest as text), no <details>, and the picture paints its own dark card
so it reads the same in a light or dark theme. Colour is never alone: every chip carries its word. Stdlib only for
the pages (PIL for the phone images), no network, no model. Selftest: selftest_maturation_now.py (the item's seven acceptance points).
"""

import argparse
from contextlib import nullcontext
import datetime as dt
import errno
import glob
import hashlib
import html
import io
import json
import os
import threading
import re
import sys
import time
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rimflow"))
import failure_class as FC  # noqa: E402  which run counts against the mod
from item_identity import item_mod  # noqa: E402  the one rule for the mod an item names
import maturation_read_cache  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import maturation_nonmod as MNM  # noqa: E402  the section for work that is not mod work
import maturation_restricted as MR  # noqa: E402  the "Restricted now" section, first on the page
import maturation_trend as MT  # noqa: E402  the graph of tickets by hour
import pages_index as PX  # noqa: E402  the line that links the other kept pages

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT_DIR = os.environ.get("MATURATION_NOW_OUT", "/mnt/d/ClaudeWork/rimmandrake/conductor")
NATIVE_OUT = r"D:\ClaudeWork\rimmandrake\conductor"
NATIVE_REPO = r"D:\Luke\dev\RimMandrake"     # the read-only mirror of origin/main he opens files in
PAC = ZoneInfo("America/Los_Angeles")
UNM = "UNMEASURED"

# The map (spec §3; stage numbers are his; Stages 4 and 5 are one stage, tests first, his card 2026-11-13).
COLUMNS = ("intake", "1", "2", "3", "4+5", "6", "7", "8", "passed")
# the stage record's words (maturation.STAGES) -> columns; kept here so this reader never imports maturation
RECORD_COL = {"intake": "intake", "designer": "1", "preflight": "2", "offline_build": "3", "blind_challenge": "4+5",
              "in_game": "6", "pre_human": "7", "his_walk": "8", "passed": "passed"}
COL_NUM = {"intake": "IN", "1": "1", "2": "2", "3": "3", "4+5": "4+5", "6": "6", "7": "7", "8": "8", "passed": "✓"}
COL_NAME = {"intake": "Intake", "1": "Designer", "2": "Preflight", "3": "Offline build", "4+5": "Tests first",
            "6": "In-game", "7": "Walk brief", "8": "Walk", "passed": "Passed"}
COL_LONG = {"intake": "ideas waiting", "1": "vision, bars, lock", "2": "spec checked", "3": "code + tests",
            "4+5": "blind judge", "6": "dense maps", "7": "evidence check", "8": "checked first",
            "passed": "the mod rests"}
# Stage 8 is his walk only once the pipeline's own walk look reads READY on the build of now; before that the pipeline
# stages the walk on a free game and a fresh judge looks at every station (RIMMANDRAKE_THE_BOARD_SHOWS_A_WALK_AS_HIS_ONLY_WHEN:
# the owner, 2026-12-13, took three mods at "Stage 8 His walk" with a run mark for three walks waiting for him).
WALK_READY_WORDS, WALK_CHECK_WORDS = "His walk (ready for you)", "Walk check (not yet for you)"
# what a run on a mod at Stage 8 is, from its item or unit: (pattern, mark, plain words)
WALK_RUNS = ((re.compile(r"^rm-walk-look-|LOOK_AT_WALK"), "walk look",
              "the walk check: the pipeline stages the walk on a free game and a fresh judge looks at every station"),
             (re.compile(r"WALK_LOOK_FAULTS"), "walk fix", "a builder fixes what the walk check found"),
             (re.compile(r"(?i)repair"), "repair", "a repair of a fault in the pipeline's own walk check"))
DESIGNER_STEPS = {0: "Read", 1: "Argue the idea", 2: "Argue the edge", 3: "Write", 4: "Exam", 5: "Lock"}  # fallback only

# Palette: the owner's warm dark brown (the maturity dashboard, CODEBASE_NOW).
BG, CARD, EDGE, TEXT, DIM, FAINT = "#171310", "#211b16", "#4a3d2e", "#efe7d9", "#b5a993", "#8f8470"
ALERT, INK = "#ff8a7a", "#14100c"
DONE = "#3f5a2c"
STATUS = {   # key: (fill, text colour, word on the chip, legend line)
    "helper": ("#8aa24a", INK, "run live", "a run is live"),
    "waiting": ("#c98536", INK, "waiting", "waits on an owed act"),
    "rests": ("#7d6f58", TEXT, "rests", "passed, resting"),
    "held": ("hatch", TEXT, "held", "held on purpose"),
    "unknown": ("#6d6252", TEXT, "stage unread", "its stage could not be read"),
}
FONT = "'Segoe UI',Helvetica,Arial,sans-serif"

# Level badges: one badge per passed Design Version (RIMMANDRAKE_SWAP_LEVEL_BADGES_TO_ONE_ICON_PER_VERSION;
# boundary 2026-12-01-mod-level-badges). Change LEVEL_LADDER here and nowhere else; badges, hover text and
# the legend read only this table.
LEVEL_UNREAD = "level: could not look"
LEVEL_RULE = "one badge for each passed version"
LEVEL_LADDER = (
    ("🥚", "unhatched"),          # level 0 (no version has passed yet)
    ("🌱", "seedling"),           # level 1
    ("🔥", "flame"),              # level 2
    ("⭐", "star"),               # level 3
    ("🌙", "moon"),               # level 4
    ("☀️", "sun"),                # level 5
    ("🔮", "orb"),                # level 6
    ("💎", "gem"),                # level 7
    ("👑", "crown"),              # level 8
    ("🐉", "dragon"),             # level 9
    ("🌌", "night sky"),          # level 10
    ("🌌🌌", "two night skies"),  # level 11
    ("🌌🌌🌌", "three night skies"),  # level 12
)
PASS_FILE_RX = re.compile(r"^\d+\.\d+\.\d+\.json$")
_EMOJI_RX_CACHE = (None, None)


def _emoji_rx():
    """Regex matching one or more contiguous badges from LEVEL_LADDER, rebuilt if LEVEL_LADDER changes."""
    global _EMOJI_RX_CACHE
    key = tuple(LEVEL_LADDER)
    if _EMOJI_RX_CACHE[0] != key:
        badges = sorted({e for e, _ in key if e}, key=len, reverse=True)
        pat = "((?:" + "|".join(re.escape(e) for e in badges) + ")+)" if badges else "(?!)"
        _EMOJI_RX_CACHE = (key, re.compile(pat))
    return _EMOJI_RX_CACHE[1]


def level_badge(level):
    """A mod's passed-version count -> its emoji badge, or LEVEL_UNREAD when the level could not be read (never 🥚)."""
    if not isinstance(level, int) or isinstance(level, bool) or level < 0:
        return LEVEL_UNREAD
    if level < len(LEVEL_LADDER):
        return LEVEL_LADDER[level][0]
    return "%s %d" % (LEVEL_LADDER[-1][0], level)


def level_hover(level):
    """Hover text for a mod's level badge (token-blind)."""
    if not isinstance(level, int) or isinstance(level, bool) or level < 0:
        return "Level could not be read from version/passes/. " + LEVEL_RULE
    if level == 0:
        return "Level 0 (%s: no version has passed yet) — %s" % (LEVEL_LADDER[0][1], LEVEL_RULE)
    name = LEVEL_LADDER[min(level, len(LEVEL_LADDER) - 1)][1]
    return "Level %d (%d passed version%s: %s) — %s" % (
        level, level, "" if level == 1 else "s", name, LEVEL_RULE)


def level_legend():
    """Legend line under the overview table: rule + ladder in order, driven solely by LEVEL_LADDER."""
    items = ["%s %s (0: no version has passed yet)" % LEVEL_LADDER[0]] + [
        "%s %s" % pair for pair in LEVEL_LADDER[1:]
    ]
    return "Level badge: %s: %s." % (LEVEL_RULE, ", ".join(items))


def read_level(root, folder):
    """-> (count, None) or (UNM, reason): passed Design Versions in design/concepts/<folder>/version/passes/<ver>.json."""
    c = os.path.join(root, "design", "concepts", folder)
    try:
        c_entries = os.listdir(c)
    except OSError as e:
        return UNM, "concept folder: %s" % e.__class__.__name__
    if "version" not in c_entries:
        return 0, None
    vdir = os.path.join(c, "version")
    try:
        v_entries = os.listdir(vdir)
    except OSError as e:
        return UNM, "version: %s" % e.__class__.__name__
    if "passes" not in v_entries:
        return 0, None
    pdir = os.path.join(vdir, "passes")
    try:
        p_entries = sorted(os.listdir(pdir))
    except OSError as e:
        return UNM, "version/passes: %s" % e.__class__.__name__
    count = 0
    for fname in p_entries:
        if not PASS_FILE_RX.match(fname):
            continue
        data, err = read_json(os.path.join(pdir, fname))
        if err is not None or not isinstance(data, dict):
            return UNM, "version/passes/%s: %s" % (fname, err or "not a JSON object")
        count += 1
    return count, None


# ---- small readers ----------------------------------------------------------------------------------------------

def read_json(path):
    """-> (data, None) or (None, reason)."""
    try:
        return maturation_read_cache.read_json(path), None
    except FileNotFoundError:
        return None, "no file"
    except (OSError, ValueError) as e:
        return None, "unreadable (%s)" % e.__class__.__name__


def known(v):
    return v is not None and v != "" and v != UNM


def num(v):
    """An int read from a file, or UNMEASURED (a string such as "UNMEASURED" or a missing key is never a zero)."""
    return v if isinstance(v, int) and not isinstance(v, bool) else UNM


def spaced(folder):
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", folder)


def display_name(root, folder):
    p = os.path.join(root, "src", "RimMandrake", folder, "About", "About.xml")
    try:
        n = (ET.parse(p).getroot().findtext("name") or "").strip()
    except (OSError, ET.ParseError):
        n = ""
    n = re.sub(r"^RimMandrake:\s*", "", n)
    return n or spaced(folder)


def pac(t):
    """An aware datetime -> '11:21 AM PST, Sat Nov 14'."""
    t = t.astimezone(PAC)
    return "%s %s, %s" % (t.strftime("%I:%M %p").lstrip("0"), t.strftime("%Z"), t.strftime("%a %b ") + str(t.day))


def parse_utc(s):
    try:
        t = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def tokens_word(n):
    if not isinstance(n, int):
        return UNM
    return "%.1f M" % (n / 1e6) if n >= 1e6 else "{:,}".format(n)


# ---- the journal -------------------------------------------------------------------------------------------------

FIELD = {"stage": "Stage now", "questions": "Open questions for him",
         "version": "Design Version"}
HIST = re.compile(r"^###\s+(\d{4}-\d{2}-\d{2})\s+(\d{1,2}):(\d{2})\s*(AM|PM)?\s*(PST|PDT)?\s*[,:]?\s*(.*)$", re.M)


def strip_md(s):
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"\*\*([^*]*)\*\*", r"\1", s)
    return s.strip().rstrip(".").strip()


def parse_journal(text):
    """-> {field: text} for the "**Field:**" lines of "The mod as it stands" (first occurrence each), plus
    "history": [(aware datetime, heading)]."""
    out = {}
    for key, word in FIELD.items():
        m = re.search(r"^\s*-\s*\*\*%s[^*]*:?\*\*:?\s*(.+)$" % re.escape(word), text, re.M)
        if m:
            out[key] = strip_md(m.group(1))
    hist = []
    for m in HIST.finditer(text):
        h, mi = int(m.group(2)), int(m.group(3))
        if m.group(4) == "PM" and h < 12:
            h += 12
        if m.group(4) == "AM" and h == 12:
            h = 0
        try:
            t = dt.datetime.strptime(m.group(1), "%Y-%m-%d").replace(hour=h, minute=mi, tzinfo=PAC)
        except ValueError:
            continue
        hist.append((t, strip_md(m.group(6))))
    out["history"] = hist
    return out


def stage_from_text(s):
    """A "Stage now" line -> (column, at_the_door) or (None, False) when it names no stage."""
    low = s.lower()
    if re.search(r"\bpassed\b|version passed", low) and "not passed" not in low:
        return "passed", False
    m = re.search(r"door of stages?\s*(\d)", low) or re.search(r"\bstages?\s*(\d)\s*(?:\([^)]*\)\s*)?(?:is\s+)?next\b", low)
    door = bool(m)        # "Stage 1 finished ...; Stage 2 next" stands at Stage 2's door
    if not m:      # "Stage 1 finished ...; Stage 2 by a throwaway program" stands at the highest stage it names
        m = max(re.finditer(r"\bstages?\s*(\d)", low), key=lambda x: int(x.group(1)), default=None)
    if m:
        n = int(m.group(1))
        return ("4+5" if n in (4, 5) else str(n)) if 1 <= n <= 8 else None, door
    if "intake" in low:
        return "intake", False
    return None, False


# ---- one mod -----------------------------------------------------------------------------------------------------

def designer_names():
    try:
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
        import designer_stage as DS  # noqa: E402
        return dict(DS.STAGE_NAMES)
    except Exception:       # noqa: BLE001  the page still builds; the fallback is the spec's own table
        return dict(DESIGNER_STEPS)


_READERS = {}


def mod_next_text(root, folder, held_state=None, live=True):
    """-> ("Waits on", "Next", who, act, tick) for one mod: mod_next.next_for without the exit tests (the one home; one
    read of each store per page). A mod held at intake ("not started") waits on that. A reading that fails says
    UNMEASURED. tick: {"decision", "busy"} of the tick's row when the wait is the tick's own words, else None."""
    if not live:        # --no-live: the holds, switches, pause and tick reading are live stores, not read
        why = "UNMEASURED (--no-live: the holds, switches and the Dispatch tick's reading are not read)"
        return (held_state or why), why, None, None, None
    try:
        import mod_next as MN   # noqa: E402
        if "src" not in _READERS:
            _READERS["src"] = MN.readers()
        r = MN.next_for(root, folder, gate=False, src=_READERS["src"])
    except Exception as e:      # noqa: BLE001  the page still builds; the box says why it is blind
        why = "UNMEASURED (mod_next: %s: %s)" % (type(e).__name__, e)
        return (held_state or why), why, None, None, None
    f = wait_fields(r)
    if held_state:
        f.update(waits_on=held_state, who=None, act=None, tick=None)
    return f["waits_on"], f["next"], f["who"], f["act"], f["tick"]


def wait_fields(r):
    """-> {"waits_on", "next", "who", "act", "tick"} of one mod_next.next_for answer. who: "the owner", "the
    Conductor", "a run" or None, from the tick's class or the block, never from the words; act: the smallest act that
    clears the wait, when the tick named one (RIMMANDRAKE_REWORD_CHART_PAUSE_NAMES_WHO_ACTS_NOT_HOLDING_FOR_USER).
    tick: {"decision", "busy", ...} when the wait or launch is the tick's own row (a hold, a switch or a pause of the
    stores has its own words and the tick's decision says nothing of it), else None
    (RIMMANDRAKE_NAME_WHAT_EACH_WAITING_MOD_WAITS_FOR_ON_PAGE; RIMMANDRAKE_RESTORE_FLOWWORKS_AND_IGNITION_CARDS_ON_MATURATION_PAGE)."""
    mr = r["may_run"]
    wait = ("nothing: it may run (%s)" % mr["why"] if mr["result"] == "yes" else "%s: %s" % (mr["result"], mr["why"]))
    t = r.get("tick") or {}
    if t.get("decision") and mr["why"] == t.get("why"):
        tk = {"decision": t["decision"], "busy": list(t.get("busy") or [])}
        for k in ("launch_kind", "unit", "stage"):
            if t.get(k):
                tk[k] = t[k]
    elif t.get("unlisted") and mr["why"] == t.get("why"):
        tk = {"decision": "unlisted", "busy": []}
    else:
        tk = None
    return {"waits_on": wait, "next": r["next"], "who": mr.get("who"), "act": mr.get("act"), "tick": tk}


def stops_text(root, folder, version):
    """-> "N pipeline stops" of the mod's current version, "stops UNMEASURED" with no record, or "stops COULD NOT LOOK"
    (design/specs/2026-12-04-pipeline-stops/boundary.md). Never raises."""
    try:
        import pipeline_stops as PS     # rimflow is on the path (line 80); the record is read under `root`
        return PS.line_text(PS.reading(root, folder, version if known(version) else None), short=True)
    except Exception:  # noqa: BLE001 - the page shows it could not look
        return "stops COULD NOT LOOK"


def read_mod(root, folder, names, live=True, tick=False):
    c = os.path.join(root, "design", "concepts", folder)
    v, verr = read_json(os.path.join(c, "version", "VERSION.json"))
    v = v or {}
    s, serr = read_json(os.path.join(c, "stage.json"))
    tt, tterr = (None, "no file") if tick else read_json(os.path.join(c, "version", "test_table.json"))
    try:
        with open(os.path.join(c, "journal.md"), encoding="utf-8") as f:
            jtext = f.read()
    except OSError:
        jtext = None
    j = parse_journal(jtext) if jtext is not None else {"history": []}
    m = {"name": folder, "unread": []}
    if not tick:
        m["label"] = display_name(root, folder)
        m["level"], lerr = read_level(root, folder)
        m["level_badge"] = level_badge(m["level"])
        if lerr:
            m["unread"].append("level: %s" % lerr)
    m["version"] = str(v["version"]) if known(v.get("version")) else UNM
    m["state"] = str(v["state"]) if known(v.get("state")) else UNM
    m["scope"] = str(v.get("scope") or "")
    m["bars_total"], m["bars_met"] = num(v.get("bars_total")), num(v.get("bars_met"))
    m["judge_rounds"], m["tokens"] = num(v.get("judge_rounds")), num(v.get("tokens_spent"))
    m["locked_on"] = v.get("locked_on") or ""
    m["versionless"] = not os.path.exists(os.path.join(c, "version", "VERSION.json"))
    m["stops"] = None if tick else stops_text(root, folder, m["version"])   # the test of convergence (pipeline_stops.py)
    # the Designer record
    if s is None:
        m["designer_step"], m["designer_status"], m["designer_why"] = UNM, UNM, ""
        m["unread"].append("stage.json: %s" % serr)
        m["estimates"] = UNM
    else:
        st = s.get("stage")
        m["designer_step"] = st if isinstance(st, int) else UNM
        m["designer_step_name"] = names.get(st, UNM) if isinstance(st, int) else UNM
        m["designer_status"] = str(s.get("status")) if known(s.get("status")) else UNM
        why = str(s.get("blocked_on") or "")
        why = re.sub(r"^REFUSAL_NOTHING_COULD_EVER_PASS:\s*", "", why)
        m["designer_why"] = why.split(";")[0].strip()
        ch = ((s.get("budget") or {}).get("charges")) or []
        m["estimates"] = sum(int(x.get("tokens") or 0) for x in ch if x.get("kind") == "unmeasured") if ch else UNM
    # the test table
    m["table"] = None
    if tt is not None:
        bars = tt.get("bars") if isinstance(tt.get("bars"), list) else None
        t = {"version": str(tt.get("version") or UNM), "made": str(tt.get("made") or "")}
        if bars is not None:
            t["bars"] = len(bars)
            for key in ("any_test_runnable_today", "every_decider_runnable_today", "offline_green_today"):
                vals = [b.get(key) for b in bars if isinstance(b, dict)]
                t[key] = sum(1 for x in vals if x is True) if vals and all(isinstance(x, bool) for x in vals) else UNM
            pa = {}
            for b in bars:
                if isinstance(b, dict) and known(b.get("proves_at")):
                    pa[str(b["proves_at"])] = pa.get(str(b["proves_at"]), 0) + 1
            t["proves_at"] = pa
            t["held"] = num(tt.get("held_statements"))
        m["table"] = t
    elif tterr != "no file":
        m["unread"].append("version/test_table.json: %s" % tterr)
    # where it stands on the map
    m["journal"] = jtext is not None
    m["at_door"], m["held"] = False, False
    rec, _ = read_json(os.path.join(c, "version", "stage_record.json"))
    rcol = RECORD_COL.get(str((rec or {}).get("stage"))) if isinstance(rec, dict) else None
    if rcol:
        # RIMMANDRAKE_WRITE_STAGE_MOVES_ATOMICALLY: the stage record is the stage; the journal line is its echo
        m["column"], m["at_door"] = rcol, bool(rec.get("at_door"))
        m["stage_text"] = j.get("stage") or "%s (the stage record)" % rec.get("stage")
        m["stage_from"] = "stage record (version/stage_record.json)"
        if rcol == "passed":    # the age of the rest beside "Resting" (stuck-items study part 4)
            try:
                t = dt.datetime.fromisoformat(str(rec.get("since")).replace("Z", "+00:00"))
                m["rest_since"] = (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).timestamp()
            except ValueError:
                m["rest_since"] = None
    elif j.get("stage"):
        col, door = stage_from_text(j["stage"])
        m["column"], m["at_door"] = col or UNM, door
        m["stage_text"], m["stage_from"] = j["stage"], "journal"
    elif m["versionless"]:
        # no Design Version named: it stands at its Designer step, from stage.json
        m["column"], m["at_door"] = "1", False
        m["stage_text"] = "Designer step %s %s, status %s" % (m["designer_step"], m.get("designer_step_name", UNM), m["designer_status"])
        m["stage_from"] = "Designer record (stage.json); no Design Version named yet"
    elif m["state"].startswith("locked"):
        m["column"], m["at_door"] = "2", True
        m["stage_text"] = "at the door of Stage 2: the version is locked, which is Stage 1's exit"
        m["stage_from"] = "version file (no journal yet)"
    elif m["state"].lower().startswith("not started"):
        m["column"], m["held"] = "intake", True
        m["stage_text"] = "held at intake: " + m["state"]
        m["stage_from"] = "version file (no journal yet)"
    else:
        m["column"], m["stage_text"], m["stage_from"] = UNM, UNM, "nothing on disk names it"
    if m["state"].lower().startswith("not started"):
        m["held"] = True
    if tick:
        m["ivs"], m["iv_bad"] = parse_interventions(jtext, "journal")
        m["_journal"] = j
        return m
    m["owner_lock"] = bool(m["versionless"] and str(m["designer_status"]).lower().startswith("locked"))
    if m["column"] == "8":
        m["walk"] = walk_reading(root, folder)
    m["waits_on"], m["next"], m["who"], m["act"], m["tick"] = mod_next_text(
        root, folder, m["state"] if m["held"] else None, live)
    if m["versionless"] and not re.match(r"(held|off|paused|UNMEASURED)\b", m["waits_on"]):   # a hold outranks the Designer
        m["waits_on"] = ("the owner's lock: the Designer tree is locked, no Design Version is named yet" if m["owner_lock"]
                         else (m["designer_why"] or "the Designer; no Design Version named yet"))
        m["who"], m["act"], m["tick"] = None, None, None     # the tick's who, act and decision were of the wait this replaces
        if not m["owner_lock"] and not re.search(r"(?i)owner|his answer|card", m["waits_on"]):
            m["tick"] = {"decision": "designer_wait", "busy": []}
    if m["column"] == "passed":
        m["rest"] = read_rest(root, folder)
    m["questions"] = j.get("questions") or ""
    m["journal_version"] = j.get("version") or ""
    # last movement: the newest dated thing in the journal or the Designer record
    moves = [(t, "journal: " + h) for t, h in j.get("history", [])]
    for e in (s or {}).get("history") or []:
        t = parse_utc(e.get("at")) if isinstance(e, dict) else None
        if t:
            what = str(e.get("what") or "")
            moves.append((t, "Designer record: step %s %s" % (e.get("stage"), what.replace("_", " "))))
    if moves:
        t, what = max(moves, key=lambda x: x[0])
        m["last_move"], m["last_move_what"] = pac(t), what
    else:
        m["last_move"], m["last_move_what"] = UNM, ""
    m["disagree"] = disagreements(m, v, s, tt, j)
    m["ivs"], m["iv_bad"] = parse_interventions(jtext, "journal")
    m["jquestions"] = journal_questions(jtext)
    if jtext is None:
        m["unread"].append("journal.md: could not be read, so its open questions are not known")
    m["dcycles"] = designer_cycles(s) if s is not None else UNM
    m["_journal"] = j
    m["fast_adds"] = fast_add_lines(root, folder)
    m["tweaks"] = tweak_lines(root, folder)
    m["asserted"] = asserted_lines(root, folder)
    m["early_look_faults"] = early_look_fault_lines(root, folder)
    m["files"] = [os.path.join("design", "concepts", folder, p) for p in
                  ("journal.md", "version/VERSION.json", "stage.json", "version/test_table.md")
                  if os.path.exists(os.path.join(c, p))]
    return m


def walk_reading(root, folder):
    """-> {"ready": bool, "why": str}: whether the newest walk look of the build of now reads READY. The one decider is
    maturation.walk_look_read, which the dispatcher's walk_look_route reads too; a reading that fails is not READY."""
    try:
        import maturation as MAT    # noqa: E402  only for a mod at Stage 8
        wl = MAT.walk_look_read(root, folder)
    except Exception as e:      # noqa: BLE001  could not look is never READY
        return {"ready": False, "why": "the walk check could not be read (%s: %s)" % (type(e).__name__, e)}
    return {"ready": wl.get("ready") is True, "why": "; ".join(str(x) for x in wl.get("why") or [])}


def walk_ready(m):
    return m.get("column") == "8" and (m.get("walk") or {}).get("ready") is True


def walk_run(m):
    """-> (mark, plain words) of what is running on a mod at Stage 8 that is not yet his walk, or None: the walk-look unit
    the tick names in its wait (the tick's own act of now), else a live run (its item or unit)."""
    if m.get("column") != "8" or walk_ready(m):
        return None
    live = [r for r in m["runs"] if r.get("live")] if isinstance(m.get("runs"), list) else []
    keys = ["%s %s" % (r.get("unit") or "", r.get("item") or "") for r in live]
    if re.search(r"\brm-walk-look-", str(m.get("waits_on") or "")):
        keys = ["rm-walk-look-"]
    if not keys:
        return None
    for rx, mark, words in WALK_RUNS:
        if any(rx.search(x) for x in keys[0].split()):
            return mark, words
    words = re.sub(r"^rimmandrake ", "", str(live[0].get("item") or "").lower().replace("_", " ")).split()
    return (words[0] if words else "other"), "a run: %s" % (" ".join(words) or "its item is not recorded")


def tweak_lines(root, folder):
    """Read the mod's published Tweak receipts for this status view."""
    if not os.path.isdir(os.path.join(root, "design", "concepts", folder, "version", "tweaks")):
        return []
    import tweak
    try:
        return tweak.page_lines(root, folder)
    except (OSError, ValueError, tweak.Refused) as e:
        return ["Tweak receipts UNMEASURED (%s)" % e]


def fast_add_lines(root, folder):
    """-> the mod's fast add lines, one per fast add of its current version ("Fast add: <idea>: <state>"; fast_add.py,
    design/specs/2026-11-28-fast-add-lane/boundary.md). A lane that cannot be read is one UNMEASURED line, named."""
    try:
        import fast_add as FA
        return FA.page_lines(root, folder)
    except Exception as e:      # noqa: BLE001  the page names what it could not read and goes on
        return ["Fast add: UNMEASURED (fast_add.py: %s: %s)" % (e.__class__.__name__, e)]


def early_look_fault_lines(root, folder):
    """-> one line per open early-look fault of the mod's current version, with the hours since he named it
    (early_look.page_lines; his card of 2026-12-04: such a fault starts its fix the same day). A record that cannot be
    read is one line, named."""
    try:
        import early_look as EL
        return EL.page_lines(root, folder)
    except Exception as e:      # noqa: BLE001  the page names what it could not read and goes on
        return ["Early-look faults: UNMEASURED (early_look.py: %s: %s)" % (e.__class__.__name__, e)]


def asserted_lines(root, folder):
    """-> one line with how many of the mod's checks the Conductor asserted stand (not run again) and how many lapsed
    (conductor_assert.count_line; the user's ruling of 2026-12-10), or [] when it has none. Unreadable: one line, named."""
    try:
        import conductor_assert as CA
        line = CA.count_line(root, folder)
        return [line] if line else []
    except Exception as e:      # noqa: BLE001  the page names what it could not read and goes on
        return ["Conductor assertions: UNMEASURED (conductor_assert.py: %s: %s)" % (e.__class__.__name__, e)]


def sub_lines(m):
    """-> the lines drawn under a mod's one line: its open early-look faults, its fast adds, its Tweaks and the
    Conductor's assertions."""
    return (m.get("early_look_faults") or []) + (m.get("fast_adds") or []) + (m.get("tweaks") or []) + (
        m.get("asserted") or [])


def disagreements(m, v, s, tt, j):
    out = []
    if s is not None and v:
        vs, ss = str(v.get("state") or ""), str(s.get("status") or "")
        # RIMMANDRAKE_READ_LOCKED_CHANGE_AS_REEXAM_NOT_DISAGREEMENT: his card changed the locked version
        # (designer_stage.repin's locked_change) and the Designer is retaking what it voided; a later Lock ends that
        hs = [h.get("what") for h in s.get("history") or [] if isinstance(h, dict)]
        reexam = "locked_change" in hs and "lock" not in hs[len(hs) - hs[::-1].index("locked_change"):]
        if vs.startswith("locked") and ss != "locked" and not reexam:
            out.append("VERSION.json says locked; stage.json still says %s at Designer step %s (%s)"
                       % (ss or UNM, s.get("stage"), m.get("designer_step_name", UNM)))
        if ss == "locked" and v.get("state") and not vs.startswith("locked"):
            out.append("stage.json says locked; VERSION.json says %s" % vs)
        vm, sm = str(v.get("mod") or ""), str(s.get("mod") or "").split("/")[-1]
        if vm and sm and vm != sm:
            out.append("VERSION.json names the mod %s; stage.json names it %s" % (vm, sm))
    if tt is not None and v:
        if known(tt.get("version")) and known(v.get("version")) and str(tt["version"]) != str(v["version"]):
            out.append("VERSION.json says version %s; the test table was made for %s" % (v["version"], tt["version"]))
        bars = tt.get("bars")
        if isinstance(bars, list) and isinstance(v.get("bars_total"), int) and len(bars) != v["bars_total"]:
            out.append("VERSION.json counts %d bars; the test table has %d" % (v["bars_total"], len(bars)))
    jv = re.match(r"(\d+\.\d+\.\d+)", j.get("version") or "")
    if jv and known(v.get("version")) and jv.group(1) != str(v["version"]):
        out.append("the journal says Design Version %s; VERSION.json says %s" % (jv.group(1), v["version"]))
    return out


# ---- held look statements ----------------------------------------------------------------------------------------

def held_statements(root, mods):
    """-> {"total": int|UNM, "counted_files": n, "uncounted": [file], "per_mod": {folder: int|UNM}}."""
    d = os.path.join(root, "design", "RimMandrake", "validation_holding")
    try:
        readme = open(os.path.join(d, "README.md"), encoding="utf-8").read()
        files = sorted(f for f in os.listdir(d) if f.startswith("owner_look_defects_") and f.endswith(".md"))
    except OSError:
        return {"total": UNM, "counted_files": 0, "uncounted": [], "per_mod": {k: UNM for k in mods}}
    counts = {}
    for m in re.finditer(r"^\|\s*`(owner_look_defects_[^`]+\.md)`\s*\|\s*(\d+)\s+statements?", readme, re.M):
        counts[m.group(1)] = int(m.group(2))
    uncounted = [f for f in files if f not in counts]
    present = {f: n for f, n in counts.items() if f in files}
    per = {}
    for k in mods:
        slug = k.lower()
        mine = [f for f in files if re.sub(r"[^a-z]", "", f[:-3].split("_", 4)[-1]) == slug]
        if mine and all(f in present for f in mine):
            per[k] = sum(present[f] for f in mine)
        else:
            per[k] = UNM
    total = sum(present.values()) if not uncounted else UNM
    return {"total": total, "counted": sum(present.values()), "counted_files": len(present), "uncounted": uncounted,
            "per_mod": per}


# ---- live reads (ledger, run records) ----------------------------------------------------------------------------

class _TickDone(Exception):
    """live_facts(tick=True) has read what the tick reads of the ledger."""


def live_facts(mods, tick=False, *, readonly=False):
    """-> {"intake": int|UNM, "intake_why", "questions": [{item, q}], "records": [rec]|None, "notes": [ev]|None,
    "errors": [..]}. A record carries "live_state", its unit's state as detached_helper.live_status reads it.
    tick: only what the Dispatch tick's decisions read (the notes, titles and run records): no owner's queue, no owed
    lines and no owner's one view (the page's unit writes that; design/specs/2026-12-11-dispatch-tick-reads/boundary.md)."""
    out = {"intake": UNM, "intake_why": "", "questions": None, "records": None, "notes": None, "owed": [], "errors": []}
    evs = world = None
    sys.path.insert(0, HERE)
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
    try:
        import fleet_mods  # noqa: E402
        import owner_queue  # noqa: E402
        evs, world = fleet_mods.ledger()
        out["_evs"], out["_items"] = evs, (world.items or {})   # read once; the non-mod section reads them too
        out["notes"] = [e for e in evs if isinstance(e, dict) and e.get("event") == "note"]
        out["titles"] = {k: str(getattr(v, "title", "") or "") for k, v in (world.items or {}).items()}
        out["closed"] = {k for k, v in (world.items or {}).items() if getattr(v, "state", None) in CLOSED_STATES}
        if tick:
            raise _TickDone()
        rel = fleet_mods.run_store_states(strict=True)
        n = owner_queue.needs_you(world.items, rel, evs=evs, turns=owner_queue.designer_turns())
        out["intake"] = len(n["awaiting_designer"])
        out["questions"] = n["lines"]
    except _TickDone:
        pass
    except Exception as e:      # noqa: BLE001  a ledger it cannot read leaves these fields UNMEASURED, named
        out["errors"].append("ledger: %s: %s" % (e.__class__.__name__, str(e)))
    try:
        import detached_helper as DH  # noqa: E402
        recs, raw = [], []
        for rec in DH.all_records(shared=True):
            rec = dict(rec)
            refresh = rec.get("host") and (rec.get("status") in ("running", "launching")
                                           or DH.remote_end_pending(rec))
            state = DH.live_status(rec)
            if refresh:
                # live_status may have copied the delayed host end and its spend. Use that reading this tick.
                latest = DH.read_record(rec["unit"])
                if DH.is_record(latest, rec["unit"]):
                    rec = dict(latest)
            raw.append(dict(rec))
            rec["live_state"] = state
            recs.append(rec)
        out["records"] = recs
        if tick:        # the tick's visit-writer step reads the same records as they are on disk (no live_state)
            out["records_raw"] = raw
        if world is not None and not tick:   # a run that ended success and left its item open (RIMMANDRAKE_FLAG_DETACHED_SUCCESS_LEAVING_ITEM_OPEN)
            out["owed"] = DH.owed_lines(recs, world.items, evs)
    except Exception as e:      # noqa: BLE001
        out["errors"].append("run records: %s: %s" % (e.__class__.__name__, str(e)))
    # the owner's one view, written to the shared file (design/specs/2026-11-23-owner-one-view/boundary.md)
    if world is not None and out["questions"] is not None and not tick:
        try:
            import no_home  # noqa: E402
            now = time_now()
            if readonly:
                home = no_home.last(now, no_home.TTL_S)
                if home is None:
                    home = no_home.count(no_home.sources(evs, world.items, out["records"], now))
                    home.update(at=now, window_s=no_home.WINDOW_S)
            else:
                home = no_home.reading(evs, world.items, out["records"], now)
            out["view"] = {"his": out["questions"], "ours": owner_queue.ours(n, world.items, now), "home": home,
                           "phase": n["phase"]}
        except Exception as e:      # noqa: BLE001  no view: the page falls back to its own lists, named
            out["errors"].append("the owner's one view: %s: %s" % (e.__class__.__name__, str(e)))
    return out


# ---- runs, interventions and what needs a reaction ---------------------------------------------------------------
#
# A run (a detached-run record, detached_helper.py) is on the mod and the stage its launch recorded (RM_CONTROL_MOD,
# RM_CONTROL_STAGE); a run with no recorded mod is the mod its item's id names (item_identity.item_mod). A run with no
# recorded stage is on no stage ("before the pipeline" when it is older than the journal); a live one sits in the mod's
# current box, uncounted.
# An intervention is a line "CONDUCTOR INTERVENED (stage N, <date time PST>, kind K): what" in the journal or in a ledger
# note on the mod's items (spec §5); a stage run more than once adds one derived "relaunch" per extra run.

YELLOW = "#e6c34e"
IV_KINDS = ("decision", "re-pin", "hold", "release", "relaunch", "brief", "bar-added")
IV_RX = re.compile(r"CONDUCTOR INTERVENED\s*\(\s*stage\s+(intake|4\s*\+\s*5|[1-8])\s*"
                   r"(?:,\s*(\d{4}-\d{2}-\d{2})\s+(\d{1,2}):(\d{2})\s*(AM|PM)?\s*(?:PST|PDT)?)?\s*"
                   r"(?:,\s*kind\s+([a-z-]+))?\s*\)\s*:\s*(\S.*)$", re.I)
# budget: danger=a long run is not seen on the page; ends no work: the page marks the run as long
LONG_RUN_S = 3600
CYCLE_ALARM = 3


def col_of_stage(s):
    s = str(s).replace(" ", "").lower()
    return "4+5" if s in ("4", "5", "4+5") else s


def pac_time(t, now=None):
    """'12:15 PM PST' for an aware datetime or a unix time; 'Fri 9:54 AM PST' when not on now's Pacific day."""
    if isinstance(t, (int, float)):
        t = dt.datetime.fromtimestamp(t, dt.timezone.utc)
    t = t.astimezone(PAC)
    day = ""
    if now is not None and dt.datetime.fromtimestamp(now, PAC).date() != t.date():
        day = t.strftime("%a ")
    return "%s%s %s" % (day, t.strftime("%I:%M %p").lstrip("0"), t.strftime("%Z"))


def minutes(s):
    if not isinstance(s, (int, float)):
        return UNM
    s = int(s)
    return "%d min" % round(s / 60) if s < 5400 else "%.1f h" % (s / 3600)


def parse_interventions(text, source):
    """-> (interventions, unparsed lines). Each: {stage, at (unix|None), when, kind, what, source}."""
    good, bad = [], []
    for ln in (text or "").splitlines():
        body = re.sub(r"^\W*", "", ln.strip())
        if not body.upper().startswith("CONDUCTOR INTERVENED"):
            continue    # a sentence that only mentions the phrase is not an intervention line (needs-conductor page)
        m = IV_RX.search(body)
        kind = (m.group(6) or "decision").lower() if m else None
        if not m or kind not in IV_KINDS:
            bad.append({"source": source, "line": clip(ln.strip(), 200)})
            continue
        at = None
        if m.group(2):
            h, mi = int(m.group(3)), int(m.group(4))
            if (m.group(5) or "").upper() == "PM" and h < 12:
                h += 12
            if (m.group(5) or "").upper() == "AM" and h == 12:
                h = 0
            try:
                at = dt.datetime.strptime(m.group(2), "%Y-%m-%d").replace(hour=h, minute=mi, tzinfo=PAC).timestamp()
            except ValueError:
                at = None
        good.append({"stage": col_of_stage(m.group(1)), "at": at, "when": pac_time(at) if at else UNM, "kind": kind,
                     "what": strip_md(m.group(7)), "source": source})
    return good, bad


def stages_named(s):
    """The stage columns a heading or note names ("Stage 1 finished", "Stages 4 and 5"); never one it is "before"."""
    s = re.sub(r"(?i)\b(before|until|ahead of|door of|stopped before)\s+stages?\s*\d", "", str(s))
    out = []
    for m in re.finditer(r"(?i)\bstages?\s+(\d)(?:\s*(?:and|to|-|\+)\s*(\d))?", s):
        for g in m.groups():
            if g and 1 <= int(g) <= 8:
                c = col_of_stage(g)
                if c not in out:
                    out.append(c)
    return out


def spend_log(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        t = f.read()
    reported = re.search(r'"total_cost_usd"\s*:\s*([0-9.]+)', t)
    w = [x for x in (re.search(r"(?i)(?:spent|spend|cost)\s+(?:was\s+|about\s+|roughly\s+|~)*\$\s?(\d+(?:\.\d+)?)", t),
                     re.search(r"(?i)\$\s?(\d+(?:\.\d+)?)\s+(?:of model spend|of spend|spent|in spend)", t)) if x]
    said = float(min(w, key=lambda x: x.start()).group(1)) if w else None
    stopped = bool(re.search(r"error_max_budget|max_budget_usd exceeded|exceeded.{0,20}budget", t, re.I))
    return [reported.group(1) if reported else None, said, stopped]


def read_spend(rec):
    """-> (usd measured|UNM, the run's own dollar word|None, over its cap: True|False|UNM).
    Prefer the record's measured cost, falling back to the transcript only for older records with no cost field."""
    try:
        reported, said, stopped = maturation_read_cache.read(rec.get("out") or "", "spend-v1", spend_log)
    except OSError:
        reported, said, stopped = None, None, False
    rc = rec.get("cost_usd")
    if isinstance(rc, (int, float)) and not isinstance(rc, bool):
        usd = float(rc)
    elif rc is None and reported:
        usd = float(reported)
    else:
        usd = UNM
    cap = rec.get("budget_usd")
    if stopped:
        over = True
    elif isinstance(cap, (int, float)) and (usd != UNM or said is not None):
        over = (usd if usd != UNM else said) > cap
    else:
        over = UNM
    return usd, said, over


def run_view(rec, now, spend=read_spend):
    # a run on another host ends in host_end (detached_helper relays the host's end), never in ended: without it no
    # remote run ever ended here, so its spend reached no version record (RIMMANDRAKE_SIZE_BUILDER_STOP_FROM_MEASURED_TOKENS_PER_BAR)
    he = rec.get("host_end") if isinstance(rec.get("host_end"), dict) else {}
    at, end = rec.get("at"), rec.get("ended") if isinstance(rec.get("ended"), (int, float)) else he.get("ended")
    st = rec.get("live_state") or rec.get("status")
    live = st in ("running", "launching")
    res = str(rec.get("result") or he.get("result") or "")
    if live:
        outcome, ok = "running now", None
    elif st == "dead":
        outcome, ok = "its unit died and its finish never ran", False
    elif res.startswith("success"):
        outcome, ok = "finished OK", True
    elif res.startswith("timeout"):
        outcome, ok = "killed at its time limit", False
    elif "claude-error" in res:
        outcome, ok = "ended in a model error", False
    elif res.startswith("unknown"):
        outcome, ok = "ended with no exit status", False
    elif res:
        outcome, ok = "ended: " + res, False
    else:
        outcome, ok = UNM, None
    num_at = isinstance(at, (int, float))
    wall = (end - at) if (num_at and isinstance(end, (int, float))) else ((now - at) if (live and num_at) else UNM)
    usd, said, over = spend(rec) if not live else (UNM, None, UNM)
    tok = rec.get("tokens")
    return {"unit": str(rec.get("unit") or UNM), "item": str(rec.get("item") or UNM),
            "model": rec.get("model") or rec.get("provider") or UNM,
            "at": at if num_at else None, "end": end if isinstance(end, (int, float)) else None,
            "start": pac_time(at, now) if num_at else UNM, "stop": pac_time(end, now) if isinstance(end, (int, float)) else "",
            "live": live, "state": st or UNM, "outcome": outcome, "ok": ok, "wall_s": wall, "wall": minutes(wall),
            "tokens": tok if isinstance(tok, int) else UNM, "token_unit": rec.get("token_unit"), "usd": usd,
            "said_usd": said, "lane": rec.get("next_act_owner"),     # the lane that launched it (list_dispatch), or None
            "cap": rec.get("budget_usd") if isinstance(rec.get("budget_usd"), (int, float)) else UNM, "over_cap": over,
            "stages": [], "placed": "",
            "bundle": bool((rec.get("env") or {}).get("RM_WORK_BUNDLE")),      # a work-bundle (ticket) session
            "read_only": str((rec.get("env") or {}).get("RM_READ_ONLY") or "").strip() not in ("", "0"),
            "work": str((rec.get("env") or {}).get("RM_CONTROL_WORK") or "").strip(),     # its launch's word ("" = none said)
            # not the mod's own outcome (failure_class): killed, timed out or never started; no outcome reads as before
            "died": not live and (st == "dead" or bool(res) and not FC.of_run(dict(rec, status="finished")).counts)}


def read_rest(root, folder):
    """-> {"pages": [scope proposal page names] | None, "answer": VERSION.json's scope_answer, "err": None | what could not
    be read}. The facts that tell a passed mod's rest from a wait (the rule that decides the next step stays in
    maturation.py and mod_next: this reads only the files they read). None for pages: could not look, never "none"."""
    v = os.path.join(root, "design", "concepts", folder, "version")
    d, err = read_json(os.path.join(v, "VERSION.json"))
    if d is None:
        return {"pages": None, "answer": None, "err": "VERSION.json: %s" % err}
    nv = os.path.join(v, "next_version")
    try:
        pages = sorted(f for f in os.listdir(nv) if re.match(r"scope_proposal_.+\.md$", f))
    except OSError as e:
        return {"pages": None, "answer": None, "err": "version/next_version: %s" % e.__class__.__name__}
    return {"pages": pages, "answer": str(d.get("scope_answer") or "").strip(), "err": None}


# What a mod waits for, by the tick's own decision (maturation_dispatch.py, maturation_autonomy.py): (the badge, the
# thing in words). The badge is short for a chip; the words lead the long badge. A decision that is not here still names
# itself (tick_wait); a wait whose decision was not read says "could not look", never "its step".
TICK_WAIT = {
    "live": ("waits: a live run", "a run that is live on it"),
    "settling": ("waits: a run's result", "the result of a run that just ended, which is read a few minutes after the end"),
    "slots_full": ("waits: a free run slot", "a free run slot"),
    "slots_unknown": ("could not look: run slots", "could not look: the live runs cannot be counted, so no slot is known"),
    "driver_busy": ("waits: a free game", "a free game: every game has a live run"),
    "bridge_held": ("waits: a free game", "a free game: none can be taken now"),
    "no_game_free": ("waits: a free game", "a free game"),
    "account_hold": ("waits: the account plan", "the account plan to allow a launch"),
    "designer_wait": ("waits: the Designer", "the Designer's run"),
    "designer_first_run": ("waits: first Designer run", "its first Designer run, a hand act"),
    "upstream_wait": ("waits: another mod", "another mod's version to pass"),
    "whole_job_queued": ("waits: room for its job", "room on a host for its queued whole job"),
    "queued": ("waits: a queued run", "its queued run to start"),
    "launch_retry": ("waits: a relaunch", "the relaunch of a run that was killed"),
    "launch_wait": ("waits: a launch to start", "its launch, which waits on a cause that ends by itself"),
    "certificate": ("waits: its certificate", "its offline certificate"),
    "repairing": ("waits: a repair run", "a repair run on a fault of form"),
    "road_back_wait": ("waits: dated waits", "the dated waits of its open road-back items"),
    "load_wait": ("waits: machine load", "the load of the machine to fall"),
    "no_cap": ("waits: a spend cap", "a positive spend cap in the settings"),
    "ceiling": ("waits: the spend limit", "the stage's spend limit, which the Conductor reads"),
    "blind": ("could not look: records", "could not look: a record that the tick must read cannot be read"),
    "blind_off": ("switched off: blind round", "the blind round, which its setting switched off"),
    "ingame_off": ("switched off: in-game runs", "in-game runs, which their setting switched off"),
    "disabled": ("switched off: this step", "this step, which its setting disabled"),
    "pipeline_paused": ("paused: the pipeline", "the pipeline, which is paused"),
    "provider_unavailable": ("waits: a model provider", "a model provider that can take the run"),
    "provider_unknown": ("stopped: model provider", "a known model provider: the one named cannot be used"),
    "model_unknown": ("stopped: model price", "a model pin that can be priced"),
    "stopped": ("stopped: Conductor reads it", "the Conductor to read a stop"),
    "holder_spent": ("stopped: holder run spent", "the Conductor: the one holder run of this set of items is spent"),
    "hand_run_seen": ("stopped: a hand run", "the Conductor to read a hand run that wrote no record"),
    "auto_spent": ("stopped: auto runs spent", "the Conductor: the visit's automatic runs are spent"),
    "exit_met": ("exit met: Conductor acts", "the Conductor to read a recorded exit that is met"),
    "exit_not_met": ("exit not met: Conductor", "the Conductor to read a recorded exit that is not met"),
    "cycle_unfinished": ("stopped: no exit block", "the Conductor: a cycle ended with no exit block"),
    "visit_unfinished": ("stopped: no exit block", "the Conductor: a visit ended with no exit block"),
    "carry_on": ("waits: its driver carried on", "the continuation step of the visit's last driver, started this tick"),
    "carried_on": ("waits: its driver carried on", "the visit's last driver, carried on by its own continuation"),
    "carry_waits": ("waits: a carried-on driver", "the continuation of the visit's last driver, which waits on a switch "
                    "or the account gate"),
    "pool_wait": ("waits: the agy pool", "room in the agy claude+gpt 5-hour pool"),
    "router_wait": ("waits: a router route", "a route the router offers for its provider"),
    "ready": ("ready: Conductor advances", "the Conductor to advance it: every exit test passes"),
    "hand_step": ("waits: a hand step", "a hand step"),
    "batch_fix": ("waits: a batch fix", "a batch fix"),
    "not_offline": ("no tick step here", "no automatic step: only the offline build, the blind round and in-game acceptance have one"),
    "refused": ("refused: Conductor reads", "the Conductor to read a refusal"),
    "launch_failed": ("stopped: a launch failed", "the Conductor: a launch failed"),
    "stale_clone": ("waits: a fresh clone", "a clone that is level with main"),
    "system_fault": ("stopped: a system fault", "the system fault to be repaired"),
    "blocked": ("blocked: Conductor reads", "a block that the Conductor reads"),
    "held": ("held: Conductor reads", "a hold that the Conductor reads"),
    "not_advancing": ("not advancing", "its turn: it is not on the advancing list (the one-mod rule)"),
    "control_off": ("switched off", "its switch, which is off"),
    "owner_hold": ("your hold", "your hold"),
    "launch": ("tick: starts a run", "the tick starting a run"),
    "launched": ("tick: started a run", "a run that the tick just started"),
    "would_launch": ("tick: would launch", "the next tick to launch a run (dry reading)"),
    "unlisted": ("waits: a hand step", "a hand step: not on the Dispatch tick's list"),
}

# What the Dispatch tick is doing when its decision is launch, launched or would_launch (maturation_dispatch._launch_kind
# writes row["launch"]["kind"]): (short badge, plain words). A launch kind not listed here still names itself.
TICK_LAUNCH = {
    "certificate rerun": ("tick: cert rerun", "the tick rerunning its offline certificate"),
    "game copy deploy": ("tick: game deploy", "the tick deploying the mod to a game"),
    "builder": ("tick: starts builder", "the tick starting a builder run"),
    "builder on red deciders": ("tick: red-test fix", "the tick starting a builder on red deciders"),
    "blind_judge": ("tick: blind judge", "the tick starting a blind judge"),
    "live_driver": ("tick: live driver", "the tick starting an in-game driver"),
    "steward": ("tick: starts steward", "the tick starting a steward run"),
    "fixer": ("tick: starts fixer", "the tick starting a fixer run"),
    "holder": ("tick: starts holder", "the tick starting a holder run"),
    "pilot": ("tick: starts pilot", "the tick starting a Test Pilot run"),
    "autolock": ("tick: locks 0.1.0", "the tick locking version 0.1.0"),
    "autorepin": ("tick: re-pins", "the tick re-pinning the version"),
    "autounblock": ("tick: lifts block", "the tick lifting a cleared Designer block"),
    "autorelease": ("tick: grants look", "the tick applying a granted coverage look"),
    "autogameonly": ("tick: game-only exit", "the tick taking the game-only exit to Stage 6"),
    "autovisit": ("tick: opens visit", "the tick sending the mod back to Stage 6"),
    "autodeploy": ("tick: walk deploy", "the tick deploying the walk build"),
    "autocard": ("tick: closes card", "the tick completing its report card"),
    "autoexit": ("tick: reads exit", "the tick reading its stage exit"),
    "autopreflight": ("tick: preflight", "the tick running preflight"),
    "run": ("tick: starts a run", "the tick starting a run"),
}
_STAGE_LAUNCH = {"offline_build": "builder", "blind_challenge": "blind_judge", "in_game": "live_driver"}


def _launch_wait(t, w=""):
    """-> (badge, thing in words) for a launch/launched/would_launch tick row, naming what the tick is doing."""
    lk = t.get("launch_kind")
    if lk:
        base = re.sub(r"\s*\([^)]*whole job\)\s*$", "", str(lk)).strip()
        if base in TICK_LAUNCH:
            return TICK_LAUNCH[base]
        clean = base.replace("_", " ")
        return "tick: " + clean, "the tick starting %s" % clean
    unit = str(t.get("unit") or "")
    low = str(w or "").lower()
    if unit.startswith("rm-cert-rerun-") or ("certificate" in low and ("--run" in low or "cert-rerun" in low or "stale stamps" in low)):
        return TICK_LAUNCH["certificate rerun"]
    if unit.startswith("rm-game-deploy-") or ("game copy" in low and "deploy" in low):
        return TICK_LAUNCH["game copy deploy"]
    if unit.startswith("rm-card-look-") or "blind cycle" in low:
        return TICK_LAUNCH["blind_judge"]
    if "in-game visit" in low:
        return TICK_LAUNCH["live_driver"]
    if t.get("stage") in _STAGE_LAUNCH:
        return TICK_LAUNCH[_STAGE_LAUNCH[t["stage"]]]
    return None


def tick_wait(m):
    """-> (badge, thing in words) of a wait or launch that is the tick's own row, from its decision (TICK_WAIT /
    TICK_LAUNCH); a decision or launch kind that the tables lack still names itself. None when the wait is not the
    tick's row or the tick's decision was not read."""
    t = m.get("tick")
    d = t.get("decision") if isinstance(t, dict) else None
    if not d:
        return None
    if d in ("launch", "launched", "would_launch"):
        lw = _launch_wait(t, m.get("waits_on") or "")
        if lw:
            return lw
    badge, thing = TICK_WAIT.get(d) or ("waits: " + d.replace("_", " "), "the tick's step %r" % d)
    if d == "slots_full" and t.get("busy"):
        thing += " (busy: %s)" % ", ".join(t["busy"])
    return badge, thing


def wait_reason(m):
    """-> (status key, long words, short words) for a mod that is not held and has no live run: its next step and who
    takes it. A passed mod that rests is "rests" (calm); a wait on an act somebody owes is "waiting". A reason that cannot
    be read is "could not look" and names what: never a made-up reason, never an empty badge."""
    if m.get("column") == "passed":
        r = m.get("rest")
        if not isinstance(r, dict) or r.get("err") or r.get("pages") is None:
            why = (r or {}).get("err") if isinstance(r, dict) else None
            return "waiting", "could not look: %s" % (why or "the scope page and scope_answer were not read"), "could not look"
        if r["pages"] and r.get("answer"):
            return ("waiting", "the Conductor opens the next version: his answer %s is recorded for %s"
                    % (r["answer"], r["pages"][-1]), "opens next")
        if r["pages"]:
            return "waiting", "waits for the owner's answer to the scope page %s" % r["pages"][-1], "owner's answer"
        return ("rests", "rests: the version passed; no scope page for the next version exists yet (the Designer writes it)",
                "passed, rests")
    w = str(m.get("waits_on") or "")
    if not w or w.startswith(UNM):
        return ("waiting", "could not look: %s" % (re.sub(r"^UNMEASURED\s*", "", w).strip("() ") or "no reason was recorded"),
                "could not look")
    x = re.match(r"nothing: it may run \((.*)\)\s*$", w, re.S)
    w = ("the tick launches it: " + x.group(1)) if x else re.sub(r"^waiting:\s*", "", who_line(m, plain_wait(w)))
    tw = tick_wait(m)       # what the tick's own decision says it waits for (a hold or switch of the stores has no row)
    short = ("your hold" if w.startswith("your hold") else "switched off" if w.startswith("switched off")
             else tw[0] if tw
             else "waits: owner" if re.search(r"(?i)owner|his answer|card", w)
             else "could not look")
    # who acts comes from the tick's class, not from the words: a pause whose words say "card" is not his
    # (RIMMANDRAKE_REWORD_CHART_PAUSE_NAMES_WHO_ACTS_NOT_HOLDING_FOR_USER); the words decide only where nobody is named
    who = m.get("who")
    if who == "the owner":
        short = "waits: owner"
    elif who == "the Conductor":
        short = tw[0] if tw else "Conductor acts"
    elif who == "a run" and short == "waits: owner":
        short = "waits: a run"
    if short == "could not look":       # no decision and no words name it: say so, with what was not read
        return "waiting", "could not look: the tick's decision for this wait was not read (%s)" % clip(w, 100), short
    if tw and who not in ("the owner", "the Conductor"):      # a Conductor or owner act keeps its own leading words
        w = "%s; %s" % (tw[1], x.group(1) if x else w)
    return "waiting", "waiting: " + clip(w, 150), short


def badge_of(m):
    """-> (status key, what) of a mod's badge. The owner's hold outranks a run. A run that is on the mod is in m["runs"]
    (runs_for_mods); a run of the ticket lane never is. With a live run, what is the stage of the run, else its item (a
    hand run on the mod records none), and "+N" for N more live runs. With none, the status and words are wait_reason's:
    the next step and who takes it."""
    if m["column"] == UNM:
        return "unknown", ""
    if m["held"]:
        return "held", ""
    live = [r for r in m["runs"] if r["live"]] if isinstance(m["runs"], list) else []
    if not live:
        st, what, _short = wait_reason(m)
        return st, what
    r = live[0]
    what = ("at " + stage_title(r["stages"][0])) if r.get("stages") else "on " + r["item"]
    return "helper", what + (" +%d" % (len(live) - 1) if len(live) > 1 else "")


def status_word(m, short=False):
    """The word on a mod's badge: for a live run, what it does (its stage, else its item); with none, the next step (rests
    or waiting: wait_reason). short: for the chip in a stage column of the picture, where about 14 characters fit. At
    Stage 8 the word says whether the walk is his yet, and a run says what it is (walk_run)."""
    if walk_ready(m) and m["status"] in ("waiting", "helper", "rests"):
        return "ready for you" if short else "your walk is ready for you"
    wr = walk_run(m) if m["status"] in ("waiting", "helper") else None
    if wr:
        return ("run: " + wr[0]) if short else "run live: %s (not yet for you)" % wr[1]
    if m["status"] in ("waiting", "rests") and m.get("status_what"):
        st, long_, short_ = wait_reason(m)
        return short_ if short else long_
    if m["status"] != "helper" or not m.get("status_what"):
        return STATUS[m["status"]][2]
    what = m["status_what"]
    if short:
        if what.startswith("at Stage "):
            return "run: stage %s" % what[len("at Stage "):].split(" ")[0]
        return ("run: " + what[3:].split(" ")[0].lower()) if what.startswith("at ") else "run: item"
    return "run live " + clip(what, 56)


BY_LAUNCH, BY_ITEM_ID = "its launch", "its item id"     # what placed a run on its mod (runs_for_mods, r["by"])


IN_GAME_RX = re.compile(r"IN_GAME_(ACCEPTANCE|VISIT)")     # maturation_dispatch._is_ingame_item's names


def runs_for_mods(folders, records, notes, journals, now, spend=read_spend, titles=None):
    """-> {folder: [run]}. titles: unused (a run is never placed by its item's title). A run is on the mod its launch
    recorded (env RM_CONTROL_MOD, every pipeline launch), else the one its item's id names (item_mod); a run that the
    ticket lane launched is on none (maturation_nonmod.lane_launched). A hand launch on a mod whose id and title
    name none passes `--env RM_CONTROL_MOD=<Mod>`. r["by"] says which placed it (BY_LAUNCH or BY_ITEM_ID). A run is on
    the stage its launch recorded (RM_CONTROL_STAGE) and on no other: prose places none
    (design/specs/2026-11-22-item-identity/boundary.md, a-run-is-on-its-recorded-stage)."""
    out = {f: [] for f in folders}
    notes = notes or []
    by_unit = {}
    for e in notes:
        if e.get("role_unit"):
            by_unit.setdefault(str(e["role_unit"]), []).append(e)
    cache, starts = {}, {}
    for rec in records or []:
        item = str(rec.get("item") or "")
        if MNM.lane_launched(rec) and not IN_GAME_RX.search(item.upper()):
            # the lane never launches a mod's work: the word its launch recorded is no mod's run. An in-game visit item
            # is the mod's visit whoever launched it: the tick read "nothing is live" on Pyrelands visit 2 while a work
            # bundle's run drove it, 2026-12-13 (design/specs/2026-12-13-tick-carries-stopped-visit-on/boundary.md,
            # a-lane-driver-of-the-visit-is-live); it is placed by its item id below
            continue
        said = None if MNM.lane_launched(rec) else (rec.get("env") or {}).get("RM_CONTROL_MOD")
        if not said and item not in cache:
            cache[item] = item_mod(item, folders)      # the id only: a title that names a mod is no run on it
        f = (said if said in out else None) if said else cache[item]
        if not f:
            continue
        r = run_view(rec, now, spend)
        r["by"] = BY_LAUNCH if said else BY_ITEM_ID
        col = RECORD_COL.get((rec.get("env") or {}).get("RM_CONTROL_STAGE"))
        if col:
            r["stages"], r["placed"] = [col], "its launch record"
        else:
            if f not in starts:
                hist = journals.get(f, {}).get("history") or []
                starts[f] = min((t.timestamp() for t, _ in hist), default=None)
            start = starts[f]
            r["placed"] = ("before the pipeline" if r["at"] is not None and start is not None
                           and r["at"] < start - 900 else "no stage recorded at launch")
        r["notes"] = [str(e.get("text") or "") for e in by_unit.get(r["unit"], [])]
        out[f].append(r)
    for f in out:
        out[f].sort(key=lambda r: r["at"] or 0)
    return out


def ending_notes(notes):
    """The latest ending note for each unit, including older notes without role_unit."""
    endings = {}
    for e in notes or []:
        t = str(e.get("text") or "")
        if t.startswith("DETACHED run "):
            unit, ended, _ = t[len("DETACHED run "):].partition(" ended")
            if ended:
                endings[unit] = t
    return endings


def last_words(runs, endings):
    """Fill the last words of a mod's runs from an ending note or its newest own note."""
    for run in runs:
        t = endings.get(run["unit"])
        if t is not None:
            m = re.search(r"Result:\s*(.+)", t)
            line = (m.group(1) if m else t).split("\n")[0]
            run["last"] = clip(strip_md(re.sub(r"\s*\[\+\d+ chars.*$", "", line)), 150)
        elif run.get("notes"):
            run["last"] = clip(strip_md(run["notes"][-1].split("\n")[0]), 150)
        else:
            run["last"] = UNM


def designer_cycles(s):
    """stage.json's history -> {"opens": {step: n}, "retry": n, "over_budget": n, "invalidated": n} or UNM."""
    h = (s or {}).get("history") if isinstance(s, dict) else None
    if not isinstance(h, list):
        return UNM
    out = {"opens": {}, "retry": 0, "over_budget": 0, "invalidated": 0}
    for e in h:
        if not isinstance(e, dict):
            continue
        w = e.get("what")
        if w == "open" and isinstance(e.get("stage"), int):
            out["opens"][e["stage"]] = out["opens"].get(e["stage"], 0) + 1
        elif w in ("retry", "over_budget", "invalidated"):
            out[w] += 1
    return out


def item_answered(body):
    """True when a question item (whitespace-joined) carries its own answer: ~~title~~ then "answered by", or
    "**Answered ...:**" followed by at least one word."""
    if re.match(r"~~.+?~~\W*answered\b", body, re.I):
        return True
    a = re.search(r"\*\*Answered\b[^*]*\*\*\s*(.*)$", body, re.I)
    if a:
        return bool(re.search(r"\w", a.group(1)))
    return False


def journal_questions(text):
    """The numbered items under any "### Questions" heading -> [{n, who, text, answered}]. "for the Conductor" in an
    item routes it to the Conductor; an item is answered by any of three forms found in the real journals: "answers
    question N" anywhere in the journal, a struck-through title ("~~title~~: answered by ..."), or a line
    "**Answered DATE by WHO:** text" inside the item with text after it (an empty one is not an answer: still open).
    None in (the journal could not be read) -> None out: could not look, not "no questions"."""
    if text is None:
        return None
    if not text:
        return []
    answered = {int(x) for x in re.findall(r"(?i)answer(?:s|ed|ing)?\s+questions?\s+(\d+)", text)}
    out = []
    for sec in re.finditer(r"^###\s+Questions[^\n]*\n(.*?)(?=^#{2,3}\s|\Z)", text, re.M | re.S):
        for q in re.finditer(r"^(\d+)\.\s+(.+?)(?=^\d+\.\s|\Z)", sec.group(1), re.M | re.S):
            body = " ".join(q.group(2).split())
            b = re.match(r"\*\*(.+?)\*\*", body)
            title = strip_md(b.group(1)).rstrip(":") if b else clip(strip_md(body), 110)
            out.append({"n": int(q.group(1)), "who": "conductor" if re.search(r"(?i)(?:for the Conductor|^\W*\(?to the Conductor\b)", body) else "mandrake",
                        "text": clip(title, 140), "answered": int(q.group(1)) in answered or item_answered(body)})
    return out


NO_RESULT = ("ended in a model error", "ended with no exit status", "its unit died and its finish never ran")
JOBS = (("driver", "visit driver", "visit drivers"), ("steward", "steward", "stewards"), ("fixer", "fixer", "fixers"),
        ("session", "ticket session", "ticket sessions"), ("died", "died", "died"))


def launch_job(r, folder):
    """-> the job of one helper launch (JOBS): died (its end was not the work's own, or it ended with no result of the
    work: a model error, no exit status, its unit died), a ticket session (a work bundle's), a visit driver, a steward
    (route, confirm, steward, advance), else a fixer. By the launch record and the item id."""
    if r.get("died") or (r.get("ok") is False and r.get("outcome") in NO_RESULT):
        return "died"
    if r.get("bundle"):
        return "session"
    w = re.sub(r"[^A-Z0-9]", "", str(folder or "").upper())
    item = str(r.get("item") or "")
    if re.search(r"(?:^|_)DRIVE_%s_IN_GAME(?:_|$)" % w, item):
        return "driver"
    if re.search(r"(?:^|_)(?:ROUTE|CONFIRM|STEWARD|ADVANCE)_%s(?:_|$)" % w, item):
        return "steward"
    return "fixer"


def launches_line(runs, folder):
    """'52 helper launches (14 visit drivers, 11 stewards, 10 fixers, 12 ticket sessions, 5 died)': the unit named."""
    n = {}
    for r in runs:
        j = launch_job(r, folder)
        n[j] = n.get(j, 0) + 1
    parts = ["%d %s" % (n[k], one if n[k] == 1 else many) for k, one, many in JOBS if n.get(k)]
    return "%d helper launch%s (%s)" % (len(runs), "" if len(runs) == 1 else "es", ", ".join(parts) or "none")


def exit_written(text):
    """Whether a visit's SUMMARY.md text holds the Exit block that the pipeline reads as an exit: the rule of
    maturation.read_ingame_exit, every key of maturation.INGAME_KEYS. An Exit heading over '(not yet written)' is a
    visit in progress."""
    import maturation as MAT    # noqa: E402
    blk = MAT.ingame_exit_block(text)
    return bool(blk) and all(k in blk for k in MAT.INGAME_KEYS)


def visit_head(root, folder, runs, now):
    """-> the in-game stage's headline facts {"n", "state": owed | running | ended, "since", "since_t"}, None when the
    mod is not at in_game, or UNM when its record cannot be read. A visit is running while a live run's item is the
    mod's visit driver; owed while visit N has no written Exit block (exit_written); ended when it has one."""
    rec, _ = read_json(os.path.join(root, "design", "concepts", folder, "version", "stage_record.json"))
    if not isinstance(rec, dict):
        return UNM if os.path.exists(os.path.join(root, "design", "concepts", folder, "version",
                                                  "stage_record.json")) else None
    if rec.get("stage") != "in_game":
        return None
    ins = [m for m in rec.get("moves") or [] if isinstance(m, dict) and m.get("to") == "in_game"]
    n = max(1, len(ins))
    at = ins[-1].get("at") if ins else rec.get("since")
    try:
        t = dt.datetime.fromisoformat(str(at).replace("Z", "+00:00")).timestamp()
    except ValueError:
        t = None
    summ = os.path.join(root, "design", "concepts", folder, "version", "in_game", "visit_%d" % n, "SUMMARY.md")
    try:
        with open(summ, encoding="utf-8", errors="replace") as fh:
            ended = exit_written(fh.read())
    except OSError:
        ended = False
    live = [r for r in runs if r.get("live") and launch_job(r, folder) == "driver"] if isinstance(runs, list) else []
    state = "ended" if ended else "running" if live else "owed"
    return {"n": n, "state": state, "since_t": t, "since": pac_time(t, now) if t is not None else UNM,
            "driver": live[0]["unit"] if live else None}


def visit_words(vh):
    """'in-game visit 14 owed since 4:48 PM PST' (running since, ended) for the headline."""
    return "in-game visit %d %s" % (vh["n"], {"owed": "owed since %s" % vh["since"],
                                             "running": "running (%s)" % vh.get("driver"),
                                             "ended": "ended: its record has an Exit section"}[vh["state"]])


def stage_boxes(m, runs, ivs, cur):
    """-> {col: {"runs": [...], "ivs": [...], "cycled": n, "held": iv|None, "unplaced_live": [...]}} for every column
    with something in it, plus the current one."""
    order = {c: i for i, c in enumerate(COLUMNS)}
    box = {}

    def b(c):
        return box.setdefault(c, {"runs": [], "ivs": [], "cycled": 0, "held": None, "unplaced_live": []})
    for r in runs if isinstance(runs, list) else []:
        for c in r["stages"]:
            b(c)["runs"].append(r)
        if not r["stages"] and r["live"] and cur in COLUMNS:
            b(cur)["unplaced_live"].append(r)
    for iv in ivs:
        b(iv["stage"])["ivs"].append(iv)
    for c, x in box.items():
        x["cycled"] = len(x["runs"])
        for k, r in enumerate(x["runs"][1:], 2):
            x["ivs"].append({"stage": c, "at": r["at"], "when": r["start"], "kind": "relaunch", "derived": True,
                             "what": "ran this stage again: run %d of %d (from the run records)" % (k, len(x["runs"])),
                             "source": r["unit"]})
        holds = [i for i in x["ivs"] if i["kind"] in ("hold", "release")]
        holds.sort(key=lambda i: i["at"] or 0)
        x["held"] = holds[-1] if holds and holds[-1]["kind"] == "hold" else None
        x["ivs"].sort(key=lambda i: i["at"] or 0)
    if cur in COLUMNS:
        b(cur)
    return dict(sorted(box.items(), key=lambda kv: order.get(kv[0], 99)))


def journal_needs(mods):
    """-> his open questions in the mods' journals (a store outside the ledger; each is on its mod's card too)."""
    return ["%s: question %d, %s" % (m["label"], q["n"], q["text"]) for m in mods for q in m.get("jquestions") or []
            if not q["answered"] and q["who"] != "conductor"]


def mandrake_needs(mods, view=None):
    """-> the "Needs Mandrake" lines. With the owner's one view: its rows (owner_queue.is_his)
    then the journal questions. Without it: his open journal questions and his queue's questions on each mod."""
    if view:
        return ["%s (`%s`)" % (" ".join(str(x["q"]).split()), x["item"]) for x in view["his"]] + journal_needs(mods)
    me = []
    for m in mods:
        for q in m.get("jquestions") or []:
            if not q["answered"] and q["who"] != "conductor":
                me.append("%s: question %d, %s" % (m["label"], q["n"], q["text"]))
        if isinstance(m.get("his"), list):
            for x in m["his"]:
                me.append("%s: %s on his list: %s" % (m["label"], x["item"], clip(x["q"], 140)))
    return me


HAND_CMD = "python3 src/RimMandrake/rimflow/maturation_hands.py list"
CLOSED_STATES = ("done", "dropped", "superseded")
VOID_UNIT_RX = re.compile(r"\bVOID (?:hand|system) (\S+)")


def _collapse(lines):
    """Equal lines -> one line with "(×N)", in first-seen order."""
    n, order = {}, []
    for x in lines:
        if x not in n:
            order.append(x)
        n[x] = n.get(x, 0) + 1
    return [x if n[x] == 1 else "%s (×%d)" % (x, n[x]) for x in order]


def _lead_mod(line, names):
    """The mod folder a Dispatch line starts with ("Cauldron Stage 3 ...", "Graffiti: VOID ..."), or None."""
    w = re.match(r"\s*([A-Za-z0-9_]+)", line or "")
    return w.group(1) if w and w.group(1) in names else None


def conductor_needs(mods, rd, now, owed=(), closed=None, stale=()):
    """The one home of the "Needs Conductor" list (design/specs/2026-11-22-needs-conductor-list/boundary.md).
    A line is a need only while it names an act the Conductor can do now and has not done. -> {"conductor": [line],
    "records": {mod folder: [line]} (shown on the mod's card), "defects": [line] (page defects, never needs)}.
    rd: the Dispatch reading (dict) or None; stale: the line(s) said instead when the reading is missing or old;
    closed: the closed item ids, or None when unknown (then no run is history because of its item)."""
    co, defects, records = [], [], {}
    order = {c: i for i, c in enumerate(COLUMNS)}
    rd = rd if isinstance(rd, dict) else {}
    rmods = rd.get("mods") or {}
    names = {m["name"] for m in mods if m.get("name")} | set(rmods)
    voided = {u for x in rd.get("voids") or [] for u in VOID_UNIT_RX.findall(str(x))}

    def can_run(name):
        m = next((x for x in mods if x.get("name") == name), None)
        return not (m and m.get("held")) and (rmods.get(name) or {}).get("klass") != "held"

    def rec(name, line):
        records.setdefault(name, []).append(line)

    for m in mods:
        L, name = m["label"], m.get("name")
        runnable = can_run(name)
        for q in m.get("jquestions") or []:
            if not q["answered"] and q["who"] == "conductor":
                co.append("%s: question %d, %s" % (L, q["n"], q["text"]))
        cur = order.get(m["column"], -1)
        held = {}
        for c, x in (m.get("boxes") or {}).items():
            sname = "Stage %s" % c if c not in ("intake", "passed") else c
            if x["held"]:
                held.setdefault((x["held"]["when"], x["held"]["what"]), []).append(sname)
            ran = [r for r in x["runs"] if not r.get("died") and r.get("unit") not in voided]
            vh = m.get("visit_head") if c == "6" and m.get("column") == "6" else None
            say = co.append if runnable else (lambda t: rec(name, t))
            if isinstance(vh, dict):
                live = [r for r in (m.get("runs") if isinstance(m.get("runs"), list) else [])
                        if r.get("live") and not r.get("read_only")]
                # the in-game stage's headline is the visit, never a count of launches (visit_first.py, line 6); a live
                # run on the mod (a hand-launched builder holds its version to the end) covers it: the card keeps it
                (say if not live else (lambda t: rec(name, t)))(
                    "%s: Stage 6, %s; %s" % (L, visit_words(vh), launches_line(x["runs"], name)))
                if vh["state"] == "owed" and not live:
                    h = (now - vh["since_t"]) / 3600.0 if isinstance(vh.get("since_t"), (int, float)) else None
                    say("%s: %s (%s) and nothing that changes %s is live: the visit goes first, so the Dispatch step "
                        "starts it; a visit that does not start now is a pipeline defect" % (
                            L, visit_words(vh), "%d h" % h if h is not None else "for an unknown time", L))
            elif len(ran) >= CYCLE_ALARM and order.get(c, -1) >= cur:
                say("%s: %s: %s%s" % (L, sname, launches_line(x["runs"], name),
                                      "; %d did not count: killed or void" % (x["cycled"] - len(ran))
                                      if x["cycled"] > len(ran) else ""))
        for (when, what), st in held.items():
            t = "%s: %s %s HELD (since %s): %s" % (L, ", ".join(st), "is" if len(st) == 1 else "are", when, clip(what, 160))
            co.append(t) if runnable else rec(name, t)
        runs = [r for r in m["runs"] if r["placed"] != "before the pipeline"] if isinstance(m["runs"], list) else []
        for r in runs:
            st = ", ".join("Stage %s" % c for c in r["stages"]) or "no stage recorded at launch"
            if r["live"] and isinstance(r["wall_s"], (int, float)) and r["wall_s"] > LONG_RUN_S:
                co.append("%s: a run has been live %s (%s, since %s)" % (L, r["wall"], st, r["start"]))
            if r["ok"] is not False:
                continue
            later = [x for x in runs if (x["at"] or 0) > (r["at"] or 0) and (
                not r["stages"] or set(x["stages"]) & set(r["stages"]))]
            history = (later or (r["stages"] and m["column"] not in r["stages"])
                       or (closed is not None and r["item"] in closed) or r["unit"] in voided or not runnable)
            if not history:
                co.append("%s: the run of %s: %s (%s)" % (L, r["start"], r["outcome"], st))
        for x in m.get("iv_bad") or []:
            defects.append("%s: an intervention line the page cannot read (%s): %s" % (L, x["source"], x["line"]))
        for x in m.get("disagree") or []:
            co.append("%s: files disagree: %s" % (L, x))
    co += list(stale)
    at = rd.get("at_pac")
    hand = []
    for x in rd.get("needs_conductor") or []:
        x = str(x)
        if x.startswith("hand act "):
            hand.append(x)
            continue
        lead = _lead_mod(x, names)
        if lead and not can_run(lead):
            rec(lead, "Dispatch step, %s: %s" % (at, x))
        else:
            co.append("Dispatch step, %s: %s" % (at, x))
    ha = rd.get("hand_acts")
    n = ha.get("overdue") if isinstance(ha, dict) and isinstance(ha.get("overdue"), int) else len(hand)
    if n:
        co.append("%d hand acts on the pipeline have had no follow-up for a day or more%s: `%s`, build each hand's "
                  "judgement into the pipeline, then `maturation_hands.py fold <id> --item <ID>`" % (
                      n, " (%d open, the oldest %s h)" % (ha.get("open"), ha.get("oldest_h"))
                      if isinstance(ha, dict) and "open" in ha else "", HAND_CMD))
    for x in rd.get("voids") or []:
        lead = _lead_mod(str(x), names)
        if lead:
            rec(lead, str(x))
        else:
            defects.append("a void line that names no mod: %s" % x)
    co += list(owed)
    return {"conductor": _collapse(co), "records": records, "defects": defects}


def reactions(mods, now, rd=None, owed=(), closed=None, stale=(), view=None):
    """-> {"mandrake": [line], "conductor": [line], "records": {mod: [line]}, "defects": [line]}: only things on disk."""
    out = conductor_needs(mods, rd, now, owed=owed, closed=closed, stale=stale)
    out["mandrake"] = mandrake_needs(mods, view)
    out["journal"] = journal_needs(mods)
    return out


def his_questions_for(folder, questions):
    if questions is None:
        return UNM
    up = folder.upper()
    pat = re.compile(r"^\W*%s\b" % re.escape(folder))
    return [x for x in questions if up in x["item"].replace("_", "") or pat.match(x["q"] or "")]


# ---- gather ------------------------------------------------------------------------------------------------------

def time_now():
    """The clock the page measures against; MATURATION_NOW_CLOCK (a unix time) pins it for the selftest."""
    v = os.environ.get("MATURATION_NOW_CLOCK")
    return float(v) if v else dt.datetime.now(dt.timezone.utc).timestamp()


def read_dispatch(now, errors):
    """-> (the Dispatch step's reading, or None; the line said instead when it is missing or over 30 min old)
    (rimflow/maturation_dispatch.py, item RIMMANDRAKE_WIRE_DISPATCH_TO_LAUNCH_BUILDERS_MODS_SAT_IDLE). A stale reading
    is named, never read as current. conductor_needs decides which of its lines are needs."""
    try:
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
        import maturation_dispatch as MD  # noqa: E402
        rd, _ = read_json(os.path.join(MD.sdir(), "reading.json"))
    except Exception as e:      # noqa: BLE001
        errors.append("dispatch step reading: %s: %s" % (e.__class__.__name__, str(e)))
        return None, []
    if not isinstance(rd, dict):
        return None, ["The Dispatch step (maturation_dispatch.py) has no reading yet: nothing launches offline builders"]
    if now - float(rd.get("at") or 0) > 1800:
        return None, ["The Dispatch step's reading is %d min old (rm-maturation-dispatch.timer is not ticking)"
                      % ((now - float(rd.get("at") or 0)) / 60)]
    return rd, []


def pipeline_units(path):
    """-> the units the Dispatch tick launched (every ticks.jsonl line's "launched"), or None when the file cannot be
    read or holds no tick: who launched a run is then unknown, never "nobody"."""
    try:
        f = open(path, encoding="utf-8", errors="replace")
    except OSError:
        return None
    units, ticks = set(), 0
    with f:
        for ln in f:
            try:
                t = json.loads(ln)
            except ValueError:
                continue
            if not isinstance(t, dict):
                continue
            ticks += 1
            for x in t.get("launched") or []:
                if isinstance(x, dict) and x.get("unit"):
                    units.add(x["unit"])
    return units if ticks else None


_NON_CLAUDE_PREFIXES = ("rm-codex-lane-", "rm-codex-job-", "rm-gemini-job-", "whole-job:")


def slots_line(rd, launched, max_live):
    """Who holds the Claude launch slots (RIMMANDRAKE_SHOW_SLOTS_CONDUCTOR_APART_FROM_MODS;
    RIMMANDRAKE_COUNT_ONLY_CLAUDE_RUNS_AGAINST_MOD_LIVE_CAP). max_live counts every live Claude run on an advancing
    mod, the Conductor's hand launches included, and excludes Codex-lane and Gemini runs (listed outside cap when live).
    The live runs are the reading's, the pipeline's are ticks.jsonl's; a Claude run the tick never launched is the
    Conductor's."""
    mods_rd = rd.get("mods") or {}
    lv = {m: (r or {}).get("live") for m, r in mods_rd.items()}
    bad = sorted(m for m, v in lv.items() if not isinstance(v, list))
    if bad:
        return "Slots: UNMEASURED live runs of max_live %s (cannot read %s's live runs)" % (max_live, ", ".join(bad))
    live, non_claude = [], []
    for m, v in sorted(lv.items()):
        nc_set = set((mods_rd.get(m) or {}).get("non_claude_live") or ())
        for u in v:
            if str(u).startswith(_NON_CLAUDE_PREFIXES) or u in nc_set:
                non_claude.append((m, u))
            else:
                live.append((m, u))
    head = "Slots: %d live of max_live %s (the Conductor's launches count against it)" % (len(live), max_live)
    extra = ("; outside cap (non-Claude): %d (%s)" % (
        len(non_claude), "; ".join("%s: %s" % (m, u) for m, u in non_claude))) if non_claude else ""
    if launched is None:
        return head + ": who launched them UNMEASURED (no readable tick in ticks.jsonl)" + extra
    pipe = [(m, u) for m, u in live if u in launched]
    cond = [(m, u) for m, u in live if u not in launched]
    per = {}
    for m, _ in pipe:
        per[m] = per.get(m, 0) + 1
    return "%s: %d launched by the pipeline (%s), %d by the Conductor (%s)%s" % (
        head, len(pipe), ", ".join("%s %d" % (m, n) for m, n in sorted(per.items())) or "none",
        len(cond), "; ".join("%s: %s" % (m, u) for m, u in cond) or "none", extra)


def dispatch_pipeline(now, errors):
    """Per mod, what the Dispatch tick made of it (maturation_autonomy.py, item
    RIMMANDRAKE_AUTOMATE_MATURATION_HAND_STEPS_MODS_SAT_WAITING): moving / waiting on <unit> / PAUSED <why> / OWNER
    <card>, and for how long. A stale reading says so and lists nothing as current."""
    try:
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
        import maturation_dispatch as MD  # noqa: E402
        rd, _ = read_json(os.path.join(MD.sdir(), "reading.json"))
    except Exception as e:      # noqa: BLE001
        errors.append("dispatch pipeline reading: %s: %s" % (e.__class__.__name__, str(e)))
        return []
    if not isinstance(rd, dict) or now - float(rd.get("at") or 0) > 1800:
        return []
    try:
        mx = MD.load_cfg().get("max_live", 2)
    except Exception as e:      # noqa: BLE001
        errors.append("dispatch config: %s: %s" % (e.__class__.__name__, str(e)))
        mx = UNM
    # the dispatch clone's distance from origin/main (RIMMANDRAKE_UNJAM_DISPATCH_CLONE_TWO_WRITERS_BLOCK_EACH_REBASE):
    # a clone left behind runs old code under every timer, so it leads the list
    out = [MD.clone_line(rd["clone"])] if isinstance(rd.get("clone"), dict) else []
    # the pipeline's pause leads the list (RIMMANDRAKE_ADD_PAUSE_ALL_AND_UP_NEXT_HOLD_LEAKED): why, who, until
    pz = rd.get("pipeline_pause") or {}
    out = ((["PIPELINE PAUSED: the pause state cannot be read (%s); nothing starts" % pz["error"]] if pz.get("error")
            else []) + (["PIPELINE PAUSED (all): %s" % pz["all"]] if pz.get("all") else [])
           + ["PAUSED %s: %s" % (m, t) for m, t in sorted((pz.get("mods") or {}).items())]
           + [str(x) for x in pz.get("said") or []] + out)
    out.append(slots_line(rd, pipeline_units(os.path.join(MD.sdir(), "ticks.jsonl")), mx))
    for mod, r in sorted((rd.get("mods") or {}).items()):
        if r.get("status"):
            out.append("%s: %s (%s min)%s" % (mod, r["status"], r.get("for_min", "?"),
                                              " STALLED" if mod in (rd.get("stalled") or []) else ""))
    return out


def gather(root, live=True, tick=False, readonly=False):
    """-> the page's facts. tick: only the facts the Dispatch tick's decisions read (maturation_dispatch.gather reads
    each mod's name, runs and boxes): the page's other sections are not gathered (_gather_tick)."""
    import waiting_starts
    _READERS.pop("src", None)     # stores belong to this gather, shared by its mods only
    if tick:
        with maturation_read_cache.reading():
            return _gather_tick(root, live)
    if live:
        with nullcontext() if readonly else maturation_read_cache.reading():
            data = _gather(root, live, readonly=readonly)
        data["waiting_starts_line"] = waiting_starts.status_line()
    else:
        data = _gather(root, live)
        data["waiting_starts_line"] = "Oldest waiting design and review: UNMEASURED (--no-live)"
    return data


def _page_build_provider():
    """-> (raw_value_or_UNM, display_word): Stage 3 build provider from the control store (mod_pipeline.build_provider)."""
    try:
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
        import maturation_dispatch as MD  # noqa: E402
        ans = MD.read_build_provider()
        if not ans.ok:
            return UNM, "UNMEASURED (%s)" % ans.cause
        raw = ans.value if ans.kind == "value" else None
        if isinstance(raw, dict):
            summary = ", ".join("%s=%s" % kv for kv in sorted(raw.items()))
            return raw, summary or MD.build_provider({"build_provider": raw})
        return raw, MD.build_provider({"build_provider": raw})
    except Exception as exc:  # noqa: BLE001 - unreadable provider is named, never crashes the page
        return UNM, "UNMEASURED (%s: %s)" % (type(exc).__name__, exc)


def _page_steward_provider():
    """-> (raw_value_or_UNM, display_word): steward/repair/fix provider from the control store (mod_pipeline.steward_provider)."""
    try:
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
        import maturation_dispatch as MD  # noqa: E402
        ans = MD.read_steward_provider()
        if not ans.ok:
            return UNM, "UNMEASURED (%s)" % ans.cause
        raw = ans.value if ans.kind == "value" else None
        if isinstance(raw, dict):
            summary = ", ".join("%s=%s" % kv for kv in sorted(raw.items()))
            return raw, summary or MD.steward_provider({"steward_provider": raw})
        return raw, MD.steward_provider({"steward_provider": raw})
    except Exception as exc:  # noqa: BLE001 - unreadable provider is named, never crashes the page
        return UNM, "UNMEASURED (%s: %s)" % (type(exc).__name__, exc)


def _page_blind_provider():
    """-> (raw_value_or_UNM, display_word): blind cycle provider from the control store (mod_pipeline.blind_provider)."""
    try:
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
        import maturation_dispatch as MD  # noqa: E402
        ans = MD.read_blind_provider()
        if not ans.ok:
            return UNM, "UNMEASURED (%s)" % ans.cause
        raw = ans.value if ans.kind == "value" else None
        if isinstance(raw, dict):
            summary = ", ".join("%s=%s" % kv for kv in sorted(raw.items()))
            return raw, summary or MD.blind_provider({"blind_provider": raw})
        return raw, MD.blind_provider({"blind_provider": raw})
    except Exception as exc:  # noqa: BLE001 - unreadable provider is named, never crashes the page
        return UNM, "UNMEASURED (%s: %s)" % (type(exc).__name__, exc)


def _page_in_game_provider():
    """-> (raw_value_or_UNM, display_word): in-game visit provider from the control store (mod_pipeline.in_game_provider)."""
    try:
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
        import maturation_dispatch as MD  # noqa: E402
        ans = MD.read_in_game_provider()
        if not ans.ok:
            return UNM, "UNMEASURED (%s)" % ans.cause
        raw = ans.value if ans.kind == "value" else None
        if isinstance(raw, dict):
            summary = ", ".join("%s=%s" % kv for kv in sorted(raw.items()))
            return raw, summary or MD.in_game_provider({"in_game_provider": raw})
        return raw, MD.in_game_provider({"in_game_provider": raw})
    except Exception as exc:  # noqa: BLE001 - unreadable provider is named, never crashes the page
        return UNM, "UNMEASURED (%s: %s)" % (type(exc).__name__, exc)


def _gather_tick(root, live):
    """-> {"mods": [mod]} with each mod's name, runs and boxes made as _gather makes them, and none of the page's other
    sections: held statements, the owner's queue and view, the trend, the restricted section, the non-mod section, the
    reactions, the bundles, the door time, the concepts and the convergence (42 s of a 107 s dry tick on Archmagi,
    2026-12-11; design/specs/2026-12-11-dispatch-tick-reads/boundary.md, tick-gathers-what-it-decides-on)."""
    names = DESIGNER_STEPS
    croot = os.path.join(root, "design", "concepts")
    try:
        folders = sorted(f for f in os.listdir(croot) if not f.startswith("_") and os.path.isdir(os.path.join(croot, f)))
    except OSError:
        folders = []
    versioned = [f for f in folders if os.path.exists(os.path.join(croot, f, "version", "VERSION.json"))
                 or read_json(os.path.join(croot, f, "stage.json"))[0] is not None]
    mods = [read_mod(root, f, names, live, tick=True) for f in versioned]
    lf = live_facts(versioned, tick=True) if live else {"records": None, "notes": None, "errors": []}
    now = time_now()
    whole_all = []
    if live:
        try:
            sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
            import whole_jobs  # noqa: E402
            whole_all, _ = whole_jobs.fleet_runs(since=now - (MT.HOURS + 1) * 3600)
        except (OSError, ValueError):
            whole_all = []
    journals = {m["name"]: m.pop("_journal") for m in mods}
    mod_records = None if lf["records"] is None else (list(lf["records"]) + list(whole_all))
    runs = None if mod_records is None else runs_for_mods(versioned, mod_records, lf["notes"], journals, now,
                                                          titles=lf.get("titles"))
    endings = ending_notes(lf["notes"])
    interventions = {}
    for e in lf["notes"] or []:
        if "CONDUCTOR INTERVENED" in str(e.get("text") or "").upper():
            item = e.get("id")
            mod = item_mod(item, versioned, (lf.get("titles") or {}).get(item))
            if mod is not None:
                interventions.setdefault(mod, []).append(e)
    for m in mods:
        m["runs"] = UNM if runs is None else runs.get(m["name"], [])
        for e in interventions.get(m["name"], []):
            g, b = parse_interventions(e.get("text"), "ledger note on %s" % e.get("id"))
            m["ivs"] += g
            m["iv_bad"] += b
        m["boxes"] = stage_boxes(m, m["runs"], m["ivs"], m["column"])
        if isinstance(m["runs"], list):
            if lf["notes"] is None:
                for r in m["runs"]:
                    r["last"] = UNM
            else:
                last_words(m["runs"], endings)
    return {"mods": mods, "errors": lf["errors"], "now": now, "records_raw": lf.get("records_raw")}


def _gather(root, live, *, readonly=False):
    names = designer_names()
    croot = os.path.join(root, "design", "concepts")
    try:
        folders = sorted(f for f in os.listdir(croot) if not f.startswith("_") and os.path.isdir(os.path.join(croot, f)))
    except OSError:
        folders = []
    # RIMMANDRAKE_SHOW_VERSIONLESS_MOD_GRAFFITI_ON_MAP: a readable Designer record (stage.json) puts a mod on the map even
    # while no Design Version is named; a folder with neither stays in the plain list
    versioned = [f for f in folders if os.path.exists(os.path.join(croot, f, "version", "VERSION.json"))
                 or read_json(os.path.join(croot, f, "stage.json"))[0] is not None]
    others = [f for f in folders if f not in versioned]
    mods = [read_mod(root, f, names, live) for f in versioned]
    held = held_statements(root, versioned)
    lf = live_facts(versioned, readonly=readonly) if live else {"intake": UNM, "questions": None, "records": None, "notes": None,
                                             "errors": ["live reads off (--no-live)"]}
    now = time_now()
    bp_raw, bp_word = _page_build_provider()
    sp_raw, sp_word = _page_steward_provider()
    blp_raw, blp_word = _page_blind_provider()
    igp_raw, igp_word = _page_in_game_provider()
    whole_all, whole_errs = [], {}
    if live:
        try:
            sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
            import whole_jobs  # noqa: E402
            whole_all, whole_errs = whole_jobs.fleet_runs(since=now - (MT.HOURS + 1) * 3600)
        except (OSError, ValueError) as exc:
            whole_errs = {"fleet": str(exc)}
    journals = {m["name"]: m.pop("_journal") for m in mods}
    mod_records = None if lf["records"] is None else (list(lf["records"]) + list(whole_all))
    runs = None if mod_records is None else runs_for_mods(versioned, mod_records, lf["notes"], journals, now,
                                                          titles=lf.get("titles"))
    endings = ending_notes(lf["notes"])
    interventions = {}
    for e in lf["notes"] or []:    # the journal line form is also used in ledger notes
        if "CONDUCTOR INTERVENED" in str(e.get("text") or "").upper():
            item = e.get("id")
            mod = item_mod(item, versioned, (lf.get("titles") or {}).get(item))
            if mod is not None:
                interventions.setdefault(mod, []).append(e)
    for m in mods:
        m["held_statements"] = held["per_mod"].get(m["name"], UNM)
        if m["held_statements"] == UNM and m["table"] and isinstance(m["table"].get("held"), int):
            m["held_statements"] = m["table"]["held"]
        m["his"] = his_questions_for(m["name"], lf["questions"])
        m["runs"] = UNM if runs is None else runs.get(m["name"], [])
        for e in interventions.get(m["name"], []):
            g, b = parse_interventions(e.get("text"), "ledger note on %s" % e.get("id"))
            m["ivs"] += g
            m["iv_bad"] += b
        m["boxes"] = stage_boxes(m, m["runs"], m["ivs"], m["column"])
        m["visit_head"] = visit_head(root, m["name"], m["runs"], now)
        if isinstance(m["runs"], list):
            if lf["notes"] is None:
                for r in m["runs"]:
                    r["last"] = UNM
            else:
                last_words(m["runs"], endings)
        m["status"], m["status_what"] = badge_of(m)
        if bp_raw == UNM:
            m["build_provider"] = UNM
        else:
            import maturation_dispatch as MD  # noqa: E402
            m["build_provider"] = MD.build_provider({"build_provider": bp_raw}, m["name"])
        if sp_raw == UNM:
            m["steward_provider"] = UNM
        else:
            import maturation_dispatch as MD  # noqa: E402
            m["steward_provider"] = MD.steward_provider({"steward_provider": sp_raw}, m["name"])
        if blp_raw == UNM:
            m["blind_provider"] = UNM
        else:
            import maturation_dispatch as MD  # noqa: E402
            m["blind_provider"] = MD.blind_provider({"blind_provider": blp_raw}, m["name"])
        if igp_raw == UNM:
            m["in_game_provider"] = UNM
        else:
            import maturation_dispatch as MD  # noqa: E402
            m["in_game_provider"] = MD.in_game_provider({"in_game_provider": igp_raw}, m["name"])
    order = {c: i for i, c in enumerate(COLUMNS)}
    mods.sort(key=lambda m: (m["held"], -order.get(m["column"], -1), m["label"].lower()))
    other = []
    for f in others:
        has = sorted(os.listdir(os.path.join(croot, f)))
        other.append({"name": f, "files": has})
    rd, stale = read_dispatch(now, lf["errors"]) if live else (None, [])
    needs = reactions(mods, now, rd, owed=list(lf.get("owed") or []), closed=lf.get("closed"), stale=stale,
                      view=lf.get("view"))
    for m in mods:      # what left the list stays on the mod's card (needs-conductor page)
        m["records"] = needs["records"].get(m["name"], [])
        m["unread"] = list(m.get("unread") or []) + [
            "an intervention line the page cannot read (%s): %s" % (x["source"], x["line"]) for x in m.get("iv_bad") or []]
    lf["errors"] += needs["defects"]
    if live:
        needs["pipeline"] = dispatch_pipeline(now, lf["errors"])
    # the pipeline for work that is not mod work (design/specs/2026-11-22-non-mod-pipeline-section/boundary.md)
    nm_stores = (MNM.read_stores(lf, versioned) if live else MNM.off_stores("live reads off (--no-live)"))
    import list_pipeline as LP  # noqa: E402  the Workshop Pipeline's one stage rule, the one list_dispatch's tick calls
    _lane = (nm_stores or {}).get("lane") if isinstance(nm_stores, dict) else None
    tr = trend(lf, versioned, now, live, lane_rows=(_lane.get("items") or {}) if isinstance(_lane, dict) else None,
               whole_reading=(whole_all, whole_errs) if live else None)
    nm_stores["whole_live"] = tr["whole_live"]
    nm_stores["whole_errors"] = tr["whole_errors"]
    if nm_stores.get("records") is not None:
        nm_stores["records"] = nm_stores["records"] + tr["whole_live"]
    nonmod = MNM.safe_section(nm_stores, now, spend=read_spend, stage=lambda item, t: LP.stage_of(item, t))
    if tr.get("state") == "ok":     # the trend headline leads with what is ready (headline-never-reads-as-ready)
        tr["ready"] = MNM.ready_word(nonmod)
    # every switch, hold, pause and narrowed setting now (design/specs/2026-11-29-restricted-now-section/boundary.md)
    restricted = (MR.section(MR.read_all(MR.default_ctx(now, items=lf.get("_items"))), now) if live
                  else MR.off_section("live reads off (--no-live)"))
    return {"mods": mods, "others": other, "held": held, "needs": needs, "now": now, "nonmod": nonmod,
            "restricted": restricted,
            "build_provider": bp_word,
            "steward_provider": sp_word,
            "blind_provider": blp_word,
            "in_game_provider": igp_word,
            "door_time": door_time(root),
            "bundles": bundle_page(now), "monitor": monitor_page(),
            "offs": offs_page(lf.get("_items"), now=now) if live else None,
            "trend": tr,
            "view": lf.get("view"),
            "intake": {"count": lf["intake"], "questions_total": UNM if lf["questions"] is None else len(lf["questions"])},
            "concepts": read_concepts(root),
            "errors": lf["errors"], "convergence": convergence(root, lf["errors"])}


CONCEPTS_REL = os.path.join("design", "pre_design_concepts")
CONCEPTS_NATIVE = "D:\\Luke\\dev\\RimMandrake\\design\\pre_design_concepts\\"


def read_concepts(root):
    """pre_design_concepts' reading of the Pre-Design Concepts store (design/specs/2026-11-26-pre-design-concepts/
    boundary.md); a reader that fails reads UNMEASURED, named."""
    try:
        sys.path.insert(0, HERE)
        import pre_design_concepts as PDC  # noqa: E402
        return PDC.read_store(os.path.join(root, CONCEPTS_REL))
    except Exception as e:      # noqa: BLE001  the page still builds; the line says what failed
        return {"count": UNM, "names": [], "concepts": [], "faults": [], "gone": [],
                "why": "the reader failed: %s: %s" % (e.__class__.__name__, e)}


def concepts_line(d):
    """One line: the count of pre-design concepts that wait, and each plain name; UNMEASURED with its cause."""
    i = d.get("concepts") or {"count": UNM, "why": "not gathered"}
    if i["count"] == UNM:
        return "Pre-design concepts: UNMEASURED \u00b7 %s." % i["why"]
    if not i["count"]:
        return "Pre-design concepts: 0. (`%s`)" % CONCEPTS_NATIVE
    return "Pre-design concepts: %d \u00b7 %s (`%s`)" % (i["count"], ", ".join(i["names"]), CONCEPTS_NATIVE)


def trend(lf, mods, now, live, lane_rows=None, whole_reading=None):
    """maturation_trend's reading of tickets by hour (design/specs/2026-11-23-ticket-trend-graph/boundary.md). lane_rows:
    the lane tick's rows that the non-mod block reads (its `lane` store), or None when not read."""
    recs = lf.get("records")
    whole, errors = [], {}
    if live:
        if whole_reading is not None:
            whole, errors = whole_reading
        else:
            import whole_jobs
            try:
                whole, errors = whole_jobs.fleet_runs(since=now - (MT.HOURS + 1) * 3600)
            except (OSError, ValueError) as exc:
                errors = {"fleet": str(exc)}
        lf["errors"].extend(f"whole jobs on {host}: COULD NOT LOOK ({why})" for host, why in errors.items())
    run_mods, lane = MNM.run_mods_of(recs), MNM.lane_items_of(recs, mods)
    cause = "live reads off (--no-live)" if not live else next(
        (e for e in lf.get("errors") or [] if e.startswith("ledger")), "the ledger was not read")
    reading = MT.safe(lf.get("_evs"), now, mods, lambda i, t, m, r: MNM.classify(i, t, m, r, lane), run_mods,
                      None if recs is None else recs + whole, MNM.is_live, cause=cause,
                      classify_item=MNM.page_classifier(mods, run_mods, lane, MNM.lane_launched_of(recs)),
                      lane_rows=lane_rows)
    reading["whole_live"] = [r for r in whole if r["status"] == "running"]
    reading["whole_errors"] = errors
    return reading


def convergence(root, errors):
    """RIMMANDRAKE_MEASURE_MATURATION_CONVERGENCE_PER_ROUND: maturation_convergence.py's reading, or None (in errors)."""
    try:
        import maturation_convergence as MC  # noqa: E402
        return MC.read_all(root)
    except Exception as e:      # noqa: BLE001
        errors.append("convergence: %s: %s" % (e.__class__.__name__, str(e)))
        return None


def convergence_md(d):
    """The Convergence section (markdown lines); the words and the rule are maturation_convergence.py's."""
    c = d.get("convergence")
    if not c:
        return []
    import maturation_convergence as MC  # noqa: E402
    return (["## Convergence by round", "", "Per mod and judging stage, read from the records on disk by `%s`: %s. "
             "A round with no readable record is UNMEASURED, never a number." % (MC.SOURCE, c["rule"]), ""]
            + MC.markdown(c) + [""])


def convergence_html(d):
    c = d.get("convergence")
    if not c:
        return ""
    import maturation_convergence as MC  # noqa: E402
    rows = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % esc(x) for x in r) for r in MC.table_rows(c))
    return ("<h2>Convergence by round</h2><p class='m'>Per mod and judging stage, read from the records on disk by "
            "<code>%s</code>: %s. A round with no readable record is UNMEASURED, never a number.</p><table><tr>%s</tr>%s"
            "</table>" % (esc(MC.SOURCE), esc(c["rule"]), "".join("<th>%s</th>" % esc(h) for h in MC.HEAD), rows))


# ---- the picture -------------------------------------------------------------------------------------------------

W = 1040
LBL_X, COL_X0, COL_X1 = 14, 268, 1028
COLW = (COL_X1 - COL_X0) / len(COLUMNS)


def esc(s):
    return html.escape(str(s), quote=True)


def t_(x, y, s, size=11, fill=TEXT, weight=None, anchor=None, italic=False):
    a = ' font-weight="%s"' % weight if weight else ""
    a += ' text-anchor="%s"' % anchor if anchor else ""
    a += ' font-style="italic"' if italic else ""
    return '<text x="%.1f" y="%.1f" font-size="%s" fill="%s"%s>%s</text>' % (x, y, size, fill, a, esc(s))


def clip(s, n):
    s = str(s)
    return s if len(s) <= n else s[:n - 1].rstrip(" ,;:") + "…"


def chip_fill(status):
    f = STATUS[status][0]
    return "url(#mnHatch)" if f == "hatch" else f


def picture(d):
    mods = d["mods"]
    row_h, top = 78, 150
    rows_h = [44 if folded(m) else row_h for m in mods]        # a held or off mod rests: one short row
    h = top + 56 + sum(rows_h) + 34
    p = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="100%%" role="img" aria-label="%s" '
         'style="max-width:%dpx;font-family:%s">' % (W, h, esc(aria(d)), W, FONT)]
    p.append('<defs><pattern id="mnHatch" patternUnits="userSpaceOnUse" width="7" height="7" '
             'patternTransform="rotate(45)"><rect width="7" height="7" fill="#2c241c"/><rect width="2.5" height="7" '
             'fill="#8f8470"/></pattern></defs>')
    p.append('<rect width="%d" height="%d" rx="10" fill="%s"/>' % (W, h, BG))
    # floating above
    p.append('<rect x="12" y="10" width="%d" height="26" rx="6" fill="%s" stroke="%s"/>' % (W - 24, CARD, EDGE))
    p.append(t_(24, 27, "FLOATING ABOVE, THE WHOLE TIME", 10.5, DIM, 700))
    for x, a, b in ((236, "OPERATIONS", "system health"), (460, "DISPATCH", "games and builders"),
                    (700, "STEWARD", "the Conductor, always")):
        p.append(t_(x, 27, a, 11, TEXT, 700) + t_(x + 10 + len(a) * 7.8, 27, b, 10.5, DIM))
    # legend
    x = 14
    for k in ("helper", "waiting", "rests", "held"):
        p.append('<rect x="%d" y="46" width="12" height="12" rx="2" fill="%s"/>' % (x, chip_fill(k)))
        p.append(t_(x + 17, 56.5, STATUS[k][3], 10.5, DIM))
        x += 30 + len(STATUS[k][3]) * 5.6
    p.append('<rect x="%d" y="46" width="12" height="12" rx="2" fill="none" stroke="%s" stroke-dasharray="3 2"/>' % (x, TEXT))
    p.append(t_(x + 17, 56.5, "at the stage's door", 10.5, DIM))
    x += 30 + 20 * 5.6
    p.append('<rect x="%d" y="46" width="12" height="12" rx="2" fill="%s"/>' % (x, DONE))
    p.append(t_(x + 17, 56.5, "stage behind it", 10.5, DIM))
    x += 30 + 15 * 5.6
    p.append(t_(x, 56.5, "⚑ his questions   ⚠ files disagree", 10.5, ALERT, 600))
    p.append(arrow_mark(14, 64) + t_(32, 74.5, "the Conductor stepped in at this stage (count beside it)", 10.5, YELLOW, 700))
    p.append(t_(390, 74.5, "×N  helper launches at the stage (cycled when N > 1)", 10.5, TEXT, 700))
    p.append(t_(700, 74.5, "●  a run is live on it now", 10.5, STATUS["helper"][0], 700))
    p.append(t_(880, 74.5, "HELD  a hold stands", 10.5, YELLOW, 700))
    # column heads with arrows
    for i, c in enumerate(COLUMNS):
        cx = COL_X0 + i * COLW
        p.append('<rect x="%.1f" y="88" width="%.1f" height="52" rx="6" fill="%s"/>' % (cx + 2, COLW - 4, CARD))
        p.append(t_(cx + COLW / 2, 108, COL_NUM[c], 15, TEXT, 800, "middle"))
        p.append(t_(cx + COLW / 2, 122, COL_NAME[c], 11, TEXT, 600, "middle"))
        p.append(t_(cx + COLW / 2, 134.5, clip(COL_LONG[c], 18), 10.5, FAINT, None, "middle"))
        if i:
            p.append('<path d="M%.1f 110 l4 4 l-4 4" stroke="%s" stroke-width="1.5" fill="none"/>' % (cx - 2, DIM))
    p.append(t_(LBL_X, 110, "MOD", 10.5, DIM, 700))
    p.append(t_(LBL_X, 124, "Design Version, state", 10.5, FAINT))
    # intake row
    y = top
    ic = d["intake"]["count"]
    p.append('<rect x="12" y="%d" width="%d" height="46" rx="6" fill="%s"/>' % (y, W - 24, CARD))
    p.append(t_(LBL_X + 4, y + 19, "Waiting to enter", 12, TEXT, 700))
    p.append(t_(LBL_X + 4, y + 35, "first-touch mods, no Designer pass", 10.5, DIM))
    p.append(t_(COL_X0 + COLW / 2, y + 30, ic, 20 if ic != UNM else 10.5, TEXT if ic != UNM else ALERT, 800, "middle"))
    p.append(t_(COL_X0 + COLW + 10, y + 19, "%s mods have a first-touch Designer item open and no Designer pass yet "
                "(owner_queue.py)." % ic, 11, TEXT))
    p.append(t_(COL_X0 + COLW + 10, y + 35, clip(concepts_line(d).split(" (`")[0], 120), 10.5,
                ALERT if (d.get("concepts") or {}).get("count", UNM) == UNM else DIM))
    # mod rows
    y = top + 56
    for m, rh in zip(mods, rows_h):
        p.append(mod_row(m, y, rh))
        y += rh
    p.append(t_(LBL_X, h - 14, "Stage from each mod's stage record, else its journal (\"Stage now\"); with neither, a locked version waits "
                "at Stage 2's door. Designer step is stage.json's own inner step inside Stage 1.", 10.5, FAINT))
    p.append("</svg>")
    return "".join(p)


def aria(d):
    return "; ".join("%s %s %s" % (m["label"], m["version"], where_word(m)) for m in d["mods"])


def where_word(m):
    c = m["column"]
    if c == UNM:
        return "stage UNMEASURED"
    base = "Intake" if c == "intake" else ("Passed" if c == "passed" else "Stage %s %s" % (c, COL_NAME[c]))
    if c == "8":
        base = "Stage 8 " + (WALK_READY_WORDS if walk_ready(m) else WALK_CHECK_WORDS)
    return ("at the door of " + base) if m["at_door"] else ("held at " + base if m["held"] else base)


def arrow_mark(x, y, n=None):
    """The yellow arrow: a right-pointing block arrow 14 px wide whose tip touches x+14, top at y."""
    s = ('<path d="M%.1f %.1f h7 v-3.5 l7 7.5 l-7 7.5 v-3.5 h-7 z" fill="%s" stroke="%s" stroke-width=".8"/>'
         % (x, y + 4, YELLOW, INK, ))
    if n and n > 1:
        s += t_(x + 16, y + 10.5, str(n), 10.5, YELLOW, 800)
    return s


def mod_row(m, y, row_h):
    p = ['<line x1="12" y1="%d" x2="%d" y2="%d" stroke="#332a20"/>' % (y + row_h - 3, W - 12, y + row_h - 3)]
    flag = ""
    if m["disagree"]:
        flag += " ⚠"
    his = m["his"]
    if isinstance(his, list) and his:
        flag += " ⚑%d" % len(his)
    badge = level_badge(m.get("level"))
    title_text = "%s %s" % (badge, m["label"])
    p.append('<text x="%.1f" y="%.1f" font-size="%s" fill="%s" font-weight="700"><title>%s</title>%s</text>'
             % (LBL_X + 4, y + 20, 12 if badge == LEVEL_UNREAD else 13.5, TEXT,
                esc(level_hover(m.get("level"))), esc(title_text)))
    if flag:
        p.append(t_(COL_X0 - 8, y + 35 if row_h < 60 else y + 36, flag.strip(), 11.5, ALERT, 700, "end"))
    st = m["state"]
    st = "locked" if st.startswith("locked") else ("not started" if st.lower().startswith("not started") else st)
    short = row_h < 60
    p.append(t_(LBL_X + 4, y + 35 if short else y + 36, clip(waits_text(m), 36) if short else "no Design Version yet" if m["versionless"]
                else "%s · %s · %s" % (m["version"], clip(st, 14), m.get("stops") or "stops UNMEASURED"), 11, DIM))
    cur = COLUMNS.index(m["column"]) if m["column"] in COLUMNS else None
    for i, c in enumerate(COLUMNS):
        cx = COL_X0 + i * COLW + 4
        w = COLW - 8
        if cur is None:
            p.append('<rect x="%.1f" y="%d" width="%.1f" height="22" rx="4" fill="url(#mnHatch)" opacity=".5"/>' % (cx, y + 8, w))
            continue
        before = i < cur
        if i == cur:
            fill = chip_fill(m["status"])
            ink = STATUS[m["status"]][1]
            dash = ' stroke="%s" stroke-width="1.5" stroke-dasharray="4 3"' % TEXT if m["at_door"] else ""
            p.append('<rect x="%.1f" y="%d" width="%.1f" height="22" rx="5" fill="%s"%s/>' % (cx, y + 8, w, fill, dash))
            word = "at the door" if m["at_door"] else status_word(m, short=True)
            if m["at_door"] and m["status"] == "helper":
                word = "door, run"
            p.append(t_(cx + w / 2, y + 23, word, 10.5, ink, 700, "middle"))
        elif before:
            p.append('<rect x="%.1f" y="%d" width="%.1f" height="22" rx="4" fill="%s"/>' % (cx, y + 8, w, DONE))
            p.append(t_(cx + w / 2, y + 23, "✓", 11, "#cfe09a", 700, "middle"))
        else:
            p.append('<rect x="%.1f" y="%d" width="%.1f" height="22" rx="4" fill="none" stroke="%s"/>' % (cx, y + 8, w, EDGE))
        x = None if short else (m.get("boxes") or {}).get(c)
        if x:
            ivs = [i for i in x["ivs"] if not i.get("derived")]
            notes = []
            if x["held"]:
                notes.append(("HELD", YELLOW))
            if x["cycled"] > 1:
                notes.append(("×%d" % x["cycled"], YELLOW if x["cycled"] >= CYCLE_ALARM else TEXT))
            elif x["cycled"] == 1:
                notes.append(("×1", DIM))
            if any(r["live"] for r in x["runs"] + x["unplaced_live"]):
                notes.append(("●", STATUS["helper"][0]))
            if ivs or x["cycled"] > 1:
                p.append(arrow_mark(cx - 2, y + 33, len(ivs) + max(0, x["cycled"] - 1)))
            tx = cx + (24 if (ivs or x["cycled"] > 1) else 2)
            for word, col in notes:
                p.append(t_(tx, y + 44, word, 10, col, 700))
                tx += len(word) * 6 + 6
    pending = m["column"] == "8" and not walk_ready(m)      # the row's own words: no new line under the chips
    if short:
        if pending:
            p.append(t_(COL_X0 + 6, y + 35, WALK_CHECK_WORDS, 10.5, DIM))
        return "".join(p)
    line = (WALK_CHECK_WORDS + " · " if pending else "") + "waits on: " + waits_text(m)
    p.append(t_(COL_X0 + 6, y + 64, clip(line, 128), 10.5, ALERT if str(m["waits_on"]).startswith(UNM) else DIM))
    return "".join(p)


# ---- the cards ---------------------------------------------------------------------------------------------------

def chip(word, bg, fg=INK):
    return ('<span style="background:%s;color:%s;padding:1px 8px;border-radius:4px;font-weight:600;white-space:nowrap;'
            'font-size:12px">%s</span>' % (bg, fg, esc(word)))


def val(v):
    if v == UNM or v is None:
        return '<b style="color:%s">UNMEASURED</b>' % ALERT
    return esc(v)


def row(k, v_html):
    return ('<div style="display:flex;gap:10px;padding:3px 0;border-top:1px solid #332a20"><div style="flex:0 0 150px;'
            'color:%s;font-size:12px;padding-top:1px">%s</div><div style="flex:1">%s</div></div>' % (DIM, esc(k), v_html))


def strip_html(m):
    cells = []
    cur = COLUMNS.index(m["column"]) if m["column"] in COLUMNS else None
    for i, c in enumerate(COLUMNS):
        if cur is None:
            bg, fg, word = "#2c241c", DIM, COL_NUM[c]
        elif i == cur:
            f = STATUS[m["status"]][0]
            bg = "repeating-linear-gradient(45deg,#2c241c 0 4px,#8f8470 4px 6px)" if f == "hatch" else f
            fg, word = STATUS[m["status"]][1], COL_NUM[c]
        elif i < cur:
            bg, fg, word = DONE, "#cfe09a", COL_NUM[c]
        else:
            bg, fg, word = "transparent", FAINT, COL_NUM[c]
        border = "1px dashed %s" % TEXT if (i == cur and m["at_door"]) else "1px solid %s" % (EDGE if bg == "transparent" else bg if not bg.startswith("repeat") else EDGE)
        cells.append('<span title="%s" style="flex:1;text-align:center;background:%s;color:%s;border:%s;border-radius:3px;'
                     'font-size:11px;font-weight:700;padding:1px 0">%s</span>' % (esc(COL_NAME[c]), bg, fg, border, esc(word)))
    return '<div style="display:flex;gap:3px;margin:6px 0 8px">%s</div>' % "".join(cells)


def card(m):
    fill, ink, _w, _ = STATUS[m["status"]]
    word = status_word(m)
    head = ['<span style="font-size:18px;font-weight:800"><span title="%s" style="font-weight:400;margin-right:6px">%s</span> %s</span>'
            % (esc(level_hover(m.get("level"))), esc(level_badge(m.get("level"))), esc(m["label"])),
            chip("no Design Version named yet" if m["versionless"] else
                 (m["version"] if m["version"] != UNM else "version UNMEASURED"), "#e6dcc8"),
            chip(where_word(m), "#e0803a"),
            chip(word, fill if fill != "hatch" else "#8f8470", ink if fill != "hatch" else TEXT)]
    if m["disagree"]:
        head.append(chip("⚠ files disagree", ALERT))
    his = m["his"]
    if isinstance(his, list) and his:
        head.append(chip("⚑ needs you: %d" % len(his), ALERT))
    rows = []
    rows.append(row("Waits on", val(waits_text(m))))
    if his == UNM:
        needs = val(UNM) + " (the ledger was not read)"
    elif his:
        needs = "<br>".join("<b>%s</b>: %s" % (esc(x["item"]), esc(clip(x["q"], 220))) for x in his)
    else:
        needs = "nothing on his list names this mod"
    if walk_ready(m):
        needs = "<b>Your walk</b>: the walk is ready for you" + ("" if not his or his == UNM else "<br>" + needs)
    elif m["column"] == "8" and not his:
        needs += "; not yet for you: the pipeline checks the walk first"
    if m["questions"]:
        needs += '<br><span style="color:%s">journal:</span> %s' % (DIM, esc(clip(m["questions"], 220)))
    rows.append(row("Needs you", needs))
    rows.append(row("Next", val(m["next"])))
    stage = "%s <span style='color:%s'>(from the %s)</span>" % (esc(m["stage_text"]) if m["stage_text"] != UNM else val(UNM),
                                                             DIM, esc(m["stage_from"]))
    rows.append(row("Stage", stage))
    st = m["state"]
    if m["versionless"]:
        rows.append(row("Design Version", "no Design Version named yet" + (
            "; the Designer tree is locked, and the lock is the owner's to give" if m["owner_lock"] else "")))
    else:
      rows.append(row("Design Version", "%s, %s%s" % (val(m["version"]), val(st),
                                                    ("<br><span style='color:%s'>scope: %s</span>" % (DIM, esc(m["scope"])))
                                                    if m["scope"] else "")))
    if m["designer_step"] == UNM:
        dsg = val(UNM)
    else:
        dsg = "step %s %s, status %s" % (m["designer_step"], esc(m["designer_step_name"]), val(m["designer_status"]))
        if m["designer_why"]:
            dsg += "<br><span style='color:%s'>%s</span>" % (DIM, esc(clip(m["designer_why"], 200)))
    rows.append(row("Designer record", dsg))
    bars = "%s bars; %s met by the last judge; %s judge rounds" % (val(m["bars_total"]), val(m["bars_met"]),
                                                                   val(m["judge_rounds"]))
    t = m["table"]
    if t:
        if "bars" in t:
            pa = ", ".join("Stage %s: %d" % (k, n) for k, n in sorted(t["proves_at"].items()))
            bars += ("<br>test table (%s): %s bars; %s with a test runnable today; %s with every deciding test runnable; "
                     "%s green offline today<br>prove at: %s" % (esc(t["version"]), t["bars"],
                                                                 val(t["any_test_runnable_today"]),
                                                                 val(t["every_decider_runnable_today"]),
                                                                 val(t["offline_green_today"]), esc(pa) or val(UNM)))
        else:
            bars += "<br>test table: its bars list could not be read: " + val(UNM)
    else:
        bars += "<br>test table: none yet (<code>version/test_table.json</code>)"
    rows.append(row("Bars", bars))
    tok = val(tokens_word(m["tokens"]) if m["tokens"] != UNM else UNM)
    if m["tokens"] != UNM and isinstance(m["estimates"], int) and m["estimates"]:
        tok += " charged, %s of it estimates" % esc(tokens_word(m["estimates"]))
    elif m["tokens"] != UNM:
        tok += " charged"
    rows.append(row("Tokens so far", tok + " <span style='color:%s'>(Designer record; pipeline stages not yet costed)</span>" % DIM))
    rows.append(row("Held look statements", val(m["held_statements"])))
    if m["runs"] == UNM:
        runs = val(UNM)
    elif any(r["live"] for r in m["runs"]):
        runs = "<br>".join("%s run on <b>%s</b>, since %s (unit <code>%s</code>)" % (
            esc(r["model"]), esc(r["item"]), esc(r["start"]), esc(r["unit"])) for r in m["runs"] if r["live"])
    else:
        runs = "no helper run is going"
    rows.append(row("Helper now", runs))
    if m.get("build_provider"):
        rows.append(row("Build provider", val(m["build_provider"])))
    if m.get("steward_provider"):
        rows.append(row("Steward provider", val(m["steward_provider"])))
    if m.get("blind_provider"):
        rows.append(row("Blind provider", val(m["blind_provider"])))
    if m.get("in_game_provider"):
        rows.append(row("In-game provider", val(m["in_game_provider"])))
    lm = val(m["last_move"]) if m["last_move"] == UNM else "%s <span style='color:%s'>%s</span>" % (
        esc(m["last_move"]), DIM, esc(clip(m["last_move_what"], 160)))
    rows.append(row("Last movement", lm))
    if m["disagree"]:
        rows.append(row("Files disagree", "<br>".join('<span style="color:%s">⚠ %s</span>' % (ALERT, esc(x))
                                                      for x in m["disagree"])))
    hist = history_rows(m)
    for head_word in ("Runs on no stage", "Records (not needs)"):
        mine = [x[len(head_word) + 2:] for x in hist if x.startswith(head_word + ": ")]
        if mine:
            rows.append(row(head_word, '<span style="color:%s">%s</span>' % (DIM, "<br>".join(esc(x) for x in mine))))
    if m["unread"]:
        rows.append(row("Could not read", "<br>".join(esc(x) for x in m["unread"])))
    if m["files"]:
        rows.append(row("Files", '<span style="font-size:11px;color:%s">%s</span>' % (
            DIM, "<br>".join(esc(NATIVE_REPO + "\\" + f.replace("/", "\\")) for f in m["files"]))))
    return ('<div data-mod="%s" style="background:%s;color:%s;border:1px solid %s;border-left:5px solid %s;'
            'border-radius:10px;padding:10px 16px;margin:0 0 12px;max-width:1040px;box-sizing:border-box;font-family:%s;'
            'font-size:13px;line-height:1.45"><div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px">%s</div>'
            '%s%s%s</div>' % (esc(m["label"]), BG, TEXT, EDGE, fill if fill != "hatch" else "#8f8470", FONT,
                              " ".join(head), strip_html(m), boxes_html(m), "".join(rows)))


def stage_title(c):
    return {"intake": "Intake", "passed": "Passed"}.get(c, "Stage %s · %s" % (c, COL_NAME.get(c, c)))


def run_line(r, k):
    """One run in plain words; every number measured or UNMEASURED."""
    span = r["start"] + (" to " + r["stop"] if r["stop"] else "")
    # the owner, 2026-11-16: "Please speak in terms of weighted tokens not money." The record keeps its dollars (the
    # stage ceiling reads them); the page says weighted tokens only (RIMMANDRAKE_ENACT_TOKENS_NOT_DOLLARS_NO_LIVE_HOLD)
    tok = (tokens_word(r["tokens"]) + " weighted tokens") if r["tokens"] != UNM else "weighted tokens UNMEASURED"
    wall = r["wall"] + (" so far" if r["live"] else "")
    return "run %d: %s, %s, %s, %s%s" % (k, span, wall, r["outcome"], tok,
                                         ", over its spend cap" if r.get("over_cap") is True else "")


def history_rows(m):
    """-> the card's lines for what is not a need but stays on the page: the ended runs on no stage, then the mod's
    records (voids, void spend, Dispatch lines on a held mod) (needs-conductor page)."""
    out = []
    loose = [r for r in m["runs"] if not r["stages"] and not r["live"] and r["placed"] != "before the pipeline"] \
        if isinstance(m.get("runs"), list) else []
    for k, r in enumerate(loose, 1):
        out.append("Runs on no stage: " + run_line(r, k))
    for x in m.get("records") or []:
        out.append("Records (not needs): " + x)
    return out


def box_lines(m, c, x):
    """-> [(kind, text)] for one stage box: kind is live | runs | run | last | iv | cycle | note."""
    out = []
    lives = [r for r in x["runs"] + x["unplaced_live"] if r["live"]]
    for r in lives:
        out.append(("live", "LIVE NOW: %s (%s), since %s, %s so far%s" % (
            r["unit"], r["model"], r["start"], r["wall"],
            "; its launch recorded no stage" if r in x["unplaced_live"] else "")))
    if m["runs"] == UNM:
        out.append(("runs", "Runs at this stage: UNMEASURED (the run records were not read)"))
    else:
        n = x["cycled"]
        out.append(("cycle" if n > 1 else "runs", ("CYCLED: %s at this stage" % launches_line(x["runs"], m.get("name")))
                    if n > 1 else ("Helper launches at this stage: %d" % n)))
        for k, r in enumerate(x["runs"], 1):
            out.append(("run", run_line(r, k)))
        if x["runs"]:
            last = x["runs"][-1].get("last", UNM)
            out.append(("last", "Last result: " + (last if last != UNM else "UNMEASURED (no result note)")))
    if c == "1" and m.get("dcycles") not in (None, UNM):
        dc = m["dcycles"]
        names = designer_names()
        opens = ", ".join("%s %d×" % (names.get(s, s), n) for s, n in sorted(dc["opens"].items()))
        out.append(("cycle", "Designer inner loop (stage.json): opened %s; %d retries, %d over budget, %d invalidated"
                    % (opens or "nothing", dc["retry"], dc["over_budget"], dc["invalidated"])))
    elif c == "1" and m.get("dcycles") == UNM:
        out.append(("note", "Designer inner loop: UNMEASURED (no stage.json)"))
    for i in x["ivs"]:
        out.append(("iv", "Conductor, %s, %s: %s" % (i["when"], i["kind"], i["what"])))
    return out


def boxes_html(m):
    order = {c: i for i, c in enumerate(COLUMNS)}
    cur = order.get(m["column"], -1)
    parts = []
    for c, x in (m.get("boxes") or {}).items():
        ivs = [i for i in x["ivs"] if not i.get("derived")]
        edge = YELLOW if (ivs or x["cycled"] > 1 or x["held"]) else EDGE
        chips = []
        if x["held"]:
            chips.append(chip("HELD", YELLOW))
        if x["cycled"] > 1:
            chips.append(chip("CYCLED ×%d" % x["cycled"], YELLOW))
        if any(r["live"] for r in x["runs"] + x["unplaced_live"]):
            chips.append(chip("● RUN LIVE", STATUS["helper"][0]))
        if ivs:
            chips.append(chip("➤ Conductor stepped in: %d" % len(ivs), YELLOW))
        where = "now" if order.get(c, -1) == cur else ("behind it" if order.get(c, -1) < cur else "ahead")
        lines = []
        for kind, text in box_lines(m, c, x):
            if kind == "iv":
                lines.append('<div style="color:%s"><b>➤</b> %s</div>' % (YELLOW, esc(text)))
            elif kind in ("live", "cycle"):
                lines.append('<div style="color:%s;font-weight:700">%s</div>' % (
                    STATUS["helper"][0] if kind == "live" else YELLOW, esc(text)))
            elif kind == "run":
                lines.append('<div style="color:%s;padding-left:14px">%s</div>' % (DIM, esc(text)))
            else:
                lines.append("<div>%s</div>" % (esc(text).replace("UNMEASURED", val(UNM))))
        parts.append('<div style="border:1px solid %s;border-left:5px solid %s;border-radius:6px;padding:5px 10px;'
                     'margin:6px 0"><div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center"><b>%s</b>'
                     '<span style="color:%s;font-size:12px">(%s)</span> %s</div>%s</div>'
                     % (EDGE, edge, esc(stage_title(c)), DIM, where, " ".join(chips), "".join(lines)))
    early = [r for r in m["runs"] if r["placed"] == "before the pipeline"] if isinstance(m["runs"], list) else []
    if early:
        parts.append('<div style="color:%s;font-size:12px;margin:4px 0 8px">Before its journal began: %d more runs on '
                     'this mod\'s items (%s), not placed on a stage.</div>' % (
                         DIM, len(early), esc(", ".join(sorted({r["item"] for r in early})))))
    return "".join(parts)


def view_block(d, fmt):
    """The "Needs Mandrake" block from owner_queue.one_view (his rows, ours, the no-home count) and the journal
    questions under it, or None when the page has no view (then the old per-mod list is drawn)."""
    v = d.get("view")
    if not v:
        return None
    import owner_queue  # noqa: E402
    block = owner_queue.one_view(v["his"], v["ours"], v["home"], fmt=fmt, phase=v.get("phase"))
    j = d["needs"].get("journal") or []
    if fmt == "html":
        return ('<h2 style="color:%s">Needs Mandrake (%d)</h2>%s' % (ALERT, len(v["his"]), block)
                + ('<p><b>Open questions in mod journals</b> (on the mod cards; no ledger item): %d</p><ul>%s</ul>'
                   % (len(j), "".join("<li>%s</li>" % esc(x) for x in j)) if j else ""))
    out = ["## Needs Mandrake (%d)" % len(v["his"]), "", block, ""]
    if j:
        out += ["**Open questions in mod journals** (on the mod cards; no ledger item): %d" % len(j), ""]
        out += ["- " + md_cell(x) for x in j] + [""]
    return out


# Danger: a bare "flyer" or "flight" word tagged a ticket about flyers "live flight test" on 2026-11-28, though it asked for no test.
# The tag needs the word test or session beside flight, flyer or flier.
ACT_WORDS = ((r"(?i)\b(?:flight|fl(?:y(?:er)?|ier))s?\b(?:\W+\w+){0,2}?\W+(?:test|session)s?\b", "live flight test"), (r"^Look\b", "look in game"),
             (r"(?i)\bwalk\b", "walk it"), (r"(?i)^(?:pick|choose)\b|\bpick\b", "pick"))


def act_of(q):
    """The act a line asks of him, only when its own words say it, else ""."""
    return next((w for rx, w in ACT_WORDS if re.search(rx, q)), "")


def his_rows(d):
    """-> [(plain line, act, minutes as the line says them or "", id)]: what waits on him."""
    import owner_queue  # noqa: E402  the one minutes rule (digits or words)
    v = d.get("view")
    rows = []
    for x in (v["his"] if v else []):
        q = " ".join(str(x["q"]).split())
        mi = owner_queue.MIN_RX.search(q)
        rows.append((MNM.plain(q, 110), act_of(q), mi.group(0) if mi else "", x["item"]))
    for t in (d["needs"].get("journal") or []) if v else d["needs"].get("mandrake") or []:
        rows.append((MNM.plain(t, 110), act_of(t), "", ""))
    return rows


def conductor_short(lines, mods=()):
    """The "Needs the Conductor" lines as a few plain ones: repeats of one kind are one line. The whole lines are on
    MATURATION_DETAIL (each-kind-one-line)."""
    out, rep, div, owed, seen = [], [], [], [], []
    labels = {m.get("name"): m.get("label") for m in mods}

    def label(folder):
        return labels.get(folder) or spaced(folder)
    for x in lines:
        m = re.match(r"(.+?): (Stage \S+): (\d+) helper launch", x)
        if m:
            rep.append("%s %s (%s helper launches)" % m.groups())
            continue
        if re.match(r".+?: Stage 6, in-game visit \d+ ", x):
            seen.append(x)      # the visit headline and its launch split, whole (the unit is named)
            continue
        y = re.sub(r"^Dispatch step, [^:]*\d:\d\d [AP]M P[SD]T: ", "", x)
        m = re.match(r"(\w+) (Stage \S+)(?: \([^)]*\))? DIVERGING", y)
        if m:
            div.append("%s %s" % (label(m.group(1)), m.group(2)))
            continue
        m = re.match(r"run \S+ ended success; item (\S+) is still", y)
        if m:
            owed.append(m.group(1))
            continue
        m = re.match(r"(\w+): the ceiling, .*? spent at (.+?) plus the next run", y)
        if m:
            seen.append("%s: the spend limit at %s is reached; read the spend, then release or stop" % (
                label(m.group(1)), m.group(2)))
            continue
        y = re.sub(r"`[^`]*`", "its command", y)
        seen.append(MNM.plain(y, 120) if ": files disagree" not in y else clip(y, 120))
    out += seen
    if div:
        out.append("Not converging, decide what changes: " + ", ".join(div))
    if rep:
        out.append("Repeating a stage: " + ", ".join(rep))
    if owed:
        out.append("%d finished run%s left %s ticket open: close it or say what is left" % (
            len(owed), "" if len(owed) == 1 else "s", "its" if len(owed) == 1 else "their"))
    return out


def phase_line(d):
    """"Waits for a phase or a hold he lifts (N)": the items no act of his clears today, on their own line ("" when the view has no reading)."""
    ph = (d.get("view") or {}).get("phase")
    if ph is None:
        return ""
    import owner_queue  # noqa: E402
    return "%s (%d)" % (owner_queue.PHASE_TITLE, len(ph))


def his_blind(d):
    """An unread ledger makes the total unknown, even when journal questions were read."""
    return (d.get("view") is None
            and any(str(e).startswith(("ledger", "live reads off")) for e in d.get("errors") or []))


def needs_panel(d):
    """Both "Needs" lists, one line of HTML: his first and largest, the Conductor's under it in a smaller font."""
    his, co = his_rows(d), conductor_short(d["needs"].get("conductor") or [], d["mods"])
    v = d.get("view")
    blind = his_blind(d)
    out = ['<div style="background:%s;border-left:5px solid #e0803a;border-radius:10px;padding:12px 18px;color:%s">'
           '<div style="font-size:19px;font-weight:700;color:#f0a867">Needs Mandrake (%s)</div>'
           % (BG, TEXT, UNM if blind else len(his))]
    for t, act, mins, iid in his:
        tag = " · ".join(x for x in (act, mins) if x)
        out.append('<div style="font-size:15.5px;padding:5px 0;border-top:1px solid #332a20">%s%s%s</div>' % (
            esc(t), ' <span style="background:#e0803a;color:%s;border-radius:4px;padding:0 7px;font-size:11.5px;font-weight:600;'
            'white-space:nowrap">%s</span>' % (INK, esc(tag)) if tag else "",
            '<br><span style="font-size:10px;color:%s;overflow-wrap:anywhere">%s</span>' % (FAINT, esc(iid)) if iid else ""))
    if blind:
        out.append('<div style="font-size:14px">Could not look: the ledger was not read.</div>')
    elif not his:
        out.append('<div style="font-size:14px;color:%s">Nothing waits on you.</div>' % DIM)
    foot = []
    if phase_line(d):
        foot.append(phase_line(d))
    if v:
        foot.append("%d you answered; the next move is ours" % len(v["ours"]))
        h = v.get("home")
        n = h.get("no_home") if isinstance(h, dict) else None
        foot.append("needs not filed anywhere: %s" % (UNM if n is None else "%d (most are typed words, chat included)" % n))
    asked = {r[3] for r in his}
    nm = d.get("nonmod") or {}
    staged = [r for r in nm.get("ready") or [] if r["id"] not in asked]
    if staged:
        foot.append("a look is staged for you and not asked yet: " + "; ".join(MNM.plain(r["title"], 70) for r in staged[:3])
                    + (" and %d more" % (len(staged) - 3) if len(staged) > 3 else ""))
    foot.append("the minutes an act takes are shown only where a ticket says them")
    out.append('<div style="font-size:11.5px;color:%s;margin-top:6px">%s.</div></div>' % (DIM, esc(" · ".join(foot))))
    out.append('<div style="background:%s;border-left:5px solid %s;border-radius:10px;padding:8px 18px;margin-top:8px">'
               '<div style="font-size:12.5px;font-weight:700;color:%s">Needs the Conductor (%d)</div>' % (BG, EDGE, DIM, len(co)))
    for x in co or ["Nothing."]:
        out.append('<div style="font-size:11.5px;color:%s;padding:1.5px 0;line-height:1.4">%s</div>' % (DIM, esc(x)))
    return "<div>" + "".join(out) + "</div></div>"


def pipeline_line(d):
    """The Dispatch tick in one line: the slots, and how many mods run, are held or are off."""
    L = d["needs"].get("pipeline") or []
    if not L:
        return "The Dispatch tick's reading is missing or old: what runs on mods now is UNMEASURED."
    s = next((x for x in L if x.startswith("Slots:")), "")
    m = re.match(r"Slots: (\S+) live of max_live (\S+)", s)
    out = ["%s of %s mod run slots in use" % m.groups()] if m else [clip(s, 100) or "run slots UNMEASURED"]
    stop = [x for x in L if x.startswith("PIPELINE PAUSED")]
    if stop:
        out.insert(0, clip(stop[0], 110))
    st = [x for x in L if "STALLED" in x]
    if st:
        out.append("stalled: " + ", ".join(x.split(":")[0] for x in st))
    c = next((x for x in L if x.startswith("clone: BEHIND")), None)
    k = re.search(r"by (\d+) .* for ([\d.]+) min", c) if c else None
    if k and float(k.group(2)) >= 10:
        out.append("the timers run code %s commits old" % k.group(1))
    off = [m for m in d["mods"] if folded(m)]
    out.append("%d of %d mods advance; %d held or off" % (len(d["mods"]) - len(off), len(d["mods"]), len(off)))
    if d.get("build_provider"):
        out.append("Stage 3 build provider: %s" % d["build_provider"])
    if d.get("steward_provider"):
        out.append("Steward/repair provider: %s" % d["steward_provider"])
    if d.get("blind_provider"):
        out.append("Blind cycle provider: %s" % d["blind_provider"])
    if d.get("in_game_provider"):
        out.append("In-game visit provider: %s" % d["in_game_provider"])
    return " · ".join(out)


def needs_md(d):
    out = []
    for key, title in (("mandrake", "Needs Mandrake"), ("conductor", "Needs Conductor"),
                       ("pipeline", "Pipeline now (the Dispatch tick)")):
        if key == "mandrake" and d.get("view"):
            out += view_block(d, "md")
            continue
        L = d["needs"].get(key) or []
        blind = key == "mandrake" and his_blind(d)
        lines = ["- " + md_cell(x) for x in L]
        if blind:
            lines.append("- Could not look: the ledger was not read.")
        out += ["## %s (%s)" % (title, UNM if blind else len(L)), ""] + (lines or ["- nothing on disk asks"]) + [""]
    return out


def offs_page(items, now=None):
    """Each `pipe off` and hold with its reason, age and end condition (pipe_off_end.rows); None: could not look."""
    try:
        import pipe_off_end as POE
        return POE.rows(now=now, items=items)
    except Exception as e:  # noqa: BLE001 - could not look: offs_md says so, with the cause
        return {"could_not_look": "%s: %s" % (type(e).__name__, e)}


def offs_md(d):
    """The "Switched off" block on MATURATION_NOW (stuck-items study part 5): reason, age, end condition."""
    if "offs" not in d:
        return []
    import pipe_off_end as POE
    rs = d["offs"]
    return (["## Switched off (%s)" % ("could not look" if rs is None or isinstance(rs, dict) else len(rs)), ""]
            + POE.page_lines(rs) + [count_line()] + [""])


def count_line():
    """The count of mods at once (a control parameter, never a stop): the mods it works and the mods WAITING in line."""
    try:
        import control as C
        import temporary_stop as TS
        n, why = TS.read_count()
        stopped = {s["scope"][4:] for s in C.switches() if s["scope"].startswith("mod:")}
        order = TS.count_order(C.known_mods(advancing_only=True), stopped, n)
    except Exception as e:  # noqa: BLE001 - could not look: the line says so
        return "- Count of mods at once: could not look (%s: %s)" % (type(e).__name__, e)
    return "- Count of mods at once: %s%s; worked: %s; WAITING: %s" % (
        n if n is not None else "UNMEASURED", "" if n is not None else " (%s)" % why,
        ", ".join(m for m, st in order.items() if st[0] == "worked") or "none",
        ", ".join("%s (place %d)" % (m, st[1]) for m, st in order.items() if st[0] == "waiting") or "none")


def bundle_page(now):
    """The work bundles block (work_bundle.page_rows): one row per bundle that is not ended; unreadable reads UNMEASURED."""
    try:
        import work_bundle as WB
        return WB.page_rows(now)
    except Exception as e:  # noqa: BLE001 - could not look: the block says so
        return {"state": "unmeasured", "cause": "work_bundle could not be read (%s: %s)" % (type(e).__name__, e), "rows": []}


def monitor_page():
    """The Temporary Work Bundle Monitor's newest day (work_bundle_monitor.latest): counts and verdicts, no tokens."""
    try:
        import work_bundle_monitor as WBM
        return WBM.latest()
    except Exception as e:  # noqa: BLE001 - could not look: the section says so
        return {"state": "could not look", "cause": "work_bundle_monitor could not be read (%s: %s)" % (type(e).__name__, e)}


def monitor_md(d):
    import work_bundle_monitor as WBM
    return WBM.page_md(d["monitor"]) if d.get("monitor") else []


def monitor_html(d):
    import work_bundle_monitor as WBM
    return WBM.page_html(d["monitor"]) if d.get("monitor") else ""


def bundles_md(d):
    import work_bundle as WB
    return WB.page_md(d["bundles"]) if d.get("bundles") else []


def bundles_html(d):
    import work_bundle as WB
    return WB.page_html(d["bundles"]) if d.get("bundles") else ""


def nonmod_md(d):
    """The non-mod pipeline section, directly under "Pipeline now" (maturation_nonmod.py)."""
    return MNM.markdown(d["nonmod"]) if d.get("nonmod") else []


def nonmod_html(d):
    return MNM.html_block(d["nonmod"], YELLOW) if d.get("nonmod") else ""


def needs_html(d):
    out = []
    for key, title, col in (("mandrake", "Needs Mandrake", ALERT), ("conductor", "Needs Conductor", YELLOW),
                            ("pipeline", "Pipeline now (the Dispatch tick)", YELLOW)):
        if key == "mandrake" and d.get("view"):
            out.append(view_block(d, "html"))
            continue
        L = d["needs"].get(key) or []
        blind = key == "mandrake" and his_blind(d)
        lines = "".join("<li>%s</li>" % esc(x) for x in L)
        if blind:
            lines += "<li>Could not look: the ledger was not read.</li>"
        out.append('<h2 style="color:%s">%s (%s)</h2><ul>%s</ul>' % (
            col, title, UNM if blind else len(L), lines or "<li>nothing on disk asks</li>"))
    return "".join(out)


# ---- the page ----------------------------------------------------------------------------------------------------

def top_chips(d):
    mods = d["mods"]
    out = []
    adv = [m for m in mods if not m["held"]]
    out.append(chip("%d mods in the pipeline" % len(adv), "#e0803a"))
    nh = sum(1 for m in mods if m["status"] == "helper")
    out.append(chip("%d with a helper on them" % nh, STATUS["helper"][0]) if all(m["runs"] != UNM for m in mods)
               else chip("helpers UNMEASURED", "#6d6252", TEXT))
    held = [m for m in mods if m["held"]]
    if held:
        out.append(chip("%d held" % len(held), "#8f8470", TEXT))
    ic = d["intake"]["count"]
    out.append(chip("%s waiting at intake" % ic, "#4a3d2e", TEXT))
    nc = (d.get("concepts") or {}).get("count", UNM)
    out.append(chip("%s pre-design concept%s" % (nc, "" if nc == 1 else "s"), "#4a3d2e" if nc != UNM else "#6d6252", TEXT))
    his = [x for m in mods if isinstance(m["his"], list) for x in m["his"]]
    if any(m["his"] == UNM for m in mods):
        out.append(chip("needs you: UNMEASURED", "#6d6252", TEXT))
    else:
        out.append(chip("%d of his questions name these mods" % len(his), ALERT if his else "#3f5a2c",
                        INK if his else "#fff"))
    niv = sum(1 for m in mods for x in (m.get("boxes") or {}).values() for i in x["ivs"] if not i.get("derived"))
    out.append(chip("➤ %d Conductor interventions" % niv, YELLOW))
    ncy = sum(1 for m in mods for x in (m.get("boxes") or {}).values() if x["cycled"] > 1)
    if all(m["runs"] != UNM for m in mods):
        out.append(chip("%d stage%s cycled" % (ncy, "" if ncy == 1 else "s"), YELLOW if ncy else "#4a3d2e", INK if ncy else TEXT))
    else:
        out.append(chip("cycles UNMEASURED", "#6d6252", TEXT))
    nd = sum(1 for m in mods if m["disagree"])
    if nd:
        out.append(chip("⚠ files disagree on %d" % nd, ALERT))
    return " ".join(out)


def md_cell(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def summary_rows(d):
    rows = []
    for m in d["mods"]:
        his = m["his"]
        needs = UNM if his == UNM else (", ".join(x["item"] for x in his) if his else "nothing")
        if walk_ready(m):
            needs = "your walk (it is ready)" + ("" if needs in ("nothing", UNM) else ", " + needs)
        elif m["column"] == "8" and needs == "nothing":
            needs = "nothing yet: the pipeline checks the walk first"
        badge = level_badge(m.get("level"))
        if m.get("versionless"):
            ver = "no Design Version named yet" + (" (the lock is the owner's)" if m["owner_lock"] else "")
        else:
            ver = "%s, %s" % (m["version"], "locked" if m["state"].startswith("locked") else clip(m["state"], 30))
        rows.append((badge, m["label"], ver, where_word(m), clip(waits_text(m), 110), needs, m["last_move"]))
    return rows


def run_words(unit):
    """A detached run's unit name -> what the run does in plain words, read from the item in its name
    (rm-detached-bench-rimmandrake-build-ignition-first-version-1796388077 -> "build ignition first version"), or None
    when the name holds fewer than three words. The unit name is an id; the page leads with the words."""
    x = re.match(r"rm-detached-[a-z0-9]+-(.+?)-\d{6,}(?:\.service)?$", unit)
    parts = [p for p in (x.group(1).split("-") if x else []) if p]
    if parts and parts[0] == "rimmandrake":
        parts = parts[1:]
    return " ".join(parts) if sum(p.isalpha() for p in parts) >= 3 else None


def plain_wait(w):
    """A "waits on" text with no unit name, command or quoted hold: what he reads. MATURATION_DETAIL has the whole text.
    A live run leads with what it does in words (run_words), never with its unit name."""
    w = re.sub(r":\s*STARTED rm-\S+?:.*$", "", str(w), flags=re.S)     # the tick's launch line: a unit and a command
    w = re.sub(r" rm-walk-look-[a-z0-9-]*?-\d{6,}\b", "", w)      # "the walk-look unit <name> stages ...": a unit name
    x = re.match(r"waiting: (rm-\S+?(?:, rm-\S+?)*) is live on it \(([^)]*)\)(.*)$", w, re.S)
    if x:
        units = x.group(1).split(", ")
        said = "; ".join(t for t in (run_words(u) for u in units) if t)
        head = "a run is on it now" if len(units) == 1 else "%d runs are on it now" % len(units)
        return "%s%s (%s)%s" % (head, (": " + said) if said else "", x.group(2), x.group(3).rstrip())
    x = re.match(r"held: HELD BY OWNER (\d{4})-(\d\d)-(\d\d)", w)
    if x:
        return "your hold, since %s %d" % (dt.date(*map(int, x.groups())).strftime("%b"), int(x.group(3)))
    x = re.match(r"ceiling: (.+?) spent at (.+?) plus the next run's", w, re.S)
    if x:
        return "the Conductor: %s spent at %s; one more run would pass the stage's spend limit" % x.groups()
    x = re.match(r"off: OFF by pipe \(act \S+ at (\d{4})-(\d\d)-(\d\d) [^)]*\): (.*)$", w, re.S)
    if x:
        why = re.sub(r"\s*\(on: pipe on .*$", "", x.group(4), flags=re.S)
        return "switched off since %s %d: %s" % (dt.date(*map(int, x.groups()[:3])).strftime("%b"), int(x.group(3)), why)
    return w


WHO_LEADS = re.compile(r"(paused|ceiling|waiting):\s*")     # the results whose wait an act of somebody clears


def who_line(m, w):
    """-> the plain wait `w` (plain_wait of m["waits_on"]) led by who acts and the smallest act, when the tick or a
    block named them (m["who"], m["act"]: wait_fields): "paused; the Conductor acts: <act>; why: <the tick's why>". A
    wait that names nobody, or the owner's hold, stays as it was."""
    who, act = m.get("who"), m.get("act")
    lead = WHO_LEADS.match(str(m.get("waits_on") or ""))
    if who not in ("the owner", "the Conductor") or not lead:
        return w
    body = WHO_LEADS.sub("", w, count=1) if WHO_LEADS.match(w) else w
    if body.startswith(who):        # plain_wait already led with who (a ceiling)
        return w
    head = "paused; " if lead.group(1) == "paused" else ""
    if act:
        return "%s%s; why: %s" % (head, act if act.startswith(who) else "%s acts: %s" % (who, act), body)
    return "%s%s acts: %s" % (head, who, body)


def waits_text(m):
    """The "waits on" words for a person. A passed mod rests; it does not wait, so its leading word "waiting:" goes. A
    wait that the tick or a block names who clears leads with who and the act (who_line)."""
    w = plain_wait(m["waits_on"])
    if m.get("column") != "passed":
        w = who_line(m, w)
    if m.get("column") == "passed":
        w = re.sub(r"^waiting:\s*", "", w)
        head = "Resting"
        if "rest_since" in m:       # read from the stage record; absent only where no record was read
            t = m["rest_since"]
            h = (time_now() - t) / 3600 if isinstance(t, (int, float)) else None
            head = ("Resting (age %s)" % UNM if h is None else "Resting %d h" % max(0, h) if h < 48
                    else "Resting %d days" % (h // 24))
        return ("%s, passed. " % head + w[:1].upper() + w[1:]) if w else "%s, passed." % head
    return w


def folded(m):
    """A held, off or paused mod goes into the one short list under the advancing ones."""
    return bool(m.get("held")) or re.match(r"(held|off|paused)\b", str(m["waits_on"]), re.I) is not None


def folded_kind(m):
    """The same held/off/paused word in both summary formats; an owner hold leads."""
    if m.get("held"):
        return "held"
    match = re.match(r"(held|off|paused)\b", str(m["waits_on"]), re.I)
    return match.group(1).lower() if match else "held"


def one_line_md(d, rows=None):
    """Markdown for the per-mod summary: one compact block per advancing mod, no cut text (Typora sizes table columns by
    the longest cell, so a table here is narrow and tall). Held and off mods are one short list."""
    out, rows = [], summary_rows(d) if rows is None else rows
    off = []
    for m, r in zip(d["mods"], rows):
        badge, label, _ver, where, _w, needs, last = r
        ver = ("no Design Version named yet" if m.get("versionless") else
               m["version"] + (", locked" if m["state"].startswith("locked") else ", " + m["state"].split(":")[0].strip()))
        adds = ["  - " + x for x in sub_lines(m)]
        if folded(m):
            off.append("- %s %s: %s, %s (%s)" % (badge, label, where, ver, folded_kind(m)))
            off += adds
            continue
        out += ["- %s **%s** \u00b7 %s \u00b7 %s \u00b7 last movement %s" % (badge, label, ver, where, last),
                "  - Waits on: " + waits_text(m),
                "  - Needs you: " + needs] + adds
    if off:
        out += ["", "**Held or off (%d):**" % len([x for x in off if x.startswith("- ")]), ""] + off
    out += ["", "_%s_" % level_legend()]
    return out + [""]


HEADS = ("level", "mod", "Design Version", "stands at", "waits on", "needs you", "last movement")


def unread_lines(d):
    out = ["Any mod's position inside Stages 2 to 8 beyond what its journal's \"Stage now\" line says: those stages are not "
           "built and keep no record of their own yet (spec §6, \"the mod record\").",
           "Weighted tokens per run, for some older runs: until 2026-11-15 a run's finish line was written over the head "
           "of its result file, so its usage was lost; those read UNMEASURED, and count at their cap in the stage "
           "ceiling. A live run's spend is unknown until it ends.",
           "His minutes per stage: nothing records them.",
           "A brief's \"Steward's decisions\" are not kept with the run record; they reach this page only through a "
           "\"CONDUCTOR INTERVENED\" journal line (spec §5).",
           "Ideas still inside other tickets: not counted until a run moves each one to `%s`." % CONCEPTS_NATIVE]
    out += ["Pre-design concepts, a fault of form: %s." % f for f in (d.get("concepts") or {}).get("faults") or []]
    h = d["held"]
    if h["total"] == UNM:
        out.append("Held look statements in total: the holding README counts %d in %d files; %s %s not counted there."
                   % (h.get("counted", 0), h["counted_files"], ", ".join("`%s`" % f for f in h["uncounted"]) or "its folder",
                      "is" if len(h["uncounted"]) == 1 else "are"))
    for m in d["mods"]:
        miss = [k for k in ("waits_on", "next", "bars_met", "judge_rounds", "tokens", "last_move", "held_statements")
                if str(m.get(k)).startswith(UNM)]
        if miss:
            out.append("%s: %s." % (m["label"], ", ".join(k.replace("_", " ") for k in miss)))
    for e in d["errors"]:
        out.append(e)
    return out


DETAIL = "MATURATION_DETAIL"
PAGE_CSS = ('body{background:#120f0c;color:%s;font:14px/1.5 %s;margin:0;padding:18px 22px}'
            '.wrap{max-width:1040px;margin:0 auto}h1{font-size:26px;margin:4px 0 6px;color:#e6be7e}'
            'h2{font-size:17px;margin:24px 0 8px;color:#e6be7e}code{font-family:Consolas,monospace;font-size:12px;'
            'overflow-wrap:anywhere}'
            'table{border-collapse:collapse;width:100%%;font-size:13px;background:%s;border-radius:8px}'
            'th{color:%s;text-align:left;font-size:11px;text-transform:uppercase;letter-spacing:.06em;'
            'padding:6px 10px;border-bottom:1px solid %s}td{padding:6px 10px;border-bottom:1px solid #332a20;'
            'vertical-align:top}li{margin:3px 0;overflow-wrap:anywhere}.m{color:%s}a{color:#f0a867}'
            '@media(max-width:640px){body{padding:8px}table{font-size:11.5px}}'
            % (TEXT, FONT, CARD, DIM, EDGE, DIM))


def shell(title, now, body, reload=True):
    return "\n".join([
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>%s</title>'
        '<meta name="viewport" content="width=device-width,initial-scale=1">%s<style>%s</style></head><body><div class="wrap">'
        % (esc(title), '<meta http-equiv="refresh" content="300">' if reload else "", PAGE_CSS),
        "<h1>%s</h1>" % esc(title),
        '<p id="built" class="m">Built %s. This tab reloads itself every 5 minutes; if this time is older '
        'than that, the writer stopped.</p>' % esc(pac(now))] + body + ["</div></body></html>"])


def unread_note(d):
    """One line on the page when a store or a record could not be read; "" when all were read."""
    e = d.get("errors") or []
    return "" if not e else "Could not read %d thing%s for this page; %s names each." % (
        len(e), "" if len(e) == 1 else "s", DETAIL)


def door_time(root):
    """-> the one line about publish door time (test_budget.door_time_line; maturation_page_shows_door_time). Plain file
    reads, so --no-live does not turn them off."""
    try:
        import test_budget as TB
        return TB.door_time_line(top=root)
    except Exception as e:      # noqa: BLE001  an unreadable source is a line of the page, never its crash
        return "Publish door: COULD NOT LOOK (%s: %s)." % (type(e).__name__, e)


def door_time_text(d):
    return d.get("door_time") or "Publish door: COULD NOT LOOK (the page was built with no door time reading)."


def switch_line():
    """-> one line: which machine the owner switched to pipeline work only (rimflow/host_work_switch.py), with the lift."""
    import importlib.util
    hp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rimflow", "host_work_switch.py")
    try:
        spec = importlib.util.spec_from_file_location("host_work_switch", os.path.abspath(hp))
        H = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(H)
        rows = H.load()
    except Exception as e:      # noqa: BLE001  an unreadable switch (or module) is a line of the page, never its crash
        return "Machines: the host work switch COULD NOT BE READ (%s: %s), so no machine takes mod work." % (
            type(e).__name__, e)
    if not rows:
        return "Machines: no machine is switched; each takes mod work (set: `host_work_switch.py set <machine> --said ...`)."
    return "Machines: " + " ".join(H.switched(k) + "." for k in sorted(rows))


def build(d, now):
    """-> (markdown, html): the summary page. The same blocks in both; what only an agent needs is build_detail's."""
    measured = "**Measured from disk %s.** Made by a program, no model, no tokens." % pac(now)
    title = "Maturation now"
    nm, tr = d.get("nonmod"), d.get("trend")
    import waiting_starts
    waiting_line = d.get("waiting_starts_line") or waiting_starts.status_line(now)
    note = unread_note(d)
    tail = "Everything behind these numbers: `%s\\%s.html`." % (NATIVE_OUT, DETAIL)
    sw = switch_line()
    rs = d.get("restricted") or MR.off_section("the page was built with no Restricted now reading")
    needs = needs_panel(d)
    trend_block = MT.block(tr) if tr else None
    nonmod_block = MNM.panel(nm) if nm else None
    offs = offs_md(d)
    pipeline = pipeline_line(d)
    concepts = concepts_line(d)
    graphic = picture(d)
    rows = summary_rows(d)
    parts_md = (["# " + title, "", measured, "", PX.crossref_md("maturation"), ""] + MR.md_lines(rs)
                + ["**%s**" % sw, "", door_time_text(d), "", needs, ""])
    if tr:
        parts_md += ["## " + MT.TITLE, "", trend_block, ""]
    if nm:
        parts_md += ["## " + MNM.PANEL_TITLE, "", nonmod_block, ""]
    parts_md += [waiting_line, ""]
    parts_md += bundles_md(d)
    parts_md += offs
    parts_md += monitor_md(d)
    parts_md += ["## The mod pipeline", "", pipeline, "", concepts, "", "<div>" + graphic + "</div>", ""]
    parts_md += ["## Every mod, one line", ""] + one_line_md(d, rows)
    parts_md += ["---", ""] + ([note, ""] if note else []) + [tail, ""]
    md = "\n".join(parts_md)
    body = [PX.crossref_html("maturation"), MR.html_block(rs), "<p class='m'><b>%s</b></p>" % esc(sw),
            "<p class='m'>%s</p>" % esc(door_time_text(d)), needs]
    if tr:
        body += ["<h2>%s</h2>" % esc(MT.TITLE), trend_block]
    if nm:
        body += ["<h2>%s</h2>" % esc(MNM.PANEL_TITLE), nonmod_block]
    body.append("<p class='m'>" + esc(waiting_line) + "</p>")
    body.append(bundles_html(d))
    if offs:      # the "Switched off" block, as plain lines
        body.append("<h2>%s</h2>%s" % (esc(offs[0][3:]), "".join("<div>%s</div>" % esc(x[2:]) for x in offs[2:] if x)))
    body.append(monitor_html(d))
    body += ["<h2>The mod pipeline</h2><p class='m'>%s</p>" % esc(pipeline),
             "<p class='m'>%s</p>" % esc(concepts.replace("`", "")), graphic]
    adv_pairs = [(m, r) for m, r in zip(d["mods"], rows) if not folded(m)]
    off = ['<span title="%s">%s</span> %s (%s, %s)' % (
           esc(level_hover(m.get("level"))), esc(level_badge(m.get("level"))), esc(m["label"]),
           esc(where_word(m)), folded_kind(m))
           for m in d["mods"] if folded(m)]
    table_rows = []
    for m, r in adv_pairs:
        badge_cell = '<td style="white-space:nowrap;width:1%%"><span title="%s">%s</span></td>' % (
            esc(level_hover(m.get("level"))), esc(r[0]))
        rest_cells = "".join("<td>%s</td>" % (val(c) if c == UNM else esc(c)) for c in r[1:])
        table_rows.append("<tr>%s%s</tr>" % (badge_cell, rest_cells))
    body += ["<h2>Every mod, one line</h2>", '<div style="overflow-x:auto"><table><tr>%s</tr>%s</table></div>' % (
        "".join("<th>%s</th>" % esc(h) for h in HEADS), "".join(table_rows))]
    if off:
        body += ["<p class='m' style='font-size:12.5px'>Held or off (%d): %s.</p>" % (len(off), ", ".join(off))]
    body += ["<p class='m' style='font-size:12px'>%s</p>" % esc(level_legend())]
    adds = ["%s: %s" % (m["label"], x) for m in d["mods"] for x in sub_lines(m)]
    if adds:    # each open early-look fault, fast add and Tweak in one line (early_look.py, fast_add.py, tweak.py)
        body += ["<p class='m'>%s</p>" % "<br>".join(esc(x) for x in adds)]
    if note:
        body += ["<p class='m'>%s</p>" % esc(note)]
    body += ["<p class='m'><a href='%s.html'>Everything behind these numbers</a> (%s): the whole lists, each mod's card, "
             "convergence, and what this page cannot say.</p>" % (DETAIL, DETAIL)]
    return md, shell(title, now, body)


def build_detail(d, now):
    """-> (markdown, html): everything an agent needs and the summary page leaves out."""
    title = "Maturation detail"
    measured = "**Measured from disk %s.** Made by `maturation_now.py`, no model, no tokens." % pac(now)
    lead = ("The lists behind MATURATION_NOW. "
            "The map is the spec's (`%s\\design\\specs\\2026-11-13-maturation-pipeline.md`)." % NATIVE_REPO)
    rs = d.get("restricted") or MR.off_section("the page was built with no Restricted now reading")
    chips = top_chips(d)
    unread = unread_lines(d)
    cards = [card(m) for m in d["mods"]]
    md = ["# " + title, "", measured, "", PX.crossref_md("detail"), ""] + MR.md_lines(rs, full=True) + needs_md(d) + nonmod_md(d) + bundles_md(d) + [chips, "", lead, ""]
    md += convergence_md(d) + ["## Each mod", ""]
    for rendered in cards:
        md += [rendered, ""]
    if d["others"]:
        md += ["## Concept folders with no Design Version", ""]
        for o in d["others"]:
            md.append("- `%s` (%s): no `version/VERSION.json`, so not placed on the map." % (
                o["name"], ", ".join(o["files"][:6]) + (", …" if len(o["files"]) > 6 else "")))
        md.append("")
    md += ["## What this page cannot say", ""] + ["- " + x for x in unread] + [""]
    md += ["---", "", "Regenerate: `python3 src/RimMandrake/Utils/maturation_now.py` (in a RimMandrake clone). "
           "Selftest: `python3 src/RimMandrake/Utils/selftest_maturation_now.py`. The summary: "
           "`%s\\MATURATION_NOW.html`." % NATIVE_OUT, ""]
    others = "".join("<li><code>%s</code>: no <code>version/VERSION.json</code>, so not placed on the map.</li>"
                     % esc(o["name"]) for o in d["others"])
    cant = "".join("<li>%s</li>" % inline_md(x) for x in unread)
    body = ["<p class='m'><a href='MATURATION_NOW.html'>The summary</a></p>", PX.crossref_html("detail"),
            MR.html_block(rs, full=True), needs_html(d), nonmod_html(d), bundles_html(d),
            "<p>%s</p>" % chips, "<p class='m'>%s</p>" % inline_md(lead), convergence_html(d),
            "<h2>Each mod</h2>"] + cards
    if others:
        body += ["<h2>Concept folders with no Design Version</h2><ul>%s</ul>" % others]
    body += ["<h2>What this page cannot say</h2><ul>%s</ul>" % cant]
    return "\n".join(md), shell(title, now, body)


# ---- the phone images ----------------------------------------------------------------------------------------------
#
# He reads these on a phone that cannot open the HTML: 1080 px wide portrait PNGs, shown about 400 px wide, so body
# text is 38 px (about 14 px on his screen). One overview and one per mod. PIL draws them (a local library, no network).

PH_W, PH_M = 1080, 44
PH_FONTS = {"r": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "b": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"}
PH_EMOJI_CANDIDATES = (
    "/mnt/c/Windows/Fonts/seguiemj.ttf",
    "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
)
# The standard Noto bitmap font has a single 109 px strike.
PH_NOTO_STRIKE = 109
PH_SIZES = {"h1": 66, "h2": 50, "h3": 42, "body": 38, "small": 32}


class Phone:
    """A portrait page laid out top to bottom, drawn at the end at its measured height."""

    @staticmethod
    def fonts():
        from PIL import ImageFont
        out = {k + style: ImageFont.truetype(path, size)
               for k, size in PH_SIZES.items() for style, path in PH_FONTS.items()}
        for path in PH_EMOJI_CANDIDATES:
            if not os.path.isfile(path):
                continue
            try:
                emoji = {k + "e": ImageFont.truetype(path, size) for k, size in PH_SIZES.items()}
            except OSError:
                if os.path.basename(path) != "NotoColorEmoji.ttf":
                    continue
                try:
                    strike = ImageFont.truetype(path, PH_NOTO_STRIKE)
                except OSError:
                    continue
                emoji = {k + "e": strike for k in PH_SIZES}
            out.update(emoji)
            break
        return out

    def __init__(self, fonts=None):
        self.F = fonts if fonts is not None else self.fonts()
        self.ops, self.y = [], PH_M

    def font(self, size, bold):
        return self.F[size + ("b" if bold else "r")]

    def emoji_font(self, size):
        return self.F.get(size + "e")

    def _width(self, text, font, efont=None):
        if not efont:
            return font.getlength(text)
        rx = _emoji_rx()
        if not rx.search(text):
            return font.getlength(text)
        parts = rx.split(text)
        return sum(efont.getlength(seg) * font.size / efont.size if i % 2 else font.getlength(seg)
                   for i, seg in enumerate(parts) if seg)

    def wrap(self, text, font, width, efont=None):
        words, lines, cur = [], [], ""
        for w in str(text).split():         # a word wider than the line (an item id) breaks after "_" or anywhere
            while self._width(w, font, efont) > width:
                k = len(w)
                while k > 1 and self._width(w[:k], font, efont) > width:
                    k -= 1
                cut = w.rfind("_", 0, k) + 1 or k
                words.append(w[:cut])
                w = w[cut:]
            words.append(w)
        for w in words:
            t = (cur + " " + w).strip()
            if self._width(t, font, efont) <= width or not cur:
                cur = t
            else:
                lines.append(cur)
                cur = w
        return lines + ([cur] if cur else [])

    def text(self, s, size="body", bold=False, fill=TEXT, indent=0, gap=10, bullet=None):
        f = self.font(size, bold)
        ef = self.emoji_font(size)
        x0 = PH_M + indent + (f.getlength(bullet + " ") if bullet else 0)
        lines = self.wrap(s, f, PH_W - PH_M - x0, efont=ef)
        lh = int(PH_SIZES[size] * 1.28)
        if bullet:
            self.ops.append(("t", PH_M + indent, self.y, bullet, f, fill))
        rx = _emoji_rx() if ef else None
        for ln in lines:
            if rx and rx.search(ln):
                cx = x0
                for i, seg in enumerate(rx.split(ln)):
                    if not seg:
                        continue
                    if i % 2:
                        self.ops.append(("te", cx, self.y, seg, ef, fill, f.size))
                    else:
                        self.ops.append(("t", cx, self.y, seg, f, fill))
                    cx += self._width(seg, f, ef)
            else:
                self.ops.append(("t", x0, self.y, ln, f, fill))
            self.y += lh
        self.y += gap

    def rule(self, fill=EDGE, gap=24):
        self.ops.append(("r", PH_M, self.y, PH_W - PH_M, self.y + 3, fill, None))
        self.y += gap

    def strip(self, m):
        """The nine stage boxes, a big number in each, the yellow arrow and the run count under each."""
        n = len(COLUMNS)
        gap = 8
        w = (PH_W - 2 * PH_M - gap * (n - 1)) / n
        cur = COLUMNS.index(m["column"]) if m["column"] in COLUMNS else None
        f, fs = self.font("h3", True), self.font("small", True)
        low = 84
        for i, c in enumerate(COLUMNS):
            x = PH_M + i * (w + gap)
            if cur is None:
                fill, ink, outline = "#2c241c", DIM, None
            elif i == cur:
                fill = STATUS[m["status"]][0]
                fill, ink = ("#8f8470", TEXT) if fill == "hatch" else (fill, STATUS[m["status"]][1])
                outline = TEXT if m["at_door"] else None
            elif i < cur:
                fill, ink, outline = DONE, "#cfe09a", None
            else:
                fill, ink, outline = None, FAINT, EDGE
            self.ops.append(("r", x, self.y, x + w, self.y + 78, fill, outline))
            self.ops.append(("c", x + w / 2, self.y + 39, COL_NUM[c], f, ink))
            x_ = (m.get("boxes") or {}).get(c)
            if x_:
                ivs = len([k for k in x_["ivs"] if not k.get("derived")]) + max(0, x_["cycled"] - 1)
                if ivs:
                    self.ops.append(("a", x + w / 2, self.y + 86, ivs, fs))
                    low = max(low, 134)
                bits = []
                if x_["held"]:
                    bits.append(("HELD", YELLOW))
                if x_["cycled"]:
                    bits.append(("×%d" % x_["cycled"], YELLOW if x_["cycled"] > 1 else DIM))
                if any(r["live"] for r in x_["runs"] + x_["unplaced_live"]):
                    bits.append(("●", STATUS["helper"][0]))
                yy = self.y + (148 if ivs else 104)
                for word, col in bits:
                    self.ops.append(("c", x + w / 2, yy, word, fs, col))
                    yy += 40
                low = max(low, yy - self.y)
        self.y += low + 10

    def save(self, path, cache=None, renderer=None):
        from PIL import Image, ImageDraw, ImageFont
        h = max(int(self.y + PH_M), PH_W * 5 // 4)     # portrait even when there is little to say
        size = PH_W, h
        if cache is not None:
            ops = [[(arg.path, arg.size) if isinstance(arg, ImageFont.FreeTypeFont) else arg for arg in op]
                   for op in self.ops]
            key = hashlib.sha256(json.dumps([renderer, size, ops]).encode()).hexdigest()
            name = os.path.basename(path)
            if cache.get(name) == [key, image_stamp(path)]:
                return size
        im = Image.new("RGB", (PH_W, h), BG)
        g = ImageDraw.Draw(im)
        graph_fonts = {}
        for op in self.ops:
            if op[0] == "t":
                g.text((op[1], op[2]), op[3], font=op[4], fill=op[5])
            elif op[0] == "te":
                _, x, y, word, font, fill, size_px = op
                if font.size == size_px:
                    g.text((x, y), word, font=font, fill=fill, embedded_color=True)
                else:
                    scale = size_px / font.size
                    left, top, right, bottom = font.getbbox(word)
                    tile = Image.new("RGBA", (right - left, bottom - top))
                    ImageDraw.Draw(tile).text((-left, -top), word, font=font, fill=fill, embedded_color=True)
                    tile = tile.resize((max(1, round(tile.width * scale)), max(1, round(tile.height * scale))),
                                       Image.Resampling.LANCZOS)
                    im.paste(tile, (round(x + left * scale), round(y + top * scale)), tile)
            elif op[0] == "c":
                g.text((op[1], op[2]), op[3], font=op[4], fill=op[5], anchor="mm")
            elif op[0] == "r":
                g.rounded_rectangle((op[1], op[2], op[3], op[4]), radius=8, fill=op[5], outline=op[6],
                                    width=3 if op[6] else 0)
            elif op[0] == "g":     # one primitive of the trend graph (maturation_trend.ops), set at the left margin
                y0, q = op[1], op[2]
                if q[0] == "r":
                    g.rectangle((PH_M + q[1], y0 + q[2], PH_M + q[1] + q[3], y0 + q[2] + q[4]), fill=q[5])
                elif q[0] == "l":
                    pts = [(PH_M + a, y0 + b) for a, b in q[1]]
                    g.line(pts, fill=q[2], width=max(1, int(round(q[3]))), joint="curve")
                else:
                    key = bool(q[6]), int(q[4])
                    if key not in graph_fonts:
                        graph_fonts[key] = ImageFont.truetype(PH_FONTS["b" if key[0] else "r"], key[1])
                    ft = graph_fonts[key]
                    g.text((PH_M + q[1], y0 + q[2]), q[3], font=ft, fill=q[5], anchor={"start": "ls", "end": "rs"}[q[7]])
            elif op[0] == "a":     # the yellow arrow, pointing right, with its count
                cx, y, n, f = op[1], op[2], op[3], op[4]
                x = cx - 34
                g.polygon([(x, y + 12), (x + 20, y + 12), (x + 20, y), (x + 40, y + 22), (x + 20, y + 44),
                           (x + 20, y + 32), (x, y + 32)], fill=YELLOW, outline=INK)
                g.text((x + 46, y + 22), str(n), font=f, fill=YELLOW, anchor="lm")
        tmp = "%s.%d.%d.tmp.png" % (path, os.getpid(), threading.get_ident())     # one name per writer: a shared one raced
        buf = io.BytesIO()
        im.save(buf, "PNG", optimize=True)
        try:
            write_again(tmp, buf.getvalue())
            temporary = image_stamp(tmp) if cache is not None else None
            os.replace(tmp, path)
            if temporary is not None:
                published = image_stamp(path)
                # rename may change ctime. A concurrent writer's inode must never get our render key.
                if published is not None and published[:-1] == temporary[:-1]:
                    cache[name] = [key, published]
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        return size


def image_stamp(path):
    try:
        return maturation_read_cache.fingerprint(os.stat(path))
    except OSError:
        return None


# RIMMANDRAKE_RETRY_PHONE_IMAGE_WRITE_ENOMEM_FAILS_PAGE. Guards: a write to D: over 9p raised ENOMEM ("Cannot
# allocate memory") in PIL's save and failed the page unit 11 times in 36 h (journal, 2026-11-23 21:15 to 11-24 10:55).
# The waits add at most 3.5 s; after them the error stands and the unit fails, as before.
WRITE_WAITS = (0.5, 1.0, 2.0)


def write_again(path, data, waits=WRITE_WAITS):
    """Write data to path, whole, tried again after each of `waits` while it raises ENOMEM. Any other error is raised."""
    for w in tuple(waits) + (None,):
        try:
            with open(path, "wb") as f:
                f.write(data)
            return
        except OSError as e:
            if e.errno != errno.ENOMEM or w is None:
                raise
            time.sleep(w)


def phone_list(P, sec):
    """The Workshop Pipeline on the phone: the stage boxes with their counts, then three short lists."""
    P.text("The Workshop Pipeline (not mod work)", "h2", True, fill="#e6be7e", gap=10)
    st = (sec or {}).get("state")
    if st != "ok":
        P.text("%s: no count here is an answer (%s)." % ("FAILED" if st == "failed" else "COULD NOT LOOK", clip(
            (sec or {}).get("cause") or "; ".join("%s: %s" % kv for kv in sorted(((sec or {}).get("causes") or {}).items()))
            or "no section", 120)), "body", fill=ALERT)
        return
    cnt = {x["stage"]: x["count"] for x in sec["stages"]}
    boxes = [(n, cnt.get(k, 0), MNM.STAGE_COL[k]) for k, n, _s in MNM.LINE] + [("Closed 24h", sec["closed"]["count"], "#8aa24a")]
    boxes += [(n, cnt.get(k, 0), MNM.STAGE_COL[k]) for k, n, _s in MNM.SIDE]
    per, gap = 5, 10
    w = (PH_W - 2 * PH_M - gap * (per - 1)) / per
    big, fs = P.font("h2", True), P.font("small", True)
    for i, (name, v, col) in enumerate(boxes):
        x, y = PH_M + (i % per) * (w + gap), P.y + (i // per) * 132
        P.ops.append(("r", x, y, x + w, y + 122, CARD, EDGE))
        P.ops.append(("r", x, y + 112, x + w, y + 122, col, None))
        P.ops.append(("c", x + w / 2, y + 28, name, P.font("small", False), DIM))
        P.ops.append(("c", x + w / 2, y + 76, str(v), big if v != UNM else fs, TEXT))
    P.y += 132 * ((len(boxes) + per - 1) // per) + 12
    wg = sec.get("work_groups") or {}
    rg = (wg.get("groups") or [{}])[0] if wg.get("state") == "ok" else {}
    P.text("Ready to start now: %s" % rg.get("count", UNM), "h3", True, fill="#e6c34e", gap=4)
    for x in MNM.group_lines(sec)[:8]:
        P.text(MNM.plain(x, 110), "small", bullet="•", gap=4)
    dn = sec["doing"]
    P.text("Being worked now (%s)" % (UNM if dn == UNM else len(dn)), "h3", True, fill="#a9c25f", gap=4)
    for r in (dn if dn != UNM else [])[:MNM.TOP]:
        P.text(MNM.plain(r["title"], 110), "small", bullet="•", gap=4)
    c = sec["closed"]
    P.text("Closed in the last day (%s%s)" % (c["count"], "" if c["count"] == UNM else ": " + MNM.verbs(c["by"])), "h3", True,
           fill="#a9c25f", gap=4)
    for t, n, _v in MNM.alike([r for r in c["rows"] if r["verb"] == "close"] or c["rows"])[:MNM.TOP]:
        P.text(t + (" (%d like it)" % n if n > 1 else ""), "small", bullet="✓", gap=4)
    a = sec["asked"]
    if a:
        P.text("Questions for the Conductor (%d)" % len(a), "h3", True, fill="#e6be7e", gap=4)
        for t, n, _v in MNM.alike(a)[:3]:
            P.text(t + (" (%d like it)" % n if n > 1 else ""), "small", bullet="•", gap=4)
    e = sec["escalated"]
    P.text("Stuck, needs a hand (%s)" % (UNM if e == UNM else len(e)), "h3", True, fill=MNM.RUST if e else "#a9c25f", gap=4)
    for t, n, _v in MNM.alike(e if e != UNM else [])[:3]:
        P.text(t + (" (%d like it)" % n if n > 1 else ""), "small", bullet="•", gap=4)


def phone_trend(P, t):
    """The graph of tickets by hour, drawn from maturation_trend.ops at phone type size."""
    P.text(MT.TITLE, "h2", True, fill="#e6be7e", gap=6)
    if (t or {}).get("state") != "ok":
        P.text("%s: the graph was not drawn (%s)." % ("FAILED" if (t or {}).get("state") == "failed" else "COULD NOT LOOK",
                                                      clip((t or {}).get("cause") or "no reading", 120)), "body", fill=ALERT)
        return
    P.text(MT.headline(t), "body", gap=8)
    for x in MT.split_lines(t):     # the split of the waiting non-mod count, beside it (waiting-non-mod-count-shows-its-split)
        P.text(x, "small", gap=6)
    h, prim = MT.ops(t, w=PH_W - 2 * PH_M + 30, fs=2.5)
    for p in prim:
        P.ops.append(("g", P.y, p))
    P.y += h + 10
    for x in MT.whole_job_lines(t):
        P.text(x, "small", gap=6)
    for x in MT.rule_lines(t)[:1]:
        P.text(x, "small", fill=DIM, gap=8)


def phone_overview(d, now, fonts=None):
    P = Phone(fonts)
    P.text("Maturation now", "h1", True, gap=4)
    P.text("Measured %s. No model, no tokens." % pac(now), "small", fill=DIM, gap=24)
    rs = d.get("restricted") or MR.off_section("the page was built with no Restricted now reading")
    P.text(MR.TITLE, "h2", True, fill=ALERT, gap=12)     # first, as on the pages (restricted-now-section boundary)
    for x in rs["lines"]:
        P.text(x.replace("`", ""), "small", bullet="•", gap=6)
    P.y += 10
    P.rule()
    his, co = his_rows(d), conductor_short(d["needs"].get("conductor") or [], d["mods"])
    P.text("Needs Mandrake (%s)" % (UNM if his_blind(d) else len(his)), "h2", True, fill="#f0a867", gap=12)
    for t, act, mins, _iid in his or ([] if his_blind(d) else [("Nothing waits on you.", "", "", "")]):
        tag = ", ".join(x for x in (act, mins) if x)
        P.text(t + (" [%s]" % tag if tag else ""), "body", bullet="•", gap=12)
    if his_blind(d):
        P.text("Could not look: the ledger was not read.", "body", fill=ALERT, gap=12)
    if phase_line(d):
        P.text(phase_line(d), "small", fill=DIM, gap=8)
    P.text("Needs the Conductor (%d)" % len(co), "small", True, fill=DIM, gap=6)
    for x in co or ["Nothing."]:
        P.text(x, "small", fill=DIM, bullet="•", gap=4)
    P.y += 10
    P.rule()
    phone_trend(P, d.get("trend"))
    P.rule()
    phone_list(P, d.get("nonmod"))
    P.rule()
    P.text("The mod pipeline", "h2", True, fill="#e6be7e", gap=4)
    P.text(pipeline_line(d), "small", fill=DIM, gap=8)
    P.text(level_legend(), "small", fill=DIM, gap=16)
    for m in d["mods"]:
        P.text("%s %s" % (level_badge(m.get("level")), m["label"]), "h2", True, gap=2)
        P.text("%s · %s · %s" % (m["version"], where_word(m), status_word(m)), "small", fill=DIM, gap=14)
        P.strip(m)
        for c, x in (m.get("boxes") or {}).items():
            for r in [r for r in x["runs"] + x["unplaced_live"] if r["live"]]:
                P.text("● LIVE %s since %s, %s so far" % (("at " + stage_title(c)) if r in x["runs"] else
                                                          "on this mod (its stage not yet written)", r["start"], r["wall"]),
                       "body", True,
                       fill=STATUS["helper"][0], gap=8)
            ivs = [i for i in x["ivs"] if not i.get("derived")]
            if ivs:
                P.text("➤ %s: the Conductor stepped in %d time%s" % (stage_title(c), len(ivs), "" if len(ivs) == 1 else "s"),
                       "body", fill=YELLOW, gap=8)
            if x["held"]:
                P.text("HELD at %s: %s" % (stage_title(c), clip(x["held"]["what"], 110)), "body", True, fill=YELLOW, gap=8)
            if x["cycled"] > 1:
                P.text("%s: %s (cycled)" % (stage_title(c), launches_line(x["runs"], m.get("name"))), "body",
                       fill=YELLOW, gap=8)
        if m["runs"] == UNM:
            P.text("Runs: UNMEASURED (the run records were not read)", "body", fill=ALERT, gap=8)
        P.text("Waits on: " + clip(waits_text(m), 200), "small", fill=DIM, gap=10)
        P.rule()
    P.text("One image per mod sits beside this one. Made by maturation_now.py.", "small", fill=FAINT, gap=0)
    return P


def phone_mod(m, fonts=None):
    P = Phone(fonts)
    P.text("%s %s" % (level_badge(m.get("level")), m["label"]), "h1", True, gap=4)
    # The overview carries the page's measurement time. A mod image changes with its own contents.
    P.text("%s · %s · %s" % (m["version"], where_word(m), status_word(m)), "body", fill=DIM, gap=20)
    P.strip(m)
    his = [q for q in m.get("jquestions") or [] if not q["answered"]]
    if his:
        P.text("OPEN QUESTIONS (%d)" % len(his), "h3", True, fill=ALERT, gap=10)
        for q in his:
            P.text("%d. %s%s" % (q["n"], q["text"], " (for the Conductor)" if q["who"] == "conductor" else ""),
                   "body", bullet="•", gap=8)
        P.y += 10
    P.rule()
    for c, x in (m.get("boxes") or {}).items():
        P.text(stage_title(c), "h2", True, fill=YELLOW if (x["ivs"] or x["held"]) else TEXT, gap=10)
        for kind, text in box_lines(m, c, x):
            if kind == "iv":
                P.text(text, "body", fill=YELLOW, bullet="➤", gap=10)
            elif kind == "live":
                P.text(text, "body", True, fill=STATUS["helper"][0], gap=10)
            elif kind == "cycle":
                P.text(text, "body", True, fill=YELLOW, gap=10)
            elif kind == "run":
                P.text(text, "small", fill=DIM, indent=24, gap=8)
            else:
                P.text(text, "body", fill=ALERT if UNM in text else TEXT, gap=10)
        P.rule()
    P.text("Waits on: " + str(m["waits_on"]), "body", fill=DIM, gap=10)
    P.text("Next: " + str(m["next"]), "body", fill=DIM, gap=0)
    return P


def write_phone(d, outdir, now):
    """-> [(path, size)]; PNGs that no longer belong to a mod are removed. PIL missing -> a named refusal, no images."""
    try:
        import PIL
    except ImportError:
        return [("PIL is not installed: no phone images", None)]
    os.makedirs(outdir, exist_ok=True)
    # The manifest lives in the dispatcher state, never in outdir: the folder holds the images and nothing else.
    manifest = os.path.join(maturation_read_cache.state_dir(), "maturation-phone-render-v1.json")
    store = maturation_read_cache.load(manifest)
    folder = os.path.abspath(outdir)
    cache = store.get(folder) if isinstance(store.get(folder), dict) else {}
    before = dict(cache)
    fonts = Phone.fonts()
    emoji = fonts.get("h1e")
    renderer = [PIL.__version__, image_stamp(__file__), [image_stamp(path) for path in PH_FONTS.values()],
                image_stamp(emoji.path) if emoji else None]
    overview = os.path.join(outdir, "00_overview.png")
    out = [(overview, phone_overview(d, now, fonts).save(overview, cache, renderer))]
    for m in d["mods"]:
        p = os.path.join(outdir, "%s.png" % m["name"])
        out.append((p, phone_mod(m, fonts).save(p, cache, renderer)))
    keep = {os.path.basename(p) for p, _ in out}
    for f in os.listdir(outdir):
        if f.endswith(".png") and f not in keep and not re.search(r"\.png\.\d+\.\d+\.tmp\.png$", f):
            try:
                os.remove(os.path.join(outdir, f))
            except FileNotFoundError:
                pass    # another writer has already removed it
    cache = {name: stamp for name, stamp in cache.items() if name in keep}
    if cache != before:
        store[folder] = cache
        store = {d: c for d, c in store.items() if os.path.isdir(d)}    # a gone folder (a temp run) leaves no row
        maturation_read_cache.save(manifest, store)
    return out


def inline_md(s):
    s = esc(s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return s.replace("\\\\", "\\")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=REPO)
    ap.add_argument("--out", default=OUT_DIR)
    ap.add_argument("--print", action="store_true", dest="print_")
    ap.add_argument("--print-detail", action="store_true", help="the MATURATION_DETAIL Markdown to stdout, write nothing")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-live", action="store_true")
    ap.add_argument("--no-phone", action="store_true", help="write no phone images")
    a = ap.parse_args(argv)
    d = gather(os.path.abspath(a.root), live=not a.no_live, readonly=a.json or a.print_ or a.print_detail)
    if a.json:
        print(json.dumps(d, indent=1, default=str))
        return 0
    now = dt.datetime.fromtimestamp(d["now"], dt.timezone.utc)
    md, page = build(d, now)
    dmd, dpage = build_detail(d, now)
    if a.print_ or a.print_detail:
        sys.stdout.write((md if a.print_ else "") + (dmd if a.print_detail else ""))
        return 0
    if d.get("view") is not None:
        import owner_queue
        v = d["view"]
        failed = owner_queue.write_view(v["his"], v["ours"], v["home"], d["now"], phase=v.get("phase"))
        if failed:
            d["errors"].append("the owner's one view was not written: %s" % failed)
            md, page = build(d, now)
            dmd, dpage = build_detail(d, now)
    os.makedirs(a.out, exist_ok=True)
    for name, text in (("MATURATION_NOW.md", md), ("MATURATION_NOW.html", page),
                       (DETAIL + ".md", dmd), (DETAIL + ".html", dpage)):
        p = os.path.join(a.out, name)
        tmp = "%s.%d.tmp" % (p, os.getpid())     # its own name: a hand `tick --page` and the page timer can overlap
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, p)
    print("wrote %s\\MATURATION_NOW.md and .html (%d mods)" % (NATIVE_OUT if a.out == OUT_DIR else a.out, len(d["mods"])))
    if not a.no_phone:
        imgs = write_phone(d, os.path.join(a.out, "MATURATION_NOW_phone"), now)
        print("phone images: %s" % ", ".join("%s %s" % (os.path.basename(p), "%dx%d" % s if s else "") for p, s in imgs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
