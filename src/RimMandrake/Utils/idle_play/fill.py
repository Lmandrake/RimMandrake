#!/usr/bin/env python3
"""fill.py: the filler of the idle headless games. It plays the next missing cell of the plan and writes its row.

    python3 fill.py list                 the finished builds and the open cells, the next first
    python3 fill.py play <Game> <key>    one named cell on a game that the caller holds
    python3 fill.py lane <Game>          cells one after another on a game that the caller holds, until no cell is open, another run
                                         waits for the game, or the machine has no room
    python3 fill.py tick                 the timer's act, on Archmagi: one more lane on a free headless game of Nomad and one of Guardian,
                                         where the machine has room; Guardian's rows come over first
    python3 fill.py take                 Guardian's part of the tick: a lane on a free headless game here, for the cells on stdin
    python3 fill.py table                write table.csv and the findings pages again from the rows
    python3 fill.py status               what the filler does now, in a few lines

Everything it makes is under <data root>/idle_play: rows.jsonl (one play a line: the whole reading), table.csv (one play a line, for the
balance pass), outbox/findings/ (one page a mod), patches.json, owners.json, lanes/ (one log a game).
Page: design/specs/2026-12-27-idle-play/boundary.md. Tests: selftest_idle_play.py.
"""
import argparse
from collections import Counter
import csv
import fcntl
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import builds as B  # noqa: E402
import plan as P  # noqa: E402

RIMFLOW = os.path.join(os.path.dirname(os.path.dirname(HERE)), "rimflow")
STEAM = os.environ.get("IDLE_PLAY_STEAM", "/mnt/c/Program Files (x86)/Steam/steamapps/workshop/content/294100")     # third-party mods
GUARDIAN = ("SteveH1", "SteveH2")
GUARDIAN_SSH = "mandrake@stevedesktop-wsl"
GUARDIAN_ROOM = "/home/mandrake/rmbig/hansolo/harness-scratch/idle_play"      # work's place on Guardian (skill using-stevedesktop)
GUARDIAN_ENV = {"IDLE_PLAY_HOME": GUARDIAN_ROOM + "/home", "IDLE_PLAY_STORE": GUARDIAN_ROOM + "/store/builds", "IDLE_PLAY_STEAM": GUARDIAN_ROOM + "/third"}
GUARDIAN_FILL = os.environ.get("IDLE_PLAY_GUARDIAN_FILL", "/home/mandrake/rm/dispatch/src/RimMandrake/Utils/idle_play/fill.py")      # its own deploy clone, level with main
GIVE = 14                            # cells for one lane of Guardian: more than it plays in its time
NOMAD = ("NomadH3", "NomadH4", "NomadH5", "NomadH6")     # H1 and H2 stay for the runs that wait: the brief's own games
# budget: danger=a hung ssh or systemd call holds the tick, and no lane starts any more; longest=49 s (the list of cells and the ask at Guardian together, 2026-12-27)
CALL_S = 600
PAGE = "findings_idle_play.md"        # the tag of the page in a run's inbox, after its time
LANE_MIN = 100                       # what a lane asks of the lock; it ends by itself before
GIVEN_S = 3 * 3600                    # a cell given to a lane on Guardian comes back when its row has not come in three hours
NOMAD_LOAD5, NOMAD_FREE_GB = 10.0, 15.0                  # his work laptop: its 10 processors, and room on its disk
AWAY_S = 600                         # he is at the laptop when a key or the mouse moved in the last ten minutes: then one lane, not two


def home():
    p = os.environ.get("IDLE_PLAY_HOME")
    if p:
        return p
    sys.path.append(os.path.dirname(HERE))
    import rmpaths
    return str(rmpaths.rm_path("idle_play"))


def store():
    return os.path.expanduser(os.environ.get("IDLE_PLAY_STORE", "~/hansolo-scratch/idle_play/builds"))


def rows():
    """Every play of both machines, oldest first: rows.jsonl of this machine, and rows.guardian.jsonl that the tick brings over."""
    out = []
    for n in ("rows.jsonl", "rows.guardian.jsonl"):
        path = os.path.join(home(), n)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                out += [json.loads(x) for x in fh if x.strip()]
    return sorted(out, key=lambda r: r.get("at") or "")


