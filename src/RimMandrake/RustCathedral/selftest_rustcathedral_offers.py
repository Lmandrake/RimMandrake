"""selftest_rustcathedral_offers.py -- the Cathedral's favours (CATHEDRAL_MISSION_BOON_OFFERS_1), offline.

Drives gm_blackboard_shadow.ShadowBlackboard.poll() through its FixtureBridge (no game, no bridge) and prints one
block of rows per criterion of the item:
  1 stage gate     missions only at TOLERATED+, gravtech boons only at VOUCHED, never at WARY (ordinary-play fixture,
                   WARY -> TOLERATED -> VOUCHED); the reveal flag opens nothing by itself
  2 deniable text  every offer string lints clean (cathedral_arc_lint) at each stage it can appear in; planted
                   attributed lines are refused
  3 Heat flip      at VOUCHED a boon is offered at low Heat and withheld after a Heat rise, same stage (paired runs)
  4 go-dark        the poll the go-dark fires closes both: a posted request is withdrawn, boons shut, held shut
  5 Oracle-absent  the offer path runs with no `claude` on PATH, calls no LLM, and every offer carries its def text
  6 K2             N mission completions move Regard, not Heat (paired runs: Heat identical poll for poll)
  7 Regard         a completed mission's Regard gain is in the shadow-log record of the poll it completes
  plus             read-only guard on the quest list, and the two Mod Settings mirrors
"""
# selftest temp containment (same idiom as selftest_gm_cathedral_fall.py)
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_rustcathedral_offers_")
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
UTILS = os.path.join(HERE, "..", "Utils")
FIXTURE = os.path.join(UTILS, "fixtures", "cathedral_offers_ordinary_play.json")
FAILS, RAN = [], []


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


sys.path.insert(0, UTILS)
G = _load("gm_blackboard_shadow", os.path.join(UTILS, "gm_blackboard_shadow.py"))
LINT = _load("cathedral_arc_lint", os.path.join(HERE, "cathedral_arc_lint.py"))
CAT = G.load_cathedral_offer_catalogue()

BASE = {
    "polls": 60, "tick_step": 15000, "start_tick": 0,
    "state": {"mapBiome": "RM_RustCathedral", "tile": 678, "settlement": "Utinni landing", "trader_present": False,
              "kyber": {"Force_KyberCrystal": 6, "RUT_Mindstone": 0},
              "anomaly": {"RM_CoolantEelCatch": 0},
              "factions": {"Mechanoid": {"goodwill": 0, "hostile": False},
                           "RUT_Jawa_HuttCartel": {"goodwill": 0, "hostile": False}}},
    "changes": {},
    "player": {"mission_responses": ["ignore"], "accept_after_ticks": 30000, "finish_after_ticks": 60000},
}
# Comes back already respected: the §4 restore choice (+30) and three missions from before this run, so VOUCHED is
# reached on poll 6 (TOLERATED needs a 5-poll clean streak) -- a short test, not a staged shortcut past any gate.
VOUCHED_FAST = {"assailant_mission_completions": 3, "restore_choice_made": True,
                "misdirection_quest_success": False, "reveal_beat_fired": False}
NO_FLAGS = {"assailant_mission_completions": 0, "restore_choice_made": False,
            "misdirection_quest_success": False, "reveal_beat_fired": False}


def fixture(**over):
    fx = copy.deepcopy(BASE)
    for k, v in over.items():
        fx[k] = v
    return fx


def run(fx, story_flags=None, inject=None, **board_kw):
    """Poll a board through the fixture; inject(board, poll_no) may touch the board before a poll (labelled)."""
    log = tempfile.mktemp(suffix=".jsonl")
    board = G.ShadowBlackboard(log, story_flags=dict(story_flags or NO_FLAGS), offer_catalogue=CAT, **board_kw)
    rb = G.FixtureBridge(fx)
    rb.calls = []
    real_call = rb.call

    def logged(tool, params, check=True):
        rb.calls.append((tool, dict(params or {})))
        return real_call(tool, params, check)
    rb.call = logged
    recs = []
    for i in range(fx["polls"]):
        if inject:
            inject(board, i + 1)
        r = board.poll(rb)
        rb.observe(r, CAT)
        recs.append(r)
        G.safe_call(rb, "rimworld/step_game_ticks", {"ticks": fx["tick_step"]})
    return board, recs, rb


def types(r):
    return [e["type"] for e in r["would_fire"]]


def boon_state(r, short):
    return next(b["state"] for b in r["cathedral_offers"]["boons"] if b["incident_def"].endswith(short))


def row(r, note=""):
    co = r["cathedral_offers"]
    fav = [t.replace("cathedral_", "") for t in types(r) if t.startswith(("cathedral_m", "cathedral_b"))]
    print("      poll %3d  day %5.2f  stage %-9s heat %6.2f  regard %6.2f | missions %-5s %-22s | panels %-14s gravcore %-14s"
          " | %s %s" % (r["poll"], r["ticksGame"] / 60000.0, r["conduct_posture_label"], r["heat_after"],
                        r["cathedral_regard_after"], co["missions"]["open"], co["missions"]["closed_reason"] or "",
                        boon_state(r, "Panels"), boon_state(r, "Gravcore"), fav or "", note))


