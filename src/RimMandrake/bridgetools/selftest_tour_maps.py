#!/usr/bin/env python3
"""Selftest: the promises of a tour (design/specs/2026-12-31-walk-tour/boundary.md), each by its name.

The way from mod to mod and the sign file run as units of StationPostsSelfTest on the production core (the planted faults of those units:
selftest_station_posts.py). The two promises that only a game can keep are read here from the source, and live by prove_tour_maps.py.
The source check of the rest and the live proof itself (on a tour that this file plays) must each go red on a broken rest or post.
No game. Without dotnet.exe it FAILS as UNMEASURED. Run: python3 src/RimMandrake/bridgetools/selftest_tour_maps.py"""
import contextlib
import io
import os
import re
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selftest_station_posts as S  # noqa: E402
import prove_tour_maps as LIVE  # noqa: E402

GOT = {}


def unit(name):
    if not GOT:
        GOT.update(S.units(S.read(os.path.join(S.CS, S.CORE))))
    return [] if GOT.get(name) == "ok" else ["%s: %s" % (name, GOT.get(name, "no such unit"))]


def source(name, *wanted, text=None):
    body = S.nocomment(S.read(os.path.join(S.CS, name)) if text is None else text)
    return ["%s: %s" % (name, says) for says, pat in wanted if not re.search(pat, body)]


def t_next_leads_from_the_last_station_of_a_mod_to_the_board_of_the_next():
    return unit("tour_last_station_leads_to_the_next_mods_board") + unit("tour_maps_go_by_their_lowest_station")


def t_a_board_offers_the_next_mod():
    return unit("tour_a_board_passes_its_mod")


def t_back_leads_the_same_way_back():
    return unit("tour_back_from_a_board_is_the_mod_before")


def t_one_map_works_as_before():
    return unit("one_walk_goes_as_it_always_did")


def t_the_signs_of_every_map_come_back_with_the_save():
    return unit("sign_file_of_several_maps_comes_back") + unit("sign_file_of_old_still_reads")


def t_signs_go_on_a_map_that_is_not_in_view():
    return source("JawaBenchReviewLabels.cs",
                  ("the map of the call is not taken from mapId", r"Map map = mapId < 0 \? Find\.CurrentMap : Find\.Maps\.FirstOrDefault\(m => m\.uniqueID == mapId\)"),
                  ("add does not use that map", r"AddOp\(map, line, tag, "), ("clear does not use that map", r"L\.RemoveAll\([^;]*l\.MapId == map\.uniqueID"))


def t_the_camera_shows_the_scene_that_the_plan_names():
    return (unit("scene_that_the_plan_names_is_taken_as_it_stands")
            + source("JawaBenchReviewLabels.cs", ("the format key scene= is not read", r'k == "scene"[^}]*l\.Scene = JawaBenchStationPostsCore\.NamedScene\(v\)'),
                     ("a bad scene is not refused", r"if \(l\.Scene == null\) return"))
            + source("JawaBenchStationPosts.cs", ("the camera does not take the named scene", r"Core\.Box scene = LabelOf\(stop\)\?\.Scene \?\? Core\.Scene\(")))


def t_only_the_map_in_view_runs(text=None):
    return source("JawaBenchMapRest.cs",
                  ("the rest does not end with the loaded game", r"g == Current\.Game"),
                  ("a tick does not end the rest of another game, or does not read the view again",
                   r"if \(!On\) \{ _on = false; _view = null; return; \}\s*_view = Find\.CurrentMap;"), ("a thing of another map runs", r"return at == null \|\| at == _view;"),
                  ("a map at rest runs", r"_view == null \|\| __instance == _view\) return true;"), ("it is patched before anybody asks", r"if \(on && !Patched\)"),
                  ("a fault does not end the rest", r"Fault\(string where, Exception e\)\s*\{\s*_on = false;"), text=text)


# a tick that must turn the source check red: (old, new) in JawaBenchMapRest.cs
REST_PLANTS = (("                _view = Find.CurrentMap;\n", ""), ("if (!On) { _on = false; _view = null; return; }", "if (!On) return;"))


def t_the_source_check_sees_a_broken_tick():
    body, bad = S.read(os.path.join(S.CS, "JawaBenchMapRest.cs")), []
    for old, new in REST_PLANTS:
        if body.count(old) != 1:
            bad.append("the plant %r no longer applies" % old.strip())
        elif not t_only_the_map_in_view_runs(body.replace(old, new)):
            bad.append("passes without %r" % old.strip())
    return bad


class Said(Exception):
    pass