def free_cells(cells, now=None):
    """The cells that no lane of Guardian has been given in the last GIVEN_S."""
    given = read_json(os.path.join(home(), "given.json"), {})
    return [c for c in cells if (time.time() if now is None else now) - given.get(c["key"], float("-inf")) > GIVEN_S]


def add_row(row):
    os.makedirs(home(), exist_ok=True)
    with locked("rows", wait=True):
        with open(os.path.join(home(), "rows.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")


class locked:
    """One holder of `name` on this machine; `wait` False says at once that another has it (the `with` gives None)."""

    def __init__(self, name, wait=False):
        d = os.path.join(os.path.dirname(store()), "locks")
        os.makedirs(d, exist_ok=True)
        self.fh, self.wait = open(os.path.join(d, name), "w"), wait

    def __enter__(self):
        try:
            fcntl.flock(self.fh, fcntl.LOCK_EX | (0 if self.wait else fcntl.LOCK_NB))
            return self
        except BlockingIOError:
            return None

    def __exit__(self, *_):
        self.fh.close()


# -------------------------------------------------------------------- the lists
class Lists:
    """What the plan asks of the builds: which folders a set of mods needs, in the game's order."""

    def __init__(self, inv=None):
        self.inv = inv or B.inventory()
        self.one = B.one_copy(self.inv)
        self.owner = {n: "main:" + n if b["run"] == "main" else b["run"].rsplit("-", 1)[0] for n, b in self.one.items()}
        self.units = sorted(set(self.owner.values()))
        self.third = {}
        for pid, d in B.workshop([STEAM]).items():
            b = B.read_about(open(os.path.join(d, "About", "About.xml"), "rb").read())
            b.update(folder=os.path.basename(d), dir=d, tree="workshop", run="workshop")
            self.third[pid] = b

    def close(self, want, pools):
        got, missing = B.closure(want, pools + [self.third])
        return B.order(got), missing

    def of_units(self, units):
        """The list of many finished mods. Baroque Biomes, whose parts they are, stands there by its id (B.biomes_stub)."""
        want = [b for n, b in self.one.items() if self.owner[n] in units]
        got, missing = B.closure(want, [B.by_pid(self.one), self.third])
        whole = B.biomes_stub(got, store()) if len(units) > 2 else got
        return B.order(whole), [m for m in missing if m not in {b["pid"] for b in whole}]

    def of_run(self, mod):
        r = self.inv["runs"][mod]["folders"]
        return self.close(list(r.values()), [B.by_pid(r), B.by_pid(self.one)])

    def trees(self, lst):
        return [(b["folder"], b["tree"]) for b in lst]

    def alone(self):
        """One row a finished run for plan.cells: its folders, its list, the list without them, its own biomes."""
        out = []
        for mod in sorted(self.inv["runs"]):
            r = self.inv["runs"][mod]["folders"]
            lst, _miss = self.of_run(mod)
            own = r.get(B.own_folder(mod))
            biomes = B.home_biomes(B.export(own, store())) if own else []
            named = [b for b in biomes if mod.lower() in b.lower().replace("_", "")] or biomes
            out.append({"name": mod, "units": [mod], "trees": self.trees(lst), "biomes": named[:3],
                        "without": self.trees([b for b in lst if b["folder"] not in r])})
        return out

    def lst(self, cell):
        """-> (builds in the game's order, ids that nobody has, the builds under test) of one cell."""
        if cell["kind"] in ("alone", "again"):
            lst, miss = self.of_run(cell["name"])
            r = self.inv["runs"][cell["name"]]["folders"]
            return lst, miss, [b for b in lst if b["folder"] in r]
        if cell["kind"] == "without":
            r = self.inv["runs"][cell["name"]]["folders"]
            lst, miss = self.of_run(cell["name"])
            return [b for b in lst if b["folder"] not in r], miss, []
        lst, miss = self.of_units(set(cell["units"]))
        return lst, miss, [b for b in lst if b["run"] != "workshop"]


def open_cells(lists, all_rows):
    """The shared engine's folders are on nearly every list alone already, so a pair with them is no new play."""
    own = read_json(os.path.join(home(), "owners.json"), {"pairs": []})
    pairs = [tuple(p) for p in own["pairs"] if p[0] >= 8 and B.SHARED_RUN not in p[1:3]]
    return P.cells(lists.units, lists.alone(), pairs, all_rows, lambda us: lists.trees(lists.of_units(set(us))[0]))


# -------------------------------------------------------------------- one play
def set_up(g, lists, cell):
    lst, missing, tested = lists.lst(cell)
    have = B.workshop([g.mods])
    src = {}
    for b in lst:
        if b["run"] == "workshop" and b["pid"] in have and not os.path.isfile(os.path.join(have[b["pid"]], ".idle_play")):
            continue
        src[b["folder"]] = (B.export(b, store()), b["tree"])
    g.down()
    g.put_mods(src)
    g.put_list(B.BASE + [b["pid"] for b in lst])
    return lst, missing, tested, g.up()


def play_cell(g, lists, cell, stop=lambda: False, say=print):
    """One play from a stopped game to its row. A fault of the game or of the bridge is a row too: it says so and is no reading of a mod."""
    import play
    t = time.time()
    row = dict(cell, at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), game=g.name)
    try:
        lst, missing, tested, up_s = set_up(g, lists, cell)
        row.update(trees=sorted("%s@%s" % (b["folder"], b["tree"]) for b in lst), versions=[B.label(b) for b in tested], missing=missing, upS=up_s)
        turn = P.TOGETHER.index(cell["biome"]) if cell["biome"] in P.TOGETHER else 0
        quick = cell["days"] < 5
        play.play(g, cell["biome"], days=cell["days"], row=row, folders=[B.export(b, store()) for b in tested], turn=turn, say=say, stop=stop,
                             raid=1 if quick else 4 if cell["days"] > 6 else 2, show=2 if quick else 6 if cell["days"] > 6 else 3,
                             save=3 if quick else 8 if cell["days"] > 6 else 4)
        if cell["kind"] == "together" and P.whole(row):
            double_owners(g, lists, lst)
    except Exception as e:  # noqa: BLE001 - the row names what stopped the play; the lane goes on
        row["ended"] = "FAULT: %s: %s" % (type(e).__name__, str(e)[:600])
        row["trace"] = traceback.format_exc()[-1500:]
        row["logTail"] = log_tail(g)
    row["wallS"] = round(time.time() - t)
    return row


