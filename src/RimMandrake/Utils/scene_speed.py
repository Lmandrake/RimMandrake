#!/usr/bin/env python3
"""scene_speed - which scenes of a mod's range read the same at the game's fastest speed as at speed 1, and which speed each plays at.

Line RIMMANDRAKE_COMPARE_LIVE_SCENES_AT_SPEED_1_AND_AT_THE. The rule it serves: a faster speed counts for a bar only after that
scene's readings agree with speed 1 (src/RimMandrake/Utils/scene_contracts/run.md; two_readings.py for the same habit of
"a verdict only when the reading stands clearly on one side"). Danger it guards: a scene whose claim reads PASS at speed 1 and FAIL
(or never reads) at the fast speed, run fast anyway, so a mod bar is decided by a clock that does not see what a player sees
(a poll that misses a short event, a job that needs real seconds).

Two files per mod, both under design/concepts/<Mod>/version/:
  scene_speeds.json   the comparison record and the declaration in one: per scene {verdict, speed, key, at, game, claims, seconds,
                      runs, set_aside}. `speed` is the scene's default speed while `verdict` is AGREE and the row has no `set_aside`.
                      A valid measurement stands until evidence says it does not apply (design/RimMandrake/standing_rulings.md
                      §A valid measurement stands until evidence says it does not apply). `key` (the scene's fingerprint when it was
                      measured, range_live.scene_fingerprints) and `at` are provenance only: they decide nothing.
                      Only two things set a record aside, and each writes `set_aside` {evidence, at, by}: the `set-aside` command with
                      the evidence in words (a contrary reading, or a named change and why it alters what was measured), and a
                      COMPLETE visit that played the scene at its declared speed and read a measured claim otherwise than speed 1
                      read it (after_visit). A new `compare` of the scene writes a new row.
                      A claim that the scene has now and the record never measured is UNMEASURED for that claim only: the scene
                      still plays at the declared speed (the measured claims stand), `show` and the visit name the claim, and
                      `compare --scene <scene>` measures it.
  (range.json is NOT touched: its bytes are inside every fingerprint, so a field there would stale every saved range.)

    python3 src/RimMandrake/Utils/scene_speed.py compare <Mod> --game <Game> [--n 5] [--scene <name> ...] [--fast Ultrafast]
    python3 src/RimMandrake/Utils/scene_speed.py show <Mod>
    python3 src/RimMandrake/Utils/scene_speed.py set-aside <Mod> <scene> --evidence "<the contrary reading, or the named change and why>"

The core (decide, scene_row, declared_speeds, unmeasured) is pure: no game, no clock. `compare` runs `range_live.py visit` per scene, speed and run,
each a process of its own (its bridge split row is then one row), and then writes the record. Wall time is never compared for
agreement. Tests: src/RimMandrake/Utils/selftest_scene_speed.py.
"""
import json
import os
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SLOW, FAST = "Normal", "Ultrafast"
AGREE, DIFFER, UNDECIDED = "AGREE", "DIFFER", "UNDECIDED"
MIN_RUNS = 5          # the brief's number of runs of each speed; fewer than this is UNDECIDED, never AGREE
FILE = "scene_speeds.json"
# Danger: a visit whose game hangs would hold the game and this run for ever. The longest scene measured (UtilityCreatures
# sc_left_to_nature, 2026-12-14) took 254 s at speed 1; the limit is 14 times that. Never a speed bar: a visit that hits it is UNMEASURED.
VISIT_HANG_S = 3600


def path(root, mod):
    return os.path.join(root, "design", "concepts", mod, "version", FILE)


def _values(runs, speed):
    """-> {claim: sorted distinct readings} over the runs of one speed."""
    out = {}
    for r in runs:
        if r.get("speed") != speed:
            continue
        for claim, value in (r.get("claims") or {}).items():
            out.setdefault(claim, set()).add(str(value))
    return {k: sorted(v) for k, v in out.items()}


