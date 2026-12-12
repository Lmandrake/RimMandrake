#!/usr/bin/env python3
"""prove_jelly_policy_live.py -- live proof of RIMMANDRAKE_PRUNE_JELLY_FROM_OLD_DRUG_POLICIES.

    python.exe src/RimMandrake/TerminalBiomes/prove_jelly_policy_live.py --load  # running game: loads the site itself
    python.exe src/RimMandrake/TerminalBiomes/prove_jelly_policy_live.py         # running game, site just loaded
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
  9 checked     at least one colonist took a job in the window from a think node past both drug-policy nodes, so the
                vanilla code that logs that error really ran (the site holds 3 colonists; a map with none proves nothing)

First live run: Steve1, 2026-12-11, tier pyrelands: 4 prune lines (one per saved policy), 3 colonists checked, PASS.

Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no game, bridge down, wrong site, log capped, no colonist checked).

## anti-guessing notes (Test Pilot sitting, 2026-12-11, Steve1, tier pyrelands)
RULED OUT: the prefix fails live -- 4 "[RM TerminalBiomes] pruned inedible hydrocarbon item RM_RimeNoduleEuphoric" lines
  at the load (one for each saved policy), 0 error lines after 2,500 ticks with 3 colonists.
RULED OUT: the save has no stale entry, so the prune line could never show -- the save's drugPolicyDatabase holds 4
  policies, each with one <drug>RM_RimeNoduleEuphoric</drug> entry.
RULED OUT: the deployed DLL is an older build -- clause 1 compares the hashes on every run.
RULED OUT: the site has no colonist, so "0 error lines" is empty -- it holds 3; each took a JobGiver_IdleJoy job 3 ticks
  after the load. Clause 9 goes UNMEASURED if a later site loses them. (jawa/vitals armed while the map initializes
  reads "pawns 0, populated false": that is its first sample, not the map.)
TRUE CAUSE of "the live proof never ran" (HARNESS, both guarded by --selftest): --load called jawa/load_save, a tool
  that no bridge build ever had; and LOAD_LINE matched only the bare 1.6 line, so no load was ever found in a 1.7 log.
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
# RimWorld 1.7 starts each log line with a timestamp, the level and the tag ("2026-12-11 18:58:47.965  INFO [Verse] ");
# 1.6 wrote the bare text. A pattern for the bare text alone never finds a load in a 1.7 log.
LOAD_LINE = re.compile(
    r"^(?:\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\S*[ \t]+[A-Z]+[ \t]+\[[^\]\r\n]*\][ \t]+)?"
    r"Loading game from file (.+) with mods:[ \t\r]*$", re.MULTILINE)
PROCESS_ANCHOR = "Bridge token:"
ERROR_TEXT = "RM_RimeNoduleEuphoric is not ingestible."
POSTLOAD_ERROR = "Could not do PostLoadInit on RimWorld.DrugPolicy"
PRUNE_MARKERS = (
    "[RM TerminalBiomes] pruned inedible hydrocarbon item RM_RimeNoduleEuphoric",
    "[RimMandrake Patches] cut drug in policy: RM_RimeNoduleEuphoric",
)
CAP_LINE = "Reached max messages limit"
MIN_TICKS = 2500
# The tool is in skills/rimbridge/references/tool_census.txt. readiness "playable": the prover ticks at once, and at
# "mapData" (scene.py's level) the game is still MapInitializing: rimworld/step_game_ticks then returns with the clock
# unmoved and Log.Warning does not land (Steve1, 2026-12-11: "the clock moved 0 ticks").
LOAD_TOOL = "rimworld/load_game_ready"
LOAD_ARGS = {"timeoutMs": 280000, "readiness": "playable", "pauseIfNeeded": True}
# Think nodes that sit AFTER JobGiver_TakeDrugsForDrugPolicy and JobGiver_MoveDrugsToInventory in a colonist's tree (Core
# SubTrees_Misc.xml MainColonistBehaviorCore, then Humanlike.xml's idle nodes; the selftest reads the installed defs). A
# colonist that holds a job from one of them walked both drug-policy nodes in that think cycle, and each of the two
# calls Pawn_DrugPolicyTracker.AllowedToTake* (the three places that log ERROR_TEXT) for every entry of the pawn's policy.
PAST_DRUG_NODES = frozenset((
    "JobGiver_Work", "JobGiver_Reload", "JobGiver_Meditate", "JobGiver_GetJoy", "JobGiver_GetJoyInBed",
    "JobGiver_IdleJoy", "JobGiver_WanderColony",
))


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


def judge(repo_dll, game_dll, running, ticks_moved, alive, log_text, watched, checks):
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
        if checks is None:
            unk.append("checked: the colonists' jobs are unreadable, so nobody knows whether a drug-policy check ran")
        elif checks < 1:
            unk.append("checked: no colonist took a job past the drug-policy think nodes in the window, so 0 '%s' "
                       "lines prove nothing" % ERROR_TEXT)
        else:
            out.append("ok checked: %d colonist(s) walked both drug-policy think nodes in the window" % checks)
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


def colonist_checks(census, since_tick):
    """jawa/pawn_census' reply -> how many player colonists hold a job that started at or after since_tick from a think
    node past both drug-policy nodes. None when the reply is not a whole census (never a guessed 0)."""
    if not isinstance(census, dict) or census.get("success") is not True or census.get("truncated") or \
            not isinstance(census.get("pawns"), list) or not isinstance(since_tick, int):
        return None
    n = 0
    for p in census["pawns"]:
        job = p.get("job") if isinstance(p, dict) else None
        if not (isinstance(job, dict) and p.get("isColonist") and p.get("spawned") and not p.get("dead")
                and not p.get("downed")):
            continue
        if job.get("giver") in PAST_DRUG_NODES and isinstance(job.get("startTick"), int) and job["startTick"] >= since_tick:
            n += 1
    return n


def measure(B, player_log, load_site=False):
    """Drive the game through bridge B and read its log. -> judge()'s inputs except the two DLL hashes."""
    import validation_core as V
    from live_def_check import running_ids
    if load_site:
        loaded = B.call(LOAD_TOOL, saveName=SITE_NAME, **LOAD_ARGS) or {}
        if loaded.get("success") is not True:
            raise RuntimeError("%s did not load %s: %s" % (LOAD_TOOL, SITE_NAME, str(
                loaded.get("message") or loaded.get("error") or loaded)[:300]))
    running = running_ids(B.call("jawa/running_mods", details=False, assembly=""))
    running = {x.lower() for x in running} if running is not None else None
    start = os.path.getsize(player_log)
    V.log_revive(B)
    before = V.ticks_game(B)
    B.ticks(MIN_TICKS)
    after = V.ticks_game(B)
    moved = after - before if isinstance(before, int) and isinstance(after, int) else None
    alive = bool(V.log_alive(B, "jelly_policy_after").get("alive"))
    checks = colonist_checks(B.call("jawa/pawn_census", _answer=True), before)
    with open(player_log, encoding="utf-8", errors="replace") as f:
        text = f.read()
    with open(player_log, "rb") as f:
        f.seek(start)
        watched = f.read().decode("utf-8", "replace")
    return dict(running=running, ticks_moved=moved, alive=alive, log_text=text, watched=watched, checks=checks)


