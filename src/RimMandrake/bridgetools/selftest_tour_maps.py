#!/usr/bin/env python3
"""Selftest: the promises of a tour (design/specs/2026-12-31-walk-tour/boundary.md), each by its name.

The way from mod to mod and the sign file run as units of StationPostsSelfTest on the production core (the planted faults of those units:
selftest_station_posts.py). The two promises that only a game can keep are read here from the source, and live by prove_tour_maps.py.
No game. Without dotnet.exe it FAILS as UNMEASURED. Run: python3 src/RimMandrake/bridgetools/selftest_tour_maps.py"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selftest_station_posts as S  # noqa: E402

GOT = {}


def unit(name):
    if not GOT:
        GOT.update(S.units(S.read(os.path.join(S.CS, S.CORE))))
    return [] if GOT.get(name) == "ok" else ["%s: %s" % (name, GOT.get(name, "no such unit"))]


def source(name, *wanted):
    body = S.nocomment(S.read(os.path.join(S.CS, name)))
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
                  ("add does not use that map", r"AddOp\(map, line, tag\)"), ("clear does not use that map", r"L\.RemoveAll\([^;]*l\.MapId == map\.uniqueID"))


def t_only_the_map_in_view_runs():
    return source("JawaBenchMapRest.cs",
                  ("the rest does not end with the loaded game", r"g == Current\.Game"), ("a thing of another map runs", r"return at == null \|\| at == _view;"),
                  ("a map at rest runs", r"_view == null \|\| __instance == _view\) return true;"), ("it is patched before anybody asks", r"if \(on && !Patched\)"),
                  ("a fault does not end the rest", r"Fault\(string where, Exception e\)\s*\{\s*_on = false;"))


def main():
    fails = []
    try:
        for t in (t_next_leads_from_the_last_station_of_a_mod_to_the_board_of_the_next, t_a_board_offers_the_next_mod, t_back_leads_the_same_way_back,
                  t_one_map_works_as_before, t_the_signs_of_every_map_come_back_with_the_save, t_signs_go_on_a_map_that_is_not_in_view, t_only_the_map_in_view_runs):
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
