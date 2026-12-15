#!/usr/bin/env python3
"""scene_speed_pair - does one scene read the same at the fastest speed as at speed 1? One run at each speed from one saved start,
the second with the first's random states written back, compared run by run and reading by reading.

Line RIMMANDRAKE_COMPARE_UTILITYCREATURES_LIVE_SCENES_AT_SPEED_1. The cheap design of design/RimMandrake/whole_run_study_2026-12-15.md
(Part 1, "The cheapest design"): a reading taken while the game is paused at an exact tick cannot depend on the speed unless the
game's own logic depends on frames or on chance; so one run at speed 1, one run at the fastest speed with the first run's random
states (`s.run(rand=...)`), the cast's cell and job recorded on every tick they change, and the two compared. It replaces the 5 x 2
visits of scene_speed.py `compare`, which stays for a claim that is chance by design.
Danger it guards: a scene that reads PASS at speed 1 and something else at the fastest speed, run fast anyway, so a bar is decided by
a clock that does not see what a player sees (a poll that misses a short event, a job that needs real seconds). A wall time is never
compared for agreement.

    python3 src/RimMandrake/Utils/scene_speed_pair.py run <Mod> --game <Game> [--scene S ...] [--fast Ultrafast] [--out DIR] [--extra 2]
    python3 src/RimMandrake/Utils/scene_speed_pair.py compare <slow.json> <fast.json>      offline, two visit outputs
    python3 src/RimMandrake/Utils/scene_speed_pair.py analyze <Mod> --scene S [--scene S2 ...] [--out DIR]     read every saved visit of a scene and write S_final.json
    python3 src/RimMandrake/Utils/scene_speed_pair.py record <Mod> [--scene S ...] [--out DIR]     write scene_speeds.json: with no --scene,
        only when every scene of the range AGREES; with --scene, only the named scenes, each of which must AGREE (the rows of other
        scenes stand; a scene with no row plays at speed 1)

`run` visits each scene by itself (`range_live.py visit --scene S --pair [--pair-rands F]`), a process of its own. When the pair
differs, `--extra N` runs each speed N more times without pinned random states and says whether the difference is the speed or the
scene's own spread (scene_speed.decide). The pure core (flatten, compare_readings, compare_runs, classify) has no game and no clock.
Tests: src/RimMandrake/Utils/selftest_scene_speed_pair.py.
"""
import ast
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import scene_compare  # noqa: E402
import scene_speed  # noqa: E402

SLOW, FAST = scene_speed.SLOW, scene_speed.FAST
AGREES, DIFFERS, COULD_NOT = "AGREES", "DIFFERS", "COULD NOT LOOK"
# Danger: a visit whose game hangs holds the game and this run for ever. The longest UtilityCreatures visit measured took about
# 21 minutes at speed 1 (2026-12-14); the limit is more than 10 times that. Never a speed bar: a visit that hits it is UNMEASURED.
VISIT_HANG_S = 14400


def flatten(scene_row):
    """-> {"bar.selector": canonical text of that selector's reading} for one scene's visit row (readings: {bar: {value, evidence}})."""
    out = {}
    for bar, rd in sorted(((scene_row or {}).get("readings") or {}).items()):
        evidence = (rd or {}).get("evidence") if isinstance(rd, dict) else None
        if isinstance(evidence, str):       # the visit prints a bar's evidence as the text of a Python dict (measured: rehearsal record)
            try:
                evidence = ast.literal_eval(evidence)
            except (ValueError, SyntaxError):
                pass
        if isinstance(evidence, dict):
            for selector, ev in sorted(evidence.items()):
                out["%s.%s" % (bar, selector)] = json.dumps(ev, sort_keys=True, default=str)
        else:
            out["%s.(whole)" % bar] = json.dumps(rd, sort_keys=True, default=str)
    return out


