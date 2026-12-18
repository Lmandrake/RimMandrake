using System;
using System.Collections.Generic;
using System.Linq;

namespace JawaBench.BridgeTools
{
    // Generic selection only. Native adapters supply actual loaded maps/pawns;
    // an explicit missing/ambiguous ID (or holdNeeds name) never means "ignore this original".
    internal static class JawaBenchRangeMapCore
    {
        internal static bool Held(int mapId,int excludedMapId)=>mapId!=excludedMapId;

        internal static List<T> Resolve<T>(IEnumerable<T> population, IEnumerable<string> ids,
            Func<T,string> canonical, Func<T,string> numeric) where T : class
        {
            var all=population.ToList();
            var selected=new List<T>();
            foreach(string id in ids)
            {
                var matches=all.Where(value=>canonical(value)==id || numeric(value)==id).ToList();
                if(matches.Count!=1)throw new InvalidOperationException("explicit ID '"+id+"' matched "+matches.Count+" loaded originals");
                if(!selected.Contains(matches[0]))selected.Add(matches[0]);
            }
            return selected;
        }

        internal const string PawnForms="holdNeeds wants a ThingID (Human885), a thingIDNumber (885) or a pawn name (Hana)";
        const int MaxCandidates=40;   // a readable refusal; the rest are counted

        /// <summary>holdNeeds tokens: each is a ThingID or bare thingIDNumber (that wins), else a pawn name (any of names(pawn):
        /// short, label, full), case aside. A token that matches no pawn, or a name that matches 2+ pawns, is refused, naming
        /// the accepted forms and the candidates (by ThingID). Order kept, each pawn once.</summary>
        internal static List<T> ResolvePawns<T>(IEnumerable<T> population, IEnumerable<string> ids,
            Func<T,string> thingId, Func<T,string> number, Func<T,IEnumerable<string>> names) where T : class
        {
            var all=population.ToList();
            var selected=new List<T>();
            string Label(T p){var full=(names(p)??Enumerable.Empty<string>()).Where(x=>!string.IsNullOrWhiteSpace(x)).LastOrDefault();
                              return full==null?thingId(p):full+" ("+thingId(p)+")";}
            foreach(string raw in ids)
            {
                string id=(raw??"").Trim();
                var matches=id.Length==0?new List<T>():all.Where(p=>string.Equals(thingId(p),id,StringComparison.OrdinalIgnoreCase)||number(p)==id).ToList();
                if(matches.Count==0&&id.Length>0)
                    matches=all.Where(p=>(names(p)??Enumerable.Empty<string>()).Any(x=>x!=null&&string.Equals(x.Trim(),id,StringComparison.OrdinalIgnoreCase))).ToList();
                if(matches.Count>1)
                    throw new InvalidOperationException(PawnForms+"; '"+id+"' matched "+matches.Count+" pawns: "+string.Join(", ",matches.Select(Label))+
                                                        " - name one by its ThingID");
                if(matches.Count==0)
                {
                    var c=all.Take(MaxCandidates).Select(Label).ToList();
                    throw new InvalidOperationException(PawnForms+"; '"+id+"' matched none. Candidates: "+(c.Count==0?"no pawn is spawned":string.Join(", ",c))+
                                                        (all.Count>MaxCandidates?" and "+(all.Count-MaxCandidates)+" more":""));
                }
                if(!selected.Contains(matches[0]))selected.Add(matches[0]);
            }
            return selected;
        }
    }
}
