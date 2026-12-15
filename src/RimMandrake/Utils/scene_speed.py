#!/usr/bin/env python3
"""scene_speed - which scenes of a mod's range read the same at the game's fastest speed as at speed 1, and which speed each plays at.

Line RIMMANDRAKE_COMPARE_LIVE_SCENES_AT_SPEED_1_AND_AT_THE. The rule it serves: a faster speed counts for a bar only after that
scene's readings agree with speed 1 (src/RimMandrake/Utils/scene_contracts/run.md; two_readings.py for the same habit of
"a verdict only when the reading stands clearly on one side"). Danger it guards: a scene whose claim reads PASS at speed 1 and FAIL
(or never reads) at the fast speed, run fast anyway, so a mod bar is decided by a clock that does not see what a player sees
(a poll that misses a short event, a job that needs real seconds).

Two files per mod, both under design/concepts/<Mod>/version/:
  scene_speeds.json   the comparison record and the declaration in one: per scene {verdict, speed, key, claims, seconds, runs}.
                      `speed` is the scene's default speed; it is read only while `verdict` is AGREE and `key` equals the scene's
                      fingerprint now (range_live.scene_fingerprints). Any change of an input of the scene changes the key, and the
                      scene is back at speed 1 until the comparison is made again.
  (range.json is NOT touched: its bytes are inside every fingerprint, so a field there would stale every saved range.)

    python3 src/RimMandrake/Utils/scene_speed.py compare <Mod> --game <Game> [--n 5] [--scene <name> ...] [--fast Ultrafast]
    python3 src/RimMandrake/Utils/scene_speed.py show <Mod>

The core (decide, record, declared_speeds) is pure: no game, no clock. `compare` runs `range_live.py visit` per scene, speed and run,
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


def declared_speeds(root, mod, keys):
    """-> {scene: speed} for each scene of the mod whose record says AGREE on the key it has now (`keys`: {scene: fingerprint now}).
    A scene with no record, a verdict other than AGREE or an old key is not in the answer: it plays at speed 1."""
    try:
        with open(path(root, mod), encoding="utf-8") as f:
            rec = json.load(f)
    except (OSError, ValueError):
        return {}
    out = {}
    for name, row in ((rec or {}).get("scenes") or {}).items():
        if (isinstance(row, dict) and row.get("verdict") == AGREE and row.get("speed") not in (None, SLOW)
                and row.get("key") and row.get("key") == (keys or {}).get(name)):
            out[name] = row["speed"]
    return out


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
        rec["scenes"][name] = scene_row(runs, keys[name], SLOW, fast)
        _write(mod, rec)
    return rec


def _write(mod, rec):
    p = path(ROOT, mod)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, p)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("verb", choices=("compare", "show"))
    ap.add_argument("mod")
    ap.add_argument("--game")
    ap.add_argument("--n", type=int, default=MIN_RUNS)
    ap.add_argument("--scene", action="append")
    ap.add_argument("--fast", default=FAST)
    a = ap.parse_args(argv)
    if a.verb == "show":
        try:
            rec = json.load(open(path(ROOT, a.mod), encoding="utf-8"))
        except (OSError, ValueError) as e:
            print("COULD NOT LOOK: %s: %s" % (type(e).__name__, e))
            return 2
        for name, row in sorted(rec.get("scenes", {}).items()):
            print("%-22s %-9s %-10s slow %s s, fast %s s, saved %s s  %s" % (
                name, row["verdict"], row["speed"], row["seconds"]["slow"], row["seconds"]["fast"], row["seconds"]["saved_per_visit"], row["why"]))
        return 0
    if not a.game:
        ap.error("--game names the free game this run holds")
    rec = compare(a.mod, a.game, a.scene, a.n, a.fast)
    for name, row in rec["scenes"].items():
        print("%s %s %s" % (name, row["verdict"], row["why"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
