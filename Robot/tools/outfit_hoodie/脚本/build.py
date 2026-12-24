# Marvelous Designer 导出的 all.obj → 新衣服小 glb（只有新衣服，不含原模型的网格）
#   python build.py all.obj ../../../live2d/outfits/hoodie.glb [--ao=1024] [--noao] [--wide=6] [--side=0] [--up=36] [--model=校服模型.glb]
import bpy,sys,os,json,struct,io,time,numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
from scipy.spatial import cKDTree
from PIL import Image,ImageDraw
from glb import Glb
from clean import weld,lap,taubin
from parts import *
from hairfix import offsets
t0=time.time(); arg=lambda k,d: next((a.split('=')[1] for a in sys.argv if a.startswith('--'+k+'=')),d)
AO=int(arg('ao','1024')); TEX=2048; I=np.interp; sst=lambda a,b,x:(lambda c:c*c*(3-2*c))(np.clip((np.asarray(x,float)-a)/(b-a),0,1))
g=Glb(arg('model',os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../../live2d/models/Yuki_outfit1.glb'))); NJ=len(g.names); ix=g.ix
PAN={p['name']:p for f in ('hoodie','skirt') for p in json.load(open(f+'.json',encoding='utf8'))['panels']}
# ---------- 读导出的衣服
def load(fn):
    V=[];VT=[];F=[];G=[];g_=''
    for l in open(fn,encoding='utf8',errors='ignore'):
        if l.startswith('v '): V.append([float(x) for x in l.split()[1:4]])
        elif l.startswith('vt'): VT.append([float(x) for x in l.split()[1:3]])
        elif l.startswith('g '): g_=l[2:].strip()
        elif l.startswith('f '):
            q=[int(t.split('/')[0])-1 for t in l.split()[1:]]
            for k in range(1,len(q)-1): F.append((q[0],q[k],q[k+1])); G.append(g_)
    return np.array(V),np.array(VT),np.array(F),np.array(G)
V0,UV0,F0,G0=load(sys.argv[1]); assert len(V0)==len(UV0)
def weld_map(F,G,tol):
    """返回 (焊接后的点, 每个原始点对应的焊接点编号)，编号只对用到的点有效"""
    ids,inv=np.unique(F,return_inverse=True); f=inv.reshape(-1,3); v=V0[ids]
    w,i=weld(v,f,G,tol,full=True); return ids,f,w,i
def smooth_normals(W,F,it=2):
    n=np.zeros_like(W); a=W[F]; fn=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0])
    for k in range(3): np.add.at(n,F[:,k],fn)
    n=nrm(n); L=lap(F,len(W))
    for _ in range(it): n=nrm(.5*n+.5*(L@n))
    return n
def base_n(W,F,N,it=60):
    L=lap(F,len(W)); B=N.copy()
    for _ in range(it): B=nrm(.4*B+.6*(L@B))
    return B
# ---------- 权重
def dense(J,W): 
    d=np.zeros((len(J),NJ)); 
    for k in range(4): np.add.at(d,(np.arange(len(J)),J[:,k]),W[:,k])
    return d
import re
BAD=re.compile(r'^(bow_|belt_|collar_|Skirt_|Emi_|bang_|Hip|thigh|buttocks|calf|Knee|\w*Finger|np_|Head_M|NeckPart1_M)')
badi=np.array([bool(BAD.match(n)) for n in g.names])
Pu,Fu,Ju,Wu=g.mesh('ClothingUpper'); Pb,Fb,Jb,Wb_=g.mesh('Yuki_Outfit01_Body'); Pf,Ff,Jf,Wf=g.mesh('Yuki_Face'); Du,Db,Df=dense(Ju,Wu),dense(Jb,Wb_),dense(Jf,Wf)
class Src:      # 从若干网格的最近三角形取权重
    def __init__(s,items):
        P=[];F=[];D=[];o=0
        for p,f,d in items: P.append(p*1000);F.append(f+o);D.append(d);o+=len(p)
        s.P=np.concatenate(P); s.F=np.concatenate(F); s.D=np.concatenate(D); s.b=BVHTree.FromPolygons(s.P.tolist(),s.F.tolist())
    def __call__(s,Q):
        R=np.zeros((len(Q),NJ))
        for i,q in enumerate(Q):
            c,_,fi,_=s.b.find_nearest(Vector(q)); t=s.F[fi]; a,b,cc=s.P[t]; v0,v1,v2=b-a,cc-a,np.array(c)-a; d00,d01,d11,d20,d21=v0@v0,v0@v1,v1@v1,v2@v0,v2@v1; de=d00*d11-d01*d01
            v=(d11*d20-d01*d21)/de if abs(de)>1e-12 else 1/3; w=(d00*d21-d01*d20)/de if abs(de)>1e-12 else 1/3; R[i]=np.array([1-v-w,v,w]).clip(0)@s.D[t]
        return R/np.maximum(R.sum(1,keepdims=True),1e-9)
