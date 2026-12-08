"""modcheck.helpers -- repeatable, verified situational helpers for northstar scripts.

Design: design/RimMandrake/northstar_helpers_plan.md section 4, as revised by section 10 (GPT review)
and corrected by section 11 (shapes MEASURED live 2026-10-01). Rules every helper obeys:

  * EXACT-ID. Nothing is killed, resurrected or healed by category or blast radius. The route that
    works on hostiles and wolves is `jawa/pawn_force_incapacitate action=kill` (measured). `jawa/damage
    Cut 500` reported success and left a raider standing, which is why verification is mandatory.
  * VERIFIED BY READ-BACK. `success:true` is never the proof (it is the commonest bridge lie). Every
    helper re-reads the world and returns a `HelperResult`; a helper that cannot show its effect
    raises `HelperUnverified`.
  * CONVERGES, NOT "IDEMPOTENT". Calling a helper twice leaves the world in the same verified
    postcondition; side effects (a corpse, a cleared incident) are recorded in the result.
  * TRANSACTIONAL SETTINGS. Debug/difficulty values are recorded BEFORE the first mutation and
    restored exactly (and verified) in `finally`.
  * BASELINE-DELTA RESTORE. Only hediffs that appeared after the baseline are reversed; nothing
    here wipes memories or "heals to perfect".
  * NO HIDDEN CLOCK. Helpers never step the game; the only tick-moving verb is in clockgate.

`session` is any object with `call(tool, **params) -> dict` (a rimdrive Session, or
`rimdrive.fake.FakeWorld` in the selftest).
"""
import os
import sys

import clockgate

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # Utils: wrapup_debt
import wrapup_debt  # noqa: E402  forced settings stay on the wrap-up's register until restored

# MEASURED 2026-10-01: injuries that a restore may remove. Anything else (implants, addictions,
# immunity, pregnancy, genes) is never touched.
INJURY_DEFS = frozenset(["Cut", "Stab", "Scratch", "Bite", "Gunshot", "Burn", "Frostbite", "Crack",
                         "Bruise", "Shredded", "Crush", "Blunt", "Hypothermia", "Heatstroke",
                         "BloodLoss", "Flu", "Plague", "FoodPoisoning", "Malaria", "Infection",
                         "WoundInfection", "Malnutrition"])
RESTORE_NEEDS = ("Food", "Rest", "Joy")   # Mood is derived; it is never a restore target


class HelperUnverified(RuntimeError):
    """A helper acted but could not show the effect on a re-read."""


class HelperResult(object):
    def __init__(self, name, acted=0, verified=False, residue=None, evidence=None):
        self.name = name
        self.acted = acted
        self.verified = verified
        self.residue = list(residue or [])
        self.evidence = dict(evidence or {})

    def as_dict(self):
        return {"name": self.name, "acted": self.acted, "verified": self.verified,
                "residue": self.residue, "evidence": self.evidence}

    def __repr__(self):
        return "HelperResult(%s acted=%d verified=%s residue=%d)" % (
            self.name, self.acted, self.verified, len(self.residue))


# ------------------------------------------------------------------ reads
def read_pawns(session, health=True):
    """All pawn rows including corpses; raises HelperUnverified if the listing is truncated (a
    truncated list must never be read as 'the pawn is gone')."""
    r = session.call("jawa/list_pawns", includeHealth=health, includeCorpses=True, limit=500)
    if not r.get("success"):
        raise HelperUnverified("list_pawns failed: %s" % r.get("message"))
    if r.get("truncated"):
        raise HelperUnverified("list_pawns truncated (%s beyond the limit): refusing to act on a "
                               "partial roster" % r.get("truncated"))
    return r["pawns"]


def is_colonist(row):
    # MEASURED: the colony Husky has isPlayer=True; a colonist is a humanlike player pawn.
    return bool(row.get("isPlayer")) and row.get("intelligence") == "Humanlike"


def is_hostile(row):
    return bool(row.get("hostile")) and not row.get("dead")


def is_wildlife(row):
    # MEASURED: a factionless wolf reads hostile=False, so predators are found by this, not `hostile`.
    return (row.get("faction") is None and row.get("intelligence") == "Animal"
            and not row.get("dead") and row.get("spawned", True))


def is_stranger(row):
    return (row.get("faction") is None and row.get("intelligence") == "Humanlike"
            and not row.get("dead") and row.get("spawned", True))


def read_settings(session):
    r = session.call("jawa/debug_settings", action="list")
    if not r.get("success"):
        raise HelperUnverified("debug_settings list failed: %s" % r.get("message"))
    return dict((f["name"], f["value"]) for f in r["fields"])


