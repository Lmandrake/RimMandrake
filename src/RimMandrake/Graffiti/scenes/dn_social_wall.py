"""dn_social_wall.py -- Graffiti 0.1.0 scenario dn_social_wall: the social wall: mockery, tribute and memorial, answers, temperament, the fight giver, the reread clock and mood back to zero.

One scene module of the five in design/concepts/Graffiti/version/live_plan.md (bundle step 2, read_keys_plan.md). The shared
harness (staging helpers, the bridge reads, the constants) stays in ../validation.py; this module names the harness parts
it calls. Its module-level modcheck `suite` holds the chains that are this scenario's test-table entries; validation.py
gathers it into the mod's suite, so `modcheck run Graffiti --chains <entry>` runs it too.
"""
import os
import sys

_GRAFFITI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _GRAFFITI not in sys.path:
    sys.path.insert(0, _GRAFFITI)

from modcheck import Suite  # noqa: E402
from validation import (  # noqa: E402
    _hold_free_painters,
    _id_of,
    _order_walk,
    ART_DEF,
    BREAK_GATE_ITEM,
    CLEAN_BREAK,
    CLEAN_STATE,
    CONFRONT_JOB,
    CRAFTS,
    ENEMY_OPINION,
    ExpectationFailed,
    FRIEND_OPINION,
    HATED_OPINION,
    HOT,
    MOCKERY_DEF,
    PLAIN,
    READ_AGAIN_TICKS,
    SETTINGS,
    SOCIAL_PROOF,
    SPREE_BREAK,
    SUITE_TOGGLES,
    THOUGHT_STAGES,
    TRIBUTE_DEF,
    PLAIN_ORDER_DEF,
    UGLY_ORDER_DEF,
    _order_in_band,
    re,
    _OPINION_RE,
    _all_marks,
    _box,
    _cast,
    _craft_at,
    _fed,
    _graffiti_thoughts,
    _hold_at,
    _hot,
    _ledger,
    _mark_line,
    _marks_by,
    _no_cleaning,
    _opinion,
    _order_mark,
    _own_spree,
    _prep_site,
    _probe_line,
    _reads,
    _recruit,
    _settle_painter,
    _site_start,
    _stage_pick,
    _static,
    _story,
    _temper,
    _trace_lines,
    _pos_of,
    _wall_run,
    _walls,
    _whole_map,
    _word,
)

suite = Suite("Graffiti")
suite.toggles = list(SUITE_TOGGLES)
# GraffitiSocial.Sting's trace line: '<tick> <reader> stung again by <Def>@(x, 0, z) by <maker> -> <reaction>[ (drafted)][ (logged today)]'
_STUNG = re.compile(r"^\d+ (\S+) stung again by (\w+)@\((-?\d+), 0, (-?\d+)\) by \S+ -> (\w+)( \(drafted\))?")

def _order_held(t, painter, defn, about, x, z, **kw):
    """_order_mark for a painter held drafted between orders: undrafted for the order, drafted again once its mark stands, so it paints
    nothing of its own in the reading windows (visit 1 on ArchBig, 2026-12-06: mockery's control read '+4 paints our sign on the walls',
    RM_Graffiti_Faithful from a sign the painter joy-painted in the window, as a plain tag's effect)."""
    t.bridge_call("jawa/set_draft", pawnId=painter, drafted=False)
    try:
        return _order_mark(t, painter, defn, about, x, z, **kw)
    finally:
        t.bridge_call("jawa/set_draft", pawnId=painter, drafted=True)


