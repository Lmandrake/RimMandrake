#!/usr/bin/env python3
"""Offline game watcher acceptance. Every process, bridge, stop and clock is faked."""
import contextlib
from dataclasses import replace
import io
import json
import os
import re
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import call, patch

import game_instance as GI
import selftest_scene_library as scenes

try:
    import game_watcher as W
except ModuleNotFoundError as e:
    if e.name != "game_watcher":
        raise
    W = None

NOW = 1795470000.0
START = NOW - 3600
PID = 73
PROC = {"pid": PID, "start": START}
HB = dict(pid=PID, session="abc", procStartUtc="2026-11-23T20:40:00.000Z", hbSeq=42,
          watchdogMono=3600, mainBeatMono=3599, silentS=1, phase="frame-rest", ticksGame=58,
          scene="map", sceneSinceMono=3300, paused=False, lastTickMono=3599,
          frames=2000, frameFaultStreak=0)
# WriteHeartbeat and HealthFields as of 267b0888a4, before the watcher fields.
DEPLOYED_SESSION = "0123456789abcdef0123456789abcdef"
DEPLOYED_HB = dict(pid=PID, session=DEPLOYED_SESSION, procStartUtc="2026-11-23T20:40:00.000Z", hbSeq=42,
                   utc="2026-11-23T21:40:00.000Z", mono=3600, watchdogUtc="2026-11-23T21:40:00.000Z",
                   watchdogMono=3600, mainBeatUtc="2026-11-23T21:39:59.000Z", mainBeatMono=3599,
                   silentS=1, phase="frame-rest", ticksGame=58,
                   segment="tps_20261123T204100Z_%s_%d_000.jsonl" % (DEPLOYED_SESSION, PID),
                   hbErrors=0, hbLastError=None, wq=0, wfly=0, wdrop=0, wdropCrit=0, werr=0, wtorn=0)


def write(d, hb, age=0):
    p = Path(d) / ("hb_%s.json" % hb["session"])
    p.write_text(json.dumps(hb), encoding="utf-8")
    os.utime(p, (NOW - age, NOW - age))
    return p


def read(d, state, why):
    assert W is not None, why + ": game_watcher is missing"
    r = W.read("a", d, now=NOW)
    assert r.state == state, "%s: expected %s, got %s (%s)" % (why, state, r.state, r.detail)
    return r


def writing_site(path):
    return (Path(__file__).resolve().parent.parent / "bridgetools" / "JawaBench.BridgeTools" / path).read_text()


def _method_body(src, name):
    clean = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    clean = re.sub(r"//[^\n]*", "", clean)
    m = re.search(r"static\s+void\s+" + re.escape(name) + r"\s*\([^)]*\)\s*\{", clean)
    assert m, "method %s not found" % name
    depth, i = 0, m.end() - 1
    for j in range(i, len(clean)):
        if clean[j] == "{":
            depth += 1
        elif clean[j] == "}":
            depth -= 1
            if depth == 0:
                return clean[i:j + 1]
    raise AssertionError("unbalanced braces in %s" % name)


def _runs_on_runtime_error(body, call):
    """True when `call` runs even if RuntimeError != null (before the gate or inside its branch before return)."""
    m = re.search(r"if\s*\([^)]*RuntimeError\s*!=\s*null", body)
    if not m:
        return call in body
    if call in body[:m.start()]:
        return True
    p = body.find(")", m.end())
    assert p >= 0, "unclosed RuntimeError condition"
    after = body[p + 1:].lstrip()
    if not after.startswith("{"):
        return False
    depth = 0
    for j, ch in enumerate(after):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                blk = after[:j + 1]
                ci, ri = blk.find(call), blk.find("return")
                return ci >= 0 and (ri < 0 or ci < ri)
    return False