class Tour:
    """A game as the live proof sees it: map 1 holds the board, S1 and S2, map 2 the board and S3. `broken` is the planted fault."""

    STOPS = {1: [0, 1, 2], 2: [0, 3]}

    def __init__(self, broken):
        self.broken, self.view, self.at, self.rest, self.asked, self.kept = broken, 1, 0, False, False, None
        self.ran, self.labels, self.posts = {1: 0, 2: 0}, {1: [], 2: []}, []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def tick(self):
        if self.rest and not self.asked:                 # another game was loaded
            if self.broken != "a load keeps the old map":
                self.rest = False
        elif self.rest and self.broken != "the view is not read again":
            self.kept = self.view
        for m in self.ran:
            self.ran[m] += not self.rest or m == self.kept

    def drawn(self):
        m, stops = self.view, self.STOPS[self.view]
        i = stops.index(self.at)
        ways = [("Next: S%d" % stops[i + 1], m, stops[i + 1]) if i + 1 < len(stops) else ("Next mod: TWO" if m == 1 else "To the first mod: ONE", 3 - m, 0)]
        if i:
            ways.append(("Back: S%d" % stops[i - 1], m, stops[i - 1]))
        elif m == 2:
            ways.append(("Back: S2", 1, 2))
        else:
            ways.append(("Skip this mod, go to: TWO", 2, 0))
        self.posts = ways
        return [{"from": self.at, "text": t, "px": n, "py": 1} for n, (t, _, _) in enumerate(ways)]

    def click(self, n):
        text, m, at = self.posts[n]
        if not (self.broken == "Back from a board does nothing" and text.startswith("Back") and self.at == 0):
            self.view, self.at = m, at

    def call(self, tool, **k):
        name, act = tool.split("/")[1], k.get("action")
        if name == "load_game_ready":
            self.view, self.at, self.asked, self.kept = 1, 0, False, None      # the old map is no map of the new game
        elif name == "set_current_map":
            self.view = k["mapId"]
        elif name == "set_time_speed":
            self.tick()
        elif name == "site_state":
            return {"pawns": [self.ran[self.view]]}
        elif name == "static_call":
            return {"result": 1080}
        elif name == "map_info":
            return {"mapId": self.view}
        elif name == "map_rest":
            if act == "on":
                self.rest, self.asked, self.kept = True, True, self.view
            elif act == "off" and self.broken != "off keeps the rest":
                self.rest = False
            return {"on": self.rest and self.asked, "view": self.view, "resting": [3 - self.view], "restedMapTicks": 0, "lastFault": None}
        elif name == "review_label":
            m = k.get("mapId", self.view)
            if act == "clear":
                self.labels[m] = []
            elif act == "add":
                self.labels[m] = [{"text": o.split("|")[2]} for o in k["ops"].split("\n")]
            elif act == "go":
                want = int(k["station"] or 0)
                self.view, self.at = (next(x for x in self.STOPS if want in self.STOPS[x]) if want else 1), want
            elif act == "list":
                return {"labels": self.labels[m], "posts": {"tour": [{"map": 1}, {"map": 2}], "at": self.at, "drawn": self.drawn()}}
        return {}


def live_proof(broken):
    """prove_tour_maps.main() on the played tour -> (its exit code, what it printed)."""
    game = Tour(broken)
    fake = types.ModuleType("game")
    fake.GameSays, fake.use_game, fake.Game = Said, lambda name: None, lambda folder: game

    def run(args, **_):
        if args[0] == "python.exe":
            game.click(int(args[5]))
        return types.SimpleNamespace(returncode=0, stdout="1", stderr="")

    was = sys.modules.get("game"), LIVE.time, LIVE.subprocess, sys.argv
    sys.modules["game"], LIVE.time, LIVE.subprocess = fake, types.SimpleNamespace(sleep=lambda s: None), types.SimpleNamespace(run=run)
    sys.argv = ["prove_tour_maps", "--game", "played", "--save", "played"]
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            code = LIVE.main()
    finally:
        old, LIVE.time, LIVE.subprocess, sys.argv = was
        sys.modules.pop("game")
        if old:
            sys.modules["game"] = old
    return code, out.getvalue()


def t_the_live_proof_goes_red_on_a_broken_tour():
    code, said = live_proof(None)
    bad = [] if code == 0 else ["fails a sound tour (exit %s): %s" % (code, said)]
    for broken in ("the view is not read again", "a load keeps the old map", "Back from a board does nothing"):
        if live_proof(broken)[0] != 1:
            bad.append("passes although %s" % broken)
    # the control cannot fail the proof: a rest that "off" does not lift leaves it UNMEASURED
    code, said = live_proof("off keeps the rest")
    if code != 2:
        bad.append("reads exit %s, not UNMEASURED, although off keeps the rest" % code)
    return bad


def main():
    fails = []
    try:
        for t in (t_next_leads_from_the_last_station_of_a_mod_to_the_board_of_the_next, t_a_board_offers_the_next_mod, t_back_leads_the_same_way_back,
                  t_one_map_works_as_before, t_the_signs_of_every_map_come_back_with_the_save, t_signs_go_on_a_map_that_is_not_in_view, t_the_camera_shows_the_scene_that_the_plan_names, t_only_the_map_in_view_runs,
                  t_the_source_check_sees_a_broken_tick, t_the_live_proof_goes_red_on_a_broken_tour):
            bad = t()
            print("%-4s %s %s" % ("FAIL" if bad else "ok", t.__name__, "; ".join(bad)))
            fails += bad
    except (OSError, S.Unmeasured) as e:
        print("selftest_tour_maps: UNMEASURED: %s" % e)
        return 1
    print("selftest_tour_maps: %s" % ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
