"""selftest_gm_cathedral_fall.py -- the Cathedral completion chain in gm_blackboard_shadow.py, offline.

Every fall letter and mourning line passes cathedral_arc_lint.py at stage -1 (pre-reveal rules: the fall can come
before the reveal), with a planted control proving the gate can fail. The chain is driven through
ShadowBlackboard.advance_fall_chain with no bridge: no full discovery without a prior go-dark flip, no fire below
the threshold, one witnessed stage per poll, completion exactly once, the Hutt extraction priced, floored and
refusable, faction-13 never turned on the player, and --disable-cathedral-fall keeping the chain off.
The whole poll() then runs on a scripted world (FixtureBridge) at the SHIPPED thresholds, the pressure built only by
sales and Imperial Heat: the chain must be reachable in play, not only by setting the pressure by hand.
CATHEDRAL_EXPOSURE_COMPLETION_1."""
# selftest temp containment (wave 7, DIRTY_CODE_REVIEW_STANDING_LOOP_1): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit — this
# test used to leave its temp dirs behind in the seat TMPDIR on every run.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_gm_cathedral_fall_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import copy
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []
RAN = []


def check(name, cond, detail=""):
    RAN.append(name)
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _poll(board, goodwill=0.0):
    record, fire = {}, []
    board.advance_fall_chain(record, fire, goodwill)
    return record, fire


def _play(G, log, kyber_sales, polls, eel_sales=None, **kw):
    """poll() on a clan parked on Cathedral ground; {poll: crystals sold}. Returns (board, records)."""
    stock, eels = sum(kyber_sales.values()), sum((eel_sales or {}).values())
    fx = {"state": {"mapBiome": "RM_RustCathedral", "tile": 678, "settlement": "plates", "trader_present": True,
                    "kyber": {"Force_KyberCrystal": stock, "RUT_Mindstone": 0},
                    "anomaly": {"RM_CoolantEelCatch": eels},
                    "factions": {G.CATHEDRAL_FACTION: {"goodwill": 0, "hostile": False},
                                 G.HUTT_CARTEL_FACTION: {"goodwill": 0, "hostile": False}}},
          "changes": {}, "player": {"mission_responses": ["complete"], "survey_responses": ["silent"]}}
    for n, sold in kyber_sales.items():
        stock -= sold
        fx["changes"].setdefault(str(n), {})["kyber"] = {"Force_KyberCrystal": stock}
    for n, sold in (eel_sales or {}).items():
        eels -= sold
        fx["changes"].setdefault(str(n), {})["anomaly"] = {"RM_CoolantEelCatch": eels}
    board, bridge, recs = G.ShadowBlackboard(log, **kw), G.FixtureBridge(fx), []
    for _ in range(polls):
        recs.append(board.poll(bridge))
        bridge.observe(recs[-1], board.offer_catalogue)
        bridge.call("rimworld/step_game_ticks", {"ticks": 15000})
    return board, recs


def _types(recs):
    return [e["type"] for r in recs for e in r["would_fire"]]


