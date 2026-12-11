"""Live tests of the fire-hawk's hunt rewards and its map-wide ember carry, built WITH their items (owner, 2026-11-13: "Yes,
from now on, we build the test at the same time as the item, both offline and online versions. then they get consolidated
into the formal tests."). Chains of the Pyrelands suite (validation.py registers them through register()):

  firehawk_first_sighting_letter   RIMMANDRAKE_ANNOUNCE_FIREHAWK_EMBER_LETTER_ON_FIRST_SIGHTING: a staged hawk carries an ember
                                   on the home map, unfogged -> exactly one ThreatSmall letter pointing at it; a second hawk
                                   carrying -> still one; toggle off and re-armed -> none.
  firehawk_crestfeather_yield      the crestfeather trophy item (its id keeps the filed spelling, see
                                   selftest_pyrelands_firehawk_crestfeather.py): 400 fire-hawks butchered through the patched
                                   Pawn.ButcherProducts under a fixed seed -> the 35 % yield within 4 sigma, and the trophy's
                                   Beauty and MarketValue as the running game computes them equal the def's.
  firehawk_mapwide_carry           RIMMANDRAKE_TRIPLE_FIREHAWK_REACH_PREFERS_FARTHEST_FUEL (owner, 2026-11-13: "Carry distance
                                   should actually be anywhere on the map, unlimited. To the largest fuel source easily
                                   found."): the map refogged (fogged fuel is not "easily found"), a fire beside the hawk, a
                                   small patch near and a large one far away, each ringed by a firebreak and unfogged -> the
                                   job-giver's own pick (ProbeFuelPick) and the ember's drop cell (CompFireHawkSpread's
                                   lastDropCell), both STATE reads, lie in the far patch.

Flight is never watched or pictured (flyers are not live-tested visually unattended): every verdict here is a state read
(jawa/comp_read, jawa/letter_list, jawa/static_call). firehawk_mapwide_carry's fog-site version is UNRUN (2026-11-13, written with the map-wide carry; no game in that run). Run:
    modcheck run Pyrelands --chains firehawk_first_sighting_letter,firehawk_crestfeather_yield,firehawk_mapwide_carry
`python3 <this file> --selftest` checks the pure readers offline.
"""
import math
import os
import re
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SIGHT = "RimMandrake.Pyrelands.GameComponent_RM_FireHawkSighting"
PICK = "RimMandrake.Pyrelands.JobGiver_RUT_FireHawkCarryEmber"
TROPHY_PATCH = "RimMandrake.Pyrelands.ButcherTrophyPatch"
TROPHY = "RM_PristineFirehawkCrestfeather"
YIELD_N, YIELD_SEED = 400, 20261113
BLAZE_SIDE = 20        # sc_firehawk_amid_blaze: the lit pad's side, 400 cells (vanilla's large-fire flee needs 60 fires)
HAWK_GAP = 6           # cells from the pad's east edge to the hawk: the nearest fire 6-7 cells away, inside the flee's 10
FLEE_FIRES = 60        # FleeUtility.FleeLargeFireJob(pawn, 60, 10, 24) from JobGiver_AnimalFlee (RimWorld 1.6/1.7 source)
FLEE_RADIUS = 20       # FleeUtility.MinFiresNearbyRadius: the fires counted are within 20 cells
BLAZE_SAMPLES = 50     # reads every 60 ticks: 3,000 ticks, five times the measured +420 flee (letter_exp_job)
LOOK_WAIT = 300        # one sighting look is every 250 ticks (RM_FireHawkRewardsKernel.SightingLookIntervalTicks)


def keyed(key):
    root = ET.parse(os.path.join(HERE, "Languages", "English", "Keyed", "Pyrelands.xml")).getroot()
    el = root.find(key)
    return el.text if el is not None else None


def trophy_def_stats():
    """-> (label, Beauty, MarketValue, chance) from the def files on disk: the live reads must equal these."""
    d = ET.parse(os.path.join(HERE, "Defs", "ThingDefs_Items", TROPHY + ".xml")).getroot().find("ThingDef")
    hawk = [x for x in ET.parse(os.path.join(HERE, "Defs", "ThingDefs_Races", "RM_PyrelandsFauna.xml")).getroot().iter("ThingDef")
            if x.findtext("defName") == "RM_FireHawk"][0]
    ext = [li for li in hawk.iter("li") if (li.get("Class") or "").endswith("RM_ButcherTrophyExtension")][0]
    return (d.findtext("label"), float(d.findtext("statBases/Beauty")), float(d.findtext("statBases/MarketValue")),
            float(ext.findtext("chance")))


