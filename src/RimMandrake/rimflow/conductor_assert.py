#!/usr/bin/env python3
"""conductor_assert.py: the Conductor asserts that checks which already passed pass again. No AI; no game.

The user, 2026-12-10 about 11:45 PM PST, word for word: "Ruling: If you saw evidence that it had already passed some
number of checks, you should have the authority to ASSERT right now that it passes those checks agian, period,
overruling the judge and the testing scenarios. This is a vital new functionality. Make it happen." Standing ruling:
design/RimMandrake/standing_rulings.md §The Conductor may assert that a passed check passes again. Page (each promise
with its test): design/specs/2026-12-10-conductor-asserts-passed-checks/boundary.md.

    python3 src/RimMandrake/rimflow/conductor_assert.py pass <Mod> (--checks a,b | --all-owed [--kind in_game|offline]
        | --card blind_challenge) --why "<the Conductor's reason>" [--except a,b] [--dry-run]
    python3 src/RimMandrake/rimflow/conductor_assert.py show <Mod>

Exit 0: every named check asserted (or, with --dry-run, would be). 1: one or more refused (the others are asserted).
2: the caller may not assert, or the mod's records cannot be read (nothing written).

The record: design/concepts/<Mod>/version/conductor_asserted.jsonl, one row per asserted check or card, written under the
mod record's lock. How each reader takes it:
  in_game   the row's `row` joins the in-game row feed as an early row does (build_match._split_early): it is the pass
            row with mod_sha set to the commit that the assertion stands on, so the change relation decides, as for any
            row, whether a later change owes the check again; maturation.read_ingame_exit counts it as a pass over a
            newer FAIL, a kind reading or a scene verdict ledger (is_asserted).
  offline   judge_certificate.certify and run_offline read `standing` with the decider's reads hash now.
  card      maturation.read_exit (blind_challenge) and report_cards.read_states/reread_met read `standing` with the
            commit now; it stands while nothing that the card's checks read changed since and the checks are the same.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

RECORD = "version/conductor_asserted.jsonl"
RULING_ITEM = "RIMMANDRAKE_BUILD_CONDUCTOR_ASSERTS_PASSED_CHECKS_PASS_AGAIN"
RULING = "The Conductor may assert that a passed check passes again"
BY = "CONDUCTOR"
IN_GAME, OFFLINE, CARD = "in_game", "offline", "card"
CARDS = ("blind_challenge",)        # the cards whose own exit reader takes an assertion (read_exit)
# a pass row's fields that say a repair or a fix in a sitting: the assertion overrules them, so its row carries none
REPAIR_KEYS = ("repair", "repair_commit", "repaired_by", "builder_repaired", "mod_fix", "mod_fixes", "class", "owner",
               "unrepaired", "void_system", "classed", "_visit", "_early", "_version", "before_visit")
GIT_S = 120     # danger: a git call that hangs holds the reader; longest measured git rev-parse/merge-base < 1 s


class Refused(Exception):
    """The caller may not assert, or the mod cannot be read: nothing is written."""


# ---- reading the record ---------------------------------------------------------------------------------------------

def record_path(root, mod):
    return os.path.join(root, "design", "concepts", mod, RECORD)


def read_rows(root, mod):
    """-> (rows, None) oldest first, or (None, why) when the file is there and cannot be read. No file: ([], None).
    Inside a Dispatch tick scope the file is parsed once while its size and time stand (one tick opened FlowWorks's
    record 213 times, 2026-12-11; tick_scope.py), and each caller gets its own list of its own row copies."""
    import tick_scope as TS
    p = record_path(root, mod)
    rows, why = TS.kept(("conductor_asserted", os.path.abspath(p)), [p], lambda: _read_rows(p))
    return ([dict(r) for r in rows] if rows is not None else None), why


def _read_rows(p):
    if not os.path.exists(p):
        return [], None
    out = []
    try:
        with open(p, encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except ValueError as e:
                    return None, "%s line %d is not JSON (%s)" % (RECORD, i, e)
                if isinstance(r, dict):
                    out.append(r)
    except OSError as e:
        return None, "%s cannot be read (%s)" % (RECORD, e)
    return out, None


def _rows(root, mod):
    rows, _ = read_rows(root, mod)
    return rows or []


def is_asserted(row):
    """True when an in-game row is one that this tool fed in (it carries `asserted` by the Conductor)."""
    a = (row or {}).get("asserted") if isinstance(row, dict) else None
    return isinstance(a, dict) and a.get("by") == BY


def is_owner_row(row):
    """True when an in-game row is the user's own verdict on a run (`maturation.py owner-row`): by OWNER, with his words
    (`owner_said`) or a card (`by_card`), and the row it overrules (`overrules`)."""
    return isinstance(row, dict) and str(row.get("by") or "").upper() == "OWNER" and bool(row.get("overrules")) and bool(
        str(row.get("owner_said") or row.get("by_card") or "").strip())


def overrules_reading(row):
    """True when a row stands over the judge and the scenes' readings until a change touches what its check reads: the
    Conductor's assertion or the user's own verdict row. Every reader that lets a standing row stop the kind reading, the
    earlier-FAIL count and the scene verdict ledger asks this, never is_asserted alone."""
    return is_asserted(row) or is_owner_row(row)


def pac(t):
    """An ISO time in the Pacific words a person reads ("2026-12-10 11:52 PM PST"), or the text as it is."""
    try:
        d = dt.datetime.fromisoformat(str(t))
    except (TypeError, ValueError):
        return str(t or "an unrecorded time")
    import maturation as M
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return M.pac_heading(d.timestamp())


def words(a):
    """The words every reader prints for an assertion (a record row, or an in-game row's `asserted` field)."""
    if is_owner_row(a):
        return "ruled %s by the user on %s, not run again (run of %s)" % (
            str(a.get("verdict") or "").upper(), pac(a.get("at")), str(a.get("overrules")).split(" ")[0])
    a = a.get("asserted") if is_asserted(a) else a
    cf = (a or {}).get("carried_from") or {}
    return "asserted by the Conductor on %s, not run again (passed on %s at %s)" % (
        pac((a or {}).get("at")), str(cf.get("build") or "an unrecorded build")[:16], pac(cf.get("at")))


# ---- identities ------------------------------------------------------------------------------------------------------

def _git(root, *args):
    try:
        p = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True, timeout=GIT_S)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout.strip() if p.returncode == 0 and p.stdout.strip() else None