def criterion_1_stage_gate():
    print("\n[1] Offer appears only at the correct stage (ordinary-play fixture, WARY -> TOLERATED -> VOUCHED)")
    with open(FIXTURE, encoding="utf-8") as f:
        fx = json.load(f)
    fx["board"] = {}            # no go-dark here: criterion 4 owns it
    fx["polls"] = 200
    _, recs, _ = run(fx)
    offers_at = {"WARY": set(), "TOLERATED": set(), "VOUCHED": set()}
    prev = None
    for r in recs:
        st = r["conduct_posture_label"]
        for t in types(r):
            if t in ("cathedral_mission_offer", "cathedral_boon_offer"):
                offers_at[st].add(t)
        if st != prev or set(types(r)) & {"cathedral_mission_offer", "cathedral_boon_offer"}:
            row(r)
        prev = st
    stages = [r["conduct_posture_label"] for r in recs]
    check("1 fixture climbs WARY -> TOLERATED -> VOUCHED", "TOLERATED" in stages and "VOUCHED" in stages
          and stages.index("TOLERATED") < stages.index("VOUCHED"), stages[:3])
    check("1 WARY: no mission and no boon offered on any WARY poll", offers_at["WARY"] == set(), offers_at["WARY"])
    check("1 TOLERATED: missions offered, no boon ever", offers_at["TOLERATED"] == {"cathedral_mission_offer"},
          offers_at["TOLERATED"])
    check("1 VOUCHED: gravtech boons offered", "cathedral_boon_offer" in offers_at["VOUCHED"], offers_at["VOUCHED"])
    check("1 every WARY/TOLERATED poll shows both boons closed_stage",
          all(boon_state(r, "Panels") == boon_state(r, "Gravcore") == "closed_stage"
              for r in recs if r["conduct_posture_label"] != "VOUCHED"))
    # the reveal is knowledge, not standing: a revealed-but-WARY board offers nothing
    flags = dict(NO_FLAGS, reveal_beat_fired=True)
    _, recs2, _ = run(fixture(polls=8), story_flags=flags)
    check("1 reveal flag alone (effective_stage REVEALED, posture WARY) opens no favour",
          recs2[0]["effective_stage_label"] == "REVEALED"
          and not any(t.endswith(("mission_offer", "boon_offer")) for r in recs2 for t in types(r)))


def criterion_2_text():
    print("\n[2] Never attributed to the Cathedral before stage 3 (cathedral_arc_lint on every offer string)")
    n = 0
    for m in CAT["missions"]:
        strings = [m["quest_description"], m["arrival_letter"]["label"], m["arrival_letter"]["text"],
                   m["success_letter"]["label"], m["success_letter"]["text"], m["offer_letter_label"]] + m["quest_names"]
        for stage in (-1, 1, 2):        # missions appear at TOLERATED and VOUCHED; -1 = the strictest pre-reveal set
            bad = [(s[:40], LINT.findings(s, stage)) for s in strings if LINT.findings(s, stage)]
            check("2 %s clean at stage %d (%d strings)" % (m["quest_def"], stage, len(strings)), not bad, bad)
        n += len(strings)
    for b in CAT["boons"]:
        strings = [b["letter_label"], b["letter_text"]]
        for stage in (-1, 2):           # boons appear at VOUCHED only
            bad = [(s[:40], LINT.findings(s, stage)) for s in strings if LINT.findings(s, stage)]
            check("2 %s clean at stage %d" % (b["incident_def"], stage), not bad, bad)
        n += len(strings)
    player_text = []
    for m in CAT["missions"]:
        player_text += [m["quest_description"], m["arrival_letter"]["label"], m["arrival_letter"]["text"],
                        m["success_letter"]["label"], m["success_letter"]["text"], m["offer_letter_label"]] + m["quest_names"]
    for b in CAT["boons"]:
        player_text += [b["letter_label"], b["letter_text"]]
    all_text = " ".join(player_text).lower()
    check("2 no player-facing offer string names the place, the Assailant, or an asker (%d strings)" % len(player_text),
          len(player_text) == n and not re.search(r"cathedral|assailant|asker|\[\w+\]", all_text))
    print("      %d offer strings linted across %d missions and %d boons" % (n, len(CAT["missions"]), len(CAT["boons"])))
    # planted: the shipped def files, one attributed line each, in a temp copy
    for label, path, old, new, rule in (
        ("quest description names the place", G.CATHEDRAL_FAVOUR_DEFS[0], "The runner would not say who asked the enclaves.",
         "The Cathedral asked the enclaves.", "names-the-place"),
        ("boon letter gives the gift agency", G.CATHEDRAL_FAVOUR_DEFS[1], "The last watch swears nothing crossed the perimeter.",
         "It knows when the patrols are gone.", "agency before the reveal"),
        ("quest name leaks the Assailant", G.CATHEDRAL_FAVOUR_DEFS[0], "questName->The shrine-road",
         "questName->Against the Assailant", "§GM truth"),
    ):
        tmp = tempfile.mkdtemp()
        p = os.path.join(tmp, os.path.basename(path))
        with open(path, encoding="utf-8") as f:
            text = f.read()
        assert old in text, old
        with open(p, "w", encoding="utf-8") as f:
            f.write(text.replace(old, new, 1))
        got = LINT.xml_findings(p, 1)
        check("2 planted: %s -> refused (%s)" % (label, rule), any(rule in g for g in got), got)
        cli = subprocess.run([sys.executable, os.path.join(HERE, "cathedral_arc_lint.py"), "--xml", p, "--stage", "1"],
                             capture_output=True, text=True)
        check("2 planted: %s -> lint CLI exits 1" % label, cli.returncode == 1, cli.stdout[-200:])


def _fast_vouched(**over):
    return fixture(polls=over.pop("polls", 40), **over)


