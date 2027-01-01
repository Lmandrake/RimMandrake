#!/usr/bin/env python3
"""defs.py <StarWarsRaces dir>: the same small edits in either tree (main's src and the HanSolo run's mod)."""
import sys,json,re,pathlib
if '-h' in sys.argv or '--help' in sys.argv: sys.exit(print(__doc__))
M=pathlib.Path(sys.argv[1]); N=json.load(open(pathlib.Path(__file__).parent/'numbers.json'))
def v3(a): return f"({a[0]}, 0, {a[1]})"
def put(p,f):
    t=p.read_text(encoding='utf-8'); n=f(t); p.write_text(n,encoding='utf-8')
s,e,n=N['south'],N['east'],N['north']
hold=lambda k:"".join(f"<li>({r[0]}, {r[1]}, {r[2]}, {r[3]})</li>" for r in N[k]['hold'])
EXT=f"""    <modExtensions>
      <li Class="RimMandrake.StarWars.Races.RSW_PaintedEyes">
        <southRight>{v3(s['eyes']['-1'])}</southRight>
        <southLeft>{v3(s['eyes']['1'])}</southLeft>
        <east>{v3(e['eyes']['-1'])}</east>
      </li>
      <!-- The whole Hutt is this one picture, head to tail (RSW_OneBody.cs). The numbers come with the pictures: _artsrc/hutt_one_body/install.py prints them. -->
      <li Class="RimMandrake.StarWars.Races.RSW_OneBody">
        <canvas>3</canvas>
        <south>{v3(s['off'])}</south><east>{v3(e['off'])}</east><north>{v3(n['off'])}</north>
        <faceSouth>{v3(s['face'])}</faceSouth><faceEast>{v3(e['face'])}</faceEast><faceNorth>{v3(n['face'])}</faceNorth>
        <holdSouth>{hold('south')}</holdSouth>
        <holdEast>{hold('east')}</holdEast>
        <holdNorth>{hold('north')}</holdNorth>
        <asleep>RimMandrakeSW/Hutt/HuttAsleep</asleep>
        <dead>RimMandrakeSW/Hutt/HuttDead</dead>
        <dried>RimMandrakeSW/Hutt/HuttDried</dried>
        <eyes>RimMandrakeSW/Hutt/HuttEyes</eyes>
        <portraitScale>0.74</portraitScale>
        <portrait>(-0.06, 0, 0.03)</portrait>
        <wears><li>Belt</li></wears>
      </li>
    </modExtensions>
"""
def heads(t):
    for g in ('Female','Male'):
        i=t.index(f"<defName>RSW_{g}_Fathead</defName>"); j=t.index("</HeadTypeDef>",i); b=t[i:j]
        b=re.sub(r"<graphicPath>.*?</graphicPath>","<graphicPath>RimMandrakeSW/Hutt/Hutt</graphicPath>",b)
        b=re.sub(r" *<modExtensions>.*?</modExtensions>\n",lambda m:EXT,b,flags=re.S); t=t[:i]+b+t[j:]
    return t
put(M/'Defs/HeadTypeDefs/SW_HeadTypes.xml',heads)
def genes(t):
    for d,l,tx in (('RSW_Head_hutt','Hutt body','The body of a Hutt: one huge, wrinkled slug from the crown to the tip of the tail. The broad face grows straight out of the mass, with heavy-lidded eyes and a mouth that runs from one side to the other, and two short arms lie on the belly. Most people see it and start counting what they owe. No coat, armour or hat is cut for it: only a belt or a pack will go on. The gene gives only the shape. The money and the manners come from elsewhere.'),):
        i=t.index(f"<defName>{d}</defName>"); j=t.index("</GeneDef>",i); b=t[i:j]
        b=re.sub(r"<label>.*?</label>",f"<label>{l}</label>",b,count=1); b=re.sub(r"<description>.*?</description>",f"<description>{tx}</description>",b,count=1,flags=re.S); t=t[:i]+b+t[j:]
    return t
