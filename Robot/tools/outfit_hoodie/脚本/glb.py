# 读 glb 的网格、骨骼（只用 numpy）
import json,struct,numpy as np
CT={5120:np.int8,5121:np.uint8,5122:np.int16,5123:np.uint16,5125:np.uint32,5126:np.float32}; NC={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
class Glb:
    def __init__(s,fn):
        b=open(fn,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; s.j=json.loads(b[20:20+n]); s.b=memoryview(b)[28+n:]
        sk=s.j['skins'][0]; s.names=[s.j['nodes'][q]['name'] for q in sk['joints']]; s.ix={n:i for i,n in enumerate(s.names)}
        s.ibm=s.acc(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1); s.jp=np.array([np.linalg.inv(m)[:3,3] for m in s.ibm])
        s.parent={}; 
        for i,nd in enumerate(s.j['nodes']):
            for c in nd.get('children',[]): s.parent[s.j['nodes'][c]['name']]=nd['name']
    def acc(s,i):
        a=s.j['accessors'][i]; v=s.j['bufferViews'][a['bufferView']]; t=np.dtype(CT[a['componentType']]); k=NC[a['type']]; o=v.get('byteOffset',0)+a.get('byteOffset',0); st=v.get('byteStride',0) or t.itemsize*k
        r=np.lib.stride_tricks.as_strided(np.frombuffer(s.b,t,offset=o,count=(st//t.itemsize)*(a['count']-1)+k),(a['count'],k),(st,t.itemsize)); r=np.array(r)
        if a.get('normalized'): r=r/np.iinfo(t).max
        return r
    def mesh(s,name):
        m=next(s.j['meshes'][n['mesh']] for n in s.j['nodes'] if n['name']==name and 'mesh' in n); P=[];F=[];J=[];W=[];off=0
        for p in m['primitives']:
            a=p['attributes']; q=s.acc(a['POSITION']); P.append(q); J.append(s.acc(a['JOINTS_0'])); W.append(s.acc(a['WEIGHTS_0'])); F.append(s.acc(p['indices']).reshape(-1,3).astype(int)+off); off+=len(q)
        return np.concatenate(P),np.concatenate(F),np.concatenate(J).astype(int),np.concatenate(W).astype(float)
