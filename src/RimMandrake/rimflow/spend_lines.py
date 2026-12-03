"""spend_lines.py - each stage's spend line of a mod version, set once at the version lock from measurement.

Item RIMMANDRAKE_SIZE_BUILDER_STOP_FROM_MEASURED_TOKENS_PER_BAR; page design/specs/2026-12-03-spend-line-at-lock/
boundary.md. Before this, every version's line was stage_ceiling_tokens (250M), a number from no measurement of the mod,
or a number the Conductor typed by hand (`pipe limit`, 5:27 PM PST 2026-12-02).

The line of a stage = the highest measured weighted tokens per new-or-changed bar that a finished version spent at that
stage, times the new-or-changed bars of this version, times MARGIN; never under FLOOR_RUNS of the stage's run cap,
never over stage_ceiling_tokens. The tick writes it as the mod's `pipe limit` (control.set_limit), once per version
and stage, and the act's why names each measurement that made it. A later `pipe limit` of the Conductor stands over it;
`pipe undo` takes it back.

Why per NEW OR CHANGED bar (maturation.round_scope): a next version rebuilds only its new and changed bars. Per bar of
the whole table, ExplosiveKnockback 0.2.0 read 0.18M and GimmeSomeSlack 0.3.0 0.23M a bar, and a 30-bar first version
(WreckedMachines 0.1.0, 43.7M spent and still building) would have read a line near 21M.

A finished version is a record at his_walk or passed: the current stage_record.json, or one that next-version set aside
(version/stage_record_<v>.json). A stage that a version did not measure in weighted_v2 tokens, or measured only in a
joined row (one run over several stages, never split by a guess: maturation.spend_by_stage), gives no rate.
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import maturation as M          # noqa: E402

STAGES = ("offline_build", "blind_challenge", "in_game")
RUN_CAP = {"offline_build": "cap_tokens", "blind_challenge": "blind_cap_tokens", "in_game": "ingame_cap_tokens"}
FINISHED = ("his_walk", "passed")
# limit: danger = a line at the measured rate itself stops a builder doing ordinary work (the 5:47 PM PST 2026-12-02
# stop sent the first advancing mod to the Conductor within six minutes); evidence = the measured rates of one stage
# differ up to 8 times between finished versions (offline build 0.22M to 1.69M a new or changed bar). The highest rate
# is taken, and doubled.
MARGIN = 2
# limit: danger = a line under two run caps refuses the retry of a killed or stopped run (over_ceiling reserves the
# next run's cap), so an ordinary stage with one retry would wait for the Conductor; evidence = the launch gate's rule
# (maturation_dispatch.over_ceiling) and the retries the tick makes after a system kill.
FLOOR_RUNS = 2
STATE_KEY = "spend_lines"       # the tick's state.json, per mod: {"version", "at", "lines" | "said"}


def _ids_at(rev, mod):
    """-> the locked bar ids at a git revision (a pass tag), else VERSION.json's bars_total there as a count; raises
    OSError or ValueError naming why."""
    base = "design/concepts/%s/version/" % mod
    try:
        lb = json.loads(M._tag_show(rev, base + "locked_bars.json"))
        ids = lb.get("ids") if isinstance(lb, dict) else None
        if isinstance(ids, list) and ids:
            return ids
    except (OSError, ValueError):
        pass
    v = json.loads(M._tag_show(rev, base + "VERSION.json"))
    n = v.get("bars_total") if isinstance(v, dict) else None
    if isinstance(n, int) and not isinstance(n, bool) and n > 0:
        return n
    raise ValueError("no locked bar ids and no bars_total at %s" % rev)


def _new_since(ids, prev_ids):
    """-> the count of ids absent from prev_ids; None when either side is only a count."""
    if isinstance(ids, list) and isinstance(prev_ids, list):
        return len(set(ids) - set(prev_ids))
    return None


def _rows_between(root, mod, rec, until):
    """-> a set-aside record's own spend rows plus the Dispatch run rows that ended in [its seeded.at, until)."""
    own = list(rec.get("spend") or [])
    since = M._instant(((rec.get("seeded") or {}).get("at")))
    out = []
    for x in M.read_run_spend(root, mod):
        t = M._instant(x.get("at"))
        if t is None or (since is not None and t < since) or (until is not None and t >= until):
            continue
        out.append(x)
    have = {M._unit_of(x) for x in own} - {None}
    return own + [x for x in out if M._unit_of(x) not in have]