@suite.chain("scene_mockery")
def scene_mockery(t):
    """sc_mockery (mockery): a feuding colonist paints a mockery of the other; its subject is hurt (Humiliated) and thinks less of the painter
    (PaintedMe), a rival of the subject enjoys it, the mark's subject is the target, and a neutral viewer holds no amused thought. Control: a
    plain tag by the same painter, read by the same subject first, moves no opinion off the walls. Restore: none here; the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save.
    The scene's 'amused' for a mockery is the kernel's Gleeful (RM_Graffiti_EnjoyedIt): ReactionOf gives a mockery's reader with opinion of the
    subject <= -15 Gleeful (RM_GraffitiKernel.cs:801); RM_Graffiti_Amused is a Jest's. The rest 'walk past' as viewers held in sight."""
    x, z = t.anchor
    painter, subject, rival, neutral, friend = "GrfMock", "GrfMocked", "GrfRival", "GrfPasser", "GrfPal"
    tag_at, mock_at = (x - 3, z), (x + 3, z)          # floor cells on the south face of the wall row z + 1
    acc, per = [], {}
    with t.component("site_ready_mockery"):
        _site_start(t)
        _prep_site(t, 40)
        _wall_run(t, x - 8, z + 1, 17)
        t.bridge_call("jawa/map_commit")
        _recruit(t, painter, PLAIN, 10)
        for nick in (subject, rival, neutral, friend):
            _recruit(t, nick)
        _no_cleaning(t)
        feud, _ = _static(t, SOCIAL_PROOF, "Feud", "%s/%s" % (painter, subject))
        _static(t, SOCIAL_PROOF, "Feud", "%s/%s" % (rival, subject))
        _static(t, SOCIAL_PROOF, "Befriend", "%s/%s" % (friend, subject))
        for nick, dx in ((subject, 0), (rival, 2), (neutral, -2), (friend, 4)):
            _hold_at(t, nick, x + dx, z - 3, ticks=300)
        _hold_free_painters(t)          # the painter too: it is let go only to carry out an order (_order_held)
        if t._guard():
            ops = {n: _opinion(t, n, subject) for n in (painter, rival, neutral, friend)}
            if not (ops[painter] <= ENEMY_OPINION and ops[rival] <= ENEMY_OPINION and ENEMY_OPINION < ops[neutral] < FRIEND_OPINION
                    and ops[friend] >= FRIEND_OPINION):
                raise ExpectationFailed("SITE: opinions of %s %s (painter and rival <= %d, neutral between, friend >= %d)"
                                        % (subject, ops, ENEMY_OPINION, FRIEND_OPINION))
            t._current.detail = "%s; opinions of %s %s" % (feud, subject, ops)

    with t.component("control_plain_tag_no_opinion_change"):
        if t._guard():
            _story(t, acc)
            before = _opinion(t, subject, painter)
            _order_held(t, painter, PLAIN_ORDER_DEF, "", *tag_at)
            for _ in range(6):
                t.wait_ticks(250)
                _, per, _ = _story(t, acc)
            seen = _reads(acc, subject, tag_at)
            if not seen:
                raise ExpectationFailed("SITE: %s never read the plain tag at %s in 1500 ticks: the control rules nothing out" % (subject, tag_at))
            ours = [ln for ln in per.get(subject, []) if ln.startswith("  opinion of %s " % painter)]
            if ours:
                raise ExpectationFailed("a plain tag moved %s's opinion of its painter off the walls: %s (read %s)" % (subject, ours, seen))
            t._current.detail = "read %s; game opinion %d -> %d (not judged: chitchat moves it)" % (seen[0], before, _opinion(t, subject, painter))

    with t.component("mockery_names_its_subject"):
        if t._guard():
            _order_held(t, painter, MOCKERY_DEF, subject, *mock_at)
            line = _mark_line(t, mock_at)
            if not line or not line.split(" ", 3)[3].startswith("Mockery ") or (" by %s about %s " % (painter, subject)) not in line:
                raise ExpectationFailed("the ordered mockery at %s reads %r (want Mockery by %s about %s)" % (mock_at, line, painter, subject))
            for _ in range(8):
                t.wait_ticks(250)
                _, per, _ = _story(t, acc)
            t._current.detail = line

    def reaction(nick):
        r = _reads(acc, nick, mock_at)
        return r[0][4] if r else None

    with t.component("subject_hurt_and_thinks_less_of_painter"):
        if t._guard():
            th = [x for x in _graffiti_thoughts(t, subject) if x.get("def") == "RM_Graffiti_Humiliated"]
            low = [ln for ln in per.get(subject, []) if ln.startswith("  opinion of %s -" % painter)]
            if reaction(subject) != "Humiliated" or not th or not low:
                raise ExpectationFailed("%s read the mockery as %r; Humiliated %s; opinion lines %s" % (subject, reaction(subject), th, per.get(subject)))
            t._current.detail = "Humiliated %+.1f; %s" % (float(th[0].get("moodOffset") or 0), low[0].strip())

    with t.component("rival_of_subject_enjoys_it"):
        if t._guard():
            th = [x for x in _graffiti_thoughts(t, rival) if x.get("def") == "RM_Graffiti_EnjoyedIt"]
            if reaction(rival) != "Gleeful" or not th:
                raise ExpectationFailed("%s (hates %s) read the mockery as %r; EnjoyedIt %s" % (rival, subject, reaction(rival), th))
            t._current.detail = "Gleeful, EnjoyedIt %+.1f" % float(th[0].get("moodOffset") or 0)

    with t.component("control_neutral_viewer_not_amused"):
        if t._guard():
            r = reaction(neutral)
            fun = [x for x in _graffiti_thoughts(t, neutral) if x.get("def") in ("RM_Graffiti_EnjoyedIt", "RM_Graffiti_Amused", "RM_Graffiti_EnjoyedInsult")]
            if r is None:
                raise ExpectationFailed("SITE: the neutral viewer never read the mockery: its reads %s" % _reads(acc, neutral))
            if r in ("Gleeful", "Amused") or fun:
                raise ExpectationFailed("the neutral viewer read the mockery as %s and holds %s" % (r, fun))
            t._current.detail = "neutral read it as %s" % r

    with t.component("hurt_shows_again_drafted_and_released"):
        # His walk, 2026-12-06 (RIMMANDRAKE_FIX_GRAFFITI_INSULT_SHOWS_NO_OFFENSE_AT_HIS_WALK): "I Drafted a colonist next to a mark that
        # should offend him, and I did not see any offense. I released him, and still did not see any offense." The subject stays held
        # drafted; the friend is released (undrafted, an ordered Wait at its spot). Within the day of their first reading each stands in
        # sight of the mockery; each must show the hurt again (a text mote over the pawn, with its draft status read from the trace) once
        # the sting clock (RM_GraffitiKernel.StingTicks, 2500) from the first reading has run, and the Social log holds that reader's line
        # of the hurt. FAIL: no sting from one of them in 4000 ticks
        # (the parent build: a look within the day of a reading gave Nothing; live on his walk save, exp2 of the item).
        if t._guard():
            if reaction(friend) != "FriendDefends":
                raise ExpectationFailed("SITE: the friend read the mockery as %r, not FriendDefends: no hurt to show again" % (reaction(friend),))
            fid = _id_of(t, friend)
            t.bridge_call("jawa/set_draft", pawnId=fid, drafted=False)
            fx, fz = _pos_of(t, friend)
            t.bridge_call("jawa/ordered_job", pawnId=fid, jobDef="Wait", targetAX=fx, targetAZ=fz, waitTicks=0, timeoutSeconds=25)
            spots = {subject: _pos_of(t, subject), friend: (fx, fz)}
            if any(None in pos for pos in spots.values()):
                raise ExpectationFailed("SITE: cannot locate the mockery's viewers: %s" % spots)
            repeat_text = {subject: "That's still up there?!", friend: "That's still up, about %s." % subject}
            stung, drafted_at, shown = {}, {}, set()
            # Mote_Text ages in real time. Use short advances and read the live overlay in the same poll as its trace event.
            for _ in range(40):
                t.wait_ticks(100)
                new, _, _ = _story(t, acc)
                readers = set()
                for ln in new:
                    m = _STUNG.match(ln)
                    if m and (int(m.group(3)), int(m.group(4))) == tuple(mock_at) and m.group(1) in (subject, friend):
                        stung.setdefault(m.group(1), m.group(5))
                        drafted_at.setdefault(m.group(1), m.group(6) is not None)
                        readers.add(m.group(1))
                if readers - shown:
                    motes = t.bridge_call("jawa/thing_read", defName="Mote_Text", members="text") or {}
                    if not motes.get("success") or motes.get("truncated") or "rows" not in motes:
                        raise ExpectationFailed("UNMEASURED: could not read the map's text motes: %r" % motes)
                    for nick in readers - shown:
                        px, pz = spots[nick]
                        # The game spawns the text slightly north of the pawn's draw position.
                        if any(row.get("values", {}).get("text") == repeat_text[nick]
                               and abs(row["x"] - px) <= 1 and abs(row["z"] - pz) <= 2
                               for row in motes["rows"]):
                            shown.add(nick)
                if subject in shown and friend in shown:
                    break
            log, _ = _static(t, SOCIAL_PROOF, "PlayLog", "40")
            fpos = _pos_of(t, friend)
            # the Social log keeps one line of this hurt a day for each reader: the first reading's ('found what ... painted about them',
            # 'saw what ... painted about'), or a sting's on a later day or after a load ('... again'); a sting the same day logs nothing more
            seen_log = {n: [ln for ln in log.splitlines() if ln.split(": ", 1)[-1].startswith(n + " ") and painter in ln.split(": ", 1)[-1]]
                        for n in (subject, friend)}
            t._current.detail = "stung %s drafted %s; text motes %s; log %s; friend at %s" % (stung, drafted_at, sorted(shown), seen_log, fpos)
            if fpos[0] is None or abs(fpos[0] - fx) > 2 or abs(fpos[1] - fz) > 2:
                raise ExpectationFailed("SITE: the released friend left its spot (%s, %s) -> %s: not in sight of the mockery" % (fx, fz, fpos))
            missing = sorted(set(repeat_text) - shown)
            if missing:
                raise ExpectationFailed("no repeat offense text mote over %s (sting trace %s)" % (missing, stung))
            want = {subject: ("Humiliated", True), friend: ("FriendDefends", False)}
            bad = [n for n, (react, dr) in want.items() if stung.get(n) != react or drafted_at.get(n) is not dr or not seen_log[n]]
            if bad:
                raise ExpectationFailed("no visible hurt again from %s (want the subject drafted Humiliated, the friend released FriendDefends, "
                                        "each with a Social-log line): stung %s drafted %s log %s" % (bad, stung, drafted_at, seen_log))


CONTROL_PICKS = 3          # forced picks the tribute scene's control gives a hand with no dead friend (a hand's pick, not a share)