def live(load_site=False):
    import validation_core as V
    from game_paths import LOCAL_MODS, PLAYER_LOG
    game_dll_path = _deployed_dll(LOCAL_MODS)
    game_dll = sha(game_dll_path) if game_dll_path else None
    return judge(sha(REPO_DLL), game_dll, **measure(V.Bridge(), PLAYER_LOG, load_site=load_site))


# The site's load line as Steve1's RimWorld 1.7 wrote it on 2026-12-11 (Logs.a/Player.log): a timestamp, the level and
# the tag stand before the text. A test log without that prefix is a copy that the game never wrote.
REAL_LOAD_LINE = "2026-12-11 18:58:47.965  INFO [Verse] " + SITE_LINE + " with mods:"
REAL_ANCHOR = "2026-12-11 18:57:15.169  INFO [Verse] [RimBridge] Bridge token: 0000"
CENSUS = os.path.join(REPO, "skills", "rimbridge", "references", "tool_census.txt")


class _FakeBridge:
    """A bridge that knows only the tools of the committed live census, and writes the log as the game does."""

    def __init__(self, log_path, colonist_giver="JobGiver_IdleJoy", load_ok=True):
        with open(CENSUS, encoding="utf-8") as f:
            self.tools = {x.strip() for x in f if x.strip() and not x.startswith("#")}
        self.log_path, self.giver, self.load_ok = log_path, colonist_giver, load_ok
        self.tick, self.sentinel, self.calls = 377500, None, []
        self.playable = True   # a load that answers before the map plays leaves the clock and the log dead (Steve1, live)

    def _log(self, text):
        with open(self.log_path, "a", encoding="utf-8", newline="") as f:
            f.write(text + "\r\n")

    def call(self, tool, _answer=False, **kw):
        if tool not in self.tools:
            raise RuntimeError("tools/call failed: Tool '%s' not found" % tool)
        self.calls.append(tool)
        if tool == "rimworld/load_game_ready":
            self.playable = kw.get("readiness") in ("playable", "visual")
            if self.load_ok:
                self._log(REAL_LOAD_LINE)
                self._log("2026-12-11 18:58:52.732  INFO [Verse] %s from saved drug policy 'No drugs'." % PRUNE_MARKERS[0])
            return {"success": self.load_ok, "message": "fake"}
        if tool == "jawa/running_mods":
            return {"packageIds": ["ludeon.rimworld", "mandrake.rm.biomes"]}
        if tool == "jawa/static_call":
            if kw.get("method") == "Warning" and self.playable:
                self.sentinel = kw.get("args")
                self._log("2026-12-11 19:00:00.000  WARN [Verse] %s" % self.sentinel)
            return {"success": True}
        if tool == "rimbridge/list_logs":
            return {"logs": [{"Message": self.sentinel}]}
        if tool == "jawa/time_clock":
            return {"ticksGame": self.tick}
        if tool == "jawa/pawn_census":
            job = {"def": "Meditate", "startTick": 377503, "giver": self.giver} if self.giver and self.tick > 377503 else None
            return {"success": True, "truncated": 0, "pawns": [
                {"id": "Human1", "isColonist": True, "spawned": True, "dead": False, "downed": False, "job": job},
                {"id": "RM_Ullai2", "isColonist": False, "spawned": True, "dead": False, "downed": False,
                 "job": {"def": "GotoWander", "startTick": 377501, "giver": "JobGiver_WanderHerd"}}]}
        return {"success": True}

    def ticks(self, n):
        if self.playable:
            self.tick += n


