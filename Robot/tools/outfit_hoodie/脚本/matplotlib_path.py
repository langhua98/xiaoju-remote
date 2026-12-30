import numpy as np
def inside(B,P):
    x,y=P[:,0],P[:,1]; c=np.zeros(len(P),bool); X,Y=B[:,0],B[:,1]; X2,Y2=np.roll(X,-1),np.roll(Y,-1)
    for a,b,a2,b2 in zip(X,Y,X2,Y2):
        if b==b2: continue
        m=((b>y)!=(b2>y))&(x<(a2-a)*(y-b)/(b2-b)+a); c^=m
    return c