@suite.chain("scene_tribute_memorial")
def scene_tribute_memorial(t):
    """sc_tribute_memorial (tribute_memorial): a colonist whose friend died paints a memorial on its own and its grief eases
    (RM_Graffiti_GriefEased, GraffitiSocial.cs:803); a colonist's partner paints it a tribute, which warms it (Honored) while its rival scoffs
    (HonoredMyEnemy: ReactionOf gives a tribute's reader with opinion of the subject <= -30 Scoffs, RM_GraffitiKernel.cs:801; Jealous is the
    maker's own lover's, and here that lover is the subject). Control: a colonist with no dead friend, painting through the same days, never
    paints a memorial. Restore: none here; the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save. The memorial is the hand's own choice (SocialMark, GraffitiSocial.cs:658);
    a tribute not chosen in the window is ordered, and that is recorded: what is judged of it is how it is read."""
    x, z = t.anchor
    mourner, dead, partner, beloved, rival, plain = "GrfMourn", "GrfGone", "GrfPartner", "GrfLoved", "GrfSpite", "GrfNoGrief"
    acc, per = [], {}
    memorial = tribute = None
    with t.component("site_ready_tribute_memorial"):
        _site_start(t)
        _prep_site(t, 40)
        _wall_run(t, x - 12, z + 1, 25)
        t.bridge_call("jawa/map_commit")
        for nick, art in ((mourner, 8), (dead, ""), (partner, 8), (beloved, ""), (rival, ""), (plain, 8)):
            _recruit(t, nick, PLAIN, art)
        _no_cleaning(t)
        _static(t, SOCIAL_PROOF, "Befriend", "%s/%s" % (mourner, dead))
        lovers, _ = _static(t, SOCIAL_PROOF, "Lovers", "%s/%s" % (partner, beloved))
        _static(t, SOCIAL_PROOF, "Feud", "%s/%s" % (rival, beloved))
        _static(t, SOCIAL_PROOF, "Kill", dead)
        for nick, dx in ((beloved, -2), (rival, 2)):
            _hold_at(t, nick, x + dx, z - 3, ticks=300)
        if t._guard():
            mourns = {n: _temper(t, n).get("mourns") for n in (mourner, plain, partner)}
            spite = _opinion(t, rival, beloved)
            if mourns[mourner] != dead or mourns[plain] != "-" or mourns[partner] != "-" or "lovers=True" not in lovers or spite > HATED_OPINION:
                raise ExpectationFailed("SITE: mourns %s (want %s for %s only); %s; %s of %s %d (want <= %d)"
                                        % (mourns, dead, mourner, lovers, rival, beloved, spite, HATED_OPINION))
            t._current.detail = "mourns %s; %s; rival opinion %d" % (mourns, lovers, spite)

    with t.component("run_until_memorial_and_tribute"):
        waited = 0
        while waited < 60000 and t._guard() and not (memorial and tribute):
            for nick in (mourner, partner, plain):
                t.bridge_call("jawa/pawn_need", pawn=nick, action="need", need="Joy", level=0.2)
            _fed(t, mourner, partner, plain, beloved, rival)
            t.wait_ticks(1000)
            waited += 1000
            _, per, _ = _story(t, acc)
            memorial = memorial or next((l for l in acc if (" %s painted Memorial@" % mourner) in l and ("about %s" % dead) in l), None)
            tribute = tribute or next((l for l in acc if (" %s painted Tribute@" % partner) in l and ("about %s" % beloved) in l), None)
        ordered = False
        if t._guard() and tribute is None:
            ordered = True
            # at a cell with no mark within 2: an order goes over what stands, and the beloved's first read at (x, z) was then the
            # mourner's ThrowUp_Wide under the tribute (visit 1 on ArchBig, 2026-12-06)
            taken = [(m["x"], m["z"]) for m in _all_marks(t, "%d,%d,25,1" % (x - 12, z)).values()]
            cell = next(((cx, z) for cx in sorted(range(x - 10, x + 11), key=lambda c: abs(c - x)) if all(abs(cx - tx) > 2 for tx, _ in taken)), (x, z))
            _order_mark(t, partner, TRIBUTE_DEF, beloved, *cell)
            _story(t, acc)
            tribute = next((l for l in acc if (" %s painted Tribute@" % partner) in l), None)
        if t._guard():
            t._current.detail = "after %d ticks: memorial %s; tribute %s%s" % (waited, memorial, tribute, " (ordered: not chosen in the window)" if ordered else "")

    with t.component("memorial_eases_its_painters_grief"):
        if t._guard():
            if not memorial:
                raise ExpectationFailed("%s, grieving %s, painted no memorial in 60000 ticks of low joy: its marks %s" % (mourner, dead, _marks_by(t, mourner)))
            eased = [x for x in _graffiti_thoughts(t, mourner) if x.get("def") == "RM_Graffiti_GriefEased"]
            if not eased:
                raise ExpectationFailed("%s painted %r but holds no RM_Graffiti_GriefEased: %s" % (mourner, memorial, _graffiti_thoughts(t, mourner)))
            t._current.detail = "%s; GriefEased %+.1f" % (memorial, float(eased[0].get("moodOffset") or 0))

    with t.component("tribute_warms_subject_and_rival_scoffs"):
        if t._guard():
            if not tribute:
                raise ExpectationFailed("no tribute by %s about %s stands: %s" % (partner, beloved, _marks_by(t, partner)))
            cell = tuple(int(v) for v in re.search(r"Tribute@\((-?\d+), 0, (-?\d+)\)", tribute).groups())
            for nick in (beloved, rival):
                _hold_at(t, nick, cell[0] + (1 if nick == rival else -1), cell[1] - 3, ticks=300)
            for _ in range(8):
                t.wait_ticks(250)
                _, per, _ = _story(t, acc)
            # the reads of the tribute itself: another mark may have stood at that cell before it (an order goes over it)
            rb = [r for r in _reads(acc, beloved, cell) if r[0] == "Tribute"]
            rr = [r for r in _reads(acc, rival, cell) if r[0] == "Tribute"]
            warm = [x for x in _graffiti_thoughts(t, beloved) if x.get("def") == "RM_Graffiti_Honored"]
            sour = [ln for ln in per.get(rival, []) if ln.startswith("  opinion of %s -" % partner)]
            jealous = [x for x in _graffiti_thoughts(t, rival) if x.get("def") == "RM_Graffiti_JealousOfWall"]
            if not rb or rb[0][4] != "Honored" or not warm:
                raise ExpectationFailed("%s read the tribute as %s, Honored %s" % (beloved, rb, warm))
            if not rr or rr[0][4] not in ("Scoffs", "Jealous") or not (sour or jealous):
                raise ExpectationFailed("%s (hates %s) read the tribute as %s; opinion lines %s, jealous %s; %s at %s, tribute at %s, temper %s"
                                        % (rival, beloved, rr, per.get(rival), jealous, rival, _pos_of(t, rival), cell, _temper(t, rival)))
            t._current.detail = "%s Honored %+.1f; %s %s %s" % (beloved, float(warm[0].get("moodOffset") or 0), rival, rr[0][4], (sour or jealous)[0])

    with t.component("control_no_dead_friend_no_memorial"):
        if t._guard():
            # The opportunity is given, not waited for: a script-forced RM_PaintGraffitiJob on a wall face asks the same
            # GraffitiSocial.SocialMark that the joy job's painting asks (JobDriver_PaintGraffiti.cs, MarkFor: 'said'), which is where a
            # memorial is chosen. 30000 ticks of low joy gave GrfNoGrief no paint job at all (visit 1 on ArchBig, 2026-12-06), so the old
            # wait ruled nothing out. CONTROL_PICKS forced jobs, each at a free cell of the wall's south face; none may be a memorial.
            from validation import PAINT_JOB
            # a wall of the control's own, bare: the scene's wall is full of the cast's marks by now (visit 1 on ArchBig, 2026-12-06: no
            # cell on it clear by 3 of every mark); its south face's floor row, the picks 5 cells apart
            cz = z - 10
            _wall_run(t, x - 10, cz, 21)
            t.bridge_call("jawa/map_commit")
            taken = {(m["x"], m["z"]) for m in _all_marks(t, "%d,%d,21,1" % (x - 10, cz - 1)).values()}
            cells = [(cx, cz - 1) for cx in range(x - 8, x + 9, 5) if all(abs(cx - tx) > 2 for tx, _ in taken)][:CONTROL_PICKS]
            if len(cells) < CONTROL_PICKS:
                raise ExpectationFailed("SITE: %d free cells on the control's wall for its picks (marks at %s)" % (len(cells), sorted(taken)))
            painted = []
            for cell in cells:
                before = _all_marks(t, "%d,%d,1,1" % cell)
                r = t.bridge_call("jawa/ordered_job", pawnId=plain, jobDef=PAINT_JOB, targetAX=cell[0], targetAZ=cell[1], waitTicks=0, timeoutSeconds=25)
                if t._guard() and not (r or {}).get("accepted"):
                    raise ExpectationFailed("SITE: jawa/ordered_job %s for %s at %s was not accepted: %r" % (PAINT_JOB, plain, cell, r))
                waited = 0
                while waited < 6000 and t._guard():
                    _fed(t, plain)
                    t.wait_ticks(500)
                    waited += 500
                    got = [m for k, m in _all_marks(t, "%d,%d,1,1" % cell).items() if k not in before]
                    if got:
                        painted.append(got[0]["def"])
                        break
            mine = _marks_by(t, plain)
            if len(painted) < CONTROL_PICKS:
                raise ExpectationFailed("SITE: %s painted %d of %d forced jobs (%s): the control's picks were not all given" % (plain, len(painted), CONTROL_PICKS, painted))
            mem = [ln for ln in mine if " Memorial " in ln] + [d for d in painted if "Memorial" in d]
            if mem:
                raise ExpectationFailed("%s, who mourns nobody, painted a memorial: %s" % (plain, mem))
            t._current.detail = "%d forced picks by %s: %s; none a memorial" % (len(painted), plain, painted)