def finished_versions(root):
    """-> ([{"mod", "version", "bars", "bars_how", "tokens": {stage: int}}], [skipped: "<mod> <version>: why"]).
    Reads every concept's records; a version whose new-or-changed bars cannot be counted is skipped, said."""
    out, skipped = [], []
    for d in sorted(glob.glob(os.path.join(root, "design", "concepts", "*", "version"))):
        mod = os.path.basename(os.path.dirname(d))
        recs = []
        cur = M.load(root, mod)
        if isinstance(cur, dict):
            recs.append(("current", cur))
        for p in sorted(glob.glob(os.path.join(d, "stage_record_*.json"))):
            try:
                with open(p, encoding="utf-8") as fh:
                    r = json.load(fh)
            except (OSError, ValueError) as e:
                skipped.append("%s %s: %s" % (mod, os.path.basename(p), e))
                continue
            if isinstance(r, dict):
                recs.append(("aside", r))
        succ = {}
        for _w, r in recs:
            fv = (r.get("seeded") or {}).get("from_version")
            if fv and fv != M.UNM:
                succ[fv] = M._instant((r.get("seeded") or {}).get("at"))
        for where, r in recs:
            v = r.get("version")
            if r.get("stage") not in FINISHED or not v or v == M.UNM:
                continue
            prev = (r.get("seeded") or {}).get("from_version")
            prev = None if prev in (None, M.UNM) else prev
            try:
                if where == "current":
                    rows = M.version_spend_rows(root, mod, r)
                    sc = M.round_scope(root, mod, rec=r)
                    if sc.get("could_not_look"):
                        raise ValueError("round_scope could not look: %s" % sc["could_not_look"])
                    bars, how = len(sc["in"]), "new or changed bars (round_scope)"
                else:
                    rows = _rows_between(root, mod, r, succ.get(v))
                    ids = _ids_at(M.PASS_TAG % (mod, v), mod)
                    if not prev:
                        bars, how = (len(ids) if isinstance(ids, list) else ids), "every bar of a first version"
                    else:
                        bars = _new_since(ids, _ids_at(M.PASS_TAG % (mod, prev), mod))
                        if bars is None:
                            raise ValueError("only a bar count at %s or %s" % (v, prev))
                        how = "bars new since %s (changed words not read for a set-aside version)" % prev
            except (OSError, ValueError, KeyError, TypeError) as e:
                skipped.append("%s %s: %s" % (mod, v, e))
                continue
            if not bars:
                skipped.append("%s %s: no new or changed bars" % (mod, v))
                continue
            sp = M.spend_by_stage({"spend": rows})
            tokens = {s: sp[s]["tokens"] for s in STAGES if s in sp and isinstance(sp[s]["tokens"], int)
                      and not isinstance(sp[s]["tokens"], bool) and sp[s]["tokens"] > 0}
            out.append({"mod": mod, "version": v, "bars": bars, "bars_how": how, "tokens": tokens})
    return out, skipped


def rates(versions):
    """-> {stage: {"rate": tokens per bar, "mod", "version", "tokens", "bars", "n": versions measured}}: the highest."""
    out = {}
    for x in versions:
        for s, t in x["tokens"].items():
            r = t / float(x["bars"])
            o = out.setdefault(s, {"n": 0})
            o["n"] += 1
            if r > o.get("rate", -1):
                o.update(rate=r, mod=x["mod"], version=x["version"], tokens=t, bars=x["bars"])
    return out


def version_bars(root, mod, rec):
    """-> (new or changed bars of this version, how). A first version: every locked bar. A next version: round_scope
    when the test table is this version's, else the locked ids absent at the previous pass tag, else every locked bar.
    -> (None, why) when the version is not locked or no locked bar id of it can be read (a next version at the Designer
    still holds the previous version's locked_bars.json)."""
    v, err = M.read_json(root, mod, "version/VERSION.json")
    if not isinstance(v, dict) or not str(v.get("state") or "").startswith("locked") \
            or v.get("version") != rec.get("version"):
        return None, "version %s is not locked in VERSION.json (%s)" % (
            rec.get("version"), err or "state %s, version %s" % ((v or {}).get("state"), (v or {}).get("version")))
    ids, why = M.locked_bars(root, mod, v)
    if not ids:
        return None, "no locked bars: %s" % (why or "version/locked_bars.json absent")
    prev = (rec.get("seeded") or {}).get("from_version")
    if prev in (None, M.UNM):
        return len(ids), "every locked bar of a first version"
    tt, _ = M.read_json(root, mod, "version/test_table.json")
    if isinstance(tt, dict) and tt.get("version") == rec.get("version"):
        sc = M.round_scope(root, mod, tt=tt, rec=rec)
        if not sc.get("could_not_look"):
            return len(sc["in"]), "new or changed bars (round_scope)"
    try:
        n = _new_since(ids, _ids_at(M.PASS_TAG % (mod, prev), mod))
    except (OSError, ValueError) as e:
        return len(ids), "every locked bar: the previous version's bars could not be read (%s)" % e
    if n is None:
        return len(ids), "every locked bar: %s holds only a bar count" % (M.PASS_TAG % (mod, prev))
    return n, "locked bars new since %s" % prev


