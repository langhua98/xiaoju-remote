# 版片工具：平面版型（毫米）+ 立体初始位置 → OBJ（Marvelous Designer 用「从 UV 描出版型」导入）+ 缝线表
import numpy as np, json
from scipy.spatial import Delaunay
from matplotlib_path import inside
def samp(edge,h):
    e=np.asarray(edge,float); d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(e,axis=0),axis=1))]; n=max(2,int(round(d[-1]/h))+1); t=np.linspace(0,d[-1],n)
    return np.stack([np.interp(t,d,e[:,i]) for i in range(2)],1)
class Set:
    def __init__(s): s.P=[]; s.seams=[]
    def panel(s,name,corners,edges,wrap,h=9.):
        """corners: [(名字,(x,y))…] 逆时针；edges: {第几条边: 折线点}，没写的是直线"""
        n=len(corners); B=[]
        for i in range(n):
            a,b=corners[i][1],corners[(i+1)%n][1]; B.append(samp(edges.get(i,[a,b]),h if i not in edges else 4.)[:-1])
        B=np.concatenate(B); lo,hi=B.min(0),B.max(0)
        gx,gy=np.meshgrid(np.arange(lo[0]+h/2,hi[0],h),np.arange(lo[1]+h/2,hi[1],h)); G=np.stack([gx.ravel(),gy.ravel()],1); G=G[inside(B,G)]
        d=np.min(np.linalg.norm(G[:,None]-B[None],axis=2),1); G=G[d>h*.55]; V=np.concatenate([B,G]); T=Delaunay(V).simplices
        T=T[inside(B,V[T].mean(1))]; a=V[T]; u,w_=a[:,1]-a[:,0],a[:,2]-a[:,0]; ar=u[:,0]*w_[:,1]-u[:,1]*w_[:,0]; T=T[np.abs(ar)>1e-3]; ar=ar[np.abs(ar)>1e-3]; T[ar<0]=T[ar<0][:,::-1]
        s.P.append(dict(name=name,V=V,T=T,W=np.array([wrap(*p) for p in V]),corners=corners,lo=lo,hi=hi)); return s.P[-1]
    def seam(s,a,b): s.seams.append((a,b))   # 每边写成 (版片, 起点, 终点)，两边的起点缝在一起
    def save(s,fn,**extra):
        L=[];U=[];F=[];k=1;off=0;meta=[]
        for p in s.P:
            F.append('g '+p['name']); L+=['v %.3f %.3f %.3f'%tuple(q) for q in p['W']]; U+=['vt %.6f %.6f'%tuple((q-p['lo']+[off,0])/1000) for q in p['V']]
            F+=['f '+' '.join(f'{i+k}/{i+k}' for i in t) for t in p['T']]; k+=len(p['V']); size=p['hi']-p['lo']; 
            meta.append(dict(name=p['name'],lo=p['lo'].tolist(),size=size.tolist(),corners=[[c,((np.array(q)-p['lo'])/size).tolist()] for c,q in p['corners']])); off+=size[0]+60
        open(fn+'.obj','w').write('\n'.join(L+U+F)+'\n'); json.dump(dict(panels=meta,seams=s.seams,**extra),open(fn+'.json','w',encoding='utf8'),ensure_ascii=False)
        print(fn,'顶点',k-1,'版片',len(meta),'缝线',len(s.seams))