def whole_poll_checks(G, tmp):
    """The chain through poll(): what sets the pressure is play, never the test."""
    n_stages = len(G.CATHEDRAL_FALL_STAGES)
    steady = {n: 4 for n in range(5, 245, 5)}   # four crystals to a trader every fifth poll, on the plates
    b, R = _play(G, os.path.join(tmp, "steady.jsonl"), steady, 260)
    flips = [r["poll"] for r in R if r["go_dark_fired_this_poll"]]
    found = [r["poll"] for r in R if r["full_discovery_fired_this_poll"]]
    check("play: steady sales under high Heat reach full discovery at the shipped thresholds", len(found) == 1,
          "flips at %s, peak pressure after a poll %.1f" % (flips, max(r["exposure_pressure_after"] for r in R)))
    check("play: the place goes dark twice before it is found, never after", len(flips) == 2
          and bool(found) and flips[-1] <= found[0], (flips, found))
    check("play: the first go-dark still resets the pressure", bool(flips)
          and R[flips[0] - 1]["exposure_pressure_after"] == 0.0)
    if found:
        fall = R[found[0] - 1:]
        check("play: each fall stage is witnessed once, on successive polls",
              [r["fall_stage"] for r in fall[:n_stages]] == list(range(n_stages))
              and _types(R).count("cathedral_fall_stage") == n_stages)
        check("play: completion lands once, extraction open and priced", _types(R).count("warzone_posture_flip") == 1
              and b.hutt_extraction_offer["extraction_available"], b.hutt_extraction_offer)

    # --- while the pressure stands over the threshold the place stays hidden, however well the clan is regarded
    b, R = _play(G, os.path.join(tmp, "regarded.jsonl"), {}, 60, eel_sales={30: 300, 31: 300},
                 story_flags={"assailant_mission_completions": 40})
    over = [r for r in R if r["exposure_pressure_after"] >= G.CATHEDRAL_EXPOSURE_GODARK_THRESHOLD]
    check("play: posture is WARY on every poll over the go-dark threshold", len(over) > 1
          and all(r["conduct_posture"] == 0 for r in over), len(over))
    check("play control: that clan's Regard alone would have climbed out of WARY",
          len(over) > 10 and over[-1]["cathedral_regard_after"] >= G.CATHEDRAL_STAGE_VOUCHED_REGARD_FLOOR
          and R[28]["conduct_posture"] == 2 and R[-1]["exposure_pressure_after"] >= 1)

    # --- stopping in time: the pressure decays and the place is never found
    b, R = _play(G, os.path.join(tmp, "stops.jsonl"), {}, 260, eel_sales={5: 300, 6: 300})
    check("play: sales that stop after two dark flips decay without full discovery",
          b.go_dark_flip_count == 2 and not b.full_discovery and b.exposure_pressure < 50,
          (b.go_dark_flip_count, b.full_discovery, b.exposure_pressure))

    # --- gone forever: a vouched, revealed place that falls gives nothing afterwards
    flags = {"assailant_mission_completions": 12, "restore_choice_made": True, "reveal_beat_fired": True}
    # (eel sales drive the fall so Regard outlives it; a late sale at poll 380, after exposure has decayed to 0,
    # raises Heat past the survey band and re-crosses go-dark so the survey and go-dark guards are exercised too)
    b, R = _play(G, os.path.join(tmp, "revealed.jsonl"), {20: 1, 380: 4}, 400,
                 eel_sales={30: 300, 31: 500, 380: 300}, story_flags=flags)
    b2, R2 = _play(G, os.path.join(tmp, "revealed_off.jsonl"), {20: 1, 380: 4}, 400,
                   eel_sales={30: 300, 31: 500, 380: 300}, story_flags=flags, fall_enabled=False)
    at = next((i for i, r in enumerate(R) if r["full_discovery_fired_this_poll"]), None)
    check("play: a revealed place still falls, and the reveal stands", at is not None and b.knowledge_revealed
          and b.fall_stage == n_stages - 1 and R[-1]["effective_stage"] == 3)
    gifts = ("cathedral_mission_offer", "cathedral_boon_offer", "cathedral_go_dark", "cathedral_survey_offer")
    if at is not None:
        check("play: after full discovery no request, gift, survey or dark flip; posture stays WARY",
              not [t for t in _types(R[at + 1:]) if t in gifts]
              and all(r["conduct_posture"] == 0 for r in R[at:]),
              [t for t in _types(R[at + 1:]) if t in gifts][:5])
        ctrl_types = set(_types(R2[at + 1:]))
        check("play control: the same clan with the chain off gets a request, survey and dark flip later",
              {"cathedral_mission_offer", "cathedral_survey_offer", "cathedral_go_dark"} <= ctrl_types,
              sorted(ctrl_types))
    check("play: chain off, go-dark resets the pressure on every flip", b2.go_dark_flip_count >= 2 and
          all(r["exposure_pressure_after"] == 0.0 for r in R2 if r["go_dark_fired_this_poll"]))

    # --- a full-discovery threshold at or under go-dark breaks the order; it is refused, not run
    try:
        G.ShadowBlackboard(os.path.join(tmp, "x"), exposure_godark_threshold=50.0, full_discovery_threshold=50.0)
        refused = False
    except ValueError as e:
        refused = "full-discovery" in str(e)
    check("thresholds: full discovery at or under go-dark is refused by name", refused)


