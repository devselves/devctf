#!/usr/bin/env python3
# Pure-python MIPS R3000 (PSX, little-endian) disassembler + xref/HILO scanner.
import struct, sys

PATH = sys.argv[1] if len(sys.argv) > 1 else "crawler.exe"
raw = open(PATH, "rb").read()
assert raw[:8] == b"PS-X EXE", "not a PSX-EXE"
pc0   = struct.unpack("<I", raw[0x10:0x14])[0]
taddr = struct.unpack("<I", raw[0x18:0x1c])[0]
tsize = struct.unpack("<I", raw[0x1c:0x20])[0]
TEXT  = raw[0x800:0x800+tsize]
BASE  = taddr
END   = taddr + tsize
def fo2va(f): return BASE + (f - 0x800)
def va2fo(v): return (v - BASE) + 0x800
def word(va):
    o = va - BASE
    if o < 0 or o+4 > len(TEXT): return None
    return struct.unpack("<I", TEXT[o:o+4])[0]

REG=["zero","at","v0","v1","a0","a1","a2","a3","t0","t1","t2","t3","t4","t5","t6","t7",
     "s0","s1","s2","s3","s4","s5","s6","s7","t8","t9","k0","k1","gp","sp","fp","ra"]
def s16(x): return x-0x10000 if x & 0x8000 else x

SPECIAL={0x00:"sll",0x02:"srl",0x03:"sra",0x04:"sllv",0x06:"srlv",0x07:"srav",
 0x08:"jr",0x09:"jalr",0x0c:"syscall",0x0d:"break",0x10:"mfhi",0x11:"mthi",
 0x12:"mflo",0x13:"mtlo",0x18:"mult",0x19:"multu",0x1a:"div",0x1b:"divu",
 0x20:"add",0x21:"addu",0x22:"sub",0x23:"subu",0x24:"and",0x25:"or",
 0x26:"xor",0x27:"nor",0x2a:"slt",0x2b:"sltu"}
OP={0x02:"j",0x03:"jal",0x04:"beq",0x05:"bne",0x06:"blez",0x07:"bgtz",
 0x08:"addi",0x09:"addiu",0x0a:"slti",0x0b:"sltiu",0x0c:"andi",0x0d:"ori",
 0x0e:"xori",0x0f:"lui",0x20:"lb",0x21:"lh",0x22:"lwl",0x23:"lw",0x24:"lbu",
 0x25:"lhu",0x26:"lwr",0x28:"sb",0x29:"sh",0x2a:"swl",0x2b:"sw",0x2e:"swr"}

def dis(va):
    i = word(va)
    if i is None: return "???"
    op=i>>26; rs=(i>>21)&31; rt=(i>>16)&31; rd=(i>>11)&31; sh=(i>>6)&31; fn=i&63
    imm=i&0xffff; tgt=i&0x3ffffff
    if i==0: return "nop"
    if op==0:
        m=SPECIAL.get(fn,"spec?%02x"%fn)
        if m in("sll","srl","sra"): return f"{m} {REG[rd]},{REG[rt]},{sh}"
        if m in("sllv","srlv","srav"): return f"{m} {REG[rd]},{REG[rt]},{REG[rs]}"
        if m=="jr": return f"jr {REG[rs]}"
        if m=="jalr": return f"jalr {REG[rd]},{REG[rs]}"
        if m in("mfhi","mflo"): return f"{m} {REG[rd]}"
        if m in("mthi","mtlo"): return f"{m} {REG[rs]}"
        if m in("mult","multu","div","divu"): return f"{m} {REG[rs]},{REG[rt]}"
        if m=="syscall": return "syscall"
        if m=="break": return "break"
        return f"{m} {REG[rd]},{REG[rs]},{REG[rt]}"
    if op==1:
        sub={0:"bltz",1:"bgez",16:"bltzal",17:"bgezal"}.get(rt,"regimm?")
        dst=va+4+(s16(imm)<<2); return f"{sub} {REG[rs]},0x{dst:08x}"
    m=OP.get(op,"op?%02x"%op)
    if m in("j","jal"):
        dst=((va+4)&0xf0000000)|(tgt<<2); return f"{m} 0x{dst:08x}"
    if m in("beq","bne"):
        dst=va+4+(s16(imm)<<2); return f"{m} {REG[rs]},{REG[rt]},0x{dst:08x}"
    if m in("blez","bgtz"):
        dst=va+4+(s16(imm)<<2); return f"{m} {REG[rs]},0x{dst:08x}"
    if m=="lui": return f"lui {REG[rt]},0x{imm:04x}"
    if m in("addi","addiu","slti","sltiu","andi","ori","xori"):
        return f"{m} {REG[rt]},{REG[rs]},0x{imm:04x}"
    # loads/stores
    return f"{m} {REG[rt]},0x{imm:04x}({REG[rs]})"

