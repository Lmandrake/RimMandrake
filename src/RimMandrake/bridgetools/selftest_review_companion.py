#!/usr/bin/env python3
"""Offline checks for the companion's engine-facing bridge wiring. No game is needed."""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
import unittest


SOURCE = Path(os.environ.get('RM_COMPANION_TEST_SOURCE', Path(__file__).with_name('JawaBench.BridgeTools')))


def source(name):
    return (SOURCE / f'JawaBench{name}.cs').read_text(encoding='utf-8-sig')


def section(name, start, end):
    return source(name).split(start, 1)[1].split(end, 1)[0]


def run_csharp(program):
    dotnet = shutil.which("dotnet")
    home_sdk = Path.home() / ".dotnet/dotnet"
    if not dotnet and home_sdk.is_file():
        dotnet = str(home_sdk)
    windows = not dotnet and shutil.which("wslpath")
    if windows:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Utils"))
        import winbuild
        dotnet = winbuild.dotnet_exe()
    if not dotnet:
        raise AssertionError("UNMEASURED: no .NET SDK could be located")
    with tempfile.TemporaryDirectory(prefix="companion-selftest-") as tmp:
        root = Path(tmp)
        (root / "Test.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
            '<TargetFramework>net8.0</TargetFramework><RollForward>Major</RollForward></PropertyGroup></Project>', encoding="utf-8")
        (root / "Program.cs").write_text(program, encoding="utf-8")
        project = winbuild.win(str(root / "Test.csproj")) if windows else str(root / "Test.csproj")
        run = winbuild.run_interop_captured if windows else subprocess.run
        result = run([dotnet, "run", "--project", project], capture_output=True, text=True,
                     timeout=180, env={**os.environ, "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"})
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)



class SceneOwnership(unittest.TestCase):
    def test_take_moves_the_settings_journal_before_changing_driver(self):
        take = section('HandsCore', 'public Dictionary<string, object> Take(', 'public Dictionary<string, object> ')
        self.assertRegex(take, r'_transferDeviations\?\.Invoke\(old, driver\);\s*Cur\.Driver = driver;')
        self.assertIn('Record.Transfer(oldDriver, newDriver)', source('Hands'))

    def test_an_advance_fault_survives_a_full_tick_count(self):
        short = section('SceneRunnerCore', 'public static List<Row> ShortAdvance(', 'public static string Overall(')
        self.assertRegex(short, r'stepped >= wanted && string\.IsNullOrEmpty\(why\)\) return rows;')

    def test_unnamed_vitals_arms_do_not_renew(self):
        self.assertIn('V.RenewsRow(Armed, Row, row)', source('Vitals'))
        self.assertRegex(source('VitalsCore'), r'!string\.IsNullOrWhiteSpace\(requestedRow\) && currentRow == requestedRow')

    def test_advance_reply_keeps_the_run_created_in_its_dispatch(self):
        advance = source('VitalsTools').split('public static async Task<object> SafeAdvance(', 1)[1]
        self.assertRegex(advance, r'SA\.Run run = null;[\s\S]+?OnMain[\s\S]+?run = new SA\.Run')
        self.assertNotIn('var run = SA.Cur', advance)
        self.assertIn('timeoutMs == 0 ? DefaultSafeAdvanceWaitMs : timeoutMs', advance)

    def test_epoch_end_cannot_sample_the_replacement(self):
        settle = source('SceneTickCore').split('public void Settle()', 1)[1]
        self.assertIn('replaced ? _endTick : _h.Tick()', settle)
        self.assertLess(settle.index('if (replaced) return;'), settle.index('Sample(tick, "last"'))