okt=lambda F,D: F[(D[F][:,:,badi].sum(2)<.2).all(1)]
arm=okt(Fb,Db); arm=arm[(np.abs(Pb[arm][:,:,0])>.115).all(1)]
SUP=Src([(Pu,okt(Fu,Du),Du),(Pb,arm,Db)]); SNECK=Src([(Pf,Ff,Df)]); SBODY=Src([(Pb,Fb,Db)])
def fold(D):   # 不该有的骨骼并到躯干上；胸部的晃动减半（衣服宽松，跟着晃一点就行）
    D=D.copy(); ch=ix['Chest_M']; bad=badi.copy(); D[:,ch]+=D[:,bad].sum(1); D[:,bad]=0
    for i,n in enumerate(g.names):
        if n.startswith('titForPhysics'): D[:,ch]+=.5*D[:,i]; D[:,i]*=.5
    return D/D.sum(1,keepdims=True)
def top4(D):
    o=np.argsort(-D,1)[:,:4]; w=np.take_along_axis(D,o,1); w=w/w.sum(1,keepdims=True); o=np.where(w>1e-4,o,0); w=np.where(w>1e-4,w,0); return o.astype(np.uint16),(w/w.sum(1,keepdims=True)).astype(np.float32)
CH=np.array([[g.jp[ix[f'Skirt_{c}_{k}']]*1000 for k in range(1,8)] for c in range(1,13)])   # 12 条链 × 7 节（_1 在腰、_7 在裙摆）
def skirt_w(Q):
    """按角度取最近两条链，按高度取相邻两节：最多 4 根"""
    D=np.zeros((len(Q),NJ))
    for i,(x,y,z) in enumerate(Q):
        xz=np.array([[I(y,CH[c,::-1,1],CH[c,::-1,0]),I(y,CH[c,::-1,1],CH[c,::-1,2])] for c in range(12)]); cz=(xz[0,1]+xz[6,1])/2
        a=np.unwrap(np.arctan2(xz[:,0],xz[:,1]-cz)); a=np.r_[a,a[0]+np.sign(a[1]-a[0])*2*np.pi]; t=np.arctan2(x,z-cz); s=np.sign(a[1]-a[0]); u=((t-a[0])*s)%(2*np.pi); aa=(a-a[0])*s; k=min(int(np.searchsorted(aa,u,'right'))-1,11); fr=(u-aa[k])/(aa[k+1]-aa[k])
        for c,wc in ((k,1-fr),((k+1)%12,fr)):
            p=I(y,CH[c,::-1,1],np.arange(6,-1,-1.)); b=np.clip(p-.5,0,6); j=int(b); f=b-j
            if y<CH[c,6,1]: j,f=6,0.
            D[i,ix[f'Skirt_{c+1}_{j+1}']]+=wc*(1-f)
            if f>0: D[i,ix[f'Skirt_{c+1}_{j+2}']]+=wc*f
    return D
# ---------- 贴图格子（毫米 → 贴图）
class Atlas:
    def __init__(s,w): s.w=w; s.x=s.y=s.h=0.; s.c={}; s.m=9.
    def add(s,n,w,h):
        if s.x+w+2*s.m>s.w: s.y+=s.h; s.x=s.h=0.
        s.c[n]=(s.x+s.m,s.y+s.m,w,h); s.x+=w+2*s.m; s.h=max(s.h,h+2*s.m); assert s.y+s.h<=s.w,(n,s.y+s.h)
    def uv(s,n,q): x,y,w,h=s.c[n]; q=np.asarray(q,float); return np.stack([x+q[:,0]*w,y+q[:,1]*h],1)/s.w
class Part:   # 一种材质里的所有东西
    def __init__(s,name,atlas): s.name=name; s.a=atlas; s.P=[];s.N=[];s.UV=[];s.F=[];s.D=[];s.T=[];s.n=0
    def add(s,P,N,UV,F,D,T=None): s.P.append(P);s.N.append(N);s.UV.append(UV);s.F.append(np.asarray(F)+s.n);s.D.append(D);s.T.append(np.zeros(len(P)) if T is None else T);s.n+=len(P)
    def done(s):
        for k in ('P','N','UV','F','D','T'): setattr(s,k,np.concatenate(getattr(s,k)))
def panel_uv(ids,f,G,at):
    """每个版片的平面坐标（毫米，版片自己的坐标系）和贴图坐标"""
    pc=np.zeros((len(ids),2)); uv=np.zeros((len(ids),2)); nm=np.empty(len(ids),object)
    for n in np.unique(G):
        i=np.unique(f[G==n]); q=UV0[ids[i]]; lo,hi=q.min(0),q.max(0); u=(q-lo)/(hi-lo); p=PAN[n]; pc[i]=u*p['size']+p['lo']; uv[i]=at.uv(n,u); nm[i]=n
    return pc,uv,nm
# ---------- 卫衣
sk=np.array([s[:2] in('Sk','Wb') for s in G0]); Fh,Gh=F0[~sk],G0[~sk]
AT=Atlas(1260.)
for n in ('Front','Back'): AT.add(n,*PAN[n]['size'])
for n in ('SlLF','SlLB','SlRF','SlRB'): AT.add(n,*PAN[n]['size'])
for n in ('HoodB','HoodL','HoodR','CuffLF','CuffLB','CuffRF','CuffRB','HemF','HemB'): AT.add(n,*PAN[n]['size'])
AT.add('white',30,30); AT.add('tip',30,30)
top=Part('Hoodie_Top',AT)
ids,f,W,m=weld_map(Fh,Gh,3.); fw=m[f]; keep=(fw[:,0]!=fw[:,1])&(fw[:,1]!=fw[:,2])&(fw[:,2]!=fw[:,0]); fk=fw[keep]
grp=np.array([n[:3] for n in Gh]); hood=np.zeros(len(W)); hood[fw[np.char.startswith(Gh.astype(str),'Hood')].ravel()]=1
W=taubin(W,fk,np.ones(len(W)),4); W=taubin(W,fk,hood,14)
def outward(W,F):
    # 朝外：离中轴远的一面
    a=W[F]; n=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]); c=a.mean(1); s=(n[:,[0,2]]*(c[:,[0,2]]-[0,-25])).sum(1); return s.sum()>0
