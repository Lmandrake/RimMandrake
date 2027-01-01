#!/usr/bin/env python3
"""hutt_render.py jobs.json : [{mesh, view, out, size, samples, eyes(bool), look}] rendered with Cycles on the card."""
import bpy,sys,json,math,numpy as np
if '-h' in sys.argv or '--help' in sys.argv: sys.exit(print(__doc__))
from mathutils import Vector,Matrix
sys.path.insert(0,__file__.rsplit('/',1)[0])
import hutt_sdf as S
CAN=3.0          # the canvas is 3 squares wide
def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene; sc.render.engine='CYCLES'
    p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='CUDA'; p.get_devices()
    for d in p.devices: d.use=d.type=='CUDA'
    sc.cycles.device='GPU'; sc.render.film_transparent=True; sc.cycles.use_denoising=True; sc.cycles.denoiser='OPENIMAGEDENOISE'
    sc.view_settings.view_transform='Standard'; sc.render.image_settings.color_mode='RGBA'; sc.render.image_settings.color_depth='16'
    sc.view_settings.exposure=-.30; sc.cycles.max_bounces=6; sc.cycles.seed=3
    return sc
def hide(name):
    m=bpy.data.materials.new(name); m.use_nodes=True; N=m.node_tree.nodes; L=m.node_tree.links; b=N['Principled BSDF']
    a=N.new('ShaderNodeVertexColor'); a.layer_name='c'; 
    tc=N.new('ShaderNodeTexCoord')
    n1=N.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value=70; n1.inputs['Detail'].default_value=5; L.new(tc.outputs['Object'],n1.inputs['Vector'])
    vo=N.new('ShaderNodeTexVoronoi'); vo.feature='DISTANCE_TO_EDGE'; vo.inputs['Scale'].default_value=42; L.new(tc.outputs['Object'],vo.inputs['Vector'])
    mr=N.new('ShaderNodeMapRange'); mr.inputs[2].default_value=.12; L.new(vo.outputs['Distance'],mr.inputs[0]); mr.inputs[1].default_value=0
    b1=N.new('ShaderNodeBump'); b1.inputs['Strength'].default_value=.30; b1.inputs['Distance'].default_value=.006; L.new(n1.outputs['Fac'],b1.inputs['Height'])
    b2=N.new('ShaderNodeBump'); b2.inputs['Strength'].default_value=.22; b2.inputs['Distance'].default_value=.005; L.new(vo.outputs['Distance'],b2.inputs['Height']); L.new(b1.outputs['Normal'],b2.inputs['Normal'])
    L.new(b2.outputs['Normal'],b.inputs['Normal']); L.new(a.outputs['Color'],b.inputs['Base Color'])
    b.inputs['Roughness'].default_value=.46; b.inputs['Specular IOR Level'].default_value=.45
    b.inputs['Subsurface Weight'].default_value=.22; b.inputs['Subsurface Radius'].default_value=(.05,.03,.02); b.inputs['Subsurface Scale'].default_value=.5
    b.inputs['Coat Weight'].default_value=.20; b.inputs['Coat Roughness'].default_value=.22
    return m
def eye_mat(name,iris):
    """amber ball, dark rim, an upright slit"""
    m=bpy.data.materials.new(name); m.use_nodes=True; N=m.node_tree.nodes; L=m.node_tree.links; b=N['Principled BSDF']
    a=N.new('ShaderNodeVertexColor'); a.layer_name='c'; L.new(a.outputs['Color'],b.inputs['Base Color']); L.new(a.outputs['Color'],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=.35
    b.inputs['Roughness'].default_value=.12; b.inputs['Coat Weight'].default_value=1.; b.inputs['Coat Roughness'].default_value=.03
    return m
def mesh(name,v,f,c,mat):
    me=bpy.data.meshes.new(name); me.vertices.add(len(v)); me.vertices.foreach_set('co',v.astype(np.float32).ravel())
    me.loops.add(len(f)*3); me.loops.foreach_set('vertex_index',f.astype(np.int32).ravel()); me.polygons.add(len(f))
    me.polygons.foreach_set('loop_start',np.arange(0,len(f)*3,3,dtype=np.int32)); me.polygons.foreach_set('loop_total',np.full(len(f),3,np.int32))
    me.update(); me.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    at=me.color_attributes.new('c','FLOAT_COLOR','POINT'); at.data.foreach_set('color',np.hstack([c,np.ones((len(c),1))]).astype(np.float32).ravel())
    me.materials.append(mat); o=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(o); return o
def eyeball(s,c,n,u,v,look,iris):
    """look: (side, up) in degrees"""
    la=np.linspace(0,np.pi,90); lo=np.linspace(0,2*np.pi,140,endpoint=False); A,B=np.meshgrid(la,lo,indexing='ij')
    nn=n.copy(); a,b=np.radians(look[0]-10*s),np.radians(look[1])      # both pupils stand a little inward: he looks at you; 
    Rz=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]]); nn=Rz@nn+np.array([0,0,np.tan(b)]); nn/=np.linalg.norm(nn)
    vv=np.cross([0,0,1],nn); vv/=np.linalg.norm(vv); uu=np.cross(nn,vv)
    r=S.EYE_R; p=np.array(c)+r*(np.cos(A)[...,None]*nn+np.sin(A)[...,None]*(np.cos(B)[...,None]*vv+np.sin(B)[...,None]*uu))
    px=np.sin(A)*np.cos(B); py=np.sin(A)*np.sin(B); q=np.sin(np.minimum(A,np.pi/2))
    iris=np.array(iris); edge=iris*np.array([.42,.25,.18]); k=np.clip((q-.50)/.42,0,1)[...,None]
    ray=.5+.5*np.sin(B*23+3*np.sin(B*5)); col=iris*(1-.30*(ray*(q>.18))[...,None])*(1-k)+edge*k
    col=col*(1+.35*np.exp(-((q-.30)/.12)**2)[...,None])
    sl=((px/.115)**2+(py/.66)**2)<1; col[sl&(A<np.pi/2)]=(.008,.006,.006)
    P=p.reshape(-1,3); C=np.clip(col.reshape(-1,3),0,1); H,W=A.shape; i=np.arange(H*W).reshape(H,W); a=i[:-1]; b_=i[1:]
    F_=np.concatenate([np.stack([a,b_,np.roll(b_,-1,1)],-1).reshape(-1,3),np.stack([a,np.roll(b_,-1,1),np.roll(a,-1,1)],-1).reshape(-1,3)])
    return P,F_,C
