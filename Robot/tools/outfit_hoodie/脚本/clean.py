# 导出的衣服 → 焊接缝线、磨平小碎褶、检查：python clean.py all.obj 输出前缀
import numpy as np,sys
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix, diags
def load(fn):
    V=[];F=[];G=[];g=''
    for l in open(fn,encoding='utf8',errors='ignore'):
        if l.startswith('v '): V.append([float(x) for x in l.split()[1:4]])
        elif l.startswith('g '): g=l[2:].strip()
        elif l.startswith('f '):
            q=[int(t.split('/')[0])-1 for t in l.split()[1:]]
            for k in range(1,len(q)-1): F.append((q[0],q[k],q[k+1])); G.append(g)
    return np.array(V),np.array(F),np.array(G)
def weld(V,F,G,tol,full=False):
    # 只把版片边界上的点焊到一起（褶子内层不会误焊）
    e=np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1); u,c=np.unique(e,axis=0,return_counts=True); b=np.unique(u[c==1])
    par=np.arange(len(V)); part=np.empty(len(V),object); 
    for i,g in zip(F.ravel(),np.repeat(G,3)): part[i]=g
    def find(i):
        while par[i]!=i: par[i]=par[par[i]]; i=par[i]
        return i
    for i,j in cKDTree(V[b]).query_pairs(tol):
        i,j=b[i],b[j]
        if part[i]!=part[j]: par[find(i)]=find(j)
    r=np.array([find(i) for i in range(len(V))]); ids,inv=np.unique(r,return_inverse=True)
    W=np.zeros((len(ids),3)); n=np.zeros(len(ids)); np.add.at(W,inv,V); np.add.at(n,inv,1); W/=n[:,None]
    if full: return W,inv
    F=inv[F]; ok=(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])&(F[:,2]!=F[:,0]); return W,F[ok],G[ok]
def lap(F,n):
    e=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1),axis=0); A=coo_matrix((np.ones(2*len(e)),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),(n,n)).tocsr(); d=np.array(A.sum(1)).ravel(); return diags(1/np.maximum(d,1))@A
def border(F):
    e=np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1); u,c=np.unique(e,axis=0,return_counts=True); return u[c==1]
def taubin(V,F,w,it,lam=.55,mu=-.58):
    L=lap(F,len(V)); be=border(F); isb=np.zeros(len(V),bool); isb[be]=True   # 边界点只沿边界磨
    B=coo_matrix((np.ones(2*len(be)),(np.r_[be[:,0],be[:,1]],np.r_[be[:,1],be[:,0]])),(len(V),)*2).tocsr(); d=np.array(B.sum(1)).ravel(); M=diags((~isb).astype(float))@L+diags(isb/np.maximum(d,1))@B
    for _ in range(it):
        for k in (lam,mu): V=V+k*w[:,None]*(M@V-V)
    return V
def write(fn,V,F,G):
    with open(fn,'w') as f:
        f.write('\n'.join('v %.3f %.3f %.3f'%tuple(p) for p in V)+'\n'); last=None
        for t,g in zip(F,G):
            if g!=last: f.write('g '+g+'\n'); last=g
            f.write('f %d %d %d\n'%tuple(t+1))
if __name__=='__main__':
    V,F,G=load(sys.argv[1]); sk=np.array([g[:2] in('Sk','Wb') for g in G])
    for nm,m in (('skirt',sk),('hoodie',~sk)):
        f=F[m]; ids,inv=np.unique(f,return_inverse=True); v=V[ids]; f=inv.reshape(-1,3); g=G[m]; n0=len(v)
        v,f,g=weld(v,f,g,3. if nm=='hoodie' else 2.); w=np.full(len(v),1.)
        hood=np.zeros(len(v),bool); hood[f[np.char.startswith(g.astype(str),'Hood')].ravel()]=True
        if nm=='hoodie': v=taubin(v,f,w,4); v=taubin(v,f,hood*1.,14)
        else: v=taubin(v,f,w,3)
        be=border(f); par={}; 
        def find(i):
            while par.setdefault(i,i)!=i: i=par[i]
            return i
        for a,b in be: par[find(a)]=find(b)
        loops={}
        for i in np.unique(be): loops.setdefault(find(i),[]).append(i)
        print(nm,'顶点',n0,'→',len(v),'面',len(f),'开口',[(len(q),v[q].mean(0).round().tolist()) for q in loops.values()]); write(sys.argv[2]+'_'+nm+'.obj',v,f,g)
