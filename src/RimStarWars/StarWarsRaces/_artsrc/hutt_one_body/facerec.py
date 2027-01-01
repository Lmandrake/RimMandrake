#!/usr/bin/env python3
"""facerec.py <Faces dir> : the record of the Hutt's living face, from parts.json (install.py), in place of the head, neck and torso of before; the two records of the young go (a child is the same body, smaller)."""
import json,re,sys,pathlib,shutil
if '-h' in sys.argv or '--help' in sys.argv: sys.exit(print(__doc__))
M=pathlib.Path(sys.argv[1]); P=json.load(open(pathlib.Path(__file__).parent/'parts.json')); N=json.load(open(pathlib.Path(__file__).parent/'numbers.json'))
T='RM_Faces/People/Hutt/'
def at(k,v):
    b=P.get(f'{k}_{v}'); return '' if b is None else f'<{v}Pos>({b[0]}, {b[1]})</{v}Pos><{v}Size>({b[2]}, {b[3]})</{v}Size>'
def li(kind,tex,key,layer=None,more='',pre=''): return f'<li><kind>{kind}</kind>{pre}<tex>{T}{tex}</tex>'+at(key,'south')+at(key,'east')+more+(f'<layer>{layer}</layer>' if layer else '')+'<grows>false</grows></li>'
def eye(v,s): x,y=N[v]['eyes'][s]; return .5+x/3,.5-y/3
def mark(kind,tex,ps,pe,w,h):
    f=lambda a,b:f'({a:.4f}, {b:.4f})'
    return f'''      <li>
        <kind>{kind}</kind>
        <tex>RM_Faces/Marks/{tex}</tex>
        <southPos>{f(*ps)}</southPos>
        <southSize>{f(w,h)}</southSize>
        <eastPos>{f(*pe)}</eastPos>
        <eastSize>{f(w*.85,h)}</eastSize>
        <shader>Transparent</shader>
        <grows>false</grows>
      </li>
'''
sr,sl,er=eye('south','-1'),eye('south','1'),eye('east','-1')
slot=lambda c,w:f'<li><key>{c}</key><label>{c}</label><weight>{w}</weight><parts>'+li('EyeRight',f'eyeR_{c}',f'eyeR_{c}',57.2,'<shader>Cutout</shader><own>true</own>')+li('EyeLeft',f'eyeL_{c}',f'eyeL_{c}',57.2,'<shader>Cutout</shader><own>true</own>')+'</parts></li>'
R=f'''  <RM_Faces.RM_FaceDef>
    <defName>RM_Face_Hutt</defName>
    <label>Hutt</label>
    <!-- One body of one picture, head to tail (Star Wars Races, RSW_OneBody): the face is a small part of a picture three squares wide, and it has no neck to tilt on. Only eyes, lids, brow and mouth move. -->
    <headPaths><li>RimMandrakeSW/Hutt/Hutt</li></headPaths>
    <paintedEyes>true</paintedEyes>
    <headActs>false</headActs>
    <parts>
      <!-- wounds -->
{mark('MarkBruise','bruise',(sl[0]+.035,sl[1]+.062),(er[0]-.055,er[1]+.062),.055,.042)}{mark('MarkScar','scar',(sr[0]-.002,sr[1]+.004),(er[0],er[1]+.004),.052,.082)}      <!-- /wounds -->
      {li('Loss','lost_eyeR','lostR',None,'','<loss>EyeR</loss>')}
      {li('Loss','lost_eyeL','lostL',None,'','<loss>EyeL</loss>')}
      {li('Brow','brow','brow',53.5)}
      {li('EyeRight','lidR','lidR',57.4)}
      {li('EyeLeft','lidL','lidL',57.4)}
      {li('Mouth','jaw','jaw',55.6)}
    </parts>
    <slots><li><key>eyes</key><label>eyes</label><options>{slot('amber',4)}{slot('orange',2)}</options></li></slots>
  </RM_Faces.RM_FaceDef>
'''
def cut(t,name): return re.subn(r'  <RM_Faces\.RM_FaceDef>\s*<defName>'+name+r'</defName>.*?</RM_Faces\.RM_FaceDef>\n',lambda m:R if name=='RM_Face_Hutt' else '',t,flags=re.S)
f=M/'Defs/RM_FaceDefs_Many.xml'; t,n=cut(f.read_text(),'RM_Face_Hutt'); assert n==1,n; f.write_text(t)
f=M/'Defs/RM_FaceDefs_YoungMoved.xml'; t=f.read_text()
for k in('RM_Face_HuttKid','RM_Face_HuttYouth'): t,n=cut(t,k); print(k,n)
f.write_text(t)
for d in('Textures/RM_Faces/People/HuttKid','Textures/RM_Faces/People/HuttYouth','Textures/RM_Faces/Bodies/Hutt'): shutil.rmtree(M/d,ignore_errors=True)
(M/'Patches/RM_Faces_HuttTail.xml').unlink(missing_ok=True)