def decide(runs, slow=SLOW, fast=FAST, min_runs=MIN_RUNS):
    """-> {verdict, claims: {claim: {verdict, slow: [readings], fast: [readings], why}}, why}.
    runs: [{speed, claims: {claim: reading}, wall_s, ticks}], one per run of one scene.
    A claim AGREEs when every run of both speeds read it the same way; it DIFFERs when the readings of the two speeds share no
    value (each speed's runs read it consistently enough that no run of one speed read what the other read); it is UNDECIDED
    otherwise (a claim that reads both ways at one speed is not stable enough to tell the speeds apart; a claim a run did not
    read is not a reading of either side). A scene AGREEs when every claim AGREEs, DIFFERs when any claim DIFFERs, else is UNDECIDED.
    Fewer than `min_runs` runs of a speed, or no claim read, is UNDECIDED (not enough looked at), never AGREE."""
    n_slow = sum(1 for r in runs if r.get("speed") == slow)
    n_fast = sum(1 for r in runs if r.get("speed") == fast)
    a, b = _values(runs, slow), _values(runs, fast)
    claims = {}
    for claim in sorted(set(a) | set(b)):
        sa, sb = a.get(claim, []), b.get(claim, [])
        if not sa or not sb or any(claim not in (r.get("claims") or {}) for r in runs if r.get("speed") in (slow, fast)):
            claims[claim] = dict(verdict=UNDECIDED, slow=sa, fast=sb,
                                 why="at least one run did not read this claim")
        elif len(sa) == 1 and sa == sb:
            claims[claim] = dict(verdict=AGREE, slow=sa, fast=sb, why="every run of both speeds read %s" % sa[0])
        elif not set(sa) & set(sb):
            claims[claim] = dict(verdict=DIFFER, slow=sa, fast=sb,
                                 why="speed 1 read %s; the fastest speed read %s" % (" and ".join(sa), " and ".join(sb)))
        else:
            claims[claim] = dict(verdict=UNDECIDED, slow=sa, fast=sb,
                                 why="a speed read it both ways (speed 1: %s; fastest: %s)" % (" and ".join(sa), " and ".join(sb)))
    if not claims:
        return dict(verdict=UNDECIDED, claims={}, why="no claim was read")
    if n_slow < min_runs or n_fast < min_runs:
        return dict(verdict=UNDECIDED, claims=claims,
                    why="%d runs at speed 1 and %d at the fastest speed; %d of each are needed" % (n_slow, n_fast, min_runs))
    verdicts = {c["verdict"] for c in claims.values()}
    if DIFFER in verdicts:
        names = sorted(k for k, c in claims.items() if c["verdict"] == DIFFER)
        return dict(verdict=DIFFER, claims=claims, why="differs on " + ", ".join(names))
    if verdicts == {AGREE}:
        return dict(verdict=AGREE, claims=claims, why="all %d claims read the same at both speeds in all %d runs" % (len(claims), n_slow + n_fast))
    names = sorted(k for k, c in claims.items() if c["verdict"] != AGREE)
    return dict(verdict=UNDECIDED, claims=claims, why="not decided: " + ", ".join(names))


def seconds(runs, speed, field="wall_s"):
    """-> the median of a field over the runs of one speed, None when no run of that speed has it (never 0 for missing)."""
    vals = [r[field] for r in runs if r.get("speed") == speed and isinstance(r.get(field), (int, float))]
    return statistics.median(vals) if vals else None


def scene_row(runs, key, slow=SLOW, fast=FAST):
    """-> the record row of one scene: the decision, the speed it declares, the medians and every run."""
    d = decide(runs, slow, fast)
    s_slow, s_fast = seconds(runs, slow), seconds(runs, fast)
    saved = round(s_slow - s_fast, 1) if s_slow is not None and s_fast is not None else None
    return dict(verdict=d["verdict"], speed=fast if d["verdict"] == AGREE else slow, key=key, why=d["why"], claims=d["claims"],
                seconds={"slow": s_slow, "fast": s_fast, "saved_per_visit": saved}, runs=runs)


class Refused(Exception):
    """A set-aside that cannot be written: no evidence in words, or no record of the scene."""


def _load(root, mod):
    """-> the record, or None when there is none or it cannot be read."""
    try:
        with open(path(root, mod), encoding="utf-8") as f:
            rec = json.load(f)
    except (OSError, ValueError):
        return None
    return rec if isinstance(rec, dict) else None


def _rows(rec):
    scenes = (rec or {}).get("scenes")
    return {k: v for k, v in scenes.items() if isinstance(v, dict)} if isinstance(scenes, dict) else {}


def declared_speeds(root, mod):
    """-> {scene: speed} for each scene of the mod whose record says AGREE and was not set aside. The record's key decides nothing.
    A scene with no record, a verdict other than AGREE or a record set aside is not in the answer: it plays at speed 1."""
    return {name: row["speed"] for name, row in _rows(_load(root, mod)).items()
            if row.get("verdict") == AGREE and row.get("speed") not in (None, SLOW) and not row.get("set_aside")}