def letter_injection_and_oracle_checks(G, lint, tmp):
    """A3 letter-injection lane, A2 accelerated fixture, and Oracle-absent CLI reachability."""
    F = _load("cathedral_fall_letters", os.path.join(HERE, "cathedral_fall_letters.py"))
    fixture_path = os.path.join(HERE, "fixtures", "cathedral_fall_accelerated.json")
    schema_path = os.path.join(HERE, "northstar_driver", "tool_schemas.json")

    # --- labels lint clean at stage -1 and match register length
    check("labels: mourning label count matches mourning register",
          len(G.CATHEDRAL_MOURNING_LABELS) == len(G.CATHEDRAL_MOURNING_REGISTER))
    for st in G.CATHEDRAL_FALL_STAGES:
        got = lint.findings(st["label"], -1)
        check("lint: fall label %s clean" % st["id"], not got, got)
    for i, label in enumerate(G.CATHEDRAL_MOURNING_LABELS):
        got = lint.findings(label, -1)
        check("lint: mourning label %d clean" % i, not got, got)
    check("lint control: place-naming label is caught", bool(lint.findings("The Cathedral falls", -1)))

    # --- Oracle-absent CLI run on the A2 accelerated fixture (no claude on PATH)
    empty_bin = tempfile.mkdtemp()
    env = dict(os.environ, PATH=empty_bin)
    check("oracle-absent: child PATH resolves no claude", shutil.which("claude", path=env["PATH"]) is None)
    log_path = os.path.join(tmp, "accelerated.jsonl")
    proc = subprocess.run(
        [sys.executable, os.path.join(HERE, "gm_blackboard_shadow.py"),
         "--fixture", fixture_path, "--log", log_path],
        env=env, capture_output=True, text=True, timeout=120,
    )
    check("oracle-absent: accelerated fixture CLI exits 0", proc.returncode == 0, proc.stderr[-300:])
    recs = F.load_records(log_path) if os.path.exists(log_path) else []
    check("accelerated fixture: 10 polls logged, go-dark poll 2, full discovery poll 5, completion poll 8",
          len(recs) == 10
          and recs[1]["go_dark_fired_this_poll"] and recs[1]["exposure_pressure_after"] == 0.0
          and recs[4]["full_discovery_fired_this_poll"] and recs[4]["fall_stage"] == 0
          and recs[7]["fall_stage"] == len(G.CATHEDRAL_FALL_STAGES) - 1
          and bool((recs[7]["warzone_posture"] or {}).get("warzone_active"))
          and bool((recs[7]["hutt_extraction_offer"] or {}).get("extraction_available"))
          and not recs[8]["would_fire"] and not recs[9]["would_fire"],
          [(r["poll"], r["fall_stage"], r["go_dark_fired_this_poll"], r["full_discovery_fired_this_poll"])
           for r in recs])

    # --- extract, dedupe, schema match against jawa/send_letter
    letters = F.extract_letters(recs)
    expected_count = len(G.CATHEDRAL_FALL_STAGES) + len(G.CATHEDRAL_MOURNING_REGISTER)
    check("injection: extracts all %d fall + mourning letters in order" % expected_count,
          len(letters) == expected_count
          and [x["label"] for x in letters] == [s["label"] for s in G.CATHEDRAL_FALL_STAGES]
          + list(G.CATHEDRAL_MOURNING_LABELS),
          [x["label"] for x in letters])
    check("injection: deduplicates repeated log records", len(F.extract_letters(recs + recs)) == expected_count)

    with open(schema_path, encoding="utf-8") as f:
        send_schema = json.load(f)["tools"]["jawa/send_letter"]
    allowed_params = set(send_schema["parameters"])
    required_params = set(send_schema["required"])

    class FakeBridge:
        def __init__(self, fail_on=None):
            self.calls = []
            self.fail_on = fail_on

        def call(self, tool, params, check=True):
            self.calls.append((tool, dict(params)))
            if self.fail_on and params.get("label") == self.fail_on:
                return {"success": False, "error": "simulated bridge failure"}
            return {"success": True, "label": params.get("label"), "letterDef": params.get("letterDef")}

    fake = FakeBridge()
    dry = F.inject_letters(recs, rb=fake, dry_run=True)
    check("injection dry-run: 0 bridge calls, 7 planned payloads matching jawa/send_letter schema",
          dry["dry_run"] is True and dry["sent"] == 0 and not fake.calls
          and len(dry["planned"]) == expected_count
          and all(set(p.keys()) <= allowed_params and required_params <= set(p.keys())
                  and p["letterDef"] in F.ALLOWED_LETTER_DEFS for p in dry["planned"]),
          dry["planned"][:2])

    applied = F.inject_letters(recs, rb=fake, dry_run=False)
    check("injection apply: posts all %d letters to jawa/send_letter" % expected_count,
          applied["dry_run"] is False and applied["sent"] == expected_count
          and len(fake.calls) == expected_count
          and all(tool == "jawa/send_letter" for tool, _ in fake.calls),
          len(fake.calls))

    # --- fail-closed lint guard: a planted ban violation aborts before any bridge call
    planted = copy.deepcopy(recs)
    for ev in planted[4]["would_fire"]:
        if ev["type"] == "cathedral_fall_stage":
            ev["letter"]["text"] = "The Cathedral is alive and speaking to the colony."
            break
    bad_bridge = FakeBridge()
    try:
        F.inject_letters(planted, rb=bad_bridge, dry_run=False)
        blocked = False
    except ValueError as exc:
        blocked = "names-the-place" in str(exc) or "agency" in str(exc)
    check("injection guard: planted ban violation refuses before any bridge call", blocked and not bad_bridge.calls,
          (blocked, len(bad_bridge.calls)))

    # --- malformed payload and bridge failure guards
    bad_def = copy.deepcopy(recs)
    for ev in bad_def[4]["would_fire"]:
        if ev["type"] == "cathedral_fall_stage":
            ev["letter"]["letterDef"] = "BogusLetterDef"
            break
    try:
        F.extract_letters(bad_def)
        bad_def_caught = False
    except ValueError:
        bad_def_caught = True
    check("injection guard: unsupported letterDef refused", bad_def_caught)

    fail_bridge = FakeBridge(fail_on=G.CATHEDRAL_FALL_STAGES[1]["label"])
    try:
        F.inject_letters(recs, rb=fail_bridge, dry_run=False)
        fail_caught = False
    except RuntimeError:
        fail_caught = True
    check("injection guard: bridge success=False raises RuntimeError", fail_caught)

    # --- CLI dry-run transcript works Oracle-absent
    cli = subprocess.run(
        [sys.executable, os.path.join(HERE, "cathedral_fall_letters.py"), log_path, "--dry-run"],
        env=env, capture_output=True, text=True, timeout=120,
    )
    check("injection CLI: --dry-run exits 0 Oracle-absent and prints every letter label",
          cli.returncode == 0
          and all(x["label"] in cli.stdout for x in letters),
          cli.stderr[-200:])

    # --- gm_blackboard_shadow stays strictly read-only; cathedral_fall_letters calls no LLM
    try:
        G.safe_call(fake, "jawa/send_letter", {"label": "x", "text": "y"})
        shadow_refused = False
    except RuntimeError:
        shadow_refused = True
    check("read-only guard: gm_blackboard_shadow still refuses jawa/send_letter", shadow_refused)
    src = open(os.path.join(HERE, "cathedral_fall_letters.py"), encoding="utf-8").read()
    check("oracle-absent: cathedral_fall_letters.py has no subprocess/Popen/os.system/claude call",
          not re.search(r"\bimport subprocess\b|Popen|os\.system|claude\s+-p", src))