if not outward(W,fk): f=f[:,::-1]; fw=fw[:,::-1]; fk=fk[:,::-1]; print('翻面')
Nw=smooth_normals(W,fk,2); pc,uv,nm=panel_uv(ids,f,Gh,AT)
tor=np.zeros(len(W),bool); slv=np.zeros(len(W),bool)
for i,n in zip(m,nm):
    if n.startswith(('Front','Back','Hem')): tor[i]=True
    if n.startswith(('Sl','Cuff')): slv[i]=True
D=fold(SUP(W)); L=lap(fk,len(W))
for _ in range(10): D=.5*D+.5*(L@D)
R=lambda n: np.eye(NJ)[ix[n]]
y=W[:,1]; low=np.where(slv,0,1-sst(1040,1130,y)); tgt=np.outer(1-sst(1015,1075,y),R('Root_M'))+np.outer(sst(1015,1075,y),R('RootPart1_M')); D=D*(1-low)[:,None]+tgt*low[:,None]
nk=ix['Neck_M']; ex=np.maximum(D[:,nk]-.25,0); D[:,nk]-=ex; D[:,ix['Chest_M']]+=ex       # 帽子主要跟胸口走，脖子转头时不带着它转
for _ in range(3): D=.5*D+.5*(L@D)
DH=D; WH_=W; NH=Nw; HB=BVHTree.FromPolygons(W.tolist(),fk.tolist())
# 头发经过的那块布要在深度上后退多少（毫米），见 hair_tuck.py
HP,_,HJ,HWt=g.mesh('Yuki_Hair_01'); HP=HP*1000; hmain=[g.names[j] for j in HJ[np.arange(len(HJ)),HWt.argmax(1)]]; HOFF=offsets(HP,hmain,W,fk[~slv[fk].all(1)])
SIDE=20.; HPR=[(g.j['materials'][p['material']]['name'],g.j['accessors'][p['attributes']['POSITION']]['count']) for p in next(g.j['meshes'][n['mesh']] for n in g.j['nodes'] if n['name']=='Yuki_Hair_01')['primitives']]
def tuck(W,F,slvv):
    P=HP+HOFF; main=hmain; near=P[:,1]<W[:,1].max()+5; sf=slvv[F].all(1); need=np.zeros(len(W))
    def dirs(az): return [Vector((np.sin(np.radians(a)),0,np.cos(np.radians(a)))) for a in az]
    for ok,ds,lim in ((np.array([n.startswith('Emi_hair_side') for n in main]),dirs((-50,-25,0,25,50)),SIDE),(np.array([n.startswith('Emi_hair_B') for n in main]),dirs((150,180,210)),32.)):
        for i in np.where(ok&near)[0]:
            o=Vector(P[i])
            for d in ds:
                s=o.copy(); H=[]
                while len(H)<10:
                    h=HB.ray_cast(s,d)
                    if h[0] is None: break
                    H.append((h[2],(h[0]-o).length)); s=h[0]+d*.05
                if not H or H[-1][1]>lim: continue
                for fi,t in H:
                    if not sf[fi]: need[F[fi]]=np.maximum(need[F[fi]],t+4)
    sd=np.array([n.startswith('Emi_hair_side') for n in main]); dn,_=cKDTree(P[sd&near]).query(W); need=np.maximum(need,np.where((dn<22)&(W[:,2]>-60),14.,0))   # 头发贴着的地方留 14 毫米，给晃动用
    yy=W[:,1]; need=np.maximum(need,np.where((yy>1115)&(yy<1435)&(W[:,2]<-50),42.,0)); need=np.maximum(need,np.where((yy>1115)&(yy<1405)&(W[:,2]>-40)&(np.abs(W[:,0])>55),30.,0))   # 跳舞时头发会甩进布里：背后和胸前两侧多退一些（那里面没有皮肤，不会误露）
    nz=np.where(need>0)[0]; q=cKDTree(W[nz]).query_ball_point(W,30.); ex=np.array([need[nz[a]].max() if a else 0. for a in q]); fr=~slvv; ex[~fr]=0; L=lap(F,len(W)); t=ex
    for _ in range(6): t=np.maximum(.5*t+.5*(L@t),need*fr)
    t=t*np.clip((W[:,1]-1075)/40,0,1); front=W[:,2]>-20; t=np.where(front,t*sst(38,60,np.abs(W[:,0])),t); return np.minimum(t,42.)
TK=tuck(W,fk,slv&~tor)
NwL=nrm(.55*Nw+.45*base_n(W,fk,Nw,20)); top.add(W[m],NwL[m],uv,f[keep],D[m],TK[m]); print('卫衣',len(m),'点 焊接后',len(W),'后退最大',TK.max().round(),'%.0fs'%(time.time()-t0))
def folds(W,F,N,it=60,sg=1):
    B=base_n(W,F,N,it); up=np.array([0,1.,0]); T=nrm(np.cross(B,up)); U=nrm(np.cross(T,B)); return ((N-B)*(.8*sg*T+.6*U)).sum(1)      # 负 = 背光
