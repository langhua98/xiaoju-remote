import numpy as np, sys
from panels import *
I=np.interp; SH=np.array([112,1394,-68.]); EL=np.array([284,1231,-87.]); WR=np.array([459,1068,-56.]); SZ=-64.
S=Set()
# ---- 身片（前 / 后）
YH,YB,EX=996.,1240.,1.32                      # 平面下摆、腋下高度、下摆多出的长度（堆出蓬度）
y3=lambda y: y if y>YB else YB-(YB-y)/EX       # 平面高度 → 立体高度
_ah=lambda y,ub: 157+(ub-157)*np.exp(-(y-1240)/20.)+3*np.clip((y-1322)/83,0,1)**2     # 袖窿：腋下往里挖，再顺着往上
HWs={1:lambda y: I(y,[YH,YB],[252,196]) if y<=YB else _ah(y,196),-1:lambda y: I(y,[YH,YB],[244,184]) if y<=YB else _ah(y,184)}
A3=lambda y: I(y,[1055,1130,1240,1322,1405],[178,172,168,160,160])
FZ=lambda y: I(y,[1055,1130,1180,1230,1280,1330,1352,1380,1410,1430,1450],[126,106,96,95,99,98,88,62,48,36,20])
BZ=lambda y: I(y,[1055,1130,1180,1230,1280,1330,1380,1430,1450],[-164,-126,-110,-110,-121,-127,-128,-122,-118])
NX,NY=62.,1448.
ys=lambda x: NY-max(abs(x)-NX,0)*(NY-1405)/(160-NX)
def body(sg):
    HW=HWs[sg]
    def w(x2,y2):
        Y=y3(y2); a=A3(Y); t=np.clip(x2/HW(y2),-1,1); Z=(FZ if sg>0 else BZ)(Y); e=SZ
        if Y>YB: e=SZ+sg*62*np.sqrt(max(0,1-((Y-1322)/83)**2)); x=x2*a/HW(y2); u=abs(x/a)
        else: x=a*np.sin(t*np.pi/2); u=abs(x/a)
        z=e+(Z-e)*(1-min(1,u)**2.4)**(1/2.4)
        if Y>YB: z=SZ+(z-SZ)*np.sqrt(np.clip((ys(x)-Y)/38,0,1))
        return (x*sg,Y,z)
    return w
arc=lambda a,b,f,n=16: [(a[0]+(b[0]-a[0])*t+f(t)[0],a[1]+(b[1]-a[1])*t+f(t)[1]) for t in np.linspace(0,1,n)]
for nm,sg,neck in (('Front',1,1368.),('Back',-1,1438.)):
    HW=HWs[sg]; hb,ub=HW(YH),HW(YB)
    c=[('h0',(-hb,YH)),('h1',(hb,YH)),('u1',(ub,YB)),('s1',(160,1405)),('n1',(NX,NY))]+([('v',(0,neck))] if sg>0 else [])+[('n0',(-NX,NY)),('s0',(-160,1405)),('u0',(-ub,YB))]
    k=0 if sg>0 else -1; ah=[(HW(y),y) for y in YB+165*np.linspace(0,1,60)**2]; ah[-1]=(160,1405)
    e={2:ah,6+k+1:[(-x,y) for x,y in ah[::-1]]}
    if sg>0: e[4]=arc((NX,NY),(0,neck),lambda t:(0,-7*np.sin(np.pi*t))); e[5]=arc((0,neck),(-NX,NY),lambda t:(0,-7*np.sin(np.pi*t)))
    else: e[4]=arc((NX,NY),(-NX,NY),lambda t:(0,(neck-NY)*np.sin(np.pi*t)))
    S.panel(nm,c,e,body(sg))
# 后片从背面看，X 反过来：前片的 1（她的左边）对后片的 0
S.seam(('Front','h1','u1'),('Back','h0','u0')); S.seam(('Front','h0','u0'),('Back','h1','u1'))
S.seam(('Front','s1','n1'),('Back','s0','n0')); S.seam(('Front','s0','n0'),('Back','s1','n1'))
# ---- 袖子（每只前后两片，缝在手臂上缘和下缘）
ax=EL-SH; LU=np.linalg.norm(ax); LF=np.linalg.norm(WR-EL)
def axis(s):   # 手臂轴线上离肩 s 毫米处
    p=SH+(EL-SH)*s/LU if s<LU else EL+(WR-EL)*(s-LU)/LF; return p
