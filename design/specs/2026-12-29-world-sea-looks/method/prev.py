"""Offline picture of a sea shader, to <scratch>/out. Needs SEA_WORK=<scratch>, the folder that export.py filled."""
import argparse,re,json,os,struct,math
if __name__=='__main__':
    ask=argparse.ArgumentParser(description=__doc__); ask.add_argument('sea',choices=['grey','twi']); ask.add_argument('views',help='close, closemid, near, mid, globe, comma separated')
    ask.add_argument('out',help='the last part of the file name'); ask.add_argument('t',nargs='?',type=float,default=100.,help='the second of the clock'); ask.add_argument('frag',nargs='?',help='another shader file')
    ask=ask.parse_args()
os.environ.setdefault('GALLIUM_DRIVER','d3d12'); os.environ.setdefault('MESA_D3D12_DEFAULT_ADAPTER_NAME','NVIDIA')
import moderngl,numpy as np
from PIL import Image
S=os.environ.get('SH',os.path.join(os.path.dirname(os.path.abspath(__file__)),*['..']*4,'src/RimMandrake/TerminalBiomes/1.7/Shaders'))+'/'; W=os.environ['SEA_WORK']+'/'   # the folder that export.py filled
def src(n):
    s=open(S+n).read(); s=re.sub(r'#include "(.*?)"',lambda m:open(S+m[1]).read(),s)
    s=re.sub(r'layout\(set = 0, binding = 1\)','layout(std140, binding = 1)',s); s=re.sub(r'layout\(set = 2, binding = 0\)','layout(std140, binding = 0)',s)
    return re.sub(r'layout\(set = 2, binding = (\d)\) uniform sampler2D',r'layout(binding = \1) uniform sampler2D',s)
ctx=moderngl.create_standalone_context(backend='egl')
VS='''#version 450
layout(location=0) in vec3 p;layout(location=1) in vec2 uv;layout(location=2) in vec2 rs;uniform mat4 VP;
layout(location=0) out vec4 vColor;layout(location=1) out vec2 vUv;layout(location=2) out vec3 vWorldPos;
void main(){gl_Position=VP*vec4(p,1);vColor=vec4(rs.x,1,1,rs.y);vUv=uv;vWorldPos=p;}'''
VB='''#version 450
layout(location=0) in vec3 p;layout(location=1) in vec3 c;uniform mat4 VP;layout(location=0) out vec3 vc;
void main(){gl_Position=VP*vec4(p,1);vc=c;}'''
FB='#version 450\nlayout(location=0) in vec3 vc;layout(location=0) out vec4 o;void main(){o=vec4(distance(vc,vec3(38,60,86)/255.)<.01?vec3(.047,.098,.215):mix(vc,vec3(.44,.41,.36),.85),1);}'
pb=ctx.program(vertex_shader=VB,fragment_shader=FB)
base=ctx.vertex_array(pb,ctx.buffer(open(W+'base.bin','rb').read()),'p','c')
info=json.load(open(W+'info.json'))
SEA={'grey':('RM_GreySea','RM_WorldGreyMilk.frag.glsl'),'twi':('RM_TwilightSea','RM_WorldTwilightPanes.frag.glsl')}
w,h=int(os.environ.get('PW',1600)),int(os.environ.get('PH',1063))
def look(eye,fov):
    f=-eye/np.linalg.norm(eye);r=np.cross([0,1,0],f);r/=np.linalg.norm(r);u=np.cross(f,r)     # left-handed, as Unity
    V=np.eye(4);V[0,:3]=r;V[1,:3]=u;V[2,:3]=-f;V[:3,3]=-V[:3,:3]@eye;look.V=V
    d0=np.linalg.norm(eye);n,fr=(d0-100)*.6,d0+10;g=1/math.tan(math.radians(fov)/2)
    P=np.array([[g*h/w,0,0,0],[0,g,0,0],[0,0,(fr+n)/(n-fr),2*fr*n/(n-fr)],[0,0,-1,0]]);return P@V
fbo=ctx.framebuffer([ctx.texture((w,h),4,samples=4)],ctx.depth_renderbuffer((w,h),samples=4));out=ctx.framebuffer([ctx.texture((w,h),4)])
VIEW={'close':(127,(0.14,0)),'closemid':(127,(0.0,0.02)),'near':(215,(0,0)),'mid':(330,(0,0)),'globe':(700,(0,0))}
def tex(i,p):
    a=Image.open(p).convert('RGBA').transpose(Image.FLIP_TOP_BOTTOM); t=ctx.texture(a.size,4,a.tobytes()); t.build_mipmaps(); t.filter=(moderngl.LINEAR_MIPMAP_LINEAR,moderngl.LINEAR); t.anisotropy=2; t.use(i)
    return t
def shots(sea,views,name,t=100.,frag=None,texs=(),extra=None):
    b,fr=SEA[sea]; p=ctx.program(vertex_shader=VS,fragment_shader=src(frag or fr)); keep=[tex(i+1,x) for i,x in enumerate(texs)]
    va=ctx.vertex_array(p,ctx.buffer(open(W+b+'.bin','rb').read()),'p','uv','rs')
    for v in views:
        alt,off=VIEW[v]; m=np.array(info[b]['mean']);a=np.cross([0,1,0],m);a/=np.linalg.norm(a);e=np.cross(m,a);m=m+a*off[0]+e*off[1];m/=np.linalg.norm(m); VP=look(m*alt,20 if alt>200 else 25)
        fbo.use();ctx.clear(0,0,0,1);ctx.enable(moderngl.DEPTH_TEST);ctx.disable(moderngl.BLEND); pb['VP'].write(VP.T.astype('f4').tobytes());base.render()
        ctx.enable(moderngl.BLEND);ctx.blend_func=moderngl.SRC_ALPHA,moderngl.ONE_MINUS_SRC_ALPHA;fbo.depth_mask=False
        p['VP'].write(VP.T.astype('f4').tobytes()); u0=ctx.buffer(struct.pack('4f',1,1,1,1)+extra(t) if extra is not None else struct.pack('16f',1,1,1,1,7.2,0.05,0.12,1.8,1.4,0.75,1.22,0.,t,0,0,0) if sea=='twi' else struct.pack('8f',1,1,1,1,t,0,0,0));s=np.array(info[b]['mean']);s=s*1. if os.environ.get('NIGHT') else -s*.3-look.V[0,:3]*.95     # night, or the sun low in the east as the game has it
        u1=ctx.buffer(np.concatenate([s,[0],look.V.T.ravel(),VP.T.ravel()]).astype('f4').tobytes()); u0.bind_to_uniform_block(0);u1.bind_to_uniform_block(1)
        q=ctx.query(time=True)
        with q: va.render(); ctx.finish()
        fbo.depth_mask=True; ctx.copy_framebuffer(out,fbo)
        Image.frombytes('RGB',(w,h),out.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM).save(W+'out/%s_%s_%s.png'%(sea,v,name)); print(v,'%.2f ms'%(q.elapsed/1e6))
if __name__=='__main__':
    os.makedirs(W+'out',exist_ok=True)
    shots(ask.sea,ask.views.split(','),ask.out,ask.t,ask.frag,[W+'SaltMounds.png',W+'SaltCrystals.png'] if ask.sea=='grey' else [])
