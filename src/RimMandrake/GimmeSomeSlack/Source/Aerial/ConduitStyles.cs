// Verse-free (the SelfTest compiles this file): the per-build style rules of STAGE 2, conduit runs
// (design/RimMandrake/messyconduit_style_per_build_design.md section 2, owner decisions 2026-10-04).
using System;
using System.Collections.Generic;
using System.Linq;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>
    /// Stage 2: a RUN is a connected group of conduit cells, power switches and the poles / wall brackets wired into them
    /// (same cell or a cardinal neighbour), together with the overhead spans between those anchors. One run, one style.
    /// The style is stored on every member in the engine's own style field (ThingStyleDefs in Defs/Aerial/RM_ConduitStyles.xml,
    /// "markers" with no graphic for conduit); the run itself is never stored, it is worked out from the map.
    ///
    /// Owner decisions 2026-10-04: a piece bridging two runs -> the run with the MOST conduit cells wins and the smaller
    /// run is repainted, tie -> the older run (lowest member thing id); a free "Restyle this run" repaints a whole run;
    /// the Modern cord colour is picked per run in the build menu: one entry per colour, "multicolour" (one random colour
    /// per run, the look the old Mixed setting drew) and "random mix" (a MIXTURE of colours inside the run). Card
    /// CORD_COLOUR_PER_PIECE_1: the colour is stored per cord piece (the conduit cell's style def carries it; a mix run's
    /// cells carry the Mix marker; each cord piece of it, node to node, is one colour, varying piece to piece -- round 5),
    /// a merge keeps the larger run's.
    /// </summary>
    public static class ConduitStyles
    {
        /// <summary>Conduit defs styled in stage 2 (WaterproofConduit inherits the comp from PowerConduit).</summary>
        public static readonly string[] ConduitDefs = { "PowerConduit", "WaterproofConduit" };
        public static readonly string[] SwitchDefs = { "PowerSwitch" };
        /// <summary>GSS 0.4.0 (bar shock_floor_laid_like_floor): shock floor adopts its run's look across all four looks.</summary>
        public static readonly string[] ShockFloorDefs = { ShockFloorRule.DefName };
        /// <summary>Styled by the same picker (4 looks, build menu, copy, Frame guard) but NOT a run member: a lamp is a
        /// machine, and machines end a run (design 2.1), so a lamp keeps its own picked look (art round 5, 2026-10-04).
        /// 0.2.0 (bar wall_lamp_takes_looks, T_WALL_LAMP_LOOKS_OFFLINE): the vanilla wall lamp takes the looks as the standing
        /// lamp does; every lamp rule here and in RM_MapComponent_ConduitRuns reads this list, never a def name.
        /// The vanilla Battery joins this list by the owner's order of 2026-11-24 ("the battery takes the four looks and follows its
        /// run, as the standing lamp does"): it is styled, restyled and follows its run by every lamp rule; only the words differ.</summary>
        public static readonly string[] LampDefs = { "StandingLamp", "WallLamp", "Battery" };
        public const string BatteryDef = "Battery";

        /// <summary>"1 piece" / "8 pieces": a count with its noun (the reach menu said "1 lamps", polish 2026-11-22).</summary>
        public static string Count(int n, string one, string many) => n + " " + (n == 1 ? one : many);

        /// <summary>The lamps and batteries a reach repaints, as the tail of a menu line: ", 1 lamp", ", 2 lamps, 1 battery", or nothing.</summary>
        public static string FixtureCount(int lamps, int batteries) =>
            (lamps > 0 ? ", " + Count(lamps, "lamp", "lamps") : "") + (batteries > 0 ? ", " + Count(batteries, "battery", "batteries") : "");

        /// <summary>Is menu entry <paramref name="key"/> the look the reach wears now (its "(current)" mark)? <paramref name="look"/> and
        /// <paramref name="colour"/>: the one look every piece of the reach draws (colour only for Modern conduit that stores one);
        /// a mixed-look reach, or one with no look read, marks nothing.</summary>
        public static bool IsCurrentKey(string key, string look, string colour, bool mixed) =>
            !mixed && look != null && key == Key(look, colour);

        /// <summary>Modern (extension cord) colours, in CordMaterials' strand order.</summary>
        public static readonly string[] Colours = { "Orange", "Green", "Brown", "Yellow", "Blue" };
        /// <summary>Industrial (Star Wars) cable kinds, in CordMaterials' strand order; picked per cord net (weights 6/2/2).</summary>
        public static readonly string[] IndustrialKinds = { "BlackRubber", "CorrugatedSteel", "CoiledBlack" };
        private static readonly int[] IndustrialWeights = { 6, 2, 2 };

        /// <summary>A mix run: the cells carry this marker; each cord piece of it gets one colour (MixPieceColours; a hash of the
        /// cell position, MixCellColour, is only the fallback).</summary>
        public const string Mix = "Mix";
        /// <summary>Menu-only: "one colour per run" (the old Mixed setting). It never reaches a building: the getter
        /// resolves it to a concrete colour and the adopt rule makes the run uniform.</summary>
        public const string Multi = "Multi";

        public static bool IsConduitDef(string d) => d != null && Array.IndexOf(ConduitDefs, d) >= 0;
        public static bool IsSwitchDef(string d) => d != null && Array.IndexOf(SwitchDefs, d) >= 0;
        public static bool IsShockFloorDef(string d) => d != null && Array.IndexOf(ShockFloorDefs, d) >= 0;
        public static bool IsLampDef(string d) => d != null && Array.IndexOf(LampDefs, d) >= 0;

        /// <summary>Is a def a RUN MEMBER (restyled by "All connected", carries the run's look): the overhead anchors
        /// (AerialStyles.StyledDefs: masts, lamp masts, wall brackets), and the conduit, switch and shock-floor defs that carry the style
        /// field (<paramref name="stylable"/>). A lamp is styled but never a member: a machine ends a run (design 2.1). Another
        /// mod's thing (a FlowWorks pipe pole, a pipe) is never one: each mod restyles only its own (owner 2026-11-22).
        /// ConduitStylePicker builds its member set from this (bar restyle_whole_line, T_LINE_RESTYLE_OFFLINE).</summary>
        public static bool IsRunMemberDef(string defName, bool stylable) =>
            defName != null && (Array.IndexOf(AerialStyles.StyledDefs, defName) >= 0 || (stylable && (IsConduitDef(defName) || IsSwitchDef(defName) || IsShockFloorDef(defName))));

        /// <summary>GPT pre-release D8: a conduit GSS draws as cords that is not ours (another mod's conduit with no style
        /// field) BRIDGES: the flood walks through it, but it is never a member.</summary>
        public static bool IsBridge(bool ours, bool drawnAsCord) => !ours && drawnAsCord;

        /// <summary>The power-tap clamp's art in a look (texture path under the mod): Scrapper, an unknown look or none =
        /// the root Aerial/TapClamp; the others Aerial/Styles/&lt;Look&gt;/TapClamp.</summary>
        public static string TapClampPath(string aerialDir, string look) =>
            look == null || look == "Scrapper" || !AerialStyles.IsLook(look) ? aerialDir + "TapClamp" : aerialDir + "Styles/" + look + "/TapClamp";

        /// <summary>The clamp's look = the look of the thing it bites (the tapped run's stored look); a tapped thing with no
        /// stored look (legacy, hidden conduit, no victim) = the default look, the same legacy rule as every run member.</summary>
        public static string TapLook(string victimRawLook, string defaultLook) => AerialStyles.IsLook(victimRawLook) ? victimRawLook : defaultLook;
        public static bool IsColour(string c) => c != null && Array.IndexOf(Colours, c) >= 0;

        // ------------------------------------------------------------------ look menus and their icons
        /// <summary>The menu keys of a look menu: the looks, plus, for conduit, the Modern colour choices (Mix, Multi = one random
        /// colour per run, then each colour). ConduitStylePicker.MenuKeys is this.</summary>
        public static List<string> MenuKeys(bool conduit)
        {
            var l = new List<string>();
            foreach (string look in AerialStyles.Looks)
            {
                if (look != "Modern" || !conduit) { l.Add(look); continue; }
                l.Add(Key("Modern", Mix));
                l.Add(Key("Modern", Multi));
                foreach (string c in Colours) l.Add(Key("Modern", c));
            }
            return l;
        }

        /// <summary>Where the look icons are, under the mod's Textures/ (one picture per look, 256 square; the same picture
        /// every RimMandrake mod with these looks ships at RimMandrake/&lt;Mod&gt;/UI/Looks/&lt;Look&gt;:
        /// design/specs/2026-11-20-vanilla-electrical-art-home/commissions.md).</summary>
        public const string LookIconDir = "RimMandrake/GimmeSomeSlack/UI/Looks/";

        /// <summary>0.2.0 (bar look_menu_icons, his walk 2026-11-20): the icon of a look-menu entry is its LOOK's icon, for
        /// every entry of the build menu's look choice and of the Restyle menus; a Modern colour choice (a colour, Mix,
        /// Multi) shows the Modern icon and names its colour in the label. Null for a key that is no look (an entry like
        /// "Match its cable run").</summary>
        public static string LookIconPath(string key)
        {
            if (key == Key("Modern", Multi)) return LookIconDir + "Modern";
            return TryParseKey(key, out string look, out _) ? LookIconDir + look : null;
        }

        // ------------------------------------------------------------------ naming
        /// <summary>A style key is "Look" or, for Modern conduit, "Modern_Colour" / "Modern_Mix".</summary>
        public static string Key(string look, string colour) => colour == null ? look : look + "_" + colour;

        /// <summary>The ThingStyleDef defName: "PowerConduit_Industrial", "PowerConduit_Modern_Orange", "PowerSwitch_Modern".</summary>
        public static string StyleDefName(string def, string look, string colour = null) => def + "_" + Key(look, colour);

        /// <summary>Every style key a def carries: 4 looks for a switch; for conduit also the 5 colours and Mix
        /// ("Modern" alone = a Modern run whose colour was never stored: drawn like legacy, by the default colour mode).</summary>
        public static List<string> KeysFor(string def)
        {
            var l = new List<string>();
            foreach (string look in AerialStyles.Looks)
            {
                l.Add(look);
                if (look == "Modern" && IsConduitDef(def))
                {
                    foreach (string c in Colours) l.Add(Key(look, c));
                    l.Add(Key(look, Mix));
                }
            }
            return l;
        }

        public static IEnumerable<string> AllStyleDefNames()
        {
            foreach (string d in ConduitDefs) foreach (string k in KeysFor(d)) yield return d + "_" + k;
            foreach (string d in SwitchDefs) foreach (string k in KeysFor(d)) yield return d + "_" + k;
            foreach (string d in LampDefs) foreach (string k in KeysFor(d)) yield return d + "_" + k;
        }

        /// <summary>Split a key into look and colour (colour null for a plain look). False for anything not a key.</summary>
        public static bool TryParseKey(string key, out string look, out string colour)
        {
            look = null; colour = null;
            if (string.IsNullOrEmpty(key)) return false;
            if (AerialStyles.IsLook(key)) { look = key; return true; }
            int i = key.IndexOf('_');
            if (i <= 0) return false;
            string l = key.Substring(0, i), c = key.Substring(i + 1);
            if (l != "Modern" || !(IsColour(c) || c == Mix)) return false;
            look = l; colour = c;
            return true;
        }

        /// <summary>Parse one of OUR style defNames back to (def, look, colour). False for any other name.</summary>
        public static bool TryParseStyleDefName(string name, out string def, out string look, out string colour)
        {
            def = look = colour = null;
            if (string.IsNullOrEmpty(name)) return false;
            foreach (string d in ConduitDefs) if (TryDef(name, d, ref def, ref look, ref colour)) return true;
            foreach (string d in SwitchDefs) if (TryDef(name, d, ref def, ref look, ref colour)) return true;
            foreach (string d in ShockFloorDefs) if (TryDef(name, d, ref def, ref look, ref colour)) return true;
            foreach (string d in LampDefs) if (TryDef(name, d, ref def, ref look, ref colour)) return true;
            return false;
        }

        private static bool TryDef(string name, string d, ref string def, ref string look, ref string colour)
        {
            if (!name.StartsWith(d + "_", StringComparison.Ordinal)) return false;
            string key = name.Substring(d.Length + 1);
            if (!TryParseKey(key, out string l, out string c) || !KeysFor(d).Contains(key)) return false;
            def = d; look = l; colour = c;
            return true;
        }

        // ------------------------------------------------------------------ runs (pure graph)
        /// <summary>Connected components over the given ids, flood-filled through nbrs (ids not in the set are ignored).
        /// Deterministic: components are ordered by their smallest id, members ascending.</summary>
        public static List<List<int>> Components(IEnumerable<int> ids, Func<int, IEnumerable<int>> nbrs)
        {
            var set = new HashSet<int>(ids);
            var seen = new HashSet<int>();
            var res = new List<List<int>>();
            var order = new List<int>(set);
            order.Sort();
            foreach (int s in order)
            {
                if (seen.Contains(s)) continue;
                var comp = new List<int>();
                var stack = new Stack<int>();
                stack.Push(s);
                seen.Add(s);
                while (stack.Count > 0)
                {
                    int x = stack.Pop();
                    comp.Add(x);
                    foreach (int n in nbrs(x))
                        if (set.Contains(n) && seen.Add(n)) stack.Push(n);
                }
                comp.Sort();
                res.Add(comp);
            }
            return res;
        }

        /// <summary>The map run flood, separated from Verse for offline checks.
        /// A cut activates link-check semantics: the current and later queued spans
        /// are hidden, while touching connections remain traversable.</summary>
        public static List<T> RunMembers<T>(
            T seed,
            Func<T, IEnumerable<T>> Neighbours,
            HashSet<T> exclude,
            T cutA,
            T cutB,
            Func<T, T, bool> Touching,
            IEnumerable<(T, T)> pendingLinks,
            Func<T, bool> isBridgeConduit,
            Comparison<T> compare,
            Action visit = null) where T : class
        {
            bool IsPendingSpan(T a, T b)
            {
                foreach ((T p, T q) in pendingLinks)
                    if ((p == a && q == b) || (p == b && q == a)) return true;
                return false;
            }

            var seen = new HashSet<T> { seed };
            var stack = new Stack<T>();
            stack.Push(seed);
            var res = new List<T>();
            while (stack.Count > 0)
            {
                T x = stack.Pop();
                visit?.Invoke();
                if (x == seed || !isBridgeConduit(x)) res.Add(x);
                foreach (T n in Neighbours(x))
                {
                    if (exclude != null && exclude.Contains(n)) continue;
                    if (cutA != null && ((x == cutA && n == cutB) || (x == cutB && n == cutA)) && !Touching(x, n)) continue;
                    // Later queued spans cannot provide an alternate route.
                    if (cutA != null && IsPendingSpan(x, n) && !Touching(x, n)) continue;
                    if (seen.Add(n)) stack.Push(n);
                }
            }
            res.Sort(compare);
            return res;
        }

        /// <summary>The run graph's neighbour rule (RM_MapComponent_ConduitRuns.Neighbours is this over the map; bar
        /// restyle_whole_line, T_LINE_RESTYLE_OFFLINE): the things that join a run (<paramref name="joins"/>: a member or a
        /// bridge conduit) in t's own cells or a cardinal neighbour of them (power nets join cardinally), then the partners of
        /// t's overhead spans that are UP (GPT read A15: never across a cut span) and on the map. No power state, switch
        /// position or faction is read: a run is the drawn line. Cell order: t's cells, then each cell's N, E, S, W (Verse
        /// GenAdj.CardinalDirections), each cell once.</summary>
        public static IEnumerable<T> RunNeighbours<T>(
            T t,
            IEnumerable<(int x, int z)> occupied,
            Func<(int x, int z), bool> inBounds,
            Func<(int x, int z), IList<T>> thingsAt,
            Func<T, bool> joins,
            IEnumerable<(T other, bool up)> spans) where T : class
        {
            var own = new List<(int x, int z)>(occupied);
            var cells = new HashSet<(int x, int z)>(own);
            foreach ((int x, int z) in own)
            {
                cells.Add((x, z + 1)); cells.Add((x + 1, z)); cells.Add((x, z - 1)); cells.Add((x - 1, z));
            }
            foreach ((int x, int z) c in cells)
            {
                if (!inBounds(c)) continue;
                IList<T> l = thingsAt(c);
                for (int i = 0; i < l.Count; i++)
                    if (l[i] != t && joins(l[i])) yield return l[i];
            }
            if (spans != null)
                foreach ((T other, bool up) in spans)
                    if (up && other != null) yield return other;
        }

        /// <summary>The floor lamps hooked to a run (RM_MapComponent_ConduitRuns.LampsOf is this over the map): a lamp's power
        /// connection decides when it has one (<see cref="LampHooked"/>); a lamp with none falls back to standing on or
        /// cardinally beside a member cell. A lamp wired to another mod's conduit that the run's flood walks through (a bridge:
        /// <paramref name="bridgesBeside"/> gives the bridges beside a piece) is on the line's power too, so it is hooked
        /// (T_LINE_RESTYLE_OFFLINE: "the lamps hooked to the line"). <paramref name="lamps"/> in any order; the result is sorted by
        /// <paramref name="compare"/>.</summary>
        public static List<T> LampsHookedTo<T>(
            IList<T> run,
            IEnumerable<T> lamps,
            Func<T, IEnumerable<(int x, int z)>> cellsOf,
            Func<T, T> connectionOf,
            Comparison<T> compare,
            Func<T, IEnumerable<T>> bridgesBeside = null) where T : class
        {
            var set = new HashSet<T>(run);
            var wired = new HashSet<T>(run);                     // the run and the bridges its flood walks
            if (bridgesBeside != null)
            {
                var todo = new Queue<T>(run);
                while (todo.Count > 0) foreach (T b in bridgesBeside(todo.Dequeue())) if (b != null && wired.Add(b)) todo.Enqueue(b);
            }
            var cells = new HashSet<(int x, int z)>();
            foreach (T m in run) foreach ((int x, int z) c in cellsOf(m)) cells.Add(c);
            var o = new List<T>();
            foreach (T l in lamps)
            {
                T parent = connectionOf(l);
                bool touches = false;
                if (parent == null)
                    foreach ((int x, int z) in cellsOf(l))
                        if (cells.Contains((x, z)) || cells.Contains((x, z + 1)) || cells.Contains((x + 1, z)) || cells.Contains((x, z - 1)) || cells.Contains((x - 1, z)))
                        { touches = true; break; }
                if (LampHooked(parent != null, parent != null && wired.Contains(parent), touches)) o.Add(l);
            }
            o.Sort(compare);
            return o;
        }

        /// <summary>One run as the rules see it.</summary>
        public sealed class Run
        {
            /// <summary>Number of conduit cells (the owner's "area"; switches and poles do not count).</summary>
            public int Area;
            /// <summary>Its oldest member's thing id (the tie-break: older wins).</summary>
            public int Oldest;
            /// <summary>Its look; null = legacy (no member stores a style).</summary>
            public string Look;
            /// <summary>Its Modern colour mode over its conduit cells: a colour (uniform), Mix, or null (never stored).</summary>
            public string Colour;
            /// <summary>0.1.1 (design 2.5): its members draw more than one look, or its Modern conduit more than one colour
            /// choice (<see cref="LookSet"/>). A mixed run is never repainted by a join.</summary>
            public bool Mixed;
            /// <summary>0.1.1: the member of this run that a new piece touches (<see cref="LocalPick"/>; Area 1 = conduit),
            /// set only when the run is mixed; a new piece built onto a mixed run takes this member's look.</summary>
            public Run Touch;
            public object Tag;
        }

        /// <summary>0.1.1 (design 2.5): the looks a run's members DRAW (a member storing no look draws the default) and the
        /// colour choices its Modern conduit draws (a stored colour, the mix marker, or none). Mixed = more than one of either.
        /// A switch or pole carries the look alone, so it never counts as a colour.</summary>
        public sealed class LookSet
        {
            private readonly string defaultLook;
            public readonly HashSet<string> Looks = new HashSet<string>();
            private readonly HashSet<string> colours = new HashSet<string>();
            public LookSet(string defaultLook) { this.defaultLook = defaultLook; }
            public bool Mixed => Looks.Count > 1 || colours.Count > 1;

            public void Add(string storedLook, bool conduit, string storedColour)
            {
                string drawn = storedLook ?? defaultLook;
                Looks.Add(drawn);
                if (conduit && drawn == "Modern") colours.Add(storedLook == null ? "" : storedColour ?? "");
            }

            public void AddSet(LookSet other)
            {
                Looks.UnionWith(other.Looks);
                colours.UnionWith(other.colours);
            }
        }

        /// <summary>0.1.1 (design 2.5, rule 2): which touched member of a mixed run a new piece takes its look from. A new
        /// conduit cell prefers a touching conduit cell (it carries the Modern colour); then the oldest (lowest id). -1 = none.</summary>
        public static int LocalPick(IList<Run> touched, bool newIsConduit)
        {
            int best = -1;
            for (int i = 0; i < touched.Count; i++)
            {
                if (best < 0) { best = i; continue; }
                Run a = touched[i], b = touched[best];
                bool ac = newIsConduit && a.Area > 0, bc = newIsConduit && b.Area > 0;
                if (ac != bc) { if (ac) best = i; continue; }
                if (a.Oldest < b.Oldest) best = i;
            }
            return best;
        }

        /// <summary>0.1.1: how far the style button reaches (owner walk 2026-11-22: "this item" vs "all connected" vs "all on map").</summary>
        public enum Reach { Item, Connected, Map }

        public static string ReachLabel(Reach r) =>
            r == Reach.Item ? "This item" : r == Reach.Connected ? "All connected" : "All on map";

        /// <summary>Does a reach repaint this piece? <paramref name="isTarget"/>: the piece the button is on;
        /// <paramref name="inTargetRun"/>: in the same run as it (the target counts); <paramref name="playerOwned"/>: the player's.
        /// All connected takes the whole run whoever owns a piece of it (a run is one cable); all on map takes only the
        /// player's own things, and in god mode every faction's.</summary>
        public static bool ReachTakes(Reach r, bool isTarget, bool inTargetRun, bool playerOwned, bool godMode)
        {
            switch (r)
            {
                case Reach.Item: return isTarget;
                case Reach.Connected: return isTarget || inTargetRun;
                default: return playerOwned || godMode;
            }
        }

        /// <summary>Only for one synchronous placement batch. Known members share an exact run summary;
        /// extending that run needs no flood or sort. A merge replaces all discovered memberships.</summary>
        public sealed class PlacementBatch<T> where T : class
        {
            public sealed class Group
            {
                public readonly Run Info = new Run { Oldest = int.MaxValue };
                public readonly List<T> Members = new List<T>();
                internal int oldestStyled = int.MaxValue;
                internal string modernColour;
                internal LookSet looks;

                internal Group(string defaultLook) { looks = new LookSet(defaultLook); }

                internal void Add(Run member)
                {
                    looks.Add(member.Look, member.Area > 0, member.Colour);
                    Info.Mixed = looks.Mixed;
                    Info.Area += member.Area;
                    Info.Oldest = Math.Min(Info.Oldest, member.Oldest);
                    if (member.Look != null && member.Oldest < oldestStyled)
                    {
                        oldestStyled = member.Oldest;
                        Info.Look = member.Look;
                    }
                    if (member.Area > 0 && member.Look == "Modern" && member.Colour != null)
                        modernColour = modernColour == null ? member.Colour
                            : modernColour == member.Colour ? modernColour : Mix;
                    Info.Colour = Info.Look == "Modern" ? modernColour : null;
                }

                internal void AddGroup(Group other)
                {
                    looks.AddSet(other.looks);
                    Info.Mixed = looks.Mixed;
                    Info.Area += other.Info.Area;
                    Info.Oldest = Math.Min(Info.Oldest, other.Info.Oldest);
                    if (other.oldestStyled < oldestStyled)
                    {
                        oldestStyled = other.oldestStyled;
                        Info.Look = other.Info.Look;
                    }
                    if (other.modernColour != null)
                        modernColour = modernColour == null ? other.modernColour
                            : modernColour == other.modernColour ? modernColour : Mix;
                    Info.Colour = Info.Look == "Modern" ? modernColour : null;
                }
            }

            private readonly Dictionary<T, Group> known = new Dictionary<T, Group>();
            /// <summary>The look a member storing none draws (0.1.1: a group reads mixed by DRAWN looks).</summary>
            public readonly string DefaultLook;
            public PlacementBatch(string defaultLook = null) { DefaultLook = defaultLook; }
            public void Clear() => known.Clear();
            /// <summary>The group a known member is in, or null.</summary>
            public Group GroupOf(T member) => known.TryGetValue(member, out Group g) ? g : null;

            public List<Group> Groups(IEnumerable<T> neighbours)
            {
                var groups = new List<Group>();
                foreach (T n in neighbours)
                {
                    if (!known.TryGetValue(n, out Group found)) return null;
                    if (!groups.Contains(found)) groups.Add(found);
                }
                return groups;
            }

            public List<Group> Resolve(IList<T> seeds, Func<T, IEnumerable<T>> neighbours,
                Func<T, bool> excluded, Func<T, bool> isBridge, Func<T, Run> describe, Action visit)
            {
                foreach (T seed in seeds)
                {
                    if (known.ContainsKey(seed)) continue;
                    var seen = new HashSet<T> { seed };
                    var stack = new Stack<T>();
                    var members = new List<T>();
                    var groups = new List<Group>();
                    stack.Push(seed);
                    while (stack.Count > 0)
                    {
                        T at = stack.Pop();
                        if (known.TryGetValue(at, out Group cached))
                        {
                            if (!groups.Contains(cached)) groups.Add(cached);
                            continue; // all its older exits were discovered when cached
                        }
                        if (isBridge(at)) { Clear(); return null; }
                        visit?.Invoke();
                        members.Add(at);
                        foreach (T next in neighbours(at))
                            if (!excluded(next) && seen.Add(next)) stack.Push(next);
                    }
                    if (members.Count > 0)
                    {
                        Remember(members, describe);
                        groups.Add(known[members[0]]);
                    }
                    Unite(groups);
                }
                return Groups(seeds);
            }

            public void Extend(T member, Run info, Group group)
            {
                group.Add(info);
                group.Members.Add(member);
                known[member] = group;
            }

            public void Refresh(Group group, Func<T, Run> describe)
            {
                var fresh = new Group(DefaultLook);
                foreach (T member in group.Members) fresh.Add(describe(member));
                group.looks = fresh.looks;
                group.Info.Mixed = fresh.Info.Mixed;
                group.Info.Area = fresh.Info.Area;
                group.Info.Oldest = fresh.Info.Oldest;
                group.Info.Look = fresh.Info.Look;
                group.Info.Colour = fresh.Info.Colour;
                group.oldestStyled = fresh.oldestStyled;
                group.modernColour = fresh.modernColour;
            }

            public void Merge(T member, Run info, List<Group> groups)
                => Extend(member, info, Unite(groups));

            private Group Unite(List<Group> groups)
            {
                // Update only the smaller membership tables; long runs never get
                // copied again for each one-cell island joining their growing end.
                Group keep = groups.OrderByDescending(g => g.Members.Count).First();
                foreach (Group other in groups)
                {
                    if (other == keep) continue;
                    keep.AddGroup(other);
                    foreach (T old in other.Members) { keep.Members.Add(old); known[old] = keep; }
                }
                return keep;
            }

            public void Remember(IEnumerable<T> members, Func<T, Run> describe)
            {
                var group = new Group(DefaultLook);
                foreach (T member in members) Extend(member, describe(member), group);
            }
        }

        /// <summary>The run whose style survives a bridge (owner 2026-10-04): the most conduit cells; a tie goes to the older
        /// run (lowest member id). Returns the index into runs, -1 for none.</summary>
        public static int Winner(IList<Run> runs)
        {
            int best = -1;
            for (int i = 0; i < runs.Count; i++)
            {
                if (best < 0) { best = i; continue; }
                Run a = runs[i], b = runs[best];
                if (a.Area > b.Area || (a.Area == b.Area && a.Oldest < b.Oldest)) best = i;
            }
            return best;
        }

        /// <summary>The colour mode of a run from its conduit cells' stored colours (null entries = Modern with no colour).
        /// All the same colour -> that colour; any Mix, or two colours -> Mix; none stored -> null.</summary>
        public static string RunColour(IEnumerable<string> cellColours)
        {
            string one = null;
            bool any = false;
            foreach (string c in cellColours)
            {
                if (c == null) continue;
                if (c == Mix) return Mix;
                if (!any) { one = c; any = true; }
                else if (c != one) return Mix;
            }
            return one;
        }

        /// <summary>What one member is painted with when its run takes (look, colour mode): conduit keeps the colour mode
        /// (a concrete colour, Mix, or none); a switch or pole carries only the look.</summary>
        public static string KeyForMember(bool isConduit, string look, string colourMode) =>
            Key(look, isConduit && look == "Modern" && (IsColour(colourMode) || colourMode == Mix) ? colourMode : null);

        /// <summary>The placement plan for a new member touching zero or more existing runs (design 2.3).</summary>
        public sealed class Plan
        {
            /// <summary>The look / colour mode the new member and every repainted run end with; Look null = leave legacy. With
            /// MaterialiseWinner, Look is the default look the run DRAWS, and nothing is stored (GSS D1).</summary>
            public string Look, Colour;
            /// <summary>Index of the winning run (-1: none).</summary>
            public int Winner = -1;
            /// <summary>Indices of runs to repaint to (Look, Colour).</summary>
            public readonly List<int> Repaint = new List<int>();
            /// <summary>The winner is legacy (the name predates GSS D1: nothing is materialised any more). Its own members stay
            /// unwritten, and the newcomer and every loser are cleared to no stored style, so the whole run draws the default look
            /// and follows any later default change as one. A following lamp takes the default look as its own (a lamp with no
            /// style draws vanilla art, so it cannot follow the default).</summary>
            public bool MaterialiseWinner;
            /// <summary>Two different styles met (the player gets a message naming both).</summary>
            public bool StylesDiffered;
            public string LoserLook;
        }

        /// <summary>
        /// The rule a newly placed member runs once (design 2.3 + owner decisions):
        ///   * no neighbouring run: it keeps the style it was built with (none stays none = drawn in the default look);
        ///   * one run: it adopts that run's style whatever the button said;
        ///   * several runs: the largest wins (tie: older), every other run is repainted to it.
        /// 0.1.1 (design 2.5): only uniform runs settle. A mixed winner repaints nobody and the new piece takes the look of the
        /// member it touches (<see cref="Run.Touch"/>); a mixed loser is never repainted.
        /// A legacy run (nothing stored) counts as the default look it draws; an unstyled piece (another mod, a quest) joining
        /// only legacy runs writes nothing, and a styled piece or run joining a LARGER legacy run is cleared to legacy (GSS D1).
        /// Under a styled winner, which members are actually written is NeedsWrite's call.
        /// </summary>
        public static Plan PlanPlacement(string ownLook, string ownColour, IList<Run> runs, string defaultLook)
        {
            var p = new Plan();
            if (runs == null || runs.Count == 0) { p.Look = ownLook; p.Colour = ownColour; return p; }
            int w = Winner(runs);
            p.Winner = w;
            Run win = runs[w];
            bool anyStyled = ownLook != null;
            foreach (Run r in runs) anyStyled |= r.Look != null;
            if (!anyStyled) return p;                       // all legacy + an unstyled piece: nothing is written
            if (win.Mixed)
            {
                // 0.1.1 (design 2.5, rules 1-2): a mixed winner repaints nobody; the new piece takes the look of the member it
                // touches (a link has no new piece: Touch is null and nothing is written)
                Run t = win.Touch;
                if (t == null) return p;
                if (t.Look == null) { p.MaterialiseWinner = true; p.Look = defaultLook; p.Colour = null; }
                else { p.Look = t.Look; p.Colour = t.Area > 0 && t.Look == "Modern" ? t.Colour : null; }
                return p;
            }
            if (win.Look == null)
            {
                p.MaterialiseWinner = true;
                p.Look = defaultLook;
                p.Colour = null;                            // no stored colour: the default colour setting draws it
            }
            else { p.Look = win.Look; p.Colour = win.Colour; }
            for (int i = 0; i < runs.Count; i++)
            {
                if (i == w) continue;
                Run r = runs[i];
                if (r.Mixed) continue;                      // 0.1.1 rule 1: a mixed loser keeps its looks
                string rl = r.Look ?? defaultLook;
                if (rl != p.Look) { p.StylesDiffered = true; p.LoserLook = p.LoserLook ?? rl; }
                p.Repaint.Add(i);
            }
            return p;
        }

        /// <summary>A linked span between two anchors already in runs a and b (a manual link, or a restring): the same
        /// bridge rule. Returns 0 if a wins, 1 if b wins.</summary>
        public static int LinkWinner(Run a, Run b) => Winner(new List<Run> { a, b });

        /// <summary>The look a span between two anchors draws in (replaces stage 1's "older pole" stand-in): the run with the
        /// most conduit cells wins, a tie goes to the older (lower id). The rules keep a run uniform, so this only decides a
        /// span whose ends have not been resolved yet (the frame between a link and its run check). Symmetric.</summary>
        public static string SpanLook(string lookA, int areaA, int idA, string lookB, int areaB, int idB, string defaultLook)
        {
            string a = AerialStyles.IsLook(lookA) ? lookA : defaultLook, b = AerialStyles.IsLook(lookB) ? lookB : defaultLook;
            if (a == b) return a;
            if (areaA != areaB) return areaA > areaB ? a : b;
            return idA <= idB ? a : b;
        }

        // ------------------------------------------------------------------ colours and materials
        public static int ColourIndex(string c) => Array.IndexOf(Colours, c);

        /// <summary>
        /// Round 5 (owner 2026-10-04, station 5: "the multi-color should not have the colors change randomly along their length.
        /// Each run from one node to another stays a single color, but it varies through the whole nodal array"): the round-4
        /// 3x3-block colour change ALONG a cord is reverted. Every cord piece of a Modern "random mix" run (one node to the next)
        /// is ONE colour, and the colours vary piece to piece. Input: each mix piece's key (stable, from its geometry) and the
        /// node tokens it touches ("x,z"). Pieces are coloured in ordinal key order: a piece starts at a hash of its key and
        /// steps to the first colour no already-coloured piece sharing one of its nodes has, so neighbouring pieces differ
        /// wherever the 5 colours allow. Pure function of the stored cells (the pieces are rebuilt identically from them), so
        /// it survives save/load and never flickers.
        /// </summary>
        public static Dictionary<string, int> MixPieceColours(IEnumerable<KeyValuePair<string, string[]>> pieces)
        {
            var list = pieces.Where(kv => kv.Key != null).GroupBy(kv => kv.Key).Select(gr => gr.First()).OrderBy(kv => kv.Key, StringComparer.Ordinal).ToList();
            var res = new Dictionary<string, int>();
            var atNode = new Dictionary<string, List<int>>();
            int n = Colours.Length;
            foreach (KeyValuePair<string, string[]> kv in list)
            {
                var taken = new HashSet<int>();
                string[] nodes = kv.Value ?? new string[0];
                foreach (string t in nodes)
                    if (t != null && atNode.TryGetValue(t, out List<int> l)) foreach (int c in l) taken.Add(c);
                uint h = 2166136261u;
                foreach (char ch in kv.Key) h = unchecked((h ^ ch) * 16777619u);
                int start = (int)(h % (uint)n), pick = start;
                for (int k = 0; k < n; k++) { int c = (start + k) % n; if (!taken.Contains(c)) { pick = c; break; } }
                res[kv.Key] = pick;
                foreach (string t in nodes.Where(x => x != null).Distinct())
                {
                    if (!atNode.TryGetValue(t, out List<int> l)) atNode[t] = l = new List<int>();
                    l.Add(pick);
                }
            }
            return res;
        }

        /// <summary>A mix cell's colour before its piece is known (a fixed hash of the position): only a fallback, the
        /// cord graph replaces it per piece with <see cref="MixPieceColours"/>.</summary>
        public static int MixCellColour(int x, int z)
        {
            uint h = unchecked((uint)(x * 73856093) ^ (uint)(z * 19349663));
            return (int)(h % (uint)Colours.Length);
        }

        /// <summary>
        /// Round 6 (owner 2026-10-04: "I don't see the standing lamps changing their look when I change the cable"): when a
        /// run is restyled, a floor lamp hooked to it (its power connection is a member of the run, or it touches one) takes
        /// the run's new look -- UNLESS the player gave the lamp a look of its own. Stateless rule, nothing extra saved: the
        /// lamp follows when it wears the look the run had BEFORE the change (an unstyled run's look is the default), or, on a
        /// Restyle only, when it stores no look (vanilla art); a lamp wearing any other look was styled on purpose (its own
        /// Restyle gizmo, or built from the menu in a different look) and keeps it. The same rule repaints the lamps of the
        /// LOSING run of a bridge (restyle false), where an unstyled lamp is left unwritten exactly like an older save's
        /// conduit (NeedsWrite). A lamp is not a run member: it never bridges runs itself. GPT pre-release D9: a lamp wearing
        /// a style that is not ours (Ideology, another mod: <paramref name="foreignStyle"/>) reads as "no look" but was styled
        /// on purpose; it never follows.
        /// </summary>
        public static bool LampFollowsRun(string lampLook, string runLookBefore, string defaultLook, bool restyle = true, bool foreignStyle = false) =>
            !foreignStyle && (lampLook == null ? restyle : lampLook == (runLookBefore ?? defaultLook));

        /// <summary>0.1.1 (design 2.5, rule 4): the same rule over a run that may be mixed. The lamp follows when it wears a
        /// look that some member of the run drew before the change (<paramref name="runDrawnLooksBefore"/>, LookSet.Looks), or
        /// on a Restyle when it stores none. For a uniform run (one drawn look) this equals the overload above.</summary>
        public static bool LampFollowsRun(string lampLook, ICollection<string> runDrawnLooksBefore, bool restyle, bool foreignStyle) =>
            !foreignStyle && (lampLook == null ? restyle : runDrawnLooksBefore != null && runDrawnLooksBefore.Contains(lampLook));

        /// <summary>GPT pre-release D2: is a floor lamp hooked to a run? Its power connection decides when it has one (wired
        /// to a member of the run, or not hooked at all: wired to another run or any other transmitter); only a lamp with no
        /// connection falls back to touching a member cell.</summary>
        public static bool LampHooked(bool hasConnection, bool connectionInRun, bool touchesRun) =>
            hasConnection ? connectionInRun : touchesRun;

        /// <summary>Probe cline (GPT pre-release D14): a line the cell walk can follow exactly: straight, or exactly 45 degrees.</summary>
        public static bool StraightOrDiagonal(int dx, int dz) => dx == 0 || dz == 0 || Math.Abs(dx) == Math.Abs(dz);

        /// <summary>
        /// Minimal writes (live 2026-10-04, S8/S7: an unstyled mast auto-linked to a Scrapper run got Scrapper WRITTEN, so an
        /// older save's anchors changed): a member with no stored style is written only when what it draws would change --
        /// its run takes a look other than the default, or a Modern conduit cell takes a stored colour or the mix -- or when
        /// the player restyles the run (force). Otherwise it keeps drawing the default, storing nothing.
        /// </summary>
        public static bool NeedsWrite(bool hasStyle, bool isConduit, string look, string colourMode, string defaultLook, bool force)
        {
            if (force || hasStyle) return true;
            if (look != defaultLook) return true;
            return isConduit && look == "Modern" && (IsColour(colourMode) || colourMode == Mix);
        }

        /// <summary>The number of strand variants a look draws with (all of them, whatever the colour setting).</summary>
        public static int VariantsOf(string look)
        {
            switch (look)
            {
                case "Industrial": return IndustrialKinds.Length;
                case "Modern": return Colours.Length;
                default: return 1;
            }
        }

        /// <summary>The flat material index of (look, variant): looks in menu order, each look's variants in a block.</summary>
        public static int Global(string look, int variant)
        {
            int off = 0;
            foreach (string l in AerialStyles.Looks)
            {
                int n = VariantsOf(l);
                if (l == look) return off + Math.Max(0, Math.Min(n - 1, variant));
                off += n;
            }
            return 0;
        }

        public static int GlobalCount
        {
            get { int n = 0; foreach (string l in AerialStyles.Looks) n += VariantsOf(l); return n; }
        }

        /// <summary>(look, variant) of a flat index; the inverse of <see cref="Global"/>.</summary>
        public static void FromGlobal(int g, out string look, out int variant)
        {
            int off = 0;
            foreach (string l in AerialStyles.Looks)
            {
                int n = VariantsOf(l);
                if (g < off + n) { look = l; variant = g - off; return; }
                off += n;
            }
            look = AerialStyles.Looks[0]; variant = 0;
        }

        /// <summary>
        /// The pre-stage-2 per-net pick (CordMaterials.VariantFor before this stage, unchanged): the strand a LEGACY piece
        /// of this look drew, from its cord net's seed. Modern: the single setting colour, or uniform over the colours;
        /// Industrial: weighted 6/2/2 over the cable kinds; others: their one strand. Returned as the look's variant index.
        /// </summary>
        public static int LegacyVariant(string look, int netSeed, bool singleColour, int singleIndex)
        {
            if (look == "Modern" && singleColour) return Math.Max(0, Math.Min(Colours.Length - 1, singleIndex));
            int n = VariantsOf(look);
            if (n <= 1) return 0;
            uint h = unchecked((uint)netSeed * 2654435761u);
            h ^= h >> 15;
            if (look == "Industrial")
            {
                int r = (int)(h % 10u), acc = 0;
                for (int i = 0; i < n; i++) { acc += IndustrialWeights[i]; if (r < acc) return i; }
                return 0;
            }
            return (int)(h % (uint)n);
        }

        /// <summary>
        /// The strand variant one cord piece draws with, from the style of the conduit cell it is coloured by:
        ///   * Modern: the stored colour; Mix -> the cell-position hash (MixCellColour), only a fallback: the cord graph then
        ///     replaces every mix piece's variant with its own MixPieceColours colour; no stored colour (legacy or plain "Modern") -> the
        ///     legacy per-net pick under the default colour setting, exactly what it drew before stage 2;
        ///   * Industrial: the cable kind stays a per-cord-net pick (the owner chose colour per run for Modern only);
        ///   * Scrapper / Futuristic: their one strand.
        /// </summary>
        public static int PieceVariant(string look, string colour, int x, int z, int netSeed, bool singleColour, int singleIndex)
        {
            if (look == "Modern")
            {
                if (IsColour(colour)) return ColourIndex(colour);
                if (colour == Mix) return MixCellColour(x, z);
            }
            return LegacyVariant(look, netSeed, singleColour, singleIndex);
        }
    }
}
