#!/usr/bin/env python3
"""selftest_range_fast_diagnosis.py - the three fast-diagnosis rules in the range rehearsal
(design/specs/2026-12-15-scene-telemetry/boundary.md §Range rehearsal). A fake game; no live state is written.
    python3 src/RimMandrake/Utils/selftest_range_fast_diagnosis.py
"""
import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["RM_SCENE_TELEMETRY_DIR"] = tempfile.mkdtemp(prefix="range_fd_tel_")
import scene_range as R  # noqa: E402
import selftest_scene_range as S  # noqa: E402  the fake game of the range's own selftest


class StageFaultGame(S.Game):
    """'burn' fails to stage; a downed pawn stands on the map at the fault; read() keeps what stderr held when it ran."""
    def __init__(self, err):
        super().__init__()
        self.err, self.seen_at_read = err, None

    def stage(self, scene, bay):
        if scene["name"] == "burn":
            self.state["downed"] = ["Pawn_7"]
            raise RuntimeError("HARNESS: the burn pit was not placed: cell 12,9 blocked by Wall_3")
        return super().stage(scene, bay)

    def read(self, scene, staged):
        self.seen_at_read = self.seen_at_read or self.err.getvalue()
        return super().read(scene, staged)


def rehearse(game, err):
    with contextlib.redirect_stderr(err):
        return R.rehearse(game, S.spec(), "fp1")


def t_each_range_fault_prints_as_it_happens():
    err = io.StringIO()
    game = StageFaultGame(err)
    rec = rehearse(game, err)
    assert rec["fault_list"] and rec["fault_list"][0]["scene"] == "burn", rec["fault_list"]
    # the fault line was on stderr before the first read began: printed at the fault, not with the record
    assert "FAULT #1 HARNESS stage burn" in (game.seen_at_read or ""), game.seen_at_read
    assert "burn pit was not placed" in game.seen_at_read


def t_each_phase_prints_a_step_line():
    err = io.StringIO()
    rehearse(S.Game(), err)
    text = err.getvalue()
    for want in ("STAGE quiet begins", "STAGE quiet done", "READ quiet begins", "READ quiet done", "STAGE burn done",
                 "SAVE", "NULL"):
        assert want in text, (want, text)


def t_a_refusal_carries_its_cause_reading():
    err = io.StringIO()
    rec = rehearse(StageFaultGame(err), err)
    row = rec["fault_list"][0]
    reading = row.get("reading") or {}
    assert reading.get("census", {}).get("downed") == ["Pawn_7"], reading
    assert "downed: ['Pawn_7']" in "; ".join(reading.get("interferers") or []), reading
    assert "burn pit was not placed" in reading.get("failure_text", ""), reading
    assert "selftest_range_fast_diagnosis.py" in reading.get("failure_text", ""), reading   # the frame that raised

    class BlindAtCause(StageFaultGame):
        blind = False

        def stage(self, scene, bay):
            self.blind = scene["name"] == "burn"
            return super().stage(scene, bay)

        def snapshot(self):
            if self.blind:                  # the first census after the stage fault is the cause reading's, once
                self.blind = False
                raise OSError("bridge read timed out")
            return super().snapshot()
    err = io.StringIO()
    rec = rehearse(BlindAtCause(err), err)
    reading = rec["fault_list"][0]["reading"]
    assert reading["census"] == {"state": "UNREAD", "why": "OSError: bridge read timed out"}, reading


def t_a_read_fault_carries_its_cause_reading():
    class ReadFault(S.Game):
        def read(self, scene, staged):
            if scene["name"] == "quiet":
                self.state["hostiles"] = ["Megaspider_1"]
                raise ValueError("bar a: the sparks counter read None")
            return super().read(scene, staged)
    err = io.StringIO()
    rec = rehearse(ReadFault(), err)
    row = next(r for r in rec["fault_list"] if r["phase"] == "read")
    assert "hostile: ['Megaspider_1']" in "; ".join(row["reading"]["interferers"]), row["reading"]
    assert "FAULT #%d HARNESS read quiet" % row["id"] in err.getvalue()


