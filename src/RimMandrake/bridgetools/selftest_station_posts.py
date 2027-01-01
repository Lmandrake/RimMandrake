#!/usr/bin/env python3
"""Selftest: the next-station posts of a walk map (JawaBenchStationPostsCore.cs and its game half JawaBenchStationPosts.cs).

Line RIMMANDRAKE_ADD_A_NEXT_STATION_CLICK_TO_EVERY_WALK. The user, 2026-12-31: "Is it possible to make a little item that I can
click next to every station (say S4) and it takes the camera automatically to the next station (S5)?"

Checks: (1) every unit of StationPostsSelfTest passes on the production core; (2) each planted fault (one rule broken in a copy of
the core) turns its named unit red; (3) the game half keeps the promises that only its source shows: the click is taken before the
game's own click handling and used up, the camera is the only thing that it moves, and no key of the game is taken.
No game, no bridge. Without dotnet.exe it FAILS as UNMEASURED. The live half: prove_station_posts.py.
Run: python3 src/RimMandrake/bridgetools/selftest_station_posts.py [--no-plants]"""
import concurrent.futures
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
CS = os.path.join(HERE, "JawaBench.BridgeTools")
CORE = "JawaBenchStationPostsCore.cs"
PROJ = os.path.join(HERE, "StationPostsSelfTest", "StationPostsSelfTest.csproj")
N_UNITS = 47
SIDE = 4          # planted faults that are built at the same time

