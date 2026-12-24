# 人台 + 裙子外形（模拟时撑着卫衣下摆），单位厘米：python collider.py 8 avatar_skirt.obj
import numpy as np,sys
off=float(sys.argv[1]); out=sys.argv[2]
Y=np.arange(750,1111,10.); K=[760,820,880,940,1000,1060,1110]
a=np.interp(Y,K,[199,188,176,165,152,127,104])+off; f=np.interp(Y,K,[114,112,112,104,95,90,80])+off; b=np.interp(Y,K,[178,165,161,149,137,127,92])+off
n=96; th=np.arange(n)/n*2*np.pi; V=[];F=[]
for y,A,Fz,B in zip(Y,a,f,b):
    c=np.cos(th); z=np.where(c>0,Fz,B)*np.sign(c)*np.abs(c)**(2/2.1)-0; V+=[(A*np.sign(s)*abs(s)**(2/2.1),y,zz) for s,zz in zip(np.sin(th),z)]
for j in range(len(Y)-1):
    for i in range(n): p=j*n+i;q=j*n+(i+1)%n; F+=[(p,q,q+n),(p,q+n,p+n)]
k=len(V); V+=[(0,Y[0],-25),(0,Y[-1],-10)]; t=(len(Y)-1)*n
for i in range(n): F+=[(k,(i+1)%n,i),(k+1,t+i,t+(i+1)%n)]
src=open('Yuki_人台_cm.obj',encoding='utf8').read().rstrip().split('\n'); nv=sum(l.startswith('v ') for l in src)
open(out,'w',encoding='utf8').write('\n'.join(src+['o SkirtForm']+['v %.4f %.4f %.4f'%(x/10,y/10,z/10) for x,y,z in V]+['f %d %d %d'%tuple(i+nv+1 for i in t) for t in F])+'\n'); print(out,nv,len(V))
