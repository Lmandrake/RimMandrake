// GameVersionDiff: compare two RimWorld builds (an OLD and a NEW folder of game DLLs) against the game code that our
// mod DLLs reach. Reads metadata and IL only; writes no game file. See README.md beside this file.
//
// For each mod DLL it lists:
//   - Harmony targets from [HarmonyPatch] attributes (class level merged with method level);
//   - targets named in IL by AccessTools.* calls and by Type.GetMethod/GetField/GetProperty reflection;
//   - every type, method and field reference into the game (Assembly-CSharp*) or Unity (UnityEngine*, Unity.*);
//   - our classes that subclass a game type: the base type, each override's base method, and abstract members.
// Each one is resolved on both sides. For each Harmony and AccessTools method target, the bodies are compared:
// normalised IL first, then the decompiled C# of each side when the IL differs.
//
// Output: <out>/report.json, and <out>/bodies/<n>.old.cs|.new.cs for each target whose body changed.
// Exit: 0 report written; 2 bad arguments or an input could not be read.
using System.Reflection.Metadata.Ecma335;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using ICSharpCode.Decompiler;
using ICSharpCode.Decompiler.CSharp;
using UniversalAssemblyResolver = ICSharpCode.Decompiler.Metadata.UniversalAssemblyResolver;
using Mono.Cecil;
using Mono.Cecil.Cil;
using Mono.Cecil.Rocks;

namespace RimMandrake.SourceIndex.GameVersionDiff;

sealed class Side
{
    public string Name, Dir;
    public Dictionary<string, TypeDefinition> Types = new();
    public List<AssemblyDefinition> Asms = new();
    public string GameAsmPath;
    CSharpDecompiler decompiler;

    public Side(string name, string dir, IEnumerable<string> files)
    {
        Name = name; Dir = dir;
        var resolver = new DefaultAssemblyResolver();
        resolver.AddSearchDirectory(dir);
        foreach (var f in files)
        {
            var path = Path.Combine(dir, f);
            if (!File.Exists(path)) continue;
            var asm = AssemblyDefinition.ReadAssembly(path, new ReaderParameters { AssemblyResolver = resolver, ReadingMode = ReadingMode.Immediate });
            Asms.Add(asm);
            foreach (var t in asm.MainModule.GetTypes())
                Types.TryAdd(t.FullName, t);
            foreach (var e in asm.MainModule.ExportedTypes)
            {
                try { var r = e.Resolve(); if (r != null) Types.TryAdd(e.FullName, r); } catch { }
            }
        }
        GameAsmPath = Path.Combine(dir, "Assembly-CSharp.dll");
    }

    public TypeDefinition Find(TypeReference t)
    {
        if (t == null) return null;
        var e = t.GetElementType();
        return Types.TryGetValue(e.FullName, out var d) ? d : null;
    }

    public string Decompile(MethodDefinition m)
    {
        try
        {
            if (decompiler == null)
            {
                var settings = new DecompilerSettings { ThrowOnAssemblyResolveErrors = false };
                decompiler = new CSharpDecompiler(GameAsmPath, new UniversalAssemblyResolver(GameAsmPath, false, null), settings);
            }
            var path = m.Module.FileName;
            if (!string.Equals(Path.GetFileName(path), "Assembly-CSharp.dll", StringComparison.OrdinalIgnoreCase))
                return null;
            var h = MetadataTokens.MethodDefinitionHandle((int)m.MetadataToken.RID);
            return decompiler.DecompileAsString(h);
        }
        catch (Exception ex) { return "// decompile failed: " + ex.GetType().Name + ": " + ex.Message; }
    }
}

static class Sig
{
    public static string T(TypeReference t)
    {
        switch (t)
        {
            case null: return "?";
            case GenericParameter gp: return (gp.Type == GenericParameterType.Method ? "!!" : "!") + gp.Position;
            case RequiredModifierType r: return T(r.ElementType);
            case OptionalModifierType o: return T(o.ElementType);
            case ByReferenceType b: return T(b.ElementType) + "&";
            case PointerType p: return T(p.ElementType) + "*";
            case ArrayType a: return T(a.ElementType) + "[" + new string(',', a.Rank - 1) + "]";
            case GenericInstanceType g: return g.ElementType.FullName + "<" + string.Join(",", g.GenericArguments.Select(T)) + ">";
            default: return t.FullName;
        }
    }

    public static string Params(MethodReference m) => "(" + string.Join(",", m.Parameters.Select(p => T(p.ParameterType))) + ")";
    public static string Full(MethodReference m) =>
        T(m.ReturnType) + " " + m.Name + (m.HasGenericParameters ? "`" + m.GenericParameters.Count : "") + Params(m);

    // A readable C#-ish signature of a definition, for the page.
    public static string Show(MethodDefinition m)
    {
        var mods = new List<string>();
        if (m.IsPublic) mods.Add("public"); else if (m.IsFamily) mods.Add("protected"); else if (m.IsAssembly) mods.Add("internal"); else if (m.IsPrivate) mods.Add("private"); else if (m.IsFamilyOrAssembly) mods.Add("protected internal");
        if (m.IsStatic) mods.Add("static");
        if (m.IsAbstract) mods.Add("abstract"); else if (m.IsVirtual && !m.IsFinal) mods.Add(m.IsNewSlot ? "virtual" : "override");
        return string.Join(" ", mods) + " " + m.ReturnType.Name + " " + m.DeclaringType.Name + "." + m.Name + "(" +
               string.Join(", ", m.Parameters.Select(p => p.ParameterType.Name + " " + p.Name)) + ")";
    }
}

sealed class Lookup
{
    // Walks base types, as the runtime does when it binds a member reference.
    public static IEnumerable<TypeDefinition> Chain(Side s, TypeDefinition t)
    {
        var seen = 0;
        while (t != null && seen++ < 64)
        {
            yield return t;
            if (t.BaseType == null) yield break;
            t = s.Find(t.BaseType);
        }
    }