# ------------------------------------------------------------------ transaction
class SettingsTransaction(object):
    """Record pre-mutation debug + difficulty values FIRST, change them through `set`, restore exactly
    on exit. The pre-values are read before the first write, so a half-failed prepare still restores
    to what a human had, not to a value this harness wrote."""

    DIFFICULTY_KEYS = ("threatScale", "allowBigThreats")

    def __init__(self, session):
        self.session = session
        self.pre_debug = {}
        self.pre_difficulty = {}
        self.touched_debug = []
        self.touched_difficulty = []
        self.restored = False
        # (label, fn) run at restore, newest first: things a profile ARMED that are not debug/difficulty values
        # (the wild-spawner block). A cleanup that fails is a restore problem, reported like one.
        self.cleanups = []
        self.debt = None

    def plan(self):
        """The bridge writes restore() would make, as data (WRAPUP_SETTINGS_DEBT_RESTORE_TIDY_ELF): a kill between a
        change and restore() leaves the debt on the register, and wrapup.restore replays this when the next
        bridge hold is released (`rimflow bridge release`).
        Without it the debt's undo was prose and nothing could pay it once filed. A cleanup with no step is named in
        the debt's `unplanned`, so the replay never pays what it could not undo."""
        steps = [st for _, _, st in reversed(self.cleanups) if st]
        steps += [wrapup_debt.step("jawa/debug_settings", action="set", field=f, value=self.pre_debug[f])
                  for f in dict.fromkeys(self.touched_debug)]
        if self.touched_difficulty:
            steps.append(wrapup_debt.step("jawa/difficulty_tune", **dict(
                (k, self.pre_difficulty[k]) for k in dict.fromkeys(self.touched_difficulty))))
        return steps

    def _owe(self, what):
        # owed from the first change until restore() reads every value back: a kill between them leaves it filed
        if self.debt is None:
            self.debt = wrapup_debt.owe("setting", "SettingsTransaction forced %s" % what,
                                        "set it back to its pre-run value (debug_settings / difficulty_tune; "
                                        "difficulty was %r)" % (self.pre_difficulty,))

    def _replan(self):
        # after each change is recorded (touched_* / cleanups), so the plan covers it before the write is sent
        wrapup_debt.amend(self.debt, {"plan": self.plan(),
                                      "unplanned": [label for label, _, st in self.cleanups if not st]})

    def __enter__(self):
        self.pre_debug = read_settings(self.session)
        r = self.session.call("jawa/difficulty_tune")        # no args == read (measured)
        if r.get("success"):
            self.pre_difficulty = dict((k, r["before"][k]) for k in self.DIFFICULTY_KEYS if k in r["before"])
        return self

    def set_debug(self, field, value):
        if field not in self.pre_debug:
            raise HelperUnverified("debug field %r not present in debug_settings list" % field)
        self._owe("debug %s=%r" % (field, value))
        self.touched_debug.append(field)
        self._replan()
        r = self.session.call("jawa/debug_settings", action="set", field=field, value=value)
        now = read_settings(self.session).get(field)
        if now != value:
            raise HelperUnverified("debug_settings %s: asked %r, read back %r (success=%s)"
                                   % (field, value, now, r.get("success")))

    def set_difficulty(self, **kw):
        for k in kw:
            if k not in self.pre_difficulty:
                raise HelperUnverified("difficulty key %r not readable" % k)
        self._owe("difficulty %r" % (kw,))
        self.touched_difficulty.extend(kw)
        self._replan()
        r = self.session.call("jawa/difficulty_tune", **kw)
        after = r.get("after") or {}
        for k, v in kw.items():
            if after.get(k) != v:
                raise HelperUnverified("difficulty_tune %s: asked %r, read back %r" % (k, v, after.get(k)))

    def on_restore(self, label, fn, step=None):
        """`step` (wrapup_debt.step) is the same undo as a bridge write, for the replay after a kill."""
        self._owe(label)
        self.cleanups.append((label, fn, step))
        self._replan()

    def restore(self):
        problems = []
        for label, fn, _ in reversed(self.cleanups):
            try:
                if fn() is False:
                    problems.append("%s not undone" % label)
            except Exception as e:                              # noqa: BLE001 - reported, never swallowed silently
                problems.append("%s cleanup raised %r" % (label, e))
        self.cleanups = []
        for f in set(self.touched_debug):
            want = self.pre_debug[f]
            self.session.call("jawa/debug_settings", action="set", field=f, value=want)
            if read_settings(self.session).get(f) != want:
                problems.append("debug %s not restored to %r" % (f, want))
        if self.touched_difficulty:
            kw = dict((k, self.pre_difficulty[k]) for k in set(self.touched_difficulty))
            r = self.session.call("jawa/difficulty_tune", **kw)
            after = r.get("after") or {}
            for k, v in kw.items():
                if after.get(k) != v:
                    problems.append("difficulty %s not restored to %r" % (k, v))
        self.restored = True
        if problems:
            raise HelperUnverified("; ".join(problems))
        wrapup_debt.paid(self.debt)
        self.debt = None

    def __exit__(self, et, ev, tb):
        self.restore()
        return False


# ------------------------------------------------------------------ helpers
def companion_available(session):
    """True iff the situational companion answers (jawa/pawn_census with limit=1 succeeds). Probed once per
    Watch; a missing companion DLL means the detectors fall back to inference, never to silence."""
    try:
        r = session.call("jawa/pawn_census", limit=1) or {}
    except Exception:                                           # noqa: BLE001
        return False
    return bool(r.get("success"))


def pause(session):
    clockgate.ensure_paused(session)
    return HelperResult("pause", acted=0, verified=True)


def storyteller_off(session, tx):
    """Stop NEW incidents and clear queued ones. NOT a general event freeze (GPT review, plan section
    10): quests, site logic and mod tickers can still raid. The queue clear is global (no selective
    removal exists yet: gap G6), so it is recorded in evidence."""
    tx.set_debug("enableStoryteller", False)
    tx.set_difficulty(threatScale=0.0, allowBigThreats=False)
    r = session.call("jawa/incident_queue_clear")
    return HelperResult("storyteller_off", acted=1, verified=True,
                        evidence={"cleared_count": r.get("clearedCount"), "cleared": r.get("cleared")})


def _try_call(session, tool, **p):
    """-> (result or None, error text or None). A missing tool is an answer ('unavailable'), never a crash."""
    try:
        r = session.call(tool, **p)
    except Exception as e:                                      # noqa: BLE001
        return None, "%s: %s" % (type(e).__name__, e)
    if not isinstance(r, dict) or r.get("success") is False:
        return None, "success=false: %s" % ((r or {}).get("message") if isinstance(r, dict) else r)
    return r, None