def unmeasured(root, mod, spec):
    """-> {scene: [claim, ...]} for each scene that has a record and a claim now (`spec`: range.json, its scenes' `bars`) that the
    record never measured. Only that claim is unmeasured; the record's measured claims stand."""
    rows, out = _rows(_load(root, mod)), {}
    for sc in (spec or {}).get("scenes") or []:
        row = rows.get(sc.get("name"))
        if row is None:
            continue
        new = [sc["name"] + "." + b for b in sc.get("bars") or [] if sc["name"] + "." + b not in (row.get("claims") or {})]
        if new:
            out[sc["name"]] = new
    return out


def _put_aside(root, mod, scene, evidence, by, now):
    rec = _load(root, mod)
    if scene not in _rows(rec):
        raise Refused("no speed record of scene %s in %s" % (scene, path(root, mod)))
    rec["scenes"][scene]["set_aside"] = dict(evidence=evidence, at=now(), by=by)
    _write_at(path(root, mod), rec)


def set_aside(root, mod, scene, evidence, now=time.time):
    """Set a scene's record aside on evidence in words: a later reading that contradicts it, or a named change and why it alters what
    was measured. The burden is on the one who sets it aside; the scene then plays at speed 1 until a new `compare`."""
    if not isinstance(evidence, str) or not evidence.strip():
        raise Refused("a record is set aside only on evidence: --evidence \"<the contrary reading, or the named change and why it "
                      "alters the reading>\"")
    _put_aside(root, mod, scene, evidence.strip(), "set-aside", now)


def after_visit(root, mod, out, declared, now=time.time):
    """After a range visit: for each scene that played at its declared speed (`declared`: {scene: speed}) in a COMPLETE visit (`out`,
    the JSON of range_live.py visit), compare each claim it read with the record's speed-1 readings. A claim read (a value other than
    UNREAD) otherwise than every speed-1 run read it sets the record aside, that reading its evidence. A claim the record never
    measured is named UNMEASURED and sets nothing aside. -> lines to print."""
    if (out or {}).get("state") != "COMPLETE" or not declared:
        return []
    notes, rows = [], _rows(_load(root, mod))
    for name, speed in sorted(declared.items()):
        row = rows.get(name)
        if row is None or row.get("set_aside"):
            continue
        got = read_run(dict(scenes={name: ((out.get("scenes") or {}).get(name) or {})}), speed, 0)["claims"]
        differ = []
        for claim, value in sorted(got.items()):
            known = ((row.get("claims") or {}).get(claim) or {}).get("slow")
            if not known:
                notes.append("%s UNMEASURED at %s: the record never measured it; compare --scene %s measures it" % (claim, speed, name))
            elif value != "UNREAD" and value not in known:
                differ.append("%s read %s at %s; speed 1 read %s" % (claim, value, speed, " and ".join(known)))
        if differ:
            _put_aside(root, mod, name, "a COMPLETE visit at the declared speed: " + "; ".join(differ), "a fast visit", now)
            notes.append("%s SET ASIDE: %s (the scene plays at speed 1 until compare)" % (name, "; ".join(differ)))
    return notes


def read_run(out, speed, wall_s):
    """-> one run record from the JSON that `range_live.py visit --scene S` prints: each claim's reading, the ticks the scene's s.run
    calls advanced, the wall seconds (the process's, and the scene's own), the run's speed. A claim whose value is missing reads UNREAD."""
    scenes = (out or {}).get("scenes") or {}
    claims, ticks, own = {}, 0, None
    for name, row in scenes.items():
        for bar, rd in (row.get("readings") or {}).items():
            claims[name + "." + bar] = str((rd or {}).get("value", "UNREAD")) if isinstance(rd, dict) else "UNREAD"
        ticks += sum(int(r.get("ticks") or 0) for r in (row.get("runs") or []))
        own = (own or 0) + (row.get("wall_seconds") or 0)
    return dict(speed=speed, claims=claims, ticks=ticks, wall_s=round(wall_s, 1), scene_wall_s=round(own, 1) if own is not None else None,
                state=(out or {}).get("state"))


