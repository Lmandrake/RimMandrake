using System;
using System.Collections.Generic;
using System.Linq;

namespace JawaBench.BridgeTools
{
    // Generic selection only. Native adapters supply actual loaded maps/pawns;
    // an explicit missing/ambiguous ID never means "ignore this original".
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
    }
}
