#!/usr/bin/env python3
"""prove_jelly_policy_live.py -- live proof of RIMMANDRAKE_PRUNE_JELLY_FROM_OLD_DRUG_POLICIES.

    python3 src/RimMandrake/TerminalBiomes/prove_jelly_policy_live.py            # running game, site loaded
    python3 src/RimMandrake/TerminalBiomes/prove_jelly_policy_live.py --selftest # offline: every mutant goes red

The site is NS_Pyrelands_site_1_417df172fdb5_visit5 (built 2026-11-22, before 379b8cb7707 made RM_RimeNoduleEuphoric
inedible; its four saved DrugPolicy objects each list RM_RimeNoduleEuphoric). Acceptance holds when ALL read true:
  1 deployed    the game's deployed RimMandrake.TerminalBiomes.dll is byte-identical to the repo's
  2 list        the running load holds mandrake.rm.biomes or mandrake.rm.terminalbiomes
  3 site        this process's Player.log has "Loading game from file NS_Pyrelands_site_1_417df172fdb5_visit5"
  4 repaired    the log since that load names RM_RimeNoduleEuphoric in a prune log line (TerminalBiomes or
                CutDrugPolicyGuard): the save really listed it and the prefix removed it before InitializeIfNeeded
  5 postload    0 "Could not do PostLoadInit on RimWorld.DrugPolicy" error lines since the load
  6 ran         the game clock moved at least MIN_TICKS (2500), so pawns ran drug-policy checks
  7 logging     Verse.Log still writes after the advance (log_alive) and no cap line fell in the watched window
  8 silent      0 "RM_RimeNoduleEuphoric is not ingestible." error lines since the load

Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no game, bridge down, wrong site, log capped).
"""
import argparse
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
sys.path.insert(0, UTILS)

PASS, FAIL, UNMEASURED = 0, 1, 2
TB_PIDS = frozenset(("mandrake.rm.biomes", "mandrake.rm.terminalbiomes"))
DLL_REL = os.path.join("Assemblies", "RimMandrake.TerminalBiomes.dll")
REPO_DLL = os.path.join(HERE, DLL_REL)
SITE_NAME = "NS_Pyrelands_site_1_417df172fdb5_visit5"
SITE_LINE = "Loading game from file " + SITE_NAME
LOAD_LINE = re.compile(r"^Loading game from file (.+) with mods:[ \t\r]*$", re.MULTILINE)
PROCESS_ANCHOR = "Bridge token:"
ERROR_TEXT = "RM_RimeNoduleEuphoric is not ingestible."
POSTLOAD_ERROR = "Could not do PostLoadInit on RimWorld.DrugPolicy"
PRUNE_MARKERS = (
    "[RM TerminalBiomes] pruned inedible hydrocarbon item RM_RimeNoduleEuphoric",
    "[RimMandrake Patches] cut drug in policy: RM_RimeNoduleEuphoric",
)
CAP_LINE = "Reached max messages limit"
MIN_TICKS = 2500


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def since_load(log_text):
    """Return the log from the latest load if it was the target save in this process."""
    start = log_text.rfind(PROCESS_ANCHOR)
    if start < 0:
        return None
    latest = None
    for match in LOAD_LINE.finditer(log_text, start):
        latest = match
    if latest is None or latest.group(1) != SITE_NAME:
        return None
    return log_text[latest.start():]


def judge(repo_dll, game_dll, running, ticks_moved, alive, log_text, watched):
    """Pure. -> (code, lines)."""
    out, fails, unk = [], [], []
    if game_dll is None:
        fails.append("deployed: no %s in deployed RimMandrake.Biomes or TerminalBiomes" % DLL_REL)
    elif game_dll != repo_dll:
        fails.append("deployed: game DLL %s... is not the repo DLL %s..." % (game_dll[:12], repo_dll[:12]))
    else:
        out.append("ok deployed: game DLL == repo DLL %s..." % repo_dll[:12])
    if running is None:
        unk.append("list: running mods unreadable")
    elif not (running & TB_PIDS):
        fails.append("list: neither mandrake.rm.biomes nor mandrake.rm.terminalbiomes is in the running load")
    else:
        out.append("ok list: TerminalBiomes active in running load (%d mods)" % len(running))
    body = since_load(log_text)
    if body is None:
        unk.append("site: the latest save load in this process is not %s" % SITE_NAME)
    else:
        out.append("ok site: loaded %s" % SITE_NAME)
        if ticks_moved is None:
            unk.append("ran: game tick unreadable")
        elif ticks_moved < MIN_TICKS:
            unk.append("ran: the clock moved %d ticks, under the bar %d" % (ticks_moved, MIN_TICKS))
        else:
            out.append("ok ran: %d ticks (bar %d)" % (ticks_moved, MIN_TICKS))
        if not alive:
            unk.append("logging: the marker written after the advance never reached the log")
        elif CAP_LINE in watched:
            unk.append("logging: Verse.Log hit its cap inside the watched window")
        else:
            out.append("ok logging: live after the advance, no cap line in the window")
        postload_errs = body.count(POSTLOAD_ERROR)
        if postload_errs:
            fails.append("postload: %d '%s' lines since the load" % (postload_errs, POSTLOAD_ERROR))
        else:
            out.append("ok postload: 0 '%s' lines since the load" % POSTLOAD_ERROR)
        errors = body.count(ERROR_TEXT)
        if errors:
            fails.append("silent: %d '%s' lines since the load" % (errors, ERROR_TEXT))
        else:
            out.append("ok silent: 0 '%s' lines since the load" % ERROR_TEXT)
        if not any(m in body for m in PRUNE_MARKERS):
            unk.append("repaired: no prune log line names RM_RimeNoduleEuphoric since the load")
        else:
            out.append("ok repaired: prefix pruned RM_RimeNoduleEuphoric from saved policies")
    code = FAIL if fails else UNMEASURED if unk else PASS
    lines = out + ["FAIL " + x for x in fails] + ["UNMEASURED: " + x for x in unk]
    return code, lines + [{PASS: "VERDICT PASS", FAIL: "VERDICT FAIL", UNMEASURED: "VERDICT UNMEASURED"}[code]]


