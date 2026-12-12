using System.Collections.Generic;
using System.Text;
using Verse;
using Verse.AI;
using RimWorld;
using HarmonyLib;

namespace RimMandrake.EnvironmentalHazards
{
    // Bridge calls Read(), StartRoute("pawnThingId,maxFrames"), ReadRoute("")
    // and StopRoute(""). These observe/capture; none calls Observe, Record,
    // Moved, or a job/permission writer. The maxFrames is the scenario's
    // declared capture length. Overflow is explicit and cannot pass a check.
    public static class RM_RuntimeEvidenceExports
    {
        public static string Quote(string s) => s==null ? "null" : "\""+s.Replace("\\","\\\\").Replace("\"","\\\"").Replace("\n","\\n").Replace("\r","\\r")+"\"";
        public static string Cell(IntVec3 c) => "["+c.x+","+c.z+"]";
        public static string PawnId(Pawn p) => p==null ? "null" : Quote(p.thingIDNumber.ToString());
        public static string Read()
        {
            Map map=Find.CurrentMap;
            if(map==null) return "{\"error\":\"no current map\"}";
            var e=map.GetComponent<RM_MapComponent_WitnessEvidence>();
            var b=new StringBuilder("{\"tick\":"+Find.TickManager.TicksGame+",\"map\":"+Quote(map.uniqueID.ToString())+",\"acts\":[");
            bool comma=false;
            foreach(var a in e.Acts)
            {
                if(comma)b.Append(','); comma=true;
                b.Append("{\"id\":").Append(a.id).Append(",\"kind\":").Append(Quote(a.kind))
                    .Append(",\"tick\":").Append(a.tick).Append(",\"bookkeeping_maker\":").Append(PawnId(a.maker))
                    .Append(",\"source\":").Append(Cell(a.source)).Append(",\"maker_cell_at_act\":").Append(Cell(a.actorCell))
                    .Append(",\"direct_observers\":[");
                for(int i=0;i<a.directObservers.Count;i++)
                {
                    if(i>0)b.Append(',');
                    b.Append("{\"observer\":").Append(PawnId(a.directObservers[i]))
                        .Append(",\"cell_at_act\":").Append(Cell(a.observerCells[i])).Append(",\"awake\":true,\"los\":true}");
                }
                b.Append("]}");
            }
            b.Append("],\"traces\":["); comma=false;
            foreach(var t in e.Traces)
            {
                if(comma)b.Append(','); comma=true;
                b.Append("{\"act\":").Append(t.act).Append(",\"id\":").Append(t.sequence)
                    .Append(",\"previous\":").Append(t.previous).Append(",\"tick\":").Append(t.tick)
                    .Append(",\"cell\":").Append(Cell(t.cell)).Append('}');
            }
            b.Append("],\"contacts\":["); comma=false;
            foreach(var c in e.Contacts)
            {
                if(comma)b.Append(','); comma=true;
                b.Append("{\"observer\":").Append(PawnId(c.observer)).Append(",\"act\":").Append(c.act)
                    .Append(",\"trace\":").Append(c.trace).Append(",\"identified\":").Append(c.identified?"true":"false")
                    .Append(",\"justified\":").Append(c.justified).Append(",\"cell\":").Append(Cell(c.cell)).Append('}');
            }
            b.Append("]}"); return b.ToString();
        }
        // Separate raw-world channel. This tap reads the act's real caller,
        // awake/LOS/positions; it never asks the evidence service who knows it.
        public static void EndTick_Postfix()
        {
            foreach(Map map in Find.Maps)
            {
                map.GetComponent<RM_MapComponent_PerceptionCapture>().CaptureFrame();
                map.GetComponent<RM_MapComponent_RouteCapture>().CaptureFrame();
            }
        }
        [HarmonyPriority(Priority.Last)]
        public static void FireFact_Postfix(IntVec3 c,Map map,Thing instigator,bool __result)
        {
            if(__result && map!=null && instigator is Pawn maker)
                map.GetComponent<RM_MapComponent_PerceptionCapture>().Act("fire",maker,c);
        }
        public static string StartWitness(string argument)
        {
            if(Find.CurrentMap==null)return "FAIL no current map";
            return Find.CurrentMap.GetComponent<RM_MapComponent_PerceptionCapture>().Begin(argument);
        }
        public static string ReadWitness()=>Find.CurrentMap==null?"FAIL no current map":
            Find.CurrentMap.GetComponent<RM_MapComponent_PerceptionCapture>().Read();
        public static string StopWitness()
        {
            if(Find.CurrentMap==null)return "FAIL no current map";
            var capture=Find.CurrentMap.GetComponent<RM_MapComponent_PerceptionCapture>();
            capture.Stop(); return capture.Read();
        }
        public static string StartRoute(string argument)
        {
            Map map=Find.CurrentMap;
            if(map==null)return "FAIL no current map";
            string[] fields=(argument??"").Split(',');
            if(fields.Length!=2 || !int.TryParse(fields[0],out int id) || !int.TryParse(fields[1],out int max) || max<=0)
                return "FAIL use pawnThingId,positiveDeclaredFrameCount";
            Pawn pawn=null;
            foreach(Pawn candidate in map.mapPawns.AllPawnsSpawned)
                if(candidate.thingIDNumber==id) {pawn=candidate;break;}
            if(pawn==null)return "FAIL pawn not on current map";
            return map.GetComponent<RM_MapComponent_RouteCapture>().Begin(pawn,max);
        }
        public static string ReadRouteState(string argument)
        {
            if(Find.CurrentMap==null)return "FAIL no current map";
            foreach(Pawn p in Find.CurrentMap.mapPawns.AllPawnsSpawned)
                if(p.thingIDNumber.ToString()==argument)
                    return "{\"pawn\":"+PawnId(p)+",\"job\":"+Quote(p.CurJob?.loadID.ToString())+
                        ",\"map\":"+Quote(p.Map.uniqueID.ToString())+",\"token\":"+
                        ((p.jobs.curDriver as RM_JobDriver_ExpeditionRoute)?.ReadToken(p)??"null")+"}";
            return "FAIL pawn not on current map";
        }
        public static string ReadRoute() => Find.CurrentMap==null ? "FAIL no current map"
            : Find.CurrentMap.GetComponent<RM_MapComponent_RouteCapture>().Read();
        public static void JobStarted_Postfix(Pawn ___pawn, Job newJob)
        {
            if(___pawn?.Map != null && ___pawn.CurJob==newJob)
                ___pawn.Map.GetComponent<RM_MapComponent_RouteCapture>().Event(___pawn,"start",newJob.loadID,null);
        }
        public static void JobCleanup_Prefix(Pawn ___pawn,JobCondition condition)
        {
            if(___pawn?.Map != null && ___pawn.CurJob != null)
                ___pawn.Map.GetComponent<RM_MapComponent_RouteCapture>().Event(___pawn,
                    condition==JobCondition.Succeeded?"finish":"cancel",___pawn.CurJob.loadID,condition.ToString());
        }
        public static string StopRoute()
        {
            if(Find.CurrentMap==null)return "FAIL no current map";
            var capture=Find.CurrentMap.GetComponent<RM_MapComponent_RouteCapture>();
            capture.Stop(); return capture.Read();
        }
    }
    public sealed class RM_MapComponent_PerceptionCapture : MapComponent
    {
        private readonly List<Pawn> observers=new List<Pawn>();
        private readonly List<string> acts=new List<string>(), frames=new List<string>();
        private int maximum;
        private bool active, overflow;
        public RM_MapComponent_PerceptionCapture(Map map):base(map){}
        private static string B(bool value)=>value?"true":"false";
        private static string Q(string value)=>RM_RuntimeEvidenceExports.Quote(value);
        private static string C(IntVec3 value)=>RM_RuntimeEvidenceExports.Cell(value);
        public string Begin(string argument)
        {
            if(active)return "FAIL a witness capture is already active";
            var parts=(argument??"").Split(';');
            if(parts.Length!=2 || !int.TryParse(parts[1],out int max) || max<=0)return "FAIL use observerIds;positiveDeclaredFrames";
            var selected=new List<Pawn>();
            foreach(var id in parts[0].Split(','))
            {
                Pawn found=null;
                foreach(Pawn p in map.mapPawns.AllPawnsSpawned)if(p.thingIDNumber.ToString()==id){found=p;break;}
                if(found==null)return "FAIL observer not on map: "+id;
                selected.Add(found);
            }
            observers.Clear();observers.AddRange(selected);maximum=max;acts.Clear();frames.Clear();overflow=false;active=true;
            return "OK witness capture started";
        }
        public void Stop()=>active=false;
        public void Act(string kind,Pawn maker,IntVec3 source)
        {
            if(!active)return;
            if(acts.Count>=maximum){overflow=true;active=false;return;}
            var readings=new List<string>();
            foreach(Pawn p in observers)
                readings.Add("{\"observer\":"+Q(p.thingIDNumber.ToString())+",\"cell\":"+C(p.Position)+
                    ",\"awake\":"+B(p.Spawned&&!p.Dead&&!p.Downed&&p.Awake())+
                    ",\"los_source\":"+B(p.Spawned&&p.Map==map&&GenSight.LineOfSight(p.Position,source,map))+
                    ",\"los_maker\":"+B(p.Spawned&&maker.Spawned&&p.Map==map&&maker.Map==map&&GenSight.LineOfSight(p.Position,maker.Position,map))+"}");
            acts.Add("{\"tick\":"+Find.TickManager.TicksGame+",\"kind\":"+Q(kind)+",\"maker\":"+Q(maker.thingIDNumber.ToString())+
                ",\"maker_cell\":"+C(maker.Position)+",\"maker_present\":"+B(maker.Spawned&&!maker.Dead&&maker.Map==map)+
                ",\"maker_map\":"+Q(maker.Map==null?"unspawned":maker.Map.uniqueID.ToString())+",\"source\":"+C(source)+",\"map\":"+Q(map.uniqueID.ToString())+
                ",\"observers\":["+string.Join(",",readings)+"],\"production\":"+RM_RuntimeEvidenceExports.Read()+"}");
        }
        public void CaptureFrame()
        {
            if(!active)return;
            if(frames.Count>=maximum){overflow=true;active=false;return;}
            var world=new List<string>();
            var evidence=map.GetComponent<RM_MapComponent_WitnessEvidence>();
            foreach(Pawn p in observers)
            {
                var makers=new List<string>();
                foreach(var a in evidence.Acts)
                    makers.Add("{\"act\":"+a.id+",\"maker\":"+RM_RuntimeEvidenceExports.PawnId(a.maker)+
                        ",\"maker_cell\":"+C(a.maker?.Position??IntVec3.Invalid)+
                        ",\"present\":"+B(a.maker!=null&&a.maker.Spawned&&!a.maker.Dead&&a.maker.Map==map)+
                        ",\"los\":"+B(p.Spawned&&p.Map==map&&a.maker!=null&&a.maker.Spawned&&a.maker.Map==map&&GenSight.LineOfSight(p.Position,a.maker.Position,map))+"}");
                var trails=new List<string>();
                foreach(var t in evidence.Traces)
                    trails.Add("{\"id\":"+t.sequence+",\"cell\":"+C(t.cell)+",\"los\":"+
                        B(p.Spawned&&p.Map==map&&GenSight.LineOfSight(p.Position,t.cell,map))+"}");
                world.Add("{\"observer\":"+RM_RuntimeEvidenceExports.PawnId(p)+",\"cell\":"+C(p.Position)+
                    ",\"present\":"+B(p.Spawned&&!p.Dead&&p.Map==map)+",\"awake\":"+B(p.Spawned&&!p.Dead&&!p.Downed&&p.Awake())+
                    ",\"makers\":["+string.Join(",",makers)+"],\"trails\":["+string.Join(",",trails)+"]}");
            }
            // Capture the production projection separately from world facts.
            // Neither channel can alter knowledge or a pawn's job.
            frames.Add("{\"tick\":"+Find.TickManager.TicksGame+",\"world\":["+string.Join(",",world)+
                "],\"production\":"+RM_RuntimeEvidenceExports.Read()+"}");
        }
        public string Read()=>"{\"active\":"+B(active)+",\"overflow\":"+B(overflow)+",\"acts\":["+
            string.Join(",",acts)+"],\"frames\":["+string.Join(",",frames)+"]}";
    }
    public sealed class RM_MapComponent_RouteCapture : MapComponent
    {
        private Pawn pawn;
        private readonly List<string> frames=new List<string>();
        private readonly List<string> events=new List<string>();
        private int maximum;
        private bool overflow, active;
        public RM_MapComponent_RouteCapture(Map map):base(map){}
        public string Begin(Pawn target,int max)
        {
            if(active)return "FAIL a route capture is already active";
            pawn=target; maximum=max; overflow=false; active=true; frames.Clear(); events.Clear();
            return "OK capture started; declared frames="+max;
        }
        public void Stop()=>active=false;
        public void Event(Pawn target,string kind,int job,string detail)
        {
            if(!active || target!=pawn)return;
            if(events.Count>=maximum) {overflow=true;active=false;return;}
            events.Add("{\"tick\":"+Find.TickManager.TicksGame+",\"kind\":"+RM_RuntimeEvidenceExports.Quote(kind)+
                ",\"job\":"+RM_RuntimeEvidenceExports.Quote(job.ToString())+",\"detail\":"+RM_RuntimeEvidenceExports.Quote(detail)+"}");
        }
        public void CaptureFrame()
        {
            if(!active)return;
            if(frames.Count>=maximum) {overflow=true; active=false;return;}
            if(pawn==null || !pawn.Spawned || pawn.Map!=map) {frames.Add("{\"kind\":\"depart\",\"tick\":"+Find.TickManager.TicksGame+"}"); active=false;return;}
            var job=pawn.CurJob;
            string token=(pawn.jobs.curDriver as RM_JobDriver_ExpeditionRoute)?.ReadToken(pawn)??"null";
            frames.Add("{\"tick\":"+Find.TickManager.TicksGame+",\"pawn\":"+RM_RuntimeEvidenceExports.PawnId(pawn)+
                ",\"map\":"+RM_RuntimeEvidenceExports.Quote(map.uniqueID.ToString())+",\"cell\":"+RM_RuntimeEvidenceExports.Cell(pawn.Position)+
                ",\"job\":"+RM_RuntimeEvidenceExports.Quote(job?.loadID.ToString())+",\"task\":"+RM_RuntimeEvidenceExports.Quote(job?.def?.defName)+
                ",\"armed_contact\":"+(map.GetComponent<MapComponent_ContactVenom>().ArmedForRoutine(pawn.Position)?"true":"false")+
                ",\"token\":"+token+"}");
        }
        public string Read()=>"{\"active\":"+(active?"true":"false")+",\"overflow\":"+(overflow?"true":"false")+
            ",\"declared_frames\":"+maximum+",\"events\":["+string.Join(",",events)+"],\"frames\":["+string.Join(",",frames)+"]}";
    }
}