def criterion_3_heat():
    print("\n[3] Boon availability flips with a shadow-mode Heat change (same stage, paired runs)")
    calm = _fast_vouched()
    hot = _fast_vouched(changes={"16": {"kyber": {"Force_KyberCrystal": 4}, "trader_present": True},
                                 "17": {"trader_present": False}})
    _, L, _ = run(calm, story_flags=VOUCHED_FAST)
    _, H, _ = run(hot, story_flags=VOUCHED_FAST)
    g_l = next(r for r in L if "cathedral_boon_offer" in types(r) and boon_state(r, "Gravcore") == "open"
               and any(e.get("incident_def", "").endswith("Gravcore") for e in r["would_fire"]))
    k = g_l["poll"]
    gc = next(b["heat_ceiling"] for b in CAT["boons"] if b["incident_def"].endswith("Gravcore"))
    pc = next(b["heat_ceiling"] for b in CAT["boons"] if b["incident_def"].endswith("Panels"))
    print("    calm run (no sale):")
    for r in L[k - 4:k + 1]:
        row(r)
    print("    hot run (two kyber sold on poll 16, everything else identical):")
    for r in H[13:k + 1]:
        row(r)
    print("      ...")
    reopen_row = next((r for r in H[k:] if any(e.get("incident_def", "").endswith("Gravcore") for e in r["would_fire"])), None)
    if reopen_row:
        for r in H[reopen_row["poll"] - 3:reopen_row["poll"]]:
            row(r)
    g_h = H[k - 1]
    reopen = next((r for r in H[k:] if any(e.get("incident_def", "").endswith("Gravcore") for e in r["would_fire"])), None)
    check("3 calm run: gravcore offered on poll %d at low Heat (%.2f <= its ceiling %.0f), VOUCHED"
          % (k, g_l["heat_after"], gc), g_l["conduct_posture_label"] == "VOUCHED" and g_l["heat_after"] <= gc)
    check("3 hot run, same poll %d, same stage: gravcore withheld for Heat %.2f > %.0f, not offered"
          % (k, g_h["heat_after"], gc),
          g_h["conduct_posture_label"] == "VOUCHED" and boon_state(g_h, "Gravcore") == "withheld_heat"
          and not any(e.get("incident_def", "").endswith("Gravcore") for e in g_h["would_fire"]))
    check("3 hot run: stage never left VOUCHED across the Heat rise",
          all(r["conduct_posture_label"] == "VOUCHED" for r in H[5:k + 4]))
    check("3 hot run: panels (ceiling %.0f) stay open at the same Heat" % pc,
          all(boon_state(r, "Panels") == "open" for r in H[15:k]) and all(r["heat_after"] <= pc for r in H[15:k]))
    check("3 hot run: gravcore offered again once Heat cools to its ceiling (poll %s, Heat %s)"
          % (reopen and reopen["poll"], reopen and reopen["heat_after"]),
          reopen is not None and reopen["heat_after"] <= gc and reopen["conduct_posture_label"] == "VOUCHED")

    # the live poll rate (2000 ticks): Heat clears the gravcore's ceiling within hours, the gift still waits 3 days
    live = _fast_vouched(polls=200, tick_step=2000,
                         changes={"60": {"kyber": {"Force_KyberCrystal": 5}, "trader_present": True},
                                  "61": {"trader_present": False}})
    live["player"]["mission_responses"] = ["ignore"]
    _, LV, _ = run(live, story_flags=VOUCHED_FAST)
    sale = LV[59]
    cool = next(r for r in LV[60:] if r["heat_after"] <= gc)
    gift = next((r for r in LV[60:] if any(e.get("incident_def", "").endswith("Gravcore") for e in r["would_fire"])), None)
    for r in (sale, cool, gift):
        if r:
            row(r)
    quiet = next(b["quiet_ticks"] for b in CAT["boons"] if b["incident_def"].endswith("Gravcore"))
    check("3 live cadence (2000-tick polls): Heat is under the gravcore ceiling %.2f days after one sale, but the "
          "gravcore waits %.0f days (withheld_recent_sale) and comes at day %.2f after the sale" % (
              (cool["ticksGame"] - sale["ticksGame"]) / 60000, quiet / 60000,
              gift and (gift["ticksGame"] - sale["ticksGame"]) / 60000),
          boon_state(cool, "Gravcore") == "withheld_recent_sale" and gift is not None
          and gift["ticksGame"] - sale["ticksGame"] >= quiet)

    # Heat in the HIGH band (>= 40): a kyber sale that size would also cost far more Regard than VOUCHED holds, so
    # this row sets Heat directly on the board (SYNTHETIC, labelled) to show what the gate does there.
    def spike(board, poll):
        if poll == 12:
            board.heat = 45.0
    _, S, _ = run(_fast_vouched(polls=14), story_flags=VOUCHED_FAST, inject=spike)
    row(S[11], "<- SYNTHETIC: board.heat set to 45 before this poll")
    check("3 synthetic high Heat (>= HEAT_HIGH_BAND) at VOUCHED: both boons withheld",
          S[11]["heat_after"] >= G.HEAT_HIGH_BAND and boon_state(S[11], "Panels") == boon_state(S[11], "Gravcore")
          == "withheld_heat" and "cathedral_boon_offer" not in types(S[11]))


def criterion_4_go_dark():
    print("\n[4] The dark flip closes both (pursuit event on Cathedral ground, go-dark threshold 15)")
    fx = _fast_vouched(polls=60)
    _, R, _ = run(fx, story_flags=VOUCHED_FAST, pursuit_event_on_poll=10, exposure_godark_threshold=15.0)
    for r in R[7:12] + R[46:52]:
        row(r)
    before, dark = R[8], R[9]
    check("4 the poll before: VOUCHED, a request posted, both boons open", before["conduct_posture_label"] == "VOUCHED"
          and before["cathedral_offers"]["missions"]["current"]["status"] == "posted"
          and boon_state(before, "Panels") == boon_state(before, "Gravcore") == "open")
    check("4 go-dark poll %d: go_dark fired" % dark["poll"], dark["go_dark_fired_this_poll"])
    check("4 go-dark poll: missions closed (reason go_dark) and the posted request withdrawn",
          dark["cathedral_offers"]["missions"]["open"] is False
          and dark["cathedral_offers"]["missions"]["closed_reason"] == "go_dark"
          and "cathedral_mission_offer_withdrawn" in types(dark)
          and (dark["cathedral_offers"]["missions"]["current"] or {}).get("status", "withdrawn") == "withdrawn")
    check("4 go-dark poll: both boons closed_go_dark, nothing offered",
          boon_state(dark, "Panels") == boon_state(dark, "Gravcore") == "closed_go_dark"
          and not {"cathedral_mission_offer", "cathedral_boon_offer"} & set(types(dark)))
    hold = [r for r in R[10:] if r["ticksGame"] - dark["ticksGame"] < G.CATHEDRAL_FAVOURS_DARK_HOLD_TICKS]
    check("4 dark hold: %d polls (%.0f days) with no offer, though posture re-climbs to %s" % (
        len(hold), G.CATHEDRAL_FAVOURS_DARK_HOLD_TICKS / 60000, hold[-1]["conduct_posture_label"]),
        hold and not any(t.endswith(("mission_offer", "boon_offer")) for r in hold for t in types(r)))
    after = R[10 + len(hold):]
    check("4 after the hold, favours reopen", any("cathedral_mission_offer" in types(r) for r in after))
    wd = next(e for e in dark["would_fire"] if e["type"] == "cathedral_mission_offer_withdrawn")
    check("4 the withdrawal names the live act (end quest %s via quest_lifecycle, no letter) and the quest list then "
          "shows it ended" % wd["quest_id"], wd["quest_id"] is not None and "action=end" in wd["detail"]
          and any(q["id"] == wd["quest_id"] and q["state"] == "EndedUnknownOutcome" for q in R[10]["mission_quests"]))
    # the game lets a player accept a request nobody ended: then it is tracked, not forgotten
    fx2 = _fast_vouched(polls=60)
    fx2["player"].update({"mission_responses": ["complete"], "firer_ends_withdrawn": False, "accept_after_ticks": 45000})
    _, K, _ = run(fx2, story_flags=VOUCHED_FAST, pursuit_event_on_poll=6, exposure_godark_threshold=15.0)
    kd = next(r for r in K if r["go_dark_fired_this_poll"])
    later = K[kd["poll"]:]
    acc = next((r for r in later if r["cathedral_offers"]["missions"]["current"] and
                r["cathedral_offers"]["missions"]["current"]["status"] == "in_progress"), None)
    hold_end = kd["ticksGame"] + G.CATHEDRAL_FAVOURS_DARK_HOLD_TICKS
    check("4 a withdrawn request the player accepts anyway is tracked in progress (poll %s), credited once, and no "
          "second request overlaps it" % (acc and acc["poll"]),
          acc is not None and sum(1 for r in K for e in r["would_fire"] if e["type"] == "cathedral_mission_completed"
                                  and e["quest_id"] == acc["cathedral_offers"]["missions"]["current"]["quest_id"]) == 1
          and not any("cathedral_mission_offer" in types(r) for r in later if r["ticksGame"] < hold_end))