FD=folds(W,fk,smooth_normals(W,fk,1)); print('褶皱偏角 5%/50%/95%',np.percentile(FD,[5,50,95]).round(2))
top.S=[FD[m]]
def rigid(q): _,i=cKDTree(WH_).query(q); return i
def flat_part(P_,V,F,cell,D): 
    n=smooth_normals(V,F,0); q=np.tile([.5,.5],(len(V),1)); P_.add(V,n,P_.a.uv(cell,q),F,D)
# 蝴蝶结：每只袖子外侧四个，稍微偏前
def surf_out(gap):
    def fn(q):
        r=q.copy()
        for i,p in enumerate(q):
            c,n,_,_=HB.find_nearest(Vector(p)); n=np.array(n); h=(p-np.array(c))@n
            if h<gap: r[i]=p+n*(gap-h)
        return r
    return fn
for sd,sn in ((1,'L'),(-1,'R')):
    pan='Sl'+sn+'F'; q=np.where(nm==pan)[0]
    for v in (.2,.41,.62,.81):
        ypat=PAN[pan]['size'][1]*(1-v); r=np.abs(pc[q,0]-0); wid=PAN[pan]['size'][0]; k=q[np.argmin((pc[q,1]-ypat)**2+(r-wid*.13)**2)]; i=m[k]
        c=W[i]+Nw[i]*1.; a=np.array([sd*(g.jp[ix['Shoulder_L']][0]-g.jp[ix['Wrist_L']][0]),g.jp[ix['Shoulder_L']][1]-g.jp[ix['Wrist_L']][1],0]); v_,f_=bow(c,Nw[i],a,1.0,surf_out(2.6)); flat_part(top,v_,f_,'white',np.tile(D[i],(len(v_),1)))
# 抽绳：从帽子根部垂到胸前
def front(x,y): 
    h=HB.ray_cast(Vector((x,y,260)),Vector((0,0,-1))); return np.array(h[0]) if h[0] is not None else None
for sd in (1,-1):
    X=np.linspace(27,31,14)*sd; Y=np.linspace(1383,1252 if sd>0 else 1246,14); P_=np.array([front(x,y_) for x,y_ in zip(X,Y)]); z=P_[:,2]
    for _ in range(4): z=np.maximum(z,np.convolve(np.pad(z,1,'edge'),[.25,.5,.25],'valid'))
    P_[:,2]=z+3.; v_,f_=tube(P_,(0,0,1),7.,4.6); i=[rigid(q) for q in v_]; flat_part(top,v_,orient(v_,f_),'white',D[i])
    e=P_[-1]; T=np.array([e+(0,3,0),e-(0,14,0)]); v_,f_=tube(T,(0,0,1),9,7,n=8); flat_part(top,v_,orient(v_,f_),'tip',np.tile(D[rigid(e)],(len(v_),1)))
top.done(); top.S=np.r_[top.S[0],np.zeros(top.n-len(top.S[0]))]
# ---------- 裙子
AS=Atlas(1260.); Fs,Gs=F0[sk],G0[sk]
for n in ('SkF','SkB','WbF','WbB'): AS.add(n,*PAN[n]['size'])
AS.add('belt',112,26); AS.add('black',30,30); AS.add('silver',30,30)
UPT=float(arg('up',36)); SKS=float(arg('side',0)); SIDET=lambda P: SKS*sst(95,165,np.abs(P[:,0]))   # 上沿藏在卫衣里，多退一些；两侧退一点，垂下来的手画在裙子前面
bot=Part('Hoodie_Skirt',AS); ids,f,W,m=weld_map(Fs,Gs,2.); fw=m[f]; keep=(fw[:,0]!=fw[:,1])&(fw[:,1]!=fw[:,2])&(fw[:,2]!=fw[:,0]); fk=fw[keep]; W=taubin(W,fk,np.ones(len(W)),3)
# 左右收窄到和校服的裙子差不多宽（前后不动）：太宽的话，手垂下来时会被裙子挡住。NAR=比校服宽多少毫米，设 999 就不收
NAR=float(arg('wide',6)); ky=np.arange(760,1061,10.); hw=np.array([np.abs(W[np.abs(W[:,1]-y)<9,0]).max() if (np.abs(W[:,1]-y)<9).any() else np.nan for y in ky]); hw=I(ky,ky[np.isfinite(hw)],hw[np.isfinite(hw)])
tw=I(ky,[760,820,880,940,1000,1060],[199,188,176,165,152,127])+NAR; sc=np.minimum(1,tw/hw); sc=np.convolve(np.pad(sc,2,mode='edge'),np.ones(5)/5,'valid'); print('裙子半宽',hw[::4].round(),'→',(hw*sc)[::4].round()); W[:,0]*=I(W[:,1],ky,sc)
if not outward(W,fk): f=f[:,::-1]; fw=fw[:,::-1]; fk=fk[:,::-1]; print('裙子翻面')
Ns=smooth_normals(W,fk,1); spc,uv,snm=panel_uv(ids,f,Gs,AS); D=skirt_w(W); SB=base_n(W,fk,Ns,80); SF=folds(W,fk,Ns,80,-1); bot.add(W[m],nrm(.35*Ns+.65*SB)[m],uv,f[keep],D[m],(SIDET(W)+34*sst(968,1006,W[:,1])+UPT*sst(1000,1040,W[:,1]))[m]); WS=W; m_sk=m
# 腰带：套在褶子外面的一圈，前后各交叉一次
CZ=-28.; th=np.arange(72)/72*2*np.pi; rr=np.hypot(W[:,0],W[:,2]-CZ); tt=np.arctan2(W[:,0],W[:,2]-CZ)
def rad(a,y_):
    d=np.abs((tt-a+np.pi)%(2*np.pi)-np.pi); s=(d<.13)&(np.abs(W[:,1]-y_)<16); return rr[s].max()