@suite.chain("scene_answer_wall")
def scene_answer_wall(t):
    """sc_answer_wall (answer_wall): four standing mockeries, each with its subject, a friend of the subject and the painter, each staged so its
    subject's pick is one answer (_stage_pick: a Neurotic subject leans Scrub, RM_GraffitiKernel.cs:845 and TemperamentDefs_Graffiti.xml:42; a
    Tortured Artist leans Reply (:46); a hot head is the only one the confront band opens to); each answer job then completes: the scrub
    leaves the mark gone, the deface leaves it crossed out, the reply leaves the subject's mark beside it, the confront ends in a confrontation
    subject against painter. The painted-out case: the painter's spree goes over a hot colonist's tags (unordered, so Notify_WentOver gives a
    grudge, GraffitiSocial.cs:860) and that ends in a confrontation too. Control: a plain tag nobody minds gets no answer job and stands.
    Restore: none here; the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save."""
    x, z = t.anchor
    painter, friend, tagger = "GrfAnsP", "GrfAnsPal", "GrfAnsTag"
    rows = {"Scrub": z - 19, "Deface": z - 9, "Reply": z + 1, "Confront": z + 11}
    cast = {"Scrub": ("Neurotic:1", 0, 2), "Deface": (PLAIN, 0, 20), "Reply": ("TorturedArtist", 12, 4), "Confront": (HOT, 0, 6)}
    acc, picked = [], {}
    with t.component("site_ready_answer_wall"):
        _site_start(t)
        _prep_site(t, 60)
        for wz in rows.values():
            _wall_run(t, x - 25, wz, 51)
        t.bridge_call("jawa/map_commit")
        _recruit(t, painter, PLAIN, 10)
        _recruit(t, friend)
        _recruit(t, tagger, PLAIN, 8)
        _no_cleaning(t)
        _hold_at(t, friend, x, z - 4, ticks=300)

    for want in ("Scrub", "Deface", "Reply", "Confront"):
        with t.component("pick_%s_staged" % want.lower()):
            if t._guard():
                traits, art, n = cast[want]
                wz = rows[want]
                cells = [(x - 24 + 2 * i, wz - 1) for i in range(n)]
                nick, mid, m, tries = _stage_pick(t, acc, want, painter, traits, art, cells, "GrfAns%s" % want[:2], friend=friend)
                if want == "Confront":
                    _hot(t, nick)
                picked[want] = (nick, mid, m)
                t._current.detail = "tries (nick, pick): %s" % tries

        with t.component("%s_job_completes" % want.lower()):
            if t._guard() and want in picked:
                nick, mid, m = picked[want]
                cell = (m["x"], m["z"])
                if want == "Reply":
                    _story(t, acc)
                    reply_start = len(acc)
                if want == "Confront":
                    # _stage_pick holds the painter drafted between its orders; a confrontation is a fight between two free pawns
                    t.bridge_call("jawa/set_draft", pawnId=painter, drafted=False)
                t.bridge_call("jawa/set_draft", pawnId=nick, drafted=False)
                done, waited, line = None, 0, None
                while waited < 9000 and t._guard() and not done:
                    t.wait_ticks(500)
                    waited += 500
                    _fed(t, nick)
                    _story(t, acc)
                    if want == "Scrub":
                        done = mid not in _all_marks(t, "%d,%d,1,1" % cell) and [l for l in acc if (" %s scrubbed away " % nick) in l]
                    elif want == "Deface":
                        line = _mark_line(t, cell)
                        done = line and " DEFACED" in line and [l for l in acc if (" %s crossed out " % nick) in l]
                    elif want == "Reply":
                        done = []
                        for ln in _marks_by(t, nick):
                            mark = re.match(r"(\((-?\d+), 0, (-?\d+)\)) (\S+) ", ln)
                            if not mark or " LASTWORD " not in ln or (" about %s " % painter) not in ln:
                                continue
                            pos, mx, mz, kind = mark.groups()
                            # The staged wall's south face is one row. The reply job searches within seven cells.
                            if int(mz) != cell[1] or abs(int(mx) - cell[0]) > 7:
                                continue
                            painted = " %s painted %s@%s (" % (nick, kind, pos)
                            if any(painted in event and event.endswith(" about " + painter) for event in acc[reply_start:]):
                                done.append(ln)
                    else:
                        done = [l for l in acc if (" %s confronts %s:" % (nick, painter)) in l]
                if t._guard():
                    why = [l for l in acc if (" %s means to %s against %s" % (nick, want, painter)) in l]
                    if not done:
                        raise ExpectationFailed("%s picked %s against %s and %d ticks on it is not done (mark %s: %r; its story %s)"
                                                % (nick, want, painter, waited, cell, _mark_line(t, cell), [l for l in acc if nick in l][-6:]))
                    if not why or not _reads(acc, nick, cell):
                        raise ExpectationFailed("%s's %s has no reason in the trace: read %s, meant %s" % (nick, want, _reads(acc, nick, cell), why))
                    t._current.detail = "%s after %d ticks; because %s -> %s" % (done[0] if isinstance(done, list) else done, waited, _reads(acc, nick, cell)[0], why[0])

    with t.component("painted_out_ends_in_confrontation"):
        hit, rounds = None, []
        # A painter of its own: the mockeries' painter has just been fought by the confront step and did not reach its spot in three orders
        # (visit 1 on ArchBig, 2026-12-06: GrfAnsP 14 cells short); the spree's painter needs only to be a hand that sprees.
        sprayer = None
        for k in range(3):
            if not t._guard() or hit:
                break
            owner, wx, wz = "GrfAnsOut%d" % k, x - 20 + 15 * k, z + 25
            # a sprayer per round: the last round's spree can outlast its 12000 ticks, and a pawn in a mental state takes no order
            # (visit 1 on ArchBig, 2026-12-06: the sprayer 14 cells short of its spot after three orders, at the last round's stub)
            sprayer = "GrfAnsSpree%d" % k
            _recruit(t, sprayer, PLAIN, 10)
            _recruit(t, owner, HOT, 3)                       # art 3: under CanReplyInPaint's 5, so a WorkDestroyed grudge is Confront or nothing
            _hot(t, owner)
            _wall_run(t, wx, wz, 4)
            t.bridge_call("jawa/map_commit")
            # One mark on the stub's front face (row wz - 1): the north row is the hidden back face (the brush spends an order there) and
            # four 2-wide marks side by side go over each other (visit 1 on ArchBig, 2026-12-06: the order at (105,151) never painted)
            _order_mark(t, owner, PLAIN_ORDER_DEF, "", wx + 1, wz - 1)
            _hold_at(t, owner, wx + 1, wz - 6, ticks=300)
            _hold_at(t, sprayer, wx + 1, wz - 2, ticks=300)
            t.bridge_call("jawa/set_draft", pawnId=sprayer, drafted=False)
            r = t.bridge_call("jawa/pawn_force_mental_break", pawn=sprayer, breakDef=SPREE_BREAK)
            if t._guard() and not (r or {}).get("started"):
                raise ExpectationFailed("jawa/pawn_force_mental_break %s did not start the spree: %r" % (sprayer, r))
            grudge = None
            with _own_spree([_id_of(t, sprayer)]):
                waited = 0
                while waited < 12000 and t._guard():
                    t.wait_ticks(500)
                    waited += 500
                    _fed(t, owner, sprayer)
                    _, _, gr = _story(t, acc)
                    grudge = gr.get(owner) or grudge
            rounds.append((owner, grudge))
            if not grudge or grudge[0] != "Confront":
                t.bridge_call("jawa/pawn_force_incapacitate", pawn=owner, action="vanish")
                t.bridge_call("jawa/pawn_force_incapacitate", pawn=sprayer, action="vanish")   # its spree may run on: out of the next round
                continue
            t.bridge_call("jawa/set_draft", pawnId=owner, drafted=False)
            waited = 0
            while waited < 20000 and t._guard() and not hit:
                t.wait_ticks(500)
                waited += 500
                _fed(t, owner, sprayer)
                _story(t, acc)
                hit = next((l for l in acc if (" %s confronts %s:" % (owner, sprayer)) in l), None)
        if t._guard():
            if not hit:
                raise ExpectationFailed("no painted-out colonist confronted %s: rounds (owner, grudge) %s; went-over lines %s"
                                        % (sprayer, rounds, [l for l in acc if "painted over" in l or "GrfAnsOut" in l][-8:]))
            t._current.detail = "%s; rounds %s" % (hit, rounds)

    with t.component("control_unoffending_mark_no_answer"):
        if t._guard():
            cell = (x + 20, rows["Reply"] - 1)
            mid, _ = _order_mark(t, tagger, PLAIN_ORDER_DEF, "", *cell)
            t.wait_ticks(6000)
            _story(t, acc)
            line = _mark_line(t, cell)
            touched = [l for l in acc if ("@(%d, 0, %d)" % cell) in l and (" scrubbed away " in l or " crossed out " in l or " means to " in l)]
            if mid not in _all_marks(t, "%d,%d,1,1" % cell) or (line and " DEFACED" in line) or touched:
                raise ExpectationFailed("a plain tag nobody minds was answered: mark %s now %r; %s" % (mid, line, touched))
            t._current.detail = line


