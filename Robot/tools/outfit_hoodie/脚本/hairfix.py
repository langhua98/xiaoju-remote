# 头发搭在卫衣外面：把卫衣的躯干和帽子当成实心体，埋在里面的侧发顶点挪到表面外（只输出偏移量）
import re,numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix,diags
def solid(W,F,h=4.,pad=60.):
    """W,F：躯干+帽子（不含袖子）。开口用扇形封上，体素化后填实，返回到表面的有向距离（外正内负）"""
    e=np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1); u,c=np.unique(e,axis=0,return_counts=True); b=u[c==1]; par={}
    def find(i):
        while par.setdefault(i,i)!=i: i=par[i]
        return i
    for a,c_ in b: par[find(a)]=find(c_)
    loops={}
    for a,c_ in b: loops.setdefault(find(a),[]).append((a,c_))
    T=[W[F]]
    for L in loops.values():
        L=np.array(L); m=W[np.unique(L)].mean(0); T.append(np.stack([W[L[:,0]],W[L[:,1]],np.broadcast_to(m,(len(L),3))],1))
    T=np.concatenate(T); lo=W.min(0)-pad; n=((W.max(0)+pad-lo)/h).astype(int)+1; G=np.zeros(n,bool)
    L=np.linalg.norm(T-np.roll(T,1,1),axis=2).max(1); 
    for k in np.unique(np.ceil(L/(h*.6)).astype(int)):
        t=T[np.ceil(L/(h*.6)).astype(int)==k]; a=np.array([(i/k,j/k) for i in range(k+1) for j in range(k+1-i)]); p=t[:,None,0]+(t[:,None,1]-t[:,None,0])*a[None,:,:1]+(t[:,None,2]-t[:,None,0])*a[None,:,1:]
        q=np.round((p.reshape(-1,3)-lo)/h).astype(int); G[tuple(q.T)]=True
    G=ndi.binary_closing(G,iterations=1)|G; out,_=ndi.label(~G); S=out!=out[0,0,0]; return (ndi.distance_transform_edt(~S)-ndi.distance_transform_edt(S))*h,lo,h,len(loops)
def offsets(P,main,W,F,gap=3.5,slope=.42):
    """每缕侧发按高度切片，整片平移到布外面（不改变发缕粗细），上下慢慢过渡"""
    sd,lo,h,nl=solid(W,F); sd=ndi.gaussian_filter(sd,1.); g=np.stack(np.gradient(sd,h)); S=lambda f,p: ndi.map_coordinates(f,((p-lo)/h).T,order=1,mode='nearest'); R=np.zeros_like(P)
    s_=lambda p: S(sd,p)
    for key in ('Emi_hair_side_L_','Emi_hair_side_R_','Emi_hair_side_short_L_'):
        a=np.where(np.array([n.startswith(key) and n[len(key):].isdigit() for n in main]))[0]; p=P[a]; st=8.; y0=p[:,1].min(); nb=int((p[:,1].max()-y0)/st)+1; b=((p[:,1]-y0)/st).astype(int); D=np.zeros((nb,3)); yb=y0+(np.arange(nb)+.5)*st; cap=np.clip((1578-yb)*.34,0,60)      # 发根不动，往下才慢慢让开
        def at(D): t=np.clip((p[:,1]-y0)/st-.5,0,nb-1.001); i=t.astype(int); w=(t-i)[:,None]; return D[i]*(1-w)+D[np.minimum(i+1,nb-1)]*w
        for it in range(120):
            q=p+at(D); s=s_(q); G=np.stack([S(g[i],q) for i in range(3)],1); G[:,1]=0; G/=np.maximum(np.linalg.norm(G,axis=1,keepdims=True),1e-6); nd=np.clip(gap-s,0,None)
            for k in range(nb):
                m=np.where(b==k)[0]
                if len(m) and nd[m].max()>.2:
                    j=m[nd[m]>.5*nd[m].max()]; v=(G[j]*nd[j][:,None]).sum(0)/nd[j].sum(); v/=max(np.linalg.norm(v),1e-6); D[k]+=v*nd[m].max()*.5
            for _ in range(2): D=ndi.gaussian_filter1d(D,1.4,axis=0,mode='nearest')
            # 上下过渡不能太陡
            mg=np.linalg.norm(D,axis=1); 
            for k in range(1,nb):
                for i,j in ((k,k-1),(nb-1-k,nb-k)):
                    lim=mg[j]-slope*st
                    if mg[i]<lim: D[i]=D[j]/max(mg[j],1e-6)*lim; mg[i]=lim
            c=np.minimum(1,cap/np.maximum(mg,1e-6)); D*=c[:,None]
        d=at(D); R[a]=d; s0,s1=s_(p),s_(p+d); print(key,len(a),'点 原来埋',int((s0<0).sum()),'最深 %.0f'%max(-s0.min(),0),'→',int((s1<-.5).sum()),'最深 %.0f'%max(-s1.min(),0),'最大平移 %.0f'%np.linalg.norm(d,axis=1).max(),'帽顶处 %.0f'%np.linalg.norm(D[np.argmin(abs(yb-W[:,1].max()))]))
    return R