def double_owners(g, lists, lst):
    """The whole list stands loaded: write the game's own patch list, and from it the pairs that own one thing twice (owners.py)."""
    import owners as O
    trees = sorted("%s@%s" % (b["folder"], b["tree"]) for b in lst)
    path = os.path.join(home(), "patches.json")
    previous = read_json(path, {})
    if previous.get("trees") == trees and previous.get("separateOverloads"):
        return
    ours = [b for b in lst if b["run"] != "workshop"]
    got = dict(patches(g, O.type_names([B.sources(b, store()) for b in ours])), trees=trees)
    owner = {b["folder"]: lists.owner.get(b["folder"], "main:" + b["folder"]) for b in ours}
    found, _dyn = O.look({b["folder"]: B.export(b, store()) for b in ours}, {b["folder"]: B.sources(b, store()) for b in ours}, owner, got["methods"])
    write_json(os.path.join(home(), "owners.json"), {"found": found, "owner": owner, "pairs": O.pairs(found, owner), "patches": "patches.json"})
    write_json(path, dict(got, separateOverloads=True))


def read_json(path, none=None):
    """-> what write_json wrote, or `none` when nothing did."""
    if not os.path.exists(path):
        return none
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path, what):
    with open(path + ".new", "w", encoding="utf-8") as fh:
        json.dump(what, fh, indent=1)
    os.replace(path + ".new", path)


def log_tail(g, n=4000):
    try:
        with open(g.log(), "rb") as fh:
            fh.seek(max(0, os.path.getsize(g.log()) - n))
            return fh.read().decode("utf-8", "replace")
    except OSError as e:
        return "COULD NOT LOOK: %s" % e


# -------------------------------------------------------------------- the machine and the lock
def waits(name):
    """Does another run wait for this game? The lock's own queue says so."""
    sys.path.append(RIMFLOW)
    import game_lock
    import game_wait
    return bool(game_wait.live_tickets(game_lock.lock_path(game_lock.check_game(name))))