def commit_now(root):
    """-> the commit an assertion stands on: the newest commit of HEAD that origin/main holds (a local commit that a
    landing rebases would leave a sha nobody else can resolve), else HEAD; None when git cannot say."""
    return _git(root, "merge-base", "HEAD", "origin/main") or _git(root, "rev-parse", "HEAD")


def card_tests_hash(tt, card):
    """-> a hash of the card's checks in the test table with their run stamps removed (a stamp is a run, not a change)."""
    import report_cards as RC
    tests = {k: {f: v for f, v in t.items() if f != "runs_today"} for k, t in RC.card_tests(tt, card).items()}
    return "sha256:" + hashlib.sha256(json.dumps(tests, sort_keys=True, default=str).encode()).hexdigest()


def _card_paths(tt, card):
    """What a card assertion is read against: the files its checks read, never its own records (the test table's
    stamps, the cycle folder): those are runs, and the checks themselves are compared by card_tests_hash."""
    import report_cards as RC
    return RC.exit_reads(tt, card)


# ---- standing --------------------------------------------------------------------------------------------------------

def _newest(rows, key, name, kind=None):
    rows = [r for r in rows if r.get(key) == name and (kind is None or r.get("kind") == kind)]
    return rows[-1] if rows else None


def standing(root, mod, check_or_card, identity_now, *, tt=None, touched=None, relate=None):
    """-> the assertion row that stands for `check_or_card` on `identity_now`, or None.
    offline: identity_now is the decider's reads hash now (judge_certificate.test_build); it stands when equal.
    card: identity_now is the commit now; it stands when equal to its commit, or when nothing the card's checks read
          changed between the two (touched(a, b) False; report_cards.git_touched) and its checks hash equal.
    in_game: identity_now is the commit now; it stands when equal to its commit, or when the change relation reads the
          check untouched since it (relate; rerun_relation.relate). The in-game readers read the row feed instead,
          which comes to the same answer; `show` and the walk brief use this.
    Only assertions for the current stage record version can stand."""
    rows = _rows(root, mod)
    if not rows or not identity_now:
        return None
    import maturation as M
    rec, _ = M.read_json(root, mod, M.RECORD)
    version = rec.get("version") if isinstance(rec, dict) else None
    if version is None:
        return None
    rows = [r for r in rows if str(r.get("version")) == str(version)]
    r = _newest(rows, "card", check_or_card, CARD) or _newest(rows, "check", check_or_card)
    if not r:
        return None
    ident = r.get("identity") or {}
    kind = r.get("kind")
    if kind == OFFLINE:
        if isinstance(identity_now, dict):      # {build, command}: a command swapped since is a change, as certify reads it
            return r if ident.get("build") == identity_now.get("build") and (
                ident.get("command") == identity_now.get("command")) else None
        return r if ident.get("build") == identity_now else None
    a = ident.get("commit")
    if not a:
        return None
    if kind == CARD:
        tt = tt if tt is not None else M.read_json(root, mod, "version/test_table.json")[0]
        if tt is None or ident.get("tests") != card_tests_hash(tt, check_or_card):
            return None
        if a == identity_now:
            return r
        import report_cards as RC
        t = (touched or RC.git_touched(root, _card_paths(tt, check_or_card)))(a, identity_now)
        return r if t is False else None
    if kind == IN_GAME:
        if a == identity_now:
            return r
        import rerun_relation as RR
        tt = tt if tt is not None else M.read_json(root, mod, "version/test_table.json")[0]
        spec = dict(M.ingame_tests(tt or {})).get(check_or_card)
        if spec is None:
            return None
        try:
            rel = (relate or RR.relate)(root, mod, {check_or_card: spec}, {check_or_card: r.get("row") or {}},
                                        compare_mod_lists=True)
        except Exception:   # noqa: BLE001  a relation that cannot be read relates the check: it is owed
            return None
        return r if ((rel.get("rows") or {}).get(check_or_card) or {}).get("state") == "untouched" else None
    return None


