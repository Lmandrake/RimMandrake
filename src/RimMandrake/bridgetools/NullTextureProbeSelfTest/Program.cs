// Offline harness of JawaBenchNullTextureProbe.cs: the production file, the game's own UnityStubs.dll and log chain
// (RimWorldWaylith.Program.InitLogger, as the game starts it), the real Harmony. No game process, no window, no log file.
// Each unit prints "ok|FAIL <unit>: ...". Mode "missing": the driver gives a probe whose warning text no engine method holds.
using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;
using System.Text.Json;
using System.Threading;
using JawaBench.BridgeTools;
using UnityEngine;
using UnityStubs.Gui;
using Verse;

/// <summary>A GUI backend that draws nothing: with none, the engine returns before it reads the texture.</summary>
public class NoDraw : DispatchProxy
{
    protected override object Invoke(MethodInfo m, object[] args) =>
        m.ReturnType.IsValueType && m.ReturnType != typeof(void) ? Activator.CreateInstance(m.ReturnType) : null;
}

internal static class Program
{
    private static int _fails;

    private static void Check(bool cond, string unit, string msg)
    {
        Console.WriteLine((cond ? "ok   " : "FAIL ") + unit + ": " + msg);
        if (!cond) _fails++;
    }

    private static int Main(string[] a)
    {
        AssemblyLoadContext.Default.Resolving += (ctx, name) =>
        {
            foreach (string dir in new[] { a[0], a[1] })
            {
                string p = Path.Combine(dir, name.Name + ".dll");
                if (File.Exists(p)) return ctx.LoadFromAssemblyPath(p);
            }
            return null;
        };
        return Run(a[0], a[2]);
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    private static void StartEngineLog(string game)
    {
        Waylith.Logging.FileLog.Disabled = true;              // never a line in the player's Player.log
        Waylith.Logging.WaylithLogFormatter.SuppressConsoleOutput = true;
        Assembly.LoadFrom(Path.Combine(game, "RimWorld.dll")).GetType("RimWorldWaylith.Program", true)
            .GetMethod("InitLogger", BindingFlags.Static | BindingFlags.NonPublic).Invoke(null, new object[] { new string[0] });
    }

    // The caller of a flood: hot, so the compiler has put the engine's draw method inside it before the probe goes in.
    [MethodImpl(MethodImplOptions.NoInlining)]
    private static void HotCaller() { GUI.DrawTexture(new Rect(0f, 0f, 1f, 1f), null); _after++; }
    private static int _after;

    private static JsonElement Tool(string action) => JsonSerializer.SerializeToElement(
        JawaBenchTerrainTools.NullTexProbe(null, CancellationToken.None, action).Result);

    private static long Count(JsonElement e) => e.GetProperty("nullCalls").GetInt64();

    [MethodImpl(MethodImplOptions.NoInlining)]
    private static int Run(string game, string mode)
    {
        StartEngineLog(game);
        Event.current = new Event { type = EventType.Repaint };
        if (mode == "missing")
        {
            var r = Tool("get");
            string why = r.GetProperty("installError").GetString() ?? "";
            Check(!r.GetProperty("installed").GetBoolean() && why.Contains("no such warning"), "missing_target_is_named", why);
            Check(r.GetProperty("nullCalls").ValueKind == JsonValueKind.Null, "missing_target_is_no_count",
                  "nullCalls=" + r.GetProperty("nullCalls").GetRawText());
            return Done();
        }

        // no backend yet: the hot loop writes nothing, as a menu that draws real textures writes nothing
        for (int r = 0; r < 20; r++) { for (int i = 0; i < 50000; i++) HotCaller(); Thread.Sleep(100); }
        GuiBackend.Current = DispatchProxy.Create<IGuiBackend, NoDraw>();

        var got = Tool("get");
        Check(got.GetProperty("installed").GetBoolean(), "installs_on_this_engine", "installError=" + got.GetProperty("installError").GetRawText());
        if (!got.GetProperty("installed").GetBoolean()) return Done();

        Tool("reset");
        for (int i = 0; i < 50; i++) HotCaller();
        got = Tool("get");
        Check(Count(got) == 50, "hot_caller_is_counted", "50 null draws of a caller compiled before the install -> " + Count(got));
        long unsampled = got.GetProperty("unsampledCalls").GetInt64();
        Check(unsampled > 0, "flood_throttles_stack_walks", "50 tight calls -> unsampledCalls=" + unsampled);
        string caller = got.GetProperty("byCaller").EnumerateArray().Select(c => c.GetProperty("caller").GetString()).FirstOrDefault() ?? "none";
        Check(caller.StartsWith("Program.HotCaller "), "caller_is_named", caller);

        int overloads = 0;
        foreach (var m in typeof(GUI).GetMethods(BindingFlags.Public | BindingFlags.Static))
        {
            var ps = m.GetParameters();
            if (!m.Name.StartsWith("DrawTexture") || !ps.Any(p => p.ParameterType == typeof(Texture))) continue;
            overloads++;
            Tool("reset");
            m.Invoke(null, ps.Select(p => p.ParameterType.IsValueType ? Activator.CreateInstance(p.ParameterType) : null).ToArray());
            got = Tool("get");
            Check(Count(got) == 1, "every_overload_is_counted", Count(got) + " for " + m);
        }
        Check(overloads >= 9, "every_overload_is_counted", overloads + " public overloads that take a texture");

        Tool("reset");
        Event.current.type = EventType.Layout;
        HotCaller();
        Event.current.type = EventType.Repaint;
        UnityEngine.Debug.LogWarning("another warning");
        Check(Count(Tool("get")) == 0, "only_the_warning_is_counted", "a layout pass and another warning -> " + Count(Tool("get")));

        Tool("disarm");
        HotCaller();
        Tool("arm");
        JawaBenchCompanionSafety.CurrentPolicy.DenyCampaignFamilies = true;
        HotCaller();
        JawaBenchCompanionSafety.CurrentPolicy.DenyCampaignFamilies = false;
        Check(Count(Tool("get")) == 0, "off_when_disarmed_or_campaign", "-> " + Count(Tool("get")));

        Current.Game = new Game();
        Current.Game.FinalizeInit();
        Check(Tool("get").GetProperty("worldLoadsSeen").GetInt64() == 1, "world_load_is_seen", "one finalized game");

        Tool("reset");
        JawaBenchCompanionSafety.CurrentPolicy.DenyCampaignFamilies = true;
        var campaignGame = new Game();
        Current.Game = campaignGame;
        campaignGame.FinalizeInit();
        Check(Tool("get").GetProperty("worldLoadsSeen").GetInt64() == 0, "pending_load_waits_for_policy", "finalized while policy denies campaign");
        JawaBenchNullTextureProbe.OnPlaying(campaignGame);
        Check(Tool("get").GetProperty("worldLoadsSeen").GetInt64() == 0, "campaign_load_not_counted_on_playing", "still campaign at OnPlaying");
        var testGame = new Game();
        Current.Game = testGame;
        testGame.FinalizeInit();
        JawaBenchCompanionSafety.CurrentPolicy.DenyCampaignFamilies = false;
        JawaBenchNullTextureProbe.OnPlaying(testGame);
        JawaBenchNullTextureProbe.OnPlaying(testGame);
        Check(Tool("get").GetProperty("worldLoadsSeen").GetInt64() == 1, "deferred_test_load_counted_once", "resolved to TEST at OnPlaying");

        Tool("reset");
        Event.current = null;       // the bridge thread has no GUI event
        var self = Tool("selftest");
        Check(self.GetProperty("captured").GetBoolean() && Event.current == null && Count(Tool("get")) == 0,
              "selftest_is_captured_not_counted", self.GetRawText());

        UnityEngine.Debug.unityLogger.logEnabled = false;       // what Verse does at its 10,000-message cap
        self = Tool("selftest");
        got = Tool("get");
        Check(got.GetProperty("muted").GetBoolean() && self.GetProperty("muted").GetBoolean() && !self.GetProperty("captured").GetBoolean()
              && (self.GetProperty("error").GetString() ?? "").Contains("cap"), "message_cap_is_named", self.GetRawText());
        return Done();
    }

    private static int Done()
    {
        Console.WriteLine(_fails == 0 ? "ALL PASS" : _fails + " FAILED");
        return _fails == 0 ? 0 : 1;
    }
}
