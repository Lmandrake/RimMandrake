// NOT-COMPILED: fixture edge that needs Environmental Hazards, which this build does not reference.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimWorld;
using Verse;
using Verse.AI;
using RimMandrake.EnvironmentalHazards;

namespace RimMandrake.Property
{
    // Native edge for the saved accountability fixture. SeedOwner is preparation;
    // Take enters the real domain spine. No method writes the witness service.
    public static class RM_PropertyEvidenceObservation
    {
        private static string Q(string value) => RM_RuntimeEvidenceExports.Quote(value);
        private static string C(IntVec3 cell) => RM_RuntimeEvidenceExports.Cell(cell);
        private static string B(bool value) => value ? "true" : "false";
        private static string Id(Pawn pawn) => pawn.thingIDNumber.ToString();
        private static string Error(Exception error) => "{\"ok\":false,\"why\":"+Q(error.Message)+"}";

        private static Dictionary<string,Thing> Index()
        {
            var index=new Dictionary<string,Thing>();
            foreach(Map map in Find.Maps)
            {
                var things=new List<Thing>();
                ThingOwnerUtility.GetAllThingsRecursively(map,ThingRequest.ForGroup(ThingRequestGroup.Everything),things);
                foreach(Thing thing in things)
                {
                    if(thing==null||thing.Destroyed)continue;
                    index[thing.ThingID]=thing;index[thing.thingIDNumber.ToString()]=thing;
                    if(thing is Corpse corpse && corpse.InnerPawn!=null)
                    {
                        Pawn inner=corpse.InnerPawn;index[inner.ThingID]=inner;index[Id(inner)]=inner;
                    }
                }
            }
            return index;
        }
        private static Thing Pick(Dictionary<string,Thing> index,string id)
        {
            if(!index.TryGetValue(id,out Thing thing))throw new ArgumentException("original thing absent: "+id);
            return thing;
        }
        private static Map Active()
        {
            if(Verse.Current.ProgramState!=ProgramState.Playing||Find.CurrentMap==null)
                throw new InvalidOperationException("no active playing map");
            return Find.CurrentMap;
        }
        private static string Native(Map map,Thing target,Pawn actor,int maximum,string[] selected,Dictionary<string,Thing> index)
        {
            if(maximum<=0)throw new ArgumentException("positive declared native bound required");
            var observers=map.mapPawns.AllPawnsSpawned.Where(p=>p!=actor).ToList();
            int population=observers.Count;
            foreach(string id in selected)
            {
                if(string.IsNullOrEmpty(id))continue;
                Pawn observer=Pick(index,id) as Pawn;
                if(observer==null)throw new ArgumentException("observer is not a pawn: "+id);
                if(observer!=actor&&!observers.Contains(observer))observers.Add(observer);
            }
            if(observers.Count>maximum)throw new InvalidOperationException("native observer bound exceeded");
            IntVec3 source=target.PositionHeld;float radius=PropertySettings.witnessRadius;
            if(float.IsNaN(radius)||float.IsInfinity(radius)||radius<0f)throw new InvalidOperationException("invalid actual witness radius");
            var rows=new List<string>();
            foreach(Pawn observer in observers)
            {
                bool local=observer.Spawned&&observer.Map==map;
                rows.Add("{\"id\":"+Q(Id(observer))+",\"map\":"+Q((observer.MapHeld)?.uniqueID.ToString())+
                    ",\"cell\":"+C(observer.Position)+",\"alive\":"+B(!observer.Dead)+",\"spawned\":"+B(observer.Spawned)+
                    ",\"downed\":"+B(observer.Downed)+",\"awake\":"+B(observer.Awake())+
                    ",\"humanlike\":"+B(observer.RaceProps?.Humanlike==true)+
                    ",\"range_source\":"+B(local&&observer.Position.InHorDistOf(source,radius))+
                    ",\"range_actor\":"+B(local&&observer.Position.InHorDistOf(actor.Position,radius))+
                    ",\"los_source\":"+B(local&&GenSight.LineOfSight(observer.Position,source,map))+
                    ",\"los_actor\":"+B(local&&GenSight.LineOfSight(observer.Position,actor.Position,map))+"}");
            }
            return "{\"tick\":"+Find.TickManager.TicksGame+",\"map\":"+Q(map.uniqueID.ToString())+
                ",\"map_size\":["+map.Size.x+","+map.Size.z+"],\"population\":"+population+",\"complete\":true"+
                ",\"actor\":"+Q(Id(actor))+",\"thing\":"+Q(target.ThingID)+",\"source\":"+C(source)+
                ",\"actor_cell\":"+C(actor.Position)+",\"actor_present\":"+B(actor.Spawned&&!actor.Dead&&actor.Map==map)+
                ",\"property_enabled\":"+B(PropertySettings.perceptionEnabled)+",\"shared_enabled\":"+B(RM_WitnessSettings.enabled)+
                ",\"observers\":["+string.Join(",",rows)+"]}";
        }
        public static string SeedOwner(string argument)
        {
            try
            {
                Map map=Active();var fields=(argument??"").Split(';');
                if(fields.Length!=2)throw new ArgumentException("use originalThingId;originalOwnerPawnId");
                var index=Index();Thing target=Pick(index,fields[0]);Pawn owner=Pick(index,fields[1]) as Pawn;
                if(owner==null||owner.Map!=map||target.MapHeld!=map)throw new ArgumentException("owner/thing not on current map");
                var record=PropertyEngine.RecordTransfer(target,ClaimantRef.OfPawn(owner),ClaimBasis.Gifted,1f,Find.TickManager.TicksGame);
                if(record==null)throw new InvalidOperationException("property ledger unavailable");
                return "{\"ok\":true,\"thing\":"+Q(target.ThingID)+",\"owner\":"+Q(Id(owner))+"}";
            }
            catch(Exception error){return Error(error);}
        }
        private static string Observe(string argument,bool take)
        {
            try
            {
                Map map=Active();var fields=(argument??"").Split(';');
                if(fields.Length!=4||!int.TryParse(fields[2],out int maximum))
                    throw new ArgumentException("use originalThingId;originalActorPawnId;nativeBound;observerIds");
                var index=Index();Thing target=Pick(index,fields[0]);Pawn actor=Pick(index,fields[1]) as Pawn;
                if(actor==null||!actor.Spawned||actor.Dead||actor.Downed||actor.Map!=map||target.MapHeld!=map)
                    throw new ArgumentException("live actor/thing not on current map");
                string native=Native(map,target,actor,maximum,fields[3].Split(','),index);
                string before=RM_RuntimeEvidenceExports.Read();
                if(!take)return "{\"ok\":true,\"native\":"+native+",\"store\":"+before+"}";
                TakingEvent receipt=PropertyEngine.Fire(new TakingEvent(target,ClaimantRef.OfPawn(actor),TakingAct.Take,Find.TickManager.TicksGame));
                string witnesses=receipt.Witnesses==null?"null":"["+string.Join(",",receipt.Witnesses.Select(p=>Q(Id(p))))+"]";
                return "{\"schema\":1,\"source\":\"property_spine\",\"native\":"+native+
                    ",\"event\":{\"tick\":"+receipt.Tick+",\"actor\":"+Q(Id(receipt.Actor.Pawn))+
                    ",\"thing\":"+Q(receipt.Thing.ThingID)+",\"authorized\":"+B(receipt.WasAuthorized)+
                    ",\"witnesses\":"+witnesses+"},\"before\":"+before+",\"after\":"+RM_RuntimeEvidenceExports.Read()+"}";
            }
            catch(Exception error){return Error(error);}
        }
        public static string Snapshot(string argument)=>Observe(argument,false);
        public static string Take(string argument)=>Observe(argument,true);
    }
}
