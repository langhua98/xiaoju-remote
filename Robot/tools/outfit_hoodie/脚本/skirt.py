# 百褶裙：前后两片扇形，褶子直接做在立体起始形状里；裙腰是一条冻住的窄条
import numpy as np
from panels import *
I=np.interp; S=Set(); N=20; YT,YH=1046.,770.; OFF=13.; G=4.5
K=[760,820,880,940,1000,1060,1110]
ax=lambda y:(I(y,K,[206,192,178,165,152,127,104])+OFF, I(y,K,[126,118,114,104,95,90,80])+OFF, I(y,K,[186,169,163,149,137,127,92])+OFF)
def ring(y):      # 这个高度的外圈：角度 → 弧长表（0 = 她左侧，逆时针绕：左→前→右→后）
    a,f,b=ax(y); th=np.linspace(0,2*np.pi,721); x=a*np.cos(th); z=np.where(np.sin(th)>0,f,b)*np.sin(th); s=np.r_[0,np.cumsum(np.hypot(np.diff(x),np.diff(z)))]; return x,z,s
WV=lambda y: ring(y)[2][-1]/N; WH=lambda y: I(y,[YH,YT],[27,17]); 
full=lambda y: (WV(y)+2*WH(y))*N/2          # 一片的平面宽
TH=(full(YH)-full(YT))/(YT-YH); R0=full(YT)/TH; print('腰围',round(WV(YT)*N),'裙摆',round(WV(YH)*N),'平面宽',round(full(YT)),round(full(YH)),'扇形角',round(TH,3))
RG={y:ring(y) for y in np.arange(YH-6,YT+20,2.)}
def pt(half,s,y):
    x,z,L=RG[min(RG,key=lambda q:abs(q-y))]; wv=L[-1]/N; wh=WH(y); T=wv+2*wh; k=min(int(s*N/2),N//2-1); t=(s*N/2-k)*T
    # t：外层 0→wv，往回压到下面 wv→wv-wh，再往前 →wv
    if t<wv: p=t; d=2*G*(1-t/wv)
    elif t<wv+wh: p=2*wv-t; d=1.35*G*(t-wv)/wh
    else: p=t-2*wh; d=1.35*G+.65*G*(t-wv-wh)/wh
    q=((k+(0 if half==0 else N//2))*wv+p)%L[-1]; X=I(q,L,x); Z=I(q,L,z); n=np.hypot(X,Z+20); return X*(1-d/n),Z-(Z+20)*d/n
def panel(nm,half,y0,y1,h):
    # 平面：扇形，圆心在上方；角度 a∈[-TH/2,TH/2]，左边（a 小）= s 小
    r=lambda y:R0+(YT-y); P=lambda s,y:(r(y)*np.sin((s-.5)*TH),-r(y)*np.cos((s-.5)*TH))
    arc=lambda y,rev:[P(s,y) for s in (np.linspace(1,0,1500) if rev else np.linspace(0,1,1500))]
    def w(px,py):
        y=YT-(np.hypot(px,py)-R0); s=np.clip(np.arctan2(px,-py)/TH+.5,0,1); X,Z=pt(half,s,np.clip(y,YH-5,YT+18)); return X,y,Z
    S.panel(nm,[('b0',P(0,y0)),('b1',P(1,y0)),('t1',P(1,y1)),('t0',P(0,y1))],{0:arc(y0,False),2:arc(y1,True)},w,h)
panel('SkF',0,YH,YT,5.); panel('SkB',1,YH,YT,5.); panel('WbF',0,YT+1,YT+15,4.); panel('WbB',1,YT+1,YT+15,4.)
S.seam(('SkF','b1','t1'),('SkB','b0','t0')); S.seam(('SkB','b1','t1'),('SkF','b0','t0'))
S.seam(('SkF','t0','t1'),('WbF','b0','b1')); S.seam(('SkB','t0','t1'),('WbB','b0','b1'))
S.save('skirt')