def _measure_case(name, want, load_site=True, **fake_kw):
    """Run measure() against the fake bridge and judge it. -> True when the verdict is the wanted one."""
    import tempfile
    d = tempfile.mkdtemp(prefix="jelly_prover_")
    log = os.path.join(d, "Player.log")
    with open(log, "w", encoding="utf-8", newline="") as f:
        f.write("init\r\n" + REAL_ANCHOR + "\r\n")
    fake = _FakeBridge(log, **fake_kw)
    try:
        got, lines = judge("a" * 64, "a" * 64, **measure(fake, log, load_site=load_site))
        detail = "; ".join(x for x in lines if not x.startswith("ok "))
    except Exception as e:  # a prover that names a tool the game does not have ends here
        got, detail = "raised", "%s: %s" % (type(e).__name__, e)
    ok = got == want
    print("%s %-38s want %s got %s%s" % ("ok  " if ok else "BAD ", name, want, got, "" if ok else "  (%s)" % detail))
    return ok


def _think_tree_order():
    """Read the installed Core think trees: do the listed nodes sit after both drug-policy nodes? -> None when unreadable."""
    try:
        from game_paths import GAME_DIR
        d = os.path.join(GAME_DIR, "Data", "Core", "Defs", "ThinkTreeDefs")
        with open(os.path.join(d, "SubTrees_Misc.xml"), encoding="utf-8") as f:
            sub = f.read()
        with open(os.path.join(d, "Humanlike.xml"), encoding="utf-8") as f:
            hum = f.read()
    except (OSError, ImportError):
        return None
    core = sub[sub.index("<defName>MainColonistBehaviorCore</defName>"):]
    core = core[:core.index("</ThinkTreeDef>")]
    last_drug = max(core.find('"JobGiver_TakeDrugsForDrugPolicy"'), core.find('"JobGiver_MoveDrugsToInventory"'))
    if min(core.find('"JobGiver_TakeDrugsForDrugPolicy"'), core.find('"JobGiver_MoveDrugsToInventory"')) < 0:
        return False
    after_core = hum[hum.index("<treeDef>MainColonistBehaviorCore</treeDef>"):]
    for g in PAST_DRUG_NODES:
        in_core = core.find('"%s"' % g)
        if not (in_core > last_drug or (in_core < 0 and '"%s"' % g in after_core)):
            return False
    return True