BWD=23.; FR={}
for b,sg in enumerate((1,-1)):
    yc=lambda a:951+sg*np.sin(a)*(34 if True else 0)
    r=np.array([max(rad(a,yc(a)+9),rad(a,yc(a)-9)) for a in th])
    for _ in range(4): r=np.maximum(r,(np.roll(r,1)+np.roll(r,-1))/2)
    r=r+2.5+b*3.2*np.exp(-(np.minimum(np.abs((th+np.pi)%(2*np.pi)-np.pi),np.abs(th-np.pi))/.55)**2)     # 第二条在交叉处压在上面
    C=np.stack([r*np.sin(th),np.array([yc(a) for a in th]),CZ+r*np.cos(th)],1); T=nrm(np.roll(C,-1,0)-np.roll(C,1,0)); O=nrm(np.stack([np.sin(th),np.zeros(72),np.cos(th)],1)); O=nrm(O-T*(O*T).sum(1,keepdims=True)); U=np.cross(T,O); U*=np.sign(U[:,1:2])
    P_=[];N_=[];Q=[];F_=[]   # 截面：外面一条带子 + 上下两条窄边
    prof=[((-.5,0),(.5,0),O,(0,1)),((.5,0),(.5,-2.4),U,(.97,1)),((-.5,-2.4),(-.5,0),-U,(0,.03))]
    for (u0,o0),(u1,o1),nn,(q0,q1) in prof:
        for i in range(72):
            j=(i+1)%72; k=len(P_); s0=(i%4)/4; s1=s0+.25
            P_+=[C[i]+U[i]*u0*BWD+O[i]*o0,C[j]+U[j]*u0*BWD+O[j]*o0,C[j]+U[j]*u1*BWD+O[j]*o1,C[i]+U[i]*u1*BWD+O[i]*o1]; N_+=[nn[i],nn[j],nn[j],nn[i]]; Q+=[(s0,q0),(s1,q0),(s1,q1),(s0,q1)]; F_+=[(k,k+1,k+2),(k,k+2,k+3)]
    P_,N_,F_=np.array(P_),np.array(N_),np.array(F_); a=P_[F_]; fn=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]); fl=(fn*N_[F_[:,0]]).sum(1)<0; F_[fl]=F_[fl][:,::-1]
    Dc=skirt_w(C); D_=np.stack([Dc[i] for _ in prof for i0 in range(72) for i in (i0,(i0+1)%72,(i0+1)%72,i0)]); bot.add(P_,N_,AS.uv('belt',Q),F_,D_,SIDET(P_)); FR[b]=(C,O,T,Dc)
for b,a in ((0,-.42),(1,.78)):     # 两个方扣：一个靠近交叉处，一个在她左胯
    C,O,T,Dc=FR[b]; i=int(np.argmin(np.abs((th-a+np.pi)%(2*np.pi)-np.pi))); v_,f_=frame_buckle(C[i]+O[i]*2.,O[i],T[i]); a_=v_[f_]; n_=nrm(np.cross(a_[:,1]-a_[:,0],a_[:,2]-a_[:,0])); bot.add(a_.reshape(-1,3),np.repeat(n_,3,0),AS.uv('silver',np.tile([.5,.5],(len(f_)*3,1))),np.arange(len(f_)*3).reshape(-1,3),np.tile(Dc[i],(len(f_)*3,1)),SIDET(a_.reshape(-1,3)))
# 颈圈
NB=SNECK.b; ring=[]; nt=40
for dy in (-5.5,5.5):
    for a in np.arange(nt)/nt*2*np.pi:
        c=Vector((0,1461-4*np.cos(a)+dy,-60)); h=NB.ray_cast(c,Vector((np.sin(a),0,np.cos(a)))); ring.append(np.array(h[0])+np.array([np.sin(a),0,np.cos(a)])*1.6)