@suite.chain("scene_temperament")
def scene_temperament(t):
    """sc_temperament (temperament, inv_temperament): four viewers before a good and a bad mark. The psychopath feels nothing; the sensitive
    (Nerves -2, volatile: GraffitiTemperament rows bad/good/craft 1.5) takes both larger; the clean freak (Neurotic 2: neat 2) gets the Mess
    debuff and, its mood lowered past the minor threshold, the compulsive cleaning break scrubs a mark. Control: the ordinary viewer's
    offsets equal the def values. Restore: none here; the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save. "Sensitive" and "clean freak" are the personality pass's
    vanilla anchors (design/RimMandrake/graffiti_personality_pass_2026-11-07.md:13)."""
    x, z = t.anchor
    cast = {"GrfPlain": "Industriousness:1", "GrfPsycho": "Psychopath", "GrfSens": "Nerves:-2", "GrfNeat": "Neurotic:2"}
    want = {"GrfPlain": {"numb": "False", "fine": "1", "ugly": "1", "neat": "0"}, "GrfPsycho": {"numb": "True"},
            "GrfSens": {"numb": "False", "fine": "1.5", "ugly": "1.5"}, "GrfNeat": {"numb": "False", "neat": "2"}}
    spots = {"GrfPlain": (x - 1, z - 3), "GrfPsycho": (x + 1, z - 3), "GrfSens": (x, z - 2), "GrfNeat": (x, z - 4)}
    good, bad = (x - 4, z), (x + 4, z)
    marks, thoughts = {}, {}
    with t.component("site_ready_temperament"):
        _site_start(t)
        _prep_site(t, 40)
        _wall_run(t, x - 8, z + 1, 17)
        t.bridge_call("jawa/map_commit")
        t.bridge_call("jawa/paint_area", area="home", ops="%d,%d,17,8" % (x - 8, z - 6), value=True)   # the cleaning break's reach
        for nick, traits in sorted(cast.items()):
            got, tr = _cast(t, "Recruit", "%s/%s/" % (nick, traits))
            # Visit 2 on ArchBig, 2026-12-06: two casts running drew GrfNeat a backstory that rules Cleaning out ('BREAK GrfNeat can False
            # neat 2 cleaning False'); the break's own gate is rightly closed to a pawn who cannot clean, and the scene read FAIL. The clean
            # freak is cast again (the incapable one vanished, no death) until it can clean; a cast that never can is no valid opportunity.
            for _ in range(6 if nick == "GrfNeat" else 0):
                if not t._guard() or _word(_probe_line(t, SOCIAL_PROOF, "BreakCanOccur", nick, "BREAK"), "cleaning") == "True":
                    break
                t.bridge_call("jawa/pawn_force_incapacitate", pawn=_id_of(t, nick), action="vanish")
                got, tr = _cast(t, "Recruit", "%s/%s/" % (nick, traits))
            if t._guard() and nick == "GrfNeat" and _word(_probe_line(t, SOCIAL_PROOF, "BreakCanOccur", nick, "BREAK"), "cleaning") != "True":
                raise ExpectationFailed("SITE: seven casts of the clean freak GrfNeat could not clean (their backstories rule Cleaning out): "
                                        "the cleaning break's gate is rightly closed, so this site gives no valid opportunity")
            if t._guard() and tr != [traits.replace(":0", "")]:
                raise ExpectationFailed("%s cast as %s, the game reads its traits %s" % (nick, traits, tr))
            tm = _temper(t, nick)
            off = {k: (v, tm.get(k)) for k, v in want[nick].items() if tm.get(k) != v}
            if t._guard() and off:
                raise ExpectationFailed("%s's temperament (want, read): %s -- Temper %s" % (nick, off, tm))
            _settle_painter(t, nick)
            _hold_at(t, nick, *spots[nick])
        for nick, art in (("GrfFine", 20), ("GrfClumsy", 1)):
            _cast(t, "Recruit", "%s//%d" % (nick, art))
            _settle_painter(t, nick)
        _no_cleaning(t)
        # the good mark is a stencil; the bad one the plain ordered tag (the Vandal can't be ordered: PLAIN_ORDER_DEF). Each is ordered again
        # until its craft is in its band (good or better, poor or worse): the craft is the mod's roll, the band is the site's
        for key, painter, defn, cell, ok in (("good", "GrfFine", ART_DEF, good, lambda c: c >= 3),
                                             ("bad", "GrfClumsy", UGLY_ORDER_DEF, bad, lambda c: c <= 1)):
            mid, craft, line, rolls = _order_in_band(t, painter, defn, "", cell[0], cell[1], ok)
            if t._guard():
                marks[key] = (mid, craft, line)
        for painter in ("GrfFine", "GrfClumsy"):
            t.bridge_call("jawa/set_draft", pawnId=painter, drafted=True)
            _order_walk(t, painter, x + 20, z - 12)
        if t._guard():
            gc, bc = marks["good"][1], marks["bad"][1]
            if gc < 3 or bc > 1:          # CraftStage (RM_GraffitiKernel.cs:1059): good+ is fine art, poor or worse is ugly
                raise ExpectationFailed("SITE: the crafts came out good=%s bad=%s (want good or better, poor or worse); re-stage: %s"
                                        % (CRAFTS[gc], CRAFTS[bc], [marks[k][2] for k in marks]))
            t._current.detail = "good %s, bad %s" % (CRAFTS[gc], CRAFTS[bc])

    with t.component("viewers_pass_both_marks"):
        t.wait_ticks(2500)
        for nick in cast:
            thoughts[nick] = {x["def"]: x for x in _graffiti_thoughts(t, nick)} if t._guard() else {}
        if t._guard():
            t._current.detail = "; ".join("%s %s" % (n, {d: round(float(v.get("moodOffset") or 0), 2) for d, v in th.items()})
                                          for n, th in sorted(thoughts.items()))

    def want_offset(defn, stage, factor):
        st = THOUGHT_STAGES.get(defn) or []
        if not st:
            raise ExpectationFailed("no stages for %s in Defs/ThoughtDefs*.xml" % defn)
        return st[max(0, min(int(stage or 0), len(st) - 1))] * factor

    def offsets(nick, factor, defs=("RM_Graffiti_FineArt", "RM_Graffiti_UglyMark")):
        rows = []
        for d in defs:
            th = thoughts[nick].get(d)
            if th is None:
                raise ExpectationFailed("%s holds no %s; its thoughts %s" % (nick, d, sorted(thoughts[nick])))
            got, exp = float(th.get("moodOffset") or 0), want_offset(d, th.get("stage"), factor)
            rows.append((d, got, exp))
        bad_rows = [r for r in rows if abs(r[1] - r[2]) > 0.05]
        if bad_rows:
            raise ExpectationFailed("%s offsets (def, read, expected) off by more than 0.05: %s" % (nick, bad_rows))
        return rows

    with t.component("control_ordinary_offsets_equal_defs"):
        if t._guard():
            t._current.detail = "%s" % offsets("GrfPlain", 1.0)

    with t.component("psychopath_feels_nothing"):
        if t._guard() and thoughts["GrfPsycho"]:
            raise ExpectationFailed("the psychopath holds %s off the walls" % sorted(thoughts["GrfPsycho"]))

    with t.component("sensitive_larger_both_ways"):
        if t._guard():
            t._current.detail = "%s" % offsets("GrfSens", 1.5)

    with t.component("clean_freak_extra_debuff"):
        if t._guard():
            mess = thoughts["GrfNeat"].get("RM_Graffiti_Mess")
            if mess is None or int(mess.get("stage") or 0) != 1:
                raise ExpectationFailed("the clean freak (neat 2) holds no Mess at stage 1 (filth all over the walls): %s" % thoughts["GrfNeat"])
            if float(mess.get("moodOffset") or 0) >= 0:
                raise ExpectationFailed("the clean freak's Mess is not a debuff: %r" % mess)
            t._current.detail = "Mess %+.1f; Ugly %s" % (float(mess["moodOffset"]), thoughts["GrfNeat"].get("RM_Graffiti_UglyMark"))

    with t.component("clean_freak_cleaning_break"):
        if t._guard():
            th = t.bridge_call("jawa/pawn_break_thresholds", pawn="GrfNeat") or {}
            if not th.get("success"):
                raise ExpectationFailed("jawa/pawn_break_thresholds unreadable: %r" % th)
            t.bridge_call("jawa/pawn_need", pawn="GrfNeat", action="need", need="Mood", level=max(0.0, float(th["thresholdMinor"]) - 0.05))
            th = t.bridge_call("jawa/pawn_break_thresholds", pawn="GrfNeat") or {}
            if float(th.get("marginToMinor", 1)) >= 0:
                raise ExpectationFailed("the clean freak's mood did not fall past its minor threshold: %r" % th)
            t.bridge_call("jawa/set_draft", pawnId="GrfNeat", drafted=False)
            before = _all_marks(t, _whole_map(t))
            r = t.bridge_call("jawa/pawn_force_mental_break", pawn="GrfNeat", breakDef=CLEAN_BREAK)
            if not ((r or {}).get("started") and (r or {}).get("mentalStateAfter") == CLEAN_STATE):
                raise ExpectationFailed("the cleaning break did not start %s: %r" % (CLEAN_STATE, r))
            waited, gone = 0, []
            with _own_spree([_id_of(t, "GrfNeat")], state=CLEAN_STATE):
                while waited < 6000 and not gone and t._guard():
                    t.wait_ticks(500)
                    waited += 500
                    gone = sorted(set(before) - set(_all_marks(t, _whole_map(t))))
            if not gone:
                raise ExpectationFailed("the clean freak in %s scrubbed no mark in %d ticks" % (CLEAN_STATE, waited))
            t._current.detail = "mood margin %.2f; scrubbed %s in %d ticks" % (float(th["marginToMinor"]), gone, waited)

    with t.component("cleaning_break_open_only_to_clean_freaks"):
        if t._guard():
            can = {}
            for nick in ("GrfNeat", "GrfPlain", "GrfSens"):
                can[nick] = _word(_probe_line(t, SOCIAL_PROOF, "BreakCanOccur", nick, "BREAK"), "can")
            if t._guard() and (can["GrfNeat"] != "True" or can["GrfPlain"] != "False" or can["GrfSens"] != "False"):
                raise ExpectationFailed("the cleaning break's own gate (BreakCanOccur, %s): %s; want only the clean freak (neat 2) open"
                                        % (BREAK_GATE_ITEM, can))
            t._current.detail = "BreakCanOccur %s" % can


