"""Exact installed native targeting bodies with non-engine edge stubs.

No native constructor, Unity player, Find or uninitialized native thing runs.
The four method bodies are compiled verbatim; only their world/LOS/ideology
edges are plain fixtures. The shipped policy is compiled when it exists.
"""
from pathlib import Path
import hashlib,json,os,subprocess,tempfile
HERE=Path(__file__).resolve().parent


def extract(text,signature):
    start=text.index(signature);brace=text.index('{',start);depth=0
    for end in range(brace,len(text)):
        depth+=(text[end]=='{')-(text[end]=='}')
        if depth==0:return text[start:end+1]
    raise AssertionError('actual native body incomplete: '+signature)


def path(name):
    return HERE/'Source'/('Kernel' if name.endswith('Kernel.cs') else '')/name


def run():
    kernel=path('RM_RippleTargetingKernel.cs');policy=kernel.read_text() if kernel.exists() else ''
    keep='RimMandrake.LeaningScrub.RM_RippleTargetingKernel.KeepTarget(engine,on,player,ours,hidden)' if policy else 'engine'
    kernel_text=policy+'\n'+(HERE/'Source/Kernel/RM_RippleKernel.cs').read_text()
    edge=path('RM_RippleTargeting.cs');edge_text=edge.read_text() if edge.exists() else ''
    methods=''
    for name in ('PlayerShot','Keep','ShotAfter','TargetAfter','DesignateAfter','HuntBefore'):
        if not edge_text:break
        start=edge_text.index('public static ',edge_text.index('public static '+('bool' if name in ('PlayerShot','Keep','HuntBefore') else 'void')+' '+name))
        brace=edge_text.index('{',start);semi=edge_text.index(';',start)
        methods+=edge_text[start:semi+1]+'\n' if semi<brace else extract(edge_text,edge_text[start:edge_text.index('(',start)+1])+'\n'
    for version in ('1.6.4871','1.7.5028'):
        base=Path('/mnt/d/ClaudeWork/build/rimworld-source')/version/'Assembly-CSharp'
        files={'verb':base/'Verse/Verb.cs','params':base/'RimWorld/TargetingParameters.cs','designator':base/'RimWorld/Designator_Hunt.cs','worker':base/'RimWorld/WorkGiver_HunterHunt.cs'}
        text={k:p.read_text() for k,p in files.items()}
        bodies={k:extract(text[k],signature) for k,signature in [('verb','public virtual bool CanHitTargetFrom('),('params','public bool CanTarget('),('designator','public override AcceptanceReport CanDesignateThing('),('worker','public override bool HasJobOnThing(')]}
        fields=text['params'].split('public class TargetingParameters')[1].split('public bool CanTarget(')[0].split('{',1)[1]
        stubs='''using System;using System.Collections.Generic;
class IntVec3{} class ShootLine{} enum ThingCategory{None,Pawn,Building,Plant,Item}
interface ITargetingSource{} class StatDef{} class Ideo {public bool IsVeneratedAnimal(Pawn p)=>false;}
class FactionDef{public bool humanlikeFaction;} class Faction{public FactionDef def=new FactionDef();public bool IsPlayer;public static Faction OfPlayer=new Faction{IsPlayer=true};public bool HostileTo(Faction f)=>false;}
class Race{public bool IsMechanoid,Animal=true,Humanlike;} class BuildingProps{public bool isTargetable=true;} class Def{public bool IsDoor,isAutoAttackableMapObject=true,AffectsRegions=true;public ThingCategory category=ThingCategory.Pawn;public BuildingProps building=new BuildingProps();}
class Thing {public Def def=new Def();public int HitPoints=10,MaxHitPoints=10;public bool FlammableNow=true;public Faction Faction;}
class Pawn:Thing {public Health health;public bool Own=true,OwnDisrupted;public Pawn(){health=new Health(this);}public bool Invisible=true,Downed,IsSubhuman,IsEntity,IsColonistPlayerControlled,IsColonist,IsPrisonerOfColony,IsSlaveOfColony;public Corpse Corpse;public Race RaceProps=new Race();public Faction HomeFaction,HostFaction;public bool IsSlave;public Ideo Ideo;public MentalStateDef MentalStateDef;public bool IsPsychologicallyInvisible()=>Invisible;public bool AnimalOrWildMan()=>true;public bool NonHumanlikeOrWildMan()=>true;public bool IsPrisonerInPrisonCell()=>false;public bool IsBloodfeeder()=>false;public float GetStatValue(StatDef s)=>1;public bool ReserveAllowed=true;public bool CanReserve(Thing t,int a,int b,object c,bool d)=>ReserveAllowed;public object Named(string s)=>this;}
class Corpse:Thing{public Pawn InnerPawn;} class MentalStateDef{public bool IsAggro;}
class LocalTargetInfo {public Thing Thing;public Pawn Pawn=>Thing as Pawn;public LocalTargetInfo(Thing t){Thing=t;}}
class TargetInfo {public Thing Thing;public TargetInfo(Thing t){Thing=t;}}
static class ThingSelectionUtility{public static bool SelectableByMapClick(Thing t)=>true;} static class ModsConfig{public static bool BiotechActive=true,RoyaltyActive=true;} static class MechRepairUtility{public static bool CanRepair(Pawn p)=>true;} static class StatDefOf{public static StatDef PsychicSensitivity=new StatDef();} static class ThingDefOf{public static Def Fire=new Def(),Plant_TreeAnima=new Def();} static class Log{public static void Error(string s){throw new Exception(s);}}
class Verb:ITargetingSource {public Thing caster=new Pawn{Faction=Faction.OfPlayer};public Thing Caster=>caster;public bool IsMeleeAttack;public bool Harmful=true;public bool HarmsHealth()=>Harmful;public Pawn CasterPawn=>caster as Pawn;public TargetingParameters targetParams=new TargetingParameters();public bool Blocked;bool ApparelPreventsShooting()=>Blocked;bool TryFindShootLineFromTo(IntVec3 root,LocalTargetInfo t,out ShootLine line){line=new ShootLine();return !Blocked;} VERB }
static class Hostility {public static bool HostileTo(this Thing a,Thing b)=>false;}
class TargetingParameters {FIELDS PARAMS}
struct AcceptanceReport {public bool Accepted;public static implicit operator AcceptanceReport(bool v)=>new AcceptanceReport{Accepted=v};}
class Manager{public bool Designated;public object DesignationOn(Thing p,object d)=>Designated?new object():null;}
class Map {public Manager designationManager=new Manager();}
class BaseDesignator {public virtual AcceptanceReport CanDesignateThing(Thing t)=>false;}
class Designator:BaseDesignator {public Map Map=new Map();public object Designation=new object();DESIGNATOR}
class BaseWorker {public virtual bool HasJobOnThing(Pawn pawn,Thing t,bool forced=false)=>false;}
static class HistoryEventUtility {public static bool IsKillingInnocentAnimal(Pawn a,Pawn b)=>false;}
static class HistoryEventDefOf {public static object KilledInnocentAnimal,HuntedVeneratedAnimal;}
static class HistoryEventArgsNames{public static string Doer="Doer";}
class Health {public Set hediffSet;public Health(Pawn p){hediffSet=new Set(p);}}class Set{Pawn p;public Set(Pawn p){this.p=p;}public bool HasHediff(Def d)=>p.Own;public Hediff GetFirstHediffOfDef(Def d)=>p.Own?new Hediff(p):null;}class Hediff{Pawn p;public Hediff(Pawn p){this.p=p;}public T TryGetComp<T>() where T:class=>new HediffComp_Invisibility(p) as T;}class HediffComp_Invisibility{Pawn p;public HediffComp_Invisibility(Pawn p){this.p=p;}public bool PsychologicallyVisible=>p.OwnDisrupted||!p.Invisible;}
class HistoryEvent {public HistoryEvent(object d,object a){}public bool Notify_PawnAboutToDo_Job()=>true;}
class Work:BaseWorker {public Map Map=new Map();bool CanFindHuntingPosition(Pawn a,Pawn b)=>true;WORKER}
static class DesignationDefOf{public static object Hunt=new object();}
'''.replace('VERB',bodies['verb']).replace('FIELDS',fields).replace('PARAMS',bodies['params']).replace('DESIGNATOR',bodies['designator']).replace('WORKER',bodies['worker'])
        # Native WorkGiver reads pawn.Map; it is an edge fixture, not Find.
        stubs=stubs.replace('public Corpse Corpse;', 'public Map Map=new Map();public Corpse Corpse;')
        policy=kernel_text
        if methods:policy+='\nnamespace RimMandrake.LeaningScrub {public static class RM_WindCalendar {public static bool On(bool v)=>v&&RM_LeaningScrubSettings.modEnabled;}public static class RM_LeaningScrubSettings{public static bool rippleEnabled=true,modEnabled=true;}internal static class RM_LeaningScrubDefOf{public static Def RM_RippleHidden=new Def();}internal static class RM_RippleTargeting{'+methods+'}}'
        program='''class Program {static int cases,bad;static void C(bool v){cases++;if(!v)bad++;}
static bool Keep(bool engine,bool on,bool player,bool ours,bool hidden)=>KEEP;
static int Main(){var p=new Pawn();var v=new Verb();var target=new LocalTargetInfo(p);var des=new Designator();var work=new Work();var hunter=new Pawn();hunter.Map.designationManager.Designated=true;
bool shot=v.CanHitTargetFrom(new IntVec3(),target),pick=v.targetParams.CanTarget(new TargetInfo(p),v),hunt=des.CanDesignateThing(p).Accepted,existing=work.HasJobOnThing(hunter,p,true);
Console.WriteLine("native unpatched nonhostile wild channels shot="+shot+" target="+pick+" designate="+hunt+" existingHunt="+existing);C(shot&&pick&&hunt&&existing);
ACTUAL_EDGES
C(!Keep(shot,true,true,true,true));C(!Keep(pick,true,true,true,true));C(!Keep(hunt,true,true,true,true));C(!Keep(existing,true,true,true,true));
for(int flags=0;flags<32;flags++){bool e=(flags&1)!=0,on=(flags&2)!=0,player=(flags&4)!=0,ours=(flags&8)!=0,hidden=(flags&16)!=0;
 bool got=Keep(e,on,player,ours,hidden);if(!e)C(!got);else if(!on||!player||!ours||!hidden)C(got);else C(!got);}
p.Invisible=false;C(v.CanHitTargetFrom(new IntVec3(),target));C(Keep(true,true,true,true,false));v.Blocked=true;C(!v.CanHitTargetFrom(new IntVec3(),target));C(!Keep(false,true,true,true,false));
Console.WriteLine("native Ripple targeting worst="+bad+" incorrect channels limit=0 cases="+cases);return bad==0?0:1;}}
'''.replace('KEEP',keep).replace('ACTUAL_EDGES', '''
RimMandrake.LeaningScrub.RM_RippleTargeting.ShotAfter(v,target,ref shot);RimMandrake.LeaningScrub.RM_RippleTargeting.TargetAfter(new TargetInfo(p),v,ref pick);AcceptanceReport d=hunt;RimMandrake.LeaningScrub.RM_RippleTargeting.DesignateAfter(p,ref d);hunt=d.Accepted;hunter.Faction=Faction.OfPlayer;if(RimMandrake.LeaningScrub.RM_RippleTargeting.HuntBefore(hunter,p,ref existing))existing=work.HasJobOnThing(hunter,p,true);C(!shot&&!pick&&!hunt&&!existing);
for(int flags=0;flags<32;flags++) {bool engine=(flags&1)!=0,on=(flags&2)!=0,player=(flags&4)!=0,ours=(flags&8)!=0,hidden=(flags&16)!=0;
 p.Own=ours;p.Invisible=hidden;v.caster.Faction=player?Faction.OfPlayer:new Faction();hunter.Faction=v.caster.Faction;hunter.ReserveAllowed=engine;v.Blocked=!engine;v.targetParams.canTargetAnimals=engine;des.Map.designationManager.Designated=!engine;
 RimMandrake.LeaningScrub.RM_LeaningScrubSettings.modEnabled=on;RimMandrake.LeaningScrub.RM_LeaningScrubSettings.rippleEnabled=on;
 bool a=v.CanHitTargetFrom(new IntVec3(),target),b=v.targetParams.CanTarget(new TargetInfo(p),v);AcceptanceReport c=des.CanDesignateThing(p);bool e=false;
 RimMandrake.LeaningScrub.RM_RippleTargeting.ShotAfter(v,target,ref a);RimMandrake.LeaningScrub.RM_RippleTargeting.TargetAfter(new TargetInfo(p),v,ref b);RimMandrake.LeaningScrub.RM_RippleTargeting.DesignateAfter(p,ref c);
 if(RimMandrake.LeaningScrub.RM_RippleTargeting.HuntBefore(hunter,p,ref e))e=work.HasJobOnThing(hunter,p,true);
 bool attack=engine&&!(on&&player&&ours&&hidden),designate=engine&&!(on&&ours&&hidden);C(a==attack);C(b==attack);C(e==attack);C(c.Accepted==designate);
}
p.Own=true;p.Invisible=true;v.Blocked=false;v.caster.Faction=Faction.OfPlayer;v.targetParams.canTargetAnimals=true;RimMandrake.LeaningScrub.RM_LeaningScrubSettings.modEnabled=true;RimMandrake.LeaningScrub.RM_LeaningScrubSettings.rippleEnabled=true;
v.IsMeleeAttack=true;bool melee=true;RimMandrake.LeaningScrub.RM_RippleTargeting.ShotAfter(v,target,ref melee);C(melee);v.IsMeleeAttack=false;v.Harmful=false;bool utility=true;RimMandrake.LeaningScrub.RM_RippleTargeting.ShotAfter(v,target,ref utility);C(utility);
v.Harmful=true;p.Invisible=true;p.Own=true;p.OwnDisrupted=true;bool unrelated=true;RimMandrake.LeaningScrub.RM_RippleTargeting.ShotAfter(v,target,ref unrelated);C(unrelated);p.OwnDisrupted=false;
v.Harmful=true;p.Invisible=false;v.Blocked=false;
''' if methods else '')
        geometry=r"""
// All heading regions plus dense neighborhoods of rounded-cell ties. Actual
// shipped InLee decides each physical wall/reversed/beyond/furniture case.
// Actual UI range .10..1.50 in .05 steps; adjacent float regions
// below/on/above normal and doubled Gale size boundaries.
for(int step=2;step<=30;step++){float maximum=step/20f;
 foreach(float size in new[]{float.Epsilon,MathF.BitDecrement(maximum),maximum,MathF.BitIncrement(maximum),MathF.BitDecrement(2*maximum),2*maximum,MathF.BitIncrement(2*maximum)})
 for(int flags=0;flags<128;flags++){bool on=(flags&1)!=0,wild=(flags&2)!=0,downed=(flags&4)!=0,cover=(flags&8)!=0,gale=(flags&16)!=0,stall=(flags&32)!=0,moving=(flags&64)!=0;
 bool actual=RimMandrake.LeaningScrub.RM_RippleKernel.Hidden(on,wild,downed,cover,size,maximum,gale,stall,moving);
 if(!on||!wild||downed||!cover)C(!actual);else if(size>(gale?2*maximum:maximum))C(!actual);else if(stall&&moving)C(!actual);else C(actual);
 }}
var angles=new List<double>();for(int i=0;i<10000;i++)angles.Add(i*Math.PI*2/10000);
for(int k=1;k<=RimMandrake.LeaningScrub.RM_RippleKernel.WakeLength;k++)for(int half=0;half<k;half++) {
 double theta=Math.Acos((half+.5)/k);for(int q=0;q<4;q++)for(int n=-32;n<=32;n++)angles.Add(q*Math.PI/2+theta+n*1e-7);
}
foreach(double angle in angles){float dx=(float)Math.Cos(angle),dz=(float)Math.Sin(angle);bool horizontal=Math.Abs(dx)>=Math.Abs(dz);int sign=(horizontal?dx:dz)>=0?1:-1;
 foreach(int half in new[]{1,2,4,12,24})for(int side=-half;side<=half;side++){
  int x=horizontal?0:side,z=horizontal?side:0;
  Func<int,int,bool> wall=(a,b)=>(horizontal?a:b)==-sign&&Math.Abs(horizontal?b:a)<=half+2;
  Func<int,int,bool> reverse=(a,b)=>(horizontal?a:b)==sign&&Math.Abs(horizontal?b:a)<=half+2;
  C(RimMandrake.LeaningScrub.RM_RippleKernel.InLee(x,z,dx,dz,RimMandrake.LeaningScrub.RM_RippleKernel.WakeLength,wall));
  C(!RimMandrake.LeaningScrub.RM_RippleKernel.InLee(x,z,dx,dz,RimMandrake.LeaningScrub.RM_RippleKernel.WakeLength,reverse));
  C(!RimMandrake.LeaningScrub.RM_RippleKernel.InLee(x+(horizontal?sign*6:0),z+(horizontal?0:sign*6),dx,dz,RimMandrake.LeaningScrub.RM_RippleKernel.WakeLength,wall));
  C(!RimMandrake.LeaningScrub.RM_RippleKernel.InLee(x,z,dx,dz,RimMandrake.LeaningScrub.RM_RippleKernel.WakeLength,(a,b)=>false));
 }
}
"""
        program=program.replace('Console.WriteLine("native Ripple targeting worst=',geometry+'Console.WriteLine("native Ripple targeting worst=')
        with tempfile.TemporaryDirectory(prefix='ripple-native-target-') as tmp:
            p=Path(tmp);(p/'Program.cs').write_text(stubs+'\n'+policy+'\n'+program)
            (p/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems><WarningLevel>0</WarningLevel></PropertyGroup><ItemGroup><Compile Include="Program.cs"/></ItemGroup></Project>')
            r=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(p/'check.csproj'),'--verbosity','quiet'],env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
            print(json.dumps(dict(version=version,native_body_sha256={k:hashlib.sha256(v.encode()).hexdigest() for k,v in bodies.items()},source_paths={k:str(v) for k,v in files.items()},shipped_policy=str(kernel) if policy else 'ABSENT'),sort_keys=True))
            if r.returncode:return r.returncode
    return 0

def t_native_player_targeting():
    assert run()==0,'actual native targeting/shipped policy/geometry refused'

def main():
    t_native_player_targeting()
    return 0

if __name__=='__main__':raise SystemExit(main())