def nomad(run=subprocess.run):
    """-> {"load5", "freeGB", "idleS"}, or {"could_not_look": why}: a laptop that does not answer is no idle laptop."""
    p = run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "nomad",
             "sysctl -n vm.loadavg; df -g /System/Volumes/Data | tail -1; ioreg -c IOHIDSystem | grep HIDIdleTime | head -1"],
            capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=CALL_S)
    if p.returncode:
        return {"could_not_look": "ssh nomad: %s" % (p.stderr.strip()[-200:] or p.returncode)}
    return read_nomad(p.stdout)


def read_nomad(text):
    m = re.search(r"\{\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)", text)
    d = re.search(r"^/dev/\S+\s+\d+\s+\d+\s+(\d+)\s", text, re.M)
    i = re.search(r"HIDIdleTime\"?\s*=\s*(\d+)", text)
    if not (m and d and i):
        return {"could_not_look": "Nomad's answer was not read: %s" % text[:200]}
    return {"load5": float(m.group(2)), "freeGB": float(d.group(1)), "idleS": int(i.group(1)) / 1e9}


def room(r, lanes):
    """-> why no (further) lane may play on Nomad, or None. `lanes`: how many play there now."""
    if "could_not_look" in r:
        return "COULD NOT LOOK at Nomad: %s" % r["could_not_look"]
    if r["freeGB"] <= NOMAD_FREE_GB:
        return "Nomad has %.0f GB free, the line is over %.0f" % (r["freeGB"], NOMAD_FREE_GB)
    if r["load5"] >= NOMAD_LOAD5:
        return "Nomad's 5-minute load is %.1f, the line is under %.0f" % (r["load5"], NOMAD_LOAD5)
    if r["idleS"] < AWAY_S and lanes >= 1:
        return "he uses Nomad now, and one lane plays there"
    return None


# -------------------------------------------------------------------- lane and tick
def lane(name, once=None, given=None):
    """Plays on a held game, cell after cell. Two lanes of one machine never play one cell: each cell's key is locked for the time of its
    play. given: the cells of a lane on Guardian, which Archmagi's tick chose and keeps from its own lanes."""
    import game
    g = game.Game(name)
    end = time.time() + (LANE_MIN - 20) * 60
    tried, n = set(), 0
    try:
        while True:
            lists = Lists()
            have = P.done(rows())
            todo = [c for c in ([c for c in given if P.open_cell(c, have)] if given is not None else free_cells(open_cells(lists, rows()))) if c["key"] not in tried and (once is None or c["key"] == once)]
            cell = None
            for c in todo:
                lk = locked("cell-" + c["key"])
                if lk.__enter__():
                    cell = c
                    break
            if cell is None:
                print("%s: no open cell" % name)
                break
            tried.add(cell["key"])
            print("%s %s: %s %s on %s, %d days (%s); %d cells open" % (time.strftime("%H:%M"), name, cell["kind"], cell["name"], cell["biome"],
                                                                      cell["days"], cell["why"][:120], len(todo)), flush=True)
            row = play_cell(g, lists, cell, stop=lambda: waits(name), say=lambda x: print("   " + x, flush=True))
            add_row(row)
            lk.__exit__()
            n += 1
            print("   -> %s; %s days, %s s" % (row["ended"][:300], row.get("days"), row["wallS"]), flush=True)
            table()
            why = "another run waits for this game" if waits(name) else "its time is over" if time.time() > end else (
                room(nomad(), sum(running(n) for n in NOMAD if n != name)) if name in NOMAD else None)
            if why or once:
                print("%s: the lane ends after %d plays: %s" % (name, n, why or "one cell was asked for"))
                break
    finally:
        g.down()
        g.restore()
    return n


def unit(name):
    return "rm-idle-play-lane-%s" % name.lower()


def running(name):
    p = subprocess.run(["systemctl", "--user", "is-active", unit(name)], capture_output=True, text=True, timeout=CALL_S)
    return p.stdout.strip() in ("active", "activating")


FAMILY = "idle_play"