def t_ticking(d):
    write(d, HB)
    read(d, "ticking", "recent tick progress")
    write(d, dict(HB, watchdogMono=3600.0, lastTickMono=3600.004))
    read(d, "ticking", "a tick recorded between Loop reading Now and WriteHeartbeat reading _lastTickChange")
    write(d, dict(HB, watchdogMono=3600.0, lastTickMono=3660.0))
    read(d, "could_not_look", "a corrupt far-future lastTickMono must not read ticking")
    write(d, dict(HB, lastTickMono=0))
    read(d, "could_not_look", "an unpaused map with no recent tick progress")
    assert 'lastTickMono' in writing_site("JawaBenchTpsWatchdog.cs"), "the disk writer does not publish tick progress"
    fin = _method_body(writing_site("JawaBenchTpsSampler.cs"), "TmuFinalizer")
    exit_pos = fin.find("GTmu.Exit(__state)")
    assert exit_pos >= 0 and "WD.NoteTicks(" in fin[:exit_pos], (
        "TmuFinalizer skips WD.NoteTicks after RuntimeError (TmuPrefix rejects __state, so GTmu.Exit returns before NoteTicks)")


def t_paused(d):
    hb = dict(HB, paused=True, ticksGame=0, lastTickMono=None)
    write(d, hb)
    read(d, "paused", "a healthy pause at tick zero")
    write(d, dict(hb, frames=0))
    read(d, "could_not_look", "a paused heartbeat with zero completed frames has no live frames")
    write(d, dict(hb, mainBeatMono=3570, silentS=30))
    read(d, "could_not_look", "a paused heartbeat silent past freshness has no live frames")
    write(d, hb, age=90)
    read(d, "could_not_look", "a stale paused heartbeat must never be paused")
    tmu = _method_body(writing_site("JawaBenchTpsSampler.cs"), "TmuPrefix")
    assert _runs_on_runtime_error(tmu, "WD.SetFrameState("), (
        "TmuPrefix skips WD.SetFrameState after RuntimeError, freezing a stale paused=true flag on a live heartbeat")


