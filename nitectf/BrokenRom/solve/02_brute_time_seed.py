import os,subprocess,sys,time
from multiprocessing import Pool
M5=[0x02,0x10,0x64,0x70,0x80]
def f(b): return ((1<<((2*b)&6))^(1<<((b>>2)&7))^(1<<((b>>5)&7)))&0xff
HOME=os.path.expanduser("~")
base=int(os.stat("brokenrom.nte").st_mtime)
# constant input, written once
open("flag.txt","wb").write(b"nite{"+b"a"*12)
BASE_ENV=dict(os.environ); BASE_ENV["LD_PRELOAD"]="/tmp/hook6.so"; BASE_ENV["LD_LIBRARY_PATH"]="."; BASE_ENV["FAKESTATUS"]=HOME+"/fsMin"
def check(T):
    env=dict(BASE_ENV); env["FIX_TIME"]=str(T)
    r=subprocess.run(["./vm","fixed.nte"],env=env,stderr=subprocess.PIPE,stdout=subprocess.DEVNULL)
    for l in r.stderr.split(b"\n"):
        if l.startswith(b"hex="):
            h=l[4:].split(b" ")[0]
            if len(h)>=10:
                o=bytes.fromhex(h.decode())
                if all(f(o[i])==M5[i] for i in range(5)): return T
    return None
if __name__=="__main__":
    lo=base-3*86400; hi=base+120
    print("base",base,"brute",lo,"..",hi,"=",hi-lo,"secs"); sys.stdout.flush()
    t0=time.time(); hits=[]
    with Pool(8) as p:
        for i,res in enumerate(p.imap_unordered(check, range(lo,hi), chunksize=200)):
            if res is not None: print("HIT T=",res); sys.stdout.flush(); hits.append(res)
    print("done %.0fs hits=%s"%(time.time()-t0,hits))