def block(va, n=40):
    out=[]
    for k in range(n):
        a=va+4*k; out.append(f"{a:08x}: {word(a):08x}  {dis(a)}")
    return "\n".join(out)

# HILO scan: reconstruct lui+addiu/ori addresses, record xrefs to targets.
def hilo_xrefs(targets):
    tset=set(targets); hits={t:[] for t in targets}; sio=[]
    hi=[0]*32
    va=BASE
    while va < END:
        i=word(va)
        if i is not None and i>>26==0x0f:  # lui
            rt=(i>>16)&31; hi[rt]=(i&0xffff)<<16
        elif i is not None:
            op=i>>26; rs=(i>>21)&31; rt=(i>>16)&31; imm=i&0xffff
            if op in(0x09,0x0d,0x08):  # addiu/ori/addi
                base=hi[rs]
                addr=(base + s16(imm)) & 0xffffffff if op!=0x0d else (base|imm)
                if addr in tset: hits[addr].append(va)
                # SIO1 region 0x1F801050..0x1F80105F
                if 0x1f801050 <= addr <= 0x1f80105f: sio.append((va,addr))
                hi[rt]=addr  # chain
            elif op in(0x20,0x21,0x23,0x24,0x25,0x28,0x29,0x2b):  # load/store w/ offset
                base=hi[rs]; addr=(base+s16(imm))&0xffffffff
                if 0x1f801050 <= addr <= 0x1f80105f: sio.append((va,addr,OP[op]))
        va+=4
    return hits, sio

# targets: string vaddrs of interest
STRFO={
 "LINK UP":0xc6fc,"LINK DENIED":0xc704,"LINKING":0xc710,"CRAWL001":0xc82c,
 "CRAWL-DIM-K1":0xc850,"CRAWL-DIM-N1":0xc860,"SecretKeeper":0xc938,
 "decoyflag":0xca7c,"Chest":0xcd1c,"Flag":0xcd24,
}
STR={k:fo2va(v) for k,v in STRFO.items()}

if __name__=="__main__" and len(sys.argv)>=4 and sys.argv[2]=="dis":
    a=int(sys.argv[3],16); n=int(sys.argv[4]) if len(sys.argv)>4 else 48
    print(block(a,n)); sys.exit()

if __name__=="__main__":
    print(f"pc0={pc0:08x} text=[{BASE:08x},{END:08x}] size={tsize:#x}")
    print("=== string vaddrs ===")
    for k,v in STR.items(): print(f"  {k:14s} {v:08x}")
    hits,sio=hilo_xrefs(list(STR.values()))
    print("=== XREFS to strings ===")
    inv={v:k for k,v in STR.items()}
    for t,xs in hits.items():
        print(f"  {inv[t]:14s} {t:08x}: "+(", ".join(f"{x:08x}" for x in xs) if xs else "(none)"))
    print(f"=== SIO1 (0x1F80105x) accesses: {len(sio)} ===")
    for e in sio[:60]: print("  ", " ".join(f"{z:08x}" if isinstance(z,int) else z for z in e))
