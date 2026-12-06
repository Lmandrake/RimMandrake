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
    _probe_line,
    _word,
    ART_DEF,
    BREAK_GATE_ITEM,
    CLEAN_BREAK,
    CLEAN_STATE,
    CRAFTS,
    ENEMY_OPINION,
    ExpectationFailed,
    FRIEND_OPINION,
    HATED_OPINION,
    HOT,
    MOCKERY_DEF,
    PLAIN,
    SOCIAL_PROOF,
    SPREE_BREAK,
    SUITE_TOGGLES,
    THOUGHT_STAGES,
    TRIBUTE_DEF,
    VANDAL_DEF,
    _all_marks,
    _cast,
    _craft_at,
    _fed,
    _graffiti_thoughts,
    _hold_at,
    _hot,
    _mark_line,
    _marks_by,
    _no_cleaning,
    _opinion,
    _order_mark,
    _own_spree,
    _prep_site,
    _reads,
    _recruit,
    _settle_painter,
    _site_start,
    _stage_pick,
    _static,
    _story,
    _temper,
    _wall_run,
    _whole_map,
    re,
)

suite = Suite("Graffiti")
suite.toggles = list(SUITE_TOGGLES)

@suite.chain("scene_mockery")
def scene_mockery(t):
    """sc_mockery (mockery): a feuding colonist paints a mockery of the other; its subject is hurt (Humiliated) and thinks less of the painter
    (PaintedMe), a rival of the subject enjoys it, the mark's subject is the target, and a neutral viewer holds no amused thought. Control: a
    plain tag by the same painter, read by the same subject first, moves no opinion off the walls. Restore: the runner destroys the quicktest map.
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
            _order_mark(t, painter, VANDAL_DEF, "", *tag_at)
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
            _order_mark(t, painter, MOCKERY_DEF, subject, *mock_at)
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


@suite.chain("scene_tribute_memorial")
def scene_tribute_memorial(t):
    """sc_tribute_memorial (tribute_memorial): a colonist whose friend died paints a memorial on its own and its grief eases
    (RM_Graffiti_GriefEased, GraffitiSocial.cs:803); a colonist's partner paints it a tribute, which warms it (Honored) while its rival scoffs
    (HonoredMyEnemy: ReactionOf gives a tribute's reader with opinion of the subject <= -30 Scoffs, RM_GraffitiKernel.cs:801; Jealous is the
    maker's own lover's, and here that lover is the subject). Control: a colonist with no dead friend, painting through the same days, never
    paints a memorial. Restore: the runner destroys the quicktest map. The memorial is the hand's own choice (SocialMark, GraffitiSocial.cs:658);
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
            _order_mark(t, partner, TRIBUTE_DEF, beloved, x, z)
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
            rb, rr = _reads(acc, beloved, cell), _reads(acc, rival, cell)
            warm = [x for x in _graffiti_thoughts(t, beloved) if x.get("def") == "RM_Graffiti_Honored"]
            sour = [ln for ln in per.get(rival, []) if ln.startswith("  opinion of %s -" % partner)]
            jealous = [x for x in _graffiti_thoughts(t, rival) if x.get("def") == "RM_Graffiti_JealousOfWall"]
            if not rb or rb[0][4] != "Honored" or not warm:
                raise ExpectationFailed("%s read the tribute as %s, Honored %s" % (beloved, rb, warm))
            if not rr or rr[0][4] not in ("Scoffs", "Jealous") or not (sour or jealous):
                raise ExpectationFailed("%s (hates %s) read the tribute as %s; opinion lines %s, jealous %s" % (rival, beloved, rr, per.get(rival), jealous))
            t._current.detail = "%s Honored %+.1f; %s %s %s" % (beloved, float(warm[0].get("moodOffset") or 0), rival, rr[0][4], (sour or jealous)[0])

    with t.component("control_no_dead_friend_no_memorial"):
        if t._guard():
            mine = _marks_by(t, plain)
            if not mine:
                raise ExpectationFailed("SITE: %s painted nothing in the window, so its not painting a memorial rules nothing out" % plain)
            mem = [ln for ln in mine if " Memorial " in ln]
            if mem:
                raise ExpectationFailed("%s, who mourns nobody, painted a memorial: %s" % (plain, mem))
            t._current.detail = "%d mark(s) by %s, none a memorial" % (len(mine), plain)