def main():
    G = _load("gm_blackboard_shadow", os.path.join(HERE, "gm_blackboard_shadow.py"))
    lint = _load("cathedral_arc_lint", os.path.join(HERE, "..", "RustCathedral", "cathedral_arc_lint.py"))
    n_stages = len(G.CATHEDRAL_FALL_STAGES)

    # --- the strings: item 3's linter, pre-reveal rules
    for st in G.CATHEDRAL_FALL_STAGES:
        got = lint.findings(st["letter"], -1)
        check("lint: fall letter %s clean" % st["id"], not got, got)
    for i, line in enumerate(G.CATHEDRAL_MOURNING_REGISTER):
        got = lint.findings(line, -1)
        check("lint: mourning line %d clean" % i, not got, got)
    check("lint control: a place-naming fall letter is caught",
          bool(lint.findings("The Cathedral does not answer anymore.", -1)))
    check("lint control: 'living memory' is caught pre-reveal",
          bool(lint.findings("For the first time in living memory.", -1)))
    texts = [s["letter"] for s in G.CATHEDRAL_FALL_STAGES] + list(G.CATHEDRAL_MOURNING_REGISTER)
    check("strings: no line repeats", len(set(texts)) == len(texts))

    tmp = tempfile.mkdtemp()
    log = os.path.join(tmp, "log.jsonl")

    # --- ordering: no skip straight to the fall
    b = G.ShadowBlackboard(log, full_discovery_threshold=90.0)
    b.exposure_pressure = 999.0
    r, f = _poll(b)
    check("no go-dark yet: full discovery does not fire at any pressure", not b.full_discovery and r["fall_stage"] == -1)
    b.go_dark_flip_count = 1
    b.exposure_pressure = 89.9
    r, f = _poll(b)
    check("below threshold after go-dark: no fire", not b.full_discovery and not f)
    b.exposure_pressure = 90.0
    r, f = _poll(b)
    types = [e["type"] for e in f]
    check("at threshold after go-dark: fires, stage 0 witnessed", r["full_discovery_fired_this_poll"]
          and r["fall_stage"] == 0 and types == ["cathedral_full_discovery", "cathedral_fall_stage"], types)

    # --- one stage per poll, completion once
    completions = 0
    for k in range(1, n_stages + 3):
        r, f = _poll(b, goodwill=10.0)
        types = [e["type"] for e in f]
        completions += types.count("warzone_posture_flip")
        if k < n_stages:
            check("poll %d: exactly one stage advance (stage %d)" % (k, k),
                  r["fall_stage"] == k and types.count("cathedral_fall_stage") == 1, (r["fall_stage"], types))
        else:
            check("poll %d: no stage past the last, nothing re-fires" % k,
                  r["fall_stage"] == n_stages - 1 and not f, types)
        if k == n_stages - 1:
            check("final stage: mourning + warzone + extraction land together",
                  types.count("gravship_mourning_register") == len(G.CATHEDRAL_MOURNING_REGISTER)
                  and "warzone_posture_flip" in types and "hutt_extraction_offer" in types, types)
    check("completion fired exactly once", completions == 1, completions)
    check("full discovery fires once only", not r["full_discovery_fired_this_poll"])

    # --- warzone posture: faction-13 never turned on the player
    wz = G.compute_warzone_posture()
    f13 = [x for x in wz["faction_hostility_realignment"] if x.get("faction") == G.CATHEDRAL_FACTION]
    check("warzone: faction-13 player posture unchanged, perimeter only",
          len(f13) == 1 and f13[0]["posture_toward_player"] == "unchanged_vanilla_hysteresis"
          and f13[0]["perimeter_defense_only_toward_player"] is True, f13)
    check("warzone: no worldgen, no map regeneration", wz["no_worldgen"] and wz["no_map_regeneration"])

    # --- Hutt extraction: gated, priced, floored, refusable, not self-ratified
    lo = G.compute_hutt_extraction_offer(G.HUTT_EXTRACTION_MIN_INTEREST - 0.1, 0.0)
    check("extraction: closed below the fixer threshold", not lo["extraction_available"]
          and lo["extraction_price_silver"] is None, lo)
    a = G.compute_hutt_extraction_offer(30.0, 0.0)
    c = G.compute_hutt_extraction_offer(60.0, 20.0)
    check("extraction: price falls as Interest/goodwill rise",
          a["extraction_available"] and c["extraction_price_silver"] < a["extraction_price_silver"], (a, c))
    top = G.compute_hutt_extraction_offer(10_000.0, 10_000.0)
    check("extraction: never below the floor", top["extraction_price_silver"] == round(G.HUTT_EXTRACTION_PRICE_FLOOR), top)
    check("extraction: refusable, ratification left to CAMPAIGN_STORY_SITTING_1",
          a["refusable"] and a["ending_ratification_owner"] == "CAMPAIGN_STORY_SITTING_1")
    check("extraction: None goodwill reads as 0", G.compute_hutt_extraction_offer(30.0, None) == a)

    # --- the toggle
    off = G.ShadowBlackboard(log, full_discovery_threshold=1.0, fall_enabled=False)
    off.go_dark_flip_count = 3
    off.exposure_pressure = 999.0
    fired = []
    for _ in range(n_stages + 2):
        r, f = _poll(off)
        fired += f
    check("--disable-cathedral-fall: chain never starts, record says so",
          not fired and not off.full_discovery and r["cathedral_fall_enabled"] is False
          and r["fall_stage"] == -1 and r["warzone_posture"] is None, (fired, r))
    check("default: chain enabled", G.ShadowBlackboard(log).fall_enabled is True)
    check("no log written by the chain step", not os.path.exists(log))

    whole_poll_checks(G, tmp)
    letter_injection_and_oracle_checks(G, lint, tmp)

    print("%d/%d checks passed" % (len(RAN) - len(FAILS), len(RAN)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
