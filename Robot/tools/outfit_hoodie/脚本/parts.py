# 小件：蝴蝶结、抽绳、腰带、扣子、打底短裤、颈圈。单位毫米；每件返回 (顶点, 三角形, uv(所在贴图格子里的 0~1), 格子名, 权重来源)
import numpy as np
def nrm(v): v=np.asarray(v,float); return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
def tube(P,up,w,t,closed=False,cap=True,n=6,taper=None):
    """沿折线 P 的扁管：截面宽 w（沿 side）、厚 t（沿 up）"""
    P=np.asarray(P,float); m=len(P); T=np.roll(P,-1,0)-np.roll(P,1,0) if closed else np.gradient(P,axis=0); T=nrm(T); up=np.broadcast_to(up,P.shape); S=nrm(np.cross(T,up)); U=nrm(np.cross(S,T))
    a=(np.arange(n)+.5)/n*2*np.pi; k=np.ones(m) if taper is None else np.asarray(taper); V=(P[:,None]+S[:,None]*(np.cos(a)*w/2)[None,:,None]*k[:,None,None]+U[:,None]*(np.sin(a)*t/2)[None,:,None]*k[:,None,None]).reshape(-1,3); F=[]
    for i in range(m if closed else m-1):
        for j in range(n): p=i*n+j;q=i*n+(j+1)%n;r=((i+1)%m)*n+j;s=((i+1)%m)*n+(j+1)%n; F+=[(p,q,s),(p,s,r)]
    if cap and not closed:
        for i,rv in ((0,True),(m-1,False)):
            for j in range(1,n-1): f=(i*n,i*n+j,i*n+j+1); F.append(f[::-1] if rv else f)
    return V,np.array(F)
def orient(V,F):   # 封闭小件：让面朝外
    a=V[F]; vol=np.einsum('ij,ij->i',a[:,0],np.cross(a[:,1],a[:,2])).sum() if False else np.einsum('ij,ij->i',a[:,0]-V.mean(0),np.cross(a[:,1]-V.mean(0),a[:,2]-V.mean(0))).sum(); return F if vol>0 else F[:,::-1]
def join(L):
    V=[];F=[];o=0
    for v,f in L: V.append(v); F.append(orient(v,f)+o); o+=len(v)
    return np.concatenate(V),np.concatenate(F)
def bow(c,N,Up,s=1.,surf=None):
    """c 中心，N 表面朝外，Up 朝肩膀。surf(点) → 把点推到布面外"""
    N=nrm(N); Up=nrm(Up-N*np.dot(Up,N)); R=nrm(np.cross(Up,N)); L=[]
    def P(pts): 
        q=np.array([c+R*x*s+Up*y*s+N*z*s for x,y,z in pts]); return q if surf is None else surf(q)
    def spline(pts,n):
        pts=np.asarray(pts,float); t=np.arange(len(pts)); u=np.linspace(0,len(pts)-1,n); from scipy.interpolate import CubicSpline; return CubicSpline(t,pts)(u)
    for e in (1,-1):
        loop=spline([(e*2,1,3),(e*13,12,6),(e*26,15,6),(e*29,7,5),(e*20,1,4),(e*8,-1,3),(e*2,0,3)],13); L.append(tube(P(loop),N,4.6*s,1.8*s))
        tail=spline([(e*1,-1,3),(e*8,-16,4),(e*13,-32,3.5),(e*(17 if e>0 else 12),-52,3)],8); L.append(tube(P(tail),N,5.*s,1.8*s))
    k=[(0,5,4.5),(0,0,5.5),(0,-5,4.5)]; L.append(tube(P(k),N,9*s,5*s,n=8))
    return join(L)
def frame_buckle(c,N,Dir,w=34.,h=36.,b=4.5,t=4.):
    """方扣：Dir 沿腰带方向"""
    N=nrm(N); D=nrm(Dir-N*np.dot(Dir,N)); U=np.cross(N,D); L=[]
    def box(cx,cy,sx,sy,sz=t,z=0):
        q=np.array([[x,y,k] for x in(-.5,.5) for y in(-.5,.5) for k in(-.5,.5)]); V=c+(q[:,:1]*sx+cx)*D+(q[:,1:2]*sy+cy)*U+(q[:,2:]*sz+z)*N
        F=np.array([(0,1,3),(0,3,2),(4,6,7),(4,7,5),(0,4,5),(0,5,1),(2,3,7),(2,7,6),(0,2,6),(0,6,4),(1,5,7),(1,7,3)]); return V,F
    L=[box(0,h/2-b/2,w,b),box(0,-h/2+b/2,w,b),box(w/2-b/2,0,b,h-2*b+1),box(-w/2+b/2,0,b,h-2*b+1),box(-w/4,0,w/2,2.6,2.4,1.4)]
    return join(L)