ring=np.array(ring).reshape(2,nt,3); r_=np.hypot(ring[:,:,0],ring[:,:,2]+60)
F_=[(i,(i+1)%nt,nt+(i+1)%nt) for i in range(nt)]+[(i,nt+(i+1)%nt,nt+i) for i in range(nt)]; v_=ring.reshape(-1,3); flat_part(bot,v_,np.array(F_),'black',SNECK(v_))
c=v_[0]+np.array([0,-7,1.5]); a_=np.arange(12)/12*2*np.pi; v2,f2=tube([c+np.array([np.sin(t)*5,np.cos(t)*5,0]) for t in a_],(0,0,1),1.8,1.8,closed=True,n=5); flat_part(bot,v2,orient(v2,f2),'silver',np.tile(SNECK(c[None])[0],(len(v2),1)))
bot.done(); bot.S=np.zeros(bot.n); bot.S[:len(m_sk)]=SF[m_sk]
# ---------- 打底短裤：按身体外形重新做的筒，不用原来的网格
SG=float(arg("short",2.5))   # 短裤比身体大多少毫米
und=Part('Hoodie_Under',AS); BB=SBODY.b
def shell(cx,cz,ys,nseg,gap,side=None):
    V=[]
    for y_ in ys:
        for a in np.arange(nseg)/nseg*2*np.pi:
            d=Vector((np.sin(a),0,np.cos(a))); o=Vector((cx,y_,cz)); h=BB.ray_cast(o,d); r=(h[0]-o).length if h[0] is not None else np.nan; V.append((r,a,y_))
    V=np.array(V).reshape(len(ys),nseg,3); 
    for i in range(len(ys)):
        r=V[i,:,0]; ok=np.isfinite(r); r[~ok]=I(np.where(~ok)[0],np.where(ok)[0],r[ok],period=nseg) if ok.any() else 90
        r=np.minimum(r,150 if side is None else 88); V[i,:,0]=r+gap
    P=np.stack([cx+V[...,0]*np.sin(V[...,1]),V[...,2],cz+V[...,0]*np.cos(V[...,1])],-1); return P
def grid(P,cap=None):
    a,b=P.shape[:2]; F=[(i*b+j,i*b+(j+1)%b,(i+1)*b+(j+1)%b) for i in range(a-1) for j in range(b)]+[(i*b+j,(i+1)*b+(j+1)%b,(i+1)*b+j) for i in range(a-1) for j in range(b)]; V=P.reshape(-1,3)
    if cap is not None: V=np.concatenate([V,[P[cap].mean(0)]]); o=0 if cap==0 else (a-1)*b; F+=[(o+(j+1)%b,o+j,len(V)-1) for j in range(b)]
    F=np.array(F); q=V[F]; n=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); s=(n*(q.mean(1)-V.mean(0))).sum(); return V,(F if s>0 else F[:,::-1])
for sd in (1,-1): V,F=grid(shell(72*sd,-27,np.linspace(815,925,8),28,SG,sd)); flat_part(und,V,F,'black',SBODY(V))
V,F=grid(shell(0,-35,np.linspace(898,1060,9),44,SG),cap=0); flat_part(und,V,F,'black',SBODY(V)); und.done(); und.S=np.zeros(und.n)
print('小件 %.0fs'%(time.time()-t0))
# ---------- 底色贴图
S_=TEX
def px(at,q): return np.asarray(q)*S_
def shade_img(base): return Image.new('RGB',(S_,S_),base)
PINK=(240,163,184); SEAM=(196,104,130); RIB=(226,142,165); WHITE=(255,247,246); PLINE=(236,138,166)
im=shade_img(PINK); dr=ImageDraw.Draw(im); k=S_/AT.w
def cell(at,n,c): x,y_,w,h=at.c[n]; e=6; dr.rectangle([(x-e)*S_/at.w,(y_-e)*S_/at.w,(x+w+e)*S_/at.w,(y_+h+e)*S_/at.w],fill=c)
for n in ('HemF','HemB','CuffLF','CuffLB','CuffRF','CuffRB'):
    x,y_,w,h=AT.c[n]
    for q in np.arange(3.5,w,7.): dr.line([((x+q)*k,y_*k),((x+q)*k,(y_+h)*k)],fill=RIB,width=max(2,round(2.2*k)))
e=np.sort(np.concatenate([f0[:,[0,1]] for f0 in ()]+[np.zeros((0,2),int)]),1)
idh=np.unique(Fh); fh=np.searchsorted(idh,Fh); E=np.sort(np.concatenate([fh[:,[0,1]],fh[:,[1,2]],fh[:,[2,0]]]),1); u_,c_=np.unique(E,axis=0,return_counts=True); bd=u_[c_==1]
hpc,huv,hnm=pc,None,nm; huv=np.zeros((len(idh),2))
for n in np.unique(hnm): i=np.where(hnm==n)[0]; p=PAN[n]; huv[i]=AT.uv(n,(hpc[i]-p['lo'])/p['size'])
def seamline(n,a,b):
    A,B=hpc[a],hpc[b]; x=(abs(A[0])+abs(B[0]))/2; y_=(A[1]+B[1])/2; hz=abs(A[1]-B[1])<abs(A[0]-B[0]); lo=np.array(PAN[n]['lo']); sz=np.array(PAN[n]['size'])
    if n.startswith('Hem') or n.startswith('Cuff'): return hz and y_>lo[1]+sz[1]*.8
    if n in('Front','Back'): return (y_<lo[1]+2 and hz) or (y_>1242 and x>140 and y_<1404) or (x<74 and y_>1300)
    if n.startswith('Sl'): return y_<2 or (y_>lo[1]+sz[1]-83 and 2<x<sz[0]-1)
    if n.startswith('Hood'): return y_<2
    return False
for a,b in bd:
    if hnm[a]==hnm[b] and seamline(hnm[a],a,b): dr.line([tuple(huv[a]*S_),tuple(huv[b]*S_)],fill=SEAM,width=round(2.6*k))