def criterion_5_oracle_absent():
    print("\n[5] Every beat completes Oracle-absent (no claude on PATH, no LLM call in the offer path)")
    empty_bin = tempfile.mkdtemp()
    env = dict(os.environ, PATH=empty_bin)
    check("5 child PATH resolves no `claude`", shutil.which("claude", path=env["PATH"]) is None)
    log = tempfile.mktemp(suffix=".jsonl")
    p = subprocess.run([sys.executable, os.path.join(UTILS, "gm_blackboard_shadow.py"), "--fixture", FIXTURE,
                        "--log", log], env=env, capture_output=True, text=True, timeout=300)
    check("5 fixture run exits 0 with the Oracle absent", p.returncode == 0, p.stderr[-400:])
    recs = [json.loads(ln) for ln in open(log, encoding="utf-8")] if os.path.exists(log) else []
    offers = [e for r in recs for e in r["would_fire"] if e["type"] in ("cathedral_mission_offer", "cathedral_boon_offer")]
    texts = {m["quest_description"] for m in CAT["missions"]} | {b["letter_text"] for b in CAT["boons"]}
    check("5 %d offers logged, every one carrying its full shipped def text" % len(offers),
          offers and all(e["letter"]["text"] in texts and e["letter"]["label"] for e in offers))
    src = open(os.path.join(UTILS, "gm_blackboard_shadow.py"), encoding="utf-8").read()
    cs = open(os.path.join(HERE, "..", "..", "RimUtinni", "CathedralPass", "Source", "CathedralFavours.cs"),
              encoding="utf-8").read()
    check("5 blackboard source: no subprocess/Popen/os.system/claude call",
          not re.search(r"\bimport subprocess\b|Popen|os\.system|claude\s+-p", src))
    check("5 in-game C# (CathedralFavours.cs): no Process/claude call", not re.search(r"Process|claude", cs))
    print("      %d polls, %d offers, PATH=%s" % (len(recs), len(offers), env["PATH"]))


def criterion_6_7_k2_and_regard():
    print("\n[6] K2 anti-laundering + [7] Regard feedback (paired runs: the player completes every request vs ignores it)")
    base = fixture(polls=200, changes={"100": {"kyber": {"Force_KyberCrystal": 3}, "trader_present": True},
                                       "101": {"trader_present": False}})
    done = copy.deepcopy(base)
    done["player"]["mission_responses"] = ["complete"]
    _, C, _ = run(done)
    _, I, _ = run(base)
    comp = [r for r in C if r["mission_completions_this_poll"]]
    print("      %-5s %-9s %-11s %-11s %-11s %-11s %-12s %-12s %s" % (
        "poll", "stage", "heat before", "heat after", "heat(ctrl)", "from comp.", "regard(comp)", "regard(ctrl)", "event"))
    for r in comp:
        i, prev = I[r["poll"] - 1], C[r["poll"] - 2]
        print("      %-5d %-9s %-11.3f %-11.3f %-11.3f %-11.3f %-12.2f %-12.2f +%d completion, Regard gain %.1f in this "
              "poll's record" % (r["poll"], r["conduct_posture_label"], prev["heat_after"], r["heat_after"],
                                 i["heat_after"], r["heat_after"] - i["heat_after"], r["cathedral_regard_after"],
                                 i["cathedral_regard_after"], r["mission_completions_this_poll"],
                                 r["mission_completion_regard_gain_this_poll"]))
    print("      (heat(ctrl) = the same poll in the run where every request is ignored; 'from comp.' = the Heat the "
          "completions themselves added. Heat before -> after moves only by the %.1f/poll decay both runs share.)"
          % G.HEAT_DECAY_PER_POLL)
    n = sum(r["mission_completions_this_poll"] for r in C)
    check("6 %d missions completed, with Heat non-zero during at least one (a sale on poll 100)" % n,
          n >= 3 and any(r["heat_after"] > 0 for r in comp))
    check("6 Heat identical poll for poll across the paired runs (completions scrub zero Heat)",
          all(abs(c["heat_after"] - i["heat_after"]) < 1e-9 for c, i in zip(C, I)))
    check("6 on every completion poll the Heat change equals the no-mission run's (decay only)",
          all(abs((r["heat_after"] - C[r["poll"] - 2]["heat_after"]) - (I[r["poll"] - 1]["heat_after"]
                  - I[r["poll"] - 2]["heat_after"])) < 1e-9 for r in comp))
    gap = C[-1]["cathedral_regard_after"] - I[-1]["cathedral_regard_after"]
    check("6 Regard rose: completing run ends %.2f Regard above the ignoring run" % gap, gap > 0)
    first = comp[0]
    i_first = I[first["poll"] - 1]
    check("7 completion poll %d record: mission_completions_this_poll=1, gain %.1f = CATHEDRAL_REGARD_GAIN_MISSION_COMPLETION"
          % (first["poll"], first["mission_completion_regard_gain_this_poll"]),
          first["mission_completions_this_poll"] == 1
          and first["mission_completion_regard_gain_this_poll"] == G.CATHEDRAL_REGARD_GAIN_MISSION_COMPLETION
          and "cathedral_mission_completed" in types(first))
    d = first["cathedral_regard_delta_this_poll"] - i_first["cathedral_regard_delta_this_poll"]
    check("7 that poll's Regard delta exceeds the ignoring run's by exactly the gain (%.3f)" % d,
          abs(d - G.CATHEDRAL_REGARD_GAIN_MISSION_COMPLETION) < 1e-9)
    check("7 the completions also count toward VOUCHED (mission_completions_total)",
          C[-1]["mission_completions_total"] == n)
    check("7 the completing run reaches VOUCHED; the ignoring run is still %s after %d polls" % (
        I[-1]["conduct_posture_label"], len(I)),
        C[-1]["conduct_posture_label"] == "VOUCHED" and I[-1]["conduct_posture_label"] == "TOLERATED")


