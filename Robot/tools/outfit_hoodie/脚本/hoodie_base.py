# 第 1 步：卫衣主体的基础形（只有躯干和袖子，开好领口、下摆、袖口），存成 s1.blend
# 需要：pip install bpy numpy scipy scikit-image；用法：python hoodie_base.py
import os,sys
W=os.path.join(os.path.dirname(os.path.abspath(__file__)),'')
sys.path.insert(0,W); os.makedirs(W+'out',exist_ok=True)
import bpy, bmesh, numpy as np, math, time
from skimage import measure
SH=np.array([.112,.068,1.394]); EL=np.array([.284,.087,1.231]); WR=np.array([.459,.056,1.068])
fd=(WR-EL)/np.linalg.norm(WR-EL)
# 躯干截面：z, 半宽 a, 前 y, 后 y
BODY=np.array([[.90,.150,-.050,.125],[.97,.146,-.055,.130],[1.03,.130,-.068,.116],[1.09,.108,-.072,.090],[1.13,.098,-.074,.080],[1.18,.099,-.076,.084],[1.23,.100,-.080,.092],[1.28,.106,-.086,.104],[1.33,.110,-.086,.112],[1.355,.108,-.072,.114],[1.38,.103,-.046,.113],[1.405,.092,-.030,.110],[1.43,.070,-.004,.108],[1.46,.045,.012,.103],[1.52,.036,.018,.095]])
# 卫衣（宽松，箱形）
HOOD=np.array([[.90,.144,-.096,.136],[1.012,.146,-.097,.136],[1.026,.151,-.102,.139],[1.042,.161,-.112,.146],[1.07,.163,-.114,.146],[1.12,.156,-.108,.132],[1.18,.147,-.103,.121],[1.24,.140,-.102,.122],[1.29,.137,-.104,.126],[1.33,.134,-.100,.127],[1.36,.129,-.084,.127],[1.385,.120,-.060,.125],[1.41,.106,-.038,.121],[1.435,.082,-.018,.117],[1.46,.064,-.006,.113],[1.52,.050,.000,.106]])
def tor(P,T,n=2.4):
    z=P[...,2]; a=np.interp(z,T[:,0],T[:,1]); f=np.interp(z,T[:,0],T[:,2]); b=np.interp(z,T[:,0],T[:,3])
    c=(f+b)/2; d=(b-f)/2
    r=(np.abs(P[...,0]/a)**n+np.abs((P[...,1]-c)/d)**n)**(1/n)
    return (r-1)*np.minimum(a,d)
def tube(P,pts,rad,sag=0.0):
    # 折线管，rad 为每个点的半径
    best=np.full(P.shape[:-1],9.)
    pts=np.asarray(pts,float)
    for i in range(len(pts)-1):
        a,b=pts[i],pts[i+1]; ab=b-a; L2=ab@ab
        t=np.clip(((P-a)@ab)/L2,0,1); q=a+t[...,None]*ab; r=rad[i]*(1-t)+rad[i+1]*t
        best=np.minimum(best,np.linalg.norm(P-q,axis=-1)-r)
    return best
def smin(a,b,k):
    h=np.clip(.5+.5*(b-a)/k,0,1); return b*(1-h)+a*h-k*h*(1-h)
def grid(x,y,z,h):
    X=np.arange(x[0],x[1],h);Y=np.arange(y[0],y[1],h);Z=np.arange(z[0],z[1],h)
    return np.stack(np.meshgrid(X,Y,Z,indexing='ij'),-1),np.array([x[0],y[0],z[0]])
def mc(field,org,h):
    v,f,_,_=measure.marching_cubes(field,0.0,spacing=(h,h,h)); return v+org,f[:,::-1]
def mesh(name,v,f):
    m=bpy.data.meshes.new(name); m.from_pydata([tuple(x) for x in v],[],[tuple(int(i) for i in x) for x in f]); m.validate(); m.update()
    o=bpy.data.objects.new(name,m); bpy.context.scene.collection.objects.link(o); return o
EXT=0.; DROP=0.   # 袖子多出来的长度、下摆多出来的长度（模拟时推回去就堆成褶子）
def arm(P,off,garment):
    s=np.array([-1.,1,1]) if False else 1
    if garment:
        a0=np.array([.085,.066,1.392]); up=lambda t:SH+(EL-SH)*t; lo=lambda t:EL+fd*(t*np.linalg.norm(WR-EL))
        pts=[a0,up(.15),up(.5),EL,lo(.25),lo(.5),lo(.68),lo(.80),lo(.87),lo(1.12)]
        rad=[.056,.060,.057,.057,.061,.066,.067,.056,.036,.034]
    else:
        pts=[SH,EL,EL+fd*.13,WR,WR+fd*.05]; rad=[.044,.040,.034,.027,.027]
    Q=P.copy(); Q[...,0]=np.abs(Q[...,0]); return tube(Q,pts,rad)
if __name__=='__main__':
    t0=time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    h=.004; P,o=grid((-.62,.62),(-.16,.21),(.88,1.54),h)
    g=smin(tor(P,HOOD),arm(P,0,True),.045)
    b=smin(tor(P,BODY,2.2),arm(P,0,False),.03)
    gv,gf=mc(g,o,h); bv,bf=mc(b,o,h)
    # 剪开口：领口（斜面）、下摆、袖口
    ZH=1.018
    c=gv[gf].mean(1)
    neck=lambda p:(p[:,2]-(1.424+ (p[:,1]+.02)*.30))      # 前低后高
    ax=np.abs(c[:,0]); cc=c.copy(); cc[:,0]=ax
    along=(cc-EL)@fd; LL=np.linalg.norm(WR-EL)
    keep=~((neck(c)>0)&(ax<.10)) & (c[:,2]>ZH-DROP) | (ax>.22)
    keep&=~((along>LL*.875)&(ax>.30))
    gf=gf[keep]
    G=mesh('Hoodie',gv,gf); B=mesh('Collider',bv,bf)
    bm=bmesh.new(); bm.from_mesh(G.data); 
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    # 最大连通块
    for _ in range(6): bmesh.ops.smooth_vert(bm,verts=[v for v in bm.verts],factor=.5,use_axis_x=True,use_axis_y=True,use_axis_z=True)
    bm.to_mesh(G.data); bm.free()
    bpy.context.view_layer.objects.active=G; G.select_set(True)
    print('mc',len(G.data.vertices),time.time()-t0)
    r=bpy.ops.object.quadriflow_remesh(mode='FACES',target_faces=13000,use_preserve_boundary=True,use_mesh_symmetry=False,seed=1)
    G=bpy.context.view_layer.objects.active
    print('quad',r,len(G.data.vertices),len(G.data.polygons),time.time()-t0)
    bm=bmesh.new(); bm.from_mesh(G.data); be=[e for e in bm.edges if e.is_boundary]
    seen=set(); loops=[]
    for e in be:
        if e in seen: continue
        st=[e]; seen.add(e); L=set()
        while st:
            x=st.pop(); L.update(x.verts)
            for v in x.verts:
                for k in v.link_edges:
                    if k.is_boundary and k not in seen: seen.add(k); st.append(k)
        A=np.array([v.co for v in L]); loops.append((len(L),A.min(0).round(3),A.max(0).round(3)))
    for l in loops: print(l)
    print('nonmanifold',sum((not e.is_manifold and not e.is_boundary) for e in bm.edges),'tri/quad',sum(len(f.verts)==3 for f in bm.faces),sum(len(f.verts)==4 for f in bm.faces)); bm.free()
    bpy.ops.wm.save_as_mainfile(filepath=W+'s1.blend')