# (planted fault: old -> new in the core, the unit that must go red)
PLANTS = [
    ("n[2] - n[0] + 1, n[3] - n[1] + 1)", "n[2] - n[0], n[3] - n[1])", "scene_that_the_plan_names_is_taken_as_it_stands"),
    ("if (n[2] < n[0] || n[3] < n[1]) return null;", "", "scene_that_the_plan_names_is_taken_as_it_stands"),
    (r"(?:>>\s*)?(?:S|STATION\s+)", r"(?:S|STATION\s+)", "title_every_form_of_the_walk_signs"),
    (r"(?=$|[\s:,.(\-])(.*)$", "(.*)$", "title_that_is_no_station"),
    ("NameMax ? rest : rest.Substring(0, NameMax - 3).TrimEnd() + \"...\"", "NameMax ? rest : rest", "title_name_is_cut_to_the_limit"),
    (".OrderBy(f => f.stop.Number).ThenBy(f => f.stop.Index)", "", "stops_board_first_then_by_number"),
    ("if (t.Contains(\"THIS WALK\")) return i;", "", "stops_board_is_the_sign_that_says_this_walk"),
    ("&& !t.StartsWith(\"REGION\")", "", "stops_old_board_is_the_first_walk_sign"),
    ("if (first < 0 && tag == WalkTag && !Parse", "if (first < 0 && !Parse", "stops_without_a_board"),
    ("if (stops.Count == 0 || stops[stops.Count - 1].Number != f.stop.Number) stops", "stops", "stops_one_number_once"),
    ("found.Any(f => f.tag == WalkTag) ? WalkTag", "false ? WalkTag", "stops_the_walks_own_tag_wins"),
    ("if (found.Count == 0) return stops;", "if (found.Count == 0) { stops.Add(new Stop()); return stops; }", "stops_none_on_a_map_with_other_signs"),
    ("count < 2 ? -1 : (i + 1) % count", "i + 1 < count ? i + 1 : -1", "next_goes_round_to_the_board"),
    ("count < 2 || i <= 0 ? -1 : i - 1", "(i + count - 1) % count", "back_ends_at_the_board"),
    ("to.IsBoard || string.IsNullOrEmpty(to.Name)", "to.IsBoard", "words_on_the_posts"),
    ("if (d < bd) { bd = d; best = i; }", "best = i;", "at_the_nearest_sign"),
    ("&& near == nearestAtJump ? jumped : near", "&& near == jumped ? jumped : near", "at_the_station_jumped_to"),
    ("&& near == nearestAtJump ? jumped : near", "? jumped : near", "at_another_station_after_he_moved_there"),
    ("if (near != nearestAtJump) nearestAtJump = -1;", "", "at_the_jump_is_forgotten_once_he_left"),
    ("if (!pairs[i].Any(taken)) return i;", "if (!taken(pairs[i][0])) return i;", "keys_first_free_pair"),
    ("if (!r.Grown(SceneGap).Overlaps(left[i])) continue;", "", "scene_grows_through_near_things_only"),
    ("var r = new Box(signX - MinHalfW, signZ - MinHalfH, 2f * MinHalfW, 2f * MinHalfH);", "var r = new Box(signX - 2f, signZ - 2f, 4f, 4f);", "scene_starts_at_the_edge_of_the_drawn_sign"),
    ("if (notBoard && stops[i].IsBoard) continue;", "", "scene_things_never_belong_to_the_board"),
    ("if (most == stop || mine * 3 >= all) mineOf.AddRange(chain.Select", "mineOf.AddRange(chain.Where(i => near[i] == stop).Select", "scene_keeps_things_that_touch_together"),
    ("mine * 3 >= all", "false", "scene_shared_by_two_stations_shows_at_both"),
    ("SceneMaxW = 84f", "SceneMaxW = 70f", "scene_as_wide_as_the_seven_fountains_is_whole"),
    ("if (box.w > SceneMaxW || box.h > SceneMaxH)", "if (false)", "scene_of_a_cable_over_the_map_stays_with_the_nearest"),
    ("while (x1 < w && patch[x1, z] == id) x1++;", "x1++;", "patch_of_made_ground_counts_by_rows"),
    ("size[id] > maxCells", "false", "patch_as_big_as_a_lake_is_landscape"),
    ("var r = new Box(signX - MinHalfW, signZ - MinHalfH, 2f * MinHalfW, 2f * MinHalfH);", "var r = new Box(signX - 2f, signZ - 2f, 4f, 4f);", "scene_of_bare_ground_has_a_least_size"),
    ("if (u.w > SceneMaxW || u.h > SceneMaxH) continue;", "", "scene_is_never_a_whole_colony"),
    ("Z = (cz + (top - bottom) / 2f) / px", "Z = (cz - (top - bottom) / 2f) / px + 1f", "fit_shows_sign_and_scene"),
    ("while (px > lo && (u.w > w || u.h > h))", "while (px > lo)", "fit_is_as_close_as_it_can"),
    ("float lo = Math.Max(FarPx, minPx)", "float lo = FarPx", "fit_keeps_to_the_games_zoom_range"),
    ("            if (!whole)\n", "            if (false)\n", "fit_too_big_a_scene_keeps_the_sign"),
    ("sign.yMax + d : sign.y - d - h", "sign.yMax + d : sign.y - d", "place_beside_never_on_the_sign"),
    ("float extra = 0.2f * step + 0.01f * side;", "float extra = 0.2f * (Steps - step) + 0.01f * side;", "place_open_ground_is_right_below"),
    ("float c = cost(b);", "float c = 0f;", "place_goes_round_a_creature"),
    ("float c = cost(b);", "float c = cost(b) >= Never ? Never : 0f;", "place_prefers_ground_to_a_building"),
    ("public bool Clear => Cost < Never;", "public bool Clear => true;", "place_none_is_said"),
    (".OrderBy(m => m.Stops.First(s => !s.IsBoard).Number)", ".OrderBy(m => m.MapId == 1 ? 0 : 1)", "tour_maps_go_by_their_lowest_station"),
    ("if (tour.Count < 2 || i + 1 < here.Stops.Count)", "if (true)", "tour_last_station_leads_to_the_next_mods_board"),
    ("if (at == 0) return null;", "return null;", "tour_back_from_a_board_is_the_mod_before"),
    ("i != 0 || at + 1 >= tour.Count ? null", "at + 1 >= tour.Count ? null", "tour_a_board_passes_its_mod"),
    ("if (tour.Count < 2 || i + 1", "if (i + 1", "one_walk_goes_as_it_always_did"),
    ("if (m.Value.Count == 0) continue;\n                lines.Add(MapHead + m.Key.ToString(System.Globalization.CultureInfo.InvariantCulture));",
     "if (lines.Count == 0) lines.Add(MapHead + m.Key);", "sign_file_of_several_maps_comes_back"),
    ("if (maps.Count == 0) maps.Add(new KeyValuePair<int?, List<string>>(null", "if (maps.Count == 0) maps.Add(new KeyValuePair<int?, List<string>>(0", "sign_file_of_old_still_reads"),
    ("if (hadSide < 0) return best;", "return best;", "place_stays_while_it_is_clear"),
]

# the game half, comments taken out: (what it promises, a pattern that must stand there or must not, True = must)
POSTS = "JawaBenchStationPosts.cs"
LABELS = "JawaBenchReviewLabels.cs"
WIRING = [
    (LABELS, "the click is taken before the game reads it", r"h\.Patch\(clicks, prefix: new HarmonyMethod\(typeof\(JawaBenchReviewLabelDrawer\)\.GetMethod\(\"ClickPrefix\"", True),
    (LABELS, "the clicks are read where the windows have had theirs", r"AccessTools\.Method\(t, \"HandleMapClicks\"\)", True),
    (POSTS, "every mouse button on a post is used up, and only the left one goes", r"e\.Use\(\);\s*if \(e\.button == 0\) Go\(", True),
    (POSTS, "a post under a window does not answer", r"GetWindowAt\(", True),
    (POSTS, "a key with a window that takes all input does nothing", r"AnyWindowAbsorbingAllInput", True),
    (POSTS, "the keys are asked against the game's own bindings", r"KeyPrefs\.KeyPrefsData\.keyPrefs", True),
    (POSTS, "a stop on another map puts that map in view", r"Current\.Game\.CurrentMap = other;\s*Refresh\(other\);", True),
    (LABELS, "a save keeps the signs of every map", r"JawaBenchStationPostsCore\.SignFile\(", True),
    (POSTS, "nothing is selected, ordered, paused or spawned", r"\.Select\(\s*(?:pawn|thing|t)\b|ClearSelection|TickManager|GenSpawn|\.Destroy\(|TryTakeOrderedJob|StartJob|Scribe", False),
]