GRUDGE_NOT_BEFORE_MAX = 1300   # past AddGrudge's longest notBefore delay (Rand.Range(240, 1200)), so the giver's read is not early


@suite.chain("scene_fight_giver")
def scene_fight_giver(t):
    """sc_fight_giver (fights_reasons, inv_social_layer; split from sc_fights): three subjects of one painter's mockeries, each staged to pick
    a confrontation (_stage_pick), and a bystander. The answer giver (JobGiver_AnswerMark, read by RM_GraffitiSocialProof.Give) is asked for
    each: the free subject gets RM_ConfrontPainter against the painter over the mockery; the drafted subject, the subject penned in an allowed
    area that holds no painter, and the bystander get nothing. A bounded run then shows the free subject confront the painter, the play log
    naming the mark as the reason, and every confrontation subject against painter. Controls: with the giver's allowed-area read skipped
    (RM_GraffitiSocialProof.AreaRead skip, a test probe) the penned subject gets the confrontation, so the pen is what stops it; with the
    social layer off the free subject gets nothing. No days of play: the giver's answer is read, not waited for. Restore: the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save; socialEnabled and the area read are put back here."""
    x, z = t.anchor
    painter, bystander = "GrfFightP", "GrfFightBy"
    acc, subs, marks = [], {}, {}
    spot = (x + 24, z - 6)                                   # the painter's spot: east of the wall run, outside the pen
    with t.component("site_ready_fight_giver"):
        _site_start(t)
        _hold_free_painters(t)          # the quicktest's colonists paint and answer nothing here (see _stage_pick for the painter)
        _prep_site(t, 60)
        _wall_run(t, x - 20, z + 1, 41)
        t.bridge_call("jawa/map_commit")
        _recruit(t, painter, PLAIN, 10)
        _recruit(t, bystander)
        _no_cleaning(t)
        for i, role in enumerate(("drafted", "penned", "free")):
            if t._guard():
                cells = [(x - 20 + 14 * i + 2 * k, z) for k in range(7)]
                nick, _mid, m, _tries = _stage_pick(t, acc, "Confront", painter, HOT, 0, cells, "GrfG%s" % role[:2].capitalize())
                subs[role], marks[role] = nick, m
        if t._guard():
            _hold_at(t, painter, spot[0], spot[1], ticks=600)
            px, pz = marks["penned"]["x"], marks["penned"]["z"] - 3
            pen = (px - 2, pz - 2, 5, 5)
            a = t.bridge_call("jawa/new_allowed_area", label="GrfPen") or {}
            p = t.bridge_call("jawa/paint_area", area="GrfPen", ops="%d,%d,%d,%d" % pen) or {}
            q = t.bridge_call("jawa/set_player_settings", pawnId=subs["penned"], area="GrfPen") or {}
            if not (a.get("success") and p.get("success", True) and q.get("success")):
                raise ExpectationFailed("SITE: the pen did not take: new_allowed_area %r; paint_area %r; set_player_settings %r" % (a, p, q))
            # A grudge is acted on only from its notBefore, 240..1200 ticks after the read (GraffitiSocial.AddGrudge; GrudgeOf returns
            # nothing before it), and the giver was asked about 600 ticks after the free subject's read: 'job none' three times (visit 1 on
            # ArchBig, 2026-12-06). The subjects wait it out still drafted (a drafted pawn never answers), so no grudge is spent early.
            t.wait_ticks(GRUDGE_NOT_BEFORE_MAX)
            for role in ("penned", "free"):
                t.bridge_call("jawa/set_draft", pawnId=subs[role], drafted=False)
            _hold_at(t, bystander, x + 3, z - 5, ticks=0)
            t.bridge_call("jawa/set_draft", pawnId=bystander, drafted=False)
            _fed(t, painter, bystander, *subs.values())
            t._current.detail = "subjects %s, pen %s, painter at %s" % (subs, pen, spot)

    def give(nick):
        return _probe_line(t, SOCIAL_PROOF, "Give", nick, "GIVE")

    with t.component("giver_free_subject_confronts_painter"):
        g = give(subs.get("free", ""))
        if t._guard():
            # Give asks the giver with the grudge due (RM_GraffitiSocialProof.Give): the undraft's own think-tree run postponed it
            if (_word(g, "job"), _word(g, "target"), _word(g, "mark")) != (CONFRONT_JOB, painter, MOCKERY_DEF):
                _, _, gr = _story(t, acc)
                fm = marks.get("free") or {}
                raise ExpectationFailed("the free subject's answer: %s (want %s against %s over %s); grudges %s; its mockery %s"
                                        % (g, CONFRONT_JOB, painter, MOCKERY_DEF, {k: v for k, v in gr.items() if k in subs.values()},
                                           _mark_line(t, (fm.get("x"), fm.get("z"))) if fm else None))
            t._current.detail = g

    with t.component("giver_drafted_subject_gets_nothing"):
        g = give(subs.get("drafted", ""))
        if t._guard():
            if _word(g, "job") != "none" or _word(g, "drafted") != "True":
                raise ExpectationFailed("the drafted subject's answer: %s (want none, drafted True)" % g)
            t._current.detail = g

    with t.component("control_area_read_skipped_penned_confronts"):
        try:
            _static(t, SOCIAL_PROOF, "AreaRead", "skip")
            g = give(subs.get("penned", ""))
        finally:
            _static(t, SOCIAL_PROOF, "AreaRead", "on")
        if t._guard():
            if _word(g, "job") != CONFRONT_JOB:
                raise ExpectationFailed("with the area read skipped the penned subject still gets %s: the pen is not what stops it" % g)
            t._current.detail = g

    with t.component("giver_penned_subject_stays"):
        g = give(subs.get("penned", ""))
        if t._guard():
            if _word(g, "job") != "none" or _word(g, "area") != "GrfPen":
                raise ExpectationFailed("the penned subject's answer: %s (want none, area GrfPen)" % g)
            t._current.detail = g

    with t.component("giver_bystander_gets_nothing"):
        g = give(bystander)
        if t._guard():
            if _word(g, "job") != "none":
                raise ExpectationFailed("the bystander, no mark about it, gets %s" % g)
            t._current.detail = g

    with t.component("control_social_off_free_gets_nothing"):
        try:
            t.set_setting(SETTINGS, {"socialEnabled": False})
            g = give(subs.get("free", ""))
        finally:
            t.set_setting(SETTINGS, {"socialEnabled": True})
        if t._guard():
            if _word(g, "job") != "none":
                raise ExpectationFailed("social layer off, the free subject still gets %s" % g)
            t._current.detail = g

    with t.component("free_subject_confronts_painter_over_the_mark"):
        # The painter is let go for the run: a confrontation fails at once on a drafted painter (JobDriver_ConfrontPainter's FailOn,
        # "a painter under the player's orders is not to be had out with"), and _stage_pick and _hold_at had held it drafted, so in visit 1
        # on ArchBig (2026-12-06) the giver answered and 30000 ticks of play showed nothing. Painting is off while it is free: its own joy
        # painting went over a staged mockery before, and after 20000 ticks the free subject painted over it too; a grudge whose mark is
        # gone is dropped (GraffitiSocial.GrudgeOf). Painting off touches no answer the bar claims (selftest_graffiti_fight_giver_site.py).
        waited, lines, why = 0, [], []
        try:
            t.set_setting(SETTINGS, {"paintingEnabled": False})
            t.bridge_call("jawa/set_draft", pawnId=painter, drafted=False)
            while waited < 30000 and t._guard() and not why:
                _fed(t, painter, bystander, *subs.values())
                t.wait_ticks(1000)
                waited += 1000
                _story(t, acc)
                lines = [l for l in acc if " confronts " in l]
                if any((" %s confronts %s:" % (subs["free"], painter)) in l for l in lines):
                    log, _ = _static(t, SOCIAL_PROOF, "PlayLog", "200")
                    why = [ln for ln in log.splitlines()
                           if ("%s confronted %s about what %s painted about %s" % (subs["free"], painter, painter, subs["free"])) in ln]
        finally:
            t.set_setting(SETTINGS, {"paintingEnabled": True})
        if t._guard():
            bad = [l for l in lines if not any((" %s confronts %s:" % (s, painter)) in l for s in subs.values()) or bystander in l]
            went = [l for l in lines if (" %s confronts " % subs["drafted"]) in l or (" %s confronts " % subs["penned"]) in l]
            if not why or bad or went:
                raise ExpectationFailed("in %d ticks: play log reason %s; confrontations not subject against painter %s; by the drafted or penned "
                                        "subject %s" % (waited, why, bad, went))
            t._current.detail = "%d ticks: %s" % (waited, why[0])


