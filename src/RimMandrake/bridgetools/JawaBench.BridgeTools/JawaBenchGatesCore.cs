// JawaBenchGatesCore.cs - the scene gates of BRIDGE v2.0: the PURE half (no Verse, no Unity, no Harmony). Item
// RIMMANDRAKE_BUILD_INCIDENT_QUEST_MENTAL_GATES_BEFORE_CERTIFICATE. Page: design/specs/2026-11-23-bridge-v2/boundary.md §SCENE GATES.
// The Verse half is JawaBenchGates.cs (and the incident gate's call in JawaBenchAwareness.IncPre); hooks: bridgetools/HOOKS.md.
//
// Compiled into bridgetools/GatesSelfTest as well: a `using Verse;` here breaks that build, which is the guard rail.
//
// What it does:
//   Gate      - one gate (incident, quest or mental): off, or armed for one game with an allow list. While armed, every attempt
//               that reaches it is counted; an attempt whose name is on the allow list goes through and uses up that entry (a
//               name listed once goes through once). An entry is a WINDOW (ParseAllow): `Name`, `Name*count`, `Name@untilTick`,
//               `Name*count@untilTick`, or the JSON {"def":..,"count":..,"untilTick":..} / an array of those; count defaults to 1,
//               untilTick to none; after untilTick the entry lets nothing through, count left or not, and an unknown tick (-1)
//               opens no entry that has an expiry. Of two open entries for one name the one that ends first is used first; a
//               scene's exception (AllowOne) is a pass of its own with no expiry, used after the windows. Every other attempt
//               is held, counted, and recorded with its caller and
//               tick. An off gate decides nothing, counts nothing and records nothing. A gate armed for another game, or one
//               whose game is now under a canonical save (CAMPAIGN), lets the attempt through and releases itself, with the
//               reason kept.
//   Decide    - the prefix half, in the order of the hook rules: an off gate first (nothing touched), then the thread (a call
//               from another thread runs, counted), then an original that another prefix already skipped (not ours: nothing
//               held, counted), then the decision, contained (a fault of ours lets the game run, counted).
//   QueueHold - the incident queue held aside and given back. At the hold every entry is copied aside with its absolute ticks
//               (the fire tick and the end of its retry window). At the give-back both are moved by the ticks held, so the entry
//               keeps its distance to its fire tick and the length of its retry window. An entry already past its retry window
//               when held (the engine drops it on its next tick) is reported at the hold and at the give-back, never dropped in
//               silence. A give-back into another game returns nothing and names every entry it could not return.
//   CAMPAIGN  - arming any gate, and a queue hold, is refused while a canonical world save is loaded.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchGatesCore
    {
        static string S(object o) { return JawaBenchCondCore.Canon(o); }

        internal const string Incident = "incident", Quest = "quest", Mental = "mental";
        internal static readonly string[] Kinds = { Incident, Quest, Mental };

        /// <summary>One attempt that a gate held or let through, as the log keeps it.</summary>
        internal sealed class Attempt
        {
            public long Seq, Tick;
            public string Name, Caller, Detail, Outcome;     // Outcome: "held" | "allowed"
        }

        /// <summary>One allow entry: Left passes for Name up to and including tick Until when HasEnd is true.</summary>
        internal sealed class Window
        {
            public string Name;
            public int Left;
            public long Until = long.MaxValue;
            public bool Counted;                                   // given with a count: the readback keeps " xN" down to x1
            public bool HasEnd;
            public bool OpenAt(long tick) { return Left > 0 && (!HasEnd || (tick >= 0 && tick <= Until)); }
            public string Text() { return Name + (Left > 1 || Counted ? " x" + Left.ToString(CultureInfo.InvariantCulture) : "") + (HasEnd ? " until " + Until.ToString(CultureInfo.InvariantCulture) : ""); }
        }

        internal const string AllowForms = "the allow forms are Name, Name*count, Name@untilTick, Name*count@untilTick (comma separated), " +
                                           "or JSON {\"def\":\"Name\",\"count\":N,\"untilTick\":T} or an array of those; count is a whole number 1 or more " +
                                           "(default 1), untilTick a whole game tick 0 or more (default none)";

        /// <summary>Parse an allow list into windows. null when good, else the refusal (REFUSED: ..., naming the forms).</summary>
        internal static string ParseAllow(string allow, out List<Window> windows)
        {
            windows = new List<Window>();
            var t = (allow ?? "").Trim();
            if (t.Length == 0) return null;
            if (t[0] == '{' || t[0] == '[')
            {
                object v;
                try { v = JawaBenchCondCore.ParseJson(t); }
                catch (Exception e) { return "REFUSED: allow is not JSON (" + e.Message + "); " + AllowForms; }
                var items = v is System.Collections.IList l ? l : new List<object> { v };
                foreach (var it in items)
                {
                    string why;
                    Window w;
                    if (it is string str) { if (str.Trim().Length == 0) continue; why = Token(str.Trim(), out w); }
                    else why = FromJson(it as Dictionary<string, object>, out w);
                    if (why != null) return "REFUSED: allow " + why + "; " + AllowForms;
                    windows.Add(w);
                }
                return null;
            }
            foreach (var raw in t.Split(','))
            {
                var n = raw.Trim();
                if (n.Length == 0) continue;
                Window w;
                var why = Token(n, out w);
                if (why != null) return "REFUSED: allow " + why + "; " + AllowForms;
                windows.Add(w);
            }
            return null;
        }

        static string Token(string tok, out Window w)
        {
            w = null;
            string name = tok, cs = null, us = null;
            int at = name.IndexOf('@');
            if (at >= 0) { us = name.Substring(at + 1).Trim(); name = name.Substring(0, at); }
            int st = name.IndexOf('*');
            if (st >= 0) { cs = name.Substring(st + 1).Trim(); name = name.Substring(0, st); }
            name = name.Trim();
            if (name.Length == 0 || name.IndexOfAny(new[] { '*', '@', '{', '}', '[', ']', '"' }) >= 0) return "'" + tok + "' names no def";
            int count = 1;
            bool counted = cs != null;
            if (cs != null && (!int.TryParse(cs, NumberStyles.None, CultureInfo.InvariantCulture, out count) || count < 1))
                return "'" + tok + "': count '" + cs + "' is not a whole number 1 or more";
            long until = long.MaxValue;
            if (us != null && (!long.TryParse(us, NumberStyles.None, CultureInfo.InvariantCulture, out until) || us.IndexOf('@') >= 0))
                return "'" + tok + "': untilTick '" + us + "' is not a whole game tick 0 or more";
            w = new Window { Name = name, Left = count, Until = until, HasEnd = us != null, Counted = counted };
            return null;
        }

        static string FromJson(Dictionary<string, object> d, out Window w)
        {
            w = null;
            if (d == null) return "entry is neither a name nor an object";
            foreach (var k in d.Keys)
                if (k != "def" && k != "count" && k != "untilTick") return "object key '" + k + "' is unknown (def, count, untilTick)";
            object o;
            var name = d.TryGetValue("def", out o) ? o as string : null;
            if (name == null || name.Trim().Length == 0) return "object names no def";
            name = name.Trim();
            int count = 1;
            bool counted = d.ContainsKey("count");
            if (d.TryGetValue("count", out o))
            {
                if (!JawaBenchCondCore.IsInt(o) || JawaBenchCondCore.Num(o) < 1 || JawaBenchCondCore.Num(o) > int.MaxValue)
                    return "'" + name + "': count " + JawaBenchCondCore.Canon(o) + " is not a whole number 1 or more";
                count = (int)JawaBenchCondCore.Num(o);
            }
            long until = long.MaxValue;
            bool hasEnd = d.TryGetValue("untilTick", out o) && o != null;
            if (hasEnd)
            {
                if (!(o is double t) || t != Math.Floor(t) || t < 0 || t > 9e15)
                    return "'" + name + "': untilTick " + JawaBenchCondCore.Canon(o) + " is not a whole game tick 0 or more";
                until = (long)JawaBenchCondCore.Num(o);
            }
            w = new Window { Name = name, Left = count, Until = until, HasEnd = hasEnd, Counted = counted };
            return null;
        }

        internal sealed class Gate
        {
            internal const int MaxRows = 200;                // bounded log: a gate left armed on a busy map must not grow without end
            public readonly string Kind;
            readonly object _lock = new object();
            volatile bool _on;
            object _game;
            readonly List<Window> _allow = new List<Window>();          // the armed windows, in the order given
            readonly Dictionary<string, int> _extra = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);   // exceptions (AllowOne)
            readonly LinkedList<Attempt> _rows = new LinkedList<Attempt>();
            long _seq;
            public long Attempts, Held, Allowed, ForeignPassed, AlreadySkipped, Faults, RowsDropped, Outside, SinkDropped;
            public string LastRelease, LastFault;
            /// <summary>The live run, or nothing (a held attempt is also a `gate` row of the run's trace).</summary>
            public Func<ICastSink> Sink;

            public Gate(string kind) { Kind = kind; }

            public bool On { get { return _on; } }

            /// <summary>Arm for this game. campaign: a canonical world save is loaded. allow: windows (ParseAllow); a name listed
            /// N times goes through N times. null when armed, else the refusal (nothing changed).</summary>
            public string Arm(object game, bool campaign, string allow)
            {
                if (campaign) return "REFUSED: the " + Kind + " gate does not arm while a canonical world save is loaded (CAMPAIGN)";
                if (game == null) return "REFUSED: the " + Kind + " gate needs a game";
                List<Window> ws;
                var bad = ParseAllow(allow, out ws);
                if (bad != null) return bad.Replace("REFUSED: allow", "REFUSED: the " + Kind + " gate's allow list:");
                lock (_lock)
                {
                    _allow.Clear();
                    _extra.Clear();
                    _allow.AddRange(ws);
                    _game = game;
                    _on = true;
                }
                return null;
            }

            public void Release(string why)
            {
                lock (_lock) { if (_on) LastRelease = why; _on = false; _game = null; _allow.Clear(); _extra.Clear(); }
            }

            /// <summary>One more pass for this name (a scene's exception, JawaBenchCalmProfileCore.Session.Except).</summary>
            public void AllowOne(string name)
            {
                lock (_lock) { int c; _extra.TryGetValue(name, out c); _extra[name] = c + 1; }
            }

            /// <summary>Take back one pass for this name if it is still unused. Returns 1 when one was taken back (the pass was not
            /// used), else 0.</summary>
            public int TakeBack(string name)
            {
                lock (_lock)
                {
                    int c;
                    if (!_extra.TryGetValue(name, out c) || c <= 0) return 0;
                    _extra[name] = c - 1;
                    return 1;
                }
            }

            /// <summary>The allow entries not used yet, "name xN until T" (an ended window still listed: see Summary(now)).</summary>
            public string AllowLeft()
            {
                var l = new List<string>();
                foreach (var w in Left()) l.Add(w.Text());
                l.Sort(string.CompareOrdinal);
                return string.Join(",", l.ToArray());
            }

            /// <summary>The entries not used yet, merged by name (case aside) and expiry; exceptions join the no-expiry entry.</summary>
            public List<Window> Left()
            {
                lock (_lock)
                {
                    var o = new List<Window>();
                    void Put(string n, int c, long u, bool hasEnd, bool counted)
                    {
                        if (c <= 0) return;
                        foreach (var w in o)
                            if (w.HasEnd == hasEnd && w.Until == u && string.Equals(w.Name, n, StringComparison.OrdinalIgnoreCase)) { w.Left += c; w.Counted |= counted; return; }
                        o.Add(new Window { Name = n, Left = c, Until = u, HasEnd = hasEnd, Counted = counted });
                    }
                    foreach (var w in _allow) Put(w.Name, w.Left, w.Until, w.HasEnd, w.Counted);
                    foreach (var kv in _extra) Put(kv.Key, kv.Value, long.MaxValue, false, false);
                    return o;
                }
            }

            /// <summary>Use one pass for name at tick: the open window that ends first, else an exception. null when none, with
            /// ended: the latest ended window for the name that still had passes (for the held row).</summary>
            string Use(string name, long tick, out Window ended)
            {
                ended = null;
                if (name == null) return null;
                Window best = null;
                foreach (var w in _allow)
                {
                    if (!string.Equals(w.Name, name, StringComparison.OrdinalIgnoreCase) || w.Left <= 0) continue;
                    if (w.OpenAt(tick)) { if (best == null || (w.HasEnd && (!best.HasEnd || w.Until < best.Until))) best = w; }
                    else if (ended == null || w.Until > ended.Until) ended = w;
                }
                if (best != null) { best.Left--; return "window"; }
                int c;
                if (_extra.TryGetValue(name, out c) && c > 0) { _extra[name] = c - 1; return "exception"; }
                return null;
            }

            /// <summary>The prefix half. true: the original runs; false: the attempt is held (the hook skips the original and
            /// returns the method's refusal). The order is the contract: off, thread, an original already skipped, the decision.
            /// caller is read only when the gate decides (it walks the stack). alt: a second name a window may match when none
            /// matches the attempt's own, "category:X" for an incident of category X (a walk that tests a threat lets
            /// category:ThreatBig through and holds the trader caravans and visitors); the row keeps the attempt's own name.</summary>
            public bool Decide(bool onMain, bool runOriginal, object game, bool campaign, string name, Func<string> caller, Func<string> detail, long tick,
                               string alt = null)
            {
                if (!_on) return true;                                         // off: nothing counted, nothing recorded
                if (!onMain) { System.Threading.Interlocked.Increment(ref ForeignPassed); return true; }
                if (!runOriginal) { AlreadySkipped++; return true; }           // another prefix skipped it: not ours to hold
                try
                {
                    if (campaign) { Release("a canonical world save is loaded (CAMPAIGN)"); return true; }
                    if (!ReferenceEquals(game, _game)) { Release("the game changed (a load or a new game)"); return true; }
                    bool allowed;
                    Window ended;
                    lock (_lock) allowed = Use(name, tick, out ended) != null || (alt != null && Use(alt, tick, out _) != null);
                    Attempts++;
                    if (allowed) Allowed++; else Held++;
                    var a = new Attempt { Tick = tick, Name = name, Outcome = allowed ? "allowed" : "held" };
                    try { a.Caller = caller == null ? null : caller(); } catch (Exception e) { a.Caller = "unknown: " + e.GetType().Name; }
                    try { a.Detail = detail == null ? null : detail(); } catch { }
                    if (!allowed && ended != null)
                        a.Detail = (a.Detail == null ? "" : a.Detail + "; ") + "allow " + ended.Text() + " ended at tick " +
                                   ended.Until.ToString(CultureInfo.InvariantCulture) + (tick < 0 ? " (the tick is unknown)" : "") + ", the attempt at tick " + tick;
                    try { Log(a); }
                    catch (Exception e) { Faults++; try { LastFault = "log: " + e.GetType().Name + ": " + e.Message; } catch { } }   // the decision stands
                    return allowed;
                }
                catch (Exception e)
                {
                    Faults++;
                    try { LastFault = e.GetType().Name + ": " + e.Message; } catch { }
                    return true;                                               // a fault of ours never holds the game
                }
            }

            void Log(Attempt a)
            {
                lock (_lock)
                {
                    a.Seq = ++_seq;
                    _rows.AddLast(a);
                    if (_rows.Count > MaxRows) { _rows.RemoveFirst(); RowsDropped++; }
                }
                var sink = Sink == null ? null : Sink();
                long seq = sink == null ? -2 : sink.EmitTap("gate", Fields(a));
                if (seq == -2) Outside++;
                else if (seq < 0) SinkDropped++;
            }

            public string Fields(Attempt a)
            {
                return "\"gate\":" + S(Kind) + ",\"outcome\":" + S(a.Outcome) + ",\"name\":" + S(a.Name) + ",\"caller\":" + S(a.Caller) +
                       ",\"detail\":" + S(a.Detail) + ",\"gseq\":" + a.Seq + ",\"gtick\":" + a.Tick;
            }

            public List<Attempt> Rows() { lock (_lock) return new List<Attempt>(_rows); }

            /// <summary>now: the game tick (-1 unknown): each allow row says whether its window has ended.</summary>
            public string Summary(long now = -1)
            {
                string I(long v) { return v.ToString(CultureInfo.InvariantCulture); }
                var rows = new StringBuilder("[");
                var left = Left();
                left.Sort((x, y) => string.CompareOrdinal(x.Text(), y.Text()));
                for (int i = 0; i < left.Count; i++)
                {
                    var w = left[i];
                    if (i > 0) rows.Append(',');
                    rows.Append("{\"name\":").Append(S(w.Name)).Append(",\"count\":").Append(I(w.Left)).Append(",\"untilTick\":")
                        .Append(w.HasEnd ? I(w.Until) : "null").Append(",\"expired\":")
                        .Append(!w.HasEnd ? "false" : now < 0 ? "null" : now > w.Until ? "true" : "false").Append('}');
                }
                rows.Append(']');
                return "{\"gate\":" + S(Kind) + ",\"on\":" + (_on ? "true" : "false") + ",\"allowLeft\":" + S(AllowLeft()) + ",\"allow\":" + rows + ",\"attempts\":" + I(Attempts) +
                       ",\"held\":" + I(Held) + ",\"allowed\":" + I(Allowed) + ",\"foreignPassed\":" + I(ForeignPassed) + ",\"alreadySkipped\":" + I(AlreadySkipped) +
                       ",\"faults\":" + I(Faults) + ",\"lastFault\":" + S(LastFault) + ",\"rowsDropped\":" + I(RowsDropped) + ",\"outside\":" + I(Outside) +
                       ",\"sinkDropped\":" + I(SinkDropped) + ",\"lastRelease\":" + S(LastRelease) + "}";
            }
        }

        /// <summary>The three gates. Arm refuses every one of them under CAMPAIGN.</summary>
        internal sealed class Gates
        {
            public readonly Gate GIncident = new Gate(Incident), GQuest = new Gate(Quest), GMental = new Gate(Mental);
            public readonly QueueHold Queue = new QueueHold();
            public Gate[] All { get { return new[] { GIncident, GQuest, GMental }; } }

            public Gate Of(string kind)
            {
                foreach (var g in All) if (string.Equals(g.Kind, kind, StringComparison.OrdinalIgnoreCase)) return g;
                return null;
            }

            public string Summary(long now = -1)
            {
                var sb = new StringBuilder("{\"gates\":[");
                var a = All;
                for (int i = 0; i < a.Length; i++) { if (i > 0) sb.Append(','); sb.Append(a[i].Summary(now)); }
                return sb.Append("],\"queue\":").Append(Queue.Summary()).Append('}').ToString();
            }
        }

        // ============================================================================================ the incident queue
        /// <summary>One queued incident, with its ticks absolute: RetryEnd = fire tick + retry duration (IncidentQueueTick drops a
        /// tried entry at RetryEnd). Ref is the engine's object; the core never reads it.</summary>
        internal struct QEntry
        {
            public string Def;
            public long FireTick, RetryEnd;
            public bool Tried;
            public object Ref;
            public long RetryDuration { get { return RetryEnd - FireTick; } }
            public string Text() { return (Def ?? "?") + " fire " + FireTick + " retry to " + RetryEnd + (Tried ? " (tried)" : ""); }
        }

        internal sealed class QueueHold
        {
            List<QEntry> _aside;
            object _game;
            long _at;
            public long Held, Returned, Expired, Lost;
            public string Last;

            public bool Holding { get { return _aside != null; } }
            public int Count { get { return _aside == null ? 0 : _aside.Count; } }

            /// <summary>An entry the engine drops on its next tick: tried once, and its retry window has ended.</summary>
            public static bool PastWindow(QEntry e, long now) { return e.Tried && e.RetryEnd <= now; }

            /// <summary>Take the entries aside (the Verse half then empties the queue). null when held, else the refusal (the queue
            /// is not touched). report: one line per entry past its retry window, which the give-back will not return.</summary>
            public string Hold(object game, bool campaign, long now, IList<QEntry> entries, List<string> report)
            {
                if (campaign) return "REFUSED: the incident queue is not held while a canonical world save is loaded (CAMPAIGN)";
                if (_aside != null) return "REFUSED: the queue is held already (" + _aside.Count + " entries aside since tick " + _at + ")";
                if (game == null) return "REFUSED: no game";
                _aside = new List<QEntry>(entries ?? new QEntry[0]);
                _game = game;
                _at = now;
                Held += _aside.Count;
                foreach (var e in _aside)
                    if (PastWindow(e, now) && report != null)
                        report.Add("past its retry window when held: " + e.Text() + " (the engine drops it on its next tick; it is not given back)");
                Last = "held " + _aside.Count + " at tick " + now;
                return null;
            }

            /// <summary>The entries to put back, each with its fire tick AND the end of its retry window moved by the ticks held.
            /// report: what is not returned, each named. null game or another game: nothing is returned.</summary>
            public List<QEntry> GiveBack(object game, long now, List<string> report)
            {
                var back = new List<QEntry>();
                if (_aside == null) { if (report != null) report.Add("nothing is held"); return back; }
                long held = Math.Max(0, now - _at);
                bool same = game != null && ReferenceEquals(game, _game);
                foreach (var e in _aside)
                {
                    if (!same)
                    {
                        Lost++;
                        if (report != null) report.Add("not given back, the game changed while it was held: " + e.Text());
                        continue;
                    }
                    if (PastWindow(e, _at))
                    {
                        Expired++;
                        if (report != null) report.Add("not given back, past its retry window when held: " + e.Text());
                        continue;
                    }
                    var m = e;
                    m.FireTick = e.FireTick + held;
                    m.RetryEnd = e.RetryEnd + held;
                    back.Add(m);
                    Returned++;
                }
                Last = "given back " + back.Count + " of " + _aside.Count + " after " + held + " ticks held";
                _aside = null;
                _game = null;
                return back;
            }

            public string Summary()
            {
                return "{\"holding\":" + (Holding ? "true" : "false") + ",\"aside\":" + Count + ",\"since\":" + (Holding ? _at.ToString(CultureInfo.InvariantCulture) : "null") +
                       ",\"held\":" + Held + ",\"returned\":" + Returned + ",\"expired\":" + Expired + ",\"lost\":" + Lost + ",\"last\":" + S(Last) + "}";
            }
        }
    }
}
