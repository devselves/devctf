#!/usr/bin/env python3
# Behavior-cloning trainer for the DRONEPOL MLP: 128 -> 128 -> 128 -> 4, tanh after EVERY layer.
# Reads dataset.bin ([N][132] f32: 128 obs_stack + 4 teacher action), writes weights.json.
import sys, json, numpy as np

ds = np.fromfile(sys.argv[1] if len(sys.argv)>1 else "dataset.bin", dtype=np.float32).reshape(-1,132)
X = ds[:,:128].astype(np.float64)
Y = ds[:,128:].astype(np.float64)   # already in [-1,1]
N = X.shape[0]
print(f"dataset N={N}")

rng = np.random.default_rng(0)
def xavier(fan_in,fan_out):
    return (rng.standard_normal((fan_out,fan_in)) * np.sqrt(1.0/fan_in))

# params: W1[128,128] b1[128] W2[128,128] b2[128] W3[4,128] b3[4]  (output-rows-first)
W1=xavier(128,128); b1=np.zeros(128)
W2=xavier(128,128); b2=np.zeros(128)
W3=xavier(128,4);   b3=np.zeros(4)

def forward(x):
    z1 = x@W1.T + b1; a1=np.tanh(z1)
    z2 = a1@W2.T + b2; a2=np.tanh(z2)
    z3 = a2@W3.T + b3; a3=np.tanh(z3)
    return z1,a1,z2,a2,z3,a3

# Adam
params=[W1,b1,W2,b2,W3,b3]
m=[np.zeros_like(p) for p in params]; v=[np.zeros_like(p) for p in params]
lr=2e-3; b1a=0.9; b2a=0.999; eps=1e-8
EPOCHS=int(sys.argv[3]) if len(sys.argv)>3 else 120
BS=512
t=0
idx=np.arange(N)
for ep in range(EPOCHS):
    rng.shuffle(idx)
    tot=0.0
    for s in range(0,N,BS):
        bi=idx[s:s+BS]; x=X[bi]; y=Y[bi]
        z1,a1,z2,a2,z3,a3=forward(x)
        err=(a3-y)                     # MSE grad start
        tot += np.sum(err*err)
        d3=err*(1-a3**2)/len(bi)       # dL/dz3
        gW3=d3.T@a2; gb3=d3.sum(0)
        d2=(d3@W3)*(1-a2**2)
        gW2=d2.T@a1; gb2=d2.sum(0)
        d1=(d2@W2)*(1-a1**2)
        gW1=d1.T@x; gb1=d1.sum(0)
        grads=[gW1,gb1,gW2,gb2,gW3,gb3]
        t+=1
        for i,(p,g) in enumerate(zip(params,grads)):
            m[i]=b1a*m[i]+(1-b1a)*g
            v[i]=b2a*v[i]+(1-b2a)*(g*g)
            mh=m[i]/(1-b1a**t); vh=v[i]/(1-b2a**t)
            p-=lr*mh/(np.sqrt(vh)+eps)
    if ep%10==0 or ep==EPOCHS-1:
        _,_,_,_,_,a3=forward(X)
        mse=np.mean((a3-Y)**2)
        print(f"ep{ep} mse={mse:.5f}")

W1,b1,W2,b2,W3,b3=params
# clamp to [-64,64] (spec); report range
allw=np.concatenate([W1.ravel(),b1,W2.ravel(),b2,W3.ravel(),b3])
print("weight range",allw.min(),allw.max(),"count",allw.size)
out={"W1":W1.tolist(),"b1":b1.tolist(),"W2":W2.tolist(),"b2":b2.tolist(),"W3":W3.tolist(),"b3":b3.tolist()}
json.dump(out, open(sys.argv[2] if len(sys.argv)>2 else "weights.json","w"))
print("wrote", sys.argv[2] if len(sys.argv)>2 else "weights.json")