@suite.chain("scene_reread_clock")
def scene_reread_clock(t):
    """sc_reread_clock (rereads_daily, inv_viewer_mood; split from sc_rereads): a walker held in sight of a mockery and a plain mark reads each
    once; the same day it rereads neither; the mockery's memory of its read is then set a day back (RM_GraffitiSocialProof.AgeRead, the
    clock of the memory) and the walker rereads it exactly once, and its opinion off the mark is made once and never renewed. Controls: the
    plain mark, its memory not aged, is not reread (the day is the mark's own clock); a viewer who sees the mockery across the open yard and
    one shut in a room with its own mark each read theirs; a viewer behind the route wall, within sight radius, reads nothing. No days of
    play. Restore: none here; the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save."""
    x, z = t.anchor
    walker, painter, subject = "GrfWalk", "GrfBrush", "GrfButt"
    yard, roomed, walled = "GrfYard", "GrfRoom", "GrfWall"
    # m3 on the inside of the room's NORTH wall (its front face): at (x + 13, z + 3) it faced the hidden south wall and an edge-on west wall,
    # the brush spent the order there and painted nothing (visit 1 on ArchBig, 2026-12-06)
    m1, m2, m3 = (x - 4, z - 1), (x + 2, z - 1), (x + 13, z + 7)
    reads, held, opinions0 = [], set(), {}

    def poll():
        got, per = _ledger(t)
        reads.extend(got)
        held.update(n for n, lines in per.items() if lines)
        return got, per

    def at(nick, cell, kind=None):
        return [r for r in reads if r[1] == nick and (r[4], r[5]) == cell and (kind is None or r[2] == kind)]

    def opinions(per):
        return {o.group(1) + " " + o.group(3): int(o.group(4)) for o in (_OPINION_RE.match(ln) for ln in per.get(walker, [])) if o}

    with t.component("site_ready_reread_clock"):
        _site_start(t)
        # the quicktest's own colonists drafted: their joy-painted sign and piece moved the walker's opinions in opinion_changes_once's
        # window (visit 1 on ArchBig, 2026-12-06: 'Coyote Paints our sign on the walls', 'Paulo Made that piece on the wall')
        _hold_free_painters(t)
        _prep_site(t, 60)
        _walls(t, [(i, z) for i in range(x - 10, x + 11)])
        _walls(t, [c for c in _box(x - 7, z, x - 1, z + 6) if c[1] != z], door=(x - 4, z + 6))
        _walls(t, _box(x + 12, z + 2, x + 18, z + 8), door=(x + 15, z + 8))
        t.bridge_call("jawa/map_commit")
        for nick in (walker, painter, subject, yard, roomed, walled):
            _cast(t, "Recruit", "%s//%s" % (nick, 12 if nick == painter else ""))
            _settle_painter(t, nick)
        _no_cleaning(t)
        for v in (walker, yard, roomed, walled):
            _static(t, SOCIAL_PROOF, "Befriend", "%s/%s" % (v, subject))
        _hold_at(t, walled, x - 4, z + 2)
        _hold_at(t, roomed, x + 16, z + 6)
        _hold_at(t, yard, x - 4, z - 7)
        _hold_at(t, walker, x - 24, z - 2)                # out of sight of every mark while they are painted
        # the mockery's subject, free, read the mark about itself and answered it (a Scrub): m1 was gone before its read could be aged
        # (visit 1 on ArchBig, 2026-12-06: 'error=no mark at (121, 0, 124)'). It waits drafted beside the painter's far spot, out of sight.
        _hold_at(t, subject, x + 24, z - 14, ticks=0)
        for (cx, cz), defn in ((m1, MOCKERY_DEF), (m2, PLAIN_ORDER_DEF), (m3, MOCKERY_DEF)):
            _order_mark(t, painter, defn, subject if defn == MOCKERY_DEF else "", cx, cz)
        t.bridge_call("jawa/set_draft", pawnId=painter, drafted=True)
        _order_walk(t, painter, x + 25, z - 12)
        if t._guard():
            poll()
            if at(walker, m1) or at(walker, m2):
                raise ExpectationFailed("SITE: the walker read a mark before it was brought in sight: %s" % [r for r in reads if r[1] == walker])

    with t.component("first_read_in_sight"):
        if t._guard():
            _hold_at(t, walker, x - 1, z - 3, ticks=0)
            waited = 0
            while waited < 6000 and t._guard() and not (at(walker, m1) and at(walker, m2)):
                t.wait_ticks(500)
                waited += 500
                _, per = poll()
                if not opinions0 and at(walker, m1):
                    opinions0 = opinions(per)
            if not at(walker, m1, "reads") or not at(walker, m2, "reads"):
                raise ExpectationFailed("the walker in sight of both marks for %d ticks: reads %s" % (waited, [r for r in reads if r[1] == walker]))
            t._current.detail = "first reads %s" % [r for r in reads if r[1] == walker]

    with t.component("no_reread_same_day"):
        if t._guard():
            t.wait_ticks(6000)
            poll()
            again = at(walker, m1, "rereads") + at(walker, m2, "rereads")
            if again:
                raise ExpectationFailed("the walker reread within the day of its first read: %s" % again)

    with t.component("reread_once_a_day_on"):
        if t._guard() and _mark_line(t, m1) is None:
            # m1 gone before its read could be aged (visit 1 on ArchBig, 2026-12-06, twice): name what stands near it and every trace line
            # about its cell, so the next reading says who took it (an answer, a free painter going over it, or weathering)
            text, _ = _static(t, SOCIAL_PROOF, "Marks")
            near = [ln for ln in (text or "").splitlines() if any(("(%d, 0, %d)" % (m1[0] + d, m1[1])) in ln for d in range(-3, 4))]
            raise ExpectationFailed("SITE: the mockery at %s is gone before its read was aged; marks near it %s; trace about it %s"
                                    % (m1, near, [l for l in _trace_lines(t) if ("(%d, 0, %d)" % m1) in l][-6:]))
        aged = _probe_line(t, SOCIAL_PROOF, "AgeRead", "%s/%d,%d/%d" % (walker, m1[0], m1[1], READ_AGAIN_TICKS), "AGED")
        if t._guard():
            if " now " not in aged:
                raise ExpectationFailed("SITE: the mockery's memory of the walker's read was not aged: %s" % aged)
            waited = 0
            while waited < 6000 and t._guard() and not at(walker, m1, "rereads"):
                t.wait_ticks(500)
                waited += 500
                poll()
            t.wait_ticks(6000)
            poll()
            r1 = at(walker, m1, "rereads")
            if len(r1) != 1:
                raise ExpectationFailed("a day on by the mark's clock, the walker reread the mockery %d time(s), want exactly 1: %s (%s)" % (len(r1), r1, aged))
            t._current.detail = "%s; reread at %s" % (aged, r1[0][0])

    with t.component("control_unaged_mark_not_reread"):
        if t._guard():
            r2 = at(walker, m2, "rereads")
            if r2:
                raise ExpectationFailed("the plain mark, its memory not aged, was reread: %s (a reread not on the mark's own clock)" % r2)

    with t.component("opinion_changes_once"):
        if t._guard():
            _, per = poll()
            now = opinions(per)
            if not opinions0:
                raise ExpectationFailed("the walker's first read of the mockery left no opinion off the walls")
            renewed = {k: (opinions0[k], now[k]) for k in opinions0 if k in now and now[k] <= opinions0[k]}
            new = sorted(set(now) - set(opinions0))
            if renewed or new:
                names = {k.split(" ", 1)[0] for k in list(renewed) + new}
                text, _ = _static(t, SOCIAL_PROOF, "Marks")
                about = [ln for ln in (text or "").splitlines() if any((" about %s " % n) in ln or (" by %s " % n) in ln for n in names)]
                raise ExpectationFailed("the walker's opinions changed after the first read: renewed (age then, now) %s, new %s; marks by or about them %s; walker reads %s"
                                        % (renewed, new, about, [r for r in reads if r[1] == walker]))
            t._current.detail = "opinions (age at first read -> now): %s" % {k: (opinions0[k], now.get(k)) for k in opinions0}

    with t.component("in_sight_viewer_gains_thought"):
        if t._guard():
            if not at(yard, m1) or yard not in held:
                raise ExpectationFailed("the yard viewer, 6 cells from the mockery in the open: reads %s, thought %s"
                                        % ([r for r in reads if r[1] == yard], yard in held))

    with t.component("same_room_viewer_gains_thought"):
        if t._guard():
            if not at(roomed, m3) or roomed not in held:
                raise ExpectationFailed("the viewer shut in the room with its mark: reads %s, thought %s"
                                        % ([r for r in reads if r[1] == roomed], roomed in held))

    with t.component("control_walled_viewer_no_thought"):
        if t._guard():
            mine = [r for r in reads if r[1] == walled]
            if mine or walled in held:
                raise ExpectationFailed("the viewer behind the route wall read %s (thought %s): a thought without sight" % (mine, walled in held))


