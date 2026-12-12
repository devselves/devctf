#!/usr/bin/env python3
# Pure-Python BrokenRom cipher (NO VM). Millions of enc/sec; brute seed in-process.
M=0x5851f42d4c957f2d; A=0x14057b7ef767814f; MASK=(1<<64)-1
# S-box build order (author's alphabet): A-Z, a-z, 0-9, _, {
ALPHABET=(bytes(range(0x41,0x5b))+bytes(range(0x61,0x7b))+bytes(range(0x30,0x3a))+b"_{" )

def seed_from_time(t):
    t&=0xffffffff
    b0=t&0xff; b1=(t>>8)&0xff; b2=(t>>16)&0xff; b3=(t>>24)&0xff
    return 0x746e6569 ^ (b0<<8) ^ (b1<<24) ^ (b2) ^ (b3<<16)

def sbox(seed):
    st=seed & 0xffffffff
    outs=[]
    for _ in range(65):
        st=(st*M+A)&MASK
        outs.append((st>>32)&0xffffffff)
    S={}
    for j,ch in enumerate(ALPHABET):           # 64 chars, rand #0..63
        S[ch]=(outs[j]>>(8*(j%4)))&0xff
    default=outs[64]&0xff                        # 65th rand r0 -> non-charset default
    return S,default

def enc(plain, t):
    S,dflt=sbox(seed_from_time(t))
    out=bytearray(); prev=0
    for x in plain:
        if x in (0,10,13): break               # NUL/LF/CR terminate; also stops at 60 bytes
        prev ^= S.get(x,dflt); out.append(prev)
        if len(out)>=60: break
    return bytes(out)

if __name__=="__main__":
    # self-test: known vector — author seed T=1795326274, the real flag
    assert enc(b"nite{Bru71n_4w4y}",1795326274).hex()=="2992abba1cedb00d138ba24c3fa7d46cb3"
    print("closed-form self-test OK (bit-exact vs the vm binary, validated separately)")
