#!/usr/bin/env python3
"""sc_fight_giver's bounded run stages a confrontation that can happen: the painter is free, and nobody paints over the mockery.

Visit 1 on ArchBig, 2026-12-06 (item RIMMANDRAKE_TRACE_GRAFFITI_DUE_CONFRONT_NEVER_STARTED_IN_PLAY): every giver read passed, and in
30000 ticks of play the free subject never confronted the painter. The scene held the painter drafted for the whole run (_stage_pick
drafts it again after each order, _hold_at drafts it at its spot), and JobDriver_ConfrontPainter fails at once on a drafted painter
(JobDrivers_AnswerMark.cs, FailOn Painter.Drafted: "a painter under the player's orders is not to be had out with"). The giver still
hands out the job, so the giver probe passed while play could never show the confrontation: a held site (class SITE), not the mod.
The painter was drafted because its own joy painting went over the staged mockery, and a grudge whose mark is gone is dropped
(GraffitiSocial.GrudgeOf); after 20000 ticks the free subject also painted over the mockery. So painting stays off for the run.

The fake game below models those rules of the mod and runs the real chain (dn_social_wall.scene_fight_giver) on it:
  F1  a confrontation starts only while the painter is undrafted and the mockery stands (JobDriver_ConfrontPainter's FailOn);
  F2  an undrafted pawn with painting on paints over the mockery at its first free moment, and the grudge drops with the mark;
  F3  a drafted subject never answers.
  F4  the giver and the bounded run can act only once the staged grudge is due.
A1  the bounded run sees the free subject confront the painter (red on the parent: the painter stays drafted, F1).
A2  the painter is undrafted for the bounded run, and painting is off while it is free (red for a repair that only undrafts, F2).
A3  painting is switched back on at the end of the run.
A4  every giver read and control of the chain still passes on the fake game (the repair did not move them).
Run: python3 src/RimMandrake/Graffiti/selftest_graffiti_fight_giver_site.py [--scene <path of a dn_social_wall.py to load>]
"""
import contextlib
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
UTILS = os.path.join(ROOT, "src", "RimMandrake", "Utils")
for p in (UTILS, os.path.join(UTILS, "modcheck"), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

FAILS = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  -- " + str(detail)[:400]))
    if not ok:
        FAILS.append(name)


def load_scene(path):
    spec = importlib.util.spec_from_file_location("dn_social_wall_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Game(object):
    """The rules of the mod that the bounded run reads (F1..F4)."""

    def __init__(self, painter):
        self.painter = painter
        self.drafted = {}
        self.settings = {"paintingEnabled": True, "socialEnabled": True}
        self.mockery_standing = True
        self.free = None
        self.grudge_due = {}
        self.story, self.playlog = [], []
        self.area_skip = False
        self.painter_free_ticks = 0
        self.painted_while_painter_free = False
        self.ticks = 0

    def grudge_ready(self, nick):
        due = self.grudge_due.get(nick)
        return self.mockery_standing and due is not None and self.ticks >= due

    def wait(self, n):
        self.ticks += n
        free_painter = not self.drafted.get(self.painter, False)
        if free_painter:
            self.painter_free_ticks += n
        undrafted = [p for p in (self.painter, self.free) if p and not self.drafted.get(p, False)]
        if undrafted and self.settings["paintingEnabled"] and self.mockery_standing:      # F2
            self.mockery_standing = False
            if free_painter:
                self.painted_while_painter_free = True
        if (self.free and not self.drafted.get(self.free, False) and free_painter and self.grudge_ready(self.free)   # F1, F3, F4
                and self.settings["socialEnabled"] and not any(" confronts " in s for s in self.story)):
            self.story.append("[t%d] %s confronts %s: over the mockery" % (self.ticks, self.free, self.painter))
            self.playlog.append("%s confronted %s about what %s painted about %s" % (self.free, self.painter, self.painter, self.free))


class Fails(Exception):
    pass


class FakeT(object):
    def __init__(self, game):
        self.g = game
        self.anchor = (125, 125)
        self.components = {}
        self._current = None

    def _guard(self):
        return True

    @contextlib.contextmanager
    def component(self, name, **_kw):
        class C(object):
            detail = ""
        self._current = C()
        try:
            yield self._current
            self.components[name] = ("PASS", self._current.detail)
        except Fails as e:
            self.components[name] = ("FAIL", str(e))

    def bridge_call(self, tool, **params):
        if tool == "jawa/set_draft":
            self.g.drafted[params["pawnId"]] = bool(params["drafted"])
        return {"success": True}

    def set_setting(self, type_name, values, persist=False):
        self.g.settings.update(values)

    def wait_ticks(self, n):
        self.g.wait(n)


def patch(mod, game, t):
    painter = game.painter
    mod.ExpectationFailed = Fails
    for name in ("_site_start", "_hold_free_painters", "_prep_site", "_wall_run", "_no_cleaning", "_recruit", "_fed"):
        setattr(mod, name, lambda *a, **k: None)

    def hold_at(_t, nick, x, z, ticks=900):          # validation._hold_at: "Draft this colonist and walk it to (x, z)"
        game.drafted[nick] = True
    mod._hold_at = hold_at

    def stage_pick(_t, acc, want, painter_, traits, art, cells, tag, friend=None, budget=3000):
        nick = tag + "0"                              # validation._stage_pick: the subject held drafted, the painter drafted after its order
        game.drafted[nick] = True
        game.drafted[painter_] = True
        game.grudge_due[nick] = game.ticks + 1200  # longest documented grudge delay
        if tag == "GrfGFr":
            game.free = nick
        return nick, "mark-" + nick, {"x": cells[0][0], "z": cells[0][1]}, [(nick, want)]
    mod._stage_pick = stage_pick

    def static(_t, typ, method, args=""):
        if method == "AreaRead":
            game.area_skip = args == "skip"
            return "AREAREAD " + args, None
        if method == "PlayLog":
            return "\n".join(game.playlog), None
        return "", None
    mod._static = static

    def probe_line(_t, typ, method, args, head):      # RM_GraffitiSocialProof.Give, the giver read with the grudge due
        nick = args
        if not game.settings["socialEnabled"] or not game.grudge_ready(nick):
            return "GIVE %s job none target - mark - drafted %s area -" % (nick, game.drafted.get(nick, False))
        if game.drafted.get(nick, False):
            return "GIVE %s job none target - mark - drafted True area -" % nick
        if nick.startswith("GrfGPe") and not game.area_skip:
            return "GIVE %s job none target - mark - drafted False area GrfPen" % nick
        return "GIVE %s job %s target %s mark %s drafted False area -" % (nick, mod.CONFRONT_JOB, painter, mod.MOCKERY_DEF)
    mod._probe_line = probe_line

    def story(_t, acc):
        new = [s for s in game.story if s not in acc]
        acc.extend(new)
        return new, None, {}
    mod._story = story
    mod._mark_line = lambda *a, **k: None


def main(argv):
    path = os.path.join(HERE, "scenes", "dn_social_wall.py")
    if "--scene" in argv:
        path = os.path.abspath(argv[argv.index("--scene") + 1])
    mod = load_scene(path)
    game = Game("GrfFightP")
    t = FakeT(game)
    patch(mod, game, t)
    mod.scene_fight_giver(t)
    comps = t.components
    run = comps.get("free_subject_confronts_painter_over_the_mark", ("ABSENT", ""))
    check("A1 the bounded run sees the free subject confront the painter", run[0] == "PASS", run)
    check("A2 the painter is free for the bounded run and paints nothing (painting off while it is free)",
          game.painter_free_ticks > 0 and not game.painted_while_painter_free,
          "painter free %d ticks; painted while free %s" % (game.painter_free_ticks, game.painted_while_painter_free))
    check("A3 painting is on again at the end of the run", game.settings["paintingEnabled"] is True, game.settings)
    others = {k: v for k, v in comps.items() if k != "free_subject_confronts_painter_over_the_mark"}
    bad = {k: v for k, v in others.items() if v[0] != "PASS"}
    check("A4 every giver read and control passes (%d components)" % len(others), len(others) >= 7 and not bad, bad or others)
    print("worst: %s | cases read: 1 chain, %d components | limit: every component PASS" % (run, len(comps)))
    print("FAIL %d: %s" % (len(FAILS), FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