def off():
    """-> why no idle play may start now (`./pipe off family:idle_play`, or a stop of everything), or None."""
    sys.path.append(RIMFLOW)
    import control
    try:
        return control.blocked({"family": FAMILY})
    except control.Unreadable as e:
        return "COULD NOT LOOK at the control store: %s" % e


def free(names):
    """-> the games of `names` that nobody holds, nobody waits for, and no lane of this program plays on. A place that is kept for a
    waiter that went away is no waiter: it comes back to a game that this program gives back at its next stop."""
    sys.path.append(RIMFLOW)
    import game_lock
    return [n for n in names if not running(n) and game_lock.query(game_lock.check_game(n)).get("state") == "FREE" and not waits(n)]


def tick():
    why = off()
    if why:
        print("no lane starts: %s" % why)
        return 1 if why.startswith("COULD NOT LOOK") else 0
    said, lists = fetch(), Lists()
    cells = free_cells(open_cells(lists, rows()))
    table()
    pages(lists, rows())
    print("%d cells open%s" % (len(cells), "" if cells else ": every finished build has its readings"))
    looked = {}
    rc = nomad_part(cells, looked)
    rc = guardian_part(cells) or rc
    print(said) if said else None
    stamp(rc or (1 if said else 0), looked)
    return rc or (1 if said else 0)


def stamp(rc, looked):
    """When the last tick ran and what stood then: `fill.py status` prints it. looked: what room() answered about Nomad and the lanes
    that played there (rimflow/machine_limits.py reads them for `./acct limits`)."""
    rs = rows()
    write_json(os.path.join(home(), "ok.json"), {"at": time.time(), "rc": rc, "rows": len(rs), "last": rs[-1]["at"] if rs else None, **looked})


def nomad_part(cells, looked):
    lanes = [n for n in NOMAD if running(n)]
    to = free(NOMAD)
    said = room(nomad(), len(lanes))
    looked.update(nomad=said, nomad_lanes=len(lanes))
    if said or not to or len(cells) <= len(lanes):
        print("Nomad: %d lanes play, no further one: %s" % (len(lanes), said or ("no headless game is free" if not to else "no cell is left for it")))
        return 1 if said and said.startswith("COULD NOT LOOK") else 0
    return start(to[0])


def ssh(command, text=None, run=subprocess.run):
    env = " ".join("%s=%s" % kv for kv in GUARDIAN_ENV.items())
    return run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-o", "Compression=yes", GUARDIAN_SSH, "%s %s" % (env, command)], input=text, capture_output=True, text=True, timeout=CALL_S)


def fetch(run=subprocess.run):
    """Guardian's new rows come over -> None, or why they could not be read (the old copy stays). rows.jsonl only grows, at
    hundreds of kB a row, so what the copy here holds does not cross again; a far file that does not start with the copy (voided
    and begun anew) comes whole. The last row stays there until its line has ended."""
    path = os.path.join(home(), "rows.guardian.jsonl")
    have = b""
    if os.path.exists(path):
        with open(path, "rb") as fh:
            have = fh.read()
    far = ('f=$IDLE_PLAY_HOME/rows.jsonl; if [ ! -e $f ]; then echo WHOLE; '
           'elif [ "$(head -c %d $f | sha256sum | cut -c1-64)" = %s ]; then echo MORE; tail -c +%d $f || exit 1; '
           'else echo WHOLE; cat $f || exit 1; fi; echo END' % (len(have), hashlib.sha256(have).hexdigest(), len(have) + 1))
    p = ssh("bash -c '%s'" % far, run=run)
    mode, _, rest = p.stdout.partition("\n")
    if p.returncode or mode not in ("MORE", "WHOLE") or not rest.endswith("END\n"):
        return "COULD NOT LOOK at Guardian's rows: %s" % (p.stderr.strip()[-200:] or "the answer was cut short")
    new = rest[:-4]
    new = new[:new.rfind("\n") + 1]
    for x in new.splitlines():
        if x.strip():
            json.loads(x)
    with open(path + ".new", "wb") as fh:
        fh.write((have if mode == "MORE" else b"") + new.encode("utf-8"))
    os.replace(path + ".new", path)
    return None


