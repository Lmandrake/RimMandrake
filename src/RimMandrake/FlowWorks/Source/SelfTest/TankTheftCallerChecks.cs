using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
namespace RimMandrake.FlowWorks.SelfTest.TheftHarness
{
    internal static class TankTheftCallerChecks
    {
        // Every production stock-changing entry, including the closures run synchronously by Move/Credit.
        private static readonly (string file, string signature, string actor)[] entries = {
            ("LiquidTypes/Building_LiquidPump.cs", "private string TryDraw()", "this"),
            ("LiquidTypes/Building_LiquidPump.cs", "private string TryPour()", "this"),
            ("Machinery/CompLiquidConverter.cs", "public override void CompTickRare()", "parent"),
            ("Machinery/CompLiquidPipeAdapter.cs", "public override void CompTickRare()", "parent"),
            ("Machinery/Kits/RM_LiquidReaction.cs", "public override void CompTickRare()", "parent"),
            ("Machinery/Kits/RM_LiquidBath.cs", "public static void Postfix(Bill_Production __instance)", "__instance.billStack?.billGiver as Thing"),
            ("RM_IceMelter.cs", "public static void Postfix(Bill_Production __instance)", "__instance.billStack?.billGiver as Thing"),
            ("Thirst/Building_RM_PipeFaucet.cs", "public static bool TryPour(Thing faucet, LiquidDef liquid, int units)", "faucet"),
            ("Sprinklers/RM_Sprinkle.cs", "public static Result Pulse(ThingWithComps head, List<IntVec3> cells, bool enabled, bool switchOn)", "head"),
            ("LiquidTypes/JobDriver_FillBottleFromTank.cs", "finish.initAction = delegate", "pawn"),
            ("LiquidTypes/JobDriver_EmptyBottleIntoTank.cs", "finish.initAction = delegate", "pawn"),
            ("Thirst/RM_ThirstJobs.cs", "ToilMaker.MakeToil(\"RM_DrinkFromTank\")", "pawn"),
            ("Machinery/RM_LiquidNet.cs", "Building_LiquidTank src = tanks[si], dst = tanks[di];", "src.EffectiveMode == RM_TankMode.Empty ? src : dst"),
            ("Machinery/RM_LiquidNet.cs", "foreach (Building_LiquidTank tank in dumps.OrderBy(t => t.thingIDNumber))", "tank"),
            ("Sheet/RM_MapComponent_Sheet.cs", "public int StepRainCollection(int elapsedTicks, float? rainRateOverride = null, string weatherOverride = null)", "tank"),
            ("Machinery/Building_RM_Fountain.cs", "public override void TickRare()", "this"),
            ("../../Cauldron/Source/RM_GasTap.cs", "private void Deliver()", "parent"),
            ("../../LuminousPigment/Source/FlowWorksWaterBridge.cs", "public static string TryDrawOceanUnit(Thing origin)", "origin")
        };
        // Non-entry helpers execute synchronously under the enclosing entry's scope.
        private static readonly (string file, string signature)[] inherited = {
            ("LiquidTypes/Building_LiquidPump.cs", "private string PourToPond("),
            ("LiquidTypes/Building_LiquidPump.cs", "private string PourToOutflow("),
            ("Machinery/RM_LiquidNet.cs", "public static System.Func<int, int> FillFrom(")
        };
        private static readonly (string file, string signature)[] setup = {
            ("RM_NorthstarProofs.cs", "public static string ProofTank("),
            ("Hose/HoseNetProbe.cs", "public static string TryRun("),
            ("Machinery/RM_LiquidWorksRuins.cs", "public override void PostSpawnSetup(")
        };
        private const string Mutation = @"\.Try(?:Add|Remove)Liquid\(|\btryRemove\.Invoke\(";
        private static (int start, int end) Body(string source, string signature)
        {
            int a = source.IndexOf(signature, StringComparison.Ordinal);
            if (a < 0) throw new Exception("missing caller boundary " + signature);
            // The settle's source/destination declaration is already inside the per-move block.
            if (signature.StartsWith("Building_LiquidTank src")) a = source.LastIndexOf('{', a);
            int open = source.IndexOf('{', a + (signature.StartsWith("Building_LiquidTank src") ? 0 : signature.Length));
            int depth = 0;
            bool inStr = false, inChar = false, verbatim = false;
            for (int i = open; i < source.Length && open >= 0; i++)
            {
                char c = source[i];
                if (inStr)
                {
                    if (verbatim) { if (c == '"' && i + 1 < source.Length && source[i + 1] == '"') i++; else if (c == '"') inStr = false; }
                    else { if (c == '\\') i++; else if (c == '"') inStr = false; }
                    continue;
                }
                if (inChar) { if (c == '\\') i++; else if (c == '\'') inChar = false; continue; }
                if (c == '@' && i + 1 < source.Length && source[i + 1] == '"') { inStr = verbatim = true; i++; continue; }
                if (c == '"') { inStr = true; verbatim = false; continue; }
                if (c == '\'') { inChar = true; continue; }
                if (c == '{') depth++;
                else if (c == '}' && --depth == 0) return (a, i + 1);
            }
            throw new Exception("unbalanced caller " + signature);
        }
        private static (int start, int end) ActiveScope(string body, int scope)
        {
            var opens = new Stack<int>();
            int scopeOpen = -1;
            bool inStr = false, inChar = false, verbatim = false;
            for (int i = 0; i < body.Length; i++)
            {
                char c = body[i];
                if (inStr)
                {
                    if (verbatim) { if (c == '"' && i + 1 < body.Length && body[i + 1] == '"') i++; else if (c == '"') inStr = false; }
                    else { if (c == '\\') i++; else if (c == '"') inStr = false; }
                    continue;
                }
                if (inChar) { if (c == '\\') i++; else if (c == '\'') inChar = false; continue; }
                if (c == '@' && i + 1 < body.Length && body[i + 1] == '"') { inStr = verbatim = true; i++; continue; }
                if (c == '"') { inStr = true; verbatim = false; continue; }
                if (c == '\'') { inChar = true; continue; }
                if (i == scope) scopeOpen = opens.Count > 0 ? opens.Peek() : -1;
                if (c == '{') opens.Push(i);
                else if (c == '}' && opens.Count > 0 && opens.Pop() == scopeOpen) return (scope, i);
            }
            throw new Exception("unbalanced actor scope at " + scope);
        }
        private static void AddSpan(Dictionary<string, List<(int start, int end)>> spans, string file, (int start, int end) span)
        {
            if (!spans.ContainsKey(file)) spans[file] = new();
            spans[file].Add(span);
        }
        private static bool InSpan((int start, int end) span, int index) => span.start <= index && index < span.end;
        private static bool InAny(Dictionary<string, List<(int start, int end)>> spans, string file, int index)
            => spans.TryGetValue(file, out var list) && list.Any(s => InSpan(s, index));
        private static List<string> Lint(Dictionary<string, string> files)
        {
            var actorSpans = new Dictionary<string, List<(int start, int end)>>();
            var allowed = new Dictionary<string, List<(int start, int end)>>();
            var bad = new List<string>();
            (int start, int end)? pourActor = null;
            foreach (var e in entries)
            {
                string s = files[e.file]; var span = Body(s, e.signature);
                string b = s.Substring(span.start, span.end - span.start);
                string expected = "using var theftActor = " + (e.file.StartsWith("LiquidTypes/JobDriver") || e.file == "Thirst/RM_ThirstJobs.cs" ? "Machinery." : "") + "RM_LiquidTheft.As(" + e.actor + ");";
                // Most entries use a full namespace to make their source dependency explicit.
                string full = "using var theftActor = RimMandrake.FlowWorks.Machinery.RM_LiquidTheft.As(" + e.actor + ");";
                int scope = Math.Max(b.IndexOf(expected, StringComparison.Ordinal), b.IndexOf(full, StringComparison.Ordinal));
                if (e.file.EndsWith("FlowWorksWaterBridge.cs")) scope = b.IndexOf("using var theftActor = (IDisposable)enterActor.Invoke(null, new object[] { origin });", StringComparison.Ordinal);
                if (scope < 0)
                {
                    bad.Add(e.file + " missing/late actor " + e.signature);
                    continue;
                }
                var rel = ActiveScope(b, scope);
                var active = (span.start + rel.start, span.start + rel.end);
                AddSpan(actorSpans, e.file, active);
                AddSpan(allowed, e.file, active);
                if (e.file == "LiquidTypes/Building_LiquidPump.cs" && e.signature == "private string TryPour()") pourActor = active;
            }
            const string pumpFile = "LiquidTypes/Building_LiquidPump.cs";
            const string netFile = "Machinery/RM_LiquidNet.cs";
            const string pondSig = "private string PourToPond(";
            const string outflowSig = "private string PourToOutflow(";
            const string fillFromSig = "public static System.Func<int, int> FillFrom(";
            const string creditSig = "public static void Credit(";
            var pumpPond = Body(files[pumpFile], pondSig);
            var pumpOutflow = Body(files[pumpFile], outflowSig);
            var netFillFrom = Body(files[netFile], fillFromSig);
            var netCredit = Body(files[netFile], creditSig);
            foreach (var e in inherited.Concat(setup))
                AddSpan(allowed, e.file, Body(files[e.file], e.signature));
            foreach (var f in files.Where(f => !f.Key.StartsWith("//tags:")))
            {
                foreach (Match m in Regex.Matches(f.Value, Mutation))
                    if (!InAny(allowed, f.Key, m.Index)) bad.Add(f.Key + " unscoped mutation " + m.Index);
                // Inherited helpers must only be called inside an active actor scope (or another checked inherited helper).
                foreach (Match m in Regex.Matches(f.Value, @"\b(?:PourToPond|PourToOutflow)\("))
                {
                    if (f.Key == pumpFile && (InSpan((pumpPond.start, pumpPond.start + pondSig.Length), m.Index)
                        || InSpan((pumpOutflow.start, pumpOutflow.start + outflowSig.Length), m.Index))) continue;
                    if (f.Key != pumpFile || pourActor == null || !InSpan(pourActor.Value, m.Index))
                        bad.Add(f.Key + " unscoped helper call " + m.Value + " " + m.Index);
                }
                foreach (Match m in Regex.Matches(f.Value, @"\bFillFrom\("))
                {
                    if (f.Key == netFile && InSpan((netFillFrom.start, netFillFrom.start + fillFromSig.Length), m.Index)) continue;
                    bool ok = InAny(actorSpans, f.Key, m.Index)
                        || (f.Key == pumpFile && InSpan(pumpOutflow, m.Index))
                        || (f.Key == netFile && InSpan(netCredit, m.Index));
                    if (!ok) bad.Add(f.Key + " unscoped FillFrom call " + m.Index);
                }
                foreach (Match m in Regex.Matches(f.Value, f.Key == netFile ? @"(?:\bRM_LiquidNet\.|(?<![.\w]))Credit\(" : @"\bRM_LiquidNet\.Credit\("))
                {
                    if (f.Key == netFile && InSpan((netCredit.start, netCredit.start + creditSig.Length), m.Index)) continue;
                    bool ok = InAny(actorSpans, f.Key, m.Index)
                        || (f.Key == pumpFile && InSpan(pumpPond, m.Index));
                    if (!ok) bad.Add(f.Key + " unscoped Credit call " + m.Index);
                }
            }
            return bad;
        }
        public static void Run(Action<string,Action> Case)
        {
            Case("TankTheft_all_production_transfer_callers_have_actor_or_explicit_setup_boundary", () =>
            {
                var files = TransferChecks.ProductionSources();
                foreach (string path in entries.Select(e => e.file).Concat(setup.Select(e => e.file)).Where(p => p.StartsWith("../../")).Distinct())
                    files[path] = TransferChecks.StripComments(File.ReadAllText(RiverSwitchFlipChecks.SrcPath(path)), out _);
                var bad = Lint(files);
                if (bad.Count != 0) throw new Exception(string.Join("; ",bad));
                var planted = new Dictionary<string,string>(files);
                planted["Machinery/NewMover.cs"] = "void Run() { tank.TryRemoveLiquid(10); }";
                planted["Machinery/CompLiquidConverter.cs"] += " void Unscoped() { tank.TryAddLiquid(water,10); }";
                planted["../../Other/ReflectionMover.cs"] = "void Run() { tryRemove.Invoke(tank,args); }";
                if (Lint(planted).Count != 3) throw new Exception("caller guard missed new/existing-file/reflection unscoped mutations");
                planted = new Dictionary<string,string>(files);
                planted[entries[0].file] = planted[entries[0].file].Replace("using var theftActor = RimMandrake.FlowWorks.Machinery.RM_LiquidTheft.As(this);", "");
                var removed = Lint(planted);
                if (!removed.Any(x => x.Contains("missing/late actor private string TryDraw()"))
                    || !removed.Any(x => x.Contains("missing/late actor private string TryPour()")))
                    throw new Exception("caller guard missed removed draw/pour scopes");
                // Planted negative checks: post-inner-block mutation, unscoped FillFrom/Credit, and unscoped/pre-scope PourTo* calls.
                planted = new Dictionary<string,string>(files);
                planted["Sheet/RM_MapComponent_Sheet.cs"] = planted["Sheet/RM_MapComponent_Sheet.cs"].Replace("return totalAdded;", "tank.TryAddLiquid(freshWater, 1); return totalAdded;");
                if (Lint(planted).Count != 1) throw new Exception("caller guard missed mutation after nested using-var block closed");
                planted = new Dictionary<string,string>(files);
                planted["Machinery/CompLiquidConverter.cs"] = planted["Machinery/CompLiquidConverter.cs"].Replace("using var theftActor = RimMandrake.FlowWorks.Machinery.RM_LiquidTheft.As(parent);", "{ using var theftActor = RimMandrake.FlowWorks.Machinery.RM_LiquidTheft.As(parent); }");
                if (Lint(planted).Count == 0) throw new Exception("caller guard missed mutations after closed inner actor block");
                planted = new Dictionary<string,string>(files);
                planted["Machinery/NewMover.cs"] = "void Run() { RM_LiquidNet.FillFrom(tank, water)(10); }";
                planted["Machinery/RM_LiquidNet.cs"] += " void UnscopedFill() { FillFrom(tank, water)(10); }";
                planted["Machinery/NewCreditor.cs"] = "void Run() { RM_LiquidNet.Credit(this, tank, water, 10, 250); }";
                if (Lint(planted).Count != 3) throw new Exception("caller guard missed unscoped FillFrom/Credit helper calls");
                planted = new Dictionary<string,string>(files);
                planted[entries[0].file] += " void UnscopedPour() { PourToPond(excavation, tanks, 10); PourToOutflow(otherEx, tanks, 10); }";
                if (Lint(planted).Count != 2) throw new Exception("caller guard missed unscoped PourToPond/PourToOutflow with non-ex argument");
                planted = new Dictionary<string,string>(files);
                var pourSpan = Body(planted[entries[0].file], "private string TryPour()");
                string pumpSrc = planted[entries[0].file];
                int pourScopeIdx = pumpSrc.IndexOf("using var theftActor = RimMandrake.FlowWorks.Machinery.RM_LiquidTheft.As(this);", pourSpan.start, StringComparison.Ordinal);
                planted[entries[0].file] = pumpSrc.Insert(pourScopeIdx, "PourToPond(ex, tanks, 1); ");
                if (Lint(planted).Count != 1) throw new Exception("caller guard missed pre-scope PourToPond call inside TryPour");
                string net = files["Machinery/RM_LiquidNet.cs"];
                if (!net.Contains("FillOne(r, map, liquid, fillFrom)") || !net.Contains("RM_HoseHold.Fill(ref hl, ref held, r.HeldCap, liquid, take,")) throw new Exception("hose fill boundary changed; trace synchronous credits again");
                string level = files["Machinery/RM_Levelling.cs"];
                if (level.Contains(".TryRemoveLiquid(") || level.Contains(".TryAddLiquid(")) throw new Exception("levelling gained tank path without an actor");
                string bridge = files["../../LuminousPigment/Source/FlowWorksWaterBridge.cs"];
                if (!bridge.Contains("AccessTools.Method(theft, \"As\", new[] { typeof(Thing) })") || !bridge.Contains("tryRemove != null && enterActor != null")) throw new Exception("soft binding must resolve and require the shipping actor API");
                // Both external transfer bodies are compiled and reached by their normal production entry points.
                string gas = files["../../Cauldron/Source/RM_GasTap.cs"]; var rare = Body(gas,"public override void CompTickRare()");
                if (!File.ReadAllText(RiverSwitchFlipChecks.SrcPath("../../LuminousPigment/Source/RM_LuminousPigment.csproj")).Contains("Compile Include=\"FlowWorksWaterBridge.cs\"")
                    || !File.ReadAllText(RiverSwitchFlipChecks.SrcPath("../../LuminousPigment/Source/Building_GlowTank.cs")).Contains("FlowWorksWaterBridge.TryDrawOceanUnit(this)")
                    || !File.ReadAllText(RiverSwitchFlipChecks.SrcPath("../../Cauldron/Source/RM_Cauldron.csproj")).Contains("Compile Include=\"RM_GasTap.cs\"")
                    || !File.ReadAllText(RiverSwitchFlipChecks.SrcPath("../../Cauldron/Defs/ThingDefs_Buildings/RM_VentGasTap.xml")).Contains("RimMandrake.Cauldron.RM_CompProperties_GasTap")
                    || !gas.Substring(rare.start,rare.end-rare.start).Contains("Deliver();")) throw new Exception("external caller registration changed; trace reachability again");
            });
        }
    }
}