def t_ordinary_stop_matches_parent():
    """CLI bytes captured on 267b0888a4, with a fixed terminal width."""
    def cli(*args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = GI.main(["stop", *args])
            except SystemExit as e:
                rc = e.code
        # which other verbs the tool has is not this promise: `sizes` joined on 2026-12-22 and turned this check red
        return rc, out.getvalue().encode(), re.sub(rb"\{[a-z,]+\}", b"{VERBS}", err.getvalue().encode())

    usage = (b"usage: game_instance.py stop [-h] [--force] [--instance INSTANCE]\n"
             b"                             [--for PURPOSE] [--despite-hold DESPITE]\n"
             b"                             [--wait-s WAIT_S]\n"
             b"                             [pid]\n")
    help_text = usage + (
        b"\npositional arguments:\n  pid\n\noptions:\n"
        b"  -h, --help            show this help message and exit\n"
        b"  --force\n  --instance INSTANCE\n"
        b"  --for PURPOSE         what the stop is for (the bridge check records it)\n"
        b"  --despite-hold DESPITE\n                        act on a held game on purpose: why\n"
        b"  --wait-s WAIT_S       wait up to this long for the process to be gone (0: do\n"
        b"                        not wait)\n")
    # argparse wraps the trailing "..." onto its own line in some Python builds and not in others (macOS 3.12+ wraps;
    # Archmagi's 3.12 does not): either layout is the same refusal, so both are accepted.
    unknown = tuple(b"usage: game_instance.py [-h]\n"
                    b"                        {VERBS}" + ellipsis +
                    b"\ngame_instance.py: error: unrecognized arguments: --b\n"
                    for ellipsis in (b" ...", b"\n                        ..."))
    with patch.dict(os.environ, COLUMNS="80", NO_COLOR="1", RM_GAME_INSTANCE="a"), \
         patch.object(W, "confirm", return_value=(W.Reading("paused", "fake reading"), False)) as confirm, \
         patch.object(GI, "hold_refusal", return_value=None) as hold, \
         patch.object(GI, "bridge_refusal", return_value=None) as bridge, \
         patch.object(GI, "_exe", return_value="taskkill.exe"), \
         patch.object(GI, "_run", return_value=SimpleNamespace(returncode=7, stdout="first\n", stderr="second\n")) as kill:
        help_observed, alias_observed = cli("--help"), cli("--b")
        assert help_observed == (0, help_text, b"") and alias_observed in ((2, b"", u) for u in unknown), (
            "ordinary stop help or --b differs from parent (help exit %d, --b exit %d)" %
            (help_observed[0], alias_observed[0]))
        for arg, label in ((["xyz"], b"'xyz'"), (["--", "--broken"], b"'--broken'")):
            err = usage + b"game_instance.py stop: error: argument pid: invalid int value: " + label + b"\n"
            assert cli(*arg) == (2, b"", err), "ordinary stop parse error differs from parent: %r" % arg
        assert cli() == (7, b"first\nsecond\n", b""), "ordinary stop result differs from parent"
        kill.assert_called_once_with(["taskkill.exe", "/PID", str(PID)])
        kill.reset_mock()
        assert cli(str(PID), "--force", "--for", "a reason", "--despite-hold", "permission") == (7, b"first\nsecond\n", b"")
        hold.assert_called_with("a", "permission")
        bridge.assert_called_with("a", "a reason", seat=None, despite="permission")
        kill.assert_called_once_with(["taskkill.exe", "/F", "/PID", str(PID)])
        kill.reset_mock()
        hold.return_value = "held"
        assert cli() == (3, b"", b"REFUSED: held\n")
        hold.return_value, bridge.return_value = None, "busy"
        assert cli() == (3, b"", b"REFUSED: busy\n")
        with patch.object(GI, "procs", return_value=[]):
            assert cli("--instance", "b", str(PID)) == (3, b"", b"REFUSED: pid 73 is not ArchSmall's (ArchSmall: not running)\n")
            assert cli("--instance", "b") == (0, b"ArchSmall is not running\n", b"")
        with patch.object(GI, "procs", side_effect=GI.Blind("probe failed")):
            assert cli() == (2, b"", b"BLIND: probe failed\n")
        kill.assert_not_called()
        confirm.assert_not_called()


def t_frames_stopped(d):
    for phase in ("save", "longEvent"):
        write(d, dict(HB, paused=True, phase=phase, mainBeatMono=3500, silentS=100))
        read(d, "could_not_look", "a %s stall needs other evidence, not frames_stopped" % phase)
    hb = dict(HB, paused=True, mainBeatMono=3500, silentS=100)
    write(d, hb)
    first = read(d, "frames_stopped", "a fresh writer sees stopped frames despite the last pause flag")
    write(d, dict(hb, hbSeq=43, watchdogMono=3610, silentS=110))
    second = read(d, "frames_stopped", "the same main-thread stall still holds")
    other_session = replace(second, heartbeat=dict(second.heartbeat, session="def"))
    write(d, dict(hb, watchdogMono=3610, silentS=110))
    same_sequence = read(d, "frames_stopped", "a newer watchdog timestamp with the same heartbeat sequence")
    write(d, dict(hb, hbSeq=43, watchdogMono=3601, silentS=101))
    warmup_pair = read(d, "frames_stopped", "an advancing sequence within the 5 s cadence window")
    write(d, dict(hb, hbSeq=43, watchdogMono=3610, mainBeatMono=3510, silentS=100))
    other_stall = read(d, "frames_stopped", "a later stall after a main-thread beat")
    too_early = 1
    recovered = SimpleNamespace(state="paused", detail="frames recovered")
    for name, latest, elapsed, proc, code in (
        ("ArchBig", first, 10, PROC, 3),
        ("ArchBig", same_sequence, 10, PROC, 3),
        ("ArchBig", other_session, 10, PROC, 3),
        ("ArchBig", warmup_pair, 10, PROC, 3),
        ("ArchBig", other_stall, 10, PROC, 3),
        ("ArchBig", second, too_early, PROC, 3),
        ("ArchBig", recovered, 10, PROC, 3),
        ("ArchBig", second, 10, dict(PROC, start=START + 60), 3),
        ("ArchBig", second, 10, PROC, 0),
        ("ArchSmall", second, 10, PROC, 1),
    ):
        output = io.StringIO()
        answer = SimpleNamespace(returncode=2 if code == 1 else code, stdout="fake taskkill result", stderr="")
        with patch.object(W, "read", side_effect=[first, latest]) as sample, \
             patch.object(W.time, "sleep"), patch.object(W.time, "monotonic", side_effect=[0, elapsed]), \
             patch.object(GI, "procs", return_value=[proc]), patch.object(GI, "_exe", return_value="taskkill.exe"), \
             patch.object(GI, "_run", return_value=answer) as kill, \
             patch.object(GI, "hold_refusal", side_effect=AssertionError("confirmed emergency must reach any game")), \
             patch.object(GI, "bridge_refusal", side_effect=AssertionError("watcher contacted the bridge")), \
             contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            rc = GI.main(["stop", "--broken", "--instance", name])
        assert rc == code and sample.call_count == 2, output.getvalue()
        if code == 3:
            kill.assert_not_called()
        else:
            kill.assert_called_once_with(["taskkill.exe", "/F", "/PID", str(PID)])
            report = output.getvalue()
            assert name in report and "frames_stopped" in report and "hb_abc.json" in report, report
            assert ("FAILED" if code else "STOPPED") in report, report
    output = io.StringIO()
    with patch.object(W, "confirm", return_value=(second, True)), patch.object(GI, "_exe", return_value="taskkill.exe"), \
         patch.object(GI, "_run", side_effect=OSError("taskkill unavailable")), contextlib.redirect_stdout(output):
        try:
            rc = GI.main(["stop", "--broken", "--instance", "ArchBig"])
        except OSError as e:
            raise AssertionError("a stop launch failure went unreported: %s" % e) from e
    assert rc == 1 and "STOP FAILED ArchBig" in output.getvalue(), output.getvalue()
    t_ordinary_stop_matches_parent()


def t_frame_exceptions(d):
    write(d, dict(HB, frames=2100, frameFaultStreak=1, frameFaultSinceMono=3599))
    read(d, "ticking", "an isolated throwing frame is not an exception on every frame")
    write(d, dict(HB, frames=2100, frameFaultStreak=5, frameFaultSinceMono=3598))
    read(d, "ticking", "consecutive throws spanning under 5 s are not a sustained exception streak")
    write(d, dict(HB, watchdogMono=3600.0, frames=2100, frameFaultStreak=1, frameFaultSinceMono=3600.004))
    read(d, "ticking", "a throwing frame recorded just after watchdogMono was sampled is not missing timing")
    write(d, dict(HB, watchdogMono=3600.0, frames=2100, frameFaultStreak=1, frameFaultSinceMono=3660.0))
    read(d, "could_not_look", "a corrupt far-future frameFaultSinceMono reads could_not_look")
    write(d, dict(HB, frames=2100, frameFaultStreak=100, frameFaultSinceMono=3590))
    first = read(d, "frame_exceptions", "every completed frame has thrown since the last good one")
    for streak, expected in ((150, True), (2, False)):
        write(d, dict(HB, hbSeq=44, watchdogMono=3610, mainBeatMono=3609, frames=2150, frameFaultStreak=streak,
                      frameFaultSinceMono=3590 if expected else 3603))
        second = read(d, "frame_exceptions", "a frame exception streak is still visible")
        with patch.object(W, "read", side_effect=[first, second]), patch.object(W.time, "sleep"), \
             patch.object(W.time, "monotonic", side_effect=[0, 10]):
            assert W.confirm("a")[1] is expected, "a good frame between readings must break confirmation"
    assert "WD.FrameEnded(__exception != null);" in writing_site("JawaBenchTpsSampler.cs"), "Root.Update does not report its result"
    assert "JawaBenchTpsWatchdog.NoteRootException(text);" in writing_site("JawaBenchFirstException.cs"), (
        "the measured Root.Update exception caught by Verse never reaches the watcher")


def t_stuck_load(d):
    write(d, dict(HB, scene="loading", sceneSinceMono=3550))
    loading = read(d, "loading", "a recent load can still finish")
    write(d, dict(HB, scene="loading", sceneSinceMono=3550, hbSeq=43, watchdogMono=3610, mainBeatMono=3609))
    loading_next = read(d, "loading", "a recent load still in progress")
    out = io.StringIO()
    with patch.object(W, "read", side_effect=[loading, loading_next]) as sample, \
         patch.object(W.time, "sleep"), patch.object(W.time, "monotonic", side_effect=[0, 10]), \
         patch.object(GI, "_exe", return_value="taskkill.exe"), patch.object(GI, "_run") as kill, \
         contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        assert GI.main(["stop", "--broken", "--instance", "ArchBig"]) == 3, out.getvalue()
    assert sample.call_count == 1, "an ordinary load must be refused before stop confirmation"
    kill.assert_not_called()
    write(d, dict(HB, scene="loading", sceneSinceMono=2950))
    first = read(d, "stuck_load", "frames advance but map initialization has not ended")
    write(d, dict(HB, scene="loading", sceneSinceMono=2950, hbSeq=44, watchdogMono=3610, mainBeatMono=3609))
    second = read(d, "stuck_load", "a new heartbeat shows the same load")
    with patch.object(W, "read", side_effect=[first, second]), patch.object(W.time, "sleep"), \
         patch.object(W.time, "monotonic", side_effect=[0, 10]):
        assert W.confirm("a")[1], "the same stuck load must confirm"
    write(d, dict(HB, scene="loading", sceneSinceMono=2960, hbSeq=44, watchdogMono=3610, mainBeatMono=3609))
    other_load = read(d, "stuck_load", "a later load with a different start time")
    with patch.object(W, "read", side_effect=[first, other_load]), patch.object(W.time, "sleep"), \
         patch.object(W.time, "monotonic", side_effect=[0, 10]):
        assert not W.confirm("a")[1], "a different load start time must not confirm as the same stuck load"
    write(d, dict(HB, phase="load", mainBeatMono=2950, silentS=650))
    read(d, "stuck_load", "the main thread is stuck within the load")
    root = _method_body(writing_site("JawaBenchTpsSampler.cs"), "RootPrefix")
    assert _runs_on_runtime_error(root, "WD.SetScene("), (
        "RootPrefix skips WD.SetScene after RuntimeError, freezing scene=\"loading\" into a false stuck_load kill")
    assert _runs_on_runtime_error(root, 'WD.SetScene("")'), (
        "RootPrefix must clear WD.SetScene(\"\") on a scene-read fault so a stale scene cannot survive")


def t_menu(d):
    write(d, dict(HB, scene="menu"))
    read(d, "menu", "the menu has no map but is responsive")
    src = writing_site("JawaBenchTpsSampler.cs")
    assert "WD.SetScene(" in src and "ProgramState.Entry" in src and "game.CurrentMap" in src, "Root.Update does not sample the actual scene"


def t_no_map(d):
    write(d, dict(HB, scene="no_map"))
    read(d, "no_map", "a responsive game world has no current map")
    src = re.sub(r"//[^\n]*", "", writing_site("JawaBenchTpsSampler.cs"))
    assert re.search(r'WD\.SetScene\([^;]+playing\s*\?\s*\(game\.CurrentMap\s*==\s*null\s*\?\s*"no_map"\s*:\s*"map"\)', src), (
        "the sampler does not publish no_map for a playing world without a map")


def t_process_gone(d):
    write(d, HB)
    with patch.object(GI, "procs", return_value=[]):
        read(d, "process_gone", "the measured list is empty despite a heartbeat on disk")


def t_never_start_on_a_broken_game(d):
    f = scenes.world()
    health = SimpleNamespace(state="frames_stopped", detail="main thread stopped")
    gone = SimpleNamespace(state="process_gone", detail="no process in the measured list")
    with patch.object(f, "game_health", return_value=health, create=True), \
         patch.object(f, "connect", side_effect=AssertionError("scene.open connected to a broken game")):
        scenes.refused("GAME_BROKEN", scenes.scene.open, "ArchSmall")
    assert f.lock is None
    with patch.object(f, "game_health", return_value=gone, create=True), \
         patch.object(f, "connect", side_effect=AssertionError("scene.open connected to a gone game")):
        scenes.refused("NO_GAME", scenes.scene.open, "ArchSmall")
    assert f.lock is None
    f.game.fail["tools/list"] = "fake tool list failure"
    with patch.object(f, "game_health", return_value=W.Reading("could_not_look", "no heartbeat")):
        scenes.faulted("COULD_NOT_LOOK", scenes.scene.open, "ArchSmall")
    del f.game.fail["tools/list"]
    _, s = scenes.opened(f)
    with patch.object(f, "game_health", return_value=health, create=True):
        before = list(f.game.log)
        scenes.refused("GAME_BROKEN", s.run, until=scenes.c.ticks(1), limit=1)
        assert f.game.log == before, "s.run contacted the broken game"
    with patch.object(f, "game_health", return_value=gone, create=True):
        before = list(f.game.log)
        scenes.refused("NO_GAME", s.run, until=scenes.c.ticks(1), limit=1)
        assert f.game.log == before, "s.run contacted the gone game"
    s.close()


def admission_snapshot(open_dir, run_dir, *, check_reads=True):
    f = scenes.world()
    # Keep ids fixed so the receipts, trace and bridge arguments compare directly.
    with patch.object(scenes.scene.uuid, "uuid4", return_value=SimpleNamespace(hex="0123456789abcdef")), \
         patch.object(f, "game_health", scenes.scene_world.RealWorld().game_health), \
         patch.object(W, "record_dir", side_effect=[open_dir, run_dir]) as sample, \
         patch.object(GI, "bridge_refusal", side_effect=AssertionError("admission asked the bridge")), \
         patch.object(scenes.scene_world, "RealBridge", side_effect=AssertionError("admission built a bridge")), \
         patch.object(W.time, "time", return_value=NOW):
        with scenes.scene.open("ArchSmall") as s:
            r = s.run(until=scenes.c.ticks(1), limit=1)
            raw = f.files.pop(s.run_dir + "/receipts.jsonl")
            receipts = [s.receipt.as_dict(), r.receipt.as_dict()]
            assert [json.loads(line) for line in raw.splitlines()] == receipts, "saved and returned receipts differ"
            if check_reads:
                assert sample.call_args_list == [call("b"), call("b")], "expected one disk reading per entry point"
            return receipts, (s.opened, repr(r), list(f.game.log), dict(f.files))


def t_blind_admission_records_once(d):
    healthy = Path(d) / "healthy"
    healthy.mkdir()
    write(healthy, dict(HB, paused=True))
    control, control_effects = admission_snapshot(healthy, healthy)
    failures = []
    for fixture in ("deployed", "missing", "unreadable"):
        blind = Path(d) / fixture
        blind.mkdir()
        if fixture == "deployed":
            write(blind, DEPLOYED_HB)
        if fixture == "unreadable":
            write(blind, HB).write_bytes(b"\xff")
        reading = read(blind, "could_not_look", fixture)
        for i, entry in enumerate(("scene.open", "s.run")):
            dirs = [healthy, healthy]
            dirs[i] = blind
            try:
                receipts, effects = admission_snapshot(*dirs)
            except scenes.scene.Fault as e:
                failures.append("%s %s raised %s" % (fixture, entry, e.name))
                continue
            assert effects == control_effects, "%s %s changed scene behavior" % (fixture, entry)
            notes = receipts[i]["could_not_look"]
            note = "ArchSmall game watcher: " + reading.detail
            assert notes.count(note) == 1, "%s %s did not record one watcher line: %r" % (fixture, entry, notes)
            notes.remove(note)
            assert receipts == control, "%s %s changed other receipt fields" % (fixture, entry)
    assert not failures, "; ".join(failures)


def t_could_not_look(d):
    p = write(d, HB)
    p.write_bytes(b"\xff")
    read(d, "could_not_look", "an unreadable heartbeat must never be ticking")
    p.unlink()
    read(d, "could_not_look", "the heartbeat directory is measured empty")
    write(d, dict(HB, scene=None))
    read(d, "could_not_look", "legacy or incomplete heartbeat fields")
    write(d, HB)
    with patch.object(GI, "procs", return_value=[dict(PROC, start=START + 60)]):
        read(d, "could_not_look", "a heartbeat from a reused PID")
    with patch.object(GI, "procs", side_effect=GI.Blind("process probe failed")):
        read(d, "could_not_look", "a failed process probe is not process gone")
    out = io.StringIO()
    with patch.object(W, "record_dir", return_value=d), patch.object(W.time, "time", return_value=NOW), \
         contextlib.redirect_stdout(out):
        assert W.main(["ArchBig"]) == 0
    assert json.loads(out.getvalue())["state"] == "ticking", out.getvalue()
    for cli_state, cli_rc in (("frames_stopped", 1), ("process_gone", 1), ("could_not_look", 2)):
        out = io.StringIO()
        with patch.object(W, "read", return_value=W.Reading(cli_state, "cli check")), contextlib.redirect_stdout(out):
            assert W.main(["ArchBig"]) == cli_rc, (cli_state, out.getvalue())
        assert json.loads(out.getvalue())["state"] == cli_state, out.getvalue()
    for bad_game in ("Steve1", "NotAGame"):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            try:
                W.main([bad_game])
            except SystemExit as e:
                assert e.code == 3, (bad_game, e.code, err.getvalue())
            else:
                raise AssertionError("unknown or nonlocal game %r did not exit 3" % bad_game)
        assert "REFUSED:" in err.getvalue(), (bad_game, err.getvalue())
    blind = W.Reading("could_not_look", "no heartbeat")
    out = io.StringIO()
    with patch.object(W, "read", return_value=blind) as sample, \
         patch.object(GI, "_exe", return_value="taskkill.exe"), patch.object(GI, "_run") as kill, \
         contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        rc = GI.main(["stop", "--broken", "--instance", "ArchBig"])
    assert rc == 2 and sample.call_count == 1 and "BLIND:" in out.getvalue(), out.getvalue()
    kill.assert_not_called()
    t_blind_admission_records_once(d)


def t_each_admission_checks_the_process_list(d):
    """A second process makes the original fresh pause ambiguous between scene.open and s.run."""
    write(d, dict(HB, paused=True))
    procs = [PROC, dict(PROC, pid=PID + 1)]
    with patch.object(GI, "procs", side_effect=[[PROC], procs]) as listing:
        receipts, _ = admission_snapshot(d, d, check_reads=False)
    notes = receipts[1]["could_not_look"]
    assert any("could not identify one process" in note for note in notes), notes
    assert listing.call_count == 2, listing.call_count

    known = {}
    write(d, HB)
    assert W.read_known("a", known, d, now=NOW).state == "ticking"
    write(d, HB, age=90)        # the known process stopped writing: the list decides
    with patch.object(GI, "procs", return_value=[]) as listing:
        r = W.read_known("a", known, d, now=NOW)
    assert r.state == "process_gone" and listing.call_count == 1, (r, listing.call_count)
    assert "a" not in known, "a gone process stays known"
    write(d, dict(HB, silentS=400, mainBeatMono=3200))
    with patch.object(GI, "procs", return_value=[PROC]) as listing:
        r = W.read_known("a", known, d, now=NOW)
        r2 = W.read_known("a", known, d, now=NOW)
    assert r.state == r2.state == "frames_stopped" and listing.call_count == 2, (r, r2, listing.call_count)
    write(d, HB)                # a game named, not lettered: the folder is looked up by its letter, as read() does
    by_name = {}
    with patch.object(GI, "procs", return_value=[PROC]), \
         patch.object(W, "record_dir", side_effect=lambda g: d if g == "a" else 1 / 0):
        states = [W.read_known("ArchBig", by_name, now=NOW).state for _ in range(2)]
    assert states == ["ticking", "ticking"], states
    # the known heartbeat file is read alone: 33 files on Steve1 cost 0.12 s a read over the Windows drive (2026-12-14)
    for i in range(5):
        write(d, dict(HB, pid=PID + 1 + i, session="other%d" % i))
    opened = []
    real_open = Path.open
    with patch.object(GI, "procs", return_value=[PROC]), \
         patch.object(Path, "open", lambda self, *a, **k: (opened.append(self.name), real_open(self, *a, **k))[1]):
        W.read_known("a", known, d, now=NOW)
        opened.clear()
        r = W.read_known("a", known, d, now=NOW)
    assert r.state == "ticking" and opened == ["hb_abc.json"], (r.state, opened)


def t_warm_process_list(d):
    """A scene process on WSL (scene_world.RealWorld) lists the game processes through one warm PowerShell, and a warm
    shell that fails never decides the list (boundary.md warm-process-list; selftest_game_instance_warm_list.py)."""
    import shutil
    import selftest_game_instance_warm_list as WL
    GI.warm_list(False)
    if os.name != "nt":
        try:
            scenes.scene_world.RealWorld()
            assert GI._WARM["on"] is True, "RealWorld on WSL did not turn the warm list on"
        finally:
            GI.warm_list(False)
    dirs = []
    try:
        f, rows, _ = WL.run("ok", 3)
        dirs.append(f.dir)
        assert f.started() == 1 and f.cold == 0 and all(r and r[0]["pid"] == 4242 for r in rows), (f.started(), f.cold, rows)
        f, rows, shell = WL.run("nolistok", 1)
        dirs.append(f.dir)
        assert f.cold == 1 and shell is None and [row["pid"] for row in rows[0]] == [5151], (f.cold, shell, rows)
        f, rows, _ = WL.run("die", 3)
        dirs.append(f.dir)
        assert f.cold == 1 and f.started() == 2 and all(r and r[0]["pid"] == 4242 for r in rows), (f.started(), f.cold, rows)
        f, rows, shell = WL.run("silent", 1, warm_s=0.5)
        dirs.append(f.dir)
        assert f.cold == 1 and shell is None and rows[0] and rows[0][0]["pid"] == 4242, (f.cold, shell, rows)
    finally:
        for tmp in dirs:
            shutil.rmtree(tmp, ignore_errors=True)


def main():
    passed = 0
    for check in (t_ticking, t_paused, t_frames_stopped, t_frame_exceptions, t_stuck_load, t_menu,
                  t_no_map, t_process_gone, t_never_start_on_a_broken_game, t_could_not_look,
                  t_each_admission_checks_the_process_list, t_warm_process_list):
        with tempfile.TemporaryDirectory() as d, patch.object(GI, "procs", return_value=[PROC]), \
             patch.dict(os.environ, RM_HOST="archmagi"):
            try:
                check(d)
            except AssertionError as e:
                print("FAIL %s: %s" % (check.__name__, e))
            else:
                passed += 1
                print("PASS %s" % check.__name__)
    print("selftest_game_watcher: %d checks passed" % passed)
    return int(passed != 12)


if __name__ == "__main__":
    raise SystemExit(main())
