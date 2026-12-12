def f(b): return ((1<<((2*b)&6))^(1<<((b>>2)&7))^(1<<((b>>5)&7)))&0xff
data=open("brokenrom.nte","rb").read()
N2=(2*len(data)-80)//6; N1=2*N2
A=data[36:36+N2]; B=data[40+N2:40+N2+N1]
lowD=[(A[k//2]&0xf) if k%2==0 else (A[k//2]>>4) for k in range(N1)]
lowB=[0]*N1
for k in range(N1): lowB[k]=lowD[k]^(lowB[k-3] if k>=3 else 0)
lowM=[(B[i]&0xf)^lowB[i] for i in range(N1)]
fvals=sorted(set(f(b) for b in range(256)))
by_low={}
for v in fvals: by_low.setdefault(v&0xf,[]).append(v)
cands=[ by_low.get(lowM[i],[]) for i in range(17) ]
import math; print("product=%.3e"%math.prod(len(c) for c in cands))
K=24; lowf=lowM[17:17+K]
# precompute fbox low-nibble table for fast j=0 check
with open("brute3.c","w") as o:
    o.write('#include <stdio.h>\n#include <stdint.h>\n#include <pthread.h>\n')
    o.write('typedef uint64_t u64; typedef unsigned __int128 u128;\n')
    o.write('static uint8_t flo[256];\n')  # fbox[b]&0xf
    for i in range(17):
        o.write("static uint8_t C%d[]={%s}; enum{NN%d=%d};\n"%(i,",".join(str(x) for x in cands[i]),i,len(cands[i])))
    o.write("static uint8_t lowf[%d]={%s};\n"%(K,",".join(str(x) for x in lowf)))
    o.write("static const u128 MUL=((u128)0x2360ed051fc65da4ULL<<64)|0x4385df649fccf645ULL;\n")
    o.write("#define SM(s) ({u64 _z;(s)+=0x9e3779b97f4a7c15ULL;_z=(s);_z=(_z^(_z>>30))*0xbf58476d1ce4e5b9ULL;_z=(_z^(_z>>27))*0x94d049bb133111ebULL;_z^(_z>>31);})\n")
    o.write("static volatile int found=0;\n")
    # partition over (i0,i1,i2): 6*8*7=336 combos. thread t handles combos where (idx%NT==t)
    o.write("#define NT 8\n")
    o.write("static void* work(void*p){long tid=(long)p; long combo=0;\n")
    o.write("u64 basis=0xcbf29ce484222325ULL,PR=0x100000001b3ULL; uint8_t m[17];\n")
    o.write("for(int i0=0;i0<NN0;i0++){m[0]=C0[i0];u64 h0=(basis^m[0])*PR;\n")
    o.write("for(int i1=0;i1<NN1;i1++){m[1]=C1[i1];u64 h1=(h0^m[1])*PR;\n")
    o.write("for(int i2=0;i2<NN2;i2++){ if((combo++%NT)!=tid)continue; m[2]=C2[i2];u64 h2=(h1^m[2])*PR;\n")
    for i in range(3,17):
        o.write("for(int i%d=0;i%d<NN%d;i%d++){m[%d]=C%d[i%d];u64 h%d=(h%d^m[%d])*PR;\n"%(i,i,i,i,i,i,i,i,i-1,i))
    o.write(" u64 h=h16; u64 st=h; u64 s1=SM(st), s2=SM(st);\n")
    o.write(" // j=0 fast check with partial state (lo=s2,hi=s1)\n")
    o.write(" {u64 lo=s2,hi=s1,xs=lo^hi;int rot=hi>>58;u64 out=(xs>>rot)|(xs<<((64-rot)&63));if(flo[(out>>32)&0xff]!=lowf[0])continue;}\n")
    o.write(" u64 s3=SM(st), s4=SM(st);\n")
    o.write(" u128 state=((u128)s1<<64)|s2; u128 inc=((u128)s3<<64)|(s4|1ULL);\n")
    o.write(" int ok=1; for(int j=0;j<%d;j++){u64 lo=(u64)state,hi=(u64)(state>>64),xs=lo^hi;int rot=hi>>58;u64 out=(xs>>rot)|(xs<<((64-rot)&63));if(flo[(out>>32)&0xff]!=lowf[j]){ok=0;break;}state=state*MUL+inc;}\n"%K)
    o.write(" if(ok){found=1;printf(\"MATCH m=\");for(int t=0;t<17;t++)printf(\"%02x \",m[t]);printf(\"seed=%016llx\\n\",(unsigned long long)h);fflush(stdout);}\n")
    o.write("}"*14+"\n")       # close i3..i16
    o.write("}}}\n")            # close i2,i1,i0
    o.write("return 0;}\n")
    o.write("int main(){for(int b=0;b<256;b++)flo[b]=((1<<((2*b)&6))^(1<<((b>>2)&7))^(1<<((b>>5)&7)))&0xf;\n")
    o.write(" pthread_t th[NT];for(long t=0;t<NT;t++)pthread_create(&th[t],0,work,(void*)t);\n")
    o.write(" for(int t=0;t<NT;t++)pthread_join(th[t],0); printf(\"done\\n\");return 0;}\n")
print("wrote brute3.c")