def guards():
    print("\n[+] read-only guard and the Mod Settings mirrors")
    rb = G.FixtureBridge(fixture())
    for action in ("accept", "end", None):
        try:
            G.safe_call(rb, "jawa/quest_lifecycle", {"action": action} if action else {})
            ok = False
        except RuntimeError:
            ok = True
        check("+ safe_call refuses jawa/quest_lifecycle action=%r" % action, ok)
    try:
        G.safe_call(rb, "jawa/storyteller_fire", {"incidentDef": CAT["boons"][0]["incident_def"]})
        ok = False
    except RuntimeError:
        ok = True
    check("+ safe_call refuses jawa/storyteller_fire (shadow mode fires nothing)", ok)
    _, R, rb2 = run(_fast_vouched(polls=40), story_flags=VOUCHED_FAST, missions_enabled=False)
    check("+ missions disabled: no request ever offered", not any("cathedral_mission_offer" in types(r) for r in R))
    check("+ shadow run made no acting call", not any(t not in G.ALLOWED_TOOLS for t, _ in rb2.calls))
    _, R, _ = run(_fast_vouched(polls=40), story_flags=VOUCHED_FAST, boons_enabled=False)
    check("+ boons disabled: no gift ever offered", not any("cathedral_boon_offer" in types(r) for r in R))


def broadened():
    print("\n[B] tests a second model proposed (BROADEN.md)")
    # all six requests, every channel, before any repeats
    fx = fixture(polls=320)
    fx["player"]["mission_responses"] = ["complete", "fail", "ignore"]
    _, R, _ = run(fx)
    order = [e["quest_def"] for r in R for e in r["would_fire"] if e["type"] == "cathedral_mission_offer"]
    print("      offer order: %s" % [q.replace("RUT_CathedralAssailantMission_", "") for q in order])
    check("B the first six requests are six different quests (no description repeats before the seventh)",
          len(order) >= 7 and len(set(order[:6])) == 6 and order[6] == order[0], order)
    descs = [m["quest_description"] for m in CAT["missions"]]
    check("B six distinct request descriptions ship", len(set(descs)) == 6)
    # Heat exactly at a ceiling is open; a hair above is withheld
    for b in CAT["boons"]:
        c = b["heat_ceiling"]
        at = dict((x["incident_def"], x["state"]) for x in G.compute_cathedral_offer_gate(2, c, CAT["boons"])[1])
        above = dict((x["incident_def"], x["state"]) for x in G.compute_cathedral_offer_gate(2, c + 1e-6, CAT["boons"])[1])
        print("      %s ceiling %.0f: Heat %.0f -> %s; Heat %.6f -> %s" % (b["incident_def"], c, c, at[b["incident_def"]],
                                                                        c + 1e-6, above[b["incident_def"]]))
        check("B %s: open at Heat == ceiling, withheld just above" % b["incident_def"],
              at[b["incident_def"]] == "open" and above[b["incident_def"]] == "withheld_heat")
    # an ACCEPTED request spanning a go-dark: it plays out, credits once, and opens nothing early
    fx = _fast_vouched(polls=60)
    fx["player"]["mission_responses"] = ["complete"]
    fx["player"]["finish_after_ticks"] = 4 * 60000
    _, D, _ = run(fx, story_flags=VOUCHED_FAST, pursuit_event_on_poll=8, exposure_godark_threshold=15.0)
    dark = next(r for r in D if r["go_dark_fired_this_poll"])
    done = [r for r in D if r["mission_completions_this_poll"]]
    for r in [D[dark["poll"] - 2], dark] + done[:1]:
        row(r)
    hold_end = dark["ticksGame"] + G.CATHEDRAL_FAVOURS_DARK_HOLD_TICKS
    check("B accepted request in progress at the go-dark is not withdrawn",
          D[dark["poll"] - 2]["cathedral_offers"]["missions"]["current"]["status"] == "in_progress"
          and "cathedral_mission_offer_withdrawn" not in types(dark))
    check("B it completes during the dark hold and is credited exactly once",
          len(done) == 1 and done[0]["ticksGame"] < hold_end and sum(r["mission_completions_this_poll"] for r in D) == 1)
    check("B no offer of any kind until the hold ends",
          not any(t.endswith(("mission_offer", "boon_offer")) for r in D
                  if dark["ticksGame"] <= r["ticksGame"] < hold_end for t in types(r)))
    # gifts never land within two days of a completed mission (they answer conduct, not culls)
    with open(FIXTURE, encoding="utf-8") as f:
        fo = json.load(f)
    _, O, _ = run(fo, pursuit_event_on_poll=fo["board"]["pursuit_event_on_poll"],
                  exposure_godark_threshold=fo["board"]["exposure_godark_threshold"])
    comp_ticks = [r["ticksGame"] for r in O if r["mission_completions_this_poll"]]
    gifts = [r for r in O if "cathedral_boon_offer" in types(r)]
    close = [(g["poll"], t) for g in gifts for t in comp_ticks
             if 0 <= g["ticksGame"] - t < G.CATHEDRAL_BOON_AFTER_COMPLETION_GAP_TICKS]
    check("B ordinary play: %d gifts, none within two days after any of %d completions" % (len(gifts), len(comp_ticks)),
          gifts and not close, close)
    gc = [g for g in gifts if any(e.get("incident_def", "").endswith("Gravcore") for e in g["would_fire"])]
    check("B ordinary play: the gravcore comes at most once in 75 days (%d)" % len(gc), len(gc) <= 1)