def _visit(mod, game, scene, speed):
    """One visit of one scene at one speed, a process of its own. -> (run record, tail of stderr)."""
    cmd = [sys.executable, os.path.join(HERE, "range_live.py"), "visit", mod, "--game", game, "--scene", scene, "--speed", speed]
    t0 = time.monotonic()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=VISIT_HANG_S)
    except subprocess.TimeoutExpired as e:
        rec = read_run(None, speed, time.monotonic() - t0)
        rec["could_not_read"] = "UNMEASURED: the visit did not end in %d s (the hang limit, not a speed bar): %s" % (VISIT_HANG_S, str(e)[:200])  # cut-ok: the command line of a hung visit, a display of the cause
        return rec
    wall = time.monotonic() - t0
    text = p.stdout
    start = text.find("{")
    end = text.rfind("\n}")
    try:
        out = json.loads(text[start:end + 2]) if start >= 0 and end > start else None
    except ValueError:
        out = None
    rec = read_run(out, speed, wall)
    rec["rc"] = p.returncode
    if out is None:
        rec["could_not_read"] = (p.stdout + p.stderr)[-400:]  # cut-ok: the tail of an unreadable visit output, a display of the cause
    return rec


def compare(mod, game, scenes, n, fast=FAST, visit=_visit, now=time.time):
    """Run each scene n times at speed 1 and n times at `fast`, alternating, and write the record. -> the record."""
    sys.path.insert(0, HERE)
    import range_live
    spec = range_live.config(ROOT, mod)
    keys = range_live.scene_fingerprints(ROOT, mod, spec)
    names = scenes or [row["name"] for row in spec["scenes"]]
    rec = dict(schema=1, mod=mod, game=game, at=now(), fast=fast, n=n, scenes={})
    for name in names:
        runs = []
        for i in range(n):
            for speed in (SLOW, fast):            # alternate so a drift of the game between runs falls on both speeds
                r = visit(mod, game, name, speed)
                r["run"] = i + 1
                runs.append(r)
        rec["scenes"][name] = dict(scene_row(runs, keys[name], SLOW, fast), at=now(), game=game)
        on_disk = _load(ROOT, mod) or {}          # the other scenes' records stand: a compare of one scene writes only its row
        _write_at(path(ROOT, mod), dict(rec, scenes=dict(_rows(on_disk), **rec["scenes"])))
    return rec


def _write_at(p, rec):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, p)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("verb", choices=("compare", "show", "set-aside"))
    ap.add_argument("mod")
    ap.add_argument("scene_name", nargs="?", help="set-aside: the scene")
    ap.add_argument("--evidence", help="set-aside: the contrary reading, or the named change and why it alters the reading")
    ap.add_argument("--game")
    ap.add_argument("--n", type=int, default=MIN_RUNS)
    ap.add_argument("--scene", action="append")
    ap.add_argument("--fast", default=FAST)
    a = ap.parse_args(argv)
    if a.verb == "set-aside":
        if not a.scene_name:
            ap.error("set-aside names the scene")
        try:
            set_aside(ROOT, a.mod, a.scene_name, a.evidence)
        except Refused as e:
            print("REFUSED: %s" % e)
            return 2
        print("%s %s SET ASIDE: plays at speed 1 until compare. Evidence: %s" % (a.mod, a.scene_name, a.evidence.strip()))
        return 0
    if a.verb == "show":
        if not os.path.isfile(path(ROOT, a.mod)):
            print("NO RECORD: %s has no %s; every scene plays at speed 1" % (a.mod, path(ROOT, a.mod)))
            return 0
        rec = _load(ROOT, a.mod)
        if rec is None:
            print("COULD NOT LOOK: %s does not read as a JSON object" % path(ROOT, a.mod))
            return 2
        import range_live
        declared = declared_speeds(ROOT, a.mod)
        new = unmeasured(ROOT, a.mod, range_live.config(ROOT, a.mod))
        for name, row in sorted(_rows(rec).items()):
            sec = row.get("seconds") or {}
            print("%-22s %-9s plays at %-10s slow %s s, fast %s s, saved %s s  %s" % (
                name, row.get("verdict"), declared.get(name, SLOW), sec.get("slow"), sec.get("fast"), sec.get("saved_per_visit"), row.get("why")))
            if row.get("set_aside"):
                print("    SET ASIDE by %s: %s" % (row["set_aside"].get("by"), row["set_aside"].get("evidence")))
            for claim in new.get(name, []):
                print("    %s UNMEASURED at speed: the record never measured it (compare --scene %s)" % (claim, name))
        return 0
    if not a.game:
        ap.error("--game names the free game this run holds")
    rec = compare(a.mod, a.game, a.scene, a.n, a.fast)
    for name, row in rec["scenes"].items():
        print("%s %s %s" % (name, row["verdict"], row["why"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