def fast_advance(session, n, margin=400, chunk_ms=8000, rate=400.0, stall_chunks=2, speed=4):
    """Run the clock fast toward start+n-margin and leave the game paused; the caller steps the rest exactly.
    -> (start, now, why): why is None when the fast run got within `margin`, else why it gave up ('clock unreadable',
    'play_for refused: ...', 'stalled at N'), and the caller steps whatever is left (or reports the clock).

    MODCHECK_ULTRAFAST_CLOCK_STALL_1: the seven validation _wait helpers called rimworld/set_time_speed Ultrafast and
    polled; no modcheck result (47 files, 2026-10-07) records one successful Ultrafast wait. That tool reports the speed
    it set and leaves the game PAUSED (skills/rimbridge/references/silent-failures.md, MEASURED 2026-08-26).
    rimworld/play_for runs the game for a wall-clock window at a speed and returns (MEASURED ~400 ticks/s at speed 4 =
    Ultrafast, 2026-10-09, by the old play_for scenes/scenelib.run), so this drives play_for in bounded windows sized from the observed
    rate, reading ticksGame after each, and stops after `stall_chunks` windows in a row that moved nothing."""
    def ticks():
        try:
            return (session.call("rimworld/get_game_info") or {}).get("ticksGame")
        except Exception:                                       # noqa: BLE001
            return None

    start = ticks()
    if start is None:
        return None, None, "clock unreadable"
    goal = start + int(n) - int(margin)
    now, last, stalls, why = start, start, 0, None
    try:
        while now < goal:
            ms = int(min(chunk_ms, max(200, (goal - now) / max(rate, 1.0) * 1000.0)))
            try:
                r = session.call("rimworld/play_for", durationMs=ms, speed=speed)
            except Exception as e:                              # noqa: BLE001
                why = "play_for refused: %s: %s" % (type(e).__name__, str(e)[:200])
                break
            if isinstance(r, dict) and r.get("success") is False:
                why = "play_for refused: %s" % str(r.get("error") or r.get("message") or r)[:200]
                break
            now = ticks()
            if now is None:
                why = "clock unreadable"
                break
            if now > last:
                # The fastest rate seen sizes the next window, so a window
                # undershoots (the loop runs again) rather than overshoots.
                rate = max(rate, (now - last) * 1000.0 / ms)
                stalls, last = 0, now
            else:
                stalls += 1
                if stalls >= stall_chunks:
                    why = "stalled at %d" % now
                    break
    finally:
        try:
            session.call("jawa/set_game_speed", speed="Paused")
        except Exception:                                       # noqa: BLE001
            pass
    return start, now, why

# Sources the quiet profile does NOT stop (GPT review s2, Opus review findings 5 and 13). Listed on every report so
# "quiet" is never read as "closed": a pawn from one of these is still a visitor, and the Watch records + removes it.
QUIET_NOT_SUPPRESSED = (
    "active quests and their parts (never ended by default: ending a quest changes the world)",
    "scenario parts (ScenPart_CreateIncident ticks outside the storyteller)",
    "existing game conditions, map/world/game components and mod tickers",
    "hives and other pawn-spawning structures, births, egg hatching, breeders",
    "pending drop pods / shuttles / transporters, caravans and world pawns arriving",
    "weather transitions, fires, existing hostile behaviour",
)


def quiet_world(session, tx, wild_spawner=True, log_raids=True):
    """The quiet-world profile for validation runs (map awareness phase 1e). Wires what exists and READS BACK what
    was actually suppressed -- a configured flag is not proof a path obeyed it:
      * storyteller_off + random_events_off (existing helpers; random_events_off also removes the Sickly trait from
        player colonists, whose own disease roll no DebugSettings field gates: disease_traits_off);
      * DebugSettings.logRaidInfo = true: observation, not suppression -- every raid through
        IncidentWorker_Raid logs `Raid: <faction> <arrival> <strategy> ...` to Player.log (field VERIFIED in
        decompiled 1.6 DebugSettings via RimSage 2026-10-10; the log line per the Opus review, IncidentWorker_Raid);
      * wild-animal replenishment blocked with `jawa/wild_spawner_block` (companion, THING_LOOKUP_BUILD_OWNER_IS_NOT_PAINTER)
        when the tool exists, released by the transaction on exit; 'unavailable' otherwise, never assumed;
      * quests are NOT touched (GPT s2: ending a quest is destructive setup).
    Never raises for an unavailable piece: the evidence says which piece is missing."""
    ev = {"profile": "isolated", "quests": "not touched", "notSuppressed": list(QUIET_NOT_SUPPRESSED)}
    st = storyteller_off(session, tx)
    re_ = random_events_off(session, tx)
    ev["storyteller"] = st.evidence
    if log_raids:
        if "logRaidInfo" in tx.pre_debug:
            tx.set_debug("logRaidInfo", True)
            ev["logRaidInfo"] = "on"
        else:
            ev["logRaidInfo"] = "unavailable: field not in debug_settings list"
    if wild_spawner:
        r, err = _try_call(session, "jawa/wild_spawner_block", action="block")
        if err:
            ev["wildSpawner"] = "unavailable: %s" % err
        else:
            tx.on_restore("wild_spawner_block", lambda: bool((_try_call(session, "jawa/wild_spawner_block",
                                                                        action="release")[0] or {}).get("blocked") is False),
                          step=wrapup_debt.step("jawa/wild_spawner_block", expect={"blocked": False}, action="release"))
            g, gerr = _try_call(session, "jawa/wild_spawner_block", action="get")
            ev["wildSpawner"] = ("blocked (read back)" if g and g.get("blocked") is True
                                 else "UNVERIFIED: asked to block, read back %r" % ((g or {}).get("blocked") if g else gerr))
    settings = read_settings(session)
    ev["readBack"] = dict((k, settings.get(k)) for k in ("enableStoryteller", "enableRandomMentalStates",
                                                         "enableRandomDiseases", "logRaidInfo") if k in settings)
    d, _ = _try_call(session, "jawa/difficulty_tune")
    if d:
        ev["readBack"].update(dict((k, (d.get("before") or {}).get(k)) for k in ("threatScale", "allowBigThreats")))
    q, qerr = _try_call(session, "jawa/incident_queue_peek")
    ev["incidentQueueAfterClear"] = len(q.get("queue") or []) if q else "unavailable: %s" % qerr
    verified = (ev["readBack"].get("enableStoryteller") is False and ev["readBack"].get("enableRandomMentalStates") is False
                and (not log_raids or ev.get("logRaidInfo") != "on" or ev["readBack"].get("logRaidInfo") is True)
                and not str(ev.get("wildSpawner", "")).startswith("UNVERIFIED"))
    ev["diseaseTraits"] = re_.evidence.get("diseaseTraits")
    residue = [] if verified else ["read-back disagrees: %s" % ev["readBack"]]
    residue += ["sickly sweep: %s" % x for x in re_.residue]
    return HelperResult("quiet_world", acted=st.acted + re_.acted, verified=verified and re_.verified,
                        residue=residue, evidence=ev)


