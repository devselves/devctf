# finish.py <brokenrom.nte> <m0..m16 hex, space or no space>  -> writes fixed.nte, verifies digest
import sys, hashlib
MASK64=(1<<64)-1
def f(b): return ((1<<((2*b)&6))^(1<<((b>>2)&7))^(1<<((b>>5)&7)))&0xff
def fnv1a(ms):
    h=0xcbf29ce484222325
    for m in ms: h=((h^m)*0x100000001b3)&MASK64
    return h
def sm(s):
    s=(s+0x9e3779b97f4a7c15)&MASK64; z=s
    z=((z^(z>>30))*0xbf58476d1ce4e5b9)&MASK64; z=((z^(z>>27))*0x94d049bb133111eb)&MASK64
    return s, z^(z>>31)
MUL=0x2360ed051fc65da44385df649fccf645
def ror(x,r): r&=63; return ((x>>r)|(x<<(64-r)))&MASK64
def pcg(seed,n):
    st=seed; o=[]
    for _ in range(4): st,z=sm(st); o.append(z)
    s1,s2,s3,s4=o
    state=(s1<<64)|s2; inc=(s3<<64)|((s4|1)&MASK64); res=[]
    for _ in range(n):
        lo=state&MASK64; hi=(state>>64)&MASK64
        res.append((ror(lo^hi,hi>>58)>>32)&0xff)
        state=(state*MUL+inc)&((1<<128)-1)
    return res

data=open(sys.argv[1],"rb").read()
N2=(2*len(data)-80)//6; N1=2*N2
stored=data[4:36].hex()
pre=data[:40+N2]            # magic+digest+sectionA+field4 (unchanged)
B=bytearray(data[40+N2:40+N2+N1])
mhex="".join(sys.argv[2:]).replace(","," ").split() if len(sys.argv)>3 else [sys.argv[2][i:i+2] for i in range(0,34,2)]
m=[int(x,16) for x in mhex]
assert len(m)==17, len(m)
fixed=bytearray(N1)
for i in range(17): fixed[i]=B[i]^m[i]
ps=pcg(fnv1a(m), N1-17)
for j,i in enumerate(range(17,N1)): fixed[i]=B[i]^f(ps[j])
dig=hashlib.sha256(bytes(fixed)).hexdigest()
print("stored digest:",stored)
print("fixed  digest:",dig)
print("DIGEST MATCH:",dig==stored)
rom=pre+bytes(fixed)
open("fixed.nte","wb").write(rom)
print("wrote fixed.nte (%d bytes)"%len(rom))
# show recovered encflag candidates (ambiguous f-inverse)
FINV={}
for b in range(256): FINV.setdefault(f(b),[]).append(b)
enc=[]
for mi in m:
    pr=[p for p in FINV.get(mi,[]) if 32<=p<127]
    enc.append(pr)
print("encflag preimages per pos:", [ "".join(chr(c) for c in e) for e in enc])
