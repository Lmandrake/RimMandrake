#!/usr/bin/env python3
"""Walking-order acceptance: actual Slack fixture plus pure and bridge-double cases."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import walk_stage as W


class WalkOrder(unittest.TestCase):
    def test_topics_form_a_line(self):
        import walk_order as O
        stations = [dict(name=n, topic=t, bars=[n], question=n + "?", rect=[9, 9, 12, 8])
                    for n, t in [("a", "Power"), ("b", "Work"), ("c", "Power")]]
        before = copy.deepcopy(stations)
        cfg = O.plan(dict(layout=dict(origin=[12, 20], size=[250, 250]), stations=stations))
        self.assertEqual(stations, before)
        self.assertEqual([s["name"] for s in cfg["stations"]], ["a", "c", "b"])
        self.assertEqual([s["number"] for s in cfg["stations"]], [1, 2, 3])
        a, c, b = [s["rect"] for s in cfg["stations"]]
        self.assertEqual(a[0], c[0])
        self.assertLess(a[1], c[1])
        self.assertLess(c[0] + c[2], b[0])

    def test_only_deciding_bays_remain(self):
        cfg = W.load_config("GimmeSomeSlack")
        stations = cfg["stations"]
        self.assertLess(len(stations), 51, "historical galleries still fill the walk")
        self.assertTrue(all(s.get("bars") or s.get("open") for s in stations))
        self.assertEqual([s.get("number") for s in stations], list(range(1, len(stations) + 1)))
        labels, _ = W.walk_labels([("GimmeSomeSlack", cfg)], read=lambda m: (None, None, None))
        self.assertEqual(len(labels), len(stations))
        for label, station in zip(labels, stations):
            self.assertIn(station["question"], label["sub"].replace(W.SIGN_BREAK, " "))
            for issue in station.get("open", []):
                self.assertIn(issue, label["open"])
        self.assertTrue({33, 49, 50, 51} <= {s["source_number"] for s in stations},
                        "the unmeasured wall-lamp question still needs its walk bay")
        self.assertEqual(len({s["topic"] for s in stations}), len(cfg["groups"]))

    def test_signpost_survives_save(self):
        import walk_order as O
        cfg = W.load_config("GimmeSomeSlack")
        post = O.signpost("GimmeSomeSlack", cfg)
        for group in cfg["groups"]:
            self.assertIn(group["topic"], post["sub"])
            self.assertIn("%d-%d" % (group["first"], group["last"]), post["sub"])
        job = W.stage_job(cfg, "rebuild", None, "GimmeSomeSlack")
        self.assertEqual(job["signposts"], [post])
        calls = []
        def call(tool, **kw):
            calls.append((tool, kw))
            if tool == "jawa/map_info":
                return dict(sizeX=250, sizeZ=250)
            if kw.get("action") == "list":
                return dict(labels=[dict(tag=W.LABEL_TAG)])
            return dict(success=True)
        res = {}
        W._place_labels([post], call, res, lambda *a, **k: self.fail(str(a)))
        self.assertIn(post["title"], next(k["ops"] for t, k in calls if k.get("action") == "add"))
        import selftest_walk_stage as legacy
        placed, sizes, side = [], [], []
        stations = [dict(name="one", rect=[1, 1, 10, 10])]
        labels, _ = W.walk_labels([("GimmeSomeSlack", dict(stations=stations))],
                                  read=lambda m: (None, None, None))
        job.update(action="load", save="S", labels=labels, stations=stations)
        game = legacy._fake_label_game(placed, sizes, side)
        saved_titles = []

        def save_labels(tool, **kw):
            if tool == "jawa/review_label" and kw.get("action") == "save_sidecar":
                saved_titles.extend(label["text"] for label in placed)
            return game(tool, **kw)

        with patch.object(W.time, "sleep"):
            result = legacy._run_stage(job, save_labels)
        self.assertNotEqual(result.get("ok"), False, result)
        self.assertEqual(side, ["S"])
        self.assertCountEqual(saved_titles, [labels[0]["title"], post["title"]])
        self.assertEqual(result["sidecar"], 2)

    def test_slack_stages_the_planned_cells(self):
        sys.path.insert(0, str(ROOT / "src/RimMandrake/GimmeSomeSlack/review"))
        import walk_save as S
        import stations_040 as F
        cfg = W.load_config("GimmeSomeSlack")
        S.configure(cfg)
        stations = {s["source_number"]: s for s in cfg["stations"]}
        for number, rect in [(49, F.F_RECT), (50, F.W_RECT), (51, F.J_RECT)]:
            self.assertEqual(list(rect), stations[number]["rect"])
        self.assertEqual(F.RETRACT_MASTS, [(F.JX + 2, F.JZ + 9), (F.JX + 18, F.JZ + 9)])
        class Bridge:
            def __init__(self):
                self.plots = []
                self.commands = []
                points = [(F.WX + 3, F.POND_Z), (F.WX + 10, F.POND_Z),
                          (F.WX + 3, F.SEA_Z), (F.WX + 10, F.SEA_Z)] + F.J_MASTS + F.RETRACT_MASTS
                self.anchors = [dict(x=x, z=z, id=i) for i, (x, z) in enumerate(points, 1)]
            def ap(self, command):
                self.commands.append(command)
                if command == "census":
                    return dict(anchors=self.anchors)
                return {}
            def call(self, tool, **kwargs):
                if tool == "jawa/list_things":
                    if kwargs.get("includePawns"):
                        self.plots.append(kwargs["rect"])
                    return dict(things=[], isCompleteList=True)
                return {}
            def ticks(self, n):
                pass
            def probe(self, cmd):
                return dict(success=True)
        bridge = Bridge()
        F.stage(bridge)
        self.assertEqual(bridge.plots, [F.rect_s(tuple(stations[n]["rect"])) for n in (49, 50, 51)])
        ids = [a["id"] for a in bridge.anchors if (a["x"], a["z"]) in F.RETRACT_MASTS]
        self.assertIn("link:%d,%d" % tuple(ids), bridge.commands)
        self.assertIn("cut:%d,%d" % tuple(ids), bridge.commands)
        blind = Bridge()
        blind.probe = lambda command: None
        F.rows.clear()
        F.stage(blind)
        self.assertEqual(F.rows[0][1], "COULD NOT LOOK")
        self.assertIn("why", F.rows[0][2], "a missing switch probe needs its plain cause")
        self.assertTrue(all(str(n) not in cfg["stations"][0]["name"] for n in ("01_", "03_")))
        # Every retained historical recipe moves by the same delta as its capture rectangle.
        import stations_030 as T
        import station_048_rejoin as R
        for n, point, old in [(39, (T.GX, T.GZ), (66, 46)), (43, T.M1, (60, 100)),
                              (47, (T.PX, T.PZ), (30, 94)), (48, R.A, (20, 46))]:
            station = stations[n]
            expected = tuple(old[i] + station["rect"][i] - station["source_rect"][i] for i in (0, 1))
            self.assertEqual(point, expected)
        S.configure(cfg)
        self.assertEqual(R.A, tuple((20, 46)[i] + stations[48]["rect"][i] - stations[48]["source_rect"][i]
                                   for i in (0, 1)))
        # The rebuild stages the selected historical recipe and each retained bay, with no old gallery build.
        from types import SimpleNamespace
        import wall_feed_station as WF
        built, visits = [], []
        review = SimpleNamespace(fresh_map=lambda: visits.append("fresh"), calm=lambda: None, notes=[],
                                 build=lambda recipes, style: built.extend(recipes))
        with patch.object(S.H, "Review", return_value=review), \
             patch.object(S.L, "wall_lamp_looks", side_effect=lambda *a, **kw: visits.append(33)), \
             patch.object(WF, "stage_bay", side_effect=lambda b, p: visits.append(("bay", list(p.rect))) or True), \
             patch.object(T, "stage_ship", side_effect=lambda b: visits.append(39)), \
             patch.object(T, "stage_pump", side_effect=lambda b: visits.append(47)), \
             patch.object(T, "stage_fallen", side_effect=lambda b: visits.append(43)), \
             patch.object(R, "stage", side_effect=lambda b: (visits.append(48) or {"A": 1}, {})), \
             patch.object(F, "stage", side_effect=lambda b: visits.extend([49, 50, 51])):
            S.build(bridge, cfg)
            # The no-conduit wall lamp bay (his walk of 2026-12-15) stages inside station 33's planned rect, right after it.
            self.assertEqual(visits, ["fresh", 33, ("bay", stations[33]["rect"]), 39, 47, 43, 48, 49, 50, 51])
            self.assertEqual(list(S.L.SITE), stations[33]["rect"])
            self.assertEqual([s["n"] for s in built], [3])
            self.assertEqual(list(S.H.rect_of(built[0])), stations[3]["rect"])
            with patch.object(WF, "stage_bay", return_value=False), self.assertRaisesRegex(
                RuntimeError, "no-conduit wall lamp bay did not stage"
            ):
                S.build(bridge, cfg)
            call = bridge.call

            def failed_reset(tool, **kwargs):
                if tool == "jawa/set_terrain_batch":
                    return dict(success=False, error="planted terrain failure")
                return call(tool, **kwargs)

            with patch.object(bridge, "call", side_effect=failed_reset), self.assertRaisesRegex(
                RuntimeError, "set_terrain_batch.*planted terrain failure"
            ):
                S.build(bridge, cfg)

    def test_legacy_configs_keep_their_coordinates(self):
        import walk_order as O
        cfg = dict(stations=[dict(name="subset", number=48, rect=[16, 41, 24, 11])])
        self.assertEqual(O.plan(cfg), cfg)
        tiny = dict(layout=dict(origin=[10, 10], size=[15, 15]), stations=[
            dict(name="one", topic="Power", bars=["power"], question="Powered?", rect=[0, 0, 20, 20])])
        with self.assertRaises(ValueError):
            O.plan(tiny)
        for key, value in (("origin", [12.5, 20]), ("size", [250.5, 250]), ("gap", 24.5)):
            malformed = copy.deepcopy(tiny)
            malformed["layout"].update(size=[250, 250])
            malformed["layout"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                O.plan(malformed)
        no_reason = copy.deepcopy(tiny)
        no_reason["layout"]["size"] = [250, 250]
        no_reason["stations"][0]["bars"] = []
        self.assertEqual(O.plan(no_reason)["stations"], [])

    def test_walk_clear_unroofs_first_and_chunks_destroy(self):
        sys.path.insert(0, str(ROOT / "src/RimMandrake/GimmeSomeSlack/review"))
        import walk_save as S
        import stations_030 as T
        import station_048_rejoin as R
        import stations_040 as F
        from types import SimpleNamespace
        import wall_feed_station as WF

        cfg = W.load_config("GimmeSomeSlack")
        events = []

        class RecordingBridge:
            def call(self, tool, **kwargs):
                events.append((tool, kwargs))
                if tool == "jawa/list_things":
                    return dict(things=[], isCompleteList=True)
                return dict(success=True)

            def ap(self, command):
                return dict(anchors=[])

            def ticks(self, n):
                pass

            def probe(self, cmd):
                return dict(success=True)

        review = SimpleNamespace(
            fresh_map=lambda: events.append(("fresh_map", {})),
            calm=lambda: events.append(("calm", {})),
            notes=[],
            build=lambda recipes, style: None,
        )
        bridge = RecordingBridge()
        with patch.object(S.H, "Review", return_value=review), \
             patch.object(S.L, "wall_lamp_looks", side_effect=lambda *a, **kw: None), \
             patch.object(WF, "stage_bay", return_value=True), \
             patch.object(T, "stage_ship", side_effect=lambda b: None), \
             patch.object(T, "stage_pump", side_effect=lambda b: None), \
             patch.object(T, "stage_fallen", side_effect=lambda b: None), \
             patch.object(R, "stage", side_effect=lambda b: ({"A": 1}, {})), \
             patch.object(F, "stage", side_effect=lambda b: None):
            S.build(bridge, cfg)

        roof_idx = next(
            (i for i, (t, k) in enumerate(events)
             if t == "jawa/set_roof_batch" and k.get("ops") == "None:0,0,250,250"),
            None,
        )
        first_destroy_idx = next(
            (i for i, (t, _) in enumerate(events) if t == "jawa/destroy_batch"),
            None,
        )
        unfog_idx = next(
            (i for i, (t, k) in enumerate(events)
             if t == "jawa/set_fog" and k.get("action") == "unfog"),
            None,
        )
        calm_idx = next((i for i, (t, _) in enumerate(events) if t == "calm"), None)
        self.assertIsNotNone(roof_idx, "expected whole-map roof clear")
        self.assertIsNotNone(first_destroy_idx, "expected map destroy_batch call")
        self.assertLess(roof_idx, first_destroy_idx,
                        "must unroof 0,0,250,250 before any destroy_batch so rock despawns trigger no roof-collapse BFS")
        self.assertIsNotNone(unfog_idx, "expected unfog call")
        self.assertIsNotNone(calm_idx, "expected calm call")
        self.assertLess(unfog_idx, calm_idx, "must unfog before calm so unfogged hostiles are cleared")

        clear_calls = [
            k for t, k in events[:calm_idx]
            if t == "jawa/destroy_batch" and k.get("categories") == "Plant,Item,Filth,Building"
        ]
        self.assertGreater(len(clear_calls), 1,
                           "map-wide Plant,Item,Filth,Building destroy_batch must split into multiple strips")
        covered = set()
        total_area = 0
        for kw in clear_calls:
            call_area = 0
            for part in kw["rects"].split(";"):
                x, z, w, h = (int(v) for v in part.split(","))
                self.assertGreaterEqual(x, 0)
                self.assertGreaterEqual(z, 0)
                self.assertGreater(w, 0)
                self.assertGreater(h, 0)
                self.assertLessEqual(x + w, 250)
                self.assertLessEqual(z + h, 250)
                call_area += w * h
                for cx in range(x, x + w):
                    for cz in range(z, z + h):
                        covered.add((cx, cz))
            self.assertLessEqual(call_area, 10000, f"strip call too large ({call_area} cells): {kw}")
            total_area += call_area
        self.assertEqual(len(covered), 250 * 250, "strip calls must cover every cell of the 250x250 map")
        self.assertEqual(total_area, 250 * 250, "strip calls must not overlap")

        # A refused strip must still fail loudly with RuntimeError.
        seen_strips = [0]

        def fail_second_strip(tool, **kwargs):
            if tool == "jawa/destroy_batch" and kwargs.get("categories") == "Plant,Item,Filth,Building":
                seen_strips[0] += 1
                if seen_strips[0] == 2:
                    return dict(success=False, message="planted strip timeout")
            return dict(success=True)

        with patch.object(S.H, "Review", return_value=review), \
             patch.object(bridge, "call", side_effect=fail_second_strip), \
             self.assertRaisesRegex(RuntimeError, "jawa/destroy_batch.*planted strip timeout"):
            S.build(bridge, cfg)


def t_topics_form_a_line():
    WalkOrder("test_topics_form_a_line").debug()


def t_only_deciding_bays_remain():
    WalkOrder("test_only_deciding_bays_remain").debug()


def t_signpost_survives_save():
    WalkOrder("test_signpost_survives_save").debug()


def t_slack_stages_the_planned_cells():
    WalkOrder("test_slack_stages_the_planned_cells").debug()


def t_legacy_configs_keep_their_coordinates():
    WalkOrder("test_legacy_configs_keep_their_coordinates").debug()


def t_walk_clear_unroofs_first_and_chunks_destroy():
    WalkOrder("test_walk_clear_unroofs_first_and_chunks_destroy").debug()


def main():
    t_topics_form_a_line()
    t_only_deciding_bays_remain()
    t_signpost_survives_save()
    t_slack_stages_the_planned_cells()
    t_legacy_configs_keep_their_coordinates()
    t_walk_clear_unroofs_first_and_chunks_destroy()
    print("PASS six walk-order promises")
    return 0


if __name__ == "__main__":
    sys.exit(main())