def quiet_site_map(session, keep_defs=()):
    """The map half of the shared quiet-site profile (modcheck/quiet_site.py): vanish hostile THREAT STRUCTURES (the
    vitals monitor's own classifier) and mark proximity letters sent, via the companion's jawa/quiet_site. A companion
    without the tool is 'unavailable' in evidence, never assumed done."""
    r, err = _try_call(session, "jawa/quiet_site", action="apply", clearThreats=True, proximityLetters=True,
                       keepDefs=",".join(keep_defs))
    if err:
        return HelperResult("quiet_site_map", verified=True, evidence={"quietSite": "unavailable: %s" % err})
    ev = {"removed": [(x.get("def"), x.get("id")) for x in r.get("removed") or []],
          "threatsAfter": r.get("threatsAfter"), "lettersUnsentAfter": r.get("lettersUnsentAfter")}
    ok = r.get("threatsAfter") == 0 and r.get("lettersUnsentAfter") == 0
    return HelperResult("quiet_site_map", acted=len(ev["removed"]), verified=ok,
                        residue=[] if ok else ["read-back: %s" % ev], evidence=ev)


def remove_visitors(session, ids):
    """The owner's rule (2026-10-10): an unexpected visitor is removed and the run carries on. Exact ids, Destroy
    (Vanish): no death, no corpse, no death action (a killed Toughspike divides into flyers that land in the NEXT
    chain, MEASURED 2026-10-05). Verified by re-read; leftovers are residue."""
    return _kill_ids(session, set(ids), "remove_visitors", lambda r: not r.get("dead"), action="vanish")


# Trait degrees whose TraitDegreeData.randomDiseaseMtbDays > 0 (rimsage, 1.6 Traits_Spectrum.xml: only Immunity -1,
# "sickly", 30 days). Pawn_HealthTracker rolls that disease for the pawn itself, with NO DebugSettings gate:
# enableRandomDiseases gates only StorytellerComp_Disease. MEASURED (HARNESS_REPAIR_CAUSE_6236AE26_2): both support
# colonists of the Pyrelands visit5 site save are sickly, and five SteveDesktop attempts lost one to Plague 0.9.
DISEASE_TRAITS = (("Immunity", -1),)


def colonists_every_map(session):
    """-> (rows, None) or (None, why): the player's live-or-dead humanlike colonist rows of EVERY map, each with
    pawnId, dead, humanlike, factionIsPlayer and mapIndex.
    RIMMANDRAKE_READ_COLONISTS_ON_MAIN_THREAD_SITE_HOLD_VOIDS: RimWorld 1.7's MapPawns.AssertMainThread refuses
    rimworld/list_colonists currentMapOnly=False ('Accessing map pawns off main thread', Steve1 2026-12-05: 6 Graffiti
    chains void), so the roster comes from the companion's main-thread jawa/colonists_every_map. A companion built
    before that tool falls back to rimworld/list_colonists; when both fail, the why names both answers. A roster row
    that threw in the game (readErrors) makes the whole roster unread: could not look is never a smaller colony."""
    r, err = _try_call(session, "jawa/colonists_every_map")
    if r is not None and isinstance(r.get("colonists"), list):
        if r.get("readErrors"):
            return None, "jawa/colonists_every_map could not read %s" % r["readErrors"]
        return r["colonists"], None
    why = err or "jawa/colonists_every_map gave no colonists[]: %s" % str(r)[:120]
    r, err2 = _try_call(session, "rimworld/list_colonists", currentMapOnly=False)
    if r is not None and isinstance(r.get("colonists"), list):
        return r["colonists"], None
    return None, "jawa/colonists_every_map: %s; rimworld/list_colonists currentMapOnly=False: %s" % (
        why, err2 or "no colonists[] in %s" % str(r)[:120])