def selftest():
    """Every clause broken one at a time must go red (FAIL or UNMEASURED, never PASS); the sound case must PASS."""
    ids = {"mandrake.rm.biomes", "ludeon.rimworld"}
    good = "init\n%s abc\n%s with mods:\n%s from saved drug policy 'Social drugs'.\nmarker\n" % (
        PROCESS_ANCHOR, SITE_LINE, PRUNE_MARKERS[0]
    )
    real = "init\r\n%s\r\n%s\r\n2026-12-11 18:58:52.733  INFO [Verse] %s from saved drug policy 'Social drugs'.\r\nmarker\r\n" % (
        REAL_ANCHOR, REAL_LOAD_LINE, PRUNE_MARKERS[0]
    )
    good_cdg = good.replace(PRUNE_MARKERS[0], PRUNE_MARKERS[1])
    base = dict(repo_dll="a" * 64, game_dll="a" * 64, running=set(ids), ticks_moved=MIN_TICKS, alive=True,
                log_text=good, watched="marker\n", checks=3)
    earlier = "%s with mods:\n%s\n%s\n%s old\n" % (SITE_LINE, POSTLOAD_ERROR, ERROR_TEXT, PROCESS_ANCHOR)
    cases = [
        ("sound (TerminalBiomes prune)", {}, PASS),
        ("sound (the game's own 1.7 log lines)", {"log_text": real}, PASS),
        ("sound (CutDrugPolicyGuard prune)", {"log_text": good_cdg}, PASS),
        ("sound (standalone TerminalBiomes)", {"running": {"mandrake.rm.terminalbiomes", "ludeon.rimworld"}}, PASS),
        ("errors only in an earlier process", {"log_text": earlier + good}, PASS),
        ("the ingestible error still fires", {"log_text": good + ERROR_TEXT + "\n"}, FAIL),
        ("the error fires in a 1.7 log", {"log_text": real + "2026-12-11 19:00:01.000 ERROR [Verse] " + ERROR_TEXT + "\r\n"}, FAIL),
        ("the PostLoadInit NRE still fires", {"log_text": good + POSTLOAD_ERROR + "\n"}, FAIL),
        ("not deployed", {"game_dll": None}, FAIL),
        ("stale deploy", {"game_dll": "b" * 64}, FAIL),
        ("TerminalBiomes not loaded", {"running": {"ludeon.rimworld"}}, FAIL),
        ("running list unread", {"running": None}, UNMEASURED),
        ("another save was loaded", {"log_text": good.replace(SITE_NAME, "other")}, UNMEASURED),
        ("another save in a 1.7 log", {"log_text": real.replace(SITE_NAME, "other")}, UNMEASURED),
        ("later load replaced the target", {"log_text": good + "Loading game from file other with mods:\n"}, UNMEASURED),
        ("later 1.7 load replaced the target", {"log_text": real + REAL_LOAD_LINE.replace(SITE_NAME, "other") + "\r\n"},
         UNMEASURED),
        ("site loaded by an earlier process", {"log_text": "%s\n%s new\n" % (SITE_LINE, PROCESS_ANCHOR)}, UNMEASURED),
        ("clock did not move", {"ticks_moved": 0}, UNMEASURED),
        ("clock unread", {"ticks_moved": None}, UNMEASURED),
        ("log dead after the advance", {"alive": False}, UNMEASURED),
        ("log capped in the window", {"watched": CAP_LINE + "\n"}, UNMEASURED),
        ("no prune log line", {"log_text": good.replace(PRUNE_MARKERS[0], "nothing")}, UNMEASURED),
        ("no colonist ran a drug-policy check", {"checks": 0}, UNMEASURED),
        ("colonists unread", {"checks": None}, UNMEASURED),
    ]
    bad = 0
    for name, kw, want in cases:
        try:
            code, _ = judge(**dict(base, **kw))
        except TypeError as e:
            code = "raised %s" % e
        ok = code == want
        bad += not ok
        print("%s %-38s want %s got %s" % ("ok  " if ok else "BAD ", name, want, code))
    # measure() end to end, on a bridge that has only the tools of the live census and a log in the game's own format
    bad += not _measure_case("measure --load, a colonist idles", PASS)
    bad += not _measure_case("measure --load, the save does not load", "raised", load_ok=False)
    bad += not _measure_case("measure, no load in this process", UNMEASURED, load_site=False)
    bad += not _measure_case("measure --load, colonist has no job", UNMEASURED, colonist_giver=None)
    bad += not _measure_case("measure --load, job before drug nodes", UNMEASURED, colonist_giver="JobGiver_GetFood")
    order = _think_tree_order()
    if order is None:
        print("skip think-tree order: the installed Core defs are not readable here (UNMEASURED)")
    else:
        bad += not order
        print("%s think-tree order: every PAST_DRUG_NODES giver sits after both drug-policy nodes in Core" % (
            "ok  " if order else "BAD "))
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