class StepExclusion(unittest.TestCase):
    def test_both_steppers_check_the_clock_before_the_optional_condition(self):
        advance = source('VitalsTools').split('public static async Task<object> SafeAdvance(', 1)[1]
        suite = source('SceneRunnerTools').split('public static async Task<object> RunScenes(', 1)[1]
        for name, text, optional in [('advance', advance, 'if (!string.IsNullOrWhiteSpace(until))'),
                                     ('suite', suite, 'if (stopWhen.Trim().Length > 0)')]:
            with self.subTest(tool=name):
                self.assertIn('RefuseStep()', text.split(optional, 1)[0])
        guard = section('SceneTick', 'internal static string RefuseStep(', 'internal static string Refuse(')
        self.assertIn('JawaBenchHands.Busy', guard)
        self.assertIn('ClockOwnerRefusal(caller)', guard)

    def test_suite_keeps_the_clock_through_teardown(self):
        suite = source('SceneRunnerTools').split('public static async Task<object> RunScenes(', 1)[1]
        self.assertLess(suite.index('run.end.Invoke'), suite.index('StepOwner = null'))
        self.assertIn('ticksGame = TicksGameSafe();', suite.split('StepOwner = null', 1)[0])
        self.assertNotIn('ticksGame = TicksGameSafe()', suite.split('private static object SceneResult(', 1)[1])

    def test_cancel_ends_the_wait_for_a_blocked_dispatch(self):
        dispatch = section('SceneRunnerTools', 'private static async Task<object> SceneDispatch(',
                           'private static async Task RunOneScene(')
        run_csharp("""
using System;
using System.Threading;
using System.Threading.Tasks;
class IRimBridgeContext {
    public Task<object> Pending = new TaskCompletionSource<object>().Task;
    public Task<T> OnMain<T>(Func<T> f, CancellationToken token) => (Task<T>)(object)Pending;
}
class Program {
    record SceneStop(string why);
    private static async Task<object> SceneDispatch(""" + dispatch + """
    static async Task Main() {
        var ctx = new IRimBridgeContext();
        using var cancel = new CancellationTokenSource();
        var reply = SceneDispatch(ctx, () => throw new Exception("unexpected dispatch"), 60000, cancel.Token);
        cancel.Cancel();
        if (await reply.WaitAsync(TimeSpan.FromSeconds(2)) is not SceneStop stop
            || stop.why != "the call was cancelled" || ctx.Pending.IsCompleted)
            throw new Exception("caller did not return while the dispatch was still pending");
    }
}
""")

    def test_stalled_teardown_respects_the_suite_deadline(self):
        cleanup = section('SceneRunnerTools', 'using (var cancelWait', '\n            }\n            return SceneResult')
        run_csharp("""
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
class SR {
    public static string Unmeasured_(string scene, string check, string why) => why;
}
class Program {
    static async Task WaitForCleanup(Task<object> cleanup, List<string> rows) {
        var ct = CancellationToken.None;
        var wall = Stopwatch.StartNew();
        var timeoutMs = 0;
        using (var cancelWait""" + cleanup + """
    }
    static async Task Main() {
        var queued = new TaskCompletionSource<object>();
        var rows = new List<string>();
        await WaitForCleanup(queued.Task, rows).WaitAsync(TimeSpan.FromSeconds(2));
        if (queued.Task.IsCompleted || rows.Count != 1 || !rows[0].Contains("pending"))
            throw new Exception("suite did not report pending cleanup");
    }
}
""")

    def test_replaced_game_does_not_receive_the_flight_restore(self):
        flight = section('FlightTools', 'if (speedChanged && !speedRestored)', 'var rowsAfter')
        restore = re.search(r"OnMainEvenIfCancelled\(\(\) =>\s*\{(.*?)return 0;", flight, re.S)
        self.assertIsNotNone(restore)
        run_csharp("""
using System;
enum TimeSpeed { Paused, Normal, Fast }
class TickManager { public TimeSpeed CurTimeSpeed; }
static class Find { public static TickManager TickManager; }
static class Current { public static object Game = new object(); }
class Program {
    static bool Restore(TickManager speedManager) {
        var speedBefore = TimeSpeed.Paused;
        bool speedRestored = false;
""" + restore[1] + """
        return speedRestored;
    }
    static void Main() {
        var oldGame = new TickManager { CurTimeSpeed = TimeSpeed.Normal };
        var newGame = new TickManager { CurTimeSpeed = TimeSpeed.Fast };
        Find.TickManager = newGame;
        if (Restore(oldGame) || newGame.CurTimeSpeed != TimeSpeed.Fast)
            throw new Exception("the flight call paused a replacement game");
        Find.TickManager = oldGame;
        if (!Restore(oldGame) || oldGame.CurTimeSpeed != TimeSpeed.Paused)
            throw new Exception("the flight call did not restore the game it changed");
    }
}
""")

    def test_game_component_deadline_does_not_wait_for_a_stalled_report(self):
        code = source('GameCompTiming')
        body = code.split('int session = 0)', 1)[1].rsplit('    }\n}\n#endif', 1)[0]
        run_csharp("""
using System;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
class IRimBridgeContext {
    public int Hops;
    public Func<int> Cleanup;
    public Task<T> OnMain<T>(Func<T> f, CancellationToken token) =>
        ++Hops == 1 ? Task.FromResult(f()) : new TaskCompletionSource<T>().Task;
    public Task<int> OnMainEvenIfCancelled(Func<int> f) {
        Cleanup = f;
        return new TaskCompletionSource<int>().Task;
    }
}
class JawaBenchGameCompTimer {
    public static int Session;
    public static bool Armed;
    public static JawaBenchGameCompTimer Core = new JawaBenchGameCompTimer();
    public int TicksObserved;
    public static int Install(double spikeMs, int spikeCap, int maxSeconds, out string err) {
        Armed = true;
        err = null;
        return ++Session;
    }
    public static string Uninstall() { Armed = false; return null; }
    public static object Report(int top, string mode) => "report";
}
class Program {
    static object Fail(string reason) => reason;
    static async Task<object> Run(IRimBridgeContext ctx, CancellationToken cancellationToken,
        string mode = "run", int ticks = 300, int maxSeconds = 1, double spikeMs = 100,
        int spikeCap = 50, int top = 30, int session = 0)
""" + body + """
    static async Task Main() {
        var ctx = new IRimBridgeContext();
        var reply = await Run(ctx, CancellationToken.None).WaitAsync(TimeSpan.FromSeconds(3));
        if (reply is not string reason || !reason.Contains("maxSeconds") || ctx.Cleanup == null)
            throw new Exception("the run did not time out and queue cleanup");
        ctx.Cleanup();
        if (JawaBenchGameCompTimer.Armed) throw new Exception("timers remained armed");
        JawaBenchGameCompTimer.Session++;
        JawaBenchGameCompTimer.Armed = true;
        ctx.Cleanup();
        if (!JawaBenchGameCompTimer.Armed) throw new Exception("the old cleanup disarmed a newer session");
    }
}
""")


if __name__ == '__main__':
    unittest.main()