def disease_traits_off(session):
    """Remove each DISEASE_TRAITS degree from every live player colonist (jawa/pawn_traits remove), read back by list.
    Verified only when every colonist's traits were read after the act and none holds one: a colonist whose traits
    could not be read is residue ('could not look' is never clean). The removal is a change to the map (a reload of
    the save undoes it), so nothing is restored.
    The roster is EVERY map's (rimworld/list_colonists currentMapOnly=False; jawa/pawn_traits finds a pawn on any map):
    modcheck's site hold runs at chain start, before the chain makes its site current, and a current-map roster swept
    map 0's colonists and missed sickly Raptor on the Pyrelands site, map 1 (J20261125T175432Z-148e38, 2026-11-25).
    The roster is read on the game's main thread (colonists_every_map)."""
    rows, err = colonists_every_map(session)
    if rows is None:
        return HelperResult("disease_traits_off", verified=False, residue=["colonists of every map unread: %s" % err])
    cols = []
    for c in rows:
        pid = str(c.get("pawnId") or "")
        pid = pid[6:] if pid.startswith("Thing_") else pid
        if pid and not c.get("dead") and c.get("humanlike") is not False and c.get("factionIsPlayer") is not False:
            cols.append(pid)
    removed, residue, seen = [], [], {}
    for pid in cols:
        r, err = _try_call(session, "jawa/pawn_traits", pawn=pid, action="list")
        before = _trait_rows(r)
        if before is None:
            residue.append("%s: traits unread: %s" % (pid, err or "no traits list in %s" % str(r)[:120]))
            continue
        seen[pid] = ["%s %s" % (d, deg) for d, deg in before]
        for d, deg in DISEASE_TRAITS:
            if (d, deg) in before:
                rr, err = _try_call(session, "jawa/pawn_traits", pawn=pid, action="remove", trait=d)
                if rr is not None and rr.get("removed"):
                    removed.append((pid, "%s %d" % (d, deg)))
        after = _trait_rows(_try_call(session, "jawa/pawn_traits", pawn=pid, action="list")[0])
        if after is None:
            residue.append("%s: traits unread after the removal" % pid)
            continue
        left = ["%s %s" % t for t in after if t in DISEASE_TRAITS]
        if left:
            residue.append("%s still holds %s" % (pid, left))
    return HelperResult("disease_traits_off", acted=len(removed), verified=not residue, residue=residue,
                        evidence={"colonists": len(cols), "removed": removed, "seen": seen})


def _trait_rows(reply):
    """A jawa/pawn_traits reply -> [(def, degree int or the raw text)], or None when it holds no traits list (a reply
    with no answer is 'could not look', never 'no trait'). The companion gives a degree as an int in `traits` and as
    text in its readBack rows, so a numeric text degree is read as its int."""
    if not isinstance(reply, dict) or not isinstance(reply.get("traits"), list):
        return None
    out = []
    for t in reply["traits"]:
        deg = t.get("degree") if isinstance(t, dict) else None
        try:
            deg = int(deg)
        except (TypeError, ValueError):
            pass
        out.append((t.get("def") if isinstance(t, dict) else None, deg))
    return out


def random_events_off(session, tx):
    tx.set_debug("enableRandomMentalStates", False)
    tx.set_debug("enableRandomDiseases", False)
    d = disease_traits_off(session)
    return HelperResult("random_events_off", acted=2 + d.acted, verified=d.verified, residue=d.residue,
                        evidence={"diseaseTraits": d.evidence})


# QUIET_SITE_FIX_JAILBREAK_BY_VANISHING: validation_core.keep_pawns_on_map fills this SHARED set with the staged pawns of a
# map the run did not make (review-save animals, hostile-faction prisoners); the bulk removers below never touch them.
KEEP_PAWNS = set()


def _kill_ids(session, ids, name, pick, passes=2, action="kill"):
    """Kill exact ids with pawn_force_incapacitate; re-read; retry once; leftovers are residue.
    action="vanish" removes them with no death at all (see kill_hostiles)."""
    acted = 0
    done = set()
    for _ in range(passes):
        rows = [r for r in read_pawns(session, health=False) if r["id"] in ids and pick(r)]
        if not rows:
            break
        for r in rows:
            session.call("jawa/pawn_force_incapacitate", pawn=r["id"], action=action)
            acted += 1
            done.add(r["id"])
    left = [r["id"] for r in read_pawns(session, health=False) if r["id"] in ids and pick(r)]
    return HelperResult(name, acted=acted, verified=not left, residue=left,
                        evidence={"targeted": sorted(done)})


def kill_hostiles(session, expected_ids=()):
    """Remove hostiles WITHOUT a death. MEASURED 2026-10-05 (FlowWorks extensions, 4 chains UNMEASURED on
    "hostile_pawns: Fingerspike x3"): killing an Anomaly Toughspike/Trispike runs DeathActionWorker_Divide,
    which launches smaller fleshbeasts as flyers that LAND after the bland check, inside the next chain --
    the harness bred the surprise it then reported. Same family as the boomalope (kill_wildlife)."""
    exp = set(expected_ids) | KEEP_PAWNS
    ids = set(r["id"] for r in read_pawns(session, health=False) if is_hostile(r) and r["id"] not in exp)
    return _kill_ids(session, ids, "kill_hostiles", is_hostile, action="vanish")


def kill_wildlife(session, expected_ids=()):
    """Remove wild animals WITHOUT killing them. MEASURED 2026-10-01: one dead Boomalope made 25 fires in 5
    ticks (39 by 30), and a fresh quicktest map carries explosive wildlife -- the harness's own kill was the
    source of the scattered fires, the "122 fires in 120 ticks" reading and a Droidworks fire surprise, all
    previously "unknown why". `jawa/destroy_bulk filter=factionlessAnimals` removes them with no death, no
    corpse and no detonation (fires stayed 0). It has no exclusion list, so it is used only when no expected
    animal is on the map; otherwise animals are killed per exact id and the caller MUST extinguish afterwards
    (prepare_bland_map orders it so)."""
    exp = set(expected_ids) | KEEP_PAWNS
    rows = [r for r in read_pawns(session, health=False) if is_wildlife(r)]
    ids = set(r["id"] for r in rows if r["id"] not in exp)
    if not ids:
        return HelperResult("kill_wildlife", acted=0, verified=True, evidence={"route": "none-needed"})
    if not any(r["id"] in exp for r in rows):
        r = session.call("jawa/destroy_bulk", filter="factionlessAnimals", dryRun=False)
        left = [x["id"] for x in read_pawns(session, health=False) if x["id"] in ids and is_wildlife(x)]
        return HelperResult("kill_wildlife", acted=int(r.get("matchedCount") or 0), verified=not left,
                            residue=left, evidence={"route": "destroy_bulk"})
    res = _kill_ids(session, ids, "kill_wildlife", is_wildlife)
    res.evidence["route"] = "kill-per-id (an expected animal is present): explosion risk, extinguish after"
    return res