def _main_with(last, probes, argv):
    import range_live as L
    folder = Path(tempfile.mkdtemp(prefix="range_fd_main_"))
    rec_path = folder / "rehearsal.json"
    rec_path.write_text(json.dumps(last))
    with open(folder / "probes.jsonl", "w") as f:
        for p in probes:
            f.write(json.dumps(p) + "\n")
    saved = (L.config, L.input_hash, L.record_path, L.ROOT)
    L.config = lambda root, mod: S.spec()
    L.input_hash = lambda root, mod, spec, **k: "fp1"
    L.record_path = lambda mod: rec_path
    L.ROOT = folder          # a record that main lands as the repo summary goes to the temp folder, never the repo
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = L.main(argv)
            except Exception as exc:  # noqa: BLE001 - past the probe rule main goes on to the live gate and the game
                rc = "past the probe rule: %s" % type(exc).__name__
    finally:
        L.config, L.input_hash, L.record_path, L.ROOT = saved
    return rc, out.getvalue(), err.getvalue(), json.loads(rec_path.read_text())


def t_a_full_pass_after_faults_needs_a_probe():
    import range_live as L
    last = {"state": "INCOMPLETE", "at": 1000.0, "fault_list": [
        {"id": 1, "phase": "stage", "scene": "burn", "class": "HARNESS", "why": "pit not placed"},
        {"id": 2, "phase": "restore", "scene": None, "class": "SITE", "why": "null dirty"}]}
    rc, out, _err, kept = _main_with(last, [], ["rehearse", "Example", "--game", "ArchBig"])
    assert rc == 3 and "PROBE FIRST" in out and "--scene burn" in out, (rc, out)
    assert kept == last, "the refusal must not overwrite the record whose faults it names"
    # a probe of the scene after the record, that read the scene clean, lets the full pass go on
    probe = {"scene": "burn", "at": 1500.0, "state": "PARTIAL", "faults": []}
    assert L.unprobed(last, [probe]) == [], L.unprobed(last, [probe])
    # a probe before the record, or one that still faults, does not
    assert L.unprobed(last, [dict(probe, at=900.0)]), "an older probe counted"
    still = L.unprobed(last, [dict(probe, state="INCOMPLETE", faults=["burn: stage HARNESS fault: pit not placed"])])
    assert still and "still faults" in still[0], still
    # the why of an override passes and is printed with the pass
    rc, out, err, kept = _main_with(last, [], ["rehearse", "Example", "--game", "ArchBig", "--unprobed-ok", "the fault was the game's"])
    assert rc != 3 and "PROBE FIRST" not in out, (rc, out)
    assert "unprobed faults passed by --unprobed-ok" in err and "the fault was the game's" in err, err
    # a single-scene probe is never refused by the rule
    rc, out, _err, kept = _main_with(last, [], ["rehearse", "Example", "--game", "ArchBig", "--scene", "burn"])
    assert rc != 3, (rc, out)


def t_a_probe_is_logged():
    import range_live as L
    folder = Path(tempfile.mkdtemp(prefix="range_fd_probe_"))
    L.log_probe(folder / "rehearsal.json", "burn", {"state": "PARTIAL", "faults": [], "at": 77.0, "game": "ArchBig"})
    rows = L.read_probes(folder / "rehearsal.json")
    assert rows == [{"scene": "burn", "at": 77.0, "state": "PARTIAL", "faults": [], "game": "ArchBig"}], rows


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = argv[argv.index("--only") + 1] if "--only" in argv else None    # one test, for the page's tests file
    tests = (t_each_range_fault_prints_as_it_happens,
             t_each_phase_prints_a_step_line,
             t_a_refusal_carries_its_cause_reading,
             t_a_read_fault_carries_its_cause_reading,
             t_a_full_pass_after_faults_needs_a_probe,
             t_a_probe_is_logged)
    bad = 0
    for fn in tests:
        if only and fn.__name__ != only:
            continue
        try:
            fn()
            print("ok   " + fn.__name__)
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("%d failed" % bad if bad else "all passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