class Unmeasured(Exception):
    pass


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def units(core_text, core=CORE, proj=PROJ, count=N_UNITS, slot=""):
    """Build the harness with this core text and run it -> {unit: "ok" | "FAIL why"}. core, proj, count: another harness of this form
    (selftest_station_buttons.py). slot: a build folder of its own, for builds that run side by side."""
    import winbuild
    name = os.path.basename(proj)[:-len(".csproj")]
    d = tempfile.mkdtemp(prefix=name + "_", dir=winbuild.BUILD_ROOT)
    log = os.path.join(winbuild.BUILD_ROOT, name + slot + ".log")
    try:
        with open(os.path.join(d, core), "w", encoding="utf-8") as f:
            f.write(core_text)
        with open(log, "w") as lf:
            sys.stdout.flush()
            saved = os.dup(1)
            os.dup2(lf.fileno(), 1)
            try:
                rc, rec = winbuild.stage_build(proj, stage_name=name + slot, extra=("-p:CoreDir=" + winbuild.win(d) + "\\",))
            finally:
                sys.stdout.flush()
                os.dup2(saved, 1)
                os.close(saved)
        if rc:
            raise Unmeasured("the harness build failed (rc %s), log %s" % (rc, log))
        dll = winbuild.staged_win(rec, os.path.dirname(proj)) + "\\bin\\Release\\net8.0\\%s.dll" % name
        # hang guard: a planted core may loop; a real run of a sibling harness takes under a second (measured 2026-11-27)
        pr = winbuild.run_interop_captured([winbuild.dotnet_exe(), dll], capture_output=True, text=True,
                                           cwd="/mnt/d/Luke/dev" if os.path.isdir("/mnt/d/Luke/dev") else None, timeout=180)
    except (OSError, SystemExit) as e:
        raise Unmeasured("the harness could not be built or run: %s" % e)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    out = {}
    for ln in pr.stdout.splitlines():
        if ln.startswith("U ") and not ln.startswith("U-count"):
            unit, _, rest = ln[2:].strip().partition(" ")
            out[unit] = rest
    if "U-count %d" % count not in pr.stdout or len(out) != count:
        raise Unmeasured("the harness printed %d units, want %d: %s %s" % (len(out), count, pr.stdout[-300:], pr.stderr[-300:]))
    return out


def _plants(slot, core_text, rows, core, proj, count):
    fails = []
    for old, new, unit in rows:
        if old not in core_text:
            fails.append("plant for %s no longer matches the core (%r)" % (unit, old[:40]))
            continue
        try:
            got = units(core_text.replace(old, new, 1), core, proj, count, slot)
        except Unmeasured as e:
            fails.append("plant for %s: UNMEASURED: %s" % (unit, e))
            continue
        if got.get(unit, "").startswith("ok"):
            fails.append("plant for %s stayed green" % unit)
    return fails


def plant_faults(core_text, rows, core=CORE, proj=PROJ, count=N_UNITS):
    """-> the planted faults that turned no unit red. SIDE processes, each with a build folder of its own (one build takes about 9 s)."""
    with concurrent.futures.ProcessPoolExecutor(SIDE) as pool:
        jobs = [pool.submit(_plants, "_%d" % i, core_text, rows[i::SIDE], core, proj, count) for i in range(SIDE)]
        return [f for j in jobs for f in j.result()]


def nocomment(s):
    return re.sub(r"//[^\n]*", "", s)


def wiring(rows=WIRING):
    bad = []
    for fname, says, pat, must in rows:
        try:
            body = nocomment(read(os.path.join(CS, fname)))
        except OSError as e:
            bad.append("could not read %s: %s" % (fname, e))
            continue
        if bool(re.search(pat, body)) != must:
            bad.append("%s: %s: /%s/ %s" % (fname, says, pat, "is not there" if must else "is there"))
    return bad


def main(argv):
    fails, plants = [], "--no-plants" not in argv
    try:
        core = read(os.path.join(CS, CORE))
        clean = units(core)
    except (OSError, Unmeasured) as e:
        print("selftest_station_posts: UNMEASURED: %s" % e)
        return 1
    for name, res in sorted(clean.items()):
        if res != "ok":
            fails.append("unit %s on the production core: %s" % (name, res))
    fails += wiring()
    if plants:
        fails += plant_faults(core, PLANTS)
    for f in fails:
        print("  FAIL " + f)
    print("selftest_station_posts: %s (%d units, %d plants, %d source checks)" % (
        "FAIL" if fails else "PASS", len(clean), len(PLANTS) if plants else 0, len(WIRING)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