VIEW=dict(east=(0,12,(-.03,0,.72)),south=(90,12,(0,-.18,.72)),north=(-90,13,(0,-.18,.70)))
def camera(sc,view,size):
    yaw,pitch,ctr=VIEW[view]
    # east: seen from his right side (he faces the right edge of the picture): camera at -y
    az={'east':-90,'south':0,'north':180}[view]
    a,p=math.radians(az),math.radians(pitch); d=Vector((math.cos(a)*math.cos(p),math.sin(a)*math.cos(p),math.sin(p)))
    cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=CAN; o=bpy.data.objects.new('c',cam); bpy.context.collection.objects.link(o)
    o.location=Vector(ctr)+d*8; o.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); sc.camera=o; sc.render.resolution_x=sc.render.resolution_y=size
    return a,o
def light(a,cam):
    def area(rel,e,size,col=(1,1,1)):
        l=bpy.data.lights.new('l','AREA'); l.energy=e; l.size=size; l.color=col; o=bpy.data.objects.new('l',l); bpy.context.collection.objects.link(o)
        R=Matrix.Rotation(a,3,'Z'); w=R@Vector(rel); o.location=Vector((.1,0,.7))+w; o.rotation_euler=(-w).to_track_quat('-Z','Y').to_euler()
    # rel: x to the viewer, y to the right of the picture, z up
    area((3.0,-1.6,4.6),300,2.6,(1,.985,.95)); area((4.5,2.8,1.2),70,4,(.92,.96,1)); area((-3.2,1.2,3.2),150,2.4,(.95,.98,1)); area((3,0,-1.5),22,4)
    w=bpy.data.worlds.new('w'); bpy.context.scene.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.55,.58,.62,1); w.node_tree.nodes['Background'].inputs[1].default_value=.42
def run(j,cache={}):
    sc=clear(); d=np.load(j['mesh']); pose=dict(S.REST); pose.update(json.loads(str(d['pose'])))
    o=mesh('hutt',d['v'],d['f'],d['c'],hide('hide'))
    eo=[]
    if j.get('eyes',True):
        m=eye_mat('eye',j.get('iris',(.93,.36,.03)))
        for s,c,n,u,v in S.eyes(pose):
            P,F_,C=eyeball(s,c,n,u,v,j.get('look',(0,0)),j.get('iris',(.93,.36,.03))); eo.append(mesh('eye%d'%s,P,F_,C,m))
    a,cam=camera(sc,j['view'],j.get('size',1024)); light(a,cam); sc.cycles.samples=j.get('samples',96)
    if j.get('crop'):
        x0,y0,x1,y1=j['crop']; r=sc.render; r.use_border=True; r.use_crop_to_border=False; r.border_min_x=x0; r.border_max_x=x1; r.border_min_y=1-y1; r.border_max_y=1-y0
    if j.get('only')=='eyes': o.is_holdout=True
    if j.get('only')=='hide':
        for e in eo: e.hide_render=True
    sc.render.filepath=j['out']; bpy.ops.render.render(write_still=True); print('done',j['out'],flush=True)
if __name__=='__main__':
    for j in json.load(open(sys.argv[1])): run(j)