def _deployed_dll(local_mods):
    for rel in (
        os.path.join("RimMandrake.Biomes", "Biomes", "TerminalBiomes", DLL_REL),
        os.path.join("TerminalBiomes", DLL_REL),
    ):
        cand = os.path.join(local_mods, rel)
        if os.path.isfile(cand):
            return cand
    return None


def live(load_site=False):
    import validation_core as V
    from game_paths import LOCAL_MODS, PLAYER_LOG
    from live_def_check import running_ids
    game_dll_path = _deployed_dll(LOCAL_MODS)
    game_dll = sha(game_dll_path) if game_dll_path else None
    B = V.Bridge()
    if load_site:
        B.call("jawa/load_save", saveName=SITE_NAME)
    running = running_ids(B.call("jawa/running_mods", details=False, assembly=""))
    running = {x.lower() for x in running} if running is not None else None
    start = os.path.getsize(PLAYER_LOG)
    V.log_revive(B)
    before = V.ticks_game(B)
    B.ticks(MIN_TICKS)
    after = V.ticks_game(B)
    moved = after - before if isinstance(before, int) and isinstance(after, int) else None
    alive = bool(V.log_alive(B, "jelly_policy_after").get("alive"))
    with open(PLAYER_LOG, encoding="utf-8", errors="replace") as f:
        text = f.read()
    with open(PLAYER_LOG, "rb") as f:
        f.seek(start)
        watched = f.read().decode("utf-8", "replace")
    return judge(sha(REPO_DLL), game_dll, running, moved, alive, text, watched)


def selftest():
    """Every clause broken one at a time must go red (FAIL or UNMEASURED, never PASS); the sound case must PASS."""
    ids = {"mandrake.rm.biomes", "ludeon.rimworld"}
    good = "init\n%s abc\n%s with mods:\n%s from saved drug policy 'Social drugs'.\nmarker\n" % (
        PROCESS_ANCHOR, SITE_LINE, PRUNE_MARKERS[0]
    )
    good_cdg = good.replace(PRUNE_MARKERS[0], PRUNE_MARKERS[1])
    base = dict(repo_dll="a" * 64, game_dll="a" * 64, running=set(ids), ticks_moved=MIN_TICKS, alive=True,
                log_text=good, watched="marker\n")
    earlier = "%s with mods:\n%s\n%s\n%s old\n" % (SITE_LINE, POSTLOAD_ERROR, ERROR_TEXT, PROCESS_ANCHOR)
    cases = [
        ("sound (TerminalBiomes prune)", {}, PASS),
        ("sound (CutDrugPolicyGuard prune)", {"log_text": good_cdg}, PASS),
        ("sound (standalone TerminalBiomes)", {"running": {"mandrake.rm.terminalbiomes", "ludeon.rimworld"}}, PASS),
        ("errors only in an earlier process", {"log_text": earlier + good}, PASS),
        ("the ingestible error still fires", {"log_text": good + ERROR_TEXT + "\n"}, FAIL),
        ("the PostLoadInit NRE still fires", {"log_text": good + POSTLOAD_ERROR + "\n"}, FAIL),
        ("not deployed", {"game_dll": None}, FAIL),
        ("stale deploy", {"game_dll": "b" * 64}, FAIL),
        ("TerminalBiomes not loaded", {"running": {"ludeon.rimworld"}}, FAIL),
        ("running list unread", {"running": None}, UNMEASURED),
        ("another save was loaded", {"log_text": good.replace(SITE_NAME, "other")}, UNMEASURED),
        ("later load replaced the target", {"log_text": good + "Loading game from file other with mods:\n"}, UNMEASURED),
        ("site loaded by an earlier process", {"log_text": "%s\n%s new\n" % (SITE_LINE, PROCESS_ANCHOR)}, UNMEASURED),
        ("clock did not move", {"ticks_moved": 0}, UNMEASURED),
        ("clock unread", {"ticks_moved": None}, UNMEASURED),
        ("log dead after the advance", {"alive": False}, UNMEASURED),
        ("log capped in the window", {"watched": CAP_LINE + "\n"}, UNMEASURED),
        ("no prune log line", {"log_text": good.replace(PRUNE_MARKERS[0], "nothing")}, UNMEASURED),
    ]
    bad = 0
    for name, kw, want in cases:
        code, _ = judge(**dict(base, **kw))
        ok = code == want
        bad += not ok
        print("%s %-38s want %s got %s" % ("ok  " if ok else "BAD ", name, want, code))
    print("SELFTEST %s" % ("PASS" if not bad else "FAIL (%d)" % bad))
    return 0 if not bad else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true", help="offline mutant table; no game")
    ap.add_argument("--load", action="store_true", help="load %s before advancing" % SITE_NAME)
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    code, lines = live(load_site=a.load)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print("UNMEASURED: %s: %s" % (type(e).__name__, e))
        sys.exit(UNMEASURED)