def reviewed():
    print("\n[R] code-review findings, each pinned (2026-11-11)")
    import xml.etree.ElementTree as ET
    inc = ET.parse(G.CATHEDRAL_FAVOUR_DEFS[1]).getroot()
    givers = [e for e in inc if e.findtext("questScriptDef")]
    check("R all %d mission incidents override GiveQuestBase's World target with Map_PlayerHome (storyteller_fire "
          "targets the home map)" % len(givers), len(givers) == 6 and all(
              e.find("targetTags") is not None and e.find("targetTags").get("Inherit") == "False"
              and [li.text for li in e.find("targetTags")] == ["Map_PlayerHome"] for e in givers))
    qs = ET.parse(G.CATHEDRAL_FAVOUR_DEFS[0]).getroot()
    base = next(e for e in qs if e.get("Name") == "RUT_CathedralAssailantMissionBase")
    check("R mission base is isRootSpecial (else defaultChallengeRating is a load-time config error)",
          base.findtext("isRootSpecial") == "true" and base.findtext("defaultChallengeRating") is not None)
    # history on the first poll: counted once, by one source
    hist = [{"id": 7 + i, "name": "A Request From The Enclaves", "root": None, "state": "EndedSuccess",
             "historical": True} for i in range(3)]
    _, W, _ = run(fixture(polls=3, existing_quests=hist), story_flags=dict(NO_FLAGS, assailant_mission_completions=3))
    check("R ended missions already in the quest list + story flag 3: none re-credited (total %d, left to flag %d)"
          % (W[0]["mission_completions_total"], W[0]["mission_history_left_to_story_flag"]),
          W[0]["mission_completions_this_poll"] == 0 and W[0]["mission_completions_total"] == 3
          and W[0]["mission_history_left_to_story_flag"] == 3)
    _, N, _ = run(fixture(polls=3, existing_quests=hist))
    check("R same list, no story flag (a blackboard restart): credited once on poll 1 (%d), never again"
          % N[0]["mission_completions_this_poll"], N[0]["mission_completions_this_poll"] == 3
          and N[1]["mission_completions_this_poll"] == 0 and N[-1]["mission_completions_total"] == 3)
    check("R a title-cased quest name with no root field still matches its def (name fallback)",
          N[0]["mission_quests"] and all(q["matched_by"] == "name" for q in N[0]["mission_quests"]))
    # an answered-but-waiting quest is left to the game's own 3~4 day expiry; an unanswered offer lapses at 3 days
    sim = fixture(polls=40)
    _, S, _ = run(sim, story_flags=VOUCHED_FAST)
    first = next(r for r in S if "cathedral_mission_offer" in types(r))
    end = next(r for r in S[first["poll"]:] if {"cathedral_mission_resolved", "cathedral_mission_offer_lapsed"}
               & set(types(r)))
    waited = (end["ticksGame"] - first["ticksGame"]) / 60000.0
    check("R ignored request with a quest waiting: the blackboard waits for the game's expiry (%.2f days, resolved "
          "EndedOfferExpired), not its own 3-day lapse" % waited,
          "cathedral_mission_resolved" in types(end) and waited > 3.0)
    pure = fixture(polls=40)
    del pure["player"]
    _, P, _ = run(pure, story_flags=VOUCHED_FAST)
    first = next(r for r in P if "cathedral_mission_offer" in types(r))
    lapse = next(r for r in P[first["poll"]:] if "cathedral_mission_offer_lapsed" in types(r))
    check("R pure shadow (nothing fired, no quest row): the offer lapses at the 3-day floor (%.2f days)"
          % ((lapse["ticksGame"] - first["ticksGame"]) / 60000.0),
          lapse["ticksGame"] - first["ticksGame"] == G.CATHEDRAL_MISSION_OFFER_EXPIRY_TICKS
          and not P[-1]["mission_quests"])
    cs = open(os.path.join(HERE, "..", "..", "RimUtinni", "CathedralPass", "Source", "CathedralFavours.cs"),
              encoding="utf-8").read()
    shown = re.findall(r'return "([^"]+)"', cs)
    check("R the quest window's C# progress line lints clean at stage 1 (%s)" % shown,
          shown and not any(LINT.findings(t, 1) for t in shown))