def parse_kv(text):
    """'YIELD n=400 trophies=140 beauty=40 label=pristine firehawk crestfeather' -> dict; the label runs to the end."""
    out = {}
    if not isinstance(text, str):
        return out
    m = re.search(r"\blabel=(.*)$", text)
    if m:
        out["label"] = m.group(1).strip()
        text = text[:m.start()]
    for k, v in re.findall(r"(\w+)=(\S+)", text):
        out[k] = v
    return out


def yield_verdict(kv, n, chance, beauty, value, label):
    """-> (ok, why). Pure; --selftest drives it."""
    if not kv or "trophies" not in kv:
        return None, "no YIELD reply"
    got = int(kv["trophies"])
    sigma = math.sqrt(n * chance * (1 - chance))
    if got == 0:
        return False, "0 crestfeathers from %d hawks: the ButcherProducts patch is not live" % n
    if abs(got - n * chance) > 4 * sigma:
        return False, "%d crestfeathers from %d hawks, expected %.0f +- %.0f (4 sigma)" % (got, n, n * chance, 4 * sigma)
    if abs(float(kv.get("beauty", "nan")) - beauty) > 1e-3:
        return False, "in-game Beauty %s, the def says %s" % (kv.get("beauty"), beauty)
    if abs(float(kv.get("marketValue", "nan")) - value) > 1e-3:
        return False, "in-game MarketValue %s, the def says %s" % (kv.get("marketValue"), value)
    if kv.get("label") != label:
        return False, "in-game label %r, ruled %r" % (kv.get("label"), label)
    return True, "%d/%d crestfeathers (%.1f %%), Beauty %s, MarketValue %s" % (got, n, 100.0 * got / n, kv["beauty"], kv["marketValue"])


def parse_cell(text):
    """comp_read renders an IntVec3 as '(x, y, z)' -> (x, z), or None (Invalid is (-1000, -1000, -1000))."""
    m = re.search(r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*\)", str(text or ""))
    if not m or int(m.group(1)) < 0:
        return None
    return int(m.group(1)), int(m.group(3))


def grown(rect, by):
    """`rect` (x, z, w, h) widened by `by` cells on every side: a staged patch and its firebreak ring."""
    x, z, w, h = rect
    return x - by, z - by, w + 2 * by, h + 2 * by