@suite.chain("scene_answer_wall")
def scene_answer_wall(t):
    """sc_answer_wall (answer_wall): four standing mockeries, each with its subject, a friend of the subject and the painter, each staged so its
    subject's pick is one answer (_stage_pick: a Neurotic subject leans Scrub, RM_GraffitiKernel.cs:845 and TemperamentDefs_Graffiti.xml:42; a
    Tortured Artist leans Reply (:46); a hot head is the only one the confront band opens to); each answer job then completes: the scrub
    leaves the mark gone, the deface leaves it crossed out, the reply leaves the subject's mark beside it, the confront ends in a confrontation
    subject against painter. The painted-out case: the painter's spree goes over a hot colonist's tags (unordered, so Notify_WentOver gives a
    grudge, GraffitiSocial.cs:860) and that ends in a confrontation too. Control: a plain tag nobody minds gets no answer job and stands.
    Restore: the runner destroys the quicktest map."""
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
                        mine = [ln for ln in _marks_by(t, nick)]
                        near = [ln for ln in mine if abs(int(re.match(r"\((-?\d+)", ln).group(1)) - cell[0]) <= 6]
                        done = near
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
        for k in range(3):
            if not t._guard() or hit:
                break
            owner, wx, wz = "GrfAnsOut%d" % k, x - 20 + 15 * k, z + 25
            _recruit(t, owner, HOT, 3)                       # art 3: under CanReplyInPaint's 5, so a WorkDestroyed grudge is Confront or nothing
            _hot(t, owner)
            _wall_run(t, wx, wz, 4)
            t.bridge_call("jawa/map_commit")
            for cx in range(wx, wx + 4):
                for cz in (wz - 1, wz + 1):
                    _order_mark(t, owner, VANDAL_DEF, "", cx, cz)
            _hold_at(t, owner, wx + 1, wz - 6, ticks=300)
            _hold_at(t, painter, wx + 1, wz - 2, ticks=300)
            t.bridge_call("jawa/set_draft", pawnId=painter, drafted=False)
            r = t.bridge_call("jawa/pawn_force_mental_break", pawn=painter, breakDef=SPREE_BREAK)
            if t._guard() and not (r or {}).get("started"):
                raise ExpectationFailed("jawa/pawn_force_mental_break %s did not start the spree: %r" % (painter, r))
            grudge = None
            with _own_spree([painter]):
                waited = 0
                while waited < 12000 and t._guard():
                    t.wait_ticks(500)
                    waited += 500
                    _fed(t, owner, painter)
                    _, _, gr = _story(t, acc)
                    grudge = gr.get(owner) or grudge
            rounds.append((owner, grudge))
            if not grudge or grudge[0] != "Confront":
                t.bridge_call("jawa/pawn_force_incapacitate", pawn=owner, action="vanish")
                continue
            t.bridge_call("jawa/set_draft", pawnId=owner, drafted=False)
            waited = 0
            while waited < 20000 and t._guard() and not hit:
                t.wait_ticks(500)
                waited += 500
                _fed(t, owner, painter)
                _story(t, acc)
                hit = next((l for l in acc if (" %s confronts %s:" % (owner, painter)) in l), None)
        if t._guard():
            if not hit:
                raise ExpectationFailed("no painted-out colonist confronted %s: rounds (owner, grudge) %s; went-over lines %s"
                                        % (painter, rounds, [l for l in acc if "painted over" in l or "GrfAnsOut" in l][-8:]))
            t._current.detail = "%s; rounds %s" % (hit, rounds)

    with t.component("control_unoffending_mark_no_answer"):
        if t._guard():
            cell = (x + 20, rows["Reply"] - 1)
            mid, _ = _order_mark(t, tagger, VANDAL_DEF, "", *cell)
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
    offsets equal the def values. Restore: the runner destroys the quicktest map. "Sensitive" and "clean freak" are the personality pass's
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
        # the good mark is a stencil: a Scrawl (Vandal) is capped at poor craft (CraftCeiling, RM_GraffitiKernel.cs:999), so it never comes out good
        for key, painter, defn, cell in (("good", "GrfFine", ART_DEF, good), ("bad", "GrfClumsy", VANDAL_DEF, bad)):
            mid, m = _order_mark(t, painter, defn, "", *cell)
            if t._guard():
                craft, line = _craft_at(t, *cell)
                marks[key] = (mid, craft, line)
        for painter in ("GrfFine", "GrfClumsy"):
            t.bridge_call("jawa/set_draft", pawnId=painter, drafted=True)
            t.bridge_call("jawa/order_pawn", pawnId=painter, x=x + 20, z=z - 12, waitTicks=0)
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