def clear_strangers(session, expected_ids=()):
    exp = set(expected_ids) | KEEP_PAWNS
    ids = set(r["id"] for r in read_pawns(session, health=False) if is_stranger(r) and r["id"] not in exp)
    return _kill_ids(session, ids, "clear_strangers", is_stranger)


def extinguish(session):
    info = session.call("jawa/map_info")
    n = int(info.get("sizeX", 250))
    m = int(info.get("sizeZ", n))
    r = session.call("jawa/map_fire", action="extinguish", rect="0,0,%d,%d" % (n, m))
    fires = session.call("jawa/list_things", defName="Fire")
    if not fires.get("isCompleteList", False):
        raise HelperUnverified("fire list incomplete after extinguish")
    left = [f["id"] for f in fires.get("things", [])]
    return HelperResult("extinguish", acted=int(r.get("firesExtinguished") or 0), verified=not left,
                        residue=left)


def hediff_key(h):
    return (h.get("def"), h.get("part"))


def colonist_baseline(session):
    """Per-colonist hediff (def, part) set. Taken AFTER prepare, so the delta means 'since the test
    began'."""
    return dict((r["id"], set(hediff_key(h) for h in r["health"]["hediffs"]))
                for r in read_pawns(session) if is_colonist(r) and not r["dead"])


def calm_colonists(session, ids):
    ended = []
    for pid in ids:
        st = session.call("jawa/pawn_mental", pawn=pid, action="list").get("currentState")
        if st:
            session.call("jawa/pawn_mental", pawn=pid, action="end")
            ended.append(pid)
    left = [pid for pid in ids if session.call("jawa/pawn_mental", pawn=pid, action="list").get("currentState")]
    return HelperResult("calm_colonists", acted=len(ended), verified=not left, residue=left)


def restore_needs(session, ids):
    """Refill Food/Rest/Joy for pawns that HAVE those needs (MEASURED: a droid has no Food need, and
    demanding it made a bland map 'unestablishable'). Verified against the pawn's own need list, by `pct` (fraction of
    the pawn's OWN maximum): LIVE 2026-10-03 these colonists' Food tops out at level 0.9 (pct 1.0), so a level < 0.95
    test read every freshly fed colonist as unrestored and made every later suite's bland map 'unestablishable'."""
    acted = 0
    low = []
    # LIVE 2026-10-03: pawn_need(list) answered with no "needs" key for a pawn (BlueDesert: KeyError 'needs' aborted the
    # whole suite); a pawn with no readable need list simply has nothing to restore.
    for pid in ids:
        lv = dict((x["need"], x.get("pct", x["level"])) for x in (session.call("jawa/pawn_need", pawn=pid, action="list") or {}).get("needs") or [])
        have = [n for n in RESTORE_NEEDS if n in lv]
        for need in have:
            session.call("jawa/pawn_need", pawn=pid, action="need", need=need, level=1.0)
            acted += 1
        lv2 = dict((x["need"], x.get("pct", x["level"])) for x in (session.call("jawa/pawn_need", pawn=pid, action="list") or {}).get("needs") or [])
        low.extend((pid, n) for n in have if lv2.get(n, 0) < 0.95)
    return HelperResult("restore_needs", acted=acted, verified=not low, residue=low)


def restore_colonists(session, baseline, resurrect=False):
    """Reverse ONLY post-baseline injuries on baseline colonists; end mental states; refill needs.
    `resurrect` is False by default: a death during a test invalidates the component and the harness
    aborts instead (plan section 10.1); pass True only for a deliberate reset between chains."""
    acted = 0
    residue = []
    rows = dict((r["id"], r) for r in read_pawns(session))
    for pid, base in baseline.items():
        row = rows.get(pid)
        if row is None:
            continue
        if row["dead"]:
            if resurrect:
                session.call("jawa/pawn_resurrect", pawn=pid, restoreMissingParts=True, removeDiedThoughts=True)
                acted += 1
            continue
        for h in row["health"]["hediffs"]:
            if hediff_key(h) in base or h["def"] not in INJURY_DEFS:
                continue
            r = session.call("jawa/pawn_health", pawn=pid, action="remove", hediff=h["def"], bodyPart=h.get("part") or "")
            acted += 1
            # MEASURED 2026-10-01: a chronic start-of-game wound ("old gunshot (aching)") was listed on part
            # "Leg" but remove(bodyPart="Leg") answered "Pawn has no hediff 'Gunshot' on Leg"; removing by def
            # alone worked. Fall back ONLY when no baseline instance of that def exists to be swept up too.
            if (not r.get("success") and "no hediff" in str(r.get("message", "")).lower()
                    and not any(k[0] == h["def"] for k in base)):
                session.call("jawa/pawn_health", pawn=pid, action="remove", hediff=h["def"])
    after = dict((r["id"], r) for r in read_pawns(session))
    live = [pid for pid in baseline if pid in after and not after[pid]["dead"]]
    # MEASURED live 2026-10-01 (abort_proof predator case): 'Gunshot/Shoulder' on a colonist read back as unremoved right
    # after a part-qualified remove, yet the pawn was clean minutes later. One retry by def alone, then re-read.
    for pid in live:
        for h in after[pid]["health"]["hediffs"]:
            if (hediff_key(h) not in baseline[pid] and h["def"] in INJURY_DEFS
                    and not any(k[0] == h["def"] for k in baseline[pid])):     # never sweep up a baseline instance
                session.call("jawa/pawn_health", pawn=pid, action="remove", hediff=h["def"])
                acted += 1
    after = dict((r["id"], r) for r in read_pawns(session))
    live = [pid for pid in baseline if pid in after and not after[pid]["dead"]]
    for pid in baseline:
        row = after.get(pid)
        if row is None or row["dead"]:
            residue.append((pid, "missing" if row is None else "dead"))
            continue
        for h in row["health"]["hediffs"]:
            if hediff_key(h) not in baseline[pid] and h["def"] in INJURY_DEFS:
                residue.append((pid, "hediff %s/%s" % hediff_key(h)))
    c = calm_colonists(session, live)
    n = restore_needs(session, live)
    residue.extend(c.residue)
    residue.extend(n.residue)
    return HelperResult("restore_colonists", acted=acted + c.acted + n.acted, verified=not residue,
                        residue=residue)