def _verdict_of(text):
    try:
        v = json.loads(text)
    except (TypeError, ValueError):
        return None
    return v.get("verdict") if isinstance(v, dict) else None


def compare_readings(slow_row, fast_row):
    """Reading by reading. -> {n, verdict_diffs: [{key, slow, fast}], detail_diffs: [...], only_slow, only_fast}. A verdict diff is a
    different PASS/FAIL/UNMEASURED; a detail diff is the same verdict with other evidence text (a number, a tick, an id)."""
    a, b = flatten(slow_row), flatten(fast_row)
    vd, dd = [], []
    for key in sorted(set(a) & set(b)):
        if a[key] == b[key]:
            continue
        row = dict(key=key, slow=a[key], fast=b[key])
        (vd if _verdict_of(a[key]) != _verdict_of(b[key]) else dd).append(row)
    return dict(n=len(set(a) & set(b)), verdict_diffs=vd, detail_diffs=dd,
                only_slow=sorted(set(a) - set(b)), only_fast=sorted(set(b) - set(a)))


def load_rows(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def compare_runs(slow_runs, fast_runs, load=load_rows):
    """The runs of the two visits, pair by pair (scene_compare.compare on the traces). -> {n_slow, n_fast, same_plan, pairs: [...],
    first_divergence}. `same_plan`: the same number of runs, each from the same tick for the same number of ticks."""
    plan = lambda runs: [(r.get("tick_from"), r.get("ticks")) for r in runs]
    pairs, first = [], None
    for i, (x, y) in enumerate(zip(slow_runs, fast_runs)):
        try:
            c = scene_compare.compare(load(x["trace"]), load(y["trace"]))
        except (OSError, ValueError, KeyError, TypeError) as e:
            c = dict(verdict=scene_compare.COULD_NOT, why="a trace could not be read: %s: %s" % (type(e).__name__, e))
        c = dict(c, run=i + 1, tick_from=x.get("tick_from"), ticks=x.get("ticks"))
        pairs.append(c)
        if c["verdict"] == scene_compare.DIVERGED and first is None:
            first = c
    ps, pf = plan(slow_runs), plan(fast_runs)
    cut = next((i + 1 for i, (x, y) in enumerate(zip(ps, pf)) if x != y), None if len(ps) == len(pf) else min(len(ps), len(pf)) + 1)
    return dict(n_slow=len(slow_runs), n_fast=len(fast_runs), same_plan=ps == pf, first_plan_difference=cut, pairs=pairs,
                first_divergence=first)


def classify(readings, runs):
    """-> (verdict, why). AGREES: every reading equal in verdict and every run's trace EQUAL on the same plan. DIFFERS: a verdict
    of a reading differs, or a trace diverges (the reading or the tick named). COULD NOT LOOK: nothing was read, or a trace
    could not be compared and nothing differs. A detail difference alone (same verdicts, same traces) is named, and does not decide."""
    if readings["n"] == 0:
        return COULD_NOT, "no reading in both visits"
    if readings["verdict_diffs"]:
        d = readings["verdict_diffs"][0]
        return DIFFERS, "reading %s: speed 1 %s; fastest %s (%d readings differ in verdict)" % (
            d["key"], d["slow"][:200], d["fast"][:200], len(readings["verdict_diffs"]))  # cut-ok: a display of the readings
    if runs["first_divergence"]:
        d = runs["first_divergence"]
        return DIFFERS, "run %s, tick offset %s (%s): speed 1 %s; fastest %s" % (d["run"], d.get("tick"), d.get("what"), d.get("ref"), d.get("arm"))
    if readings["only_slow"] or readings["only_fast"]:
        return COULD_NOT, "readings in one visit only: slow %s, fast %s" % (readings["only_slow"][:5], readings["only_fast"][:5])
    if not runs["same_plan"]:
        return DIFFERS, "the scene played %d runs at speed 1 and %d at the fastest speed, or the runs span other ticks" % (runs["n_slow"], runs["n_fast"])
    bad = [p for p in runs["pairs"] if p["verdict"] != scene_compare.EQUAL]
    if bad:
        return COULD_NOT, "%d of %d run traces could not be compared: %s" % (len(bad), len(runs["pairs"]), bad[0].get("why"))
    if not runs["pairs"]:
        return COULD_NOT, "no run in the scene"
    extra = " (%d readings differ in detail only)" % len(readings["detail_diffs"]) if readings["detail_diffs"] else ""
    return AGREES, "%d readings equal in verdict and %d runs equal tick by tick%s" % (readings["n"], len(runs["pairs"]), extra)


def speeds_record(mod, recs, keys, fast, now=time.time, names=None, prior=None, claim_runs=None):
    """-> the scene_speeds.json record for `mod`, or None when it may not be written (the library then plays those scenes at speed 1).
    Whole mod (`names` None): every scene of `keys` must have a pair record that AGREES. Subset (`names`): each named scene must be in
    `keys` and have a record that AGREES; only those rows are written, the rows of `prior` (the record on disk) for other scenes stand,
    and a scene with no row plays at speed 1. `keys`: {scene: fingerprint now}, kept as provenance only (a record's key decides
    nothing: scene_speed.declared_speeds). `claim_runs`: {scene: [{speed, claims: {scene.bar: reading}}]}, one per saved visit; each
    row's `claims` (scene_speed.decide) keeps what speed 1 read, which after_visit holds a later fast visit to. Pure."""
    if names is None:
        if not recs or set(recs) != set(keys) or any(r.get("verdict") != AGREES for r in recs.values()):
            return None
        names, scenes = sorted(recs), {}
    else:
        names = sorted(set(names))
        if not names or any(n not in keys or (recs.get(n) or {}).get("verdict") != AGREES for n in names):
            return None
        scenes = {k: v for k, v in ((prior or {}).get("scenes") or {}).items() if k not in names}
    for name in names:
        r = recs[name]
        slow_s, fast_s = (r.get("slow_visit") or {}).get("scene_wall_s"), (r.get("fast_visit") or {}).get("scene_wall_s")
        saved = round(slow_s - fast_s, 1) if slow_s is not None and fast_s is not None else None
        runs = (claim_runs or {}).get(name) or []
        claims = scene_speed.decide(runs, SLOW, fast, min_runs=1)["claims"] if runs else {}
        scenes[name] = dict(verdict=scene_speed.AGREE, speed=fast, key=keys[name], at=now(), game=r.get("game"), why=r["why"], method="pair",
                            claims=claims, seconds={"slow": slow_s, "fast": fast_s, "saved_per_visit": saved}, runs=runs)
    return dict(schema=1, mod=mod, at=now(), fast=fast, method="pair", scenes=scenes)


def visit_claims(out_dir, scene, fast=FAST):
    """-> [{speed, claims: {scene.bar: reading}}], one per saved visit output of `scene` in out_dir (S_<tag>_<speed>.out). Reads files."""
    runs = []
    for tag in _tags(out_dir, scene):
        for speed in (SLOW, fast):
            row = _read_out(os.path.join(out_dir, "%s_%s_%s.out" % (scene, tag, speed)), scene)
            if row:
                runs.append(dict(speed=speed, claims=scene_speed.read_run({"scenes": {scene: row}}, speed, 0)["claims"]))
    return runs


def record(root, mod, keys, out_dir, fast=FAST, names=None, now=time.time):
    """Write scene_speeds.json from the saved pair records (S_pair.json; `analyze`'s S_final.json stands over the raw pair) of the whole
    range, or of the named scenes only. -> (record or None, the line to print)."""
    recs = {}
    for name in (names if names is not None else keys):
        try:
            with open(os.path.join(out_dir, "%s_pair.json" % name), encoding="utf-8") as f:
                recs[name] = json.load(f)
            with open(os.path.join(out_dir, "%s_final.json" % name), encoding="utf-8") as f:
                recs[name]["verdict"], recs[name]["why"] = json.load(f)["final"]
        except (OSError, ValueError, KeyError):
            pass
    prior = scene_speed._load(root, mod) if names is not None else None
    rec = speeds_record(mod, recs, keys, fast, now, names=names, prior=prior,
                        claim_runs={n: visit_claims(out_dir, n, fast) for n in recs})
    if rec is None:
        unknown = sorted(set(names or ()) - set(keys))
        return None, "NOT WRITTEN: %s must have a pair record that AGREES%s; have %s" % (
            "every named scene" if names is not None else "every scene of the range",
            "; not scenes of the range: %s" % ", ".join(unknown) if unknown else "", {k: v.get("verdict") for k, v in recs.items()})
    scene_speed._write_at(scene_speed.path(root, mod), rec)
    return rec, "WRITTEN %s: %s at %s" % (scene_speed.path(root, mod), ", ".join(sorted(names if names is not None else rec["scenes"])), fast)


def final_verdict(rec):
    """-> (state, why) of one scene from its pair record. A raw AGREES stands. A raw DIFFERS with a `spread` is read there:
    AGREES (the difference is the scene's own spread, so the fast speed may decide the bar) when no claim differs by speed (scene_speed.decide
    says AGREE, or UNDECIDED only because one speed read a claim both ways) and no claim fails in a larger share of the fastest-speed
    visits than of the speed-1 visits, and the first divergence of two visits of one speed comes no
    later than the first divergence of two visits of different speeds; DIFFERS (with the claim or the tick) otherwise. A raw DIFFERS with no
    spread read, or COULD NOT LOOK, stands. Pure."""
    state, why = rec.get("verdict"), rec.get("why")
    sp = rec.get("spread")
    if state != DIFFERS or not sp:
        return state, why
    summ = sp["matrix"]["summary"]
    same, cross = summ["same_speed"], summ["cross_speed"]
    if same["pairs"] == 0 or cross["pairs"] == 0:
        return DIFFERS, why
    if cross["with_verdict_diff"] and not same["with_verdict_diff"]:
        return DIFFERS, "a reading differs in verdict between speeds and not within one speed: %s" % why
    named = [k for k, v in (sp["claims"].get("not_agreeing") or {}).items() if v["verdict"] == scene_speed.DIFFER]
    if named:
        return DIFFERS, "claims %s read other ways at the fastest speed (%s)" % (", ".join(sorted(named)), sp["claims"]["why"])
    worse = {k: v for k, v in (sp["claims"].get("rates") or {}).items()
             if v["fast"][1] and v["slow"][1] and v["fast"][0] * v["slow"][1] > v["slow"][0] * v["fast"][1]}
    if worse:
        k, v = sorted(worse.items())[0]
        return DIFFERS, "claim %s did not read PASS in %d of %d fastest-speed visits and %d of %d speed-1 visits%s: the fastest speed fails it more often (too few visits to call it the speed, so speed 1 stays)" % (
            k, v["fast"][0], v["fast"][1], v["slow"][0], v["slow"][1], "" if len(worse) == 1 else "; so do %d other claims" % (len(worse) - 1))
    # A plan can end or change before any shared trace diverges.
    def first_difference(group, same_speed):
        runs = list(group["first_runs"])
        for pair in sp["matrix"]["pairs"]:
            if pair["same_speed"] == same_speed and pair.get("first_plan_difference") is not None:
                runs.append(pair["first_plan_difference"])
        return min(runs, default=None)

    first_same = first_difference(same, True)
    first_cross = first_difference(cross, False)
    if first_cross is not None and (first_same is None or first_same > first_cross):
        return DIFFERS, "two visits of the fastest speed or of speed 1 never diverge before run %s, and speed 1 against the fastest speed does at run %s: %s" % (
            first_same, first_cross, why)
    return AGREES, "the difference is the scene's own spread: two visits of one speed diverge first at run %s, speed 1 against the fastest first at run %s; no claim differs by speed. First pair divergence: %s" % (
        first_same, first_cross, why)


def _scene_row(out, name):
    return ((out or {}).get("scenes") or {}).get(name) or {}


def _tags(out_dir, scene):
    """-> the sorted tags (pair, ctl, extraN) of the saved visit outputs of `scene` in out_dir."""
    return sorted(t for t in {n[len(scene) + 1:].rsplit("_", 1)[0] for n in os.listdir(out_dir)
                              if n.startswith(scene + "_") and n.endswith(".out")} if t in ("pair", "ctl") or t.startswith("extra"))


def _read_out(path, scene):
    """-> the row of `scene` in one saved visit output (the visit's JSON between its load lines and its stderr), or None."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        return _scene_row(json.loads(text[text.find("{"):text.rfind("\n}") + 2]), scene) or None
    except (OSError, ValueError):
        return None


def _visit(mod, game, scene, speed, out_dir, tag, rands=None):
    """One visit of one scene, a process of its own. -> (output dict or None, wall seconds, tail of stderr)."""
    cmd = [sys.executable, os.path.join(HERE, "range_live.py"), "visit", mod, "--game", game, "--scene", scene, "--speed", speed]
    if rands is not None:
        cmd += ["--pair", "--pair-rands", rands]
    t0 = time.monotonic()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=VISIT_HANG_S)
    except subprocess.TimeoutExpired:
        return None, time.monotonic() - t0, "UNMEASURED: the visit did not end in %d s (the hang limit, not a speed bar)" % VISIT_HANG_S
    wall = time.monotonic() - t0
    text = p.stdout
    start, end = text.find("{"), text.rfind("\n}")
    try:
        out = json.loads(text[start:end + 2]) if start >= 0 and end > start else None
    except ValueError:
        out = None
    with open(os.path.join(out_dir, "%s_%s_%s.out" % (scene, tag, speed)), "w", encoding="utf-8") as f:
        f.write(p.stdout + "\n--- stderr ---\n" + p.stderr)
    return out, wall, (p.stderr or "")[-400:]  # cut-ok: the tail of stderr shown beside a visit that gave no reading; the whole text is in the saved .out file


def run_pair(mod, game, scene, fast, out_dir, extra=0, visit=_visit):
    """Slow visit, then the fast visit with the slow one's random states, compared; with `extra`, more unpinned visits of both speeds.
    -> one scene's record."""
    rec = dict(scene=scene, fast=fast, slow=SLOW, game=game, at=time.time())
    none = os.path.join(out_dir, "%s_no_rands.json" % scene)     # the speed 1 visit writes back no state (an empty list)
    with open(none, "w", encoding="utf-8") as f:
        json.dump([], f)
    s_out, s_wall, s_err = visit(mod, game, scene, SLOW, out_dir, "pair", rands=none)
    s_row = _scene_row(s_out, scene)
    rec["slow_visit"] = dict(wall_s=round(s_wall, 1), scene_wall_s=_r(s_row.get("wall_seconds")), state=(s_out or {}).get("state"),
                             runs=len(s_row.get("runs") or []), ticks=sum(r.get("ticks") or 0 for r in s_row.get("runs") or []))
    if not s_row:
        rec.update(verdict=COULD_NOT, why="the speed 1 visit gave no reading: %s" % ((s_out or {}).get("why") or s_err))
        return rec
    rands = [r.get("rand_start") for r in s_row.get("runs") or []]
    pinned = os.path.join(out_dir, "%s_rands.json" % scene)
    with open(pinned, "w", encoding="utf-8") as f:
        json.dump([r for r in rands if r is not None], f)
    # a run whose start state could not be read is not pinned; every later run would then take the wrong state, so the file ends there
    if None in rands:
        with open(pinned, "w", encoding="utf-8") as f:
            json.dump(rands[:rands.index(None)], f)
        rec["pinned_runs"] = rands.index(None)
    else:
        rec["pinned_runs"] = len(rands)
    f_out, f_wall, f_err = visit(mod, game, scene, fast, out_dir, "pair", rands=pinned)
    f_row = _scene_row(f_out, scene)
    rec["fast_visit"] = dict(wall_s=round(f_wall, 1), scene_wall_s=_r(f_row.get("wall_seconds")), state=(f_out or {}).get("state"),
                             runs=len(f_row.get("runs") or []), ticks=sum(r.get("ticks") or 0 for r in f_row.get("runs") or []))
    if not f_row:
        rec.update(verdict=COULD_NOT, why="the fastest-speed visit gave no reading: %s" % ((f_out or {}).get("why") or f_err))
        return rec
    rec["written_back"] = sum(1 for r in f_row.get("runs") or [] if r.get("rand_written") is not None)
    readings = compare_readings(s_row, f_row)
    runs = compare_runs(s_row.get("runs") or [], f_row.get("runs") or [])
    rec["readings"] = readings
    rec["runs"] = dict(runs, pairs=[dict(p) for p in runs["pairs"] if p["verdict"] != scene_compare.EQUAL] or [], n_equal=sum(1 for p in runs["pairs"] if p["verdict"] == scene_compare.EQUAL))
    rec["verdict"], rec["why"] = classify(readings, runs)
    if rec["verdict"] == DIFFERS and extra:
        rec["spread"] = spread(mod, game, scene, fast, out_dir, extra, s_row, f_row, visit, pinned)
    return rec


def _r(x):
    return round(x, 1) if isinstance(x, (int, float)) else None


def rates(runs, slow=SLOW, fast=FAST):
    """-> {claim: {slow: [visits not PASS, visits], fast: [...]}} for every claim that one visit did not read PASS. runs: [{speed, claims}]. Pure."""
    out = {}
    for r in runs:
        for claim, v in (r.get("claims") or {}).items():
            row = out.setdefault(claim, {"slow": [0, 0], "fast": [0, 0]})
            side = row["slow"] if r.get("speed") == slow else row["fast"] if r.get("speed") == fast else None
            if side is not None:
                side[1] += 1
                side[0] += 0 if v == "PASS" else 1
    return {k: v for k, v in out.items() if v["slow"][0] or v["fast"][0]}


def _claims(row):
    return {k: (_verdict_of(v) or "UNREAD") for k, v in flatten(row).items()}


def matrix(items):
    """Every two visits of one scene against each other. items: [(label, speed, scene row of the visit output)]. -> {pairs: [{a, b, same_speed,
    verdict_diffs, detail_diffs, divergence: None | {run, tick, what, a_value, b_value}, same_plan}], summary: {...}}. Pure.
    The answer to "the speed or the scene's own spread": two visits of ONE speed that diverge as early and as often as two visits of
    different speeds show the scene's own spread."""
    pairs = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            (la, sa, ra), (lb, sb, rb) = items[i], items[j]
            rd = compare_readings(ra, rb)
            runs = compare_runs(ra.get("runs") or [], rb.get("runs") or [])
            d = runs["first_divergence"]
            pairs.append(dict(a=la, b=lb, same_speed=sa == sb, verdict_diffs=[x["key"] for x in rd["verdict_diffs"]],
                              detail_diffs=len(rd["detail_diffs"]), same_plan=runs["same_plan"], first_plan_difference=runs["first_plan_difference"],
                              divergence=dict(run=d["run"], tick=d.get("tick"), what=d.get("what"), a_value=d.get("ref"), b_value=d.get("arm")) if d else None))
    def part(same):
        sel = [p for p in pairs if p["same_speed"] == same]
        return dict(pairs=len(sel), diverging=sum(1 for p in sel if p["divergence"]), with_verdict_diff=sum(1 for p in sel if p["verdict_diffs"]),
                    first_runs=sorted(p["divergence"]["run"] for p in sel if p["divergence"]))
    return dict(pairs=pairs, summary=dict(same_speed=part(True), cross_speed=part(False)))


def evidence_values(items):
    """-> {reading key: {label: evidence text}} for each reading whose evidence is not the same in every visit. Pure."""
    flats = [(label, flatten(row)) for label, _s, row in items]
    out = {}
    for key in sorted(set().union(*[set(f) for _l, f in flats])):
        vals = {label: (json.loads(f[key]).get("evidence") if key in f else None) for label, f in flats}
        if len({json.dumps(v, sort_keys=True, default=str) for v in vals.values()}) > 1:
            out[key] = vals
    return out


def spread(mod, game, scene, fast, out_dir, extra, s_row, f_row, visit, pinned=None):
    """Each speed `extra` more times with the SAME random states as the pair (the fast visit's file, so each arm repeats its own
    start), traces recorded: is the difference the speed or the scene's own spread? -> {matrix, claims (scene_speed.decide over the
    claim verdicts of every visit, min_runs lowered to the number of visits per speed), walls, evidence}."""
    items = [("pair/" + SLOW, SLOW, s_row), ("pair/" + fast, fast, f_row)]
    walls = {SLOW: [], fast: []}
    for i in range(extra):
        for speed in (SLOW, fast):
            out, wall, _err = visit(mod, game, scene, speed, out_dir, "extra%d" % (i + 1), rands=pinned)
            row = _scene_row(out, scene)
            if row:
                items.append(("extra%d/%s" % (i + 1, speed), speed, row))
                walls[speed].append(round(wall, 1))
    runs = [dict(speed=sp, claims=_claims(row)) for _l, sp, row in items]
    d = scene_speed.decide(runs, SLOW, fast, min_runs=1 + extra)
    return dict(matrix=matrix(items), evidence=evidence_values(items), walls=walls,
                claims=dict(verdict=d["verdict"], why=d["why"], not_agreeing={k: v for k, v in d["claims"].items() if v["verdict"] != scene_speed.AGREE}))


def analyze(scene, out_dir, fast=FAST):
    """Read every saved visit of `scene` in out_dir (S_<tag>_<speed>.out, tag: pair, ctl, extraN) and decide. The matrix takes the visits that
    kept traces (--pair); the claims take every visit. -> the record: {visits, matrix, evidence, claims, final: [state, why]}."""
    items, claims_runs = [], []
    for tag in _tags(out_dir, scene):
        for speed in (SLOW, fast):
            row = _read_out(os.path.join(out_dir, "%s_%s_%s.out" % (scene, tag, speed)), scene)
            if not row:
                continue
            claims_runs.append(dict(speed=speed, claims=_claims(row)))
            if any(r.get("trace") for r in row.get("runs") or []):
                items.append(("%s/%s" % (tag, speed), speed, row))
    d = scene_speed.decide(claims_runs, SLOW, fast, min_runs=1)
    rec = dict(scene=scene, visits=[(l, sp, len(r.get("runs") or []), round(r.get("wall_seconds") or 0, 1)) for l, sp, r in items], n_claim_visits=len(claims_runs),
               matrix=matrix(items) if len(items) > 1 else None, evidence=evidence_values(items) if len(items) > 1 else {},
               claims=dict(verdict=d["verdict"], why=d["why"], rates=rates(claims_runs, SLOW, fast),
                           not_agreeing={k: v for k, v in d["claims"].items() if v["verdict"] != scene_speed.AGREE}))
    raw = None
    pair_path = os.path.join(out_dir, "%s_pair.json" % scene)
    if os.path.exists(pair_path):
        with open(pair_path, encoding="utf-8") as f:
            raw = json.load(f)
    else:       # the two pair visits were made one by one (a visit of an hour and a half does not fit a batch): the raw pair is read from them
        by = {sp: row for lbl, sp, row in items if lbl.startswith("pair/")}
        if SLOW in by and fast in by:
            rd = compare_readings(by[SLOW], by[fast])
            runs = compare_runs(by[SLOW].get("runs") or [], by[fast].get("runs") or [])
            raw = dict(zip(("verdict", "why"), classify(rd, runs)), scene=scene, readings=rd, runs=dict(runs, pairs=[p for p in runs["pairs"] if p["verdict"] != scene_compare.EQUAL]),
                       slow_visit=dict(scene_wall_s=_r(by[SLOW].get("wall_seconds")), runs=len(by[SLOW].get("runs") or [])),
                       fast_visit=dict(scene_wall_s=_r(by[fast].get("wall_seconds")), runs=len(by[fast].get("runs") or [])))
            with open(pair_path, "w", encoding="utf-8") as f:
                json.dump(raw, f, indent=1, sort_keys=True)
    rec["raw"] = dict(verdict=(raw or {}).get("verdict"), why=(raw or {}).get("why"))
    rec["final"] = list(final_verdict(dict(verdict=rec["raw"]["verdict"], why=rec["raw"]["why"], spread=rec) if rec["matrix"] else dict(verdict=rec["raw"]["verdict"], why=rec["raw"]["why"])))
    return rec


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("verb", choices=("run", "compare", "record", "analyze"))
    ap.add_argument("a", help="run: the mod; compare: the speed 1 visit output")
    ap.add_argument("b", nargs="?", help="compare: the fastest-speed visit output")
    ap.add_argument("--game")
    ap.add_argument("--scene", action="append")
    ap.add_argument("--fast", default=FAST)
    ap.add_argument("--out", default=None)
    ap.add_argument("--extra", type=int, default=2)
    a = ap.parse_args(argv)
    if a.verb == "compare":
        outs = []
        for p in (a.a, a.b):
            text = open(p, encoding="utf-8").read()
            outs.append(json.loads(text[text.find("{"):text.rfind("\n}") + 2]))
        for name in outs[0].get("scenes") or {}:
            rs, rf = _scene_row(outs[0], name), _scene_row(outs[1], name)
            readings = compare_readings(rs, rf)
            runs = compare_runs(rs.get("runs") or [], rf.get("runs") or [])
            print(name, *classify(readings, runs))
        return 0
    import range_live
    spec = range_live.config(ROOT, a.a)
    out_dir = a.out or os.path.join(os.environ.get("RM_AGENT_STORAGE", "/mnt/d/ClaudeWork/rimmandrake/scratch"), "scene_speed2")
    if a.verb == "analyze":
        for name in a.scene or []:
            rec = analyze(name, out_dir, a.fast)
            with open(os.path.join(out_dir, "%s_final.json" % name), "w", encoding="utf-8") as f:
                json.dump(rec, f, indent=1, sort_keys=True, default=str)
            print("%s %s: %s" % (name, rec["final"][0], rec["final"][1]))
        return 0
    if a.verb == "record":
        rec, line = record(ROOT, a.a, range_live.scene_fingerprints(ROOT, a.a, spec), out_dir, a.fast, names=a.scene)
        print(line)
        return 0 if rec is not None else 1
    if not a.game:
        ap.error("--game names the free game this run holds")
    names = a.scene or [row["name"] for row in spec["scenes"]]
    os.makedirs(out_dir, exist_ok=True)
    for name in names:
        rec = run_pair(a.a, a.game, name, a.fast, out_dir, a.extra)
        with open(os.path.join(out_dir, "%s_pair.json" % name), "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=1, sort_keys=True)
        print("%s %s: %s (speed 1: %s s, fastest: %s s)" % (name, rec["verdict"], rec["why"], (rec.get("slow_visit") or {}).get("wall_s"),
                                                           (rec.get("fast_visit") or {}).get("wall_s")), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