def feed_rows(root, mod, version=None):
    """-> the in-game rows that the readers read, one per in-game assertion of `version` (None: the stage record's),
    oldest first: the asserted pass row with `before_visit`, `at` and `asserted`. build_match._split_early merges them
    with the early rows. Never raises: an unreadable record feeds nothing."""
    try:
        if version is None:
            import maturation as M
            rec, _ = M.read_json(root, mod, M.RECORD)
            version = (rec or {}).get("version") if isinstance(rec, dict) else None
        out = []
        for r in _rows(root, mod):
            row = r.get("row")
            if r.get("kind") != IN_GAME or not isinstance(row, dict) or not isinstance(r.get("before_visit"), int):
                continue
            if version is not None and str(r.get("version")) != str(version):
                continue
            out.append(dict(row, test=r.get("check"), before_visit=r["before_visit"], at=r.get("at"),
                            asserted={"by": BY, "at": r.get("at"), "why": r.get("why"), "ruling": r.get("ruling"),
                                      "carried_from": r.get("carried_from"), "newer_fail": r.get("newer_fail")}))
        return out
    except Exception:   # noqa: BLE001  the feed never breaks a reader: nothing asserted is read
        return []


def standing_all(root, mod):
    """-> {"standing": [row], "lapsed": [row], "why": None | cause}: every newest assertion per check or card, read
    against the mod now (the walk brief, `show`, ./pipe why and the Maturation page read this)."""
    import maturation as M
    rows, why = read_rows(root, mod)
    if rows is None:
        return {"standing": [], "lapsed": [], "superseded": [], "why": why}
    rec, _ = M.read_json(root, mod, M.RECORD)
    ver = (rec or {}).get("version") if isinstance(rec, dict) else None
    tt, _ = M.read_json(root, mod, "version/test_table.json")
    newest = {}
    for r in rows:
        if ver is None or str(r.get("version")) == str(ver):
            newest[(r.get("kind"), r.get("check") or r.get("card"))] = r
    if not newest:
        return {"standing": [], "lapsed": [], "superseded": [], "why": None}
    now = commit_now(root)
    # superseded: a run's own row decides the check now (build_match.carried_rows), so the readers do not read the
    # assertion. No change touched it: it is not a lapse (FlowWorks, 2026-12-11: 33 of 37 read LAPSED in 3 minutes).
    out = {"standing": [], "lapsed": [], "superseded": [], "why": None}
    ingame = {k[1]: r for k, r in newest.items() if k[0] == IN_GAME}
    rel = {}
    if ingame:
        import build_match as BM
        specs = dict(M.ingame_tests(tt or {}))
        try:
            last = BM.carried_rows(root, mod)
            rel = BM.RR.relate(root, mod, {c: specs[c] for c in ingame if c in specs},
                               {c: last.get(c) for c in ingame if c in specs}, compare_mod_lists=True)["rows"]
        except Exception:   # noqa: BLE001  a relation that cannot be read: each reads lapsed (owed)
            last, rel = {}, {}
    for (kind, name), r in sorted(newest.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        if kind == IN_GAME:
            lr = last.get(name)
            if isinstance(lr, dict) and not is_asserted(lr):
                out["superseded"].append(dict(r, decided_by={"verdict": lr.get("verdict"), "visit": lr.get("_visit"),
                                                             "at": lr.get("at")}))
                continue
            ok = is_asserted(lr) and (lr["asserted"].get("at") == r.get("at")) and \
                (rel.get(name) or {}).get("state") == "untouched"
        elif kind == OFFLINE:
            t = ((tt or {}).get("tests") or {}).get(name)
            if isinstance(t, dict):
                import judge_certificate as JC
                ok = standing(root, mod, name, {"build": JC.test_build(root, t),
                                                "command": t.get("command")}) is not None
            else:
                ok = False
        else:
            ok = standing(root, mod, name, now, tt=tt) is not None
        out["standing" if ok else "lapsed"].append(r)
    return out


def count_line(root, mod):
    """One line for ./pipe why and the Maturation page: how many assertions stand, or that the record cannot be read."""
    s = standing_all(root, mod)
    if s["why"]:
        return "Conductor assertions: could not be read (%s)" % s["why"]
    sup = s.get("superseded") or []
    if not s["standing"] and not s["lapsed"] and not sup:
        return None
    return "Conductor assertions: %d stand (not run again), %d lapsed since" % (len(s["standing"]), len(s["lapsed"])) \
        + (", %d decided by a run's own row" % len(sup) if sup else "")


# ---- finding the evidence -------------------------------------------------------------------------------------------

def _ingame_evidence(root, mod, check, runs):
    """-> {pass, where, visit, newer_fail} for the newest PASS of an in-game check in this version, or None."""
    import live_kinds as LK
    import maturation as M
    rows = [(v, r) for v, r in runs or [] if isinstance(r, dict) and not is_asserted(r) and not r.get("_version")
            and not LK.spoiled(r)]
    pi = None
    for i, (v, r) in enumerate(rows):
        if str(r.get("verdict", "")).upper() == "PASS" and LK.outcome(r)[0] in (None, LK.SUCCESS, LK.TO_HIS_EYE):
            pi = i
    if pi is None:
        return None
    v, r = rows[pi]
    fails = [(vv, rr) for vv, rr in rows[pi + 1:] if str(rr.get("verdict", "")).upper() != "PASS"
             or LK.outcome(rr)[0] == LK.MOD_FAILURE]
    where = "%s/%s" % (M.INGAME_DIR, "early_rows.jsonl" if r.get("_early") else "visit_%d/rows.jsonl" % v)
    nf = None
    if fails:
        fv, fr = fails[-1]
        nf = {"where": "%s/%s" % (M.INGAME_DIR, "early_rows.jsonl" if fr.get("_early") else "visit_%d/rows.jsonl" % fv),
              "at": fr.get("at"), "build": fr.get("mod_sha"), "verdict": fr.get("verdict"),
              "outcome": fr.get("outcome"), "class": fr.get("class")}
    return {"pass": r, "where": where, "visit": v, "newer_fail": nf}


def _offline_evidence(root, mod, tid, t, rec):
    """-> {where, build, at, command, newer_fail} for the newest PASS of an offline decider in this version: its stamp
    in the test table, else a blind cycle's rerun, else an older stamp in the test table's git history; or None."""
    rt = t.get("runs_today") if isinstance(t.get("runs_today"), dict) else {}
    if rt.get("ran") and rt.get("rc") == 0 and rt.get("result", "PASS") == "PASS":
        return {"where": "version/test_table.json tests.%s.runs_today" % tid, "build": rt.get("build"),
                "at": rt.get("at"), "newer_fail": None}
    nf = {"where": "version/test_table.json tests.%s.runs_today" % tid, "at": rt.get("at"), "build": rt.get("build"),
          "verdict": rt.get("result"), "rc": rt.get("rc")} if rt.get("ran") else None
    import maturation as M
    base = os.path.join(M.mod_dir(root, mod), M.BLIND_DIR)
    cycles = sorted((int(d.split("_")[1]) for d in (os.listdir(base) if os.path.isdir(base) else [])
                     if d.startswith("cycle_") and d.split("_")[1].isdigit()), reverse=True)
    for k in cycles:
        for name in ("reruns_after_fix.jsonl", "reruns.jsonl"):
            p = os.path.join(base, "cycle_%d" % k, "lane2", name)
            got = [x for x in (M._jsonl(p) or []) if isinstance(x, dict) and x.get("test") == tid]
            if got and got[-1].get("rc") == 0 and str(got[-1].get("result", "")).upper() == "PASS":
                return {"where": "%s/cycle_%d/lane2/%s" % (M.BLIND_DIR, k, name), "build": "blind cycle %d" % k,
                        "at": _git(root, "log", "-1", "--format=%cI", "--", p), "newer_fail": nf}
    opened = (rec or {}).get("seeded", {}).get("at") if isinstance((rec or {}).get("seeded"), dict) else None
    rel_tt = "design/concepts/%s/version/test_table.json" % mod
    shas = (_git(root, "log", "--format=%H", *(["--since=%s" % opened] if opened else []), "--", rel_tt) or "").split()
    for sha in shas[:400]:      # cut-ok: a list of commits, not text. danger: a table with thousands of commits reads for minutes; 400 is a month of stamps
        raw = _git(root, "show", "%s:%s" % (sha, rel_tt))
        try:
            old = ((json.loads(raw or "null") or {}).get("tests") or {}).get(tid) or {}
        except ValueError:
            continue
        ort = old.get("runs_today") if isinstance(old, dict) and isinstance(old.get("runs_today"), dict) else {}
        if ort.get("ran") and ort.get("rc") == 0 and ort.get("result", "PASS") == "PASS":
            return {"where": "version/test_table.json at %s, tests.%s.runs_today" % (sha[:12], tid),
                    "build": ort.get("build"), "at": ort.get("at"), "newer_fail": nf}
    return None


def _card_evidence(rec, card):
    """-> the card's earlier completion in this version {where, build, at}, or None."""
    import report_cards as RC
    c = RC.completion_of(rec, card)
    if not c or str(c.get("version")) != str((rec or {}).get("version")):
        return None
    return {"where": "version/stage_record.json cards.%s" % card if not c.get("legacy") else
            "version/stage_record.json moves (out of %s)" % card, "build": c.get("commit") or "a legacy move",
            "at": c.get("at"), "newer_fail": None}


# ---- the plan ---------------------------------------------------------------------------------------------------------

def _split(v):
    return [x.strip() for x in str(v or "").split(",") if x.strip()]


def all_owed(root, mod, rec, tt):
    """-> (in-game ids, offline ids, why[]): what the readers owe now. In-game: walk_owed's, and while the mod is in
    in-game acceptance its open visit's checks to run (ingame_to_run). Offline: the certificate's refused deciders."""
    import maturation as M
    import judge_certificate as JC
    why = []
    wo = M.walk_owed(root, mod, rec)
    ing = list(wo["owed"])
    why += wo["why"]
    if rec.get("stage") == "in_game":
        n = max(1, len(M.ingame_openings(rec)))
        try:
            run, _ = M.ingame_to_run(root, mod, n, tt)
            ing += [k for k in run if k not in ing]
        except Exception as e:      # noqa: BLE001
            why.append("visit %d's checks to run could not be read (%s: %s)" % (n, type(e).__name__, e))
    v = M.certificate(root, mod, "blind_challenge")
    why += list(v.get("did_not_run") or [])
    off = []
    for r in v.get("rows") or []:
        if r.get("status") == "REFUSED" and r.get("test") and r.get("clause") in ("ran_on_this_build", "green",
                                                                                  "red_seen") \
                and r["test"] not in off:
            off.append(r["test"])
    return ing, off, why


def plan(root, mod, checks=(), all_owed_=False, card=None, except_=(), kind=None):
    """-> {"assert": [entry], "refuse": [entry], "why": [cause]}; reads only. An entry: {check | card, kind, carried_from,
    newer_fail, identity, row?, before_visit?} or {check | card, why}. Raises Refused when the mod cannot be read."""
    import maturation as M
    import build_match as BM
    import judge_certificate as JC
    rec = M.load(root, mod)
    if rec is None:
        raise Refused("the stage record of %s cannot be read" % mod)
    tt, terr = M.read_json(root, mod, "version/test_table.json")
    if tt is None:
        raise Refused("version/test_table.json of %s cannot be read (%s)" % (mod, terr))
    out = {"assert": [], "refuse": [], "why": []}
    now = commit_now(root)
    if not now:
        raise Refused("git cannot name the commit of this clone: an assertion would stand on nothing")
    if card:
        if card not in CARDS:
            out["refuse"].append({"card": card, "why": "the %s card takes no assertion of its own: assert its checks "
                                  "(--checks or --all-owed); only %s's exit reader takes a card" % (card, ", ".join(CARDS))})
            return out
        ev = _card_evidence(rec, card)
        if not ev:
            out["refuse"].append({"card": card, "why": "no completion of the %s card in version %s: a pass would be "
                                  "recorded in version/stage_record.json cards.%s" % (card, rec.get("version"), card)})
            return out
        out["assert"].append({"card": card, "kind": CARD, "carried_from": {k: ev[k] for k in ("where", "build", "at")},
                              "newer_fail": None, "identity": {"commit": now, "tests": card_tests_hash(tt, card)}})
        return out
    ingame = dict(M.ingame_tests(tt))
    tests = tt.get("tests") or {}
    names = list(checks)
    if all_owed_:
        ing, off, why = all_owed(root, mod, rec, tt)
        ing, off = (ing if kind in (None, IN_GAME) else []), (off if kind in (None, OFFLINE) else [])
        out["why"] += why
        names += [x for x in ing + off if x not in names]
    names = [x for x in names if x not in set(except_)]
    runs = None
    before = None
    for c in names:
        if c in ingame:
            if runs is None:
                runs = BM.check_runs(root, mod)
                before = M.early_visit(root, mod)
            ev = _ingame_evidence(root, mod, c, runs.get(c))
            if not ev:
                out["refuse"].append({"check": c, "why": "no recorded PASS of %s in version %s: a pass would be "
                                      "recorded in %s/visit_<N>/rows.jsonl or %s" % (
                                          c, rec.get("version"), M.INGAME_DIR, M.EARLY_FILE)})
                continue
            p = ev["pass"]
            row = {k: v for k, v in p.items() if k not in REPAIR_KEYS}
            row.update(test=c, verdict="PASS", mod_sha=now, by="conductor_assert.py", item=RULING_ITEM,
                       outcome=p.get("outcome") if p.get("outcome") == "TO HIS EYE" else "SUCCESS")
            out["assert"].append({"check": c, "kind": IN_GAME, "identity": {"commit": now}, "row": row,
                                  "before_visit": before, "newer_fail": ev["newer_fail"],
                                  "carried_from": {"where": ev["where"], "build": p.get("mod_sha"), "at": p.get("at"),
                                                   "visit": ev["visit"], "game": p.get("game")}})
        elif isinstance(tests.get(c), dict):
            t = tests[c]
            ev = _offline_evidence(root, mod, c, t, rec)
            if not ev:
                out["refuse"].append({"check": c, "why": "no recorded PASS of %s in version %s: a pass would be "
                                      "recorded in version/test_table.json tests.%s.runs_today (maturation.py "
                                      "certificate %s --run) or a blind cycle's lane2/reruns.jsonl" % (
                                          c, rec.get("version"), c, mod)})
                continue
            out["assert"].append({"check": c, "kind": OFFLINE, "newer_fail": ev["newer_fail"],
                                  "identity": {"build": JC.test_build(root, t), "command": t.get("command")},
                                  "carried_from": {k: ev[k] for k in ("where", "build", "at")}})
        else:
            out["refuse"].append({"check": c, "why": "%s is no check of %s's test table" % (c, mod)})
    return out


# ---- who may assert ---------------------------------------------------------------------------------------------------

def authority(mod, env=None, order_fn=None):
    """-> who asserts ("conductor" | "owner"), or raises Refused. The Conductor window and the owner (principal.who); a
    launched run only when the Conductor's order travels with its launch (detached_helper.py launch --ordered-fix, read
    by control.gate_order from the run's admitted spec, as ./tweak and the fresh reader read it)."""
    import principal
    env = os.environ if env is None else env
    w = principal.who(env=env)
    if w:
        return w
    unit = (env.get("RM_ROLE_UNIT") or "").strip()
    order = None
    if unit:
        try:
            if order_fn is not None:
                order = order_fn(mod, env)
            else:
                import control
                order = control.gate_order(control.read(), [mod], env=env)
        except Exception as e:  # noqa: BLE001  could not look: no order is known, so none is assumed
            raise Refused("whether the Conductor ordered this run's assertion could not be read (%s: %s)" % (
                type(e).__name__, e))
    # a launch order (`auto`: a plain hand launch, detached_helper.launch_order) passes the run's own ./tweak and fresh
    # read only; an assertion needs the order given with --ordered-fix (line
    # RIMMANDRAKE_THE_CONDUCTOR_S_LAUNCH_ORDER_OF_5A1EF942F55E)
    if isinstance(order, dict) and order.get("by") in ("conductor", "owner") and not order.get("auto"):
        return order["by"]
    raise Refused("an assertion is the Conductor's act: run it from the Conductor window, or launch the run with the "
                  "order (detached_helper.py launch --ordered-fix \"<why>\" naming %s); %s carries none" % (
                      mod, unit or "this seat"))


# ---- writing ----------------------------------------------------------------------------------------------------------

def _ledger_note(root, mod, written, why, runner=subprocess.run):
    """One ledger event for the act: --per-ruling the ruling's item; its why starts `delegated:` (the daily digest).
    -> (ok, line)."""
    names = ", ".join(e.get("check") or e.get("card") for e in written)
    w = "delegated: conductor_assert.py pass %s: %d asserted (%s), not run again; the Conductor's why: %s" % (
        mod, len(written), names, why)
    cmd = [sys.executable, os.path.join(root, "src", "RimMandrake", "rimflow", "cli.py"), "note", RULING_ITEM,
           "--seat", "BENCH", "--per-ruling", RULING_ITEM, "--why", w,
           "--text", "%s: the Conductor asserted %d passed check(s) pass again (%s)" % (mod, len(written), names)]
    try:
        p = runner(cmd, cwd=root, capture_output=True, text=True, timeout=GIT_S)
    except (OSError, subprocess.SubprocessError) as e:
        return False, "the ledger event could not be written (%s): run `%s`" % (e, " ".join(cmd[1:3]))
    return p.returncode == 0, (p.stdout + p.stderr).strip().splitlines()[-1:] or [""]


def write(root, mod, pl, why, by, now=None):
    """Appends one row per asserted entry under the mod record's lock. -> the rows written."""
    import maturation as M
    at = now or M.iso(M.now_ts())
    rec = M.load(root, mod) or {}
    rows = []
    for e in pl["assert"]:
        r = {"mod": mod, "version": rec.get("version"), "check": e.get("check"), "card": e.get("card"),
             "kind": e["kind"], "identity": e["identity"], "carried_from": e["carried_from"],
             "newer_fail": e.get("newer_fail"), "by": BY, "ordered_by": by, "ruling": "%s (%s)" % (RULING, RULING_ITEM),
             "why": why, "at": at}
        if e["kind"] == IN_GAME:
            r.update(row=e["row"], before_visit=e["before_visit"])
        rows.append(r)
    lock = M._mod_lock(root, mod)
    try:
        p = record_path(root, mod)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    finally:
        lock.close()
    return rows


def assert_pass(root, mod, checks=(), all_owed_=False, card=None, except_=(), why="", dry_run=False, env=None,
                order_fn=None, ledger=_ledger_note, out=print, kind=None):
    """The command's body. -> exit code (0 all asserted, 1 some refused, 2 refused whole)."""
    if not str(why or "").strip():
        out("REFUSED: --why is the Conductor's reason, and the record stands on it")
        return 2
    try:
        by = None if dry_run else authority(mod, env, order_fn)
        pl = plan(root, mod, checks, all_owed_, card, except_, kind)
    except Refused as e:
        out("REFUSED: %s. Nothing written." % e)
        return 2
    head = "DRY RUN, nothing written: " if dry_run else ""
    for e in pl["assert"]:
        cf = e["carried_from"]
        out("%sASSERT %s %s: passed on %s at %s, recorded in %s%s" % (
            head, e["kind"], e.get("check") or e.get("card"), cf.get("build"), pac(cf.get("at")), cf.get("where"),
            "; OVERRULES a newer %s in %s at %s on %s" % (e["newer_fail"].get("verdict") or "FAIL",
                                                         e["newer_fail"].get("where"), pac(e["newer_fail"].get("at")),
                                                         e["newer_fail"].get("build"))
            if e.get("newer_fail") else ""))
    for e in pl["refuse"]:
        out("%sREFUSED %s: %s" % (head, e.get("check") or e.get("card"), e["why"]))
    for w in pl["why"]:
        out("NOTE: %s" % w)
    if not pl["assert"] and not pl["refuse"]:
        out("%snothing to assert: no check named, and the readers owe none" % head)
    if dry_run or not pl["assert"]:
        return 1 if pl["refuse"] else 0
    rows = write(root, mod, pl, why.strip(), by)
    out("WROTE %d row(s) to design/concepts/%s/%s" % (len(rows), mod, RECORD))
    if ledger is not None:
        ok, line = ledger(root, mod, rows, why.strip())
        out("LEDGER %s: %s" % ("written" if ok else "NOT WRITTEN", line if isinstance(line, str) else " ".join(line)))
    out("LAND: ./publish -m \"%s: the Conductor asserts %d passed check(s)\" design/concepts/%s/%s "
        "infrastructure/state/ledger/events/OWNER.jsonl" % (mod, len(rows), mod, RECORD))
    return 1 if pl["refuse"] else 0


def show(root, mod, out=print):
    s = standing_all(root, mod)
    if s["why"]:
        out("COULD NOT LOOK: %s" % s["why"])
        return 2
    sup = s.get("superseded") or []
    out("%s: %d assertion(s) stand, %d lapsed%s" % (mod, len(s["standing"]), len(s["lapsed"]),
                                                    ", %d decided by a run's own row" % len(sup) if sup else ""))
    for r in s["standing"]:
        out("  STANDS %s %s: %s" % (r.get("kind"), r.get("check") or r.get("card"), words(r)))
    for r in s["lapsed"]:
        out("  LAPSED %s %s: a change since %s; the ordinary rules decide it again" % (
            r.get("kind"), r.get("check") or r.get("card"), pac(r.get("at"))))
    for r in sup:
        d = r.get("decided_by") or {}
        out("  RUN DECIDES %s %s: a run's own row decides it (%s in visit %s, %s); the assertion of %s is not read" % (
            r.get("kind"), r.get("check"), d.get("verdict") or "no verdict", d.get("visit") if d.get("visit") is not None
            else "?", pac(d.get("at")) if d.get("at") else "time not recorded", pac(r.get("at"))))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=REPO)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pass", help="assert that checks which passed pass again")
    p.add_argument("mod")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--checks", help="check ids, comma-separated")
    g.add_argument("--all-owed", action="store_true", help="every check the readers owe now")
    g.add_argument("--card", help="a card whose exit is asserted (blind_challenge)")
    p.add_argument("--why", required=True, help="the Conductor's reason")
    p.add_argument("--except", dest="except_", default="", help="check ids to leave out, comma-separated")
    p.add_argument("--kind", choices=(IN_GAME, OFFLINE), help="with --all-owed: only the in-game or the offline ones")
    p.add_argument("--dry-run", action="store_true", help="print what would be asserted and refused; write nothing")
    s = sub.add_parser("show", help="the assertions that stand now, and those that lapsed")
    s.add_argument("mod")
    a = ap.parse_args(argv)
    if a.cmd == "show":
        return show(a.root, a.mod)
    return assert_pass(a.root, a.mod, _split(a.checks), a.all_owed, a.card, _split(a.except_), a.why, a.dry_run,
                       kind=a.kind)


if __name__ == "__main__":
    sys.exit(main())
