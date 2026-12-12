from keccak import keccak256
CONST=bytes.fromhex("f6670fd53daa83754e9d500ce3cba103c5214a8f6721486f38f9ea31ef445e63")
def x32(a,b): return bytes(x^y for x,y in zip(a,b))
hits=[]
for K in range(0x10000):
    kpad=K.to_bytes(32,'big')
    h1=keccak256(kpad)
    flag32=x32(h1,CONST)
    if flag32[:5]==b'nite{':
        # tail byte
        h2=keccak256(h1)
        tail=h2[0]^0xcd
        full=flag32+bytes([tail])
        hits.append((K,full))
for K,full in hits:
    try: s=full.decode()
    except: s=repr(full)
    print("K=0x%04x (%d)  ->  %s"%(K,K,s))
print("total hits:",len(hits))
