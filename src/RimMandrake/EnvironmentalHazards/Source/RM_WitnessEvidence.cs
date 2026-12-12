using System;
using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    public sealed class RM_EvidenceAct : IExposable
    {
        public int id, tick;
        public string kind;
        public Pawn maker;
        public IntVec3 source, actorCell;
        public List<Pawn> directObservers = new List<Pawn>();
        public List<IntVec3> observerCells = new List<IntVec3>();
        public void ExposeData()
        {
            Scribe_Values.Look(ref id,"id"); Scribe_Values.Look(ref tick,"tick");
            Scribe_Values.Look(ref kind,"kind"); Scribe_References.Look(ref maker,"maker");
            Scribe_Values.Look(ref source,"source"); Scribe_Values.Look(ref actorCell,"actorCell");
            Scribe_Collections.Look(ref directObservers,"directObservers",LookMode.Reference);
            Scribe_Collections.Look(ref observerCells,"observerCells",LookMode.Value);
            if(Scribe.mode==LoadSaveMode.PostLoadInit) { directObservers=directObservers??new List<Pawn>(); observerCells=observerCells??new List<IntVec3>(); }
        }
    }
    public sealed class RM_EvidenceTrace : IExposable
    {
        public int act, sequence, previous, tick;
        public IntVec3 cell;
        public void ExposeData()
        {
            Scribe_Values.Look(ref act,"act"); Scribe_Values.Look(ref sequence,"sequence");
            Scribe_Values.Look(ref previous,"previous",-1); Scribe_Values.Look(ref tick,"tick");
            Scribe_Values.Look(ref cell,"cell");
        }
    }
    public sealed class RM_EvidenceContact : IExposable
    {
        public Pawn observer;
        public int act, trace = -1, justified;
        public bool identified;
        public IntVec3 cell;
        public void ExposeData()
        {
            Scribe_References.Look(ref observer,"observer"); Scribe_Values.Look(ref act,"act");
            Scribe_Values.Look(ref trace,"trace",-1); Scribe_Values.Look(ref justified,"justified");
            Scribe_Values.Look(ref identified,"identified"); Scribe_Values.Look(ref cell,"cell");
        }
    }

    // Typed event adapters share this one map store. Read methods never grant
    // knowledge. Only direct perception and local continuous traces update it.
    public sealed class RM_MapComponent_WitnessEvidence : MapComponent
    {
        private List<RM_EvidenceAct> acts = new List<RM_EvidenceAct>();
        private List<RM_EvidenceTrace> traces = new List<RM_EvidenceTrace>();
        private List<RM_EvidenceContact> contacts = new List<RM_EvidenceContact>();
        private int nextId = 1, nextTrace = 1;
        public RM_MapComponent_WitnessEvidence(Map map) : base(map) { }
        private int Now => Find.TickManager.TicksGame;
        private bool Present(Pawn p) => p != null && p.Spawned && p.Map == map && !p.Dead;
        private bool Sees(Pawn p, IntVec3 c, float radius) => Present(p) && !p.Downed && p.Awake()
            && radius >= 0f && p.Position.InHorDistOf(c, radius) && GenSight.LineOfSight(p.Position,c,map);
        private RM_EvidenceAct Act(int id) => acts.Find(x => x.id == id);
        private bool Valid(RM_EvidenceAct a) => a != null && Present(a.maker)
            && (RM_WitnessKernel.Fresh(a.tick, Now, RM_WitnessSettings.traceHorizon)
                || traces.Exists(t=>t.act==a.id && RM_WitnessKernel.Fresh(t.tick,Now,RM_WitnessSettings.traceHorizon)));

        public int Record(string kind, Pawn maker, IntVec3 cell, IEnumerable<Pawn> observers, float radius)
        {
            if (!RM_WitnessSettings.enabled || !Present(maker) || !cell.InBounds(map)) return -1;
            Prune();
            var act = new RM_EvidenceAct { id=nextId++, tick=Now, kind=kind, maker=maker, source=cell, actorCell=maker.Position };
            acts.Add(act);
            AddTrace(act, maker.Position, -1);
            if (observers != null) foreach (Pawn observer in observers)
            {
                if (observer==maker) continue;
                // A spread fire carrying a distant original instigator is
                // not a newly witnessed act by that instigator.
                if (!RM_WitnessKernel.Direct(true, Present(observer), observer != null && !observer.Downed && observer.Awake(),
                    observer != null && observer.Position.InHorDistOf(cell, radius), observer != null && Sees(observer,cell,radius) && Sees(observer,maker.Position,radius),
                    RM_WitnessKernel.ActAtSource(kind,maker.Position.AdjacentTo8WayOrInside(cell)))) continue;
                act.directObservers.Add(observer); act.observerCells.Add(observer.Position);
                contacts.RemoveAll(x => x.observer == observer && Act(x.act)?.kind == kind);
                contacts.Add(new RM_EvidenceContact { observer=observer, act=act.id, identified=true,
                    justified=Now, cell=maker.Position });
            }
            Prune();
            return act.id;
        }

        private void AddTrace(RM_EvidenceAct act, IntVec3 cell, int previous)
        {
            traces.Add(new RM_EvidenceTrace { act=act.id, sequence=nextTrace++, previous=previous, tick=Now, cell=cell });
        }

        // Called after a real movement, not from observer/debug reads.
        public void Moved(Pawn maker, IntVec3 from, IntVec3 to)
        {
            if (!RM_WitnessSettings.enabled || !Present(maker) || from == to) return;
            foreach (var act in acts)
            {
                if (act.maker != maker || !Valid(act)) continue;
                var last = traces.FindLast(t => t.act == act.id);
                if (traces.Exists(t=>t.act==act.id && t.cell==to && (long)Now-t.tick < RM_WitnessSettings.sampleTicks)) continue;
                int prev = last != null && last.cell == from && RM_WitnessKernel.Continuous(from.x,from.z,to.x,to.z)
                    ? last.sequence : -1;
                AddTrace(act,to,prev);
            }
            Prune();
        }

        public void Observe(Pawn observer, string kind)
        {
            if (!RM_WitnessSettings.enabled || !Present(observer) || observer.Downed || !observer.Awake()) return;
            Prune();
            var contact = contacts.Find(x => x.observer == observer && Act(x.act)?.kind == kind);
            if (contact == null)
            {
                // Acquisition begins at the physical source of an event, never
                // a remote endpoint indexed by maker identity.
                foreach (var trace in traces)
                {
                    var act = Act(trace.act);
                    if (!Valid(act) || !act.actorCell.AdjacentTo8WayOrInside(act.source)
                        || !RM_WitnessKernel.SameKind(kind,act.kind) || trace.cell != act.actorCell || trace.previous != -1
                        || !Sees(observer,trace.cell,RM_WitnessSettings.trailRadius)) continue;
                    contact = new RM_EvidenceContact { observer=observer, act=act.id, trace=trace.sequence,
                        justified=Now, cell=trace.cell, identified=false };
                    contacts.Add(contact); break;
                }
                if (contact == null) return;
            }
            var current = Act(contact.act);
            if (!Valid(current)) return;
            if (contact.identified && Sees(observer,current.maker.Position,RM_WitnessSettings.witnessRadius))
            {
                contact.cell=current.maker.Position; contact.justified=Now;
            }
            else
            {
                foreach (var trace in traces)
                {
                    bool linked = contact.trace < 0 ? trace.cell == contact.cell && trace.previous == -1 : trace.previous == contact.trace;
                    if (!RM_WitnessKernel.Follow(RM_WitnessKernel.Fresh(trace.tick,Now,RM_WitnessSettings.traceHorizon),
                        observer.Position.InHorDistOf(trace.cell,RM_WitnessSettings.trailRadius),
                        Sees(observer,trace.cell,RM_WitnessSettings.trailRadius), linked, trace.act == contact.act)) continue;
                    contact.trace=trace.sequence; contact.cell=trace.cell; contact.justified=Now;
                    // Identity follows physical contact with the trail's actual
                    // maker, not the existence of its internal bookkeeping ID.
                    if (current.maker.Position.InHorDistOf(trace.cell,1f)
                        && Sees(observer,current.maker.Position,RM_WitnessSettings.trailRadius)) contact.identified=true;
                    break;
                }
            }
        }

        // Evidence destination, never a global current actor-position lookup.
        public bool Destination(Pawn observer, string kind, out IntVec3 cell, out Pawn visibleMaker)
        {
            cell=IntVec3.Invalid; visibleMaker=null;
            if (!RM_WitnessSettings.enabled) return false;
            var c=contacts.Find(x=>x.observer==observer && RM_WitnessKernel.SameKind(kind,Act(x.act)?.kind));
            var a=c == null ? null : Act(c.act);
            if (c == null || !Valid(a) || !Present(observer)
                || !RM_WitnessKernel.ContactAlive(c.justified,Now,RM_WitnessSettings.contactLoss)) return false;
            cell=c.cell;
            if (c.identified && Sees(observer,a.maker.Position,RM_WitnessSettings.witnessRadius)) visibleMaker=a.maker;
            return true;
        }

        public List<Pawn> DirectWitnesses(int actId)
        {
            var result=new List<Pawn>();
            foreach(var c in contacts) if(c.act==actId && c.identified && c.justified==Now && Present(c.observer)) result.Add(c.observer);
            return result;
        }

        private void Prune()
        {
            acts.RemoveAll(a=>!Valid(a));
            while(acts.Count>Math.Max(0,RM_WitnessSettings.maxEvents)) acts.RemoveAt(0);
            traces.RemoveAll(t=>Act(t.act)==null || !RM_WitnessKernel.Fresh(t.tick,Now,RM_WitnessSettings.traceHorizon));
            while(traces.Count>Math.Max(0,RM_WitnessSettings.maxTraces)) traces.RemoveAt(0);
            contacts.RemoveAll(c=>!Present(c.observer) || Act(c.act)==null
                || !RM_WitnessKernel.ContactAlive(c.justified,Now,RM_WitnessSettings.contactLoss)
                || (c.trace>=0 && !traces.Exists(t=>t.sequence==c.trace && t.act==c.act)));
        }
        public override void MapComponentTick() { if (Now%60==0) Prune(); }
        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Collections.Look(ref acts,"rmEvidenceActs",LookMode.Deep);
            Scribe_Collections.Look(ref traces,"rmEvidenceTraces",LookMode.Deep);
            Scribe_Collections.Look(ref contacts,"rmEvidenceContacts",LookMode.Deep);
            Scribe_Values.Look(ref nextId,"rmEvidenceNextId",1); Scribe_Values.Look(ref nextTrace,"rmEvidenceNextTrace",1);
            if (Scribe.mode==LoadSaveMode.PostLoadInit) { acts=acts??new List<RM_EvidenceAct>(); traces=traces??new List<RM_EvidenceTrace>(); contacts=contacts??new List<RM_EvidenceContact>(); }
        }
        public IReadOnlyList<RM_EvidenceAct> Acts => acts.AsReadOnly();
        public IReadOnlyList<RM_EvidenceTrace> Traces => traces.AsReadOnly();
        public IReadOnlyList<RM_EvidenceContact> Contacts => contacts.AsReadOnly();
    }
}