    public static (string status, MethodDefinition def, string note) Method(Side s, MethodReference r)
    {
        var td = s.Find(r.DeclaringType);
        if (td == null) return ("type-missing", null, null);
        var want = Sig.Full(r);
        var sameName = new List<MethodDefinition>();
        foreach (var t in Chain(s, td))
            foreach (var m in t.Methods)
                if (m.Name == r.Name)
                {
                    if (Sig.Full(m) == want) return ("ok", m, null);
                    sameName.Add(m);
                }
        if (sameName.Count > 0)
            return ("signature-differs", null, "wanted " + want + "; has " + string.Join(" | ", sameName.Select(Sig.Full)));
        return ("member-missing", null, null);
    }

    public static (string status, string note) Field(Side s, FieldReference r)
    {
        var td = s.Find(r.DeclaringType);
        if (td == null) return ("type-missing", null);
        foreach (var t in Chain(s, td))
            foreach (var f in t.Fields)
                if (f.Name == r.Name)
                    return Sig.T(f.FieldType) == Sig.T(r.FieldType) ? ("ok", null) : ("signature-differs", "wanted " + Sig.T(r.FieldType) + "; has " + Sig.T(f.FieldType));
        return ("member-missing", null);
    }

    // Harmony-style resolution by name and optional argument types. methodType: 0 normal, 1 getter, 2 setter,
    // 3 constructor, 4 static constructor, 5 enumerator, 6 async.
    public static (string status, List<MethodDefinition> defs, string note) ByName(Side s, string typeName, string name, int methodType, List<string> argTypes, bool walkBases)
    {
        if (!s.Types.TryGetValue(typeName, out var td)) return ("type-missing", new(), null);
        string mname = methodType switch { 1 => "get_" + name, 2 => "set_" + name, 3 => ".ctor", 4 => ".cctor", _ => name };
        if (mname == null) return ("no-name", new(), null);
        var found = new List<MethodDefinition>();
        foreach (var t in walkBases ? Chain(s, td) : new[] { td })
        {
            foreach (var m in t.Methods)
                if (m.Name == mname) found.Add(m);
            if (found.Count > 0) break; // Harmony takes the most derived declaration
        }
        if (found.Count == 0) return ("member-missing", found, null);
        if (argTypes != null)
        {
            var exact = found.Where(m => m.Parameters.Count == argTypes.Count &&
                m.Parameters.Select((p, i) => Strip(Sig.T(p.ParameterType)) == Strip(argTypes[i])).All(x => x)).ToList();
            if (exact.Count == 0) return ("signature-differs", new(), "wanted (" + string.Join(",", argTypes) + "); has " + string.Join(" | ", found.Select(Sig.Full)));
            return ("ok", exact, null);
        }
        if (found.Count > 1) return ("ok-overloaded", found, found.Count + " overloads, no argument types given");
        return ("ok", found, null);
    }

    static string Strip(string t) => t.TrimEnd('&');

    public static (string status, string note) FieldByName(Side s, string typeName, string name)
    {
        if (!s.Types.TryGetValue(typeName, out var td)) return ("type-missing", null);
        foreach (var t in Chain(s, td))
        {
            foreach (var f in t.Fields) if (f.Name == name) return ("ok", Sig.T(f.FieldType));
            foreach (var p in t.Properties) if (p.Name == name) return ("ok-property", Sig.T(p.PropertyType));
        }
        return ("member-missing", null);
    }
}

static class Body
{
    static readonly Regex Noise = new(@"<>c__DisplayClass\d+_\d+|<\w+>b__\d+_\d+|<\w+>d__\d+|CS\$<>8__locals\d+|<>9__\d+_\d+|\s+", RegexOptions.Compiled);

    // Raw IL (short forms kept): a transpiler that matches blt but meets blt.s finds nothing. Cached, because IL()
    // expands the short forms in place.
    static readonly Dictionary<MethodDefinition, string> raw = new();
    public static string RawIL(MethodDefinition m)
    {
        if (raw.TryGetValue(m, out var r)) return r;
        if (!m.HasBody) return raw[m] = "nobody";
        var sb = new StringBuilder();
        foreach (var ins in m.Body.Instructions)
            sb.Append(ins.OpCode.Name).Append(' ').Append(ins.Operand switch
            {
                Instruction t => "@" + m.Body.Instructions.IndexOf(t),
                MethodReference mr => Sig.T(mr.DeclaringType) + "::" + Sig.Full(mr),
                FieldReference fr => Sig.T(fr.DeclaringType) + "::" + fr.Name,
                TypeReference tr => Sig.T(tr),
                Instruction[] ts => string.Join(",", ts.Select(x => "@" + m.Body.Instructions.IndexOf(x))),
                VariableDefinition v => "V" + v.Index,
                ParameterDefinition p => "A" + p.Index,
                null => "",
                var o => o.ToString(),
            }).Append('\n');
        return raw[m] = Noise.Replace(sb.ToString(), "~");
    }

    public static string IL(MethodDefinition m)
    {
        if (!m.HasBody) return "nobody";
        RawIL(m);
        var body = m.Body;
        body.SimplifyMacros();
        var idx = new Dictionary<Instruction, int>();
        for (int i = 0; i < body.Instructions.Count; i++) idx[body.Instructions[i]] = i;
        var sb = new StringBuilder();
        foreach (var ins in body.Instructions)
        {
            sb.Append(ins.OpCode.Name).Append(' ');
            switch (ins.Operand)
            {
                case Instruction t: sb.Append('@').Append(idx[t]); break;
                case Instruction[] ts: sb.Append(string.Join(",", ts.Select(x => "@" + idx[x]))); break;
                case MethodReference mr: sb.Append(Sig.T(mr.DeclaringType)).Append("::").Append(Sig.Full(mr)); break;
                case FieldReference fr: sb.Append(Sig.T(fr.DeclaringType)).Append("::").Append(fr.Name); break;
                case TypeReference tr: sb.Append(Sig.T(tr)); break;
                case VariableDefinition v: sb.Append('V').Append(v.Index); break;
                case ParameterDefinition p: sb.Append('A').Append(p.Index); break;
                case null: break;
                default: sb.Append(ins.Operand); break;
            }
            sb.Append('\n');
        }
        return Noise.Replace(sb.ToString(), "~");
    }

