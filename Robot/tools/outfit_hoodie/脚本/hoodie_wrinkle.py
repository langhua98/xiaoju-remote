# 第 2 步：轮廓不变、让布料多出一截，自己起皱（约 1 秒），存成 s2.blend，预览图在 out/
# 用法：先跑 hoodie_base.py，再 python hoodie_wrinkle.py
import os,sys
W=os.path.join(os.path.dirname(os.path.abspath(__file__)),'')
sys.path.insert(0,W); os.makedirs(W+'out',exist_ok=True)
import bpy,bmesh,numpy as np,time,sys
import scipy.sparse as sp, scipy.sparse.linalg as sl
from scipy.ndimage import gaussian_filter
from hoodie_base import *
import view
def wrinkle(G,strain,ka=1.,lam=.045,ws=60.,wsh=12.,it=160,seed=3,pin=None):
    """轮廓不变、布料多出一截时的褶皱。strain(p,dir) = 这条边比轮廓长多少（比例）。"""
    me=G.data; n=len(me.vertices); x0=np.empty(n*3,np.float32); me.vertices.foreach_get('co',x0); x0=x0.reshape(-1,3).astype(float)
    E=np.array([e.vertices[:] for e in me.edges]); D=np.array([(p.vertices[0],p.vertices[2]) for p in me.polygons]+[(p.vertices[1],p.vertices[3]) for p in me.polygons])
    A=np.concatenate([E,D]); w=np.concatenate([np.full(len(E),ws),np.full(len(D),wsh)])
    d0=x0[A[:,1]]-x0[A[:,0]]; l0=np.linalg.norm(d0,axis=1); rest=l0*(1+strain((x0[A[:,0]]+x0[A[:,1]])/2,d0/l0[:,None]))
    m=len(A); I=np.arange(m); S=sp.csr_matrix((np.r_[-np.ones(m),np.ones(m)],(np.r_[I,I],np.r_[A[:,0],A[:,1]])),(m,n))
    adj=sp.csr_matrix((np.ones(2*len(E)),(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),(n,n)); deg=np.asarray(adj.sum(1)).ravel()
    L=sp.eye(n)-sp.diags(1/deg)@adj; h=l0[:len(E)].mean(); kb=16*(lam/(2*np.pi*h))**4*ka
    kav=np.full(n,ka); 
    if pin is not None: kav=kav+pin(x0)*400
    M=(S.T@sp.diags(w)@S+kb*(L.T@L)+sp.diags(kav)).tocsc(); lu=sl.splu(M)
    me.calc_normals_split() if hasattr(me,'calc_normals_split') else None
    N=np.array([v.normal for v in me.vertices]); rng=np.random.default_rng(seed)
    noise=rng.normal(size=n); 
    for _ in range(4): noise=.5*noise+.5*(adj@noise)/deg
    x=x0+N*(noise/noise.std()*.0025)[:,None]
    b0=kb*(L.T@(L@x0))+kav[:,None]*x0
    for i in range(it):
        d=S@x; d*= (rest/np.maximum(np.linalg.norm(d,axis=1),1e-9))[:,None]
        x=lu.solve(S.T@(w[:,None]*d)+b0)
    return x0,x,adj,deg
if __name__=='__main__':
    bpy.ops.wm.open_mainfile(filepath=W+'s1.blend')
    G=[o for o in bpy.data.objects if o.type=='MESH' and o.name!='Collider'][0]; C=bpy.data.objects['Collider']; G.name='Hoodie'
    LL=np.linalg.norm(WR-EL); ud=(EL-SH)/np.linalg.norm(EL-SH); LU=np.linalg.norm(EL-SH)
    bump=lambda x,c,s: np.exp(-((x-c)/s)**2)
    def strain(p,d):
        q=p.copy(); q[:,0]=np.abs(q[:,0]); dd=d.copy(); dd[:,0]*=np.sign(p[:,0]+1e-9)
        sf=(q-EL)@fd/LL; su=(q-SH)@ud/LU
        isarm=1/(1+np.exp(-(q[:,0]-.150)/.008)); fore=1/(1+np.exp(-sf/.06))
        axis=fore[:,None]*fd+(1-fore[:,None])*ud; axis/=np.linalg.norm(axis,axis=1)[:,None]
        al=(dd@np.ones(3)*0)+np.einsum('ij,ij->i',dd,axis)**2
        inner=np.clip(-(q-EL)[:,2]*0+(.06-(q[:,1]-.075))/.12,0,1)   # 肘窝（朝前）多一点
        ea=.05+.20*bump(sf,.72,.16)+.17*bump(su,1.0,.22)*inner+.06*bump(su,.35,.3)
        ec=.035*np.ones(len(p))
        arm=ea*al+ec*(1-al)
        dz=dd[:,2]**2
        et=.015+.22*bump(q[:,2],1.055,.03)+.03*bump(q[:,2],1.12,.05); eh=.02+.05*bump(q[:,2],1.04,.03)
        # 腋下往胸口斜着拉的褶
        r=np.sqrt((q[:,0]-.125)**2+(q[:,2]-1.30)**2); et=et+.10*np.exp(-(r/.05)**2)
        return isarm*arm+(1-isarm)*(et*dz+eh*(1-dz))
    def pin(p):
        q=p.copy(); q[:,0]=np.abs(q[:,0]); sf=(q-EL)@fd/LL
        a=1/(1+np.exp(-(sf-.845)/.008))*(q[:,0]>.35); h=1/(1+np.exp((p[:,2]-1.026)/.002))*(q[:,0]<.25)
        nk=1/(1+np.exp(-(p[:,2]-(1.405+(p[:,1]+.02)*.30))/.004))*(q[:,0]<.11)
        return np.clip(a+h+nk,0,1)
    t=time.time(); x0,x,adj,deg=wrinkle(G,strain,pin=pin,lam=.043); print('wrinkle',time.time()-t,np.abs(x-x0).max(),(np.linalg.norm(x-x0,axis=1)).mean())
    G.data.vertices.foreach_set('co',x.astype(np.float32).ravel()); G.data.update()
    for p in G.data.polygons: p.use_smooth=True
    mat=bpy.data.materials.new('p'); mat.use_nodes=True; b=mat.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(.85,.3,.4,1); b.inputs['Roughness'].default_value=1; G.data.materials.clear(); G.data.materials.append(mat)
    bpy.ops.wm.save_as_mainfile(filepath=W+'s2.blend')
    C.hide_render=True; view.setup((640,480))
    for i,(az,t,sc) in enumerate([(0,(0,0,1.22),1.1),(180,(0,0,1.22),1.1),(50,(0.1,0,1.22),.9)]): view.shot(W+f'out/s2_{i}.png',az,t,sc)
