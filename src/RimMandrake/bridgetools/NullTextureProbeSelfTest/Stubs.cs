// The few names of RimWorld, the bridge SDK and the companion that JawaBenchNullTextureProbe.cs uses. The engine
// (UnityEngine, its log chain) and Harmony are not stubbed: they are the game's own files.
using System;
using System.Runtime.CompilerServices;

namespace Verse
{
    public enum ProgramState { Entry, MapInitializing, Playing }
    public class Game
    {
        // the game's runtime never puts an Assembly-CSharp method inside its caller (WaylithClr.JitPatchableAssemblies)
        [MethodImpl(MethodImplOptions.NoInlining)] public void FinalizeInit() { }
    }
    public static class Current { public static Game Game; public static ProgramState ProgramState; }
    public static class LongEventHandler { public static bool AnyEventNowOrWaiting; }
    public static class Log
    {
        public static string Last;
        public static void Message(string text) { Last = text; }
        public static void Warning(string text) { Last = text; }
    }
}

namespace RimBridgeServer.Sdk
{
    public interface IRimBridgeContext { }
    public class ToolAttribute : Attribute
    {
        public string Description, ResultDescription;
        public ToolAttribute(string name) { }
    }
    public class ToolParameterAttribute : Attribute { public string Description; }
}

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchCompanionSafety
    {
        internal sealed class Policy { public bool DenyCampaignFamilies; }
        internal static readonly Policy CurrentPolicy = new Policy();
    }

    public sealed partial class JawaBenchTerrainTools
    {
        private static object Fail(string message, object extra = null) => new { success = false, message, details = extra };
    }
}
