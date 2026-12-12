// JawaBenchRenderCore.cs - how jawa/comp_read, jawa/map_comp_read and jawa/thing_read write a value as text. PURE (no Verse, no
// Unity): the game's own types (a Def, a Thing, a cell) come in through the `leaf` callback. Compiled into
// bridgetools/RenderCoreSelfTest as well, so a `using Verse;` here breaks that build.
//
// Item RIMMANDRAKE_READ_SHOCK_CELLS_INTO_FALLEN_WIRE_LOOK (2026-12-12): a live judge of GimmeSomeSlack's
// sc_fallen_wire_curve_look could not look, because no read-only read reached the map component's 38 shock cells (a collection
// cut at 12 entries) or the points of the drawn fallen wires (a list of objects inside a dictionary, rendered as type names).
// The default (limit 12, depth 1) writes exactly what these tools wrote before. A caller that asks for more gets whole
// collections and the fields of nested objects, and the Cut record names every collection the limit cut.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Reflection;
using System.Text;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchRenderCore
    {
        /// <summary>The entries written of one collection by default (the tools' reply before 2026-12-12).</summary>
        internal const int DefaultLimit = 12;
        /// <summary>LIMIT (depth, 4). Danger: each level of a nested read multiplies the reply, and a reply that carries a map's
        /// object graph stalls the bridge on the game's main thread (inspect_string's note: a whole-map read is how the bridge
        /// livelocks the game). Evidence of the need: GimmeSomeSlack's drawn fallen wires sit four levels down (dictionary,
        /// list of lays, the lay's fields, its list of points), 2026-12-12.</summary>
        internal const int MaxDepth = 4;

        /// <summary>Whether a render left entries out.</summary>
        internal sealed class Cut
        {
            public bool Any;
        }

        /// <summary>-> why `limit` and `depth` cannot be used, or null.</summary>
        internal static string Refusal(int limit, int depth)
        {
            if (limit < 1) return "limit must be 1 or more (entries of each collection), got " + limit + ".";
            if (depth < 1 || depth > MaxDepth) return "depth must be 1 to " + MaxDepth + " (levels of nested collections and objects), got " + depth + ".";
            return null;
        }

        /// <summary>`v` as text. depth: the level of `v` (0 for a member's value). maxDepth 1 writes a collection's entries by
        /// their ToString; more writes nested collections, a key/value pair as "key => value", and an object whose type has no
        /// ToString of its own as "{field=value, ...}" of its instance fields (no getter runs). A collection longer than
        /// `limit` is written to `limit` entries with " (N total)" after it, and cut.Any is set.</summary>
        internal static string Render(object v, int depth, int limit, int maxDepth, Func<object, string> leaf, Cut cut)
        {
            if (v == null) return "null";
            if (v is string s) return s;
            Type t = v.GetType();
            if (t.IsPrimitive || t.IsEnum || v is decimal) return Convert.ToString(v, CultureInfo.InvariantCulture);
            string l = leaf?.Invoke(v);
            if (l != null) return l;
            if (depth < maxDepth)
            {
                if (maxDepth > 1 && t.IsGenericType && t.GetGenericTypeDefinition() == typeof(KeyValuePair<,>))
                    return Render(t.GetProperty("Key").GetValue(v, null), depth, limit, maxDepth, leaf, cut) + " => " +
                           Render(t.GetProperty("Value").GetValue(v, null), depth, limit, maxDepth, leaf, cut);
                if (maxDepth > 1 && v is DictionaryEntry de)
                    return Render(de.Key, depth, limit, maxDepth, leaf, cut) + " => " + Render(de.Value, depth, limit, maxDepth, leaf, cut);
                if (v is IEnumerable en)
                {
                    var parts = new List<string>();
                    int n = 0;
                    foreach (object o in en) { if (n++ < limit) parts.Add(Render(o, depth + 1, limit, maxDepth, leaf, cut)); }
                    if (n > limit && cut != null) cut.Any = true;
                    return "[" + string.Join(", ", parts) + "]" + (n > limit ? " (" + n + " total)" : "");
                }
                if (maxDepth > 1 && !OwnToString(t)) return Fields(v, t, depth, limit, maxDepth, leaf, cut);
            }
            return v.ToString();
        }

        internal static PropertyInfo FindReadableProperty(Type type, string name)
        {
            const BindingFlags flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;
            for (; type != null; type = type.BaseType)
                foreach (PropertyInfo property in type.GetProperties(flags))
                    if (property.Name == name && property.CanRead && property.GetIndexParameters().Length == 0)
                        return property;
            return null;
        }

        static bool OwnToString(Type t)
        {
            MethodInfo m = t.GetMethod("ToString", Type.EmptyTypes);
            return m != null && m.DeclaringType != typeof(object) && m.DeclaringType != typeof(ValueType);
        }

        static string Fields(object v, Type t, int depth, int limit, int maxDepth, Func<object, string> leaf, Cut cut)
        {
            const BindingFlags F = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;
            var sb = new StringBuilder("{");
            var seen = new HashSet<string>();
            for (Type tt = t; tt != null && tt != typeof(object) && tt != typeof(ValueType); tt = tt.BaseType)
                foreach (FieldInfo fi in tt.GetFields(F))
                {
                    string name = seen.Add(fi.Name) ? fi.Name : tt.FullName + "." + fi.Name;
                    if (sb.Length > 1) sb.Append(", ");
                    string text;
                    try { text = Render(fi.GetValue(v), depth + 1, limit, maxDepth, leaf, cut); }
                    catch (Exception e) { text = "ERR " + e.GetType().Name; }
                    sb.Append(name).Append('=').Append(text);
                }
            return sb.Append('}').ToString();
        }
    }
}