    public static string CsNorm(string cs) => cs == null ? null : Noise.Replace(cs, "~");
}

record Target(string Mod, string Source, string Kind, string Type, string Name, int MethodType, List<string> ArgTypes, string Where)
{
    public List<MethodDefinition> Patches; // the class's Prefix/Postfix/Finalizer methods (attribute patches only)
}

static class Program
{
    static readonly string[] GameScopes = { "Assembly-CSharp", "Assembly-CSharp-firstpass" };
    static bool IsGame(string scope) => GameScopes.Contains(scope);
    static bool IsUnity(string scope) => scope.StartsWith("UnityEngine") || scope.StartsWith("Unity.");

    static string ScopeOf(TypeReference t)
    {
        t = t.GetElementType();
        while (t.DeclaringType != null) t = t.DeclaringType;
        return t.Scope switch { Mono.Cecil.AssemblyNameReference a => a.Name, ModuleDefinition m => m.Assembly.Name.Name, _ => t.Scope?.Name ?? "?" };
    }

    static int Main(string[] args)
    {
        string oldDir = null, newDir = null, modsFile = null, outDir = null; var refDirs = new List<string>(); string extraFile = null;
        for (int i = 0; i + 1 < args.Length; i += 2)
            switch (args[i]) { case "--old": oldDir = args[i + 1]; break; case "--new": newDir = args[i + 1]; break; case "--mods": modsFile = args[i + 1]; break; case "--out": outDir = args[i + 1]; break; case "--ref": refDirs.Add(args[i + 1]); break; case "--extra": extraFile = args[i + 1]; break; }
        if (oldDir == null || newDir == null || modsFile == null || outDir == null)
        {
            Console.Error.WriteLine("usage: GameVersionDiff --old <dir> --new <dir> --mods <file of mod DLL paths> --out <dir> [--ref <dir of 0Harmony.dll and other mod references>]... [--extra <file of Type|Method lines; Method * = every method of the type and its nested types>]");
            return 2;
        }
        Directory.CreateDirectory(Path.Combine(outDir, "bodies"));

        var oldFiles = new List<string> { "Assembly-CSharp.dll", "Assembly-CSharp-firstpass.dll" };
        oldFiles.AddRange(Directory.GetFiles(oldDir, "UnityEngine*.dll").Select(Path.GetFileName));
        var newFiles = new List<string> { "Assembly-CSharp.dll", "Assembly-CSharp-firstpass.dll", "UnityStubs.dll", "Waylith.dll", "Waylith.UnityCompat.dll" };
        newFiles.AddRange(Directory.GetFiles(newDir, "UnityEngine*.dll").Select(Path.GetFileName));
        var OLD = new Side("old", oldDir, oldFiles);
        var NEW = new Side("new", newDir, newFiles);

        var report = new Dictionary<string, object>
        {
            ["old"] = new { dir = oldDir, assemblies = OLD.Asms.Select(a => a.MainModule.FileName).ToList(), types = OLD.Types.Count },
            ["new"] = new { dir = newDir, assemblies = NEW.Asms.Select(a => a.MainModule.FileName).ToList(), types = NEW.Types.Count },
        };

        report["assembly_csharp_diff"] = AssemblyDiff(OLD, NEW);

        var targets = new List<Target>();
        var refRows = new List<Dictionary<string, object>>();
        var subclassRows = new List<Dictionary<string, object>>();
        var modErrors = new List<object>();
        foreach (var path in File.ReadAllLines(modsFile).Select(l => l.Trim()).Where(l => l.Length > 0 && !l.StartsWith("#")))
        {
            ModuleDefinition mod;
            // The mod's references resolve from the OLD game (the build it was compiled against), the --ref folders
            // (0Harmony) and the mod's own folder.
            var modResolver = new DefaultAssemblyResolver();
            foreach (var d in modResolver.GetSearchDirectories()) modResolver.RemoveSearchDirectory(d);
            modResolver.AddSearchDirectory(Path.GetDirectoryName(Path.GetFullPath(path)));
            modResolver.AddSearchDirectory(oldDir);
            foreach (var d in refDirs) modResolver.AddSearchDirectory(d);
            try { mod = ModuleDefinition.ReadModule(path, new ReaderParameters { ReadingMode = ReadingMode.Immediate, AssemblyResolver = modResolver }); }
            catch (Exception ex) { modErrors.Add(new { path, error = ex.Message }); continue; }
            var modName = mod.Assembly.Name.Name;
            CollectHarmony(mod, modName, targets);
            CollectIL(mod, modName, targets);
            CollectRefs(mod, modName, OLD, NEW, refRows);
            CollectSubclass(mod, modName, OLD, NEW, subclassRows);
        }
        report["mod_errors"] = modErrors;

        int bodyN = 0;
        var targetRows = new List<Dictionary<string, object>>();
        foreach (var t in targets)
        {
            var row = new Dictionary<string, object>
            {
                ["mod"] = t.Mod, ["source"] = t.Source, ["kind"] = t.Kind, ["type"] = t.Type, ["name"] = t.Name,
                ["methodType"] = t.MethodType, ["argTypes"] = t.ArgTypes, ["where"] = t.Where,
            };
            if (t.Type == null || (t.Name == null && t.Kind != "type" && t.MethodType < 3))
            {
                row["old"] = "unreadable"; row["new"] = "unreadable"; targetRows.Add(row); continue;
            }
            if (t.Kind == "type")
            {
                row["old"] = OLD.Types.ContainsKey(t.Type) ? "ok" : "type-missing";
                row["new"] = NEW.Types.ContainsKey(t.Type) ? "ok" : "type-missing";
                targetRows.Add(row); continue;
            }
            if (t.Kind == "field" || t.Kind == "property-or-field")
            {
                var (so, no) = Lookup.FieldByName(OLD, t.Type, t.Name);
                var (sn, nn) = Lookup.FieldByName(NEW, t.Type, t.Name);
                row["old"] = so; row["new"] = sn; row["old_type"] = no; row["new_type"] = nn;
                if (so.StartsWith("ok") && sn.StartsWith("ok") && no != nn) row["new"] = "signature-differs";
                targetRows.Add(row); continue;
            }
            bool walk = t.Kind != "declared-method";
            var (os, odefs, onote) = Lookup.ByName(OLD, t.Type, t.Name, t.MethodType, t.ArgTypes, walk);
            var (ns, ndefs, nnote) = Lookup.ByName(NEW, t.Type, t.Name, t.MethodType, t.ArgTypes, walk);
            row["old"] = os; row["new"] = ns; row["old_note"] = onote; row["new_note"] = nnote;
            row["old_sig"] = odefs.Select(Sig.Show).ToList();
            row["new_sig"] = ndefs.Select(Sig.Show).ToList();
            // Pair each old overload with the new overload of the same signature.
            var bodies = new List<object>();
            foreach (var od in odefs)
            {
                var nd = ndefs.FirstOrDefault(x => Sig.Full(x) == Sig.Full(od));
                if (nd == null) { bodies.Add(new { sig = Sig.Full(od), body = "no-new-overload-with-this-signature" }); continue; }
                var oil = Body.IL(od); var nil = Body.IL(nd);
                if (oil == nil) { bodies.Add(new { sig = Sig.Full(od), body = Body.RawIL(od) == Body.RawIL(nd) ? "same-il" : "same-il-short-forms-differ" }); continue; }
                if (od.Module.Assembly.Name.Name != "Assembly-CSharp") { bodies.Add(new { sig = Sig.Full(od), body = "engine-reimplemented" }); continue; }
                var ocs = OLD.Decompile(od); var ncs = NEW.Decompile(nd);
                if (ocs != null && Body.CsNorm(ocs) == Body.CsNorm(ncs)) { bodies.Add(new { sig = Sig.Full(od), body = "il-differs-csharp-same" }); continue; }
                var n = ++bodyN;
                File.WriteAllText(Path.Combine(outDir, "bodies", n + ".old.cs"), ocs ?? "");
                File.WriteAllText(Path.Combine(outDir, "bodies", n + ".new.cs"), ncs ?? "");
                bodies.Add(new { sig = Sig.Full(od), body = "changed", file = n });
            }
            row["bodies"] = bodies;
            if (t.Patches != null && t.Patches.Count > 0)
            {
                row["inject_old"] = odefs.SelectMany(d => Inject(OLD, d, t.Patches)).Distinct().ToList();
                row["inject_new"] = ndefs.SelectMany(d => Inject(NEW, d, t.Patches)).Distinct().ToList();
            }
            targetRows.Add(row);
        }
        // Targets that our code finds at run time (a TargetMethod that scans a type, a lambda found by name): named by
        // hand in the --extra file. Every method of each named type is paired by nested type name and signature.
        var extraRows = new List<object>();
        if (extraFile != null)
            foreach (var line in File.ReadAllLines(extraFile).Select(l => l.Trim()).Where(l => l.Length > 0 && !l.StartsWith("#")))
            {
                var parts = line.Split('|');
                if (!OLD.Types.TryGetValue(parts[0], out var ot)) { extraRows.Add(new { line, status = "type-missing-old" }); continue; }
                if (!NEW.Types.TryGetValue(parts[0], out var nt)) { extraRows.Add(new { line, status = "type-missing-new" }); continue; }
                IEnumerable<TypeDefinition> All(TypeDefinition t) => new[] { t }.Concat(t.NestedTypes.SelectMany(All));
                var newByKey = All(nt).SelectMany(x => x.Methods).GroupBy(m => m.DeclaringType.FullName.Substring(nt.FullName.Length) + "::" + Sig.Full(m)).ToDictionary(g => g.Key, g => g.First());
                foreach (var om in All(ot).SelectMany(x => x.Methods).Where(m => parts[1] == "*" || m.Name == parts[1]))
                {
                    var key = om.DeclaringType.FullName.Substring(ot.FullName.Length) + "::" + Sig.Full(om);
                    if (!newByKey.TryGetValue(key, out var nm)) { extraRows.Add(new { line, method = key, status = "missing-on-new" }); continue; }
                    string st;
                    if (Body.IL(om) == Body.IL(nm)) st = Body.RawIL(om) == Body.RawIL(nm) ? "same-il" : "same-il-short-forms-differ";
                    else
                    {
                        var ocs = OLD.Decompile(om); var ncs = NEW.Decompile(nm);
                        if (ocs != null && Body.CsNorm(ocs) == Body.CsNorm(ncs)) st = "il-differs-csharp-same";
                        else
                        {
                            var n = ++bodyN; st = "changed:" + n;
                            File.WriteAllText(Path.Combine(outDir, "bodies", n + ".old.cs"), ocs ?? "");
                            File.WriteAllText(Path.Combine(outDir, "bodies", n + ".new.cs"), ncs ?? "");
                        }
                    }
                    extraRows.Add(new { line, method = key, status = st });
                }
                foreach (var k in newByKey.Keys.Except(All(ot).SelectMany(x => x.Methods).Select(m => m.DeclaringType.FullName.Substring(ot.FullName.Length) + "::" + Sig.Full(m))))
                    if (parts[1] == "*" || k.Contains("::") && newByKey[k].Name == parts[1]) extraRows.Add(new { line, method = k, status = "added-on-new" });
            }
        report["extra"] = extraRows;
        report["targets"] = targetRows;
        report["refs"] = refRows;
        report["subclass"] = subclassRows;

        File.WriteAllText(Path.Combine(outDir, "report.json"), JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }));
        Console.WriteLine($"targets={targetRows.Count} refs={refRows.Count} subclass={subclassRows.Count} changed_bodies={bodyN} mod_errors={modErrors.Count}");
        return 0;
    }

    static object AssemblyDiff(Side o, Side n)
    {
        static bool Game(TypeDefinition t) => GameScopes.Contains(t.Module.Assembly.Name.Name);
        var oT = o.Types.Values.Where(Game).Where(t => !t.Name.StartsWith("<")).ToDictionary(t => t.FullName);
        var nT = n.Types.Values.Where(Game).Where(t => !t.Name.StartsWith("<")).ToDictionary(t => t.FullName);
        var removedTypes = oT.Keys.Where(k => !nT.ContainsKey(k)).OrderBy(k => k).ToList();
        var addedTypes = nT.Keys.Where(k => !oT.ContainsKey(k)).OrderBy(k => k).ToList();
        var removedMembers = new List<string>(); var addedMembers = new List<string>();
        int sameTypes = 0;
        foreach (var (k, ot) in oT)
        {
            if (!nT.TryGetValue(k, out var nt)) continue;
            var om = ot.Methods.Where(m => !m.Name.StartsWith("<")).Select(m => Sig.Full(m)).ToHashSet();
            var nm = nt.Methods.Where(m => !m.Name.StartsWith("<")).Select(m => Sig.Full(m)).ToHashSet();
            var of = ot.Fields.Where(f => !f.Name.StartsWith("<")).Select(f => f.Name + ":" + Sig.T(f.FieldType)).ToHashSet();
            var nf = nt.Fields.Where(f => !f.Name.StartsWith("<")).Select(f => f.Name + ":" + Sig.T(f.FieldType)).ToHashSet();
            bool same = om.SetEquals(nm) && of.SetEquals(nf) && Sig.T(ot.BaseType) == Sig.T(nt.BaseType);
            if (same) sameTypes++;
            foreach (var x in om.Except(nm)) removedMembers.Add(k + "::" + x);
            foreach (var x in nm.Except(om)) addedMembers.Add(k + "::" + x);
            foreach (var x in of.Except(nf)) removedMembers.Add(k + "::field " + x);
            foreach (var x in nf.Except(of)) addedMembers.Add(k + "::field " + x);
            if (Sig.T(ot.BaseType) != Sig.T(nt.BaseType)) removedMembers.Add(k + "::base " + Sig.T(ot.BaseType) + " -> " + Sig.T(nt.BaseType));
        }
        return new
        {
            old_types = oT.Count, new_types = nT.Count, types_with_same_members = sameTypes,
            removed_types = removedTypes, added_types = addedTypes,
            removed_or_changed_members = removedMembers.OrderBy(x => x).ToList(),
            added_members = addedMembers.OrderBy(x => x).ToList(),
        };
    }

    static void CollectHarmony(ModuleDefinition mod, string modName, List<Target> targets)
    {
        foreach (var t in mod.GetTypes())
        {
            var classAttrs = t.CustomAttributes.Where(a => a.AttributeType.FullName == "HarmonyLib.HarmonyPatch").ToList();
            var methodAttrs = t.Methods.SelectMany(m => m.CustomAttributes.Where(a => a.AttributeType.FullName == "HarmonyLib.HarmonyPatch").Select(a => (m, a))).ToList();
            if (classAttrs.Count == 0 && methodAttrs.Count == 0) continue;
            var cls = Merge(new PatchInfo(), classAttrs);
            // The kinds of patch method in the class: a transpiler reads the target's IL, so a body change matters most to it.
            var kinds = t.Methods.Select(m =>
                m.CustomAttributes.Select(a => a.AttributeType.Name).FirstOrDefault(n => n is "HarmonyPrefix" or "HarmonyPostfix" or "HarmonyTranspiler" or "HarmonyFinalizer")?.Replace("Harmony", "")
                ?? (m.Name is "Prefix" or "Postfix" or "Transpiler" or "Finalizer" ? m.Name : null)).Where(x => x != null).Distinct().OrderBy(x => x).ToList();
            var kindTag = " [" + string.Join(",", kinds) + "]";
            var patchMethods = t.Methods.Where(m =>
                m.CustomAttributes.Any(a => a.AttributeType.Name is "HarmonyPrefix" or "HarmonyPostfix" or "HarmonyFinalizer") ||
                m.Name is "Prefix" or "Postfix" or "Finalizer").ToList();
            bool hasTargetMethod = t.Methods.Any(m => m.Name is "TargetMethod" or "TargetMethods" ||
                m.CustomAttributes.Any(a => a.AttributeType.Name is "HarmonyTargetMethod" or "HarmonyTargetMethods"));
            if (methodAttrs.Count == 0)
            {
                if (hasTargetMethod && cls.Type == null) { targets.Add(new Target(modName, "harmony-attr", "dynamic", null, null, 0, null, t.FullName + kindTag + " (TargetMethod(s); its AccessTools calls are listed separately)")); continue; }
                targets.Add(new Target(modName, "harmony-attr", "method", cls.Type, cls.Name, cls.MethodType, cls.Args, t.FullName + kindTag) { Patches = patchMethods });
            }
            else
            {
                foreach (var g in methodAttrs.GroupBy(x => x.m))
                {
                    var mi = Merge(cls.Clone(), g.Select(x => x.a).ToList());
                    targets.Add(new Target(modName, "harmony-attr", "method", mi.Type, mi.Name, mi.MethodType, mi.Args, t.FullName + "." + g.Key.Name + kindTag) { Patches = patchMethods.Where(pm => pm == g.Key).ToList() });
                }
            }
        }
    }

    sealed class PatchInfo
    {
        public string Type, Name; public int MethodType; public List<string> Args;
        public PatchInfo Clone() => new() { Type = Type, Name = Name, MethodType = MethodType, Args = Args };
    }

    static PatchInfo Merge(PatchInfo p, List<CustomAttribute> attrs)
    {
        foreach (var a in attrs)
        {
            List<string> argTypes = null; List<int> argKinds = null;
            foreach (var arg in a.ConstructorArguments)
            {
                if (arg.Value is TypeReference tr) p.Type = tr.FullName;
                else if (arg.Value is string s) { if (p.Name == null || p.Type != null) p.Name = s; }
                else if (arg.Type.FullName == "HarmonyLib.MethodType") p.MethodType = Convert.ToInt32(arg.Value);
                else if (arg.Value is CustomAttributeArgument[] arr)
                {
                    if (arr.Length > 0 && arr[0].Value is TypeReference) argTypes = arr.Select(x => Sig.T((TypeReference)x.Value)).ToList();
                    else if (arg.Type.GetElementType().FullName == "HarmonyLib.ArgumentType") argKinds = arr.Select(x => Convert.ToInt32(x.Value)).ToList();
                    else if (arr.Length == 0 && arg.Type.GetElementType().FullName == "System.Type") argTypes = new List<string>();
                }
            }
            if (argTypes != null)
            {
                if (argKinds != null)
                    for (int i = 0; i < argTypes.Count && i < argKinds.Count; i++)
                        if (argKinds[i] is 1 or 2) argTypes[i] += "&"; else if (argKinds[i] == 3) argTypes[i] += "*";
                p.Args = argTypes;
            }
        }
        return p;
    }

    static readonly Dictionary<string, string> AccessKinds = new()
    {
        ["Method"] = "method", ["DeclaredMethod"] = "declared-method", ["PropertyGetter"] = "getter", ["PropertySetter"] = "setter",
        ["DeclaredPropertyGetter"] = "getter", ["DeclaredPropertySetter"] = "setter", ["Property"] = "property-or-field",
        ["DeclaredProperty"] = "property-or-field", ["Field"] = "field", ["DeclaredField"] = "field", ["FieldRefAccess"] = "field",
        ["StaticFieldRefAccess"] = "field", ["Constructor"] = "ctor", ["DeclaredConstructor"] = "ctor", ["TypeByName"] = "type",
        ["EnumeratorMoveNext"] = "method", ["Inner"] = "type", ["MethodDelegate"] = "method",
    };

    static void CollectIL(ModuleDefinition mod, string modName, List<Target> targets)
    {
        foreach (var t in mod.GetTypes())
            foreach (var m in t.Methods.Where(m => m.HasBody))
            {
                var ins = m.Body.Instructions;
                for (int i = 0; i < ins.Count; i++)
                {
                    if (ins[i].OpCode.FlowControl != FlowControl.Call || ins[i].Operand is not MethodReference call) continue;
                    var decl = call.DeclaringType.FullName;
                    string kind = null, src = null;
                    if (decl == "HarmonyLib.AccessTools" && AccessKinds.TryGetValue(call.Name, out var k)) { kind = k; src = "AccessTools." + call.Name; }
                    else if (decl == "System.Type" && call.Name is "GetMethod" or "GetField" or "GetProperty")
                    { kind = call.Name == "GetMethod" ? "method" : "property-or-field"; src = "Type." + call.Name; }
                    if (kind == null) continue;
                    var where = t.FullName + "." + m.Name;
                    // FieldRefAccess<T,F>(name) / MethodDelegate<D>(...): the type comes from a generic argument.
                    string type = null, name = null; var argTypes = (List<string>)null;
                    if (call is GenericInstanceMethod gim && call.Name is "FieldRefAccess" or "StaticFieldRefAccess" && gim.GenericArguments.Count == 2)
                        type = gim.GenericArguments[0].FullName;
                    // Walk back to the nearest ldstr; the ldtoken just before it is the declaring type.
                    int j = i - 1, strAt = -1;
                    for (; j >= 0 && j >= i - 60; j--)
                    {
                        if (ins[j].OpCode == OpCodes.Ldstr) { strAt = j; break; }
                        if (ins[j].OpCode.FlowControl == FlowControl.Call && ins[j].Operand is MethodReference c2 &&
                            (c2.DeclaringType.FullName == "HarmonyLib.AccessTools" || (c2.DeclaringType.FullName == "System.Type" && c2.Name.StartsWith("Get") && c2.Name != "GetTypeFromHandle"))) break;
                    }
                    if (strAt >= 0)
                    {
                        name = (string)ins[strAt].Operand;
                        if (kind == "ctor" ) { name = ".ctor"; }
                        // The declaring type counts only in the exact shape typeof(T) then "name"; a name or a type
                        // that comes from a variable is unreadable here, never guessed from a farther ldtoken.
                        bool reflection = src.StartsWith("Type.");
                        if (reflection && strAt < i - 4) name = null;
                        if (type == null && strAt >= 2 && ins[strAt - 1].Operand is MethodReference gt && gt.Name == "GetTypeFromHandle" &&
                            ins[strAt - 2].OpCode == OpCodes.Ldtoken && ins[strAt - 2].Operand is TypeReference tt)
                            type = tt.FullName;
                        if (reflection && type == null) name = null;
                        // Argument types: the ldtokens between the name and the call.
                        if (kind is "method" or "declared-method")
                        {
                            var toks = new List<string>(); bool arr = false;
                            for (int q = strAt + 1; q < i; q++)
                            {
                                if (ins[q].OpCode == OpCodes.Newarr) { if (arr) break; arr = true; continue; }
                                if (arr && ins[q].OpCode == OpCodes.Ldtoken && ins[q].Operand is TypeReference at)
                                {
                                    var s = Sig.T(at);
                                    if (q + 2 < i && ins[q + 2].Operand is MethodReference mk && mk.Name == "MakeByRefType") s += "&";
                                    toks.Add(s);
                                }
                            }
                            if (arr && src.StartsWith("AccessTools")) argTypes = toks;
                        }
                        if (kind == "type") { type = name; name = null; }
                        else if (type == null && name != null && name.Contains(':')) { var parts = name.Split(':'); type = parts[0]; name = parts[1]; }
                    }
                    else if (kind == "ctor" && type == null)
                    {
                        for (int q = i - 1; q >= 0 && q >= i - 30; q--)
                            if (ins[q].OpCode == OpCodes.Ldtoken && ins[q].Operand is TypeReference tt) { type = tt.FullName; break; }
                        name = ".ctor";
                    }
                    if (type != null && !(type.StartsWith("Verse") || type.StartsWith("RimWorld") || type.StartsWith("LudeonTK") || type.StartsWith("UnityEngine") || !type.Contains('.')))
                        continue; // our own types or another library: not game code
                    int mt = kind switch { "getter" => 1, "setter" => 2, "ctor" => 3, _ => 0 };
                    string k2 = kind is "getter" or "setter" or "ctor" ? "method" : kind;
                    if (kind == "ctor") name = name ?? ".ctor";
                    targets.Add(new Target(modName, src, k2, type, kind == "ctor" ? null : name, mt, argTypes, where));
                }
            }
    }

    static void CollectRefs(ModuleDefinition mod, string modName, Side o, Side n, List<Dictionary<string, object>> rows)
    {
        foreach (var tr in mod.GetTypeReferences())
        {
            var scope = ScopeOf(tr);
            if (!IsGame(scope) && !IsUnity(scope)) continue;
            rows.Add(new()
            {
                ["mod"] = modName, ["what"] = "type", ["scope"] = scope, ["type"] = tr.FullName, ["member"] = null,
                ["old"] = o.Find(tr) != null ? "ok" : "type-missing", ["new"] = n.Find(tr) != null ? "ok" : "type-missing",
            });
        }
        foreach (var mr in mod.GetMemberReferences())
        {
            if (mr.DeclaringType is ArrayType) continue; // T[,]::Get/Set/.ctor: made by the runtime, in no assembly
            var scope = ScopeOf(mr.DeclaringType);
            if (!IsGame(scope) && !IsUnity(scope)) continue;
            var row = new Dictionary<string, object> { ["mod"] = modName, ["scope"] = scope, ["type"] = mr.DeclaringType.GetElementType().FullName };
            if (mr is MethodReference m)
            {
                row["what"] = "method"; row["member"] = Sig.Full(m);
                var (so, _, ono) = Lookup.Method(o, m); var (sn, nd, nno) = Lookup.Method(n, m);
                row["old"] = so; row["new"] = sn; row["old_note"] = ono; row["new_note"] = nno;
                if (nd != null && IsUnity(scope)) row["new_body"] = StubBody(nd);
            }
            else if (mr is FieldReference f)
            {
                row["what"] = "field"; row["member"] = f.Name + ":" + Sig.T(f.FieldType);
                var (so, ono) = Lookup.Field(o, f); var (sn, nno) = Lookup.Field(n, f);
                row["old"] = so; row["new"] = sn; row["old_note"] = ono; row["new_note"] = nno;
            }
            else continue;
            rows.Add(row);
        }
    }

    static TypeDefinition SafeResolve(TypeReference t)
    {
        try { return t.Resolve(); } catch { return null; }
    }

    // Harmony's injected arguments, checked against one target: __instance must be the target's type or a base of it,
    // __result the target's return type (object passes with a note), ___name a field of the target's type chain, and
    // any other name (not __-special) a parameter name of the target. Returns one line per problem.
    static readonly HashSet<string> Special = new() { "__state", "__args", "__originalMethod", "__runOriginal", "__exception", "__instance", "__result", "__resultRef" };
    static IEnumerable<string> Inject(Side s, MethodDefinition target, List<MethodDefinition> patches)
    {
        var declChain = Lookup.Chain(s, target.DeclaringType).ToList();
        foreach (var pm in patches)
            foreach (var p in pm.Parameters)
            {
                // A pass-through postfix takes the result as its first parameter, under any name, and returns it.
                if (p.Index == 0 && pm.ReturnType.FullName != "System.Void" && Sig.T(pm.ReturnType) == Sig.T(p.ParameterType)) continue;
                var pt = p.ParameterType is ByReferenceType br ? br.ElementType : p.ParameterType;
                string where = pm.DeclaringType.Name + "." + pm.Name + " " + p.Name;
                if (p.Name == "__instance")
                {
                    if (target.IsStatic) yield return where + ": target is static";
                    else if (pt.FullName != "System.Object" && !declChain.Any(d => d.FullName == pt.GetElementType().FullName) &&
                             !declChain.Any(d => d.Interfaces.Any(i => i.InterfaceType.FullName == pt.FullName)))
                        yield return where + ": type " + pt.FullName + " is not " + target.DeclaringType.FullName + " or a base";
                }
                else if (p.Name == "__result")
                {
                    var rt = target.ReturnType;
                    if (rt.FullName == "System.Void") yield return where + ": target returns void";
                    else if (pt.FullName == "System.Object") { if (rt.IsValueType) yield return where + ": object for value type " + rt.FullName + " (boxing; Harmony 3 type check)"; }
                    else if (Sig.T(pt) != Sig.T(rt)) yield return where + ": type " + Sig.T(pt) + ", target returns " + Sig.T(rt);
                }
                else if (p.Name.StartsWith("___"))
                {
                    var f = p.Name.Substring(3);
                    if (!declChain.Any(d => d.Fields.Any(x => x.Name == f))) yield return where + ": no field " + f + " on " + target.DeclaringType.FullName;
                }
                else if (Special.Contains(p.Name) || System.Text.RegularExpressions.Regex.IsMatch(p.Name, @"^__\d+$")) { }
                else if (!target.Parameters.Any(x => x.Name == p.Name))
                    yield return where + ": no parameter named " + p.Name + " (target has " + string.Join(",", target.Parameters.Select(x => x.Name)) + ")";
            }
    }

    // What a 1.7 Unity stub does: "throws" when its body only throws NotImplemented/NotSupported/PlatformNotSupported,
    // "empty" when it only returns (a void with no work), "abstract-or-extern" when it has no IL body,
    // "stub-logs-returns-default" when it only logs through StubWarner and returns a default, "implemented-with-stub-warning"
    // when a longer body calls StubWarner on some path (a partial stub), else "implemented".
    // Only the stub's own body is read: a call it forwards into Waylith is not followed.
    static string StubBody(MethodDefinition m)
    {
        if (!m.HasBody) return "abstract-or-extern";
        var ins = m.Body.Instructions.Where(i => i.OpCode != OpCodes.Nop).ToList();
        if (ins.Count == 1 && ins[0].OpCode == OpCodes.Ret) return "empty";
        if (ins.Count <= 4 && ins.Any(i => i.OpCode == OpCodes.Throw) && ins.Any(i => i.OpCode == OpCodes.Newobj && i.Operand is MethodReference c &&
            c.DeclaringType.Name is "NotImplementedException" or "NotSupportedException" or "PlatformNotSupportedException")) return "throws";
        // A partial stub logs through StubWarner.LogStub on the paths that it does not implement.
        if (ins.Any(i => i.Operand is MethodReference c && c.DeclaringType.Name == "StubWarner"))
            // LogStub(name, file, line) then return a default: about 6 instructions. A longer body does work on its
            // other paths.
            return ins.Count <= 8 ? "stub-logs-returns-default" : "implemented-with-stub-warning";
        return "implemented";
    }

    static void CollectSubclass(ModuleDefinition mod, string modName, Side o, Side n, List<Dictionary<string, object>> rows)
    {
        foreach (var t in mod.GetTypes())
        {
            if (t.BaseType == null) continue;
            // The first game type in the base chain (our own intermediate classes are walked through).
            TypeReference gameBase = null; var cur = t; int guard = 0;
            var ourChain = new List<TypeDefinition>();
            while (cur != null && guard++ < 32)
            {
                ourChain.Add(cur);
                if (cur.BaseType == null) break;
                var sc = ScopeOf(cur.BaseType);
                if (IsGame(sc) || IsUnity(sc)) { gameBase = cur.BaseType; break; }
                cur = cur.BaseType is TypeDefinition d ? d : SafeResolve(cur.BaseType); // another mod's base type: not resolvable, stop
            }
            var ifaces = t.Interfaces.Select(i => i.InterfaceType).Where(i => IsGame(ScopeOf(i))).ToList();
            if (gameBase == null && ifaces.Count == 0) continue;
            var row = new Dictionary<string, object> { ["mod"] = modName, ["type"] = t.FullName, ["base"] = gameBase == null ? null : Sig.T(gameBase) };
            var issues = new List<string>();
            var overrides = new List<object>();
            if (gameBase != null)
            {
                var ob = o.Find(gameBase); var nb = n.Find(gameBase);
                row["base_old"] = ob != null ? "ok" : "type-missing"; row["base_new"] = nb != null ? "ok" : "type-missing";
                if (ob != null && nb != null && ourChain[^1] == t)
                {
                    foreach (var m in t.Methods.Where(m => m.IsVirtual && !m.IsNewSlot))
                    {
                        string want = Sig.Full(m);
                        MethodDefinition baseOld = Lookup.Chain(o, ob).SelectMany(x => x.Methods).FirstOrDefault(x => x.Name == m.Name && Sig.Full(x) == want);
                        MethodDefinition baseNew = Lookup.Chain(n, nb).SelectMany(x => x.Methods).FirstOrDefault(x => x.Name == m.Name && Sig.Full(x) == want);
                        if (baseOld == null) continue; // an override of an interface or object member
                        string st = baseNew == null ? "base-method-missing" : "ok";
                        string body = "n/a";
                        if (baseNew != null)
                        {
                            body = Body.IL(baseOld) == Body.IL(baseNew) ? "same-il" :
                                (Body.CsNorm(o.Decompile(baseOld)) == Body.CsNorm(n.Decompile(baseNew)) ? "il-differs-csharp-same" : "changed");
                        }
                        overrides.Add(new { method = Sig.Full(m), base_declared_in = baseOld.DeclaringType.FullName, @new = st, base_body = body });
                        if (st != "ok") issues.Add("override " + m.Name + ": " + st);
                    }
                    // Abstract members of the new base chain that our chain does not implement: a TypeLoadException.
                    if (!t.IsAbstract)
                    {
                        var implemented = ourChain.SelectMany(x => x.Methods).Select(x => x.Name + Sig.Params(x)).ToHashSet();
                        foreach (var bt in Lookup.Chain(n, nb))
                            foreach (var am in bt.Methods.Where(x => x.IsAbstract))
                            {
                                var key = am.Name + Sig.Params(am);
                                bool impl = implemented.Contains(key) || Lookup.Chain(n, nb).SelectMany(x => x.Methods).Any(x => !x.IsAbstract && x.Name == am.Name && Sig.Params(x) == Sig.Params(am));
                                if (!impl) issues.Add("abstract not implemented on new: " + bt.Name + "." + am.Name + Sig.Params(am));
                            }
                    }
                }
            }
            foreach (var it in ifaces)
            {
                var ni = n.Find(it);
                if (ni == null) { issues.Add("interface missing on new: " + it.FullName); continue; }
                var oi = o.Find(it);
                if (oi == null) continue;
                var added = ni.Methods.Where(x => x.IsAbstract).Select(x => x.Name + Sig.Params(x)).Except(oi.Methods.Select(x => x.Name + Sig.Params(x))).ToList();
                foreach (var a in added) issues.Add("interface " + it.Name + " gained abstract member " + a);
            }
            row["overrides"] = overrides; row["issues"] = issues;
            rows.Add(row);
        }
    }
}
