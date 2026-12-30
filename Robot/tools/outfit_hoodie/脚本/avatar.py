# 用法：python avatar.py <Yuki_outfit1.glb 的路径>，在脚本旁边生成 Yuki_人台_cm.obj
import os,sys
W=os.path.join(os.path.dirname(os.path.abspath(__file__)),'')
sys.path.insert(0,W); os.makedirs(W+'out',exist_ok=True)
# 给 Marvelous Designer 用的人台：真实的头颈、前臂和手、腿，加上按校服量出来的躯干和上臂，合成一个光滑的整体
import bpy,bmesh,numpy as np,sys,time
from hoodie_base import *
import view
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=os.path.abspath(sys.argv[1]))
def grab(n):
    o=bpy.data.objects[n]; bm=bmesh.new(); bm.from_mesh(o.data)
    if bm.verts.layers.shape: 
        for k in list(bm.verts.layers.shape.keys()): bm.verts.layers.shape.remove(bm.verts.layers.shape[k])
    bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5)
    bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary],sides=0)
    bmesh.ops.triangulate(bm,faces=bm.faces); bm.verts.index_update()
    r=np.array([v.co for v in bm.verts]),np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free(); return r
body,face=grab('Yuki_Outfit01_Body'),grab('Yuki_Face.001')
bpy.ops.wm.read_factory_settings(use_empty=True)
h=.005; P,o=grid((-.62,.62),(-.16,.21),(.88,1.54),h)
# 前臂开口处真实的中心和粗细，上臂的管子对着它接
bv=body[0]; R_=bv[(bv[:,0]>.24)]; al=(R_-EL)@fd
def ring(t):
    q=R_[np.abs(al-t)<.008]; c=(q.min(0)+q.max(0))/2; r=np.linalg.norm((q-c)-np.outer((q-c)@fd,fd),axis=1); print('ring',t,len(q),c.round(3),np.percentile(r,[10,50,90]).round(3)); return c,np.median(r)
print('fore start',al.min()); c1,r1=ring(al.min()+.022); c2,r2=ring(al.min()+.045)
Q=P.copy(); Q[...,0]=np.abs(Q[...,0]); ss0=lambda x,a,b: (lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
T=tor(P,BODY,2.2)+.012*(1-ss0(P[...,2],1.05,1.125))
b=smin(T,tube(Q,[np.array([.06,.064,1.402]),SH-np.array([0,0,.004]),SH+(c1-SH)*.6,c1,c2],[.036,.042,.039,r1,r2-.004]),.05)
b=np.maximum(b,np.maximum(P[...,2]-1.47,1.035-P[...,2])); q=np.abs(P[...,0]); along=((np.stack([q,P[...,1],P[...,2]],-1)-EL)@fd); b=np.maximum(b,along-(al.min()+.05))
tv,tf=mc(b,o,h)
vs=[];fs=[];k=0
for v,f in (body,face,(tv,tf)): vs.append(v);fs.append(f+k);k+=len(v)
A=mesh('Yuki_Avatar',np.concatenate(vs),np.concatenate(fs))
bpy.context.view_layer.objects.active=A; A.select_set(True)
m=A.modifiers.new('r','REMESH'); m.mode='VOXEL'; m.voxel_size=.0032; bpy.ops.object.modifier_apply(modifier='r')
bm=bmesh.new(); bm.from_mesh(A.data)
# 只留最大的一块，再磨平
seen=set(); best=[]
for v in bm.verts:
    if v in seen: continue
    st=[v]; seen.add(v); c=[]
    while st:
        a=st.pop(); c.append(a)
        for e in a.link_edges:
            w=e.other_vert(a)
            if w not in seen: seen.add(w); st.append(w)
    if len(c)>len(best): best=c
s=set(best); bmesh.ops.delete(bm,geom=[v for v in bm.verts if v not in s],context='VERTS')
for i in range(25): bmesh.ops.smooth_vert(bm,verts=[v for v in bm.verts if abs(v.co.x)<.40 and v.co.z<1.50],factor=.5,use_axis_x=True,use_axis_y=True,use_axis_z=True)
print('verts',len(bm.verts),'open edges',sum(e.is_boundary for e in bm.edges),'nonmanifold',sum(not e.is_manifold for e in bm.edges)); bm.to_mesh(A.data); bm.free()
import scipy.sparse as sp
n=len(A.data.vertices); X=np.array([v.co for v in A.data.vertices],float); E=np.array([e.vertices[:] for e in A.data.edges])
Ad=sp.csr_matrix((np.ones(2*len(E)),(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),(n,n)); Ad=sp.diags(1/np.asarray(Ad.sum(1)).ravel())@Ad
ss=lambda x,a,b: (lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
ax=np.abs(X[:,0]); wa=ss(ax,.16,.24)*(1-ss(ax,.35,.42)); wt=(1-ss(ax,.18,.22))*ss(X[:,2],.92,.98)*(1-ss(X[:,2],1.38,1.43)); w=np.maximum(wa,wt)[:,None]
for i in range(260):
    X+=w*.5*(Ad@X-X); X-=w*.515*(Ad@X-X)
A.data.vertices.foreach_set('co',X.astype(np.float32).ravel()); A.data.update()
for p in A.data.polygons: p.use_smooth=True
c=np.array([v.co for v in A.data.vertices]); print('size m',c.min(0).round(3),c.max(0).round(3))
bpy.ops.wm.obj_export(filepath=W+'Yuki_人台_cm.obj',export_selected_objects=True,global_scale=100,forward_axis='NEGATIVE_Z',up_axis='Y',export_materials=False,export_uv=False)
view.setup((560,800))
for i,az in enumerate((0,90,180)): view.shot(W+f'out/av_{i}.png',az,(0,0,.88),1.85)
