#!/usr/bin/env python3
"""overmeasure.py: a program, not a hand, finds an in-game run or a Stage 6 brief that measures more than its change
touches, and files the fix ticket at once. No model, no tokens.

The owner, about 10:54 PM PST 2026-11-30: "If the pipeline goes hog-wild and over-measures and over-proves, file
fix-the-form tickets immediately to stop this kind of behavior. We shouldn't have to do this by hand. It should be
automatic." Item RIMMANDRAKE_FLAG_OVER_MEASURING_RUNS_BY_PROGRAM_NOT_BY_HAND; page
design/specs/2026-11-30-overmeasure/boundary.md; selftest selftest_overmeasure.py. Root CLAUDE.md §After a change,
only the checks that the change touches run again.

What it judges, for each mod of the tick (maturation_dispatch.py calls observe each tick; a run end is judged on the
first tick that sees its rows):
  a run    the checks that one in-game visit of the mod's current version ran (version/in_game/visit_N/rows.jsonl), or
           that one builder's or fixer's early live run ran (early_rows.jsonl, by item);
  a brief  the checks that the Stage 6 brief of the mod's open visit lists, built at HEAD when it is judged (brief_now;
           ingame_facts' to_run only says that the brief changed).
A check is OWED (may run) when it has no row in any version of the mod (version/previous/<v>/in_game included), its
last reading is not a clean PASS (a FAIL, a spoiled or unclassed run, no site check), rerun_relation.py reads it
touched or with no readable relation since its last PASS, the mod list owes it a row (build_match.planned_list_owed),
or an UNRUN row owes it (maturation.unrun_owed). A check that a run or brief takes beyond the owed set is OVER.

A judgment with an OVER check files one ticket for its cause, with one fixed id per cause (FIXED: brief, run). A
repeat on a done item reopens it (`rimflow live --result broken`), on an open item adds a note. Each raise is a NEEDS
CONDUCTOR line. A judgment that cannot read a row file, the relation or an owed reason raises nothing and says
UNMEASURED.

    python3 src/RimMandrake/rimflow/overmeasure.py brief --mod M [--visit N]   judge the brief of visit N (default: the
                                                                             next visit), at HEAD; files nothing
    python3 src/RimMandrake/rimflow/overmeasure.py runs --mod M                judge every run of the current version;
                                                                             files nothing
Exit 0: no OVER check; 1: an OVER check; 3: UNMEASURED (the cause named).
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

PARENT = "RIMMANDRAKE_FLAG_OVER_MEASURING_RUNS_BY_PROGRAM_NOT_BY_HAND"
FIXED = {
    "brief": ("RIMMANDRAKE_FIX_STAGE_SIX_BRIEF_LISTING_UNTOUCHED_CHECKS",
              "A Stage 6 brief lists in-game checks that no change touched since their last clean PASS (overmeasure.py "
              "finds it each tick). Fix the code that builds the brief's to_run (maturation.ingame_to_run and the rows "
              "it reads) so that it lists only the checks that are touched, new, never run, not a clean pass or owed. "
              "Acceptance test: overmeasure.py brief --mod <the mod in the notes> exits 0"),
    "run": ("RIMMANDRAKE_FIX_INGAME_RUN_EXECUTING_UNTOUCHED_CHECKS",
            "An in-game run executed checks that no change touched since their last clean PASS (overmeasure.py finds it "
            "each tick). Fix what made the run take them (its brief, its driver script, a proof_all --live run of every "
            "check) so that a run executes only the checks that are touched, new, never run, not a clean pass or owed. "
            "Acceptance test: overmeasure.py runs --mod <the mod in the notes> lists no new OVER run"),
    "look": ("RIMMANDRAKE_FIX_LOOK_SCOPING_UNTOUCHED_PASSED_ITEMS",
             "A judge look's scope held line items that an earlier look or his walk of the last version passed and "
             "that no change touched since (overmeasure.py finds it). Fix look scope computation so untouched passed "
             "line items are not looked at again."),
    "reload": ("RIMMANDRAKE_FIX_RELOADED_SEGMENT_RERUNNING_UNTOUCHED_CHECKS",
               "A builder segment after a context reload executed checks that the segment before already passed cleanly "
               "and that no change touched since (overmeasure.py finds it). Fix the segment handoff so standing rows "
               "from the previous segment are not re-measured."),
}
REOPEN_STATES = ("done", "built", "validated")
RETIRED_STATES = ("dropped", "superseded")
SHOW = 12       # the OVER ids a line names; the count is always whole
# an owed reason that is a could-not-look (build_match.planned_list_owed's "cannot be read", "git cannot read")
BLIND = re.compile(r"cannot (be )?read")
VERSION_DIR = re.compile(r"^(\d+)\.(\d+)\.(\d+)(.*)$")


class Unmeasured(Exception):
    """Could not look: a row file, the relation or an owed reason cannot be read. Never "nothing over"."""


# ---- the pure core ---------------------------------------------------------------------------------------------------

def clean_pass(spec, runs):
    """runs: [(i, row)] of one check, oldest first. -> the row of its deciding clean PASS, or None (no clean pass: the
    check is owed). The rule of maturation.ingame_to_run: the deciding row (live_kinds.reading, else the later row) reads
    PASS with a SUCCESS or no outcome, and its site was checked."""
    import live_kinds as LK
    runs = [(i, r) for i, r in runs or [] if isinstance(r, dict)]
    if not runs:
        return None
    x = LK.reading(spec, runs)
    if x is not None:
        r, ok = x["use"], bool(x["passes"])
    else:
        r = None
        for _, row in runs:
            r = LK.later(r, row)
        ok = str(r.get("verdict", "")).upper() == "PASS"
    return r if ok and r.get("site_checked") is True else None


def judge(taken, tests, prior, relate, owed):
    """taken: the check ids a run executed or a brief lists. tests: {id: spec} (the table's stage-6 checks). prior:
    {id: [(i, row)]}, every earlier row of every version. relate({id: row}) -> {id: state of rerun_relation} ("touched",
    "unreadable", "untouched"). owed({id: row}) -> {id: why}. -> {taken, over: [ids], why: {id: why owed}, blind: {id: why it
    could not be looked at (neither owed nor over)}, outside: [ids not in the table]}. Raises Unmeasured when relate or owed cannot read."""
    taken = list(dict.fromkeys(taken))
    out = {"taken": len(taken), "over": [], "why": {}, "blind": {}, "outside": [t for t in taken if t not in tests]}
    passed = {}
    for t in taken:
        if t not in tests:
            continue
        if not prior.get(t):
            out["why"][t] = "never run"
            continue
        r = clean_pass(tests[t], prior[t])
        if r is None:
            out["why"][t] = "no clean pass"
        else:
            passed[t] = r
    if passed:
        try:
            states, why_owed = relate(passed), owed(passed)
        except Unmeasured:
            raise
        except Exception as e:      # noqa: BLE001  a reading that fails is could-not-look, never "nothing over"
            raise Unmeasured("%s: %s" % (type(e).__name__, e))
        for t in passed:
            st = states.get(t)
            if st in ("touched", "unreadable"):
                out["why"][t] = st
            elif st != "untouched":
                raise Unmeasured("the relation gave %s no state" % t)
            elif t in why_owed and BLIND.search(why_owed[t]):
                out["blind"][t] = why_owed[t]       # could not look: neither owed nor over
            elif t in why_owed:
                out["why"][t] = "owed: %s" % why_owed[t]
            else:
                out["over"].append(t)
    return out


def counts(res):
    """-> {why: n} of the owed checks, and over."""
    c = {}
    for w in res["why"].values():
        k = w.split(":", 1)[0]
        c[k] = c.get(k, 0) + 1
    c["over"] = len(res["over"])
    return c


def line(kind, mod, version, where, res):
    c = counts(res)
    verb = {"brief": "lists", "run": "ran", "look": "scoped", "reload": "re-ran after reload"}.get(kind, "ran")
    return ("%s %s %s: %s %d check(s), %d OVER (a clean PASS that no change touched): %s%s; owed: %s" % (
        mod, version, where, verb, res["taken"], len(res["over"]),
        ", ".join(res["over"][:SHOW]), " and %d more" % (len(res["over"]) - SHOW) if len(res["over"]) > SHOW else "",
        ", ".join("%s %d" % (k, v) for k, v in sorted(c.items()) if k != "over") or "none")) + (
        "; UNMEASURED %d (%s)" % (len(res["blind"]), next(iter(res["blind"].values()))[:160]) if res.get("blind") else "")  # cut-ok: a display line; the reasons stay whole in res["blind"]


def judge_look(scope, prior_passes, relate, *, walk_passes=None, owed=None):
    """Judge a look's scope against earlier look passes and his walk pass of the last version.
    Any line item in `scope` that an earlier look OR his walk of the last version passed, and that no change
    touched since (`relate` returns 'untouched' and not otherwise `owed`), is OVER."""
    taken = list(dict.fromkeys(scope or ()))
    out = {"taken": len(taken), "over": [], "why": {}, "blind": {}, "outside": []}
    # Merge earlier passes: his walk pass of the last version counts as the earlier pass; a newer look pass overrides,
    # a newer non-PASS look verdict (e.g., REFUSE) supersedes the walk pass, and voided or empty verdicts never count.
    merged = {}
    for li, rec in (walk_passes or {}).items():
        if isinstance(rec, dict) and not rec.get("void"):
            v = str(rec.get("verdict") or rec.get("result") or "").upper()
            if v == "PASS":
                merged[li] = dict(rec, source="his_walk")
    for li, rec in (prior_passes or {}).items():
        if not isinstance(rec, dict) or rec.get("void"):
            continue
        v = str(rec.get("verdict") or rec.get("result") or "").upper()
        if v == "PASS":
            merged[li] = dict(rec, source=rec.get("source") or "look")
        elif v:
            merged.pop(li, None)
    passed = {}
    for li in taken:
        if li not in merged:
            out["why"][li] = "no earlier pass"
        else:
            passed[li] = merged[li]
    if passed:
        try:
            states = relate(passed)
            why_owed = owed(passed) if owed else {}
        except Unmeasured:
            raise
        except Exception as e:      # noqa: BLE001  could-not-look is never "nothing over"
            raise Unmeasured("%s: %s" % (type(e).__name__, e))
        for li in passed:
            st = states.get(li)
            if st in ("touched", "unreadable"):
                out["why"][li] = st
            elif st != "untouched":
                raise Unmeasured("the relation gave %s no state" % li)
            elif li in why_owed and BLIND.search(why_owed[li]):
                out["blind"][li] = why_owed[li]
            elif li in why_owed:
                out["why"][li] = "owed: %s" % why_owed[li]
            else:
                out["over"].append(li)
    return out


def judge_reload_segment(segment_rows, prev_segment_rows, tests, relate, owed=None):
    """Judge checks executed by a segment after a context reload against the clean passes of the segment before.
    Any non-planted check re-run only because the session is new (clean PASS in prev_segment_rows and untouched
    since) is OVER."""
    taken = [_check(r) for r in (segment_rows or ()) if isinstance(r, dict) and not _planted(r) and _check(r)]
    prior = {}
    for i, r in enumerate(prev_segment_rows or ()):
        if isinstance(r, dict) and not _planted(r):
            c = _check(r)
            if c:
                prior.setdefault(c, []).append((i, r))
    return judge(taken, tests, prior, relate, owed or (lambda _p: {}))


def observe_looks_and_reloads(st, mod, version, looks, reload_segments, now, rd, fx=None, baseline_looks=False):
    """Judge look packets and post-reload segments for `mod`, filing the fixed over-measure ticket
    (FIXED['look'] or FIXED['reload']) and writing one NEEDS CONDUCTOR line for each OVER finding."""
    fx = fx or {}
    om = st.setdefault("overmeasure", {})
    seen = om.setdefault("judged", {})
    raised = om.setdefault("raised", {})
    out = rd.setdefault("overmeasure", {"judged": 0, "raised": [], "unmeasured": [], "baseline": 0})
    do_raise = fx.get("raise", raise_item)
    need = fx.get("need", conductor_need)

    def _handle(kind, k, sig, where, res):
        out["judged"] += 1
        told = set(raised.get(k) or [])
        if [t for t in res["over"] if t not in told]:
            text = line(kind, mod, version, where, res)
            ok_r, did = do_raise(kind, text)
            out["raised"].append({"key": k, "kind": kind, "item": FIXED[kind][0], "ok": ok_r, "did": did, "text": text})
            if not ok_r:
                out["unmeasured"].append("%s: the raise did not land (%s); judged again next tick" % (k, did))
                rd.setdefault("needs_conductor", []).append("over-measure, not yet filed: %s (%s)" % (text, did))
                return
            raised[k] = sorted(told | set(res["over"]))
            msg = "over-measure: %s. %s. Fix the cause, or say why the over checks are owed." % (text, did)
            rd.setdefault("needs_conductor", []).append(msg)
            try:
                need(msg, now)
            except Exception as e:      # noqa: BLE001
                out["unmeasured"].append("%s: the NEEDS CONDUCTOR line was not written (%s)" % (k, e))
        seen[k] = sig

    for lk in looks or ():
        if not isinstance(lk, dict):
            continue
        lid = str(lk.get("look_id") or "look")
        k = "look|%s|%s|%s" % (mod, version, lid)
        scope = list(lk.get("scope") or ())
        sig = _sig({"scope": sorted(scope), "commit": lk.get("commit")})
        if seen.get(k) == sig:
            continue
        if baseline_looks:
            seen[k] = sig
            out["baseline"] += 1
            continue
        try:
            rel_fn = lk.get("relate")
            if not callable(rel_fn):
                raise Unmeasured("look %s has no relate reader" % lid)
            res = judge_look(scope, lk.get("prior_passes") or {}, rel_fn,
                             walk_passes=lk.get("walk_passes"), owed=lk.get("owed"))
        except Unmeasured as e:
            out["unmeasured"].append("%s %s: UNMEASURED, %s" % (mod, k, e))
            continue
        _handle("look", k, sig, "look %s" % lid, res)

    for seg in reload_segments or ():
        if not isinstance(seg, dict):
            continue
        sid = str(seg.get("segment_id") or "seg")
        k = "reload|%s|%s|%s" % (mod, version, sid)
        srows = list(seg.get("rows") or ())
        sig = _sig(srows)
        if seen.get(k) == sig:
            continue
        try:
            rel_fn = seg.get("relate")
            if not callable(rel_fn):
                raise Unmeasured("reloaded segment %s has no relate reader" % sid)
            res = judge_reload_segment(srows, seg.get("prev_rows") or (), seg.get("tests") or {},
                                       rel_fn, owed=seg.get("owed"))
        except Unmeasured as e:
            out["unmeasured"].append("%s %s: UNMEASURED, %s" % (mod, k, e))
            continue
        _handle("reload", k, sig, "reloaded segment %s" % sid, res)
    return rd


# ---- reading the rows of every version -------------------------------------------------------------------------------

def _jsonl(p):
    """-> [row] of a jsonl file, [] when absent. Raises Unmeasured when it is there and cannot be read."""
    if not os.path.exists(p):
        return []
    try:
        with open(p, encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    except (OSError, ValueError) as e:
        raise Unmeasured("%s cannot be read (%s)" % (p, e))


def _visits(d):
    ks = []
    for n in os.listdir(d) if os.path.isdir(d) else []:
        m = re.match(r"^visit_(\d+)$", n)
        if m:
            ks.append(int(m.group(1)))
    return sorted(ks)


def _runs_in(d, version):
    """-> [(run key, [rows])] of one version's in_game folder, in order: the early rows of visit k (by item), then visit k."""
    early = [r for r in _jsonl(os.path.join(d, "early_rows.jsonl")) if isinstance(r, dict)]
    ks = sorted(set(_visits(d)) | {r["before_visit"] for r in early if isinstance(r.get("before_visit"), int)})
    out = []
    for k in ks:
        by = {}
        for r in early:
            if r.get("before_visit") == k:
                by.setdefault(str(r.get("item") or r.get("by") or "early"), []).append(r)
        out += [((version, "early", k, item), rows) for item, rows in by.items()]
        rows = [r for r in _jsonl(os.path.join(d, "visit_%d" % k, "rows.jsonl")) if isinstance(r, dict)]
        if rows:
            out.append(((version, "visit", k, None), rows))
    return out


def _vkey(name):
    m = VERSION_DIR.match(name)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)) if m else None