put(M/'Defs/GeneDefs/SW_Genes.xml',genes)
(M/'Patches/RSW_OneBody.xml').write_text('''<?xml version="1.0" encoding="utf-8"?>
<Patch>
  <!-- A people of one picture, head to tail (RSW_OneBody on its head type). These small workers stand on the nodes of the game's own tree; for everybody else each does nothing. A list that another mod already made
       is added to, never replaced. -->
'''+"".join(f'''  <Operation Class="PatchOperationConditional">
    <xpath>Defs/PawnRenderTreeDef[defName="Humanlike"]/{x}/subworkerClasses</xpath>
    <match Class="PatchOperationAdd">
      <xpath>Defs/PawnRenderTreeDef[defName="Humanlike"]/{x}/subworkerClasses</xpath>
      <value><li>RimMandrake.StarWars.Races.{c}</li></value>
    </match>
    <nomatch Class="PatchOperationAdd">
      <xpath>Defs/PawnRenderTreeDef[defName="Humanlike"]/{x}</xpath>
      <value><subworkerClasses><li>RimMandrake.StarWars.Races.{c}</li></subworkerClasses></value>
    </nomatch>
  </Operation>
''' for x,c in (('root','RSW_OneBodyRoot'),('root/children/li[tagDef="Body"]','RSW_OneBodyBody'),('root/children/li[tagDef="Head"]','RSW_OneBodyHead'),('root/children/li[tagDef="Body"]/children/li[overlayLayer="Body"]','RSW_OneBodyWounds'),('root/children/li[tagDef="Head"]/children/li[workerClass="PawnRenderNodeWorker_OverlayWounds"]','RSW_OneBodyHeadWounds')))+'''  <!-- His eyes in their own colour, over the picture that takes the colour of his skin. -->
  <Operation Class="PatchOperationAdd">
    <xpath>Defs/PawnRenderTreeDef[defName="Humanlike"]/root/children/li[tagDef="Head"]/children</xpath>
    <value>
      <li>
        <debugLabel>Eyes of a one-body people</debugLabel>
        <nodeClass>RimMandrake.StarWars.Races.RSW_OneBodyEyesNode</nodeClass>
        <workerClass>RimMandrake.StarWars.Races.RSW_OneBodyEyesWorker</workerClass>
        <rotDrawMode>Fresh, Rotting</rotDrawMode>
        <skipFlag>Eyes</skipFlag>
        <baseLayer>51.5</baseLayer>
      </li>
    </value>
  </Operation>
</Patch>
''',encoding='utf-8')
def setting(t):
    if 'huttsWearOnlyBelts' in t: return t
    t=t.replace("        public static bool rakataHair = true;\n","        public static bool rakataHair = true;\n        public static bool huttsWearOnlyBelts = true;\n",1)
    t=t.replace('''            Scribe_Values.Look(ref rakataHair, "rakataHair", true);\n''','''            Scribe_Values.Look(ref rakataHair, "rakataHair", true);\n            Scribe_Values.Look(ref huttsWearOnlyBelts, "huttsWearOnlyBelts", true);\n''',1)
    a='            if (Group(list, "New people"'; assert a in t
    t=t.replace(a,'''            if (Group(list, "What a Hutt wears", RimMandrake.Shared.SettingScope.Now, new[] { "huttsWearOnlyBelts" }))
            {
                list.CheckboxLabeled("Hutts wear only belts and packs", ref huttsWearOnlyBelts,
                    "Shipped default: ON. No clothes, armour or hats are cut for a body without shoulders and legs, so a Hutt puts on none, and is not "
                  + "ashamed to go without. Off: a Hutt can put them on and is protected by them, but they are still not drawn on the body.");
                list.GapLine();
            }

'''+a,1)
    return t
put(M/'Source/RSW_StarWarsRacesMod.cs',setting)
def proj(t):
    if 'RSW_OneBody.cs' not in t: t=t.replace('    <Compile Include="RSW_PaintedHeads.cs" />\n','    <Compile Include="RSW_PaintedHeads.cs" />\n    <Compile Include="RSW_OneBody.cs" />\n',1)
    return t
put(M/'Source/RSW_StarWarsRaces.csproj',proj)
