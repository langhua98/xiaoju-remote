import os
import import_api,export_api,pattern_api,utility_api,fabric_api,ApiTypes
def avatar():
    o=ApiTypes.ImportExportOption(); o.ImportObjectType=0; o.scale=10.0; o.bAutoTranslate=False; o.bAdd=False
    return import_api.ImportOBJW(os.path.join(W,'Yuki_人台_cm.obj'),o)
def garment(fn,scale=1.0,add=True):
    o=ApiTypes.ImportExportOption(); o.ImportObjectType=2; o.scale=scale; o.bAutoTranslate=False; o.bAdd=add; o.bTrace2DPatternsUVMap=True
    return import_api.ImportOBJW(os.path.join(W,fn),o)
def export(fn,**k):
    e=ApiTypes.ImportExportOption(); e.bExportAvatar=False; e.bExportGarment=True; e.scale=1.0
    for a,b in k.items(): setattr(e,a,b)
    return export_api.ExportOBJW(os.path.join(W,fn),e)
def stat(fn):
    n=0; g=[]; lo=[9e9]*3; hi=[-9e9]*3
    for l in open(os.path.join(W,fn),encoding='utf8',errors='replace'):
        if l.startswith('v '):
            q=[float(x) for x in l.split()[1:4]]; n+=1; lo=[min(a,b) for a,b in zip(lo,q)]; hi=[max(a,b) for a,b in zip(hi,q)]
        elif l[:2] in ('g ','o '): g.append(l.strip())
    print(fn,n,g[:20],[round(x,1) for x in lo],[round(x,1) for x in hi])
def pats():
    for i in range(pattern_api.GetPatternCount()):
        print(i,pattern_api.GetPatternPieceNameW(i) if hasattr(pattern_api,'GetPatternPieceNameW') else pattern_api.GetPatternPieceName(i),pattern_api.GetBoundingBoxOfPattern(i),'pos',[round(x,1) for x in pattern_api.GetPatternPiecePos(i)],'seams',pattern_api.GetSeamlinePairGroupListInPattern(i),'粒子',pattern_api.GetParticleDistanceOfPattern(i))
import json
def avatar2(fn):
    o=ApiTypes.ImportExportOption(); o.ImportObjectType=0; o.scale=10.0; o.bAutoTranslate=False; o.bAdd=False
    return import_api.ImportOBJW(os.path.join(W,fn),o)
def info(i): return json.loads(pattern_api.GetPatternInputInformation(i))['Pattern InputInformation'][0]
def load_set(name,pd=15.,base=0):
    """导入 name.obj（版片）+ 按 name.json 缩放到真实尺寸、缝合。返回 {版片名: 编号}"""
    M=json.load(open(os.path.join(W,name+'.json'),encoding='utf8')); garment(name+'.obj'); idx={}; lines={}; n=pattern_api.GetPatternCount()
    print('版片数',n-base,'应为',len(M['panels']))
    for k,p in enumerate(M['panels']):
        i=base+k; d=info(i); pts=[(q['Point positionX'],q['Point positionY']) for q in d['PointList'][1:]]
        bb=pattern_api.GetBoundingBoxOfPattern(i); w,h=float(bb['Width']),float(bb['Height']); r=(p['size'][0]/w,p['size'][1]/h); idx[p['name']]=i
        x0=min(q[0] for q in pts); y0=min(q[1] for q in pts); c={}
        # 角点对应：用外框左下角归一化（外框可能比角点略大，取最近的角点）
        pos=pattern_api.GetPatternPiecePos(i); lx,ly=pos[0]-w/2,pos[1]-h/2
        def match():
            for nm,uv in p['corners']:
                e=[((q[0]-lx)/w-uv[0])**2+((q[1]-ly)/h-uv[1])**2 for q in pts]; c[nm]=(e.index(min(e)),min(e)**.5)
        match()
        for _ in range(6):        # 描版型时角旁边偶尔多认出一个点：删掉再重新对
            ex=[j for j in range(len(pts)) if j not in [b[0] for b in c.values()]]
            if not ex: break
            pattern_api.DeletePoint(i,ex[-1]); d=info(i); n0=len(pts); pts=[(q['Point positionX'],q['Point positionY']) for q in d['PointList'][1:]]; c.clear(); match()
            if len(pts)>=n0: print('  删不掉',p['name'],ex); break
        nl=len(d['LineList'])-1; bad={a:round(b[1],3) for a,b in c.items() if b[1]>.04}
        if len(pts)!=len(p['corners']) or bad: print('  !',p['name'],'角点',len(pts),'应为',len(p['corners']),'线',nl,bad,'多出的点',[(round((q[0]-lx)/w*p['size'][0]),round((q[1]-ly)/h*p['size'][1])) for j,q in enumerate(pts) if j not in [b[0] for b in c.values()]])
        lines[p['name']]=({a:b[0] for a,b in c.items()},len(pts)); pattern_api.SetPatternPieceName(i,p['name'])
        pattern_api.SetWidthShrinkagePercentage(i,100*r[0]); pattern_api.SetHeightShrinkagePercentage(i,100*r[1]); pattern_api.SetParticleDistanceOfPattern(i,pd)
        print('  ',i,p['name'],'缩放',round(r[0],3),round(r[1],3),'角点',c)
    def line(p,a,b):
        c,m=lines[p]; ia,ib=c[a],c[b]
        if (ia+1)%m==ib: return ia,True
        if (ib+1)%m==ia: return ib,False
        raise ValueError(f'{p} {a}-{b} 不是一条边：{ia},{ib}/{m}')
    ok=0
    for A,B in M['seams']:
        la,da=line(*A); lb,db=line(*B); ok+=bool(pattern_api.AddSeamlinePairGroup(idx[A[0]],la,idx[B[0]],lb,da,db))
    print('缝线',ok,'/',len(M['seams'])); return idx