SEALED_LOOKS_REL = os.path.join("judge_looks", "verdicts.jsonl")


def _previous_versions(vd, version):
    prev = os.path.join(vd, "previous")
    return sorted((v for v in (os.listdir(prev) if os.path.isdir(prev) else []) if _vkey(v) and v != version), key=_vkey)


def _read_json_opt(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise Unmeasured("%s cannot be read (%s)" % (path, e))


def _bars_of(data):
    if isinstance(data, list):
        return [b["id"] if isinstance(b, dict) and b.get("id") else str(b) for b in data if b]
    if isinstance(data, dict):
        for key in ("bars", "locked", "ids"):
            if isinstance(data.get(key), (list, dict)):
                return _bars_of(data[key])
        if any(k in data for k in ("schema", "mod", "version", "locked_from_commit", "record")):
            return []
        return [str(k) for k in data.keys()]
    return []


def _walk_passes_from_prev(vd, olds, version=None):
    """-> {line_item: {verdict, version, commit, mod_sha}} from passed previous versions on disk
    (`version/passes/<v>.json`, `version/previous/<v>/stage_record.json`, and `walk_brief/walk_N_result.json`)."""
    out = {}
    cur_k = _vkey(version) if version else None
    passes_dir = os.path.join(vd, "passes")
    if os.path.isdir(passes_dir):
        pass_vs = []
        for fn in os.listdir(passes_dir):
            if not fn.endswith(".json"):
                continue
            v = fn[:-5]
            vk = _vkey(v)
            if not vk or v == version or (cur_k is not None and vk >= cur_k):
                continue
            pass_vs.append(v)
        for v in sorted(pass_vs, key=_vkey):
            pr = _read_json_opt(os.path.join(passes_dir, v + ".json"))
            if not isinstance(pr, dict):
                continue
            bld = pr.get("build") if isinstance(pr.get("build"), dict) else {}
            c = bld.get("mod_sha") or pr.get("commit")
            if str(c or "").upper() == "UNMEASURED":
                c = pr.get("commit")
            if not c or str(c).upper() == "UNMEASURED":
                continue
            for b in _bars_of(pr.get("bars")):
                out[b] = {"verdict": "PASS", "version": v, "commit": str(c), "mod_sha": str(c)}
    prev = os.path.join(vd, "previous")
    for v in olds:
        pdir = os.path.join(prev, v)
        rec = _read_json_opt(os.path.join(pdir, "stage_record.json"))
        if isinstance(rec, dict):
            if isinstance(rec.get("walk_passes"), dict):
                for li, val in rec["walk_passes"].items():
                    if isinstance(val, dict) and str(val.get("verdict") or "PASS").upper() == "PASS":
                        c = val.get("commit") or val.get("mod_sha")
                        out[li] = dict(val, version=v, commit=c, mod_sha=c)
            else:
                moves = [m for m in (rec.get("moves") or []) if isinstance(m, dict) and m.get("to") == "passed"]
                if rec.get("stage") == "passed" or moves:
                    c = rec.get("passed_commit") or rec.get("commit")
                    if not c and moves:
                        c = moves[-1].get("commit") or moves[-1].get("sha")
                    if c:
                        bars = _bars_of(rec.get("bars"))
                        if not bars:
                            lb = _read_json_opt(os.path.join(pdir, "locked_bars.json"))
                            bars = _bars_of(lb)
                        for b in bars:
                            out[b] = {"verdict": "PASS", "version": v, "commit": c, "mod_sha": c}
        wb_dir = os.path.join(pdir, "walk_brief")
        if os.path.isdir(wb_dir):
            for name in sorted(os.listdir(wb_dir)):
                if re.match(r"^walk_\d+_result\.json$", name):
                    wr = _read_json_opt(os.path.join(wb_dir, name))
                    if isinstance(wr, dict) and wr.get("passes"):
                        c = wr.get("commit") or wr.get("mod_sha")
                        if c:
                            for li in wr["passes"]:
                                out[str(li)] = {"verdict": "PASS", "version": v, "commit": c, "mod_sha": c}
    return out


def _passed_item_id(li):
    if isinstance(li, dict):
        v = li.get("clause") or li.get("line_item") or li.get("id")
        return str(v) if v else None
    return str(li) if li else None


def _apply_verdict_to_prior(prior, rec):
    if rec.get("phase_only") or rec.get("kind") == "phase_observation":
        return  # original phase evidence is not a locked-bar acceptance
    commit = rec.get("commit") or rec.get("sha")
    verdict = str(rec.get("verdict") or "").upper()
    extra = {}
    if rec.get("loaded_build") or rec.get("build"):
        extra["loaded_build"] = rec.get("loaded_build") or rec.get("build")
    if rec.get("mod_list_hash") is not None:
        extra["mod_list_hash"] = rec.get("mod_list_hash")
    if rec.get("scene_input") is not None:
        extra["scene_input"] = rec["scene_input"]
    if verdict == "PASS":
        for li in (rec.get("passed") or rec.get("scope") or ()):
            cid = _passed_item_id(li)
            if cid:
                prior[cid] = dict({"verdict": "PASS", "commit": commit, "mod_sha": commit,
                                   "look_id": rec.get("look_id")}, **extra)
    else:
        passed_ids = set()
        for li in (rec.get("passed") or ()):
            cid = _passed_item_id(li)
            if cid:
                passed_ids.add(cid)
                prior[cid] = dict({"verdict": "PASS", "commit": commit, "mod_sha": commit,
                                   "look_id": rec.get("look_id")}, **extra)
        for ref in (rec.get("refusals") or ()):
            if isinstance(ref, dict):
                key = ref.get("key") if isinstance(ref.get("key"), dict) else {}
                li = key.get("line_item") or ref.get("line_item") or ref.get("clause")
                if li:
                    prior.pop(str(li), None)
        for bucket in ("could_not_look", "bar_flawed"):
            for ent in (rec.get(bucket) or ()):
                cid = _passed_item_id(ent)
                if cid:
                    prior.pop(cid, None)
        for li in (rec.get("open_exit_items") or ()):
            if li:
                prior.pop(str(li), None)
        if verdict in ("COULD NOT LOOK", "BAR FLAWED"):
            for li in (rec.get("scope") or ()):
                cid = _passed_item_id(li)
                if cid and cid not in passed_ids:
                    prior.pop(cid, None)


def _look_item_tests(tt, item):
    all_tests = tt.get("tests") if isinstance(tt, dict) and isinstance(tt.get("tests"), dict) else {}
    if item in all_tests and isinstance(all_tests[item], dict):
        return {item: all_tests[item]}
    bars = tt.get("bars") if isinstance(tt, dict) else None
    bar = None
    if isinstance(bars, list):
        bar = next((b for b in bars if isinstance(b, dict) and b.get("id") == item), None)
    elif isinstance(bars, dict) and isinstance(bars.get(item), dict):
        bar = bars[item]
    if bar:
        return {t: all_tests[t] for t in (bar.get("decides") or ()) if t in all_tests and isinstance(all_tests[t], dict)}
    return {}


def _look_relate(root, mod, tt, new_commit, *, picture=False):
    """-> relate(passed) for a look at `new_commit`: the look scope's own relation (judge_beside._item_touched_since,
    read on the test table at the look's commit), so a bar the scope leaves out is the bar this detector calls
    untouched, and a bar whose own text or checks changed is owed, never OVER (DirectSun 0.1.0 look
    LOOK-DirectSun-blind_round-1-387495, 2026-12-11; selftest_look_scope_matches_overmeasure.py).
    Picture passes instead stand by scene identity and recorded applicability evidence; source membership alone
    says nothing about their reading. Earlier-version walk passes keep their existing source relation."""
    import judge_beside as JB

    def relate(passed):
        if not new_commit:
            raise Unmeasured("sealed look names no commit")
        try:
            look_tt = JB._commit_json(root, new_commit, "design/concepts/%s/version/test_table.json" % mod)
        except JB.CouldNotLook:
            look_tt = tt
        bars = (look_tt or {}).get("bars") if isinstance(look_tt, dict) else None
        table_bars = {b["id"]: b for b in bars or () if isinstance(b, dict) and b.get("id")}
        states = {}
        for li, prec in passed.items():
            if picture and (prec or {}).get("source") != "his_walk":
                states[li] = "untouched"  # scene identity and recorded evidence decide picture applicability
                continue
            p_sha = (prec or {}).get("commit") or (prec or {}).get("mod_sha")
            if not p_sha:
                states[li] = "unreadable"
                continue
            t = JB._item_touched_since(root, mod, look_tt, table_bars, li, p_sha, new_commit)
            states[li] = "touched" if t is True else "untouched" if t is False else "unreadable"
        return states
    return relate


PICTURE_LOOK_KINDS = ("live_game", "art")


def _picture_look_owed(rec):
    kind = str(rec.get("kind") or "")
    if kind not in PICTURE_LOOK_KINDS:
        return None
    def owed(passed):
        why = {}
        for li, prec in passed.items():
            if (prec or {}).get("source") == "his_walk":
                continue
            if rec.get("scene_input") is not None and rec["scene_input"] != (prec or {}).get("scene_input"):
                why[li] = "picture look of another scene contract, staging or bar words"
        return why
    return owed


def _repaired_look_owed(rec, earlier_rows):
    """-> owed(passed) for a `repaired_check` look: the exit rule (judge_beside.repaired_check_row_counts) counts a
    builder-repaired check only after a sealed PASS repaired_check look with both readings, so a check with no such
    earlier look is owed this look, whatever an earlier REFUSE listed as passed (GimmeSomeSlack 0.4.0 look
    LOOK-GimmeSomeSlack-repaired_check-1-2aafb7, 2026-12-10: f4b7b6 REFUSE listed sc_wire_jobs_live passed). None for
    any other kind."""
    if str(rec.get("kind") or "") != "repaired_check":
        return None
    import judge_beside as JB

    counted = [r for r in earlier_rows if r.get("kind") == "repaired_check" and JB.valid_seal(r)]

    def owed(passed):
        why = {}
        for li in passed:
            ok, reason = JB.repaired_check_row_counts({"check": li, "builder_repaired": True}, counted)
            if not ok:
                why[li] = reason
        return why
    return owed


def disk_looks(root, mod, version):
    """Read sealed non-void judge looks from `version/judge_looks/verdicts.jsonl` (with prior passes keyed by look
    kind from `version/previous/<v>/judge_looks/verdicts.jsonl`, earlier-version rows of `verdicts.jsonl`, earlier
    looks of this version, and passed previous walks from `version/passes/<v>.json`)."""
    import maturation as M
    import judge_beside as JB
    vd = os.path.join(M.mod_dir(root, mod), "version")
    cur_rows = [JB.with_scene_input_now(root, mod, r) for r in _jsonl(os.path.join(vd, SEALED_LOOKS_REL))
                if isinstance(r, dict) and r.get("sealed") and not r.get("void")]
    if not cur_rows:
        return []
    olds = _previous_versions(vd, version)
    walk_passes = _walk_passes_from_prev(vd, olds, version=version)
    prior_by_kind = {}
    prev = os.path.join(vd, "previous")
    for v in olds:
        for r in _jsonl(os.path.join(prev, v, SEALED_LOOKS_REL)):
            if isinstance(r, dict) and r.get("sealed") and not r.get("void"):
                r = JB.with_scene_input_now(root, mod, r)
                kk = str(r.get("kind") or "")
                if kk != "blind_round":
                    key = (kk,r.get("scene_input")) if kk in PICTURE_LOOK_KINDS and r.get("scene_input") is not None else kk
                    _apply_verdict_to_prior(prior_by_kind.setdefault(key, {}), r)
    cur_k = _vkey(version) if version else None
    tt, _ = table(root, mod)
    out = []
    for idx, rec in enumerate(cur_rows):
        rv = rec.get("version")
        kind_key = str(rec.get("kind") or "")
        context_key = ((kind_key,rec.get("scene_input")) if kind_key in PICTURE_LOOK_KINDS and rec.get("scene_input") is not None else kind_key)
        k_prior = prior_by_kind.setdefault(context_key, {})
        if rv and version and rv != version:
            rvk = _vkey(rv)
            if rvk and cur_k and rvk < cur_k and kind_key != "blind_round":
                _apply_verdict_to_prior(k_prior, rec)
            continue
        if rec.get("set_aside"):
            _apply_verdict_to_prior(k_prior, rec)
            continue  # applicability evidence is not another paid look
        commit = rec.get("commit") or rec.get("sha")
        out.append({
            "look_id": str(rec.get("look_id") or ("look_%d" % (idx + 1))),
            "commit": commit,
            "scope": list(rec.get("scope") or ()),
            "prior_passes": dict(k_prior),
            "walk_passes": dict(walk_passes),
            "relate": _look_relate(root, mod, tt, commit, picture=kind_key in PICTURE_LOOK_KINDS),
            "owed": _picture_look_owed(rec) or _repaired_look_owed(rec, cur_rows[:idx]),
        })
        _apply_verdict_to_prior(k_prior, rec)
    return out


def all_runs(root, mod):
    """-> (version, [(run key, [rows])]): every in-game run of the mod, oldest version first; the current version last."""
    import maturation as M
    vd = os.path.join(M.mod_dir(root, mod), "version")
    try:
        with open(os.path.join(vd, "VERSION.json"), encoding="utf-8") as f:
            version = json.load(f).get("version")
    except (OSError, ValueError) as e:
        raise Unmeasured("version/VERSION.json cannot be read (%s)" % e)
    prev = os.path.join(vd, "previous")
    olds = _previous_versions(vd, version)
    out = []
    for v in olds:
        out += _runs_in(os.path.join(prev, v, "in_game"), v)
    out += _runs_in(os.path.join(vd, "in_game"), version)
    return version, out


def _check(r):
    return r.get("test") or r.get("id")


def _planted(r):
    """A run on a planted fault checks the check, not the mod: it is not a measurement of the mod."""
    return bool(r.get("planted")) or any("PLANTED" in str(s) for s in r.get("stamps") or [])


def prior_of(runs, upto):
    """-> {check: [(i, row)]} of every non-planted run before the run key `upto` (None: every run)."""
    out, i = {}, 0
    for key, rows in runs:
        if key == upto:
            break
        for r in rows:
            t = _check(r)
            if t and not _planted(r):
                out.setdefault(t, []).append((i, r))
                i += 1
    return out


# ---- the relation and the owed reasons, read from the repo -----------------------------------------------------------

def table(root, mod):
    import maturation as M
    tt, err = M.read_json(root, mod, "version/test_table.json")
    if tt is None:
        raise Unmeasured("version/test_table.json: %s" % err)
    return tt, dict(M.ingame_tests(tt))


def _parse_ts(val):
    """-> timezone-aware UTC datetime for an ISO-8601 timestamp string, else None."""
    if not val or not isinstance(val, str):
        return None
    try:
        dt = datetime.datetime.fromisoformat(val.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.astimezone(datetime.timezone.utc) if dt.tzinfo is not None else None


def _ledger_cutoffs(prior, cur_rows):
    """-> (run_cutoff, class_cutoff) for judging `cur_rows` against `scene_runs.jsonl` as it stood before `cur_rows`
    ran: `run_cutoff` is the latest prior row timestamp strictly before `cur_rows`' earliest timestamp (so ledger run
    lines written by `cur_rows` itself or later runs are excluded), and `class_cutoff` is `cur_rows`' earliest
    timestamp (so reclassifications recorded before `cur_rows` began still count)."""
    cur_ats = [_parse_ts(r.get("at")) for r in (cur_rows or ()) if isinstance(r, dict)]
    cur_ats = [a for a in cur_ats if a is not None]
    cur_min = min(cur_ats) if cur_ats else None
    prior_ats = [_parse_ts(r.get("at")) for rs in (prior or {}).values() for _, r in rs if isinstance(r, dict)]
    prior_ats = [a for a in prior_ats if a is not None and (cur_min is None or a < cur_min)]
    return (max(prior_ats) if prior_ats else None), cur_min


def _ledger_veto(root, mod, veto_checks, passed, tests, ledger_cutoffs=None):
    """-> {check: why} for checks whose earlier PASS is refused by scene_verdicts before the judged run."""
    import maturation as M
    import scene_verdicts as SV
    builds = {t: M.ledger_build(passed.get(t)) for t, _ in veto_checks}
    rel = M._ledger_relation(root, mod, tests)
    run_cutoff, class_cutoff = ledger_cutoffs or (None, None)
    if run_cutoff is None:
        veto = SV.exit_veto(root, mod, veto_checks, {t: "pass" for t, _ in veto_checks},
                            builds=builds, relation=rel)[0]
        return {t: w for t, (_cnt, w) in veto.items()}
    try:
        lines, there = SV.read(root, mod)
    except SV.Unreadable as e:
        return {t: "the scene verdict ledger could not be read (%s): an UNRESOLVED run may stand there" % e
                for t, _ in veto_checks}
    if not there:
        return {}
    prior_lines = []
    for x in lines:
        ts = _parse_ts(x.get("at"))
        if ts is not None:
            if x.get("rec") == "class":
                if (class_cutoff is not None and ts >= class_cutoff) or (class_cutoff is None and ts > run_cutoff):
                    continue
            elif ts > run_cutoff:
                continue
        prior_lines.append(x)
    out = {}
    for t, spec in veto_checks:
        s = SV.summary(spec, prior_lines, SV.ledger_scene(t, spec), build=builds.get(t), relation=rel, check=t)
        if s["state"] == SV.NONE or s["verdict"] == "PASS":
            continue
        out[t] = "the scene verdict ledger reads %s (%s): a receipt is not a verdict" % (
            s["verdict"] or s["state"], "; ".join(s["why"]) or "no reason given")
    return out


def readers(root, mod, tt, tests, new, ledger_cutoffs=None):
    """-> (relate, owed) for judge, at commit `new`."""
    import build_match as BM
    import maturation as M
    import rerun_relation as RR

    def relate(passed):
        res = RR.relate(root, mod, {t: tests[t] for t in passed}, passed, new=new, compare_mod_lists=True)
        relate.new = res.get("new")
        return {t: (res["rows"].get(t) or {}).get("state") for t in passed}

    def owed(passed):
        import conductor_assert as CA
        why = dict(BM.planned_list_owed(root, mod, [(t, tests[t]) for t in passed], passed, getattr(relate, "new", None)))
        for u in M.unrun_owed(root, mod, tt, carried=passed):
            if u.get("check") in passed:
                why.setdefault(u["check"], "an UNRUN row: %s" % u.get("owed_why", ""))
        veto_checks = [(t, tests[t]) for t in passed if not CA.overrules_reading(passed.get(t))]
        if veto_checks:
            for t, w in _ledger_veto(root, mod, veto_checks, passed, tests, ledger_cutoffs=ledger_cutoffs).items():
                why.setdefault(t, w)
        return why
    return relate, owed


def _new_of(rows):
    """The commit a run measured: its last row's mod_sha (a mid-run fix moves it)."""
    for r in reversed(rows):
        if r.get("mod_sha"):
            return str(r["mod_sha"])
    return None


def judge_run(root, mod, runs, key, tt, tests):
    rows = [r for r in dict(runs)[key] if not _planted(r)]
    taken = [_check(r) for r in rows if _check(r)]
    if not taken:
        return judge([], tests, {}, None, None)
    new = _new_of(rows)
    if not new:
        raise Unmeasured("the run's rows name no mod_sha")
    prior = prior_of(runs, key)
    relate, owed = readers(root, mod, tt, tests, new, ledger_cutoffs=_ledger_cutoffs(prior, rows))
    return judge(taken, tests, prior, relate, owed)


def judge_brief(root, mod, runs, version, n, to_run, tt, tests, new="HEAD"):
    """The brief of visit n of the current version: every row before that visit (its early rows included) is prior."""
    upto = next((k for k, _ in runs if k[0] == version and k[1] == "visit" and k[2] >= n), None)
    prior = prior_of(runs, upto)
    cutoffs = _ledger_cutoffs(prior, dict(runs)[upto]) if upto is not None else None
    relate, owed = readers(root, mod, tt, tests, new, ledger_cutoffs=cutoffs)
    return judge(list(to_run), tests, prior, relate, owed)


def run_where(key):
    v, kind, k, item = key
    return "visit %d" % k if kind == "visit" else "early run of %s before visit %d" % (item, k)


# ---- raising: one fixed item per cause --------------------------------------------------------------------------------

def item_state(iid):
    import model
    it = model.replay(model.read()).items.get(iid)
    return it.state if it else None


def _ingest():
    import importlib.util
    path = os.path.join(REPO, "src", "RimMandrake", "Utils", "testq", "ingest.py")
    spec = importlib.util.spec_from_file_location("overmeasure_ingest", path)
    ing = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ing)
    return ing


def raise_item(kind, text, state=item_state, ing=None, lock=None):
    """File or reopen the cause's fixed item with `text`, under the ingest lock, and publish. -> (ok, what was done)."""
    iid, title = FIXED[kind]
    if lock is None:
        import dispatcher as D
        lk = D.git_lock()
        if lk is None:
            return False, "ingest.lock stayed busy; nothing filed (the next tick tries again)"
    else:
        lk = lock
    try:
        import fulltext as FT
        ing = ing or _ingest()
        s = state(iid)
        why = "overmeasure.py (deterministic, no AI): " + text
        if s in RETIRED_STATES:
            return True, "%s is %s, so nothing was filed or reopened (file a successor if the cause is back)" % (iid, s)
        if s is None:
            rc, out = ing.rimflow("spawn", "--from", PARENT, "--for", "BENCH", "--needs", "offline", "--name", iid,
                                  "--title", title, "--why", why)
            did = "filed %s" % iid
        elif s in REOPEN_STATES:
            rc, out = ing.rimflow("live", iid, "--result", "broken", "--detail", FT.fit(text, 300))   # the whole text is the note below
            did = "reopened %s (was %s)" % (iid, s)
        else:
            rc, out = 0, ""
            did = "noted on %s (%s)" % (iid, s)
        if rc:
            return False, "%s refused: %s" % (did, FT.fit(out, 300, tail=True))
        rc, out = ing.rimflow("note", iid, "--text", "OVER-MEASURE: " + text)
        if rc:
            return False, "%s, and its note was refused: %s" % (did, FT.fit(out, 300, tail=True))
        pub = ing.publish(1, message="ledger: overmeasure %s %s" % (did.split()[0], iid))
        return True, "%s; publish: %s" % (did, pub)
    finally:
        if lock is None:
            lk.close()


def conductor_need(text, now, path=None):
    """One NEEDS CONDUCTOR line in the Conductor log (the guards quiet_scan.conductor_need uses)."""
    import detached_helper as DH
    import doorbell
    import conductor_log_guard
    path = path or DH.conductor_log_path()
    if (os.path.abspath(path) == os.path.abspath(DH.REAL_LOG)
            and os.environ.get("RM_DISPATCHER_STATE", doorbell.DEFAULT_STATE) != doorbell.DEFAULT_STATE):
        raise RuntimeError("refusing to write the REAL conductor log from a test process: " + path)
    conductor_log_guard.refuse_if_test(path)
    import handoff_record as HR
    rec, _ = HR.shadow_write({"writer": "overmeasure", "ticket": "none", "about": "run:overmeasure",
                              "kind": "checks ran that no change touched", "outcome": "alarm", "reason": "-",
                              "evidence": "overmeasure", "text": "NEEDS CONDUCTOR (overmeasure): " + text}, now=now)
    if HR.old_line_owed(rec):         # a live writer whose record a program takes writes no line (§7 step 3)
        with open(path, "a", encoding="utf-8") as f:
            f.write("\n%s — NEEDS CONDUCTOR (overmeasure): %s\n" % (DH.iso(now), text))


# ---- the tick ---------------------------------------------------------------------------------------------------------

def brief_now(root, mod, n, tt, fx=None):
    """-> the to_run of visit n's Stage 6 brief built now, at HEAD: the commit judge_brief's relation reads. fx["to_run"]
    (root, mod, n, tt) stands in the builder (a selftest plants a brief). A builder that fails is Unmeasured."""
    build = (fx or {}).get("to_run")
    try:
        if build:
            return list(build(root, mod, n, tt))
        import maturation as M
        return list(M.ingame_to_run(root, mod, n, tt)[0])
    except Exception as e:      # noqa: BLE001  a brief that cannot be built now is could-not-look, never "nothing over"
        raise Unmeasured("the brief of visit %d could not be built at HEAD: %s: %s" % (n, type(e).__name__, e))


def _sig(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]


def observe(root, st, facts, now, rd, fx=None):
    """One pass over the tick's mods. st["overmeasure"] holds what was judged ({key: sig}), what was raised ({key: [ids]})
    and the baseline (the runs on disk at the first pass are history: judged by hand with `runs`, never filed). A mod
    with a live unit has its runs judged after the unit ends (a visit still writes rows). A finding raises its cause's item
    once per judged key; rd["overmeasure"] reads what was judged, raised and could not be looked at. A failure in here
    never costs the tick: the caller guards it."""
    fx = fx or {}
    om = st.setdefault("overmeasure", {})
    seen = om.setdefault("judged", {})
    raised = om.setdefault("raised", {})       # {key: [the OVER ids already raised]}: a key raises a check once
    first = not om.get("baseline_at")
    out = rd.setdefault("overmeasure", {"judged": 0, "raised": [], "unmeasured": [], "baseline": 0})
    do_raise = fx.get("raise", raise_item)
    need = fx.get("need", conductor_need)
    for mod, f in sorted((facts or {}).items()):
        if not isinstance(f, dict):
            continue
        try:
            version, runs = all_runs(root, mod)
        except Unmeasured as e:
            out["unmeasured"].append("%s: %s" % (mod, e))
            continue
        todo = []
        live = f.get("live_units")
        for key, rows in runs:
            if key[0] != version:
                continue
            if isinstance(live, list) and live and not first:
                break       # a run still writes rows: it is judged on the first tick after it ends
            k = "run|%s|%s|%s|%s|%s" % ((mod,) + key)
            sig = _sig(rows)
            if seen.get(k) == sig:
                continue
            if first:
                seen[k] = sig
                out["baseline"] += 1
                continue
            todo.append(("run", k, sig, key, rows))
        if f.get("stage") == "in_game" and isinstance(f.get("to_run"), list) and f.get("visit"):
            k = "brief|%s|%s|%s" % (mod, version, f["visit"])
            sig = _sig(sorted(f["to_run"]))
            if seen.get(k) != sig:
                todo.append(("brief", k, sig, f["visit"], f["to_run"]))
        if todo:
            try:
                tt, tests = table(root, mod)
            except Unmeasured as e:     # a mod with nothing to judge needs no table (a concept at the Designer)
                out["unmeasured"].append("%s: %s" % (mod, e))
                continue
        for kind, k, sig, key, what in todo:
            try:
                if kind == "run":
                    res, where = judge_run(root, mod, runs, key, tt, tests), run_where(key)
                else:
                    # the tick gathered `what` before it landed commits (maturation_dispatch._tick): judged against the
                    # relation of now, a check that a landing since left untouched read OVER though the brief was right
                    # when built. The brief is judged as it stands at the commit the judgment reads.
                    what = brief_now(root, mod, key, tt, fx)
                    res, where = judge_brief(root, mod, runs, version, key, what, tt, tests), "the brief of visit %d" % key
            except Unmeasured as e:
                out["unmeasured"].append("%s %s: UNMEASURED, %s" % (mod, k, e))
                continue
            out["judged"] += 1
            told = set(raised.get(k) or [])
            if [t for t in res["over"] if t not in told]:
                text = line(kind, mod, version, where, res)
                ok, did = do_raise(kind, text)
                out["raised"].append({"key": k, "ok": ok, "did": did, "text": text})
                if not ok:
                    out["unmeasured"].append("%s: the raise did not land (%s); judged again next tick" % (k, did))
                    rd.setdefault("needs_conductor", []).append("over-measure, not yet filed: %s (%s)" % (text, did))
                    continue
                raised[k] = sorted(told | set(res["over"]))
                msg = "over-measure: %s. %s. Fix the cause, or say why the over checks are owed." % (text, did)
                rd.setdefault("needs_conductor", []).append(msg)
                try:
                    need(msg, now)
                except Exception as e:      # noqa: BLE001  the line stays on the reading and the page
                    out["unmeasured"].append("%s: the NEEDS CONDUCTOR line was not written (%s)" % (k, e))
            seen[k] = sig
        if f.get("looks") is not None:
            looks, looks_from_disk = f.get("looks"), False
        else:
            looks, looks_from_disk = [], True
            try:
                looks = disk_looks(root, mod, version)
            except Unmeasured as e:
                out["unmeasured"].append("%s: %s" % (mod, e))
        if looks or f.get("reload_segments"):
            observe_looks_and_reloads(st, mod, version, looks, f.get("reload_segments"), now, rd, fx=fx,
                                      baseline_looks=(first and looks_from_disk))
    if first:
        om["baseline_at"] = now
    return rd


# ---- the hand commands -----------------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("brief", help="judge the brief of a visit of the current version, at HEAD")
    b.add_argument("--mod", required=True)
    b.add_argument("--visit", type=int, help="default: the visit after the last one on disk")
    r = sub.add_parser("runs", help="judge every run of the current version")
    r.add_argument("--mod", required=True)
    for p in (b, r):
        p.add_argument("--root", default=REPO)
    a = ap.parse_args(argv)
    root = os.path.abspath(a.root)
    try:
        version, runs = all_runs(root, a.mod)
        tt, tests = table(root, a.mod)
        if a.cmd == "brief":
            n = a.visit or max([k[2] for k, _ in runs if k[0] == version and k[1] == "visit"] + [0]) + 1
            to_run = brief_now(root, a.mod, n, tt)
            res = judge_brief(root, a.mod, runs, version, n, to_run, tt, tests)
            print(line("brief", a.mod, version, "the brief of visit %d" % n, res))
            return 1 if res["over"] else 0
        over = 0
        for key, _ in [x for x in runs if x[0][0] == version]:
            res = judge_run(root, a.mod, runs, key, tt, tests)
            print(line("run", a.mod, version, run_where(key), res))
            over += bool(res["over"])
        if not [x for x in runs if x[0][0] == version]:
            print("%s %s: no in-game run of this version yet" % (a.mod, version))
        return 1 if over else 0
    except Unmeasured as e:
        print("UNMEASURED: %s" % e)
        return 3


if __name__ == "__main__":
    sys.exit(main())