def clear_bystander_ground(session, rows, radius=2, categories="Plant"):
    """Remove every PLANT within `radius` (Chebyshev) of each bystander row, so a bystander drafted in place is not
    drafted INTO a stand that hurts it. LIVE 2026-10-16 (SPRINT_SITES_DIAGNOSE_VENOMVINE_SCRATCHES): LeaningScrub site
    colonist Yume stood on an RM_DrippingVenomvine cell in the saved site; MapComponent_ContactVenom scratches on first
    contact (the first 15-tick sample after every load: 'Scratch/Leg age ~51' at tick ~65 on 6 of 6 reruns) and again
    every contactIntervalTicks (2500) while the pawn lingers, and settle_bystanders' draft pinned Yume there, so every
    chain's safe_advance stopped on a bystander hurt. Radius 2 covers the weeper venomvine's radius-2 pool. -> the
    rects cleared (upkeep: destroy_batch never touches pawns). `categories` is destroy_batch's filter: "Plant,Filth"
    also lifts hurting filth (LeaningScrub's RM_ThornLitter scratches; a Gale after a clock jump throws it)."""
    rects = []
    for row in rows:
        x, z = row.get("x"), row.get("z")
        if x is None or z is None:
            continue
        rects.append("%d,%d,%d,%d" % (x - radius, z - radius, 2 * radius + 1, 2 * radius + 1))
    if rects and radius >= 0:
        session.call("jawa/destroy_batch", rects=";".join(rects), categories=categories)
    return rects


def settle_bystanders(session, fixture_ids=(), draft=True, clear_ground=2, ground_categories="Plant"):
    """Bring the site's OWN colonists (every living, spawned colonist NOT in `fixture_ids`) to a sound state BEFORE a
    chain starts: remove every INJURY_DEFS hediff they carry (harm left by earlier suites on the same saved site),
    refill Food/Rest/Joy, end mental states and draft them in place so they stay off the test pads and out of the
    biome's hazards. LIVE 2026-10-16 (LeaningScrub after Contagion on the same site): bystander Ray, malnourished and
    bleeding (bleedRate 0.23, BloodLoss 0.32, eight scratches/bruises) was downed mid-chain, the vitals latch stopped
    safe_advance and the gale breakdown row went UNMEASURED although no test pawn was touched.

    It runs at SETUP, never during a row: harm the mod deals to a bystander during the row still stops the clock and
    is still reported. It never touches a fixture (the row's own actors). Verified by re-read: residue lists any
    injury hediff left on a bystander. Drafting is upkeep, not verified (a session without set_draft is not a defect).
    HIDES: chronic conditions outside INJURY_DEFS are left as they are (heart artery blockage, addictions).
    `clear_ground` (cells, None = off): the plants around each bystander go first (clear_bystander_ground)."""
    fix = set(str(i) for i in fixture_ids or ())
    rows = [r for r in read_pawns(session) if is_colonist(r) and not r.get("dead") and r.get("spawned", True)
            and str(r["id"]) not in fix]
    ground = (clear_bystander_ground(session, rows, clear_ground, ground_categories)
              if clear_ground is not None else [])
    acted, removed = 0, []
    for row in rows:
        for h in (row.get("health") or {}).get("hediffs") or []:
            if h.get("def") not in INJURY_DEFS:
                continue
            r = session.call("jawa/pawn_health", pawn=row["id"], action="remove", hediff=h["def"],
                             bodyPart=h.get("part") or "")
            if not (r or {}).get("success") and h.get("part"):
                session.call("jawa/pawn_health", pawn=row["id"], action="remove", hediff=h["def"])
            acted += 1
            removed.append((row["id"], h["def"], h.get("part")))
    ids = [r["id"] for r in rows]
    c = calm_colonists(session, ids)
    n = restore_needs(session, ids)
    drafted = []
    if draft:
        for pid in ids:
            try:
                if (session.call("jawa/set_draft", pawnId=pid, drafted=True) or {}).get("success"):
                    drafted.append(pid)
            except Exception:                                    # noqa: BLE001 - upkeep, never a verdict
                pass
    after = dict((r["id"], r) for r in read_pawns(session))
    residue = [(pid, "hediff %s/%s" % hediff_key(h)) for pid in ids if pid in after
               for h in (after[pid].get("health") or {}).get("hediffs") or [] if h.get("def") in INJURY_DEFS]
    residue.extend(c.residue)
    residue.extend(n.residue)
    return HelperResult("settle_bystanders", acted=acted + c.acted + n.acted, verified=not residue, residue=residue,
                        evidence={"bystanders": ids, "removed": removed, "drafted": drafted, "groundCleared": ground})


