#!/usr/bin/env python3
"""
gm_blackboard_shadow.py -- GM_BLACKBOARD_SHADOW_M4_1 + CATHEDRAL_REGARD_BLACKBOARD_1

M4's "external blackboard" (`design/Jawa/build_plan.md` §4), SHADOW MODE ONLY:
a Python state machine, driven by polled bridge reads, that tracks Imperial
Heat, the orbital-detection timer, and the dark-tile pause -- and logs what
each WOULD fire. It fires nothing: no incident, no letter, no save write, no
debug action. Read-only by construction (see READ_TOOLS / safe_call below),
not by discipline.

CATHEDRAL_REGARD_BLACKBOARD_1 extends this SAME process/poll (not a sibling
script) with the Cathedral Regard counter, the WARY/TOLERATED/VOUCHED/
REVEALED stage machine, and the §6.1 exposure-pressure number --
`design/Jawa/cathedral_concealment_arc_spec.md` §0/§1/§2/§4/§6.1. Extending
in place, rather than forking a sibling reading this file's JSONL log, was a
deliberate choice: Regard's Heat-near-Cathedral input needs the EXACT same
Heat float this file already computes per poll, in the same tick window --
a sibling tailing the log would either duplicate the Heat computation
(drift risk) or lag a full poll behind it. The spec's own phrasing ("GM
external blackboard alongside Imperial Heat and Hutt Interest") reads as
one blackboard, more fields, not two blackboards.

CATHEDRAL_EXPOSURE_COMPLETION_1 extends the SAME process/poll again (item 8
of the same build decomposition) with the completion chain that items 1-7
only set up the pressure for: a full-discovery threshold ABOVE go-dark that
can only fire after at least one go-dark flip this run (the run's first flip
resets exposure_pressure to 0.0, the warning; later flips do not, so the
pressure can climb on from go-dark to full discovery); a small
ordered "losing battle" fall-stage register, one witnessed stage advanced per
poll (§P register, no §GM truth -- bans 1/2/3/6 checked line-by-line, same
discipline RUST_CATHEDRAL_MECHANICS_1's own droid-commentary pass used before
item 3's linter existed); a warzone posture flip (Card 1, owner-ruled
2026-09-13) reconciled against faction-13's own bans/hysteresis by SCOPE, not
by softening either ruling (see compute_warzone_posture's docstring); a
priced, refusable Hutt-extraction mechanism riding the kyber §4 fixer lane's
existing hutt_interest/hutt_goodwill numbers (mechanism only -- ending
ratification is CAMPAIGN_STORY_SITTING_1's); and a gravship mourning
register, ship-adjacent text kin to A1's dead-Rakatan-band receiver lore.
Every fall and mourning string is gated by item 3's linter
(src/RimMandrake/RustCathedral/cathedral_arc_lint.py) at stage -1, the
pre-reveal rules, since the fall can come before or after the reveal:
selftest_gm_cathedral_fall.py runs it. --disable-cathedral-fall turns the
whole completion chain off; the rest of the blackboard is unchanged.

CATHEDRAL_MISSION_BOON_OFFERS_1 adds the Cathedral's favours to the same poll
(advance_cathedral_offers): Assailant-register missions offered at TOLERATED
and up through the enclave and Utinni channels, gravtech boons at VOUCHED
only while Heat is under each boon's own ceiling, both closed (and held shut
for CATHEDRAL_FAVOURS_DARK_HOLD_TICKS) by a go-dark flip. The offers, their
text and the boons' Heat ceilings are read from the shipped defs in
src/RimUtinni/CathedralPass (load_cathedral_offer_catalogue); mission
completions are read off the quest list (jawa/quest_lifecycle, list only)
and feed Regard, never Heat (K2). The offer path calls no LLM.
selftest_rustcathedral_offers.py drives it; cathedral_offer_letters.py turns
a log into the letters the player would read.

CATHEDRAL_SURVEY_MISDIRECTION_QUEST_1 (arc §4, card A4) adds the Imperial
survey to the same poll (advance_cathedral_survey / observe_survey_quests):
while the clan is on Cathedral ground and the Empire is looking (Heat at or
over HEAT_LOW_BAND: the pursuit spine's attention, the same Heat number), at
most one survey hail is offered per CATHEDRAL_SURVEY_REOFFER_GAP_TICKS,
firing RUT_GiveQuest_CathedralSurveyMisdirection (src/RimUtinni/
CathedralPass). Its outcome is read off the quest list: EndedSuccess (b, the
guild's dull answer) is a large Regard gain and moves no Heat (K2);
EndedFailed (c, pointing them at the plates) is an exposure-pressure input;
EndedUnknownOutcome (a, no answer) moves nothing. selftest_cathedral_survey.py
drives it.

Inputs (cross-checked against the specs that consume this blackboard):
  - kyber/mindstone sales           design/Jawa/kyber_trade_plot_spec.md §2/§3
  - Hutt Cartel goodwill            kyber_trade_plot_spec.md §4
  - Cathedral (faction 13) goodwill design/Jawa/cathedral_concealment_arc_spec.md §2
  - Cathedral-ground presence       cathedral_concealment_arc_spec.md §1/§2
  - dark-tile biome                 design/Jawa/build_plan.md §2/§4 ("the dark-tile pause")
  - anomaly (eel-catch) sales   cathedral_concealment_arc_spec.md §2 (card A5, by volume)
  - trader-pawn presence            corroborating evidence only (see _sale_heat's
                                     sold-vs-crafted caveat, restated below)
  - Cathedral mission quests        jawa/quest_lifecycle action=list (ended
                                     RUT_CathedralAssailantMission_* quests)
  - the Imperial survey quest       jawa/quest_lifecycle action=list (ended
                                     RUT_CathedralSurveyMisdirection quests)
  - story-flag hooks (missions completed BEFORE this run, restore choice,
    misdirection quest, the reveal beat) -- optional --story-flags-file; NO
    live bridge signal exists for the last three yet, so in a run with no
    file passed they sit at their honest default of "no signal" -- see the
    module-level KNOWN GAPS note near ShadowBlackboard.

State lives ONLY in this process's own JSONL log (`--log`), never in the save
-- which is also how this sidesteps `enrichment_agents.md` §7.1's reload-
survival unknown: an external blackboard has nothing to lose on reload,
because nothing was ever written into the save to begin with (M0's answer,
reused per this item's brief -- not re-derived).

Run:
    python.exe gm_blackboard_shadow.py --polls 20 --tick-step 2000
    python.exe gm_blackboard_shadow.py --polls 20 --exposure-godark-threshold 8   # demo the go-dark flip
    python3 gm_blackboard_shadow.py --fixture fixtures/cathedral_offers_ordinary_play.json --log /tmp/x.jsonl

A live run requires the bridge taken (`rimflow bridge take`) and a live game
loaded; --fixture (offline/fixture mode, FixtureBridge) needs neither.
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rimbridge_client import RimBridge, resolve_endpoint  # noqa: E402

# ---------------------------------------------------------------------------
# Read-only-by-construction gate. Any tool name not in READ_TOOLS is refused
# by safe_call() before the bridge is even asked -- this is the mechanism
# that makes "shadow mode" a property of the code, not a promise about it.
# TIME_TOOLS is a separate, explicitly-authorized category: step_game_ticks
# advances simulation ticks WITHOUT unpausing (rimbridge skill, capability-
# matrix.md: "advances it without unpausing -- no raid risk") so the state
# machine can observe real signal across a stretch of play. It writes no
# save, fires no incident, sends no letter -- it only lets time pass, which
# is what a paused game sitting idle would eventually need anyway.
# ---------------------------------------------------------------------------
READ_TOOLS = frozenset({
    "rimworld/get_game_info",
    "jawa/map_info",
    "jawa/list_factions",
    "jawa/list_things",
    "jawa/get_defs",
    # CATHEDRAL_REGARD_BLACKBOARD_1: read-only "in effect" (JawaBenchTradeProbeTools.cs
    # own header -- opens a headless TradeSession, reads prices, closes it again before
    # returning, exactly as vanilla closes a dialog; refuses rather than clobbers when a
    # real trade dialog is open). Used only as corroborating evidence for whether a trade
    # partner was even present on a poll where a kyber/anomaly count dropped -- it does
    # NOT resolve the sold-vs-crafted ambiguity (no trade-transaction-log tool exists on
    # the bridge; confirmed absent -- see JawaBenchTradeExecuteTools.cs, which EXECUTES
    # trades and is correctly excluded from this allowlist entirely, dryRun default or not).
    "jawa/trade_price_probe",
    # CATHEDRAL_MISSION_BOON_OFFERS_1: the quest list, for which Cathedral missions were accepted and which ended
    # in success (a completion is a Regard input). The same tool also accepts and ends quests, so it is allowed
    # ONLY with action='list' (READ_ONLY_PARAMS below); safe_call refuses any other action before the bridge is asked.
    "jawa/quest_lifecycle",
    # CATHEDRAL_REGARD_BLACKBOARD_1: BRIDGE v2.0 general read-only reflection (JawaBenchRunLockCore.Reads, calls no
    # methods). Reads GameComponent_KyberTrade.state.crystalsSold (solving sold-vs-crafted when KyberTradePlot is
    # loaded) and RM_MapComponent_BiomeAttitude.{currentBand,standing,standingInitialized,cachedDef} (manners band
    # history and the Cathedral's real slow standing ledger from RUSTCATHEDRAL_GOODWILL_FLOOR_1). Missing optional
    # mods return per-path state="unbound" rather than failing the call, so absent mods degrade honestly.
    "jawa/read_paths",
})
# A tool that both reads and acts is read-only here only with these exact parameter values.
READ_ONLY_PARAMS = {"jawa/quest_lifecycle": {"action": "list"}}
TIME_TOOLS = frozenset({"rimworld/step_game_ticks"})
ALLOWED_TOOLS = READ_TOOLS | TIME_TOOLS


def safe_call(rb, tool, params=None, check=True):
    if tool not in ALLOWED_TOOLS:
        raise RuntimeError(
            "gm_blackboard_shadow refuses to call %r -- not in the "
            "read-only/time-advance allowlist. Shadow mode is read-only "
            "by construction; extend ALLOWED_TOOLS deliberately, never "
            "ad hoc." % tool
        )
    for key, required in READ_ONLY_PARAMS.get(tool, {}).items():
        if (params or {}).get(key) != required:
            raise RuntimeError("gm_blackboard_shadow refuses %s with %s=%r -- only %s=%r is read-only."
                               % (tool, key, (params or {}).get(key), key, required))
    return rb.call(tool, params or {}, check=check)


# ---------------------------------------------------------------------------
# Tracked inputs -- defNames confirmed live against the current mod list
# (2026-09-13; kyber donor mod active, mindstone not yet absorbed -- see
# kyber_trade_plot_spec.md §1). RUT_Mindstone is polled defensively: if it
# resolves later (post-absorption), it starts contributing with no code
# change needed here.
# ---------------------------------------------------------------------------
KYBER_FAMILY_DEFNAMES = ["Force_KyberCrystal", "RUT_Mindstone"]
HUTT_CARTEL_FACTION = "RUT_Jawa_HuttCartel"
CATHEDRAL_FACTION = "Mechanoid"  # faction 13, "the Forgotten Arsenal" (patch, label only)
HELIX_FACTION = "RUT_Jawa_AscendantHelix"  # CATHEDRAL_MECHANOID_PASS_VERBS_1: Helix REVOKE target

# --- CATHEDRAL_MECHANOID_PASS_VERBS_1 (arc §3 "Mechanoid pass"): GM-layer GRANT / clan REVOKE / Helix REVOKE.
# Scope is ruled narrowest (owner card 2026-09-13, CATHEDRAL_ARC_OPEN_CARDS_1): faction 13 on RM_RustCathedral
# ground only; never opens the antipode War Lab (ashfall_research_base.md §6). GRANT rides item 4's VOUCHED +
# Imperial Heat lane; REVOKE (clan) fires on stage demotion, go-dark, full discovery or setting off (withdrawal,
# no goodwill change, no raid/manhunt); REVOKE (Helix) is dormant until item 7's reveal flag (knowledge_revealed)
# fires and flips the faction-13 <-> Helix relation to Hostile once.
CATHEDRAL_PASS_MIN_POSTURE = 2
CATHEDRAL_PASS_HEAT_CEILING = 15.0
CATHEDRAL_PASS_CLASS = "RimMandrake.Utinni.CathedralPass.CathedralPass"
CATHEDRAL_PASS_BIOMES = ("RM_RustCathedral",)

# v1 heuristic dark-biome set -- perpetual-night / covered biomes that pause
# the orbital-detection clock per build_plan.md §2/§4's "dark-tile pause".
# Confirmed resolvable BiomeDefs on the current mod list (2026-09-13).
DARK_BIOMES = {
    "Glowforest",
    "BMT_CrystalCaverns",
    "BMT_EarthenDepths",
    "BMT_FungalForest",
}

# CATHEDRAL_REGARD_BLACKBOARD_1 -- the "anomaly" sold by volume, not buyer
# (cathedral spec §2 card A5): the eel-catch,
# salable and watched (kit spec, the_rust_cathedral.md §"watched"; the
# eel ThingDef confirmed at design/concepts/RustCathedral/rewrite_choices.md (old Rust Cathedral kit spec; deleted 2026-11-28) §RM_CoolantEelCatch).
ANOMALY_DEFNAMES = ["RM_CoolantEelCatch"]

# GM tuning constants -- placeholders for shadow-mode observation only.
# Exact constants are explicitly "M4 GM-layer tuning" per kyber spec §3;
# nothing here is a ruled number, just enough to produce a legible log.
# CATHEDRAL_REGARD_BLACKBOARD_1's own additions below inherit the same
# "GM tuning owns numbers" disclaimer (this item's own criteria line).
HEAT_PER_KYBER_SOLD = 8.0          # sublinear via sqrt(qty), see _sale_heat()
HEAT_DECAY_PER_POLL = 0.4          # slow cool-down absent new sales
HUTT_INTEREST_PER_KYBER_SOLD = 3.0
HUTT_INTEREST_DECAY_PER_POLL = 0.15
CATHEDRAL_REGARD_DECAY_TOWARD_ZERO = 0.05
CATHEDRAL_REGARD_LOSS_PER_KYBER_SALE = 5.0   # origin canon: every sale is exposure
CATHEDRAL_REGARD_LOSS_HEAT_NEAR = 0.5        # per poll, when Heat is high AND on Cathedral ground
CATHEDRAL_REGARD_GAIN_LOW_HEAT_NEAR = 0.2    # per poll, when Heat is low/falling AND on Cathedral ground
HEAT_HIGH_BAND = 40.0
HEAT_LOW_BAND = 10.0
ORBITAL_TIMER_START_TICKS = 60_000           # ~1 game day, placeholder
ORBITAL_TIMER_DRAIN_PER_POLL_HIGH_HEAT = 3_000
ORBITAL_TIMER_DRAIN_PER_POLL_LOW_HEAT = 200

# --- CATHEDRAL_REGARD_BLACKBOARD_1: Regard §2 additions (up) -----------------
CATHEDRAL_REGARD_GAIN_MANNERS_PROXY_PER_CLEAN_POLL = 0.1
# "sustained good conduct on Cathedral ground" per arc §2/§1 -- fed by the kit's
# RM_MapComponent_BiomeAttitude.currentBand read through jawa/read_paths when
# RustCathedralHum is active on the current map (calm bands 0..CATHEDRAL_MANNERS_CALM_BAND_MAX,
# matching RM_WornBitKernel.CalmBandMax = 1). When no attitude def is bound on the
# current map (off Cathedral ground, mod absent, or legacy fixture), degrades honestly
# to the clean-poll proxy (manners_proxy_used=True, manners_source="clean_poll_proxy").
CATHEDRAL_MANNERS_CALM_BAND_MAX = 1
CATHEDRAL_BAND_HISTORY_WINDOW = 20
CATHEDRAL_STAGE_BRIDGE_TOOL = "jawa/cathedral_attitude_set_stage"
KYBER_TRADE_CRYSTALS_SOLD_PATH = ("game", "comp<GameComponent_KyberTrade>.state.crystalsSold")
ATTITUDE_CURRENT_BAND_PATH = ("map", "comp<RM_MapComponent_BiomeAttitude>.currentBand")
ATTITUDE_STANDING_PATH = ("map", "comp<RM_MapComponent_BiomeAttitude>.standing")
ATTITUDE_STANDING_INIT_PATH = ("map", "comp<RM_MapComponent_BiomeAttitude>.standingInitialized")
ATTITUDE_CACHED_DEF_PATH = ("map", "comp<RM_MapComponent_BiomeAttitude>.cachedDef")
BLACKBOARD_READ_PATHS = [
    {"of": of, "path": path}
    for of, path in (
        KYBER_TRADE_CRYSTALS_SOLD_PATH,
        ATTITUDE_CURRENT_BAND_PATH,
        ATTITUDE_STANDING_PATH,
        ATTITUDE_STANDING_INIT_PATH,
        ATTITUDE_CACHED_DEF_PATH,
    )
]
CATHEDRAL_REGARD_CLEAN_STREAK_TOLERATED_FLOOR = 5
CATHEDRAL_REGARD_GAIN_ZERO_SALE_CREDIT_PER_POLL = 0.05   # arc §2: zero sales IS a standing credit, distinct from "no loss"
CATHEDRAL_REGARD_GAIN_MISSION_COMPLETION = 4.0           # per Assailant-register mission (quest list, or story flag for earlier ones)
CATHEDRAL_REGARD_GAIN_RESTORE_CHOICE = 30.0              # arc §2: "the single largest gain"; §4 pricing owned elsewhere
CATHEDRAL_REGARD_GAIN_MISDIRECTION_SUCCESS = 12.0        # item 5's (b): "a large Regard gain" (arc §4) -- three missions' worth
# --- Regard §2 additions (down) ---------------------------------------------
CATHEDRAL_REGARD_LOSS_SACRILEGE_GOODWILL_RATIO = 1.0     # "one act, two ledgers" -- mirrors a goodwill DROP 1:1
CATHEDRAL_REGARD_LOSS_ANOMALY_BULK_SALE = 3.0            # per bulk-volume threshold crossing (A5)
CATHEDRAL_ANOMALY_BULK_VOLUME_THRESHOLD = 20             # cumulative units before "bulk" draws eyes (A5 placeholder)
# --- Stage machine (§1) thresholds ------------------------------------------
CATHEDRAL_STAGE_TOLERATED_REGARD_FLOOR = 15.0
CATHEDRAL_STAGE_VOUCHED_REGARD_FLOOR = 40.0
CATHEDRAL_STAGE_VOUCHED_MISSIONS_REQUIRED = 3
CATHEDRAL_STAGE_DEMOTE_VOUCHED_FLOOR = 30.0   # regard below this: VOUCHED -> TOLERATED
CATHEDRAL_STAGE_DEMOTE_TOLERATED_FLOOR = 10.0  # regard below this: TOLERATED -> WARY
CATHEDRAL_STAGE_LABELS = ["WARY", "TOLERATED", "VOUCHED", "REVEALED"]
# --- Exposure pressure (§6.1) ------------------------------------------------
CATHEDRAL_EXPOSURE_GAIN_HEAT_NEAR = 1.0
CATHEDRAL_EXPOSURE_GAIN_SALE_VOLUME_PER_KYBER = 0.5
CATHEDRAL_EXPOSURE_GAIN_ANOMALY_BULK_CROSSING = 4.0
CATHEDRAL_EXPOSURE_GAIN_PURSUIT_EVENT = 15.0   # Act II+ pursuit event resolving on Cathedral ground (no live signal; demo hook only)
CATHEDRAL_EXPOSURE_DECAY_PER_POLL = 0.3
CATHEDRAL_EXPOSURE_GODARK_THRESHOLD = 50.0     # placeholder; --exposure-godark-threshold overrides for a cheap demo run

# --- CATHEDRAL_EXPOSURE_COMPLETION_1 (item 8): full-discovery + fall chain +
# warzone flip + priced Hutt extraction + mourning register. Every numeric
# constant here is GM tuning, same disclaimer as every constant above it --
# nothing is a ruled number, only the RULED SHAPE (A6, Card 1) is authored.
CATHEDRAL_FULL_DISCOVERY_THRESHOLD = 90.0   # must exceed the go-dark threshold; --exposure-full-discovery-threshold overrides
# The "losing battle" register -- §P discipline (observed behaviour only,
# never §GM truth): no line asserts the Cathedral is alive, explains the
# droids' mercy (ban 2), tells a Sentinel-raid-against-the-player story
# (ban 3), or describes the deep-drill response (ban 6). Checked line by
# line by cathedral_arc_lint.py (selftest_gm_cathedral_fall.py). One witnessed
# stage fires per poll once full discovery starts -- "witnessed, not
# narrated" (item 8's own spec line).
CATHEDRAL_FALL_STAGES = [
    {
        "id": "first_tremors",
        "label": "Distant tremors",
        "letterDef": "NeutralEvent",
        "letter": "Word comes in fragments: distant detonations out past "
                  "the rust plates, then silence, then more. Nobody who was "
                  "near it says exactly what they saw.",
    },
    {
        "id": "roads_empty",
        "label": "Empty roads",
        "letterDef": "NeutralEvent",
        "letter": "The droid pilgrims that once crossed toward the old "
                  "works on schedule simply stop. The road sits empty for "
                  "the first time anyone can remember.",
    },
    {
        "id": "hum_silent",
        "label": "The hum stops",
        "letterDef": "NegativeEvent",
        "letter": "For the first time anyone can recall there is no hum at "
                  "all -- not the calm drone, not the alarm, nothing. The "
                  "silence is worse than any of the bands ever were.",
    },
    {
        "id": "the_fall",
        "label": "Silence on the plates",
        "letterDef": "ThreatBig",
        "letter": "The rust plates do not answer anymore. Whatever held on "
                  "out there has stopped holding on. The planet is a "
                  "warzone again, and nobody profits from asking why.",
    },
]
# The gravship mourning register (item 8's own bullet) -- ship-adjacent
# surfaces only, kin to A1's dead-Rakatan-band receiver lore (the Utinni
# "feels" a frequency nobody else listens on); same §P discipline as the
# fall stages above -- observed ship behaviour, never an explanation of what
# it means or confirmation that anything out there was ever alive.
CATHEDRAL_MOURNING_REGISTER = [
    "The ship's comms scan a frequency it has watched for months. Nothing "
    "answers back anymore.",
    "For the first night since planetfall the gravdrive runs a half-tone "
    "flat, and no engineer aboard can find why.",
    "Something the crew never had a word for used to sit in the static. It "
    "isn't there now.",
]
CATHEDRAL_MOURNING_LABELS = [
    "Unanswered frequency",
    "Flat gravdrive",
    "Empty static",
]
# --- CATHEDRAL_MISSION_BOON_OFFERS_1 (arc §1/§3 bullet 3): the offer gate. Missions open at TOLERATED (1) and up,
# gravtech boons at VOUCHED (2) and up, each boon only while Imperial Heat is at or under its own heatCeiling (read
# from the boon's def, RUT_CathedralBoonExtension), both closed by the conduct posture a go-dark flip forces to WARY.
# Gated on the CONDUCT posture, never on effective_stage: the reveal is knowledge, not standing. Cadence numbers are
# GM tuning in game ticks, so a poll's tick step does not change how often the player is asked.
CATHEDRAL_MISSION_MIN_POSTURE = 1
CATHEDRAL_BOON_MIN_POSTURE = 2
CATHEDRAL_MISSION_OFFER_EXPIRY_TICKS = 3 * 60_000   # = the quests' expireDaysRange floor (3~4 days): lapses an offer
                                                    # no quest ever answered (the shadow case: nothing was fired)
CATHEDRAL_MISSION_OFFER_STALE_TICKS = 5 * 60_000    # a quest that IS waiting is left to the game's own expiry (up to
                                                    # 4 days); past this the row is stale and the offer lapses anyway
CATHEDRAL_MISSION_REOFFER_GAP_TICKS = 5 * 60_000    # quiet days between one request resolving and the next
CATHEDRAL_BOON_ANY_GAP_TICKS = 3 * 60_000           # never two gifts within three days, whichever they are
# A gift is the place answering the clan's conduct, not a fee for a cull: none lands within two days of a completed
# mission, so the two never arrive together and read as payment (second-model test pass, 2026-11-11).
CATHEDRAL_BOON_AFTER_COMPLETION_GAP_TICKS = 2 * 60_000
# (each boon's own re-offer interval is its def's reofferDays: the rarer the gift, the longer it waits)
# After a go-dark flip the stage machine lets posture re-climb as soon as Regard and a short clean streak allow
# (item 1's hysteresis: Regard is not erased), which on its own would reopen every favour a day or two after the
# Empire landed on Cathedral ground. Arc §6.1: "it hides from the player again". So the favours stay shut for
# this long after the flip, whatever the posture does meanwhile.
CATHEDRAL_FAVOURS_DARK_HOLD_TICKS = 10 * 60_000
CATHEDRAL_MISSION_QUEST_PREFIX = "RUT_CathedralAssailantMission_"

# CATHEDRAL_DESCENT_REVEAL_SITE_1 (arc §5, card A7): the reveal beat. The trigger set is RULED: VOUCHED conduct posture
# plus the post-restore-choice story flag (the choice itself, either answer -- "the choice itself, not its answer, is
# the maturity test"), never Regard alone, once. The blackboard opens the way down by firing the opening incident; the
# reveal flag (knowledge_revealed, stage 3) is set only when the descent quest ends in Success, i.e. when the party
# heard the address at the bottom (CathedralDescent.SpeakAddress ends it). Nothing else sets knowledge_revealed.
CATHEDRAL_REVEAL_OPENING_INCIDENT = "RUT_CathedralDescent_Opening"
CATHEDRAL_REVEAL_QUEST_ROOT = "RUT_CathedralDescent_Quest"
# The game confirms an opening by putting the descent quest on the list. If no row with that root appears within this
# long of the opening (the game refused it: the mod is off, the site mod is missing, no tile), the beat was never
# delivered and the gate re-arms. A real second quest is impossible either way: the game's once-flag refuses it.
CATHEDRAL_REVEAL_CONFIRM_TICKS = 60_000
CATHEDRAL_FAVOUR_DEFS = (
    Path(__file__).resolve().parents[2] / "RimUtinni" / "CathedralPass" / "Defs" / "QuestScriptDefs"
    / "RUT_CathedralAssailantMissions.xml",
    Path(__file__).resolve().parents[2] / "RimUtinni" / "CathedralPass" / "Defs" / "IncidentDefs"
    / "RUT_CathedralFavours.xml",
)

# --- CATHEDRAL_SURVEY_MISDIRECTION_QUEST_1 (arc §4, card A4): the Imperial survey. GM tuning, like every number here.
CATHEDRAL_SURVEY_QUEST_DEF = "RUT_CathedralSurveyMisdirection"
CATHEDRAL_SURVEY_DEFS = (
    Path(__file__).resolve().parents[2] / "RimUtinni" / "CathedralPass" / "Defs" / "QuestScriptDefs"
    / "RUT_CathedralSurveyMisdirection.xml",
    Path(__file__).resolve().parents[2] / "RimUtinni" / "CathedralPass" / "Defs" / "IncidentDefs"
    / "RUT_CathedralSurvey.xml",
)
CATHEDRAL_SURVEY_MIN_HEAT = HEAT_LOW_BAND            # the pursuit spine: a survey comes only while the Empire is looking
CATHEDRAL_SURVEY_REOFFER_GAP_TICKS = 30 * 60_000     # one survey a month at most: it is a beat, not a chore
CATHEDRAL_SURVEY_UNSEEN_LAPSE_TICKS = 3 * 60_000     # a hail that never reached the quest list (shadow mode) lapses
CATHEDRAL_SURVEY_STALE_TICKS = 4 * 60_000            # the quest ends itself in 2 days; past this its row is stale
CATHEDRAL_EXPOSURE_GAIN_SURVEY_POINTED = 20.0        # (c): §6.1's door -- the Empire told where to look, by the clan
# The answer the player gave, as the quest list shows it (RimWorld QuestState names)
CATHEDRAL_SURVEY_OUTCOMES = {"EndedSuccess": "dull_answer", "EndedFailed": "pointed_at_anomaly",
                             "EndedUnknownOutcome": "no_answer"}

HUTT_EXTRACTION_MIN_INTEREST = 20.0              # gates the offer on the fixer channel existing (kyber §4b/c)
HUTT_EXTRACTION_BASE_PRICE = 100_000.0           # silver, GM-tuning placeholder
HUTT_EXTRACTION_PRICE_DISCOUNT_PER_INTEREST = 400.0
HUTT_EXTRACTION_PRICE_DISCOUNT_PER_GOODWILL = 300.0
HUTT_EXTRACTION_PRICE_FLOOR = 20_000.0           # "for the right price" -- never free, never good


def _fall_stage_would_fire_event(stage_index):
    stage = CATHEDRAL_FALL_STAGES[stage_index]
    return {
        "type": "cathedral_fall_stage",
        "stage_id": stage["id"],
        "letter": {
            "label": stage["label"],
            "text": stage["letter"],
            "letterDef": stage["letterDef"],
        },
        "detail": "SHADOW MODE: would post a stage-transition §P letter (id=%s) -- %r -- "
                   "fired nothing." % (stage["id"], stage["letter"]),
    }


def compute_warzone_posture():
    """A6 / Card 1 RULED (owner, bench sitting 2026-09-13, via
    CATHEDRAL_ARC_OPEN_CARDS_1): 'And the mechanoids go all out hostile,
    plus all of the above.' Returns the four-part posture the card names --
    (a) GM layer + existing pursuit/raid pacing surfaces, (b) named-faction
    hostility re-alignments (scoped, reversible), (c) a harsher storyteller/
    difficulty swap, (d) mechanoid factions at large go all-out hostile.

    The named edge (item 8's own escalation clause): faction-13 conduct is
    ALSO bound, forever, by bans 2/3/6 and the ruled -75/0 goodwill
    hysteresis (no authored Sentinel-raid/pursuit story against the player,
    in any register, at any posture -- 'perimeter defense only... not
    manhunts'). This function reconciles the two rulings by SCOPE, not by
    softening either one: Card 1's 'all-out hostile' is modelled as
    faction-13's stance toward the EMPIRE -- the war the Cathedral is
    fighting and losing -- and never as a new consequence path against the
    player's own goodwill ledger. Toward the player, faction-13 stays
    exactly the vanilla hysteresis, perimeter-defense-only, same as every
    other posture. This is THIS PASS's OWN resolution, not literally
    specced by either card; it is not escalated to the owner because ban 3
    already answers the only part of Card 1 that could otherwise conflict
    (a raid/pursuit story against the player), so nothing here contradicts
    a named ruling -- flagged in the item's progress note for a sanity
    check, not blocked on.
    """
    return {
        "warzone_active": True,
        "gm_layer_and_pursuit_pacing": {
            "pursuit_pacing_multiplier": 1.5,  # GM tuning; reuses the existing surface, invents no new one
            "reuses_existing_surface": "kyber_trade_plot_spec.md §3 pursuit spine",
        },
        "faction_hostility_realignment": [
            {"faction": "Empire", "posture": "open_war_with_mechanoid_factions_at_large", "reversible": True},
            {
                "faction": CATHEDRAL_FACTION,
                "posture_toward_empire": "all_out_hostile",
                "posture_toward_player": "unchanged_vanilla_hysteresis",
                "perimeter_defense_only_toward_player": True,
                "reversible": True,
            },
        ],
        "storyteller_difficulty_swap": {
            "threat_scale_multiplier": 1.25,  # GM-tuning placeholder, not a ruled number
            "note": "harsher storyteller/difficulty swap per Card 1; which storyteller def "
                    "and by how much is a build-time GM-tuning choice, not authored here",
        },
        "mechanoid_all_out_hostile": {
            "scope": "mechanoid factions at large -- Card 1's own 'plus all of the above' "
                     "excludes no faction by name",
            "faction_13_carve_out": "toward the player only; see faction_hostility_realignment above",
        },
        "no_worldgen": True,
        "no_map_regeneration": True,
    }


def compute_hutt_extraction_offer(hutt_interest, hutt_goodwill):
    """A6 / §6.1 RULED: 'the Hutts might still be able to get the players
    offworld... for the right price.' Rides the kyber §4 fixer lane -- gated
    on Hutt Interest having crossed at least the fixer-beat threshold (kyber
    spec §4 threshold (b), the standing-buyer fixer who is 'the discovery
    channel' this extraction rides); price falls as Interest and standing
    rise (kyber §4: 'Interest is not friendship... it moves access: better
    prices'), floored so it is never free -- 'it won't feel very good.'
    Mechanism only: registering this as a RATIFIED campaign ending is
    CAMPAIGN_STORY_SITTING_1's job (item 8's own Depends-on line), not
    this function's."""
    goodwill = hutt_goodwill if hutt_goodwill is not None else 0.0
    available = hutt_interest >= HUTT_EXTRACTION_MIN_INTEREST
    price = HUTT_EXTRACTION_BASE_PRICE
    price -= HUTT_EXTRACTION_PRICE_DISCOUNT_PER_INTEREST * hutt_interest
    price -= HUTT_EXTRACTION_PRICE_DISCOUNT_PER_GOODWILL * max(0.0, goodwill)
    price = max(HUTT_EXTRACTION_PRICE_FLOOR, price)
    return {
        "extraction_available": available,
        "extraction_price_silver": round(price) if available else None,
        "hutt_interest_at_offer": round(hutt_interest, 3),
        "hutt_goodwill_at_offer": goodwill,
        "refusable": True,
        "ending_ratification_owner": "CAMPAIGN_STORY_SITTING_1",
    }


def _game_text(raw):
    """A def string as a letter shows it: RimWorld turns the two characters \\n into a line break."""
    return (raw or "").strip().replace("\\n", "\n")


def load_cathedral_offer_catalogue(paths=CATHEDRAL_FAVOUR_DEFS):
    """CATHEDRAL_MISSION_BOON_OFFERS_1: every mission and boon the blackboard can offer, with the text the player
    will read, parsed from the shipped defs so no string or heat ceiling has a second home. Missions pair each
    RUT_CathedralAssailantMission_* QuestScriptDef with the GiveQuest IncidentDef that fires it; boons are the
    IncidentDefs carrying a RUT_CathedralBoonExtension. Refuses (raises) on an empty catalogue: a blackboard that
    offers nothing because it could not read the defs must not look like one that has nothing to offer."""
    import xml.etree.ElementTree as ET
    quests, givers, boons, named = {}, {}, [], {}
    for path in paths:
        for el in ET.parse(path).getroot():
            if el.tag == "QuestScriptDef" and el.get("Name"):
                named[el.get("Name")] = el
    for path in paths:
        for el in ET.parse(path).getroot():
            name = (el.findtext("defName") or "").strip()
            if el.tag == "QuestScriptDef" and name.startswith(CATHEDRAL_MISSION_QUEST_PREFIX):
                rules = lambda tag: [li.text.split("->", 1)[1] for li in el.findall(tag + "/rulesStrings/li")]
                root, parent = el.find("root"), el.get("ParentName")
                while root is None and parent in named:   # the channel parent carries the quest and its letters
                    root, parent = named[parent].find("root"), named[parent].get("ParentName")
                if root is None:
                    raise RuntimeError("cathedral offers: quest %s has no root, own or inherited" % name)
                quests[name] = {
                    "quest_def": name,
                    "channel": el.get("ParentName"),
                    "quest_names": [_game_text(t) for t in rules("questNameRules")],
                    "quest_description": _game_text((rules("questDescriptionRules") or [""])[0]),
                    "arrival_letter": {"label": _game_text(root.findtext(".//customLetterLabel")),
                                       "text": _game_text(root.findtext(".//customLetterText"))},
                    "success_letter": {"label": _game_text(root.findtext(".//li[@Class='QuestNode_Letter']/label")),
                                       "text": _game_text(root.findtext(".//li[@Class='QuestNode_Letter']/text"))},
                }
            elif el.tag == "IncidentDef" and el.findtext("questScriptDef"):
                givers[el.findtext("questScriptDef").strip()] = (name, _game_text(el.findtext("letterLabel")))
            elif el.tag == "IncidentDef":
                ext = el.find("modExtensions/li[@Class='RimMandrake.Utinni.CathedralPass.RUT_CathedralBoonExtension']")
                if ext is None:
                    continue
                boons.append({
                    "incident_def": name,
                    "letter_label": _game_text(el.findtext("letterLabel")),
                    "letter_text": _game_text(el.findtext("letterText")),
                    "gifts": {g.tag: int(g.text) for g in ext.find("gifts")},
                    "heat_ceiling": float(ext.findtext("heatCeiling")),
                    "reoffer_ticks": int(float(ext.findtext("reofferDays")) * 60_000),
                    "quiet_ticks": int(float(ext.findtext("quietDays") or 0) * 60_000),
                })
    missions = []
    for qdef in quests:   # file order: the order requests are offered in (the channels alternate)
        if qdef not in givers:
            raise RuntimeError("cathedral offers: quest %s has no GiveQuest IncidentDef to fire it" % qdef)
        missions.append(dict(quests[qdef], incident_def=givers[qdef][0], offer_letter_label=givers[qdef][1]))
    if not missions or not boons:
        raise RuntimeError("cathedral offers: catalogue read %d missions and %d boons from %s -- refusing to run "
                           "an offer gate that can offer nothing" % (len(missions), len(boons), [str(p) for p in paths]))
    boons.sort(key=lambda b: -b["heat_ceiling"])
    return {"missions": missions, "boons": boons}


def compute_reveal_beat_gate(conduct_posture, restore_choice_made, opened, revealed, enabled=True):
    """The ruled trigger set for the reveal beat (arc §5 'Trigger discipline'), as a pure function: (may_open, reason).
    Opens only from VOUCHED posture (2) AND the post-restore-choice flag; once opened (or revealed) it never opens
    again. Regard is not an argument: it reaches this gate only through the posture, which also needs the missions."""
    if not enabled:
        return False, "descent_disabled"
    if revealed:
        return False, "already_revealed"
    if opened:
        return False, "already_opened"
    vouched = conduct_posture == 2
    if not vouched and not restore_choice_made:
        return False, "neither_vouched_nor_restore_choice"
    if not vouched:
        return False, "restore_choice_without_vouched"
    if not restore_choice_made:
        return False, "vouched_without_restore_choice"
    return True, "open"


def load_cathedral_survey_catalogue(paths=CATHEDRAL_SURVEY_DEFS):
    """CATHEDRAL_SURVEY_MISDIRECTION_QUEST_1: the survey hail the blackboard can fire and every string the player can
    read in it, parsed from the shipped defs (one home per string). Refuses (raises) on a missing piece: a blackboard
    that cannot read the defs must not look like one that has nothing to offer."""
    import xml.etree.ElementTree as ET
    out = {"quest_def": None, "incident_def": None, "hail": None, "after": {}}
    for path in paths:
        for el in ET.parse(path).getroot():
            name = (el.findtext("defName") or "").strip()
            if el.tag == "QuestScriptDef" and name == CATHEDRAL_SURVEY_QUEST_DEF:
                out["quest_def"] = name
                out["quest_names"] = [li.text.split("->", 1)[1].strip()
                                      for li in el.findall("questNameRules/rulesStrings/li")]
                for node in el.iter("li"):
                    cls = node.get("Class") or ""
                    if cls.endswith("RUT_QuestNode_SurveyHail"):
                        out["hail"] = {k: _game_text(node.findtext(k)) for k in (
                            "letterLabel", "letterText", "answerDullLabel", "answerPointedLabel", "answerSilentLabel")}
                        out["signals"] = {k: (node.findtext(k) or "").strip() for k in (
                            "outSignalDull", "outSignalPointed", "outSignalSilent")}
                    elif cls == "QuestNode_Letter":
                        out["after"][(node.findtext("inSignal") or "").strip()] = {
                            "label": _game_text(node.findtext("label")), "text": _game_text(node.findtext("text"))}
            elif el.tag == "IncidentDef" and (el.findtext("questScriptDef") or "").strip() == CATHEDRAL_SURVEY_QUEST_DEF:
                out["incident_def"] = name
    missing = [k for k in ("quest_def", "incident_def", "hail") if not out[k]]
    if missing or len(out["after"]) < 4:
        raise RuntimeError("cathedral survey: defs incomplete (missing %s, %d after-letters) in %s"
                           % (missing, len(out["after"]), [str(p) for p in paths]))
    return out


def compute_cathedral_pass_verb(conduct_posture, heat, dark_hold, full_discovery, pass_held, pass_enabled=True):
    """CATHEDRAL_MECHANOID_PASS_VERBS_1 pure gate: returns (action, reason) where action is 'GRANT', 'REVOKE', or None.
    GRANT opens at VOUCHED+ while Imperial Heat is at or under CATHEDRAL_PASS_HEAT_CEILING (item 4's boon lane),
    not in a go-dark hold and not in full discovery. REVOKE withdraws an active clan pass on stage demotion (< 2),
    go-dark hold, full discovery, or when cathedralPassEnabled is off (withdrawal only: no goodwill hit, no raid)."""
    if pass_held:
        if full_discovery:
            return "REVOKE", "full_discovery"
        if dark_hold:
            return "REVOKE", "go_dark"
        if conduct_posture < CATHEDRAL_PASS_MIN_POSTURE:
            return "REVOKE", "stage_demotion"
        if not pass_enabled:
            return "REVOKE", "pass_disabled"
        return None, "held"
    if not pass_enabled:
        return None, "pass_disabled"
    if full_discovery:
        return None, "full_discovery"
    if dark_hold:
        return None, "dark_hold"
    if conduct_posture < CATHEDRAL_PASS_MIN_POSTURE:
        return None, "stage_below_VOUCHED"
    if heat > CATHEDRAL_PASS_HEAT_CEILING:
        return None, "withheld_heat"
    return "GRANT", "vouched_low_heat"


def compute_helix_pass_revoke(knowledge_revealed, helix_pass_revoked):
    """CATHEDRAL_MECHANOID_PASS_VERBS_1 REVOKE (Helix): dormant until item 7's reveal flag (knowledge_revealed) is
    set; fires once to strip the Cathedral's silent tolerance of RUT_Jawa_AscendantHelix via a relation flip."""
    if helix_pass_revoked:
        return False, "already_revoked"
    if not knowledge_revealed:
        return False, "dormant_pre_reveal"
    return True, "reveal_flag_set"


def compute_cathedral_offer_gate(conduct_posture, heat, boons, ticks_since_sale=None):
    """The pure gate (arc §1/§3): which favours MAY be offered this poll. Missions at TOLERATED+, boons at VOUCHED+
    and each only at Heat <= its own ceiling ("when the Empire is looking, it does not act"). A go-dark flip needs
    no clause here: it forces the conduct posture to WARY on the same poll, which closes both."""
    missions_open = conduct_posture >= CATHEDRAL_MISSION_MIN_POSTURE
    boon_rows = []
    for b in boons:
        if conduct_posture < CATHEDRAL_BOON_MIN_POSTURE:
            state = "closed_stage"
        elif heat > b["heat_ceiling"]:
            state = "withheld_heat"
        elif ticks_since_sale is not None and ticks_since_sale < b.get("quiet_ticks", 0):
            # Heat decays per POLL, so at a fast poll rate it clears within hours; a quiet-days gift also waits
            # this many game days after the last kyber sale, whatever the poll rate
            state = "withheld_recent_sale"
        else:
            state = "open"
        boon_rows.append({"incident_def": b["incident_def"], "heat_ceiling": b["heat_ceiling"], "state": state})
    return missions_open, boon_rows


def quest_root(row, catalogue):
    """The root QuestScriptDef of one jawa/quest_lifecycle row: the row's own `root` (companion builds from
    CATHEDRAL_MISSION_BOON_OFFERS_1 on), else matched by the quest's generated name, which for these quests is a
    fixed string (no grammar tokens). Returns (defName or None, how)."""
    if row.get("root"):
        return row["root"], "root"
    name = (row.get("name") or "").strip().casefold()   # the game title-cases a quest's name; the rule is lower-case
    for m in catalogue["missions"]:
        if name in (n.casefold() for n in m["quest_names"]):
            return m["quest_def"], "name"
    return None, None


def _count_matched(things, defname):
    """countMatched of a list_things reply. A reply without it (tool refused / failed) is UNMEASURED, never 0:
    a false 0 reads as the whole stock being sold on that poll and bumps Heat/Regard."""
    n = things.get("countMatched") if isinstance(things, dict) else None
    if not isinstance(n, int):
        raise RuntimeError("jawa/list_things %s returned no countMatched (UNMEASURED): %r" % (defname, str(things)))
    return n


def _parse_read_paths_reply(reply):
    """Parse a jawa/read_paths reply into {(of, path): entry}. A refused or malformed reply is UNMEASURED
    (raises RuntimeError), never silently treated as absent optional mods."""
    if not isinstance(reply, dict) or reply.get("success") is not True or not isinstance(reply.get("values"), list):
        raise RuntimeError("jawa/read_paths returned no values[] (UNMEASURED): %r" % str(reply))
    entries = {}
    for row in reply["values"]:
        if isinstance(row, dict) and "of" in row and "path" in row:
            entries[(row["of"], row["path"])] = row
    return entries


def _read_path_int(entries, key, allow_negative=False):
    row = entries.get(key)
    if not isinstance(row, dict) or row.get("state") != "ok":
        return None
    val = row.get("v")
    if type(val) is int:
        out = val
    elif type(val) is float and val.is_integer():
        out = int(val)
    else:
        return None
    if not allow_negative and out < 0:
        return None
    return out


def _read_path_bool(entries, key):
    row = entries.get(key)
    if not isinstance(row, dict) or row.get("state") != "ok":
        return None
    val = row.get("v")
    return val if type(val) is bool else None


def _read_path_str(entries, key):
    row = entries.get(key)
    if not isinstance(row, dict) or row.get("state") != "ok":
        return None
    val = row.get("v")
    if isinstance(val, str) and val.strip():
        return val.strip()
    return None


def _sale_heat(delta_lost):
    """Sublinear Heat bump for a quantity apparently lost from the colony
    ledger -- kyber spec §3: 'scale with quantity, sublinearly.'"""
    if delta_lost <= 0:
        return 0.0
    return HEAT_PER_KYBER_SOLD * (delta_lost ** 0.5)


# ---------------------------------------------------------------------------
# CATHEDRAL_REGARD_BLACKBOARD_1 -- LIVE INPUT STATUS & REMAINING GAPS:
#   - manners / band-history + slow standing: WIRED via jawa/read_paths
#     reading RM_MapComponent_BiomeAttitude.{currentBand,standing,
#     standingInitialized,cachedDef} (falls back to clean_poll_proxy and
#     Mechanoid faction goodwill when off Cathedral ground or mod absent)
#   - sold-vs-crafted kyber sales: WIRED via jawa/read_paths reading
#     GameComponent_KyberTrade.state.crystalsSold from KyberTradePlot
#     (falls back to inventory diff only when KyberTradePlot is absent)
#   - Assailant-register mission completions: BUILT since
#     CATHEDRAL_MISSION_BOON_OFFERS_1 -- read off jawa/quest_lifecycle; the
#     story flag now only carries completions from before the run
#   - the misdirection-quest beat: BUILT since
#     CATHEDRAL_SURVEY_MISDIRECTION_QUEST_1 -- read off jawa/quest_lifecycle;
#     the story flag now only carries a success from before the run
#   - the reveal beat: BUILT since CATHEDRAL_DESCENT_REVEAL_SITE_1 -- read
#     off jawa/quest_lifecycle (RUT_CathedralDescent_Quest EndedSuccess);
#     deliberately NEVER computed from Regard alone
#   - STILL UNBUILT IN-GAME (honest defaults 0/False unless supplied):
#       * the §4 restore choice (origin canon §4 sentry factory -- no quest
#         exists yet; supplied via --story-flags-file)
#       * Act II+ pursuit-spine events resolving on Cathedral ground
#         (supplied via --pursuit-event-on-poll synthetic demo hook only)
# ---------------------------------------------------------------------------
def load_story_flags(path):
    defaults = {
        "assailant_mission_completions": 0,
        "restore_choice_made": False,
        "misdirection_quest_success": False,
        "reveal_beat_fired": False,
    }
    if not path:
        return defaults, False
    p = Path(path)
    if not p.exists():
        # a path that was NAMED but is missing must not read as "no flags file" (would run on defaults silently)
        raise SystemExit("gm_blackboard_shadow: --story-flags-file %s does not exist" % path)
    with open(p, encoding="utf-8") as f:
        data = json.load(f)
    defaults.update({k: v for k, v in data.items() if k in defaults})
    return defaults, True


def compute_conduct_posture(regard, clean_streak, mission_completions, previous_posture):
    """WARY(0)/TOLERATED(1)/VOUCHED(2) ONLY -- the return type is structurally
    incapable of producing 3 (REVEALED). Climb uses the higher §1 floors plus
    the manners-proxy streak / mission count; fall uses lower demote floors
    (arc §1: 'Regard loss demotes conduct-stages (2->1->0-in-posture)') --
    hysteresis margin between climb and demote floors, same shape as the
    kit's own band hysteresis. previous_posture anchors both directions so
    a single poll's regard reading cannot skip a rung."""
    # Each branch is gated on previous_posture, never on the already-updated
    # local `posture` -- gating on the local would let one poll's reading
    # satisfy a climb AND the next climb's floor at once (or a demote and the
    # next demote's floor at once), promoting/demoting two rungs in a single
    # poll. That contradicts this function's own contract above, and was
    # found doing exactly that in code review, 2026-09-17.
    posture = previous_posture
    if previous_posture == 0 and regard >= CATHEDRAL_STAGE_TOLERATED_REGARD_FLOOR \
            and clean_streak >= CATHEDRAL_REGARD_CLEAN_STREAK_TOLERATED_FLOOR:
        posture = 1
    elif previous_posture == 1 and regard >= CATHEDRAL_STAGE_VOUCHED_REGARD_FLOOR \
            and mission_completions >= CATHEDRAL_STAGE_VOUCHED_MISSIONS_REQUIRED:
        posture = 2
    elif previous_posture == 2 and regard < CATHEDRAL_STAGE_DEMOTE_VOUCHED_FLOOR:
        posture = 1
    elif previous_posture == 1 and regard < CATHEDRAL_STAGE_DEMOTE_TOLERATED_FLOOR:
        posture = 0
    return posture


class ShadowBlackboard:
    def __init__(self, log_path, orbital_timer_start=ORBITAL_TIMER_START_TICKS,
                 story_flags=None, exposure_godark_threshold=CATHEDRAL_EXPOSURE_GODARK_THRESHOLD,
                 pursuit_event_on_poll=None,
                 full_discovery_threshold=CATHEDRAL_FULL_DISCOVERY_THRESHOLD,
                 fall_enabled=True, offer_catalogue=None, missions_enabled=True, boons_enabled=True,
                 descent_enabled=True,
                 survey_enabled=True, survey_catalogue=None, pass_enabled=True):
        self.log_path = log_path
        self.heat = 0.0
        self.hutt_interest = 0.0
        self.cathedral_regard = 0.0
        self.orbital_timer_start = orbital_timer_start
        self.orbital_timer = orbital_timer_start
        self.prev_kyber_total = None
        self.prev_kyber_crystals_sold = None
        self.prev_hutt_goodwill = None
        self.prev_cathedral_goodwill = None
        self.prev_cathedral_standing = None
        self.prev_tile = None
        self.prev_cathedral_hostile = None
        self.poll_index = 0
        self.would_fire_log = []

        # CATHEDRAL_REGARD_BLACKBOARD_1
        self.story_flags = story_flags or {}
        self.story_flags_pending_applied = False  # one-time discrete beats, applied on poll 1 only
        self.clean_streak = 0
        self.attitude_band_history = []
        self.prev_anomaly_total = None
        self.anomaly_cumulative_sold_volume = 0
        self.conduct_posture = 0  # WARY -- f(Regard, goodwill, story flags); see compute_conduct_posture
        self.knowledge_revealed = bool(self.story_flags.get("reveal_beat_fired", False))
        self.exposure_pressure = 0.0
        self.exposure_godark_threshold = exposure_godark_threshold
        self.pursuit_event_on_poll = pursuit_event_on_poll
        self.go_dark_flip_count = 0
        self.over_godark = False   # the pressure stands at or over the go-dark threshold (go-dark fires on entry)

        # CATHEDRAL_EXPOSURE_COMPLETION_1 (item 8)
        if fall_enabled and full_discovery_threshold <= exposure_godark_threshold:
            raise ValueError("the full-discovery threshold (%s) must be above the go-dark threshold (%s): the place "
                             "hides before it is found (or switch the chain off: --disable-cathedral-fall)"
                             % (full_discovery_threshold, exposure_godark_threshold))
        self.fall_enabled = fall_enabled  # --disable-cathedral-fall: the completion chain never starts
        self.full_discovery_threshold = full_discovery_threshold
        self.full_discovery = False
        self.fall_stage = -1  # -1 = not started; index into CATHEDRAL_FALL_STAGES once full_discovery fires
        self.warzone_posture = None
        self.hutt_extraction_offer = None

        # CATHEDRAL_MISSION_BOON_OFFERS_1: the favours (see advance_cathedral_offers)
        self.offer_catalogue = offer_catalogue or load_cathedral_offer_catalogue()
        self.missions_enabled = missions_enabled  # mirrors the mod's cathedralMissionsEnabled setting
        self.boons_enabled = boons_enabled        # mirrors cathedralBoonsEnabled
        self.mission_rotation = 0
        self.mission_offer = None              # the request currently posted or in progress, if any
        self.mission_last_resolved_tick = None
        self.mission_quest_ids_seen = set()
        self.mission_completed_quest_ids = set()
        self.mission_completions_observed = 0
        self.mission_quests_observed_once = False
        self.mission_history_seeded = 0   # ended missions found on the first poll and left to the story flag
        self.story_flag_missions = int(self.story_flags.get("assailant_mission_completions", 0))
        self.boon_last_given_tick = {}
        self.boon_any_last_tick = None
        self.boons_given = 0
        self.last_go_dark_tick = None
        self.last_completion_tick = None
        self.last_sale_tick = None   # the last poll a kyber-family drop raised Heat
        # CATHEDRAL_DESCENT_REVEAL_SITE_1: the beat's own state. A reveal from before this run (the story flag) counts
        # as opened; the restore choice is a story flag only (the §4 site has no quest yet: mirror only).
        self.descent_enabled = descent_enabled   # mirrors the mod's cathedralDescentEnabled setting
        self.restore_choice_made = bool(self.story_flags.get("restore_choice_made", False))
        self.reveal_opened = self.knowledge_revealed
        self.reveal_opened_tick = None
        self.reveal_quest_id = None
        self.reveal_quest_state = None
        self.reveal_fired_tick = None
        self.reveal_refused_since_open = 0   # polls on which the trigger set held again after the beat was spent
        # CATHEDRAL_SURVEY_MISDIRECTION_QUEST_1: the Imperial survey (see advance_cathedral_survey)
        self.survey_catalogue = survey_catalogue or load_cathedral_survey_catalogue()
        self.survey_enabled = survey_enabled     # mirrors the mod's cathedralSurveyEnabled setting
        self.survey_offer = None                 # the hail currently fired and not yet ended, if any
        self.survey_last_resolved_tick = None
        self.survey_quest_ids_seen = set()
        self.survey_resolved = {}                # quest id -> {"outcome", "regard", "exposure"}: what was credited
        self.survey_outcome_counts = {"dull_answer": 0, "pointed_at_anomaly": 0, "no_answer": 0}
        self.survey_offers_fired = 0
        self.survey_observed_once = False
        self.survey_history_seeded = 0
        self.story_flag_misdirection = bool(self.story_flags.get("misdirection_quest_success", False))
        # CATHEDRAL_MECHANOID_PASS_VERBS_1: clan pass + Helix REVOKE verb state (see advance_cathedral_pass)
        self.pass_enabled = pass_enabled         # mirrors CathedralPassSettings.cathedralPassEnabled
        self.clan_pass_held = False
        self.clan_pass_grants = 0
        self.clan_pass_revokes = 0
        self.helix_pass_revoked = False
        self.record_extra = {}  # merged into every record before it is logged (fixture mode marks its records)

    def advance_fall_chain(self, record, would_fire, hutt_goodwill):
        """CATHEDRAL_EXPOSURE_COMPLETION_1 (item 8): one poll's step of the
        full-discovery -> witnessed fall -> completion chain. Pure state on
        self (no bridge), so selftest_gm_cathedral_fall.py drives it directly.
        With fall_enabled False the chain never starts and the record says so."""
        record["cathedral_fall_enabled"] = self.fall_enabled
        if not self.fall_enabled:
            record["full_discovery"] = False
            record["full_discovery_fired_this_poll"] = False
            record["fall_stage"] = -1
            record["fall_stage_label"] = None
            record["warzone_posture"] = None
            record["hutt_extraction_offer"] = None
            return
        # --- full discovery needs a prior go-dark flip. The first flip resets the pressure to 0.0, so a run's
        # first crossing can only hide the place; from the second crossing on, poll() lets the pressure stand and
        # climb on to this higher threshold.
        full_discovery_fired_this_poll = False
        if (not self.full_discovery and self.go_dark_flip_count >= 1
                and self.exposure_pressure >= self.full_discovery_threshold):
            full_discovery_fired_this_poll = True
            self.full_discovery = True
            self.fall_stage = 0
            would_fire.append({
                "type": "cathedral_full_discovery",
                "detail": "exposure pressure %.2f reached the full-discovery threshold "
                           "(%.2f) after at least one prior go-dark flip -- SHADOW MODE: "
                           "would begin the witnessed fall chain (item 8); the knowledge "
                           "gate is untouched (opens for nobody but the player, per arc "
                           "law); fired nothing." % (self.exposure_pressure, self.full_discovery_threshold),
            })
            would_fire.append(_fall_stage_would_fire_event(self.fall_stage))
        elif self.full_discovery and self.fall_stage < len(CATHEDRAL_FALL_STAGES) - 1:
            # one witnessed stage per poll -- "witnessed, not narrated" (item 8 spec)
            self.fall_stage += 1
            would_fire.append(_fall_stage_would_fire_event(self.fall_stage))

        record["full_discovery"] = self.full_discovery
        record["full_discovery_fired_this_poll"] = full_discovery_fired_this_poll
        record["fall_stage"] = self.fall_stage
        record["fall_stage_label"] = (
            CATHEDRAL_FALL_STAGES[self.fall_stage]["id"] if self.fall_stage >= 0 else None)

        # Completion: fires exactly once, the poll the fall chain reaches its
        # final stage -- warzone posture flip + priced Hutt extraction +
        # gravship mourning register all land together, since all three gate
        # on the same "the fall completes" event (item 8's own bullets).
        if (self.full_discovery and self.warzone_posture is None
                and self.fall_stage == len(CATHEDRAL_FALL_STAGES) - 1):
            self.warzone_posture = compute_warzone_posture()
            self.hutt_extraction_offer = compute_hutt_extraction_offer(self.hutt_interest, hutt_goodwill)
            for idx, line in enumerate(CATHEDRAL_MOURNING_REGISTER):
                would_fire.append({
                    "type": "gravship_mourning_register",
                    "line_index": idx,
                    "letter": {
                        "label": CATHEDRAL_MOURNING_LABELS[idx],
                        "text": line,
                        "letterDef": "NeutralEvent",
                    },
                    "detail": "SHADOW MODE: would post ship-adjacent §P-register text -- "
                               "%r -- fired nothing." % line,
                })
            would_fire.append({
                "type": "warzone_posture_flip",
                "detail": "SHADOW MODE: would apply the Card-1-ruled warzone posture "
                           "(pursuit pacing + faction realignment + storyteller swap + "
                           "mechanoid-all-out-hostile); faction-13's stance toward the "
                           "PLAYER stays the ruled vanilla hysteresis, never a new raid/"
                           "pursuit story (bans 2/3/6); fired nothing.",
            })
            would_fire.append({
                "type": "hutt_extraction_offer",
                "detail": "SHADOW MODE: would open the priced, refusable Hutt extraction "
                           "window (%s); ending ratification belongs to "
                           "CAMPAIGN_STORY_SITTING_1, not this blackboard; fired "
                           "nothing." % self.hutt_extraction_offer,
            })

        record["warzone_posture"] = self.warzone_posture
        record["hutt_extraction_offer"] = self.hutt_extraction_offer

    def advance_reveal_beat(self, record, would_fire, ticks, quest_rows):
        """CATHEDRAL_DESCENT_REVEAL_SITE_1: one poll of the reveal beat, after this poll's conduct posture is set and
        before effective_stage is computed. Reads the descent quest off the quest list (an ended-in-Success row is the
        reveal: the address was heard), then asks compute_reveal_beat_gate whether the way down may open. Pure state on
        self: selftest_cathedral_reveal_beat.py drives it through poll()."""
        rows = []
        for row in quest_rows or []:
            # root only, never the quest's name: a name match would be a third way to set the reveal flag
            if row.get("root") == CATHEDRAL_REVEAL_QUEST_ROOT:
                rows.append(row)
        revealed_now = False
        for row in rows:
            if not self.reveal_opened:
                # the quest exists but this run never opened it: a dev action or an earlier run. The beat is spent
                # either way (it opens once); say so rather than open a second one.
                would_fire.append({"type": "cathedral_descent_opened_elsewhere", "quest_id": row.get("id"),
                                   "detail": "a %s quest is on the list that this run did not open; the beat is "
                                             "spent and will not be opened again." % CATHEDRAL_REVEAL_QUEST_ROOT})
                self.reveal_opened = True
                self.reveal_opened_tick = ticks
            self.reveal_quest_id, self.reveal_quest_state = row.get("id"), row.get("state")
            if row.get("state") == "EndedSuccess" and not self.knowledge_revealed:
                self.knowledge_revealed = True
                self.reveal_fired_tick = ticks
                revealed_now = True
                would_fire.append({
                    "type": "cathedral_reveal_beat", "quest_id": row.get("id"),
                    "detail": "the descent quest %s ended in success: the address was heard at the bottom. The reveal "
                              "flag is set (knowledge_revealed, stage 3 REVEALED) for the player alone, once; it "
                              "never unfires. No faction-visible text changes." % row.get("id")})

        if (self.reveal_opened and not rows and not self.knowledge_revealed and self.reveal_opened_tick is not None
                and ticks - self.reveal_opened_tick >= CATHEDRAL_REVEAL_CONFIRM_TICKS):
            would_fire.append({"type": "cathedral_descent_opening_unconfirmed",
                               "detail": "no %s quest reached the list %d ticks after the opening: the game did not "
                                         "take it; the gate re-arms (the game's own once-flag still refuses a second)."
                                         % (CATHEDRAL_REVEAL_QUEST_ROOT, ticks - self.reveal_opened_tick)})
            self.reveal_opened = False
            self.reveal_opened_tick = None
        may_open, reason = compute_reveal_beat_gate(self.conduct_posture, self.restore_choice_made,
                                                    self.reveal_opened, self.knowledge_revealed, self.descent_enabled)
        if may_open:
            self.reveal_opened = True
            self.reveal_opened_tick = ticks
            would_fire.append({
                "type": "cathedral_descent_opening", "incident_def": CATHEDRAL_REVEAL_OPENING_INCIDENT,
                "quest_def": CATHEDRAL_REVEAL_QUEST_ROOT,
                "detail": "VOUCHED posture and the restore choice made: SHADOW MODE: would fire %s through "
                          "jawa/storyteller_fire (dryRun=false), once; fired nothing." % CATHEDRAL_REVEAL_OPENING_INCIDENT})
        elif reason in ("already_opened", "already_revealed") and self.conduct_posture == 2 and self.restore_choice_made:
            # the trigger set holds again after the beat was spent: a re-trigger, refused
            self.reveal_refused_since_open += 1
        record["reveal_gate"] = reason
        record["reveal_gate_inputs"] = {"conduct_posture": self.conduct_posture,
                                        "restore_choice_made": self.restore_choice_made,
                                        "descent_enabled": self.descent_enabled}
        record["reveal_opened"] = self.reveal_opened
        record["reveal_opened_tick"] = self.reveal_opened_tick
        record["reveal_quest"] = {"id": self.reveal_quest_id, "state": self.reveal_quest_state}
        record["reveal_fired_this_poll"] = revealed_now
        record["reveal_fired_tick"] = self.reveal_fired_tick
        record["reveal_retrigger_refused_polls"] = self.reveal_refused_since_open

    def observe_mission_quests(self, rows, ticks, would_fire):
        """Read the quest list (jawa/quest_lifecycle action=list) for Cathedral missions: a row newly in EndedSuccess
        is a completion (a Regard input, never a Heat one -- K2), and the posted request is tracked from offer
        through acceptance to its end. Returns this poll's completion count."""
        completed_now = 0
        mission_rows = []
        first_look = not self.mission_quests_observed_once
        self.mission_quests_observed_once = True
        for row in rows or []:
            root, how = quest_root(row, self.offer_catalogue)
            if not root or not root.startswith(CATHEDRAL_MISSION_QUEST_PREFIX):
                continue
            mission_rows.append({"id": row.get("id"), "quest_def": root, "state": row.get("state"), "matched_by": how})
            qid, state = row.get("id"), row.get("state")
            if state == "EndedSuccess" and qid not in self.mission_completed_quest_ids:
                self.mission_completed_quest_ids.add(qid)
                if first_look and self.story_flag_missions > 0:
                    # already ended when this run began, and --story-flags-file already counts the missions from
                    # before the run: one source, never both (a restart without the flag credits them here instead,
                    # rebuilding the mission share of a Regard that restarted at 0)
                    self.mission_history_seeded += 1
                else:
                    completed_now += 1
                    would_fire.append({
                        "type": "cathedral_mission_completed", "quest_id": qid, "quest_def": root,
                        "detail": "mission quest %s (%s) ended in success -- SHADOW MODE: would gain %.2f Regard; "
                                  "Imperial Heat is not an input of a completion (K2) and does not move; fired "
                                  "nothing." % (qid, root, CATHEDRAL_REGARD_GAIN_MISSION_COMPLETION)})
            offer = self.mission_offer
            if offer and offer["quest_def"] == root and qid not in offer["quest_ids_before_offer"]:
                offer["quest_id"] = qid
                if state == "Ongoing" and offer["status"] in ("posted", "withdrawn"):
                    offer["status"] = "in_progress"
                    offer["accepted_tick"] = ticks
                elif state and state.startswith("Ended"):
                    would_fire.append({"type": "cathedral_mission_resolved", "quest_id": qid, "quest_def": root,
                                       "detail": "the posted request ended %s; the next one waits %d ticks." %
                                                 (state, CATHEDRAL_MISSION_REOFFER_GAP_TICKS)})
                    self.mission_offer = None
                    self.mission_last_resolved_tick = ticks
            self.mission_quest_ids_seen.add(qid)
        self.mission_completions_observed += completed_now
        if completed_now:
            self.last_completion_tick = ticks
        return completed_now, mission_rows

    def observe_survey_quests(self, rows, ticks, would_fire):
        """CATHEDRAL_SURVEY_MISDIRECTION_QUEST_1: read the quest list for ended survey quests. Each ended one is read
        ONCE: (b) EndedSuccess = a Regard gain, (c) EndedFailed = an exposure gain, (a) EndedUnknownOutcome = nothing.
        No outcome is a Heat input (K2: protecting the place scrubs none of the Empire's suspicion of the clan).

        A reload can take back an answer the blackboard already credited (its state lives in this process, the answer
        in the save): the same quest id reads Ongoing again, or ends with a different answer. Then the credit for the
        answer the save no longer holds is taken back (Regard or exposure, the same amount), so answering (b), reloading
        and answering (c) for the silver leaves exactly (c)'s exposure, not (b)'s Regard on top.
        The FIRST look is history, not news: a survey that had already ended when this run began was answered in a
        game this process never saw. Its (b) rebuilds Regard (which restarts at 0, as the missions' history does) unless
        --story-flags-file already says so (one source, never both); its (c) adds no exposure (pressure decays, and a
        restart reset it: re-adding every old +20 at once could flip the place dark on an old save); and the month's
        gap restarts from now, so a restart never brings a hail on its first poll.
        Returns (regard_gain, exposure_gain, rows); either may be negative on a rewind."""
        regard_gain = exposure_gain = 0.0
        survey_rows = []
        first_look = not self.survey_observed_once
        self.survey_observed_once = True
        names = {n.casefold() for n in self.survey_catalogue.get("quest_names", [])}
        for row in rows or []:
            # the row's `root`, or (a companion build without `root`) the quest's fixed name, as quest_root does
            if row.get("root") != CATHEDRAL_SURVEY_QUEST_DEF and not (
                    not row.get("root") and (row.get("name") or "").strip().casefold() in names):
                continue
            qid, state = row.get("id"), row.get("state")
            survey_rows.append({"id": qid, "state": state, "simulated": bool(row.get("simulated"))})
            offer = self.survey_offer
            if offer and offer["quest_id"] is None and qid not in offer["quest_ids_before_offer"]:
                offer["quest_id"], offer["status"] = qid, "hailing"
            self.survey_quest_ids_seen.add(qid)
            ended = (state or "").startswith("Ended")
            outcome = CATHEDRAL_SURVEY_OUTCOMES.get(state)
            if qid in self.survey_resolved:
                prior = self.survey_resolved[qid]["outcome"]
                if ended and outcome == prior:
                    continue   # already read
                # the save no longer holds the answer that was credited: a reload rewound it (or changed it)
                dr, de = self._reverse_survey_credit(qid, state, would_fire)
                regard_gain, exposure_gain = regard_gain + dr, exposure_gain + de
                if not ended:
                    if self.survey_offer is None:   # the hail is out again in the reloaded game: track it, fire no second
                        self.survey_offer = {"fired_tick": ticks, "quest_id": qid, "status": "hailing",
                                             "quest_ids_before_offer": []}
                    continue
            elif not ended:
                continue
            credit = self.survey_resolved[qid] = {"outcome": outcome, "regard": 0.0, "exposure": 0.0}
            if offer and offer["quest_id"] == qid:
                self.survey_offer, self.survey_last_resolved_tick = None, ticks
            if first_look and outcome is not None:
                self.survey_last_resolved_tick = ticks   # the month's gap restarts from this run's first look
                if outcome != "dull_answer" or self.story_flag_misdirection:
                    # history: an old (c) is not new exposure, an old (a) moved nothing, and a set story flag already
                    # credits the old (b)s -- one source, never both
                    self.survey_history_seeded += 1
                    would_fire.append({"type": "cathedral_survey_history", "quest_id": qid, "outcome": outcome,
                                       "detail": "survey quest %s ended (%s) before this run: history, nothing "
                                                 "credited now." % (qid, outcome)})
                    continue
            if outcome is None:
                would_fire.append({"type": "cathedral_survey_resolved", "quest_id": qid, "outcome": state,
                                   "detail": "survey quest %s ended %s: not an answer the clan gave; nothing moves."
                                             % (qid, state)})
                continue
            self.survey_outcome_counts[outcome] += 1
            credit["counted"] = True
            if outcome == "dull_answer":
                credit["regard"] = CATHEDRAL_REGARD_GAIN_MISDIRECTION_SUCCESS
                regard_gain += CATHEDRAL_REGARD_GAIN_MISDIRECTION_SUCCESS
                detail = ("(b) the clan gave the surveyors the guild's dull answer -- SHADOW MODE: would gain %.2f "
                          "Regard; Imperial Heat is not an input of the answer (K2) and does not move; fired nothing."
                          % CATHEDRAL_REGARD_GAIN_MISDIRECTION_SUCCESS)
            elif outcome == "pointed_at_anomaly":
                credit["exposure"] = CATHEDRAL_EXPOSURE_GAIN_SURVEY_POINTED
                exposure_gain += CATHEDRAL_EXPOSURE_GAIN_SURVEY_POINTED
                detail = ("(c) the clan pointed the surveyors at the plates -- SHADOW MODE: would raise exposure "
                          "pressure by %.2f (§6.1); Regard and Heat are not inputs of it; fired nothing."
                          % CATHEDRAL_EXPOSURE_GAIN_SURVEY_POINTED)
            else:
                detail = "(a) the hail went unanswered -- nothing moves: not Regard, not exposure, not Heat."
            would_fire.append({"type": "cathedral_survey_answered", "quest_id": qid, "state": state,
                               "outcome": outcome, "simulated": bool(row.get("simulated")), "detail": detail})
        # RimWorld never drops an ended quest from the list (only a debug action or a subquest generator removes one),
        # so a credited survey that is gone from it means the game was reloaded from before it was fired.
        listed = {r["id"] for r in survey_rows}
        for qid in [q for q in self.survey_resolved if q not in listed]:
            dr, de = self._reverse_survey_credit(qid, None, would_fire)
            regard_gain, exposure_gain = regard_gain + dr, exposure_gain + de
        return regard_gain, exposure_gain, survey_rows

    def _reverse_survey_credit(self, qid, now_state, would_fire):
        """Take back what a survey answer was credited, because the save no longer holds that answer (now_state: the
        quest's state now, None when it is gone from the list). Returns the (regard, exposure) deltas."""
        credit = self.survey_resolved.pop(qid)
        prior, dr, de = credit["outcome"], -credit["regard"], -credit["exposure"]   # only what was really credited
        if credit.get("counted"):
            self.survey_outcome_counts[prior] -= 1
        would_fire.append({"type": "cathedral_survey_rewound", "quest_id": qid, "was": prior, "now": now_state,
                           "regard_reversed": dr, "exposure_reversed": de,
                           "detail": "survey quest %s was read as %s and now reads %s: a reload took that answer back, "
                                     "so its credit is reversed -- SHADOW MODE: fired nothing."
                                     % (qid, prior, now_state or "absent (reloaded from before it)")})
        return dr, de

    def advance_cathedral_survey(self, record, would_fire, ticks, cathedral_ground):
        """CATHEDRAL_SURVEY_MISDIRECTION_QUEST_1: one poll of the survey's trigger, after the stage machine and the
        fall chain. It fires (shadow: would fire) the survey hail when the clan is on Cathedral ground, Imperial Heat
        is at or over CATHEDRAL_SURVEY_MIN_HEAT (the Empire is looking: the pursuit spine), the Empire has not already
        found the place (full discovery), no hail is out, and the last one resolved at least a month ago. Pure state
        on self (no bridge)."""
        offer = self.survey_offer
        if offer and ticks - offer["fired_tick"] >= (
                CATHEDRAL_SURVEY_UNSEEN_LAPSE_TICKS if offer["quest_id"] is None else CATHEDRAL_SURVEY_STALE_TICKS):
            would_fire.append({"type": "cathedral_survey_lapsed", "quest_id": offer["quest_id"],
                               "detail": "the survey hail %s; it is dropped from tracking after %d ticks." % (
                                   "never reached the quest list" if offer["quest_id"] is None
                                   else "quest never ended", ticks - offer["fired_tick"])})
            self.survey_offer, self.survey_last_resolved_tick = None, ticks
            offer = None
        if not self.survey_enabled:
            closed = "survey_disabled"
        elif self.full_discovery:
            closed = "full_discovery"
        elif not cathedral_ground:
            closed = "not_on_cathedral_ground"
        elif self.heat < CATHEDRAL_SURVEY_MIN_HEAT:
            closed = "heat_below_pursuit_band"
        elif offer is not None:
            closed = "hail_already_out"
        elif (self.survey_last_resolved_tick is not None
              and ticks - self.survey_last_resolved_tick < CATHEDRAL_SURVEY_REOFFER_GAP_TICKS):
            closed = "waiting_reoffer_gap"
        else:
            closed = None
        if closed is None:
            cat = self.survey_catalogue
            self.survey_offer = {"fired_tick": ticks, "quest_id": None, "status": "fired",
                                 "quest_ids_before_offer": sorted(self.survey_quest_ids_seen)}
            self.survey_offers_fired += 1
            would_fire.append({
                "type": "cathedral_survey_offer", "incident_def": cat["incident_def"], "quest_def": cat["quest_def"],
                "heat_at_offer": round(self.heat, 3), "pursuit_band": CATHEDRAL_SURVEY_MIN_HEAT,
                "letter": dict(cat["hail"]),
                "detail": "the clan is on Cathedral ground and Imperial Heat %.2f >= %.2f (the Empire is looking) -- "
                          "SHADOW MODE: would fire %s through jawa/storyteller_fire (dryRun=false); fired nothing."
                          % (self.heat, CATHEDRAL_SURVEY_MIN_HEAT, cat["incident_def"])})
        cur = self.survey_offer
        record["cathedral_survey"] = {
            "open": closed is None, "closed_reason": closed, "imperial_heat": round(self.heat, 3),
            "current": None if cur is None else {k: cur[k] for k in ("status", "fired_tick", "quest_id")},
            "outcomes_so_far": dict(self.survey_outcome_counts),
            "text_source": "shipped defs (fallback text); the survey path calls no LLM",
        }

    def advance_cathedral_offers(self, record, would_fire, ticks, go_dark_fired):
        """CATHEDRAL_MISSION_BOON_OFFERS_1: one poll of the favours, after the stage machine and the go-dark flip
        have set this poll's conduct posture. Posts at most one request at a time (alternating the enclave and
        Utinni channels), withdraws a posted request the moment missions close, lets an ignored one lapse at the
        quests' own expiry, and leaves at most one gravtech gift a day among the boons whose Heat ceiling is
        clear. Pure state on self (no bridge): selftest_rustcathedral_offers.py drives it through poll()."""
        cat = self.offer_catalogue
        if go_dark_fired:
            self.last_go_dark_tick = ticks
        dark_hold = self.last_go_dark_tick is not None and ticks - self.last_go_dark_tick < CATHEDRAL_FAVOURS_DARK_HOLD_TICKS
        since_sale = None if self.last_sale_tick is None else ticks - self.last_sale_tick
        missions_open, boon_rows = compute_cathedral_offer_gate(self.conduct_posture, self.heat, cat["boons"], since_sale)
        if go_dark_fired:
            closed_reason = "go_dark"
        elif dark_hold:
            closed_reason = "dark_hold"
        elif not self.missions_enabled:
            closed_reason = "missions_disabled"
        else:
            closed_reason = None if missions_open else "stage_below_TOLERATED"
        missions_open = missions_open and self.missions_enabled and not dark_hold

        offer = self.mission_offer
        if offer and offer["status"] == "posted" and not missions_open:
            # The blackboard cannot end a quest (read-only). If the request reached the quest list, the live firer
            # ends it (jawa/quest_lifecycle action=end, no letter) and this offer is kept, as "withdrawn", until the
            # list shows it ended: a player who accepts it first is still tracked as in progress, so no second
            # request overlaps it (QuestUnique would refuse one anyway) and its completion is still read.
            qid = offer["quest_id"]
            bridge_call = (
                {
                    "tool": "jawa/quest_lifecycle",
                    "params": {
                        "action": "end",
                        "questId": qid,
                        "outcome": "unknown",
                        "sendLetter": False,
                        "playSound": False,
                    },
                }
                if qid is not None
                else None
            )
            would_fire.append({"type": "cathedral_mission_offer_withdrawn", "quest_def": offer["quest_def"],
                               "quest_id": qid, "reason": closed_reason,
                               "bridge_call": bridge_call,
                               "detail": "missions closed (%s) while %s was on offer -- SHADOW MODE: %s; no letter "
                                         "(the request simply is not repeated); fired nothing." % (
                                             closed_reason, offer["quest_def"],
                                             "would end quest %s via jawa/quest_lifecycle action=end "
                                             "outcome=unknown sendLetter=false playSound=false" % qid
                                             if qid is not None else
                                             "never reached the quest list, so the offer just lapses")})
            if qid is None:
                self.mission_offer, self.mission_last_resolved_tick = None, ticks
            else:
                offer["status"], offer["withdrawn_tick"] = "withdrawn", ticks
        elif offer and offer["status"] == "withdrawn" and ticks - offer["withdrawn_tick"] >= CATHEDRAL_MISSION_OFFER_STALE_TICKS:
            self.mission_offer, self.mission_last_resolved_tick = None, ticks   # its quest row never ended: stale
        elif offer and offer["status"] == "posted" and ticks - offer["posted_tick"] >= (
                CATHEDRAL_MISSION_OFFER_EXPIRY_TICKS if offer["quest_id"] is None else CATHEDRAL_MISSION_OFFER_STALE_TICKS):
            would_fire.append({"type": "cathedral_mission_offer_lapsed", "quest_def": offer["quest_def"],
                               "detail": "the request went unanswered for %d ticks and lapses (the quest's own "
                                         "expiry); fired nothing." % (ticks - offer["posted_tick"])})
            self.mission_offer, self.mission_last_resolved_tick = None, ticks

        if (missions_open and self.mission_offer is None and (self.mission_last_resolved_tick is None
                or ticks - self.mission_last_resolved_tick >= CATHEDRAL_MISSION_REOFFER_GAP_TICKS)):
            m = cat["missions"][self.mission_rotation % len(cat["missions"])]
            self.mission_rotation += 1
            self.mission_offer = {"quest_def": m["quest_def"], "incident_def": m["incident_def"], "posted_tick": ticks,
                                  "status": "posted", "quest_id": None,
                                  "quest_ids_before_offer": sorted(self.mission_quest_ids_seen)}
            would_fire.append({
                "type": "cathedral_mission_offer", "incident_def": m["incident_def"], "quest_def": m["quest_def"],
                "letter": {"label": m["offer_letter_label"], "quest_name": m["quest_names"][0],
                           "text": m["quest_description"]},
                "bridge_call": {
                    "tool": "jawa/storyteller_fire",
                    "params": {"incidentDef": m["incident_def"], "dryRun": False},
                },
                "detail": "SHADOW MODE: would fire %s through jawa/storyteller_fire (dryRun=false); fired nothing."
                          % m["incident_def"]})

        given = None
        for row in boon_rows:
            boon = next(b for b in cat["boons"] if b["incident_def"] == row["incident_def"])
            last = self.boon_last_given_tick.get(row["incident_def"])
            row["next_eligible_tick"] = None if last is None else last + boon["reoffer_ticks"]
            if dark_hold:
                row["state"] = "closed_go_dark"
            elif not self.boons_enabled and row["state"] == "open":
                row["state"] = "boons_disabled"
            if row["state"] != "open" or given is not None:
                continue
            if last is not None and ticks - last < boon["reoffer_ticks"]:
                continue
            if self.boon_any_last_tick is not None and ticks - self.boon_any_last_tick < CATHEDRAL_BOON_ANY_GAP_TICKS:
                continue
            if (self.last_completion_tick is not None
                    and ticks - self.last_completion_tick < CATHEDRAL_BOON_AFTER_COMPLETION_GAP_TICKS):
                row["state_note"] = "waiting: a mission ended within two days"
                continue
            given = boon
            self.boon_last_given_tick[boon["incident_def"]] = ticks
            self.boon_any_last_tick = ticks
            self.boons_given += 1
            row["given_this_poll"] = True
            would_fire.append({
                "type": "cathedral_boon_offer", "incident_def": boon["incident_def"], "gifts": boon["gifts"],
                "heat_at_offer": round(self.heat, 3), "heat_ceiling": boon["heat_ceiling"],
                "letter": {"label": boon["letter_label"], "text": boon["letter_text"]},
                "bridge_call": {
                    "tool": "jawa/storyteller_fire",
                    "params": {"incidentDef": boon["incident_def"], "dryRun": False},
                },
                "detail": "SHADOW MODE: would fire %s through jawa/storyteller_fire (dryRun=false); fired nothing."
                          % boon["incident_def"]})

        offer = self.mission_offer
        record["cathedral_offers"] = {
            "imperial_heat": round(self.heat, 3),
            "conduct_posture": CATHEDRAL_STAGE_LABELS[self.conduct_posture],
            "dark_hold_until_tick": (self.last_go_dark_tick + CATHEDRAL_FAVOURS_DARK_HOLD_TICKS) if dark_hold else None,
            "missions": {"open": missions_open, "closed_reason": closed_reason,
                         "current": None if offer is None else {k: offer[k] for k in
                                                                ("quest_def", "status", "posted_tick", "quest_id")}},
            "boons": boon_rows,
            "text_source": "shipped defs (fallback text); the offer path calls no LLM",
        }

    def advance_cathedral_pass(self, record, would_fire, ticks, go_dark_fired):
        """CATHEDRAL_MECHANOID_PASS_VERBS_1: one poll of the mechanoid-pass verbs, after offers and fall chain.
        Emits shadow-mode would_fire events carrying the exact bridge call payloads for cathedral_pass_verbs.py
        (jawa/static_call on CathedralPass.GrantToClan / RevokeFromAll, and jawa/faction_relations_set for
        Mechanoid <-> RUT_Jawa_AscendantHelix). Read-only here: fires nothing and never touches the War Lab."""
        dark_hold = go_dark_fired or (
            self.last_go_dark_tick is not None and ticks - self.last_go_dark_tick < CATHEDRAL_FAVOURS_DARK_HOLD_TICKS
        )
        action, reason = compute_cathedral_pass_verb(
            self.conduct_posture, self.heat, dark_hold, self.full_discovery,
            self.clan_pass_held, self.pass_enabled,
        )
        if action == "GRANT":
            self.clan_pass_held = True
            self.clan_pass_grants += 1
            would_fire.append({
                "type": "cathedral_pass_grant",
                "verb": "GRANT",
                "target": "clan",
                "reason": reason,
                "heat_at_grant": round(self.heat, 3),
                "heat_ceiling": CATHEDRAL_PASS_HEAT_CEILING,
                "scope": {
                    "faction": CATHEDRAL_FACTION,
                    "biomes": list(CATHEDRAL_PASS_BIOMES),
                    "war_lab_affected": False,
                },
                "bridge_call": {
                    "tool": "jawa/static_call",
                    "params": {"type": CATHEDRAL_PASS_CLASS, "method": "GrantToClan", "args": ""},
                },
                "detail": "VOUCHED posture and Heat %.2f <= %.2f -- SHADOW MODE: would call %s.GrantToClan() via "
                          "jawa/static_call (faction-13 on RM_RustCathedral only; War Lab untouched); fired nothing."
                          % (self.heat, CATHEDRAL_PASS_HEAT_CEILING, CATHEDRAL_PASS_CLASS),
            })
        elif action == "REVOKE":
            self.clan_pass_held = False
            self.clan_pass_revokes += 1
            would_fire.append({
                "type": "cathedral_pass_revoke",
                "verb": "REVOKE",
                "target": "clan",
                "reason": reason,
                "no_manhunt_or_raid": True,
                "goodwill_unchanged": True,
                "war_lab_affected": False,
                "bridge_call": {
                    "tool": "jawa/static_call",
                    "params": {"type": CATHEDRAL_PASS_CLASS, "method": "RevokeFromAll", "args": ""},
                },
                "detail": "clan pass revoked (%s) -- SHADOW MODE: would call %s.RevokeFromAll() via jawa/static_call "
                          "(vanilla hostility returns; no goodwill hit, no raid or manhunt); fired nothing."
                          % (reason, CATHEDRAL_PASS_CLASS),
            })

        revoke_helix, helix_reason = compute_helix_pass_revoke(self.knowledge_revealed, self.helix_pass_revoked)
        if revoke_helix:
            self.helix_pass_revoked = True
            would_fire.append({
                "type": "cathedral_helix_pass_revoke",
                "verb": "REVOKE",
                "target": HELIX_FACTION,
                "reason": helix_reason,
                "player_goodwill_unchanged": True,
                "war_lab_affected": False,
                "bridge_call": {
                    "tool": "jawa/faction_relations_set",
                    "params": {
                        "faction": CATHEDRAL_FACTION,
                        "other": HELIX_FACTION,
                        "kind": "Hostile",
                        "dryRun": False,
                    },
                },
                "detail": "reveal flag set (knowledge_revealed=True) -- SHADOW MODE: would flip %s <-> %s to Hostile "
                          "via jawa/faction_relations_set (once; player goodwill and War Lab untouched); fired nothing."
                          % (CATHEDRAL_FACTION, HELIX_FACTION),
            })

        record["cathedral_pass"] = {
            "pass_enabled": self.pass_enabled,
            "clan_pass_held": self.clan_pass_held,
            "clan_action_this_poll": action,
            "clan_gate_reason": reason,
            "heat_ceiling": CATHEDRAL_PASS_HEAT_CEILING,
            "helix_pass_revoked": self.helix_pass_revoked,
            "helix_revoke_this_poll": revoke_helix,
            "helix_gate_reason": helix_reason,
            "war_lab_affected": False,
        }

    def poll(self, rb):
        self.poll_index += 1
        game_info = safe_call(rb, "rimworld/get_game_info")
        map_info = safe_call(rb, "jawa/map_info")
        factions = safe_call(rb, "jawa/list_factions", {"includeHidden": True})
        fac_rows = factions.get("factions", factions)
        fac_by_def = {f.get("defName"): f for f in fac_rows if isinstance(f, dict)}

        hutt = fac_by_def.get(HUTT_CARTEL_FACTION, {})
        hutt_goodwill = hutt.get("goodwill")
        cathedral = fac_by_def.get(CATHEDRAL_FACTION, {})
        cathedral_goodwill = cathedral.get("goodwill")
        cathedral_hostile = cathedral.get("hostile")

        kyber_total = 0
        kyber_per_def = {}
        for defname in KYBER_FAMILY_DEFNAMES:
            things = safe_call(rb, "jawa/list_things", {"defName": defname})
            n = _count_matched(things, defname)
            kyber_per_def[defname] = n
            kyber_total += n

        biome = map_info.get("mapBiome") or map_info.get("tileInfo", {}).get("biome")
        dark_tile = biome in DARK_BIOMES

        # --- Cathedral-ground presence: best-effort proxy only. No Cathedral
        # tile/landmark id is authored/documented yet (checked: the_rust_
        # cathedral.md and worldbuilding/ carry no tile number), so this
        # input degrades honestly to "unknown / not detected" rather than
        # guessing. Flagged as a real gap for the live-injection build, not
        # papered over here.
        settlement_label = (map_info.get("mapParent") or {}).get("label", "")
        cathedral_ground = "cathedral" in settlement_label.lower() or "cathedral" in str(biome).lower()
        cathedral_ground_confidence = "heuristic-label-match" if cathedral_ground else "no-marker-found"

        # --- CATHEDRAL_REGARD_BLACKBOARD_1: anomaly (eel-catch) counts,
        # same delta-lost trick as kyber, same sold-vs-crafted caveat (a drop
        # could be a sale OR a crafting/consumption event -- no bridge tool
        # distinguishes them, per the kyber spec's own build note, §2).
        anomaly_total = 0
        anomaly_per_def = {}
        for defname in ANOMALY_DEFNAMES:
            things = safe_call(rb, "jawa/list_things", {"defName": defname})
            n = _count_matched(things, defname)
            anomaly_per_def[defname] = n
            anomaly_total += n

        # --- Corroborating evidence only (does NOT gate the math below): was
        # a trade partner even present on the map this poll? read-only "in
        # effect" per jawa/trade_price_probe's own header. "No trader pawn
        # found" is the tool's own success:false result, not a transport
        # error (rimbridge_client's `check` param guards unknown ARGUMENTS,
        # not a tool's own success flag) -- so this returns normally either way.
        trader_probe = safe_call(rb, "jawa/trade_price_probe", {})
        trader_pawn_present = bool(trader_probe.get("success"))
        trader_probe_reason = trader_probe.get("error") or trader_probe.get("reason") or None

        # CATHEDRAL_MISSION_BOON_OFFERS_1: the quest list (read-only: action='list' is enforced in safe_call). A
        # reply without a quests list is UNMEASURED, never "no quests": a false empty list would lapse a request
        # the player had accepted.
        quest_reply = safe_call(rb, "jawa/quest_lifecycle", {"action": "list"})
        quest_rows = quest_reply.get("quests") if isinstance(quest_reply, dict) else None
        if not isinstance(quest_rows, list):
            raise RuntimeError("jawa/quest_lifecycle list returned no quests[] (UNMEASURED): %r" % str(quest_reply))

        # CATHEDRAL_REGARD_BLACKBOARD_1: one read-only jawa/read_paths batch reading
        # GameComponent_KyberTrade.state.crystalsSold (sold-vs-crafted) and
        # RM_MapComponent_BiomeAttitude.{currentBand,standing,standingInitialized,cachedDef}
        # (manners band history + Cathedral slow standing ledger). Absent optional mods report
        # per-path state="unbound" and degrade honestly to fallback inputs below.
        read_entries = _parse_read_paths_reply(
            safe_call(rb, "jawa/read_paths", {"reads": json.dumps(BLACKBOARD_READ_PATHS)})
        )
        kyber_crystals_sold = _read_path_int(read_entries, KYBER_TRADE_CRYSTALS_SOLD_PATH, allow_negative=False)
        attitude_def = _read_path_str(read_entries, ATTITUDE_CACHED_DEF_PATH)
        attitude_raw_band = _read_path_int(read_entries, ATTITUDE_CURRENT_BAND_PATH, allow_negative=False)
        attitude_standing_init = _read_path_bool(read_entries, ATTITUDE_STANDING_INIT_PATH)
        attitude_standing_raw = _read_path_int(read_entries, ATTITUDE_STANDING_PATH, allow_negative=True)
        # RM_MapComponent_BiomeAttitude scribes currentBand (-1 off-biome, >=0 once bound) and
        # standingInitialized (false off-biome, true once bound), whereas cachedDef is NOT scribed
        # and stays null until the first MapComponentTick after load. Gate on currentBand >= 0 and
        # standingInitialized == True so poll 1 right after loading a Cathedral save reads live
        # values immediately while non-Cathedral maps (currentBand == -1, standingInitialized == false)
        # still degrade cleanly to None.
        attitude_band = attitude_raw_band
        cathedral_standing = attitude_standing_raw if attitude_standing_init is True else None
        current_tile = map_info.get("tile")

        record = {
            "poll": self.poll_index,
            "ticksGame": game_info.get("ticksGame"),
            "tile": current_tile,
            "mapBiome": biome,
            "settlement": settlement_label,
            "kyber_family_counts": kyber_per_def,
            "kyber_family_total": kyber_total,
            "hutt_goodwill": hutt_goodwill,
            "cathedral_goodwill": cathedral_goodwill,
            "cathedral_standing": cathedral_standing,
            "cathedral_attitude_def": attitude_def,
            "cathedral_hostile": cathedral_hostile,
            "dark_tile": dark_tile,
            "cathedral_ground_presence": cathedral_ground,
            "cathedral_ground_confidence": cathedral_ground_confidence,
            "anomaly_family_counts": anomaly_per_def,
            "anomaly_family_total": anomaly_total,
            "trader_pawn_present_this_poll": trader_pawn_present,
            "trader_probe_reason": trader_probe_reason,
        }

        # Re-baseline per-map counters on map tile changes: jawa/list_things and
        # RM_MapComponent_BiomeAttitude.standing read Find.CurrentMap, so switching
        # maps must never emit bogus cross-map inventory or standing deltas.
        if self.prev_tile is not None and current_tile != self.prev_tile:
            self.prev_kyber_total = None
            self.prev_anomaly_total = None
            self.prev_cathedral_standing = None

        # --- Heat: prefer GameComponent_KyberTrade.state.crystalsSold (TradeDeal.TryExecute hook in
        # KyberTradePlot, built 2026-11-11) when present so crafting consumption, theft, gifts, and
        # Rebellion donations move zero sale counters (A3). When KyberTradePlot is absent (unbound),
        # degrade honestly to the inventory count-diff fallback.
        inventory_delta_lost = 0
        if self.prev_kyber_total is not None:
            inventory_delta_lost = max(0, self.prev_kyber_total - kyber_total)
        if kyber_crystals_sold is not None:
            kyber_sale_source = "trade_ledger"
            delta_lost = (
                max(0, kyber_crystals_sold - self.prev_kyber_crystals_sold)
                if self.prev_kyber_crystals_sold is not None
                else 0
            )
        else:
            kyber_sale_source = "inventory_diff_fallback"
            delta_lost = inventory_delta_lost
        sale_heat = _sale_heat(delta_lost)
        self.heat = max(0.0, self.heat - HEAT_DECAY_PER_POLL + sale_heat)
        record["kyber_sale_source"] = kyber_sale_source
        record["kyber_crystals_sold_total"] = kyber_crystals_sold
        record["kyber_inventory_delta_lost"] = inventory_delta_lost
        record["kyber_delta_lost"] = delta_lost
        if delta_lost > 0:
            self.last_sale_tick = game_info.get("ticksGame") or 0
        record["heat_bump_this_poll"] = sale_heat
        record["heat_after"] = round(self.heat, 3)

        # --- Hutt Interest: fed by kyber sales to any buyer (word gets
        # around) -- same delta_lost signal.
        hutt_bump = HUTT_INTEREST_PER_KYBER_SOLD * delta_lost
        self.hutt_interest = max(0.0, self.hutt_interest - HUTT_INTEREST_DECAY_PER_POLL + hutt_bump)
        record["hutt_interest_bump_this_poll"] = hutt_bump
        record["hutt_interest_after"] = round(self.hutt_interest, 3)

        # --- Cathedral Regard: kyber/mindstone sales cost Regard always
        # (origin canon §5 C2, cathedral spec §2 "Down"); Heat near Cathedral
        # ground costs or credits Regard depending on band; drifts toward
        # zero absent signal (no drift-to-baseline was ruled OUT for the
        # satiation vector specifically -- Regard is a different number and
        # a slow pull toward neutral is a deliberate, documented shadow-mode
        # choice, not a copy of that ruling). Computed ONCE, in the
        # consolidated §2 fold below (CATHEDRAL_REGARD_BLACKBOARD_1) -- this
        # used to be a separate mini-computation applied here AND folded again
        # into the larger one below, which double-applied the kyber-sale loss,
        # the heat-near-Cathedral term and the decay-toward-zero term every
        # poll (found and fixed in code review, 2026-09-17).

        # --- Orbital-detection timer: drains faster at high Heat, pauses on
        # a dark tile (build_plan.md's "dark-tile pause"), never drains
        # below zero (a would-fire event logs and resets it for continued
        # observation instead of stopping the run).
        would_fire = []
        if dark_tile:
            drain = 0
            record["orbital_timer_paused_reason"] = "dark_tile"
        elif self.heat >= HEAT_HIGH_BAND:
            drain = ORBITAL_TIMER_DRAIN_PER_POLL_HIGH_HEAT
        else:
            drain = ORBITAL_TIMER_DRAIN_PER_POLL_LOW_HEAT
        self.orbital_timer -= drain
        if self.orbital_timer <= 0:
            would_fire.append({
                "type": "orbital_detection",
                "detail": "orbital-detection timer reached zero -- SHADOW MODE: "
                           "logged only, nothing fired, no incident queued.",
            })
            self.orbital_timer = self.orbital_timer_start
        record["orbital_timer_drain_this_poll"] = drain
        record["orbital_timer_after"] = self.orbital_timer

        if delta_lost > 0:
            would_fire.append({
                "type": "heat_bump",
                "detail": "kyber-family count dropped by %d -- SHADOW MODE: "
                           "would raise Heat by %.2f and Hutt Interest by %.2f; "
                           "fired nothing." % (delta_lost, sale_heat, hutt_bump),
            })

        # =====================================================================
        # CATHEDRAL_REGARD_BLACKBOARD_1: Regard §2 additions, the stage
        # machine (§1), and exposure pressure (§6.1). Everything above this
        # block (Heat, Hutt Interest, the two-input cathedral_regard delta) is
        # M4's own territory, untouched.
        # =====================================================================

        # --- anomaly (eel-catch) volume, cumulative and monotonic --
        # A5: "occasional curiosities are safe with any buyer; selling IN
        # BULK is what draws eyes" -- so this is a running total that only
        # ever grows, and only CROSSING a bulk threshold moves Regard/
        # exposure, never the raw per-poll drop.
        anomaly_delta_lost = 0
        if self.prev_anomaly_total is not None:
            anomaly_delta_lost = max(0, self.prev_anomaly_total - anomaly_total)
        prev_cumulative = self.anomaly_cumulative_sold_volume
        self.anomaly_cumulative_sold_volume += anomaly_delta_lost
        prev_crossings = prev_cumulative // CATHEDRAL_ANOMALY_BULK_VOLUME_THRESHOLD
        new_crossings = self.anomaly_cumulative_sold_volume // CATHEDRAL_ANOMALY_BULK_VOLUME_THRESHOLD
        anomaly_bulk_crossings_this_poll = int(new_crossings - prev_crossings)
        record["anomaly_delta_lost"] = anomaly_delta_lost
        record["anomaly_cumulative_sold_volume"] = self.anomaly_cumulative_sold_volume
        record["anomaly_bulk_crossings_this_poll"] = anomaly_bulk_crossings_this_poll
        if anomaly_bulk_crossings_this_poll > 0:
            would_fire.append({
                "type": "anomaly_bulk_exposure",
                "detail": "cumulative eel-catch sold volume crossed a bulk "
                           "threshold (%d) %d time(s) -- SHADOW MODE: would cost Regard "
                           "and raise exposure pressure; fired nothing." %
                           (CATHEDRAL_ANOMALY_BULK_VOLUME_THRESHOLD, anomaly_bulk_crossings_this_poll),
            })

        # --- sacrilege mirror: prefer RM_MapComponent_BiomeAttitude.standing
        # (RUSTCATHEDRAL_GOODWILL_FLOOR_1: vanilla Mechanoid is permanentEnemy
        # so its faction goodwill never moves; worst-band drain, eel fishing,
        # drill response, and worn-bit sacrilege all move BiomeAttitude.standing).
        # Per-map prev_cathedral_standing is re-baselined above on map tile changes.
        # Fall back to Mechanoid faction goodwill when standing is absent.
        cathedral_goodwill_delta = None
        if self.prev_cathedral_goodwill is not None and cathedral_goodwill is not None:
            cathedral_goodwill_delta = cathedral_goodwill - self.prev_cathedral_goodwill
        cathedral_standing_delta = None
        sacrilege_regard_loss = 0.0
        sacrilege_occurred = False
        if cathedral_standing is not None:
            sacrilege_source = "biome_attitude_standing"
            if self.prev_cathedral_standing is not None:
                cathedral_standing_delta = cathedral_standing - self.prev_cathedral_standing
            if cathedral_standing_delta is not None and cathedral_standing_delta < 0:
                sacrilege_occurred = True
                sacrilege_regard_loss = CATHEDRAL_REGARD_LOSS_SACRILEGE_GOODWILL_RATIO * (-cathedral_standing_delta)
                would_fire.append({
                    "type": "sacrilege_mirror",
                    "source": sacrilege_source,
                    "detail": "cathedral standing dropped %.1f -- SHADOW MODE: would mirror "
                               "%.2f Regard loss (one act, two ledgers); fired nothing." %
                               (-cathedral_standing_delta, sacrilege_regard_loss),
                })
        else:
            sacrilege_source = "faction_goodwill_fallback"
            if cathedral_goodwill_delta is not None and cathedral_goodwill_delta < 0:
                sacrilege_occurred = True
                sacrilege_regard_loss = CATHEDRAL_REGARD_LOSS_SACRILEGE_GOODWILL_RATIO * (-cathedral_goodwill_delta)
                would_fire.append({
                    "type": "sacrilege_mirror",
                    "source": sacrilege_source,
                    "detail": "cathedral goodwill dropped %.1f -- SHADOW MODE: would mirror "
                               "%.2f Regard loss (one act, two ledgers); fired nothing." %
                               (-cathedral_goodwill_delta, sacrilege_regard_loss),
                })
        record["cathedral_goodwill_delta"] = cathedral_goodwill_delta
        record["cathedral_standing_delta"] = cathedral_standing_delta
        record["sacrilege_source"] = sacrilege_source
        record["sacrilege_regard_loss_this_poll"] = round(sacrilege_regard_loss, 3)

        # --- manners (kit band history) + zero-sale standing credit.
        # When RM_MapComponent_BiomeAttitude.currentBand is live on this map, a
        # clean poll requires a calm band (<= CATHEDRAL_MANNERS_CALM_BAND_MAX,
        # matching RM_WornBitKernel.CalmBandMax = 1) in addition to zero kyber
        # sales and no sacrilege drop; irritated bands (2..WorstBand) break the
        # streak and grant no manners credit. When absent, degrades honestly to
        # the clean-poll proxy (manners_proxy_used=True).
        if attitude_band is not None:
            manners_source = "biome_attitude_band"
            manners_proxy_used = False
            band_calm = attitude_band <= CATHEDRAL_MANNERS_CALM_BAND_MAX
            self.attitude_band_history.append(attitude_band)
            if len(self.attitude_band_history) > CATHEDRAL_BAND_HISTORY_WINDOW:
                del self.attitude_band_history[:-CATHEDRAL_BAND_HISTORY_WINDOW]
            clean_poll = (delta_lost == 0) and (not sacrilege_occurred) and band_calm
        else:
            manners_source = "clean_poll_proxy"
            manners_proxy_used = True
            band_calm = None
            clean_poll = (delta_lost == 0) and (not sacrilege_occurred)
        self.clean_streak = self.clean_streak + 1 if clean_poll else 0
        manners_proxy_gain = CATHEDRAL_REGARD_GAIN_MANNERS_PROXY_PER_CLEAN_POLL if clean_poll else 0.0
        zero_sale_credit = CATHEDRAL_REGARD_GAIN_ZERO_SALE_CREDIT_PER_POLL if delta_lost == 0 else 0.0
        record["cathedral_attitude_band"] = attitude_band
        record["cathedral_attitude_band_calm"] = band_calm
        record["cathedral_attitude_band_history"] = list(self.attitude_band_history)
        record["manners_source"] = manners_source
        record["manners_proxy_used"] = manners_proxy_used
        record["manners_proxy_clean_streak"] = self.clean_streak
        record["manners_proxy_gain_this_poll"] = round(manners_proxy_gain, 3)
        record["zero_sale_credit_this_poll"] = round(zero_sale_credit, 3)

        # --- one-time discrete story beats (mission completions, the §4
        # restore choice, the misdirection-quest success). Static per run
        # (read once from --story-flags-file), so applied ONCE on poll 1,
        # never re-added every poll -- these are discrete events, not rates.
        # All default to 0/False, so a run with no --story-flags-file
        # correctly contributes 0 here, every poll -- see KNOWN GAPS above.
        story_gain = 0.0
        if not self.story_flags_pending_applied:
            missions = int(self.story_flags.get("assailant_mission_completions", 0))
            if missions > 0:
                bump = CATHEDRAL_REGARD_GAIN_MISSION_COMPLETION * missions
                story_gain += bump
                would_fire.append({"type": "mission_completions", "detail":
                    "%d Assailant-register mission(s) (story flag) -- SHADOW MODE: "
                    "would gain %.2f Regard; fired nothing." % (missions, bump)})
            if self.story_flags.get("restore_choice_made"):
                story_gain += CATHEDRAL_REGARD_GAIN_RESTORE_CHOICE
                would_fire.append({"type": "restore_choice", "detail":
                    "§4 restore choice (story flag) -- SHADOW MODE: would gain %.2f "
                    "Regard, the single largest §2 gain; fired nothing." %
                    CATHEDRAL_REGARD_GAIN_RESTORE_CHOICE})
            if self.story_flags.get("misdirection_quest_success"):
                story_gain += CATHEDRAL_REGARD_GAIN_MISDIRECTION_SUCCESS
                would_fire.append({"type": "misdirection_quest_success", "detail":
                    "item 5's misdirection beat (story flag) -- SHADOW MODE: would "
                    "gain %.2f Regard; fired nothing." % CATHEDRAL_REGARD_GAIN_MISDIRECTION_SUCCESS})
            self.story_flags_pending_applied = True
        record["story_beat_gain_this_poll"] = round(story_gain, 3)

        # --- CATHEDRAL_MISSION_BOON_OFFERS_1: missions completed THIS poll, read off the quest list. Each one is
        # a Regard gain; none is a Heat input (K2 anti-laundering: no term below lets a mission scrub Heat).
        completions_now, mission_rows = self.observe_mission_quests(quest_rows, game_info.get("ticksGame") or 0,
                                                                    would_fire)
        mission_gain = CATHEDRAL_REGARD_GAIN_MISSION_COMPLETION * completions_now
        record["mission_quests"] = mission_rows
        record["mission_completions_this_poll"] = completions_now
        record["mission_completions_observed_total"] = self.mission_completions_observed
        record["mission_history_left_to_story_flag"] = self.mission_history_seeded
        record["mission_completion_regard_gain_this_poll"] = round(mission_gain, 3)

        # --- CATHEDRAL_SURVEY_MISDIRECTION_QUEST_1: survey answers given THIS poll, read off the quest list
        survey_regard_gain, survey_exposure_gain, survey_rows = self.observe_survey_quests(
            quest_rows, game_info.get("ticksGame") or 0, would_fire)
        record["survey_quests"] = survey_rows
        record["survey_regard_gain_this_poll"] = round(survey_regard_gain, 3)
        record["survey_exposure_gain_this_poll"] = round(survey_exposure_gain, 3)

        # --- Regard: fold every §2 input into one delta this poll. Never-
        # movers (bulk salvage, provoked-Sentinel kills, anything unknowable)
        # are correctly absent from this sum by construction -- no term below
        # reads a salvage/mining count or a combat/kill log; nothing to zero
        # out because nothing was ever added.
        regard_delta = (
            -CATHEDRAL_REGARD_LOSS_PER_KYBER_SALE * delta_lost
            - sacrilege_regard_loss
            - CATHEDRAL_REGARD_LOSS_ANOMALY_BULK_SALE * anomaly_bulk_crossings_this_poll
            + manners_proxy_gain
            + zero_sale_credit
            + story_gain
            + mission_gain
            + survey_regard_gain
        )
        if cathedral_ground:
            if self.heat >= HEAT_HIGH_BAND:
                regard_delta -= CATHEDRAL_REGARD_LOSS_HEAT_NEAR
            elif self.heat <= HEAT_LOW_BAND:
                regard_delta += CATHEDRAL_REGARD_GAIN_LOW_HEAT_NEAR
        if self.cathedral_regard > 0:
            regard_delta -= min(self.cathedral_regard, CATHEDRAL_REGARD_DECAY_TOWARD_ZERO)
        elif self.cathedral_regard < 0:
            regard_delta += min(-self.cathedral_regard, CATHEDRAL_REGARD_DECAY_TOWARD_ZERO)
        self.cathedral_regard += regard_delta
        record["cathedral_regard_delta_this_poll"] = round(regard_delta, 3)
        record["cathedral_regard_after"] = round(self.cathedral_regard, 3)

        # --- exposure pressure (§6.1): its own number, its own inputs
        # (Heat-near-Cathedral, sales volume, pursuit events resolving on
        # Cathedral ground) -- NOT the same accumulator as Regard, per the
        # item's own "this item owns only the number and the dark flip."
        exposure_delta = -min(self.exposure_pressure, CATHEDRAL_EXPOSURE_DECAY_PER_POLL)
        if cathedral_ground and self.heat >= HEAT_HIGH_BAND:
            exposure_delta += CATHEDRAL_EXPOSURE_GAIN_HEAT_NEAR
        exposure_delta += CATHEDRAL_EXPOSURE_GAIN_SALE_VOLUME_PER_KYBER * delta_lost
        exposure_delta += CATHEDRAL_EXPOSURE_GAIN_ANOMALY_BULK_CROSSING * anomaly_bulk_crossings_this_poll
        exposure_delta += survey_exposure_gain   # (c): the clan pointed the Imperial survey at the plates
        # Demo/mechanism-testing hook ONLY (mirrors M4's own --orbital-timer-start
        # pattern) -- no live pursuit-spine event exists to read (Act II+ is
        # unbuilt), so this never fires unless --pursuit-event-on-poll names
        # THIS poll index explicitly, and it is always logged as synthetic.
        pursuit_event_this_poll = self.pursuit_event_on_poll == self.poll_index
        if pursuit_event_this_poll:
            exposure_delta += CATHEDRAL_EXPOSURE_GAIN_PURSUIT_EVENT
            would_fire.append({"type": "pursuit_event_on_cathedral_ground", "detail":
                "SYNTHETIC demo trigger (--pursuit-event-on-poll), not a live signal -- "
                "SHADOW MODE: would raise exposure pressure by %.2f; fired nothing." %
                CATHEDRAL_EXPOSURE_GAIN_PURSUIT_EVENT})
        self.exposure_pressure = max(0.0, self.exposure_pressure + exposure_delta)
        record["exposure_pressure_delta_this_poll"] = round(exposure_delta, 3)
        record["exposure_pressure_synthetic_pursuit_event"] = pursuit_event_this_poll

        # --- stage machine (§1): conduct posture is f(Regard, clean_streak,
        # mission_completions) and can ONLY be 0/1/2 -- see
        # compute_conduct_posture's own docstring for why REVEALED cannot
        # come out of this call. Go-dark (§6.1) can force a DEMOTION of
        # posture but never sets knowledge_revealed and never touches Regard,
        # mission counts, or the streak's history beyond this poll's own
        # reset -- "demotes posture without erasing history" (item criteria).
        previous_posture = self.conduct_posture
        # the story flag is completions from before this run; the quest list supplies the rest
        mission_completions_total = (int(self.story_flags.get("assailant_mission_completions", 0))
                                     + self.mission_completions_observed)
        record["mission_completions_total"] = mission_completions_total
        posture = compute_conduct_posture(
            self.cathedral_regard, self.clean_streak, mission_completions_total, previous_posture)

        # Go-dark fires when the pressure ENTERS the band over the threshold. The first flip resets the pressure (the
        # warning); a later one does not, or the pressure could never climb from go-dark to full discovery. With the
        # fall chain off nothing lies above go-dark, so every flip resets. A place already found hides no more.
        over = self.exposure_pressure >= self.exposure_godark_threshold
        go_dark_fired = over and not self.over_godark and not self.full_discovery
        if go_dark_fired:
            would_fire.append({
                "type": "cathedral_go_dark",
                "detail": "exposure pressure %.2f reached the go-dark threshold (%.2f) -- "
                           "SHADOW MODE: would demote posture to WARY and flatten the hum "
                           "baseline; Regard and mission history are NOT erased; "
                           "fired nothing." % (self.exposure_pressure, self.exposure_godark_threshold),
            })
            if self.go_dark_flip_count == 0 or not self.fall_enabled:
                self.exposure_pressure = 0.0
                over = False
            self.go_dark_flip_count += 1
        self.over_godark = over
        if go_dark_fired or over or self.full_discovery:   # hidden while the pressure stands; gone for good once found
            posture = 0
            self.clean_streak = 0  # the manners-proxy streak restarts; the relationship broke

        if posture != previous_posture:
            would_fire.append({
                "type": "stage_transition",
                "from_posture": previous_posture,
                "to_posture": posture,
                "from_label": CATHEDRAL_STAGE_LABELS[previous_posture],
                "to_label": CATHEDRAL_STAGE_LABELS[posture],
                "bridge_call": {
                    "tool": CATHEDRAL_STAGE_BRIDGE_TOOL,
                    "params": {"stage": posture},
                },
                "detail": "conduct posture %s -> %s -- SHADOW MODE: would feed the kit's "
                           "RM_BiomeAttitudeDef hum baseline via %s (stage=%d); fired nothing." %
                           (CATHEDRAL_STAGE_LABELS[previous_posture], CATHEDRAL_STAGE_LABELS[posture],
                            CATHEDRAL_STAGE_BRIDGE_TOOL, posture),
            })
        self.conduct_posture = posture
        self.advance_reveal_beat(record, would_fire, game_info.get("ticksGame") or 0, quest_rows)
        effective_stage = 3 if self.knowledge_revealed else posture
        record["conduct_posture"] = posture
        record["conduct_posture_label"] = CATHEDRAL_STAGE_LABELS[posture]
        record["knowledge_revealed"] = self.knowledge_revealed
        record["effective_stage"] = effective_stage
        record["effective_stage_label"] = CATHEDRAL_STAGE_LABELS[effective_stage]
        record["exposure_pressure_after"] = round(self.exposure_pressure, 3)
        record["go_dark_fired_this_poll"] = go_dark_fired
        record["go_dark_flip_count"] = self.go_dark_flip_count

        self.advance_cathedral_offers(record, would_fire, game_info.get("ticksGame") or 0, go_dark_fired)
        self.advance_fall_chain(record, would_fire, hutt_goodwill)
        self.advance_cathedral_pass(record, would_fire, game_info.get("ticksGame") or 0, go_dark_fired)
        self.advance_cathedral_survey(record, would_fire, game_info.get("ticksGame") or 0, cathedral_ground)

        record["would_fire"] = would_fire
        self.would_fire_log.extend(would_fire)

        self.prev_kyber_total = kyber_total
        self.prev_kyber_crystals_sold = kyber_crystals_sold
        self.prev_anomaly_total = anomaly_total
        self.prev_hutt_goodwill = hutt_goodwill
        self.prev_cathedral_goodwill = cathedral_goodwill
        self.prev_cathedral_standing = cathedral_standing
        self.prev_tile = current_tile
        self.prev_cathedral_hostile = cathedral_hostile

        record.update(self.record_extra)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        return record


class FixtureBridge:
    """Offline/fixture mode (--fixture): answers the blackboard's read tools from a scripted JSON world instead of a
    live game, so the whole poll -- Heat, Regard, the stage machine, go-dark, the favours -- runs with no bridge and
    no RimWorld. Shape of the file:

      {"about": "...", "polls": 200, "tick_step": 15000, "start_tick": 0,
       "state":   {"mapBiome": "...", "tile": 678, "settlement": "...", "trader_present": false,
                   "kyber": {"Force_KyberCrystal": 4, "RUT_Mindstone": 0},
                   "anomaly": {"RM_CoolantEelCatch": 0},
                   "factions": {"Mechanoid": {"goodwill": 0, "hostile": false},
                                "RUT_Jawa_HuttCartel": {"goodwill": 0, "hostile": false}}},
       "changes": {"<poll>": {<any state keys, merged from that poll on>}},
       "existing_quests": [{"id": 7, "name": "...", "root": "...", "state": "EndedSuccess"}],   (optional)
       "player":  {"mission_responses": ["complete", "ignore", "fail", ...],
                   "accept_after_ticks": 30000, "finish_after_ticks": 60000,
                   "survey_responses": ["dull", "pointed", "silent", "lapse", ...], "survey_answer_after_ticks": 20000}}

    A survey hail the blackboard would fire becomes an Ongoing (auto-accepted, hidden) quest row; the simulated player
    answers it after survey_answer_after_ticks -- dull -> EndedSuccess, pointed -> EndedFailed, silent ->
    EndedUnknownOutcome -- or, for "lapse", never answers and the quest's own 2-day delay ends it EndedUnknownOutcome.

    "player" is a SIMULATED player, and every quest row it makes is marked simulated: in shadow mode nothing is
    fired, so no request ever reaches a real quest list; the simulation stands in for what the live firer would
    do (fire the GiveQuest incident on a cathedral_mission_offer), and for the player answering it -- complete,
    fail, or ignore until the offer lapses -- one response per request in order (the last repeats). A request the
    blackboard withdraws (missions closed) lapses in the quest list too."""

    QUEST_NAMES = None

    def __init__(self, fixture):
        self.fx = fixture
        self.tick = int(fixture.get("start_tick", 0))
        self.state = json.loads(json.dumps(fixture["state"]))
        self.poll_no = 0
        self.quests = [dict(q, _made=self.tick, _response="history") for q in fixture.get("existing_quests", [])]
        self.next_quest_id = 1000
        self.offers_seen = 0
        self.catalogue = None
        # no "player" key = pure shadow: nothing is fired, so no request ever becomes a quest row
        self.simulate = fixture.get("player") is not None
        player = fixture.get("player") or {}
        self.responses = player.get("mission_responses") or ["ignore"]
        self.accept_after = int(player.get("accept_after_ticks", 30_000))
        self.finish_after = int(player.get("finish_after_ticks", 60_000))
        # the game rolls each quest's expiry in expireDaysRange 3~4 days; the fixture takes the middle, so the
        # blackboard's own 3-day lapse for an UNanswered offer and the game's later expiry are both exercised
        self.offer_expiry = int(player.get("offer_expiry_ticks", 3.5 * 60_000))
        # false = the firer does NOT end a withdrawn request, so the player can still accept it (the game allows it)
        self.firer_ends_withdrawn = bool(player.get("firer_ends_withdrawn", True))
        # CATHEDRAL_DESCENT_REVEAL_SITE_1: "complete" (walk to the bottom) or "never" (the site is left unwalked)
        self.descent_response = player.get("descent_response", "complete")
        self.descent_walk_ticks = int(player.get("descent_walk_ticks", 60_000))
        self.survey_responses = player.get("survey_responses") or ["lapse"]
        self.survey_answer_after = int(player.get("survey_answer_after_ticks", 20_000))
        self.surveys_seen = 0
        self.descent_refusals_left = int(player.get("descent_game_refuses", 0))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def _merge(self, dst, src):
        for k, v in src.items():
            if isinstance(v, dict) and isinstance(dst.get(k), dict):
                self._merge(dst[k], v)
            else:
                dst[k] = v

    def _advance_quests(self):
        for q in self.quests:
            if q.get("_descent"):
                # no fail, no expiry: it ends only when the party reaches the bottom
                if q["state"] == "Ongoing" and q["_response"] == "complete" and \
                        self.tick - q["_made"] >= self.descent_walk_ticks:
                    q["state"] = "EndedSuccess"
                continue
            if q.get("_survey"):   # the survey hail: auto-accepted, answered or lapsed, never "accepted"
                if q["state"] != "Ongoing":
                    continue
                if q["_response"] == "lapse":
                    if self.tick - q["_made"] >= 120_000:   # the quest's own QuestNode_Delay
                        q["state"] = "EndedUnknownOutcome"
                elif self.tick - q["_made"] >= self.survey_answer_after:
                    q["state"] = {"dull": "EndedSuccess", "pointed": "EndedFailed"}.get(q["_response"], "EndedUnknownOutcome")
                continue
            if q["state"] == "NotYetAccepted" and q["_response"] in ("complete", "fail") \
                    and self.tick - q["_made"] >= self.accept_after:
                q["state"] = "Ongoing"
            elif q["state"] == "Ongoing" and self.tick - q["_made"] >= self.accept_after + self.finish_after:
                q["state"] = "EndedSuccess" if q["_response"] == "complete" else "EndedFailed"
            elif q["state"] == "NotYetAccepted" and self.tick - q["_made"] >= self.offer_expiry:
                q["state"] = "EndedOfferExpired"

    def observe(self, record, catalogue):
        """After each poll: the simulated firer and player react to what the blackboard would have fired."""
        if not self.simulate:
            return
        names = {m["quest_def"]: m["quest_names"][0].title() for m in catalogue["missions"]}  # as the game shows it
        for ev in record["would_fire"]:
            if ev["type"] == "cathedral_mission_offer":
                resp = self.responses[min(self.offers_seen, len(self.responses) - 1)]
                self.offers_seen += 1
                self.quests.append({"id": self.next_quest_id, "name": names[ev["quest_def"]], "root": ev["quest_def"],
                                    "state": "NotYetAccepted", "historical": False, "simulated": True,
                                    "_made": self.tick, "_response": resp})
                self.next_quest_id += 1
            elif ev["type"] == "cathedral_descent_opening":
                # the simulated game may refuse the first N openings (descent_game_refuses: the mod off, no tile...)
                if self.descent_refusals_left > 0:
                    self.descent_refusals_left -= 1
                    continue
                # auto-accepted and never expiring: Ongoing at once; "complete" = the party walks to the bottom
                self.quests.append({"id": self.next_quest_id, "name": "The Way Down", "root": ev["quest_def"],
                                    "state": "Ongoing", "historical": False, "simulated": True,
                                    "_made": self.tick, "_response": self.descent_response, "_descent": True})
                self.next_quest_id += 1
            elif ev["type"] == "cathedral_survey_offer":
                resp = self.survey_responses[min(self.surveys_seen, len(self.survey_responses) - 1)]
                self.surveys_seen += 1
                self.quests.append({"id": self.next_quest_id, "name": "An Imperial Survey On The Plates",
                                    "root": ev["quest_def"], "state": "Ongoing", "historical": False,
                                    "simulated": True, "_made": self.tick, "_response": resp, "_survey": True})
                self.next_quest_id += 1
            elif ev["type"] == "cathedral_mission_offer_withdrawn" and self.firer_ends_withdrawn:
                # the simulated live firer's quest_lifecycle end (outcome unknown, no letter)
                for q in self.quests:
                    if q["id"] == ev.get("quest_id") and q["state"] == "NotYetAccepted":
                        q["state"] = "EndedUnknownOutcome"

    def call(self, tool, params, check=True):
        st = self.state
        if tool == "rimworld/get_game_info":
            self.poll_no += 1
            change = (self.fx.get("changes") or {}).get(str(self.poll_no))
            if change:
                self._merge(st, change)
            self._advance_quests()
            return {"ticksGame": self.tick, "fixture_poll": self.poll_no}
        if tool == "jawa/map_info":
            return {"mapBiome": st.get("mapBiome"), "tile": st.get("tile"),
                    "mapParent": {"label": st.get("settlement", "")}}
        if tool == "jawa/list_factions":
            return {"factions": [dict(v, defName=k) for k, v in st.get("factions", {}).items()]}
        if tool == "jawa/list_things":
            d = params.get("defName")
            pool = st.get("kyber", {}) if d in st.get("kyber", {}) else st.get("anomaly", {})
            return {"countMatched": int(pool.get(d, 0))}
        if tool == "jawa/trade_price_probe":
            return {"success": bool(st.get("trader_present"))} if st.get("trader_present") else \
                {"success": False, "error": "fixture: no trader pawn on the map"}
        if tool == "jawa/quest_lifecycle":
            rows = [{k: v for k, v in q.items() if not k.startswith("_")} for q in self.quests]
            return {"success": True, "action": "list", "count": len(rows), "quests": rows}
        if tool == "jawa/read_paths":
            raw_reads = params.get("reads")
            want = json.loads(raw_reads) if isinstance(raw_reads, str) else []
            kyber_trade = st.get("kyber_trade")
            attitude = st.get("biome_attitude")
            values = []
            for req in want:
                of = req.get("of")
                path = req.get("path")
                key = (of, path)
                if key == KYBER_TRADE_CRYSTALS_SOLD_PATH and isinstance(kyber_trade, dict) and "crystalsSold" in kyber_trade:
                    values.append({"of": of, "path": path, "state": "ok", "v": kyber_trade["crystalsSold"]})
                elif isinstance(attitude, dict) and key in (
                    ATTITUDE_CURRENT_BAND_PATH, ATTITUDE_STANDING_PATH,
                    ATTITUDE_STANDING_INIT_PATH, ATTITUDE_CACHED_DEF_PATH,
                ):
                    field = path.rsplit(".", 1)[-1]
                    if field in attitude:
                        values.append({"of": of, "path": path, "state": "ok", "v": attitude[field]})
                    elif field == "cachedDef" and "cathedral" in str(st.get("mapBiome", "")).lower():
                        values.append({"of": of, "path": path, "state": "ok", "v": "RM_RustCathedralAttitude"})
                    elif field == "standingInitialized" and "standing" in attitude:
                        values.append({"of": of, "path": path, "state": "ok", "v": True})
                    else:
                        values.append({"of": of, "path": path, "state": "unbound", "detail": "fixture field absent"})
                else:
                    values.append({"of": of, "path": path, "state": "unbound", "detail": "fixture component absent"})
            return {"success": True, "tick": self.tick, "paused": True, "values": values}
        if tool == "rimworld/step_game_ticks":
            self.tick += int(params.get("ticks", 0))
            return {"success": True}
        raise RuntimeError("FixtureBridge: no fixture answer for %s" % tool)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--polls", type=int, default=None, help="number of poll iterations (default 20, or the fixture's)")
    ap.add_argument("--tick-step", type=int, default=None,
                     help="game ticks to advance between polls via step_game_ticks "
                          "(paused throughout -- see capability-matrix.md)")
    ap.add_argument("--log", default=None, help="output JSONL path (default: "
                     "infrastructure/state/facts/gm_blackboard_shadow_log_<date>.jsonl)")
    ap.add_argument("--orbital-timer-start", type=int, default=ORBITAL_TIMER_START_TICKS,
                     help="starting tick budget for the orbital-detection timer -- a "
                          "GM-tuning placeholder (kyber spec §3: 'exact constants are "
                          "M4 GM-layer tuning'); lower it to observe a would-fire event "
                          "within a short demo run without touching game state")
    ap.add_argument("--story-flags-file", default=None,
                     help="CATHEDRAL_REGARD_BLACKBOARD_1: optional JSON file with "
                          "assailant_mission_completions (int), restore_choice_made (bool), "
                          "misdirection_quest_success (bool), reveal_beat_fired (bool). "
                          "assailant_mission_completions, misdirection_quest_success, and "
                          "reveal_beat_fired count beats from BEFORE this run (live runs read "
                          "new ones off jawa/quest_lifecycle without double-counting); "
                          "restore_choice_made still has no live quest yet -- omit this flag "
                          "for a real live run, which leaves every flag at 0/False.")
    ap.add_argument("--exposure-godark-threshold", type=float, default=CATHEDRAL_EXPOSURE_GODARK_THRESHOLD,
                     help="§6.1 go-dark threshold -- a GM-tuning placeholder; lower it to "
                          "observe the demotion flip within a short demo run")
    ap.add_argument("--pursuit-event-on-poll", type=int, default=None,
                     help="SYNTHETIC demo/mechanism-testing hook only: fire a would-be "
                          "pursuit-spine-on-Cathedral-ground exposure bump on this poll "
                          "index. No live source for this exists (Act II+ pursuit events "
                          "are unbuilt); every record it touches is logged as synthetic.")
    ap.add_argument("--exposure-full-discovery-threshold", type=float,
                     default=CATHEDRAL_FULL_DISCOVERY_THRESHOLD,
                     help="CATHEDRAL_EXPOSURE_COMPLETION_1 (item 8): the full-discovery "
                          "threshold; must be above go-dark -- lower it (together with "
                          "--exposure-godark-threshold) to observe the whole completion "
                          "chain within a short demo run.")
    ap.add_argument("--fixture", default=None,
                     help="OFFLINE/FIXTURE MODE: replay a scripted world from this JSON file instead of a live "
                          "bridge (see FixtureBridge's docstring for the shape). Needs no game and no bridge; "
                          "--polls and --tick-step default to the fixture's own. Quest rows the fixture's "
                          "simulated player makes are marked simulated in every record.")
    ap.add_argument("--disable-cathedral-missions", action="store_true",
                     help="CATHEDRAL_MISSION_BOON_OFFERS_1: mirrors the mod setting cathedralMissionsEnabled "
                          "off -- no request is ever offered.")
    ap.add_argument("--disable-cathedral-boons", action="store_true",
                     help="CATHEDRAL_MISSION_BOON_OFFERS_1: mirrors cathedralBoonsEnabled off -- no gift.")
    ap.add_argument("--disable-cathedral-descent", action="store_true",
                    help="CATHEDRAL_DESCENT_REVEAL_SITE_1 off (mirrors the mod's cathedralDescentEnabled): the way "
                         "down never opens, so the reveal never fires")
    ap.add_argument("--disable-cathedral-survey", action="store_true",
                     help="CATHEDRAL_SURVEY_MISDIRECTION_QUEST_1: mirrors cathedralSurveyEnabled off -- no survey hail.")
    ap.add_argument("--disable-cathedral-fall", action="store_true",
                     help="CATHEDRAL_EXPOSURE_COMPLETION_1 off: no full discovery, no fall "
                          "letters, no warzone flip, no Hutt extraction, no mourning. "
                          "Go-dark and everything else run unchanged.")
    ap.add_argument("--disable-cathedral-pass", action="store_true",
                     help="CATHEDRAL_MECHANOID_PASS_VERBS_1: mirrors CathedralPassSettings.cathedralPassEnabled "
                          "off -- clan mechanoid pass is never granted and any held pass is revoked.")
    args = ap.parse_args()

    repo_root = Path(__file__).resolve().parents[3]
    log_path = Path(args.log) if args.log else (
        repo_root / "infrastructure" / "state" / "facts" /
        "gm_blackboard_shadow_log_2026-09-13.jsonl"
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)

    story_flags, story_flags_from_file = load_story_flags(args.story_flags_file)
    if story_flags_from_file:
        print("gm_blackboard_shadow: story flags loaded from %s: %s" % (args.story_flags_file, story_flags))
    else:
        print("gm_blackboard_shadow: no --story-flags-file -- mission/restore-choice/"
              "misdirection/reveal inputs all sit at their honest 0/False default this run.")

    fixture = None
    if args.fixture:
        with open(args.fixture, encoding="utf-8") as f:
            fixture = json.load(f)
    polls = args.polls or (fixture or {}).get("polls") or 20
    # a fixture may carry the demo hooks its scenario needs ("board"); an explicit CLI value still wins
    for key, val in ((fixture or {}).get("board") or {}).items():
        if getattr(args, key) == ap.get_default(key):
            setattr(args, key, val)
    tick_step = args.tick_step or (fixture or {}).get("tick_step") or 2000
    try:
        board = ShadowBlackboard(
            log_path, orbital_timer_start=args.orbital_timer_start,
            story_flags=story_flags, exposure_godark_threshold=args.exposure_godark_threshold,
            pursuit_event_on_poll=args.pursuit_event_on_poll,
            full_discovery_threshold=args.exposure_full_discovery_threshold,
            fall_enabled=not args.disable_cathedral_fall,
            descent_enabled=not args.disable_cathedral_descent,
            missions_enabled=not args.disable_cathedral_missions,
            boons_enabled=not args.disable_cathedral_boons,
            survey_enabled=not args.disable_cathedral_survey,
            pass_enabled=not args.disable_cathedral_pass,
        )
    except ValueError as e:
        ap.error(str(e))
    print("gm_blackboard_shadow: shadow mode, read-only, logging to %s" % log_path)

    if fixture is not None:
        print("gm_blackboard_shadow: FIXTURE MODE (%s) -- no bridge, no game: %s"
              % (args.fixture, fixture.get("about", "")))
        bridge = FixtureBridge(fixture)
        board.record_extra = {"fixture": {"file": str(args.fixture), "simulated_player": bool(fixture.get("player"))}}
    else:
        host, port, token = resolve_endpoint()
        bridge = RimBridge(host, port, token)
    with bridge as rb:
        for i in range(polls):
            record = board.poll(rb)
            if fixture is not None:
                rb.observe(record, board.offer_catalogue)
            print(
                "poll %2d  tick=%s  heat=%.2f  hutt=%.2f  regard=%.2f  stage=%-9s  "
                "exposure=%.2f  orbit=%s  dark=%s  kyber_total=%s  would_fire=%d  %s"
                % (
                    record["poll"], record["ticksGame"], record["heat_after"],
                    record["hutt_interest_after"], record["cathedral_regard_after"],
                    record["effective_stage_label"], record["exposure_pressure_after"],
                    record["orbital_timer_after"], record["dark_tile"],
                    record["kyber_family_total"], len(record["would_fire"]),
                    " ".join(e["type"].replace("cathedral_", "") for e in record["would_fire"]
                             if e["type"].startswith(("cathedral_m", "cathedral_b", "cathedral_survey"))),
                )
            )
            if i < polls - 1:
                safe_call(rb, "rimworld/step_game_ticks", {"ticks": tick_step})
                if fixture is None:
                    time.sleep(0.05)

    print("\n%d would-fire events logged; 0 incidents fired, 0 letters sent, "
          "0 saves written." % len(board.would_fire_log))
    print("Final: heat=%.2f hutt_interest=%.2f cathedral_regard=%.2f orbital_timer=%s "
          "stage=%s exposure_pressure=%.2f go_dark_flips=%d"
          % (board.heat, board.hutt_interest, board.cathedral_regard, board.orbital_timer,
             CATHEDRAL_STAGE_LABELS[3 if board.knowledge_revealed else board.conduct_posture],
             board.exposure_pressure, board.go_dark_flip_count))
    print("Favours: %d mission request(s) posted, %d completed (%d Regard), %d gravtech gift(s) left"
          % (board.mission_rotation, board.mission_completions_observed,
             board.mission_completions_observed * CATHEDRAL_REGARD_GAIN_MISSION_COMPLETION, board.boons_given))
    print("Survey: %d hail(s) fired; answers %s (Regard +%.1f, exposure +%.1f)"
          % (board.survey_offers_fired, board.survey_outcome_counts,
             board.survey_outcome_counts["dull_answer"] * CATHEDRAL_REGARD_GAIN_MISDIRECTION_SUCCESS,
             board.survey_outcome_counts["pointed_at_anomaly"] * CATHEDRAL_EXPOSURE_GAIN_SURVEY_POINTED))
    print("Pass: clan_held=%s grants=%d revokes=%d helix_revoked=%s"
          % (board.clan_pass_held, board.clan_pass_grants, board.clan_pass_revokes, board.helix_pass_revoked))
    print("Item 8: full_discovery=%s fall_stage=%s warzone_active=%s hutt_extraction=%s"
          % (board.full_discovery,
             CATHEDRAL_FALL_STAGES[board.fall_stage]["id"] if board.fall_stage >= 0 else None,
             bool(board.warzone_posture and board.warzone_posture.get("warzone_active")),
             board.hutt_extraction_offer))


if __name__ == "__main__":
    main()