n1=np.array([.688,.726,0]); 
TOP,CAP,CUFF,LEN=27.,82.,432.,466.             # 肩顶在轴上的位置、袖山高、袖口起点、袖长（含堆在袖口上的 45）
SW=lambda v: 166+50*(lambda c:c*c*(3-2*c))(np.clip(v/.95,0,1))  # 每片宽（v：0 袖山 → 1 袖口），平滑变宽，免得多认出角点
def sleeve(side,fb):
    # 平面：y2 从 0（袖口）到 LEN（袖山顶）；上缘缝 x=0，下缘缝 x=±宽
    def w(x2,y2):
        v=1-y2/LEN; r0=SW(v); q=np.clip(abs(x2)/r0,0,1); th=q*np.pi; R=I(v,[0,.5,.85,.97,1],[54,58,64,50,40])
        s3=TOP+(CUFF-TOP)*v; low=TOP+120*q**1.0; s=low+(CUFF-low)*np.clip((v*LEN-CAP*np.sin(q*np.pi/2)**2)/(LEN-CAP*np.sin(q*np.pi/2)**2),0,1)
        p=axis(s)+R*(np.cos(th)*n1+fb*np.sin(th)*np.array([0,0,1.])); return (p[0]*side,p[1],p[2])
    return w
for side,sn in ((1,'L'),(-1,'R')):
    for fb,fn in ((1,'F'),(-1,'B')):
        d=-side*fb   # 这片在平面里往哪边展开（保证正面朝外）
        yu=LEN-CAP; cap=[(d*SW(CAP/LEN)*q,LEN-CAP*np.sin(q*np.pi/2)**2) for q in np.linspace(0,1,18)]; und=[(d*SW(1-y/LEN),y) for y in np.linspace(0,yu,200)]
        top=[(0.,y) for y in (0,LEN)]
        if d>0: c=[('ct',(0,0)),('cu',und[0]),('au',und[-1]),('at',(0,LEN))]; e={1:und,2:cap[::-1]}
        else: c=[('cu',und[0]),('ct',(0,0)),('at',(0,LEN)),('au',und[-1])]; e={2:cap,3:und[::-1]}
        S.panel(f'Sl{sn}{fn}',c,e,sleeve(side,fb))
        CW,CH=97.,44.; q=[(0,0),(d*CW,0),(d*CW,CH),(0,CH)]; cc=[('bt',q[0]),('bu',q[1]),('tu',q[2]),('tt',q[3])]
        if d<0: cc=[cc[1],cc[0],cc[3],cc[2]]
        def cw(x2,y2,side=side,fb=fb):
            th=np.clip(abs(x2)/CW,0,1)*np.pi; p=axis(476-y2)+33*(np.cos(th)*n1+fb*np.sin(th)*np.array([0,0,1.])); return (p[0]*side,p[1],p[2])
        S.panel(f'Cuff{sn}{fn}',cc,{},cw)
        S.seam((f'Sl{sn}{fn}','ct','cu'),(f'Cuff{sn}{fn}','tt','tu'))
        # 袖山缝袖窿：前片 1 = 她的左边；后片 0 = 她的左边
        b=('Front' if fb>0 else 'Back'); i='1' if (side>0)==(fb>0) else '0'; S.seam((f'Sl{sn}{fn}','at','au'),(b,'s'+i,'u'+i))
    for a,b in (('ct','at'),('cu','au')): S.seam((f'Sl{sn}F',a,b),(f'Sl{sn}B',a,b))
    for a,b in (('bt','tt'),('bu','tu')): S.seam((f'Cuff{sn}F',a,b),(f'Cuff{sn}B',a,b))
# ---- 下摆罗纹
for nm,sg in (('HemF',1),('HemB',-1)):
    BW,BH=232.,44.
    def hw(x2,y2,sg=sg):
        t=x2/BW*np.pi/2; Y=1011+y2; return (178*np.sin(t)*sg,Y,-22+sg*(147 if sg>0 else 143)*np.cos(t))
    S.panel(nm,[('b0',(-BW,0)),('b1',(BW,0)),('t1',(BW,BH)),('t0',(-BW,BH))],{},hw); S.seam((nm,'t0','t1'),('Front' if sg>0 else 'Back','h0','h1'))