def parse_pick(text):
    """'pick=212,124 fuelCells=...' (JobGiver_RUT_FireHawkCarryEmber.ProbeFuelPick) -> (212, 124); 'pick=none ...' or no answer -> None."""
    m = re.search(r"pick=(-?\d+),(-?\d+)", text or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def in_rect(cell, rect):
    x, z, w, h = rect
    return cell is not None and x <= cell[0] < x + w and z <= cell[1] < z + h


def letter_names_ember(text, burn, plant):
    """Pure. True when the letter text holds the burn ember phrase or the plant ember's lead-in, case-insensitive: the
    phrase can open a clause and the game capitalises it there (visit 2, 2026-11-20: "...in its beak: A burning sprig")."""
    low = str(text or "").lower()
    return bool(low) and ((bool(burn) and burn.lower() in low) or (bool(plant) and plant.lower() in low))


def register(suite, V):
    """Adds the three chains to the Pyrelands suite. V is validation.py's namespace (its helpers and constants)."""

    def letters(t, label):
        r = t.bridge_call("jawa/letter_list") or {}
        if not isinstance(r, dict) or r.get("success") is False:
            V._unmeasured(t, "jawa/letter_list gave no answer: %r" % (r,))
        # the label comes back as a TaggedString object ({"RawText": ...}), never a bare string: compare its text (live
        # 2026-11-13, a sent letter read as 0 letters)
        text = lambda v: v.get("RawText") if isinstance(v, dict) else v
        return [l for l in (r.get("letters") or []) if text(l.get("label")) == label]

    def comp(t, hawk, members):
        r = t.bridge_call("jawa/comp_read", thing=hawk, comp="CompFireHawkSpread", members=members) or {}
        return (r.get("values") or {}) if isinstance(r, dict) else {}

    def carrying(t, hawk):
        return str(comp(t, hawk, "CarryingEmber").get("CarryingEmber", "")).strip().lower() == "true"

    def until_carrying(t, hawk, samples=100):
        for _ in range(samples):          # every 60 ticks, as the firehawk chain: a sortie is short
            V._wait(t, 60)
            if carrying(t, hawk):
                return True
        return False

    def static(t, typ, method, args=""):
        r = t.bridge_call("jawa/static_call", type=typ, method=method, args=args) or {}
        return r.get("result") if isinstance(r, dict) and r.get("success") else None

    def stage_fire(t, rect, dx=0):
        """Grass and a fire centred dx cells east of the anchor. The first fire burns the whole pad, so a later one goes on
        fresh ground with its own firebreak (live 2026-11-13: the second fire on the burnt pad refused all 16 cells)."""
        x, z = t.anchor
        x += dx
        if dx:
            rect = (x - 5, z - 5, 10, 10)
            V._firebreak(t, rect)
            V._soil(t, rect)
            t.bridge_call("jawa/set_fog", action="unfog", rect=V._rs(grown(rect, 4)))
        V._plants(t, "RM_FE_Plant_EmberGrass", rect)
        V._fire(t, (x - 2, z - 2, 4, 4), size=0.5)
        return x

    def _r6_stat(fields, stat):
        """A stat's value out of a get_defs `statBases` read (a list of {stat, value} rows, or 'Stat: v' strings)."""
        rows = (fields or {}).get("statBases") or []
        for row in rows if isinstance(rows, list) else []:
            name = row.get("stat") if isinstance(row, dict) else str(row).split(":")[0]
            val = row.get("value") if isinstance(row, dict) else str(row).split(":")[-1]
            if str(name).split("/")[-1].strip() == stat:
                try:
                    return float(val)
                except (TypeError, ValueError):
                    return None
        return None

    def _r6_letter_words(t, label, hawk):
        """sc_firehawk_rewards (g11): the first letter's label is RM_FireHawkSightedLabel's text and its text names the
        hawk (its LabelShortCap, read off the live pawn row) and the ember (RM_FireHawkEmberFromPlant with the source
        plant's label, or RM_FireHawkEmberFromBurn). jawa/letter_list carries no text, so rimworld/list_letters is read;
        a reply with no letter text is UNMEASURED."""
        with V._comp(t, "firehawk_letter_words"):
            r = t.bridge_call("rimworld/list_letters") or {}
            row = V._pawn_row(t, hawk) or {}
            if not V._live(t):
                return
            txt = lambda v: v.get("RawText") if isinstance(v, dict) else v  # noqa: E731
            rows = [l for l in (r.get("letters") or []) if txt(l.get("label")) == label]
            body = [txt(l.get("text") or l.get("Text") or l.get("body")) for l in rows]
            name = row.get("labelShortCap") or row.get("label") or row.get("name")
            burn = keyed("RM_FireHawkEmberFromBurn")
            plant = (keyed("RM_FireHawkEmberFromPlant") or "").split("{0}")[0]
            V._note(t, "the sighting letter's words", {"label": label, "texts": [str(b)[:400] for b in body],
                                                       "hawkLabel": name})
            if not rows:
                V._fail("no %r letter in the stack for its words" % label)
            if not body or not body[0]:
                V._unmeasured(t, "rimworld/list_letters gives no letter text: %r" % sorted((rows[0] or {}).keys()))
            if not name or str(name).lower() not in str(body[0]).lower():
                V._fail("the letter text does not name the hawk (LabelShortCap %r)" % name)
            if not letter_names_ember(body[0], burn, plant):
                V._fail("the letter text names no ember (%r or %r...)" % (burn, plant))

    def _r6_trophy_worth(t):
        """sc_firehawk_rewards (g11): the live RM_PristineFirehawkCrestfeather's MarketValue is above the live
        RM_FireHawk's own and its Beauty above 0 (get_defs statBases, the game's loaded defs). A hawk whose MarketValue
        is not in its statBases is UNMEASURED."""
        with V._comp(t, "crestfeather_worth_over_hawk"):
            d = V._get_defs(t, "ThingDef/%s;ThingDef/RM_FireHawk" % TROPHY, "statBases")
            if not V._live(t):
                return
            tv, tb, hv = _r6_stat(d.get(TROPHY), "MarketValue"), _r6_stat(d.get(TROPHY), "Beauty"), \
                _r6_stat(d.get("RM_FireHawk"), "MarketValue")
            V._note(t, "live MarketValue and Beauty", {"trophy": [tv, tb], "hawkMarketValue": hv})
            if hv is None or tv is None or tb is None:
                V._unmeasured(t, "a stat is not in the live statBases: trophy %r/%r, hawk %r" % (tv, tb, hv))
            if not tv > hv:
                V._fail("the crestfeather's MarketValue %.1f is not above the fire-hawk's %.1f" % (tv, hv))
            if not tb > 0:
                V._fail("the crestfeather's Beauty %.1f is not above 0" % tb)

    @suite.chain("firehawk_first_sighting_letter")
    @V._teardown(fire=True)
    def firehawk_first_sighting_letter(t):
        V._pad(t, V.PAD_HAWK)
        t.clear_area(size=V.TEST_SIZE)
        rect = V._rect(t)
        x, z = t.anchor
        label = keyed("RM_FireHawkSightedLabel")
        seen = {}
        with V._comp(t, "firehawk_first_sighting_letter_once"):
            V._set(t, {"burnLineEnabled": True, "fireHawkSpreadEnabled": True, "fireHawkSightingLetterEnabled": True})
            t.bridge_call("jawa/set_fog", action="unfog", rect=V._whole(t))
            V._firebreak(t, rect)
            V._soil(t, rect)
            # SITE (visit 2, 2026-11-20): a native fire-hawk carried an ember first and took the once-a-game letter
            # (lookTargets RM_FireHawk92656, not the staged hawk); the staged hawks are the only hawks on the map
            natives = [q.get("id") for q in (t.bridge_call("jawa/list_pawns", limit=500) or {}).get("pawns") or []
                       if q.get("kindDef") == "RM_FireHawk" and not q.get("dead")]
            for nid in natives:
                t.bridge_call("jawa/damage", thingId=nid, damageDef="Bomb", amount=9999)
            V._note(t, "native fire-hawks removed before staging", natives)
            V._note(t, "rearm", static(t, SIGHT, "ProbeRearmForLiveTest"))
            base = len(letters(t, label))
            stage_fire(t, rect)
            a = V._spawn_wild(t, "RM_FireHawk", x + 8, z)
            seen["hawk"] = a
            if V._live(t) and not until_carrying(t, a):
                V._unmeasured(t, "hawk %s never carried an ember in 6000 ticks beside a live fire: no sighting to letter" % a)
            V._wait(t, LOOK_WAIT)
            got = letters(t, label)
            V._note(t, "letters after the first carrying hawk", got)
            V._note(t, "state", static(t, SIGHT, "ProbeState"))
            if V._live(t):
                if len(got) - base != 1:
                    V._fail("%d new %r letters after hawk %s carried an ember on the home map, ruled exactly 1" % (len(got) - base, label, a))
                new = got[-1]
                if new.get("defName") != "ThreatSmall":
                    V._fail("the letter is %s, ruled ThreatSmall" % new.get("defName"))
                if a not in (new.get("lookTargetIds") or []):
                    V._fail("the letter does not point at hawk %s: %r" % (a, new.get("lookTargetIds")))
            # a second hawk, a fresh fire: the letter is once per game
            bx = stage_fire(t, rect, dx=30)
            b = V._spawn_wild(t, "RM_FireHawk", bx - 8, z)
            if V._live(t) and not until_carrying(t, b):
                V._unmeasured(t, "the second hawk %s never carried an ember: the once-only half is unjudged" % b)
            V._wait(t, LOOK_WAIT)
            if V._live(t) and len(letters(t, label)) - base != 1:
                V._fail("a second carrying hawk (%s) sent another letter: %d in all" % (b, len(letters(t, label)) - base))
        with V._comp(t, "firehawk_first_sighting_letter_toggle_off", toggle="fireHawkSightingLetterEnabled"):
            V._set(t, {"fireHawkSightingLetterEnabled": False})
            V._note(t, "rearm", static(t, SIGHT, "ProbeRearmForLiveTest"))
            before = len(letters(t, label))
            cx = stage_fire(t, rect, dx=-30)
            c = V._spawn_wild(t, "RM_FireHawk", cx, z + 8)
            if V._live(t) and not until_carrying(t, c):
                V._unmeasured(t, "hawk %s never carried an ember with the letter off: unjudged" % c)
            V._wait(t, LOOK_WAIT)
            state = static(t, SIGHT, "ProbeState")
            V._note(t, "state with the toggle off", state)
            if V._live(t) and (len(letters(t, label)) != before or "announced=True" in str(state)):
                V._fail("the toggle is off and a letter was sent (%d new; %s)" % (len(letters(t, label)) - before, state))
        V._independent(t)
        _r6_letter_words(t, label, seen.get("hawk"))   # the first letter is still in the stack
        t.screenshot(rect=rect)

    @suite.chain("firehawk_crestfeather_yield")
    def firehawk_crestfeather_yield(t):
        label, beauty, value, chance = trophy_def_stats()
        with V._comp(t, "firehawk_crestfeather_yield_and_stats", beyond_toggle=True):
            reply = static(t, TROPHY_PATCH, "ProbeButcherYield", "%d|%d" % (YIELD_N, YIELD_SEED))
            V._note(t, "butcher yield", reply)
            if not V._live(t):
                return
            if not str(reply or "").startswith("YIELD"):
                V._unmeasured(t, "ProbeButcherYield gave no YIELD line: %r" % (reply,))
            ok, why = yield_verdict(parse_kv(reply), YIELD_N, chance, beauty, value, label)
            if ok is None:
                V._unmeasured(t, why)
            if not ok:
                V._fail(why)
        V._independent(t)
        _r6_trophy_worth(t)

    @suite.chain("firehawk_amid_blaze")
    @V._teardown(fire=True)
    def firehawk_amid_blaze(t):
        """sc_firehawk_amid_blaze (bar firehawk_lights_ahead: a fire-hawk carries a burning twig ahead of the blaze). Visit 1,
        2026-12-10: a wild fire-hawk beside a burn of 60+ fires took RM_FireHawkCarryEmber, then Flee by +420 ticks and never
        carried (letter_exp_job): vanilla's JobGiver_AnimalFlee calls FleeUtility.FleeLargeFireJob(pawn, 60, 10, 24) for a
        wild animal, and on 0.3.0's Ignition-paced fire a real Burn holds hundreds of fires. The scene: a BLAZE_SIDE pad of
        ember grass ringed by a firebreak, lit whole; one wild fire-hawk HAWK_GAP cells east of its edge, native hawks
        removed. Valid opportunity: at the spawn, at least FLEE_FIRES fires stand within FLEE_RADIUS cells of the hawk (the
        large-fire flee's own trigger), else UNMEASURED. Success: the hawk carries an ember (CompFireHawkSpread.CarryingEmber).
        Forbidden: a Flee job before the carry while the blaze stands. A hawk that neither carries nor flees in the window is
        UNMEASURED (its cooldown or fuel pick, not the flee)."""
        V._pad(t, V.PAD_HAWK)
        t.clear_area(size=V.TEST_SIZE)
        x, z = t.anchor
        half = BLAZE_SIDE // 2
        pad = (x - half, z - half, BLAZE_SIDE, BLAZE_SIDE)
        hx, hz = x + half + HAWK_GAP, z

        def fires_near(cx, cz):
            r = t.bridge_call("jawa/list_things", defName="Fire", limit=20000) or {}
            fl = r.get("things") or []
            return sum(1 for f in fl if (int(f["x"]) - cx) ** 2 + (int(f["z"]) - cz) ** 2 <= FLEE_RADIUS ** 2)

        def stage_blaze():
            t.bridge_call("jawa/set_fog", action="unfog", rect=V._whole(t))
            natives = [q.get("id") for q in (t.bridge_call("jawa/list_pawns", limit=500) or {}).get("pawns") or []
                       if q.get("kindDef") == "RM_FireHawk" and not q.get("dead")]
            for nid in natives:
                t.bridge_call("jawa/damage", thingId=nid, damageDef="Bomb", amount=9999)
            V._note(t, "native fire-hawks removed before staging", natives)
            V._firebreak(t, pad)
            V._soil(t, pad)
            V._plants(t, "RM_FE_Plant_EmberGrass", pad)
            V._fire(t, pad, size=0.5)
            return V._spawn_wild(t, "RM_FireHawk", hx, hz)

        with V._comp(t, "firehawk_carries_amid_a_blaze"):
            V._set(t, {"pyrelandsEnabled": True, "fireHawkSpreadEnabled": True})
            hawk = stage_blaze()
            if not V._live(t):
                return
            near0 = fires_near(hx, hz)
            V._note(t, "the blaze at the hawk's spawn", {"hawk": hawk, "at": [hx, hz], "pad": list(pad), "firesWithin20": near0})
            if near0 < FLEE_FIRES:
                V._unmeasured(t, "no opportunity: %d fires within %d cells of the hawk at its spawn (the large-fire flee needs %d)"
                              % (near0, FLEE_RADIUS, FLEE_FIRES))
            seq, carried, fled = [], None, None
            for i in range(BLAZE_SAMPLES):
                V._wait(t, 60)
                tick = (i + 1) * 60
                job, cr = V._job_of(t, hawk), carrying(t, hawk)
                if not seq or seq[-1][1] != job or cr:
                    seq.append((tick, job, cr, fires_near(hx, hz)))
                if cr:
                    carried = tick
                    break
                if job == "Flee" and fled is None:
                    fled = (tick, seq[-1][3])
            V._note(t, "the hawk's jobs (tick, job, carrying, fires within 20 of its spawn)", seq)
            print("[blaze-check] hawk %s: carried at %r, fled at %r, fires within %d at spawn %d (limit >= %d), cases 1"
                  % (hawk, carried, fled, FLEE_RADIUS, near0, FLEE_FIRES), flush=True)
            if fled is not None and (carried is None or fled[0] < carried):
                V._fail("the fire-hawk fled the blaze (Flee at +%d ticks, %d fires within %d cells of its spawn) instead of "
                        "carrying an ember ahead of it" % (fled[0], fled[1], FLEE_RADIUS))
            if carried is None:
                V._unmeasured(t, "the hawk neither carried nor fled in %d ticks: no reading of the flee" % (BLAZE_SAMPLES * 60))

        with V._comp(t, "firehawk_flees_blaze_with_master_off", toggle="pyrelandsEnabled"):
            V._set(t, {"pyrelandsEnabled": False, "fireHawkSpreadEnabled": True})
            t.clear_area(size=V.TEST_SIZE)
            hawk = stage_blaze()
            if not V._live(t):
                return
            near = fires_near(hx, hz)
            if near < FLEE_FIRES:
                V._unmeasured(t, "master-off control has only %d fires within %d cells of the hawk"
                              % (near, FLEE_RADIUS))
            for i in range(BLAZE_SAMPLES):
                V._wait(t, 60)
                if V._job_of(t, hawk) == "Flee" and fires_near(hx, hz) >= FLEE_FIRES:
                    V._note(t, "the hawk fled with the master off", {"hawk": hawk, "tick": (i + 1) * 60})
                    break
            else:
                V._fail("the hawk took no Flee job while the blaze stood with Mod enabled off and spread on")

    @suite.chain("firehawk_mapwide_carry")
    @V._teardown(fire=True)
    def firehawk_mapwide_carry(t):
        V._pad(t, V.PAD_HAWK)
        x, z = t.anchor
        sx, sz = V._map_size(t)
        source = (x - 4, z - 4, 8, 8)
        near = (x + 12, z - 3, 6, 6)                       # inside the old 18-cell carry: must NOT win
        far = (sx - 50, sz // 2 - 15, 30, 30)              # the largest fuel on the map, ~150 cells off on a 250 map
        try:
            with V._comp(t, "firehawk_ember_lands_in_the_largest_far_patch"):
                V._set(t, {"burnLineEnabled": False, "fireHawkSpreadEnabled": True})
                # A small prepared site, no whole-map plant clear (live 2026-11-13: one CLEAR outran the bridge's 30 s limit;
                # 13 strips fit but cost the chain 40 s). The hawk's fuel is "easily found" only off fog, so refogging the map
                # hides every natural plant and the three staged patches are the only fuel it can see.
                r = t.bridge_call("jawa/set_fog", action="refog", rect=V._whole(t)) or {}
                if V._live(t) and r.get("success") is False:
                    V._unmeasured(t, "jawa/set_fog refog of the whole map failed: %r" % (r,))
                for rect in (source, near, far):
                    V._firebreak(t, rect)
                    V._soil(t, rect)
                    V._plants(t, "RM_FE_Plant_EmberGrass", rect)
                    t.bridge_call("jawa/set_fog", action="unfog", rect=V._rs(grown(rect, 4)))
                hawk = V._spawn_wild(t, "RM_FireHawk", x - 10, z)
                # The pick the sortie will make, read before the fire is lit (a STATE read through the job-giver's own search).
                pick = static(t, PICK, "ProbeFuelPick", "%s|%d,%d" % (hawk, x, z))
                V._note(t, "predicted pick", {"probe": pick})
                V._fire(t, (x - 2, z - 2, 4, 4), size=0.5)
                drop, seen_job = None, False
                for _ in range(200):                           # 12000 ticks: a map-length carry is long
                    V._wait(t, 60)
                    seen_job = seen_job or V._job_of(t, hawk) == V.FIRE_HAWK_JOB
                    vals = comp(t, hawk, "drops,lastDropCell,lastDropLit")
                    if str(vals.get("drops", "0")).strip() not in ("", "0"):
                        drop = parse_cell(vals.get("lastDropCell"))
                        V._note(t, "first drop", vals)
                        break
                V._note(t, "patches", {"source": source, "near": near, "far": far, "map": (sx, sz)})
                if not V._live(t):
                    return
                predicted = parse_pick(pick)
                if predicted is not None and not in_rect(predicted, far):
                    V._fail("the fuel pick for an ember from %d,%d is %s, not in the far patch %r (probe: %s)" % (x, z, predicted, far, pick))
                if drop is None:
                    if seen_job:
                        V._fail("hawk %s took the ember job and dropped nothing in 12000 ticks" % hawk)
                    V._unmeasured(t, "hawk %s never started an ember sortie beside a live fire (probe: %s)" % (hawk, pick))
                if not in_rect(drop, far):
                    where = "the near patch" if in_rect(drop, near) else "the source patch" if in_rect(drop, source) else "outside every patch"
                    V._fail("the ember landed at %s, in %s; the largest fuel is the far patch %r" % (drop, where, far))
        finally:
            try:
                V._session_call(t, "jawa/set_fog", action="unfogAll")      # the site's fog must not leak into later chains
            except Exception:   # noqa: BLE001 - a leak shows in the next chain's own fog reads
                pass


def selftest():
    bad = []
    kv = parse_kv("YIELD n=400 seed=1 trophies=140 products=1200 chance=0.35 beauty=40 marketValue=350 stackLimit=5 label=pristine firehawk crestfeather")
    if kv.get("label") != "pristine firehawk crestfeather" or kv.get("trophies") != "140":
        bad.append("parse_kv %r" % kv)
    cases = [
        (dict(kv), True),
        (dict(kv, trophies="0"), False),
        (dict(kv, trophies="60"), False),
        (dict(kv, beauty="-4"), False),
        (dict(kv, marketValue="180"), False),
        (dict(kv, label="pristine emberhawk crestfeather"), False),
        ({}, None),
    ]
    for k, want in cases:
        ok, why = yield_verdict(k, 400, 0.35, 40.0, 350.0, "pristine firehawk crestfeather")
        if ok is not want:
            bad.append("yield_verdict %r -> %r (%s), want %r" % (k, ok, why, want))
    if parse_cell("(12, 0, 200)") != (12, 200) or parse_cell("(-1000, -1000, -1000)") is not None or parse_cell(None) is not None:
        bad.append("parse_cell")
    if parse_pick("pick=212,124 fuelCells=900 bucket=8") != (212, 124) or parse_pick("pick=none fuelCells=0") is not None or parse_pick(None) is not None:
        bad.append("parse_pick")
    if grown((10, 20, 6, 6), 4) != (6, 16, 14, 14):
        bad.append("grown")
    if not in_rect((5, 5), (0, 0, 6, 6)) or in_rect((6, 5), (0, 0, 6, 6)) or in_rect(None, (0, 0, 6, 6)):
        bad.append("in_rect")
    if keyed("RM_FireHawkSightedLabel") != "Fire-hawk carrying an ember":
        bad.append("keyed label %r" % keyed("RM_FireHawkSightedLabel"))
    if trophy_def_stats() != ("pristine firehawk crestfeather", 40.0, 350.0, 0.35):
        bad.append("trophy_def_stats %r" % (trophy_def_stats(),))
    for b in bad:
        print("SELFTEST FAIL", b)
    print("firehawk_rewards_live selftest: %s" % ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    import sys
    sys.exit(selftest() if sys.argv[1:2] == ["--selftest"] else (print(__doc__) or 0))