def guardian_part(cells, run=subprocess.run, now=None):
    """Gives Guardian the last cells that it can play, so that Nomad's lanes and Guardian's go toward each other from the two ends. A
    whole-list play stays here: its patch list is written beside this machine's rows."""
    sys.path.append(RIMFLOW)
    import host_work_switch
    why = host_work_switch.switched("stevedesktop")
    if why:
        print("Guardian: no lane starts: %s" % why)
        return 0
    give = [c for c in cells if c["kind"] in ("alone", "again", "without", "pair")][-GIVE:]
    if not give:
        print("Guardian: no cell is left for it")
        return 0
    p = ssh("python3 %s take" % GUARDIAN_FILL, json.dumps(give), run=run)
    print("Guardian: %s" % (p.stdout.strip() or p.stderr.strip()[-300:]))
    if p.returncode == 0:
        path = os.path.join(home(), "given.json")
        old = read_json(path, {})
        t = now or time.time()
        write_json(path, dict({k: v for k, v in old.items() if t - v <= GIVEN_S}, **{c["key"]: t for c in give}))
    return 0 if p.returncode in (0, TAKEN_NOT) else 1


TAKEN_NOT = 3                        # `take` started no lane, for a reason that is no fault


def take(text):
    """On Guardian: a lane for the given cells on a free headless game, when the machine is under its load line."""
    sys.path.append(RIMFLOW)
    import machine_line
    over, why = machine_line.over_line(machine_line.read_local())
    to = free(GUARDIAN)
    if over is not False or not to:
        print("no lane starts: %s" % (("the load: %s" % why) if over is not False else "no headless game is free"))
        return 1 if over is None else TAKEN_NOT
    path = os.path.join(home(), "lanes", to[0] + ".cells.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    write_json(path, json.loads(text))
    return start(to[0], path)


def start(name, cells_file=None):
    log = os.path.join(home(), "lanes", name + ".log")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    keep = ["--setenv=%s=%s" % (k, os.environ[k]) for k in (*GUARDIAN_ENV, "HANSOLO_ROOT", "PATH") if os.environ.get(k)]
    p = subprocess.run(["systemd-run", "--user", "--collect", "--unit", unit(name), "-p", "StandardOutput=append:" + log,
                        "-p", "StandardError=append:" + log, "-p", "TimeoutStopSec=%d" % CALL_S, "--setenv=PYTHONUNBUFFERED=1", "--setenv=RIMFLOW_SEAT=BENCH",
                        *keep, sys.executable, os.path.join(RIMFLOW, "game_lock.py"), "run", name,
                        "--for", "idle filler: long plays of the finished mods, no picture; gives the game back when a run waits (about %d min)" % LANE_MIN,
                        "--despite-old-companion", "the plays use only tools that the installed companion has", "--",
                        sys.executable, os.path.abspath(__file__), "lane", name, *([cells_file] if cells_file else [])], capture_output=True, text=True, timeout=CALL_S)
    print("%s: %s" % (name, "a lane starts" if p.returncode == 0 else "NOT STARTED: " + p.stderr.strip()[-300:]))
    return 1 if p.returncode else 0


# -------------------------------------------------------------------- the table and the pages
COLUMNS = ("at", "kind", "name", "versions", "biome", "days", "ended", "errors", "warnings", "msPerTick", "msPerTickLast", "worstFrameMs", "heapStartMB",
           "heapEndMB", "heapPerDayMB", "pawnsEnd", "colonistsLost", "saveMB", "loadS", "costliest", "mods", "game", "key")


def flat(r):
    daily = r.get("daily") or []
    calm = [d for d in daily if d["ticks"] >= 30000]
    ms = [d["msPerTick"] for d in calm if d["msPerTick"] is not None]
    heap = [d["heapMB"] for d in daily if d.get("heapMB")]
    did = r.get("did") or {}
    before = [d["heapMB"] for d in daily if d.get("heapMB") and d["day"] < (did.get("save") or {}).get("day", 99) and d["day"] > 1]
    tops = (r.get("timing") or {}).get("things")
    return {"at": r.get("at"), "kind": r["kind"], "name": r["name"], "versions": "; ".join(r.get("versions") or [])[:300], "biome": r["biome"],
            "days": r.get("days"), "ended": str(r.get("ended"))[:160], "errors": len(P.faults(r)), "warnings": len(P.faults(r, ("Warning",))),
            "msPerTick": round(sum(ms) / len(ms), 4) if ms else None, "msPerTickLast": ms[-1] if ms else None,
            "worstFrameMs": max((d["worstFrameMs"] for d in daily), default=None), "heapStartMB": (r.get("heapStart") or {}).get("usedMB"),
            "heapEndMB": heap[-1] if heap else None, "heapPerDayMB": round((before[-1] - before[0]) / (len(before) - 1), 2) if len(before) > 1 else None,
            "pawnsEnd": daily[-1]["pawns"]["all"] if daily else None, "colonistsLost": sum(x["came"] or 0 for x in did.get("newColonists") or []),
            "saveMB": (did.get("save") or {}).get("saveMB"), "loadS": (did.get("save") or {}).get("loadS"),
            "costliest": "; ".join("%s %s" % (t[0], t[2]) for t in tops[:3]) if isinstance(tops, list) else tops,
            "mods": len(r.get("trees") or []), "game": r.get("game"), "key": r["key"]}


def table():
    with locked("table", wait=True):
        path = os.path.join(home(), "table.csv")
        with open(path + ".new", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, COLUMNS)
            w.writeheader()
            for r in rows():
                w.writerow(flat(r))
        os.replace(path + ".new", path)
    return path


def page(name, label, found):
    """One page of findings of one mod, in the form that a fix pass counts (`~/hansolo/harness/fix_batch.py`: `## F1. ...`)."""
    out = ["# Long idle plays: %s" % name, "", "Build: %s. Each fault below came in two plays of this build, or it comes at every start with it, and it does "
           "not come on the same list without the mod. No picture was looked at." % label, ""]
    start, play = [f for f in found if P.loading(f[1])], [f for f in found if not P.loading(f[1])]
    if start:
        # One bad patch gives twenty of these lines, so the lines of the start are one finding.
        first = " ".join(start[0][1]["text"].split())
        out += ["## F1. %d red lines while the list loads, the first: %s" % (len(start), first[:140].replace("#", "")), "",
                "- When: at every start of the mod's own list (`fill.py play <game> %s`)." % start[0][2][0]["key"], "- Lines:", ""]
        out += ["  - `%s`" % " ".join(m["text"].split())[:400].replace("`", "'") for _s, m, _at in start] + [""]
    for i, (_sig, m, at) in enumerate(play, 2 if start else 1):
        r0 = at[0]
        n = max(P.faults(r)[_sig]["count"] for r in at)
        days = [d for d in m["days"] if d != "start"]
        out += ["## F%d. %s" % (i, " ".join(m["text"].split())[:180].replace("#", "")), "",
                "- When: %d times in one play of %s days, first on day %s; seen in %d plays." % (n, r0.get("days"), days[0] if days else "?", len(at)),
                "- Scene: %s, map 200 x 200, 5 colonists in a stone house, a raid of 350 points on day 4, one of each of the mod's things on day 6, save and load "
                "on day 8 (`fill.py play <game> %s`)." % (r0["biome"], r0["key"])]
        out += ["- Nearest methods: %s" % ", ".join("`%s`" % f for f in m["frames"][:4])] if m.get("frames") else []
        out += ["", "```", (m.get("stack") or m["text"])[:1800], "```", ""]
    return "\n".join(out)


def deliver(run, text):
    """The page goes into the run's own inbox, where its next fix pass reads it: one unread page a run, and never the same faults of the
    same build twice."""
    def told(t):
        return sorted(re.sub(r"^## F\d+", "##", x) for x in t.splitlines() if x.startswith(("Build: ", "## F", "  - `")))
    box = os.path.join(B.HANSOLO, "runs", run, "inbox")
    if not os.path.isdir(os.path.dirname(box)):
        return False
    old = [p for d in (box, os.path.join(box, "read")) for p in sorted(glob.glob(os.path.join(d, "*_" + PAGE)))]
    for p in old:
        with open(p, encoding="utf-8") as fh:
            if told(fh.read()) == told(text):
                return False
    os.makedirs(box, exist_ok=True)
    with open(os.path.join(box, "%s_%s" % (time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()), PAGE)), "w", encoding="utf-8") as fh:
        fh.write(text)
    for p in old:
        if os.path.dirname(p) == box:
            os.remove(p)
    return True