def executor_and_bridge_call_checks():
    print("\n[E] structured bridge_call payloads and fail-closed bridge executor (cathedral_offer_letters.py)")
    COL = _load("cathedral_offer_letters", os.path.join(UTILS, "cathedral_offer_letters.py"))

    # 1. Ordinary-play fixture log carries structured bridge_call on every mission offer, boon offer, and withdrawal
    with open(FIXTURE, encoding="utf-8") as f:
        fo = json.load(f)
    _, recs, _ = run(fo, pursuit_event_on_poll=fo["board"]["pursuit_event_on_poll"],
                     exposure_godark_threshold=fo["board"]["exposure_godark_threshold"])
    mission_evs = [e for r in recs for e in r["would_fire"] if e["type"] == "cathedral_mission_offer"]
    boon_evs = [e for r in recs for e in r["would_fire"] if e["type"] == "cathedral_boon_offer"]
    check("E every mission offer carries a jawa/storyteller_fire bridge_call with dryRun=False",
          mission_evs and all(e.get("bridge_call") == {"tool": "jawa/storyteller_fire",
                                                       "params": {"incidentDef": e["incident_def"], "dryRun": False}}
                              for e in mission_evs))
    check("E every boon offer carries a jawa/storyteller_fire bridge_call with dryRun=False",
          boon_evs and all(e.get("bridge_call") == {"tool": "jawa/storyteller_fire",
                                                    "params": {"incidentDef": e["incident_def"], "dryRun": False}}
                           for e in boon_evs))

    # Posted-quest withdrawal emits jawa/quest_lifecycle action=end, outcome=unknown, sendLetter=False, playSound=False
    _, W, _ = run(_fast_vouched(polls=15), story_flags=VOUCHED_FAST,
                  pursuit_event_on_poll=10, exposure_godark_threshold=15.0)
    wd_posted = next(e for e in W[9]["would_fire"] if e["type"] == "cathedral_mission_offer_withdrawn")
    check("E posted-quest withdrawal emits exact silent jawa/quest_lifecycle bridge_call",
          wd_posted["quest_id"] is not None and wd_posted.get("bridge_call") == {
              "tool": "jawa/quest_lifecycle",
              "params": {
                  "action": "end",
                  "questId": wd_posted["quest_id"],
                  "outcome": "unknown",
                  "sendLetter": False,
                  "playSound": False,
              },
          }, wd_posted.get("bridge_call"))

    # Pure-shadow withdrawal (quest_id is None) emits bridge_call=None and produces zero planned bridge calls for it
    pure_dark = _fast_vouched(polls=15)
    del pure_dark["player"]
    _, WP, _ = run(pure_dark, story_flags=VOUCHED_FAST,
                   pursuit_event_on_poll=10, exposure_godark_threshold=15.0)
    wd_unseen = next(e for e in WP[9]["would_fire"] if e["type"] == "cathedral_mission_offer_withdrawn")
    check("E unseen-quest withdrawal (quest_id=None) emits bridge_call=None",
          wd_unseen["quest_id"] is None and wd_unseen.get("bridge_call") is None)
    unseen_calls = COL.extract_offer_calls([WP[9]], CAT)
    check("E extract_offer_calls skips unseen withdrawal cleanly (0 calls on that poll)", unseen_calls == [])

    # 2. Dry-run and --apply over a combined log containing missions, boons, and a posted-quest withdrawal
    combined = recs + [W[9]]
    dry = COL.apply_offer_calls(combined, CAT, dry_run=True)
    planned_types = [c["event_type"] for c in dry["planned"]]
    check("E dry-run validates and lints all mission, boon, and withdrawal calls with 0 applied",
          dry["dry_run"] is True and dry["applied"] == 0
          and len(dry["planned"]) == len(mission_evs) + len(boon_evs) + 1
          and "cathedral_mission_offer" in planned_types
          and "cathedral_boon_offer" in planned_types
          and "cathedral_mission_offer_withdrawn" in planned_types, planned_types)

    # Deduplication: duplicating the records list does not duplicate offers or withdrawals
    dup_dry = COL.apply_offer_calls(combined + combined, CAT, dry_run=True)
    check("E deduplication keeps identical call count when log lines repeat",
          len(dup_dry["planned"]) == len(dry["planned"]))

    # Apply against a stub RimBridge executes the exact tool + params in order
    class StubBridge:
        def __init__(self, reply=None):
            self.calls = []
            self.reply = reply or {"success": True}

        def call(self, tool, params):
            self.calls.append((tool, copy.deepcopy(params)))
            return dict(self.reply)

    stub = StubBridge()
    applied = COL.apply_offer_calls(combined, CAT, rb=stub, dry_run=False)
    check("E apply invokes every planned bridge call in exact order",
          applied["dry_run"] is False and applied["applied"] == len(dry["planned"])
          and stub.calls == [(c["tool"], c["params"]) for c in dry["planned"]])

    # 3. Fail-closed guards: every bad payload raises BEFORE calling the bridge once
    sample_mission = copy.deepcopy(next(r for r in recs if any(e["type"] == "cathedral_mission_offer" for e in r["would_fire"])))
    sample_boon = copy.deepcopy(next(r for r in recs if any(e["type"] == "cathedral_boon_offer" for e in r["would_fire"])))
    sample_wd = copy.deepcopy(W[9])

    def mut(rec, etype, fn):
        r2 = copy.deepcopy(rec)
        ev = next(e for e in r2["would_fire"] if e["type"] == etype)
        fn(ev)
        return [r2]

    bad_cases = [
        ("disallowed incidentDef RaidEnemy",
         mut(sample_mission, "cathedral_mission_offer", lambda e: (
             e.__setitem__("incident_def", "RaidEnemy"),
             e["bridge_call"]["params"].__setitem__("incidentDef", "RaidEnemy")))),
        ("mission def stuffed into boon offer",
         mut(sample_boon, "cathedral_boon_offer", lambda e: (
             e.__setitem__("incident_def", CAT["missions"][0]["incident_def"]),
             e["bridge_call"]["params"].__setitem__("incidentDef", CAT["missions"][0]["incident_def"])))),
        ("storyteller_fire dryRun=True refused",
         mut(sample_mission, "cathedral_mission_offer", lambda e: e["bridge_call"]["params"].__setitem__("dryRun", True))),
        ("storyteller_fire extra param refused",
         mut(sample_boon, "cathedral_boon_offer", lambda e: e["bridge_call"]["params"].__setitem__("points", 999))),
        ("storyteller_fire wrong tool refused",
         mut(sample_boon, "cathedral_boon_offer", lambda e: e["bridge_call"].__setitem__("tool", "jawa/fire_incident"))),
        ("missing bridge_call refused",
         mut(sample_mission, "cathedral_mission_offer", lambda e: e.pop("bridge_call"))),
        ("withdrawal action=accept refused",
         mut(sample_wd, "cathedral_mission_offer_withdrawn", lambda e: e["bridge_call"]["params"].__setitem__("action", "accept"))),
        ("withdrawal outcome=success refused",
         mut(sample_wd, "cathedral_mission_offer_withdrawn", lambda e: e["bridge_call"]["params"].__setitem__("outcome", "success"))),
        ("withdrawal sendLetter=True refused",
         mut(sample_wd, "cathedral_mission_offer_withdrawn", lambda e: e["bridge_call"]["params"].__setitem__("sendLetter", True))),
        ("withdrawal playSound=True refused",
         mut(sample_wd, "cathedral_mission_offer_withdrawn", lambda e: e["bridge_call"]["params"].__setitem__("playSound", True))),
        ("withdrawal bool questId refused",
         mut(sample_wd, "cathedral_mission_offer_withdrawn", lambda e: (
             e.__setitem__("quest_id", True), e["bridge_call"]["params"].__setitem__("questId", True)))),
        ("withdrawal negative questId refused",
         mut(sample_wd, "cathedral_mission_offer_withdrawn", lambda e: (
             e.__setitem__("quest_id", -1), e["bridge_call"]["params"].__setitem__("questId", -1)))),
        ("withdrawal disallowed quest_def refused",
         mut(sample_wd, "cathedral_mission_offer_withdrawn", lambda e: e.__setitem__("quest_def", "TradeRequest"))),
        ("withdrawal missing quest_def refused",
         mut(sample_wd, "cathedral_mission_offer_withdrawn", lambda e: e.pop("quest_def"))),
        ("unseen withdrawal missing quest_def refused",
         mut(WP[9], "cathedral_mission_offer_withdrawn", lambda e: e.pop("quest_def"))),
        ("unseen withdrawal with non-None bridge_call refused",
         mut(WP[9], "cathedral_mission_offer_withdrawn", lambda e: e.__setitem__("bridge_call", {
             "tool": "jawa/quest_lifecycle", "params": {"action": "end", "questId": 1, "outcome": "unknown",
                                                        "sendLetter": False, "playSound": False}}))),
        ("planted Cathedral attribution refused by arc linter before bridge call",
         mut(sample_mission, "cathedral_mission_offer", lambda e: e["letter"].__setitem__(
             "text", "The Cathedral asked the enclaves to clear this pack."))),
    ]
    for label, bad_recs in bad_cases:
        sb = StubBridge()
        raised = False
        err_msg = ""
        try:
            COL.apply_offer_calls(bad_recs, CAT, rb=sb, dry_run=False)
        except ValueError as exc:
            raised = True
            err_msg = str(exc)
        if "arc linter" in label:
            check("E guard: %s (0 bridge calls)" % label,
                  raised and "refused to apply" in err_msg and "names-the-place" in err_msg and sb.calls == [],
                  (err_msg, sb.calls))
        else:
            check("E guard: %s (0 bridge calls)" % label, raised and sb.calls == [], sb.calls)

    # Lint findings directly return non-empty strings on planted attribution (not an accidental ValueError)
    planted_mission = mut(sample_mission, "cathedral_mission_offer", lambda e: e["letter"].__setitem__(
        "text", "The Cathedral asked the enclaves to clear this pack."))
    planted_findings = COL.lint_offer_calls(COL.extract_offer_calls(planted_mission, CAT))
    check("E lint_offer_calls reports names-the-place on planted attribution",
          bool(planted_findings) and any("names-the-place" in f for f in planted_findings), planted_findings)

    # Multi-record all-or-nothing fail-closed: a later invalid or lint-failing record prevents earlier valid calls
    bad_later_schema = mut(sample_boon, "cathedral_boon_offer",
                           lambda e: e["bridge_call"]["params"].__setitem__("dryRun", True))[0]
    bad_later_lint = mut(sample_boon, "cathedral_boon_offer",
                         lambda e: e["letter"].__setitem__("text", "The Cathedral left these panels for you."))[0]
    for label, later_rec, expected_sub in (
        ("multi-record schema failure prevents earlier valid bridge call", bad_later_schema, "refused"),
        ("multi-record arc-linter failure prevents earlier valid bridge call", bad_later_lint, "refused to apply"),
    ):
        sb = StubBridge()
        raised = False
        err_msg = ""
        try:
            COL.apply_offer_calls([sample_mission, later_rec], CAT, rb=sb, dry_run=False)
        except ValueError as exc:
            raised = True
            err_msg = str(exc)
        check("E guard: %s (0 bridge calls)" % label,
              raised and expected_sub in err_msg and sb.calls == [], (err_msg, sb.calls))

    # Bridge failure responses raise RuntimeError
    for label, bad_reply in (
        ("bridge success=False raises RuntimeError", {"success": False, "error": "refused"}),
        ("storyteller_fire blockedByDialog=True raises RuntimeError", {"success": True, "blockedByDialog": True}),
    ):
        sb = StubBridge(reply=bad_reply)
        raised = False
        try:
            COL.apply_offer_calls([sample_mission], CAT, rb=sb, dry_run=False)
        except RuntimeError:
            raised = True
        check("E guard: %s" % label, raised)

    # 4. CLI --dry-run runs Oracle-absent and emits the transcript; source has no subprocess/LLM call
    log_path = tempfile.mktemp(suffix=".jsonl")
    with open(log_path, "w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    empty_bin = tempfile.mkdtemp()
    env = dict(os.environ, PATH=empty_bin)
    cli = subprocess.run([sys.executable, os.path.join(UTILS, "cathedral_offer_letters.py"), "--dry-run", log_path],
                         env=env, capture_output=True, text=True, timeout=60)
    check("E CLI --dry-run exits 0 Oracle-absent and prints offer letters + gifts + go-dark",
          cli.returncode == 0 and "LETTER  Quest available" in cli.stdout and "[gift:" in cli.stdout
          and "[GO-DARK:" in cli.stdout, cli.stderr[-300:])
    col_src = open(os.path.join(UTILS, "cathedral_offer_letters.py"), encoding="utf-8").read()
    check("E cathedral_offer_letters.py has no subprocess/Popen/os.system/claude call",
          not re.search(r"\bimport subprocess\b|Popen|os\.system|claude\s+-p", col_src))


def main():
    criterion_1_stage_gate()
    criterion_2_text()
    criterion_3_heat()
    criterion_4_go_dark()
    criterion_5_oracle_absent()
    criterion_6_7_k2_and_regard()
    guards()
    broadened()
    reviewed()
    executor_and_bridge_call_checks()
    print("\n%d/%d checks passed" % (len(RAN) - len(FAILS), len(RAN)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
