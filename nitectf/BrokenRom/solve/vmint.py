#!/usr/bin/env python3
# Full interpreter for the BrokenRom vm. Run on the box (reads fixed.nte).
import sys, hashlib, struct

M = 0x5851f42d4c957f2d
A = 0x14057b7ef767814f
MASK = (1<<64)-1
PERMS = [[0,1,2],[0,2,1],[1,0,2],[1,2,0],[2,0,1],[2,1,0]]
SIZE = [1,1,1,1,1,1,2,2,2,3,3,6,4,1,1,4]   # table @0x400ac0 (bytes per selector)
# register-file byte offset for each selector (base 0x4050c0)
ROFF = {0:0,1:1,2:2,3:3,4:4,5:5,6:0,7:2,8:4,9:0,10:3,11:0,12:8,13:12,14:13,15:16}

def reshuffle(tables, state):
    for t in range(3):
        tbl = tables[t]
        for i in range(255,0,-1):
            state = (state*M + A) & MASK
            j = (state>>32) % (i+1)
            tbl[i],tbl[j] = tbl[j],tbl[i]
    return state

class VM:
    def __init__(self, rom, infile):
        assert rom[:4]==b'nite'
        fs=len(rom); N2=(2*fs-80)//6; N1=2*N2
        self.sB = rom[40+N2:40+N2+N1]
        self.ninstr = N1//3
        self.seed = struct.unpack('<I', rom[36+N2:40+N2])[0]
        # register file / data memory: offsets 0..275 (data mem base at off 20 = 0x4050d4)
        self.RF = bytearray(0x200)
        self.DM = 20                      # data-mem base offset inside RF
        # prng/shuffle state
        self.state = self.seed & MASK
        self.counter = 0
        self.tables = [list(range(256)) for _ in range(3)]
        self.op_sbox=self.operand_sbox=self.third_sbox=None
        # rand-opcode prng (separate state @0x405258)
        self.rstate = 0
        # files
        self.infile = infile
        self.inpos = 0
        self.out = bytearray()
        self.handles = {}   # idx -> ('in'|'out')
        self.cur = 0        # [0x4050c8] selected handle idx
        self.trace=False; self.tlog=[]
        self.halt=None
    # ---- reg access ----
    def rd(self, sel):
        off=ROFF[sel]; n=SIZE[sel]
        return int.from_bytes(self.RF[off:off+n],'little')
    def wr(self, sel, val):
        off=ROFF[sel]; n=SIZE[sel]
        self.RF[off:off+n]=(val & ((1<<(8*n))-1)).to_bytes(n,'little')
    def rd_signed(self, sel):
        n=SIZE[sel]; v=self.rd(sel); b=8*n
        if v & (1<<(b-1)): v-=(1<<b)
        return v
    def dm_get(self,i): return self.RF[self.DM + (i & 0xff)]
    def dm_set(self,i,v): self.RF[self.DM + (i & 0xff)] = v & 0xff
    # ---- shuffle ----
    def do_shuffle(self):
        if getattr(self,'replay',False): return
        if self.counter==0:
            self.tables=[list(range(256)) for _ in range(3)]
            self.state=reshuffle(self.tables,self.state)
        c=self.counter; p=PERMS[c]
        self.op_sbox=self.tables[p[0]]; self.operand_sbox=self.tables[p[1]]; self.third_sbox=self.tables[p[2]]
        self.counter=(c+1)%6
    def do_reseed(self, newpc, seed8):
        if getattr(self,'replay',False): return
        self.state=seed8 & MASK
        self.tables=[list(range(256)) for _ in range(3)]
        self.state=reshuffle(self.tables,self.state)
        c=newpc%6; p=PERMS[c]
        self.op_sbox=self.tables[p[0]]; self.operand_sbox=self.tables[p[1]]; self.third_sbox=self.tables[p[2]]
        self.counter=(c+1)%6
    # ---- syscalls ----
    def sys(self, num):
        if num==0:   # fopen: name from DM[third[reg0]], mode from reg1
            base=self.third_sbox[self.rd(0)]
            name=bytearray()
            k=0
            while True:
                ch=self.dm_get(base+k)
                if ch==0: break
                name.append(ch); k+=1
            name=bytes(name); mode=self.rd(1)
            idx=next(i for i in range(3,16) if i not in self.handles)
            if name==b'flag.txt' and mode==0: self.handles[idx]='in'; self.inpos=0
            elif name==b'encflag': self.handles[idx]='out'
            else: self.handles[idx]=None   # unknown file -> treat as failed/empty
            self.wr(12, idx)               # fopen sets sel12 register to the handle idx
        elif num==1: # fread: dest DM[third[reg0]], count reg1, into current handle
            h=self.handles.get(self.rd(12))
            cnt=min(self.rd(1),256); base=self.third_sbox[self.rd(0)]
            if h=='in':
                data=self.infile[self.inpos:self.inpos+cnt]; self.inpos+=len(data)
                for k,b in enumerate(data): self.dm_set(base+k,b)
                self.wr(0,len(data))
            else: self.wr(0,0)
        elif num==2: # fwrite: src DM[third[reg0]], count reg1, from current handle
            h=self.handles.get(self.rd(12))
            cnt=min(self.rd(1),256); base=self.third_sbox[self.rd(0)]
            buf=bytes(self.dm_get(base+k) for k in range(cnt))
            if h=='out': self.out+=buf; self.wr(0,cnt)
            else: self.wr(0,0)
        elif num==3: # fclose
            self.handles.pop(self.rd(12),None); self.wr(12,0)
        elif num==4: # seed rand-prng from reg11 (mov eax,eax -> low 32 bits only!)
            self.rstate=self.rd(11) & 0xffffffff
        elif num==5: # rand -> r0..r3
            self.rstate=(self.rstate*M+A)&MASK; v=(self.rstate>>32)&0xffffffff
            self.RF[0:4]=v.to_bytes(4,'little')
        elif num==6: # exit(reg0)
            self.halt=self.rd(0)
        elif num==7: # time -> reg11
            import os
            t=int(os.environ.get("FAKE_TIME","0"))
            self.wr(11, t & ((1<<48)-1))   # reg11 is 6 bytes
        else:
            self.halt=1
    # ---- one instruction; returns True if it was a jump (no post-shuffle) ----
    def exec1(self, pc):
        sB=self.sB; base=3*pc
        opb=sB[base]; op1=sB[base+1]; op2=sB[base+2]
        opc=self.op_sbox[opb]&0xf
        osb=self.operand_sbox; tsb=self.third_sbox
        def sel1(): return osb[op1]&0xf
        def sel2(): return osb[op2]&0xf
        if self.trace: self.tlog.append((pc,opc,op1,op2))
        if opc==0:    # MOVI reg[sel(op1)] = op2
            self.wr(sel1(), op2)
        elif opc==1:  # MOV reg[sel op1] = reg[sel op2]
            self.wr(sel1(), self.rd(sel2()))
        elif opc==2:  # SHIFT reg[op1] by signed reg[op2]
            d=sel1(); s=sel2(); sv=self.rd_signed(s); k=abs(sv)%(8*SIZE[d]); v=self.rd(d)
            self.wr(d, (v>>k) if sv>=0 else (v<<k))
        elif opc==3:  # LD reg[op1] = DM[third[reg[op2]] ..] (size(op1) bytes LE)
            d=sel1(); s=sel2(); addr=tsb[self.rd(s)&0xff]; n=SIZE[d]
            val=0
            for k in range(n): val |= self.dm_get(addr+k) << (8*k)
            self.wr(d,val)
        elif opc==4:  # ST DM[third[reg[op1]]..] = reg[op2]  (size(op2) bytes)
            a=sel1(); s=sel2(); addr=tsb[self.rd(a)&0xff]; val=self.rd(s); n=SIZE[s]
            for k in range(n): self.dm_set(addr+k, (val>>(8*k))&0xff)
        elif opc==5:  # PUSH reg[op1]  (size bytes to DM[SP..], SP-=size)
            s=sel1(); val=self.rd(s); n=SIZE[s]; sp=self.RF[13]
            for k in range(n): self.dm_set(sp+k,(val>>(8*k))&0xff)
            self.RF[13]=(sp-n)&0xff
        elif opc==6:  # PUSH imm byte op1 ; DM[SP]=op1 ; SP-=1
            sp=self.RF[13]; self.dm_set(sp,op1); self.RF[13]=(sp-1)&0xff
        elif opc==7:  # POP reg[op1] ; SP+=size ; reg=DM[SP..]
            d=sel1(); n=SIZE[d]; sp=(self.RF[13]+n)&0xff; self.RF[13]=sp
            val=0
            for k in range(n): val |= self.dm_get(sp+k)<<(8*k)
            self.wr(d,val)
        elif opc==8:  # ADD reg[op1]+=reg[op2]
            d=sel1(); self.wr(d, self.rd(d)+self.rd(sel2()))
        elif opc==9:  # INC
            d=sel1(); self.wr(d, self.rd(d)+1)
        elif opc==10: # DEC
            d=sel1(); self.wr(d, self.rd(d)-1)
        elif opc==11: # MUL reg[op1]*=reg[op2]
            d=sel1(); self.wr(d, self.rd(d)*self.rd(sel2()))
        elif opc==12: # XOR reg[op1]^=reg[op2]
            d=sel1(); self.wr(d, self.rd(d)^self.rd(sel2()))
        elif opc==13: # CMP reg[op1],reg[op2] -> flags @off12
            a=self.rd_signed(sel1()); b=self.rd_signed(sel2())
            fl=self.RF[12]&0xf0
            if a<b: fl|=0x2
            elif a==b: fl|=0x5
            else: fl|=0x8        # greater: cmovg loads (flags|8), NOT |5
            self.RF[12]=fl
        elif opc==14: # JCC
            cond=op1
            taken = (cond==0) or ((self.RF[12]&cond)!=0)
            if taken:
                off=self.rd_signed(sel2()); newpc=pc+off
                if newpc<0 or newpc>=self.ninstr: self.halt=1; return True
                seed8=int.from_bytes(self.sB[base+3:base+11],'little')
                self.do_reseed(newpc, seed8)
                self.wr(15,newpc)   # PC = newpc
            else:
                self.wr(15, pc+4)
                for _ in range(4): self.do_shuffle()
            return True
        elif opc==15: # SYS (raw op1)
            self.sys(op1)
        # non-jump: advance PC
        if opc!=14:
            self.wr(15, pc+1)
        return False
    def run(self, maxsteps=2_000_000, stop_pc=None, schedule=None, record=False):
        # schedule: list of (op_sbox,operand_sbox,third_sbox) per step -> skip reshuffles (fast replay)
        self.replay = schedule is not None
        recs=[] if record else None
        if not self.replay:
            self.do_shuffle()               # main @403629
        self.RF[13]=0xff
        self.wr(15,0)
        steps=0
        while self.halt is None and steps<maxsteps:
            pc=self.rd(15)
            if stop_pc is not None and pc==stop_pc:
                return self.out, self.halt, steps
            if pc>=self.ninstr: self.halt=1; break
            if self.replay:
                self.op_sbox,self.operand_sbox,self.third_sbox = schedule[steps]
            if record:
                recs.append((self.op_sbox,self.operand_sbox,self.third_sbox))
            jumped=self.exec1(pc)
            if self.halt is not None: break
            if not self.replay and not jumped: self.do_shuffle()
            steps+=1
        if record: return self.out, self.halt, steps, recs
        return self.out, self.halt, steps

def encrypt(rom, flagtxt):
    vm=VM(rom, flagtxt)
    out,code,steps=vm.run()
    return bytes(out)

if __name__=='__main__':
    rom=open(sys.argv[1],'rb').read()
    inp=bytes.fromhex(sys.argv[2]) if len(sys.argv)>2 else b'A'*17
    out=encrypt(rom, inp)
    print("input :", inp.hex())
    print("output:", out.hex())