def pages(lists, all_rows):
    """outbox/findings/<Mod>.md for each finished build with a proved fault, and the same page to its run; the page of a mod with none goes
    away."""
    to = os.path.join(home(), "outbox", "findings")
    os.makedirs(to, exist_ok=True)
    by, out = P.done(all_rows), []
    for a in lists.alone():
        found = P.proved(a, by)
        path = os.path.join(to, a["name"] + ".md")
        if found:
            own = lists.inv["runs"][a["name"]]["folders"]
            text = page(a["name"], "; ".join(B.label(b) for b in own.values()), found)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            deliver(lists.inv["runs"][a["name"]]["run"], text)
            out.append(path)
        elif os.path.exists(path):
            os.remove(path)
    return out


# -------------------------------------------------------------------- the game's own patch list
def patches(g, types):
    """-> {"total": n, "read": n, "methods": [{method, type, by: [{kind, assembly, patch, priority}]}]} of the running game. The bridge answers
    one type at a time, so every type name of the game and of the mods is asked; `total` against `read` says what was missed."""
    m = re.search(r"\((\d+) total\)", str(g.sc("HarmonyLib.Harmony", "GetAllPatchedMethods").get("result")))
    out, seen = [], set()
    for t in types:
        r = g.call("jawa/harmony_patches", typeName=t)
        occurrences = Counter()
        for x in r.get("methods") or []:
            by = [{"kind": k[:-2] if k.endswith("xes") else k[:-1], "assembly": p["patchAssembly"], "patch": p["patchMethod"], "priority": p["priority"]}
                  for k in ("prefixes", "postfixes", "transpilers", "finalizers") for p in x.get(k) or []]
            # The bridge returns one row per overload, even when their patch lists match.
            contents = (x["declaringType"], x["method"], json.dumps(by))
            occurrences[contents] += 1
            mark = (contents, occurrences[contents])
            if mark not in seen:
                seen.add(mark)
                out.append({"type": x["declaringType"], "method": x["method"], "by": by})
    return {"total": int(m.group(1)) if m else None, "read": len(out), "methods": out}