@suite.chain("scene_mood_returns_to_zero")
def scene_mood_returns_to_zero(t):
    """sc_mood_returns_to_zero (stories_not_tax; split from sc_lived_in_soak): six viewers, one of each temperament the mod reads, each read
    a mockery, a plain mark and an art mark once; the marks are scrubbed and every Graffiti thought is aged past its end
    (RM_GraffitiSocialProof.AgeThoughts); each viewer's summed Graffiti mood then reads 0 with no Graffiti thought left. Control: a viewer
    shown a new mark every hour for three hours (its thoughts aged the same hour by hour) does not read 0, so the reader is not blind to
    thoughts. No weeks of play: the thought's own clock is aged. Restore: none here; the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save."""
    x, z = t.anchor
    painter, subject = "GrfMoodP", "GrfMoodS"
    cast = {"GrfMPlain": PLAIN, "GrfMPsycho": "Psychopath", "GrfMSens": "Nerves:-2", "GrfMNeat": "Neurotic:2", "GrfMHot": HOT,
            "GrfMKind": "Kind"}
    cells = {(x - 4, z): (MOCKERY_DEF, subject), (x, z): (PLAIN_ORDER_DEF, ""), (x + 4, z): (ART_DEF, "")}
    spots = [(x - 3 + i, z - 3 - (i % 2)) for i in range(6)]
    before = {}
    with t.component("site_ready_mood_returns_to_zero"):
        _site_start(t)
        # the quicktest's colonists held: marks they painted in the 500-tick settle gave the viewers fresh FineArt and Amused thoughts
        # after the aging (visit 1 on ArchBig, 2026-12-06: 'aged 0', sum 2.1)
        _hold_free_painters(t)
        _prep_site(t, 40)
        _wall_run(t, x - 8, z + 1, 17)
        t.bridge_call("jawa/map_commit")
        _recruit(t, painter, PLAIN, 10)
        _recruit(t, subject)
        _no_cleaning(t)
        for (nick, traits), (sx, sz) in zip(sorted(cast.items()), spots):
            _cast(t, "Recruit", "%s/%s/" % (nick, traits))
            _settle_painter(t, nick)
            _static(t, SOCIAL_PROOF, "Befriend", "%s/%s" % (nick, subject))
            _hold_at(t, nick, sx, sz, ticks=0)
        for (cx, cz), (defn, about) in sorted(cells.items()):
            _order_mark(t, painter, defn, about, cx, cz)
        t.bridge_call("jawa/set_draft", pawnId=painter, drafted=True)
        _order_walk(t, painter, x + 25, z - 12)
        t.wait_ticks(3000)                                 # every viewer reads each mark once
        for nick in cast:
            line = _probe_line(t, SOCIAL_PROOF, "AgeThoughts", nick, "MOOD")
            before[nick] = line
        if t._guard():
            with_thoughts = [n for n, ln in before.items() if int(_word(ln, "thoughts") or 0) > 0]
            if len(with_thoughts) < 2:
                raise ExpectationFailed("SITE: only %s hold a Graffiti thought after the marks: nothing to return to zero (%s)" % (with_thoughts, before))
            t._current.detail = "; ".join(before.values())

    with t.component("mood_sum_zero_after_thoughts_end"):
        after = {}
        if t._guard():
            t.bridge_call("jawa/destroy_batch", rects="%d,%d,17,3" % (x - 8, z - 1), categories="Filth")
            if _all_marks(t, "%d,%d,17,3" % (x - 8, z - 1)):
                raise ExpectationFailed("SITE: the marks still stand after the scrub")
            for nick in cast:
                after[nick] = _probe_line(t, SOCIAL_PROOF, "AgeThoughts", "%s/%d" % (nick, 20 * 60000), "MOOD")
            t.wait_ticks(500)
            for nick in cast:
                after[nick] = _probe_line(t, SOCIAL_PROOF, "AgeThoughts", nick, "MOOD")
            off = {n: ln for n, ln in after.items() if float(_word(ln, "sum") or 0) != 0 or int(_word(ln, "thoughts") or 0) != 0}
            if off:
                raise ExpectationFailed("thoughts aged past their ends with the marks gone, Graffiti mood not 0: %s" % off)
            t._current.detail = "; ".join(after.values())

    with t.component("control_hourly_marks_not_zero"):
        if t._guard():
            nick = "GrfMPlain"
            sx, sz = spots[sorted(cast).index(nick)]
            for h in range(3):
                _order_mark(t, painter, MOCKERY_DEF, subject, x - 6 + 4 * h, z)
                t.bridge_call("jawa/set_draft", pawnId=painter, drafted=True)
                _order_walk(t, painter, x + 25, z - 12)
                t.wait_ticks(2500)
                _probe_line(t, SOCIAL_PROOF, "AgeThoughts", "%s/2500" % nick, "MOOD")
            line = _probe_line(t, SOCIAL_PROOF, "AgeThoughts", nick, "MOOD")
            if float(_word(line, "sum") or 0) == 0:
                raise ExpectationFailed("a new mockery every hour for three hours, %s reads Graffiti mood 0: the reader is blind (%s)" % (nick, line))
            t._current.detail = line