t=np.linspace(0,2*np.pi,90); hx=16*np.sin(t)**3; hy=13*np.cos(t)-5*np.cos(2*t)-2*np.cos(3*t)-np.cos(4*t); H=np.stack([58+hx*.82,1322+hy*.82],1); p=PAN['Front']; H=AT.uv('Front',(H-p['lo'])/p['size'])*S_
pts=[tuple(q) for q in H]; dr.line(pts+pts[:2],fill=(186,72,104),width=round(2.4*k),joint='curve')
cell(AT,'white',WHITE); cell(AT,'tip',(176,150,150)); im=im.transpose(Image.FLIP_TOP_BOTTOM) if False else im; IM={'Hoodie_Top':im}
im=shade_img((250,243,242)); dr=ImageDraw.Draw(im); arr=np.array(im); sm=json.load(open('skirt.json',encoding='utf8')); 
import skirt as SKM    # 只为了拿扇形的半径
for n in ('SkF','SkB'):
    x,y_,w,h=AS.c[n]; s=S_/AS.w; x0,x1,y0,y1=[int(v*s) for v in (x,x+w,y_,y_+h)]; X,Y=np.meshgrid((np.arange(x0,x1)+.5)/s-x,(np.arange(y0,y1)+.5)/s-y_); p=PAN[n]; X=X/w*p['size'][0]+p['lo'][0]; Y=Y/h*p['size'][1]+p['lo'][1]; d=SKM.R0+(SKM.YT-SKM.YH)-np.hypot(X,Y); a_=np.clip(1.6-np.abs(d-24)/1.0*.5*1.1,0,1)[...,None]; b_=arr[y0:y1,x0:x1]; arr[y0:y1,x0:x1]=(b_*(1-a_)+np.array(PLINE)*a_).astype(np.uint8)
im=Image.fromarray(arr); dr=ImageDraw.Draw(im); cell(AS,'belt',(38,34,42)); cell(AS,'black',(38,34,42)); cell(AS,'silver',(206,206,216)); x,y_,w,h=AS.c['belt']; s=S_/AS.w
for q in (.125,.375,.625,.875):
    cx,cy=(x+q*w)*s,(y_+h/2)*s; r=3.4*s; dr.ellipse([cx-r,cy-r,cx+r,cy+r],fill=(214,214,222)); r=1.5*s; dr.ellipse([cx-r,cy-r,cx+r,cy+r],fill=(38,34,42))
IM['Hoodie_Skirt']=im
# ---------- AO：Cycles 烘焙，只算 5 厘米以内的遮挡
FT=float(arg('fold','.20'))
def bake(parts):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=24; sc.cycles.use_denoising=False; out={}; obs={}
    for P in parts:
        me=bpy.data.meshes.new(P.name); me.from_pydata((P.P/1000).tolist(),[],P.F.tolist()); ul=me.uv_layers.new(name='u'); ul.data.foreach_set('uv',P.UV[P.F.ravel()].astype(np.float32).ravel()); me.polygons.foreach_set('use_smooth',[True]*len(me.polygons)); me.normals_split_custom_set_from_vertices(P.N.tolist())
        o=bpy.data.objects.new(P.name,me); sc.collection.objects.link(o); obs[P.name]=o
        mt=bpy.data.materials.new(P.name); mt.use_nodes=True; nt=mt.node_tree; nt.nodes.clear(); ao=nt.nodes.new('ShaderNodeAmbientOcclusion'); ao.samples=8; ao.inputs['Distance'].default_value=.05; em=nt.nodes.new('ShaderNodeEmission'); ou=nt.nodes.new('ShaderNodeOutputMaterial'); at=me.color_attributes.new('s','FLOAT_COLOR','POINT'); at.data.foreach_set('color',np.repeat(P.S.clip(-1,1)*.5+.5,4).astype(np.float32)); av=nt.nodes.new('ShaderNodeVertexColor'); av.layer_name='s'; cb=nt.nodes.new('ShaderNodeCombineColor'); nt.links.new(ao.outputs['AO'],cb.inputs[0]); nt.links.new(av.outputs[0],cb.inputs[1]); nt.links.new(cb.outputs[0],em.inputs[0]); nt.links.new(em.outputs[0],ou.inputs[0]); tx=nt.nodes.new('ShaderNodeTexImage'); img=bpy.data.images.new(P.name,AO,AO,float_buffer=True); img.colorspace_settings.name='Non-Color'; tx.image=img; nt.nodes.active=tx; me.materials.append(mt); out[P.name]=img
    for n,o in obs.items():
        if n=='Hoodie_Under': continue
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o; bpy.ops.object.bake(type='EMIT',margin=6,use_clear=True); print('AO',n,'%.0fs'%(time.time()-t0))
    from scipy.ndimage import gaussian_filter
    R_={}
    for n,i in out.items():
        if n=='Hoodie_Under': continue
        q=np.array(i.pixels[:],np.float32).reshape(AO,AO,4); a_=gaussian_filter(q[...,0],AO/1024*1.6); s_=gaussian_filter(q[...,1],AO/1024*1.2)*2-1      # 第 0 行 = v 0
        R_[n+'_ao']=a_; R_[n+'_fold']=s_; R_[n]=np.minimum(a_,.35+.65*sst(-FT-.05,-FT+.03,s_)) if n=='Hoodie_Top' else np.minimum(a_,.35+.65*sst(-.40,-.28,s_))
    return R_