def status():
    rs = rows()
    w = [r for r in rs if P.whole(r)]
    print("%d plays, %d of them whole, %.0f game days. Lanes now: %s" % (len(rs), len(w), sum(r.get("days") or 0 for r in rs),
                                                                         ", ".join(n for n in NOMAD if running(n)) or "none"))
    if rs:
        print("last: %s %s %s on %s: %s" % (rs[-1]["at"], rs[-1]["kind"], rs[-1]["name"], rs[-1]["biome"], rs[-1]["ended"][:200]))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("verb", choices=("list", "play", "lane", "tick", "take", "table", "status"))
    ap.add_argument("game", nargs="?", help="play, lane: the game that the caller holds")
    ap.add_argument("what", nargs="?", help="play: the cell's key; lane: a file of cells")
    a = ap.parse_args(argv)
    if a.verb in ("play", "lane") and (not a.game or a.verb == "play" and not a.what):
        ap.error("%s needs a game%s" % (a.verb, " and a key" if a.verb == "play" else ""))
    if a.verb == "tick":
        return tick()
    if a.verb == "take":
        return take(sys.stdin.read())
    if a.verb == "status":
        return status()
    if a.verb == "table":
        print(table())
        print("%d pages of findings in %s" % (len(pages(Lists(), rows())), os.path.join(home(), "outbox", "findings")))
        return 0
    if a.verb == "lane":
        lane(a.game, given=read_json(a.what) if a.what else None)
        return 0
    if a.verb == "play":
        return 0 if lane(a.game, once=a.what) else 1
    lists = Lists()
    for x in lists.alone():
        r = lists.inv["runs"][x["name"]]["folders"]
        print("%-20s %-40s %s" % (x["name"], ", ".join(x["biomes"]) or "-", "; ".join(B.label(b) for b in r.values())))
    cs = open_cells(lists, rows())
    print("\n%d open cells" % len(cs))
    for c in cs:
        print("  %s  %-9s %-28s %-24s %2d days  %s" % (c["key"], c["kind"], c["name"][:28], c["biome"], c["days"], c["why"][:90]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