# ------------------------------------------------------------------ bland map
class BlandReport(object):
    def __init__(self):
        self.steps = []
        self.problems = []
        self.notes = []
        self.baseline = None
        self.dead = None       # ids of the dead colonists assert_bland read; None = it never ran (could not look)

    @property
    def bland(self):
        return not self.problems

    def as_dict(self):
        return {"bland": self.bland, "problems": self.problems, "notes": self.notes, "dead": self.dead,
                "steps": [s.as_dict() for s in self.steps]}


def assert_bland(session, expected_ids=(), dead=None):
    """Verification only: returns a list of problems (empty == bland). Counts come from the pawn
    roster and the fire list, never from an LLM. `dead`: a list that receives the dead colonists' ids."""
    exp = set(expected_ids)
    problems = []
    rows = read_pawns(session)
    hostile = [r["id"] for r in rows if is_hostile(r) and r["id"] not in exp]
    wild = [r["id"] for r in rows if is_wildlife(r) and r["id"] not in exp]
    strangers = [r["id"] for r in rows if is_stranger(r) and r["id"] not in exp]
    if hostile:
        problems.append("hostiles present: %s" % hostile)
    if wild:
        problems.append("wildlife present: %d" % len(wild))
    if strangers:
        problems.append("strangers present: %s" % strangers)
    fires = session.call("jawa/list_things", defName="Fire")
    if fires.get("success") is False or "countMatched" not in fires:
        problems.append("fire list unreadable (%s): cannot call the map fire-free" % str(fires.get("message") or fires)[:120])
    elif fires.get("countMatched"):
        problems.append("fires burning: %d" % fires["countMatched"])
    # A dead colonist that is one of the session's OWN fixtures (a test walker the litter teardown killed)
    # is not contamination: MEASURED 2026-10-01, that teardown is what made earlier "everyone is dead"
    # reports (E1) -- the harness killed its own spawns and the next suite read them as casualties.
    dead_col = [r["id"] for r in rows if is_colonist(r) and r["dead"] and r["id"] not in exp]
    if dead is not None:
        dead.extend(dead_col)
    if dead_col:
        problems.append("dead colonists: %s" % dead_col)
    return problems


def safe_anchor(session, expected_ids=(), margin=20):
    """The test anchor FARTHEST from every living colonist (Chebyshev), on a coarse grid. MEASURED
    2026-10-01: the default anchor is the map centre, where the colony spawns, and a droid-detonation test
    there killed two starting colonists. Returns (x, z, min_distance); falls back to the centre."""
    info = session.call("jawa/map_info")
    n, m = int(info.get("sizeX", 250)), int(info.get("sizeZ", info.get("sizeX", 250)))
    cols = [(r["x"], r["z"]) for r in read_pawns(session, health=False)
            if is_colonist(r) and not r["dead"] and r["spawned"] and r["id"] not in set(expected_ids)]
    best = (n // 2, m // 2, -1)
    for fx in (0.2, 0.35, 0.5, 0.65, 0.8):
        for fz in (0.2, 0.35, 0.5, 0.65, 0.8):
            x, z = int(n * fx), int(m * fz)
            if x < margin or z < margin or x > n - margin or z > m - margin:
                continue
            d = min([max(abs(x - cx), abs(z - cz)) for cx, cz in cols] or [10 ** 6])
            if d > best[2]:
                best = (x, z, d)
    return best


def prepare_bland_map(session, tx, expected_ids=(), kill=True, resurrect=False):
    """Fixed order, each step protecting the next (plan section 4): pause, stop new causes, remove
    present ones, restore colonists, baseline, verify. `kill=False` makes it a pure VERIFIER that
    refuses with problems instead of erasing anything (plan section 10.7 prefers that on a pristine
    checkpoint). Returns a BlandReport; `report.bland` False means 'could not establish a bland map'
    and the chain must be UNMEASURED, never FAIL against the mod."""
    rep = BlandReport()
    rep.steps.append(pause(session))
    if kill:
        # quiet_world = storyteller_off + random_events_off + logRaidInfo + the wild-spawner block, read back
        rep.steps.append(quiet_world(session, tx))
        rep.steps.append(quiet_site_map(session))   # hives/turrets/dormant structures + proximity letters (quiet_site.py)
        for h in (kill_hostiles, kill_wildlife, clear_strangers):
            rep.steps.append(h(session, expected_ids))
        rep.steps.append(extinguish(session))      # AFTER removals: a death can detonate and ignite
        # At START every injury on a colonist is contamination (measured: Frostbite within 60 ticks of a
        # fresh swamp map), so the restore baseline is the empty set; the real baseline is taken after.
        start = dict((r["id"], set()) for r in read_pawns(session, health=False)
                     if is_colonist(r) and (resurrect or not r["dead"]) and r["id"] not in set(expected_ids))
        rep.steps.append(restore_colonists(session, start, resurrect=resurrect))
        if resurrect and rep.steps[-1].acted:
            rep.notes.append("restore_colonists acted %d time(s) incl. resurrections of colonists a previous "
                             "chain lost: those deaths belong to THAT chain's evidence, not this one"
                             % rep.steps[-1].acted)
    rep.baseline = colonist_baseline(session)
    for s in rep.steps:
        if not s.verified:
            rep.problems.append("%s unverified: %s" % (s.name, s.residue))
    dead = []
    rep.problems.extend(assert_bland(session, expected_ids, dead=dead))
    rep.dead = dead
    return rep