AOI={} if '--noao' in sys.argv else bake([top,bot,und])
np.savez('ao_raw.npz',**AOI)
# ---------- 写 glb
B=bytearray(); bv=[]; ac=[]
def view(b,target=None):
    while len(B)%4: B.append(0)
    d=dict(buffer=0,byteOffset=len(B),byteLength=len(b)); 
    if target: d['target']=target
    B.extend(b); bv.append(d); return len(bv)-1
def accr(a,typ,target=34962,mm=False,norm=False):
    ct={np.dtype(np.float32):5126,np.dtype(np.uint16):5123,np.dtype(np.uint8):5121}[a.dtype]; d=dict(bufferView=view(a.tobytes(),target),componentType=ct,count=len(a) if typ!='SCALAR' else a.size,type=typ)
    if mm: d['min']=a.min(0).tolist(); d['max']=a.max(0).tolist()
    if norm: d['normalized']=True
    ac.append(d); return len(ac)-1
imgs=[]; texs=[]
def tex(im,fmt,**k):
    b=io.BytesIO(); im.save(b,fmt,**k); imgs.append(dict(bufferView=view(b.getvalue()),mimeType='image/'+fmt.lower())); texs.append(dict(source=len(imgs)-1,sampler=0)); return len(texs)-1
used=sorted({int(i) for P in (top,bot,und) for i in top4(P.D)[0][top4(P.D)[1]>0]}); re_=np.zeros(NJ,np.uint16); re_[used]=np.arange(len(used))
meshes=[];mats=[];nodes=[]
for P in (top,bot,und):
    J,Wt=top4(P.D); J=re_[J]*(Wt>0); assert np.allclose(Wt.sum(1),1,atol=1e-4); uvg=P.UV.astype(np.float32)
    at=dict(POSITION=accr((P.P/1000).astype(np.float32),'VEC3',mm=True),NORMAL=accr(nrm(P.N).astype(np.float32),'VEC3'),TEXCOORD_0=accr(uvg,'VEC2'),JOINTS_0=accr(J.astype(np.uint16),'VEC4'),WEIGHTS_0=accr(Wt,'VEC4'))
    if P is not und: at['_TUCK']=accr((P.T/1000).astype(np.float32),'SCALAR')
    if P is und: at['_TUCK']=accr((.04+(UPT*sst(975,1005,P.P[:,1]))/1000).astype(np.float32),'SCALAR')     # 比皮肤（0.045）少退一点：盖住大腿，又不会从裙子里穿出来
    ma=dict(name=P.name,doubleSided=True,pbrMetallicRoughness=dict(metallicFactor=0,roughnessFactor=.9))
    if P.name in IM:
        ma['pbrMetallicRoughness']['baseColorTexture']=dict(index=tex(IM[P.name].quantize(64) if False else IM[P.name],'PNG',optimize=True))
        if P.name in AOI: ma['occlusionTexture']=dict(index=tex(Image.fromarray((AOI[P.name].clip(0,1)*255).astype(np.uint8)),'JPEG',quality=90))
    else: ma['pbrMetallicRoughness']['baseColorFactor']=[.02,.017,.024,1]
    mats.append(ma); meshes.append(dict(name=P.name,primitives=[dict(attributes=at,indices=accr(P.F.astype(np.uint16 if len(P.P)<65535 else np.uint32).ravel(),'SCALAR',34963),material=len(mats)-1)])); nodes.append(dict(name=P.name,mesh=len(meshes)-1)); print(P.name,'顶点',len(P.P),'三角形',len(P.F))
off=[]
for pi,(mat_,cnt) in enumerate(HPR):     # 头发偏移：每个材质一份（只存偏移量和顶点编号）
    o0=sum(c for _,c in HPR[:pi]); d=HOFF[o0:o0+cnt]; vi=np.where(np.linalg.norm(d,axis=1)>.3)[0]
    if len(vi): meshes.append(dict(name='offset_%d'%pi,extras=dict(offsetFor=mat_,count=cnt),primitives=[dict(mode=0,attributes=dict(POSITION=accr((d[vi]/1000).astype(np.float32),'VEC3',mm=True),_VID=accr(vi.astype(np.float32),'SCALAR')))])); nodes.append(dict(name='offset_%d'%pi,mesh=len(meshes)-1,extras=dict(offsetFor=mat_,count=cnt)))
J=dict(asset=dict(version='2.0',generator='vania outfit builder'),scene=0,scenes=[dict(nodes=list(range(len(nodes))),extras=dict(joints=[g.names[i] for i in used]))],nodes=nodes,meshes=meshes,materials=mats,textures=texs,images=imgs,samplers=[dict(magFilter=9729,minFilter=9987,wrapS=33071,wrapT=33071)],accessors=ac,bufferViews=bv,buffers=[dict(byteLength=len(B))])
j=json.dumps(J,ensure_ascii=False,separators=(',',':')).encode(); j+=b' '*(-len(j)%4); B+=b'\0'*(-len(B)%4)
os.makedirs(os.path.dirname(os.path.abspath(sys.argv[2])),exist_ok=True); open(sys.argv[2],'wb').write(struct.pack('<4sII',b'glTF',2,28+len(j)+len(B))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(B),b'BIN\0')+B); print(sys.argv[2],os.path.getsize(sys.argv[2])//1024,'KB 骨骼',len(used),'%.0fs'%(time.time()-t0))
for n,i in IM.items(): i.resize((900,900)).save('tex_'+n+'.png')