S.seam(('HemF','b1','t1'),('HemB','b0','t0')); S.seam(('HemF','b0','t0'),('HemB','b1','t1'))
# ---- 帽子（放下来的样子：从领口往外摊在肩上、翻上来、再折进里面）。中间比两头宽，才摊得开
HFw,HBw,HH=170.,200.,100.
PR=np.array([(0,0),(18,-3),(32,3),(37,17),(30,31),(15,37),(2,32),(-4,16)],float); PD=np.r_[0,np.cumsum(np.linalg.norm(np.diff(PR,axis=0),axis=1))]; PL=PD[-1]
wf,wb=body(1),body(-1); FL,TP=9.,3.       # 中段、上沿比领口多出的宽度
sm=lambda t:(lambda c:c*c*(3-2*c))(np.clip(t,0,1))
fw=lambda y: HFw+FL*4*np.clip(y/HH,0,1)*(1-np.clip(y/HH,0,1))+TP*np.clip(y/HH,0,1)      # 前片：前中边直，肩边外鼓
bwid=lambda y: HBw/2+(fw(y)-HFw)*.8
SD=.62      # 两侧（肩线处）矮一些、窄一些，给垂在胸前的头发让位置
hf=lambda t: HH*(.24+(SD-.24)*sm(t*1.15))
hb=lambda t: HH*(1-(1-SD)*sm(np.abs(t)))          # 前中矮
def prof(N,q,ou,up):
    o=I(q,PD/PL,PR[:,0])*ou; u=I(q,PD/PL,PR[:,1])*up; r=np.array([N[0],0,N[2]+58.]); r/=np.linalg.norm(r); return tuple(np.array(N)+r*o+np.array([0,1.,0])*u)
def hoodF(side):
    def w(x2,y2):
        t=np.clip(x2*side/fw(y2),0,1); q=np.clip(y2/hf(t),0,1); N=wf(NX*t*side*.999,1368+(NY-1368)*t-7*np.sin(np.pi*t)-1.)
        g=.24+(SD-.24)*sm(t*1.15); return prof(N,q,g,g)
    return w
for side,sn in ((1,'L'),(-1,'R')):
    ys_=np.linspace(0,HH,200); sh=[(side*fw(y),y) for y in ys_*SD]; tp=[(side*fw(HH*SD)*t,hf(t)) for t in np.linspace(1,0,24)]
    if side>0: c=[('b0',(0,0)),('b1',sh[0]),('t1',sh[-1]),('t0',(0,hf(0)))]; e={1:sh,2:tp}
    else: c=[('b1',sh[0]),('b0',(0,0)),('t0',(0,hf(0))),('t1',sh[-1])]; e={2:tp[::-1],3:sh[::-1]}
    S.panel('Hood'+sn,c,e,hoodF(side))
def hoodB(x2,y2):
    t=np.clip(x2/bwid(y2),-1,1); X=-NX*t; N=wb(-X*.999,NY-14*np.cos(t*np.pi/2)-1.); g=1-(1-SD)*sm(abs(t)); return prof(N,np.clip(y2/hb(t),0,1),g*.95,g)
R=[(bwid(y),y) for y in np.linspace(0,HH*SD,200)]; Lf=[(-x,y) for x,y in R[::-1]]; TB=[(bwid(HH*SD)*t,hb(t)) for t in np.linspace(1,-1,60)]
S.panel('HoodB',[('b0',Lf[-1]),('b1',R[0]),('t1',R[-1]),('t0',Lf[0])],{1:R,2:TB,3:Lf},hoodB)
S.seam(('HoodL','b0','b1'),('Front','v','n1')); S.seam(('HoodR','b0','b1'),('Front','v','n0')); S.seam(('HoodB','b0','b1'),('Back','n0','n1'))
S.seam(('HoodL','b1','t1'),('HoodB','b0','t0')); S.seam(('HoodR','b1','t1'),('HoodB','b1','t1'))
S.save('hoodie')