def lines(cfg, rt, bars, ceiling):
    """-> {stage: {"line": weighted tokens, "why": the measurement in words}} for the stages that a rate, a run cap
    and the shipped ceiling (the caller's read of the setting) can size; a stage with no measured rate gets no line
    (the ceiling stands), said in "why"."""
    out = {}
    for s in STAGES:
        cap = cfg.get(RUN_CAP[s])
        r = rt.get(s)
        if not r:
            out[s] = {"line": None, "why": "no finished version measured %s in weighted tokens: the ceiling stands" % s}
            continue
        raw = int(round(r["rate"] * bars * MARGIN))
        floor = int(cap) * FLOOR_RUNS if isinstance(cap, (int, float)) and not isinstance(cap, bool) else 0
        line = max(raw, floor)
        if isinstance(ceiling, (int, float)) and not isinstance(ceiling, bool):
            line = min(line, int(ceiling))
        bound = ("the floor of %d run caps" % FLOOR_RUNS if line == floor and floor > raw
                 else "the stage ceiling" if line < raw else "the measurement")
        out[s] = {"line": line, "why": (
            "%.2fM a bar (%s %s: %.1fM for %d new or changed bars, the highest of %d finished version(s)) x %d bars x "
            "%d margin = %.1fM; the line is %.1fM, set by %s" % (
                r["rate"] / 1e6, r["mod"], r["version"], r["tokens"] / 1e6, r["bars"], r["n"], bars, MARGIN,
                raw / 1e6, line / 1e6, bound))}
    return out


def due(rec, s):
    """-> True when the record is a locked version before the offline build and the tick has not sized it."""
    if not isinstance(rec, dict) or not rec.get("version") or rec.get("version") == M.UNM:
        return False
    st = rec.get("stage")
    if st not in M.WORDS or M.WORDS.index(st) >= M.WORDS.index("offline_build"):
        return False
    return (s.get(STATE_KEY) or {}).get("version") != rec["version"]


def set_at_lock(root, cfg, st, mods, now, set_limit=None, measure=None):
    """The tick's step: each mod whose version is locked and has not reached the offline build gets its three lines
    once. -> {mod: [lines written] or why none}. set_limit(mod, res, n, why, idem) defaults to control.set_limit;
    measure() -> (versions, skipped) defaults to finished_versions(root), read once for all mods."""
    import pipeline_control as PC
    if set_limit is None:
        import control as C

        def set_limit(mod, res, n, why, idem):
            return C.set_limit(mod, res, n, why, idem=idem, now=now)
    said, got = {}, None
    for mod in mods or []:
        s = st.setdefault("mods", {}).setdefault(mod, {})
        rec = M.load(root, mod)
        if not due(rec, s):
            continue
        bars, how = version_bars(root, mod, rec)
        if not bars:    # not marked sized: the bars may lock on a later tick, before the offline build
            said[mod] = "no line yet: %s" % how
            continue
        if got is None:
            got = (measure or (lambda: finished_versions(root)))()
        versions, skipped = got
        rt = rates(versions)
        ceiling = cfg.get("stage_ceiling_tokens")       # the shipped ceiling tops the line, never the mod's old line
        out = []
        for stage, x in lines(cfg, rt, bars, ceiling).items():
            res = PC.SPEND_RES[stage]
            idem = "spendline:%s@%s:%s" % (mod, rec["version"], stage)
            # A standing override gives way at the lock. A default reset uses the same undo and replay rules.
            before = PC.limit(mod, PC.SPEND_RES[stage], None)
            if x["line"] is None:
                if before is not None:
                    why = ("delegated: spend line at the version lock of %s %s: %s; "
                           "it replaces the mod's line of %.1fM" % (mod, rec["version"], x["why"], before / 1e6))
                    set_limit(mod, res, None, why, idem)
                out.append("%s: %s" % (stage, x["why"]))
                continue
            why = ("delegated: spend line at the version lock of %s %s: %d %s; %s%s%s" % (
                mod, rec["version"], bars, how, x["why"],
                "; it replaces the mod's line of %.1fM" % (before / 1e6) if isinstance(before, (int, float)) else "",
                "; not measured: %s" % "; ".join(skipped) if skipped else ""))
            set_limit(mod, res, x["line"], why, idem)
            out.append("%s %.1fM" % (stage, x["line"] / 1e6))
        said[mod] = out
        s[STATE_KEY] = {"version": rec["version"], "at": now, "lines": out}
    return said
