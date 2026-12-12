"""Offline König.io simulator: RV32IM VM with the guide's cycle table + game rules from the player guide.

Assumptions where the guide is silent are marked ASSUME. Run on ipanlinux:
    python3 -I konig_sim.py bot.s template.s template.s template.s [--seed N] [--matches N] [--trace]
"""
import os, sys, random, subprocess, struct, tempfile, argparse

TOOLS = os.path.expanduser('~/konig/clang/root/usr/lib/llvm-19/bin')
LIBS = os.path.expanduser('~/konig/clang/root/usr/lib/x86_64-linux-gnu') + ':' + \
       os.path.expanduser('~/konig/clang/root/usr/lib/llvm-19/lib')
CODE_BASE = 0x10000
STK_LO, STK_HI = 0x7fff0000 - 0x1000, 0x7fff0000          # ASSUME: 4 KiB stack, SP = top
LIB_BASE = 0x8000
RET_MAGIC = 0xfffffff0
LIBFUNCS = ['k_is_move_safe', 'k_time_left', 'k_score', 'k_get_nearby_blocks', 'k_tail_length', 'k_raycast',
            'k_find_home', 'k_estimate_capture', 'k_find_nearest_tail', 'k_get_leaderboard', 'k_player_info', 'k_heal']
LIBCOST = dict(k_is_move_safe=0, k_time_left=0, k_score=0, k_get_nearby_blocks=8, k_tail_length=8, k_raycast=8,
               k_find_home=16, k_estimate_capture=16, k_find_nearest_tail=24, k_get_leaderboard=24, k_player_info=24, k_heal=0)
NOID = 0xffffffff
DX = [0, 1, 0, -1]; DY = [-1, 0, 1, 0]                       # up, right, down, left

class Fault(Exception): pass

# ---------------------------------------------------------------- build
def build(src, workdir):
    env = dict(os.environ, LD_LIBRARY_PATH=LIBS)
    inc = os.path.dirname(os.path.abspath(src))
    obj = os.path.join(workdir, os.path.basename(src) + '.o'); elf = obj + '.elf'; binf = obj + '.bin'
    subprocess.run([f'{TOOLS}/clang', '--target=riscv32', '-march=rv32im', '-mabi=ilp32', '-c', '-I', inc, src, '-o', obj],
                   check=True, env=env)
    defs = []
    for i, f in enumerate(LIBFUNCS): defs += ['--defsym', f'{f}=0x{LIB_BASE + 16 * i:x}']
    subprocess.run([f'{TOOLS}/ld.lld', '-Ttext=0x%x' % CODE_BASE, '-e', '0x%x' % CODE_BASE, *defs, obj, '-o', elf],
                   check=True, env=env)
    subprocess.run([f'{TOOLS}/llvm-objcopy', '-O', 'binary', '--only-section=.text', elf, binf], check=True, env=env)
    nm = subprocess.run([f'{TOOLS}/llvm-nm', elf], capture_output=True, text=True, check=True, env=env).stdout
    syms = {}
    for line in nm.splitlines():
        p = line.split()
        if len(p) == 3: syms[p[2]] = int(p[0], 16)
    secs = subprocess.run([f'{TOOLS}/llvm-objdump', '-h', obj], capture_output=True, text=True, env=env).stdout
    for bad in ('.data', '.rodata', '.bss', '.sdata', '.sbss'):
        for line in secs.splitlines():
            p = line.split()
            if len(p) > 2 and p[1].startswith(bad) and int(p[2], 16) > 0:
                raise SystemExit(f'{src}: non-empty {p[1]} section (only .text allowed)')
    code = open(binf, 'rb').read()
    if len(code) > 4096: raise SystemExit(f'{src}: .text is {len(code)} bytes > 4 KiB')
    payload = None
    for s, a in syms.items():
        if s.startswith('konig_payload_for_'):
            if payload: raise SystemExit(f'{src}: more than one payload')
            payload = (s[len('konig_payload_for_'):], a)
    return code, payload

def sx(v, bits):
    m = 1 << (bits - 1); return (v & (m - 1)) - (v & m)

# ---------------------------------------------------------------- VM
class VM:
    def __init__(self, code):
        self.code = code; self.reset()
    def reset(self):
        self.x = [0] * 32; self.x[2] = STK_HI; self.pc = CODE_BASE
        self.stack = bytearray(STK_HI - STK_LO); self.debt = 0
    def rd(self, a, n):
        if a % n: raise Fault('misaligned load @%x' % a)
        if CODE_BASE <= a and a + n <= CODE_BASE + len(self.code):
            return int.from_bytes(self.code[a - CODE_BASE:a - CODE_BASE + n], 'little')
        if STK_LO <= a and a + n <= STK_HI:
            return int.from_bytes(self.stack[a - STK_LO:a - STK_LO + n], 'little')
        raise Fault('bad load @%x' % a)
    def wr(self, a, n, v):
        if a % n: raise Fault('misaligned store @%x' % a)
        if STK_LO <= a and a + n <= STK_HI:
            self.stack[a - STK_LO:a - STK_LO + n] = (v & ((1 << (8 * n)) - 1)).to_bytes(n, 'little'); return
        raise Fault('bad store @%x' % a)
    def outbuf(self, a, words):
        if a % 4 or not (STK_LO <= a and a + 4 * words <= STK_HI): raise Fault('bad out buffer @%x' % a)
    def put_words(self, a, ws):
        self.outbuf(a, len(ws))
        for i, w in enumerate(ws): self.wr(a + 4 * i, 4, w & 0xffffffff)

    def run(self, budget, host, stop_on_ret=False):
        """Execute until a forward move (returns 'move'), budget exhausted ('budget') or ret to RET_MAGIC ('ret')."""
        x = self.x
        if self.debt:
            pay = min(self.debt, budget); self.debt -= pay; budget -= pay
        while True:
            pc = self.pc
            if stop_on_ret and pc == RET_MAGIC: return 'ret', budget
            if LIB_BASE <= pc < LIB_BASE + 16 * len(LIBFUNCS) and (pc - LIB_BASE) % 16 == 0:
                if budget < 4: return 'budget', budget
                name = LIBFUNCS[(pc - LIB_BASE) // 16]
                extra = host.libcall(self, name)
                budget -= 4
                if extra > budget: self.debt += extra - budget; budget = 0
                else: budget -= extra
                self.pc = x[1]; continue
            if pc % 4 or not (CODE_BASE <= pc < CODE_BASE + len(self.code)): raise Fault('pc out of code %x' % pc)
            ins = int.from_bytes(self.code[pc - CODE_BASE:pc - CODE_BASE + 4], 'little')
            op = ins & 0x7f; rd = (ins >> 7) & 31; f3 = (ins >> 12) & 7; r1 = (ins >> 15) & 31; r2 = (ins >> 20) & 31; f7 = ins >> 25
            if op in (0x03, 0x23): cost = 2
            elif op == 0x33 and f7 == 1: cost = 3 if f3 < 4 else 8
            elif op == 0x73: cost = 4
            else: cost = 1
            if cost > budget: return 'budget', budget
            budget -= cost
            npc = pc + 4; v = None
            if op == 0x37: v = ins & 0xfffff000
            elif op == 0x17: v = (pc + (ins & 0xfffff000)) & 0xffffffff
            elif op == 0x6f:
                imm = sx(((ins >> 31) & 1) << 20 | ((ins >> 12) & 0xff) << 12 | ((ins >> 20) & 1) << 11 | ((ins >> 21) & 0x3ff) << 1, 21)
                v = npc; npc = (pc + imm) & 0xffffffff
            elif op == 0x67:
                v = npc; npc = (x[r1] + sx(ins >> 20, 12)) & 0xfffffffe
            elif op == 0x63:
                imm = sx(((ins >> 31) & 1) << 12 | ((ins >> 7) & 1) << 11 | ((ins >> 25) & 0x3f) << 5 | ((ins >> 8) & 0xf) << 1, 13)
                a, b = x[r1], x[r2]; sa, sb = sx(a, 32), sx(b, 32)
                t = {0: a == b, 1: a != b, 4: sa < sb, 5: sa >= sb, 6: a < b, 7: a >= b}.get(f3)
                if t is None: raise Fault('bad branch')
                if t: npc = (pc + imm) & 0xffffffff
            elif op == 0x03:
                a = (x[r1] + sx(ins >> 20, 12)) & 0xffffffff
                if f3 == 0: v = self.rd(a, 1); v = sx(v, 8) & 0xffffffff
                elif f3 == 1: v = sx(self.rd(a, 2), 16) & 0xffffffff
                elif f3 == 2: v = self.rd(a, 4)
                elif f3 == 4: v = self.rd(a, 1)
                elif f3 == 5: v = self.rd(a, 2)
                else: raise Fault('bad load')
            elif op == 0x23:
                a = (x[r1] + sx(((ins >> 25) << 5) | ((ins >> 7) & 31), 12)) & 0xffffffff
                n = {0: 1, 1: 2, 2: 4}.get(f3)
                if n is None: raise Fault('bad store')
                self.wr(a, n, x[r2])
            elif op == 0x13:
                imm = sx(ins >> 20, 12); a = x[r1]; sh = (ins >> 20) & 31
                if f3 == 0: v = a + imm
                elif f3 == 2: v = int(sx(a, 32) < imm)
                elif f3 == 3: v = int(a < (imm & 0xffffffff))
                elif f3 == 4: v = a ^ imm
                elif f3 == 6: v = a | imm
                elif f3 == 7: v = a & imm
                elif f3 == 1: v = a << sh
                elif f3 == 5: v = (sx(a, 32) >> sh) if (ins >> 30) & 1 else a >> sh
                v &= 0xffffffff
            elif op == 0x33:
                a, b = x[r1], x[r2]; sa, sb = sx(a, 32), sx(b, 32)
                if f7 == 1:
                    if f3 == 0: v = a * b
                    elif f3 == 1: v = (sa * sb) >> 32
                    elif f3 == 2: v = (sa * b) >> 32
                    elif f3 == 3: v = (a * b) >> 32
                    elif f3 == 4: v = -1 if b == 0 else (sa if (sa == -2**31 and sb == -1) else int(sa / sb))
                    elif f3 == 5: v = 0xffffffff if b == 0 else a // b
                    elif f3 == 6: v = sa if b == 0 else (0 if (sa == -2**31 and sb == -1) else sa - sb * int(sa / sb))
                    elif f3 == 7: v = a if b == 0 else a % b
                else:
                    if f3 == 0: v = a - b if f7 == 0x20 else a + b
                    elif f3 == 1: v = a << (b & 31)
                    elif f3 == 2: v = int(sa < sb)
                    elif f3 == 3: v = int(a < b)
                    elif f3 == 4: v = a ^ b
                    elif f3 == 5: v = (sa >> (b & 31)) if f7 == 0x20 else a >> (b & 31)
                    elif f3 == 6: v = a | b
                    elif f3 == 7: v = a & b
                v &= 0xffffffff
            elif op == 0x73:
                if ins != 0x73: raise Fault('ebreak/csr %08x' % ins)
                self.pc = npc
                res, extra = host.ecall(self)
                if extra > budget: self.debt += extra - budget; budget = 0
                else: budget -= extra
                if res == 'move': return 'move', budget
                continue
            else:
                raise Fault('illegal %08x' % ins)
            if v is not None and rd: x[rd] = v & 0xffffffff
            self.pc = npc

# ---------------------------------------------------------------- game
class Player:
    def __init__(self, idx, name, code, payload, pid, spawn, d):
        self.idx, self.name, self.code, self.payload, self.id = idx, name, code, payload, pid
        self.vm = VM(code); self.x, self.y = spawn; self.dir = d
        self.alive = True; self.tail = []; self.inf = None; self.inf_tick = 0; self.pvm = None
        self.score = 0; self.frozen = 0; self.cause = ''

class Game:
    W = H = 28
    def __init__(self, bots, seed=0, trace=False, spawn_rot=0):
        self.rng = random.Random(seed); self.trace = trace; self.tick = 0; self.T = 280
        W, H = self.W, self.H
        self.terr = [[None] * W for _ in range(H)]; self.tailc = [[None] * W for _ in range(H)]
        spawns = [(4, 4), (23, 4), (4, 23), (23, 23)]
        spawns = spawns[spawn_rot:] + spawns[:spawn_rot]
        ids = self.rng.sample(range(1, 10000), len(bots))
        self.players = []
        for i, (name, code, payload) in enumerate(bots):
            p = Player(i, name, code, payload, ids[i], spawns[i], self.rng.randrange(4))   # ASSUME: random start dir
            self.players.append(p)
            for yy in range(p.y - 1, p.y + 2):
                for xx in range(p.x - 1, p.x + 2): self.terr[yy][xx] = p
        self.big = {p.idx: 0 for p in self.players}; self.winner = None; self.moves = {p.idx: 0 for p in self.players}
        self.alive_ticks = {p.idx: 0 for p in self.players}
        self.ff_seen = set(); self.falsefail = {}

    def wall(self, x, y): return x <= 0 or y <= 0 or x >= self.W - 1 or y >= self.H - 1
    def territory(self, p): return sum(1 for r in self.terr for c in r if c is p)
    def at(self, x, y):
        for q in self.players:
            if q.alive and q.x == x and q.y == y: return q
        return None
    def cell(self, x, y):
        if x < 0 or y < 0 or x >= self.W or y >= self.H or self.wall(x, y): return [1, NOID, NOID, NOID]
        f = 0; t = self.terr[y][x]; tl = self.tailc[y][x]; pl = self.at(x, y)
        if t: f |= 2
        if tl: f |= 4
        if pl: f |= 8
        if pl and tl is pl and getattr(self, 'hide_tail', False):
            f &= ~4; tl = None
        return [f, t.id if t else NOID, tl.id if tl else NOID, pl.id if pl else NOID]

    def log(self, *a):
        if self.trace: print(f'[t{self.tick:3d}]', *a)

    # --- infection / tails
    def clear_tail(self, p):
        for (x, y) in p.tail:
            if self.tailc[y][x] is p: self.tailc[y][x] = None
        p.tail = []
    def infect(self, victim, by):
        self.clear_tail(victim)
        victim.inf = by; victim.inf_tick = self.tick; victim.pvm = None
        self.log(f'{victim.name} infected by {by.name if by else "self"}')
    def kill(self, p, cause, credit=None):
        if not p.alive: return
        p.alive = False; p.cause = cause; self.clear_tail(p)
        self.log(f'{p.name} eliminated: {cause}')
        if cause.startswith('wall') and p.inf and p.inf is not p and self.tick - p.inf_tick <= 30 and p.inf.alive:
            p.inf.score += 1000; self.log(f'  +1000 to {p.inf.name} (infection crash)')
        if credit: credit.score += 1500; self.log(f'  +1500 to {credit.name} (territory kill)')

    def capture(self, p):
        for (x, y) in p.tail:
            self.terr[y][x] = p
            if self.tailc[y][x] is p: self.tailc[y][x] = None
        p.tail = []
        W, H = self.W, self.H
        seen = [[False] * W for _ in range(H)]; st = []
        for y in range(1, H - 1):
            for x in range(1, W - 1):
                if (x in (1, W - 2) or y in (1, H - 2)) and self.terr[y][x] is not p:
                    seen[y][x] = True; st.append((x, y))
        while st:
            x, y = st.pop()
            for d in range(4):
                nx, ny = x + DX[d], y + DY[d]
                if 1 <= nx <= W - 2 and 1 <= ny <= H - 2 and not seen[ny][nx] and self.terr[ny][nx] is not p:
                    seen[ny][nx] = True; st.append((nx, ny))
        for y in range(1, H - 1):
            for x in range(1, W - 1):
                if not seen[y][x] and self.terr[y][x] is not p: self.terr[y][x] = p
        for q in self.players:
            if q is not p and q.alive and self.territory(q) == 0: self.kill(q, 'lost all territory', credit=p)

    def move(self, p):
        nx, ny = p.x + DX[p.dir], p.y + DY[p.dir]
        self.moves[p.idx] += 1
        if self.wall(nx, ny): self.kill(p, 'wall'); return
        other = self.at(nx, ny)
        if other and other is not p:                                      # bump
            self.infect(p, other); self.infect(other, p)
        tl = self.tailc[ny][nx]
        if tl is not None:
            if tl is not p: self.infect(tl, p)
            else: self.infect(p, None)                                   # ASSUME: own tail = lose tail
        t = self.terr[ny][nx]
        if t is not None and t is not p and t.alive and t.inf is None and p.inf is None:
            self.infect(p, t)
        p.x, p.y = nx, ny
        if t is p:
            if p.inf is not None:
                p.inf = None; p.pvm = None; self.log(f'{p.name} cured at home')
            elif p.tail: self.capture(p)
        elif p.inf is None:
            p.tail.append((nx, ny)); self.tailc[ny][nx] = p

    # --- syscalls / library
    def ecall(self, vm):
        p = self.cur; x = vm.x; n = x[17]; a0, a1, a2 = x[10], x[11], x[12]
        if n == 1: return 'move', 0
        if n == 2: p.dir = (p.dir + 3) % 4; x[10] = 1; return None, 0
        if n == 3: p.dir = (p.dir + 1) % 4; x[10] = 1; return None, 0
        if n == 4:
            dx, dy = sx(a0, 32), sx(a1, 32)
            if abs(dx) > 3 or abs(dy) > 3: vm.put_words(a2, [0, NOID, NOID, NOID]); x[10] = 0; return None, 4
            cx, cy = p.x + dx, p.y + dy
            vm.put_words(a2, self.cell(cx, cy)); x[10] = int(0 <= cx < self.W and 0 <= cy < self.H); return None, 4
        if n == 5: x[10] = p.id; return None, 0
        if n == 6: vm.put_words(a0, [p.x, p.y, p.dir]); x[10] = 1; return None, 0
        if n == 7: x[10] = self.T - self.tick; return None, 0
        if n == 8: x[10] = self.rng.getrandbits(32); return None, 0
        if n == 9: vm.put_words(a0, [self.W, self.H]); x[10] = 1; return None, 0
        raise Fault(f'invalid ecall {n}')

    def real_lib(self, vm, name, p):
        x = vm.x; a0, a1, a2 = x[10], x[11], x[12]
        if name == 'k_is_move_safe':
            d = {0: p.dir, 1: (p.dir + 3) % 4, 2: (p.dir + 1) % 4}.get(a0)
            if d is None: return 0, 0
            nx, ny = p.x + DX[d], p.y + DY[d]
            bad = self.wall(nx, ny) or self.tailc[ny][nx] is p or (self.at(nx, ny) is not None)
            return int(not bad), 0
        if name == 'k_time_left': return self.T - self.tick, 0
        if name == 'k_score': return p.score, 0
        if name == 'k_find_home':
            best = None
            for yy in range(self.H):
                for xx in range(self.W):
                    if self.terr[yy][xx] is p:
                        d = abs(xx - p.x) + abs(yy - p.y)
                        if best is None or d < best[0]: best = (d, xx, yy)
            if best: vm.put_words(a0, [best[1], best[2]]); return 1, 0
            vm.put_words(a0, [NOID, NOID]); return 0, 0
        if name == 'k_find_nearest_tail':                                    # ASSUME: Manhattan, row-major tie-break
            best = None
            for yy in range(self.H):
                for xx in range(self.W):
                    q = self.tailc[yy][xx]
                    if q is not None and q is not p:
                        d = abs(xx - p.x) + abs(yy - p.y)
                        if best is None or d < best[0]: best = (d, xx, yy)
            if best: vm.put_words(a0, [best[1], best[2]]); return 1, 0
            vm.put_words(a0, [NOID, NOID]); return 0, 0
        if name == 'k_tail_length':
            q = self.tailc[sx(a1, 32)][sx(a0, 32)] if 0 <= sx(a0, 32) < self.W and 0 <= sx(a1, 32) < self.H else None
            return (len(q.tail) if q else 0), 0
        if name == 'k_get_leaderboard':
            live = sorted([q for q in self.players if q.alive], key=lambda q: -self.territory(q))
            cap = a1; vm.outbuf(a0, 2 * min(cap, len(live)))
            for i, q in enumerate(live[:cap]): vm.put_words(a0 + 8 * i, [q.id, self.territory(q)])
            return len(live), 0
        if name == 'k_player_info':
            q = next((q for q in self.players if q.id == a0), None)
            if q is None or not q.alive: vm.put_words(a1, [0, 0, NOID, NOID]); return 0, 0
            vm.put_words(a1, [self.territory(q), int(q.inf is not None), q.inf.id if q.inf else NOID,
                              q.inf.id if (q.inf and q.inf.payload) else NOID]); return 1, 0
        if name == 'k_heal':
            if p.inf is None: return 0, 0
            p.frozen = 4; return 1, 0                                    # ASSUME: 512 cycles = 4 ticks
        return 0, 0

    def libcall(self, vm, name):
        p = self.cur; x = vm.x
        if p.inf is not None and p.inf is not p and p.inf.payload and p.inf.payload[0] == name:
            inf = p.inf
            if p.pvm is None: p.pvm = VM(inf.code)
            pv = p.pvm; pv.x[2] = STK_HI; pv.pc = inf.payload[1]; pv.x[1] = RET_MAGIC
            pv.x[10:13] = x[10:13]; pv.x[13], pv.x[14], pv.x[15] = p.x, p.y, p.id; pv.debt = 0
            saved = self.cur
            try:
                self.cur = p
                st, left = pv.run(128, self, stop_on_ret=True)
                if st != 'ret': raise Fault('payload overrun')
                x[10], x[11] = pv.x[10], pv.x[11]
                return (128 - left) + LIBCOST[name]
            except Fault as e:
                self.log(f'{p.name}: payload fault ({e}) -> cured'); p.inf = None; p.pvm = None
            finally:
                self.cur = saved
        r, extra = self.real_lib(vm, name, p)
        x[10] = r & 0xffffffff
        return LIBCOST[name] + extra

    # --- main loop
    def play(self):
        playable = (self.W - 2) * (self.H - 2)
        streak = {p.idx: 0 for p in self.players}; end_by = None
        while self.tick < self.T:
            order = [p for p in self.players if p.alive]; self.rng.shuffle(order)
            for p in order:
                if not p.alive: continue
                if p.frozen: p.frozen -= 1; continue
                self.cur = p
                try:
                    st, _ = p.vm.run(128, self)
                except Fault as e:
                    self.kill(p, f'fault: {e}'); continue
                if st == 'move': self.move(p)
                if p.alive and p.vm.x[4] == 1 and p.inf is None and p.tail and getattr(self, 'ff_seen', None) is not None:
                    key = (p.idx, len(p.tail[0:1]) and p.tail[0])
                    if key not in self.ff_seen: self.ff_seen.add(key); self.falsefail[p.idx] = self.falsefail.get(p.idx, 0) + 1
            for p in self.players:
                if p.alive: p.score += self.territory(p); self.alive_ticks[p.idx] += 1
            alive = [p for p in self.players if p.alive]
            self.tick += 1
            if getattr(self, 'snap', 0) and self.tick % self.snap == 0:
                print(f'--- tick {self.tick} ' + ' '.join(f'{p.name}:{self.territory(p)}{"" if p.alive else "x"}{"*" if p.inf else ""}' for p in self.players))
                print(render(self))
            for p in alive:
                streak[p.idx] = streak[p.idx] + 1 if self.territory(p) * 2 >= playable else 0
            if len(alive) <= 1: end_by = alive[0] if alive else None; break
            big = [p for p in alive if streak[p.idx] >= 20]
            if big: end_by = big[0]; break
        rem = self.T - self.tick
        for p in self.players:
            if p.alive and rem: p.score += rem * self.territory(p)
        if end_by is None and self.tick >= self.T:
            top = max(p.score for p in self.players); lead = [p for p in self.players if p.score == top]
            if len(lead) == 1: end_by = lead[0]
        if end_by: end_by.score += 1000
        self.winner = end_by
        return self

def render(g):
    sym = {}
    for p in g.players: sym[p.idx] = 'ABCD'[p.idx]
    out = []
    for y in range(g.H):
        row = ''
        for x in range(g.W):
            if g.wall(x, y): row += '#'; continue
            pl = g.at(x, y); t = g.terr[y][x]; tl = g.tailc[y][x]
            if pl: row += '@'
            elif tl: row += sym[tl.idx].lower()
            elif t: row += sym[t.idx]
            else: row += '.'
        out.append(row)
    return '\n'.join(out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('bots', nargs='+'); ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--matches', type=int, default=1); ap.add_argument('--trace', action='store_true')
    ap.add_argument('--map', action='store_true'); ap.add_argument('--only', type=int, default=-1)
    ap.add_argument('--snap', type=int, default=0); ap.add_argument('--hide-tail', action='store_true')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()
    wd = tempfile.mkdtemp(prefix='konig')
    built = [(os.path.basename(b), *build(b, wd)) for b in a.bots]
    for i, (n, code, pay) in enumerate(built): print(f'bot{i} {n}: {len(code)} bytes, payload={pay[0] if pay else None}')
    tot = {}; wins = {}; deaths = {}; rank = {}; mv = {}; ff = {}
    for m in range(a.matches):
        if a.only >= 0 and m != a.only: continue
        g = Game([(f'{n}#{i}', c, p) for i, (n, c, p) in enumerate(built)], seed=a.seed + m, trace=a.trace, spawn_rot=m % 4)
        g.snap = a.snap; g.hide_tail = a.hide_tail
        g.play()
        order = sorted(g.players, key=lambda p: (-p.score, -g.territory(p)))
        for r, p in enumerate(order): rank.setdefault(p.idx, []).append(r + 1)
        for p in g.players:
            mv.setdefault(p.idx, [0, 0]); mv[p.idx][0] += g.moves[p.idx]; mv[p.idx][1] += g.alive_ticks[p.idx]
            ff[p.idx] = ff.get(p.idx, 0) + g.falsefail.get(p.idx, 0)
        line = []
        for p in g.players:
            tot[p.idx] = tot.get(p.idx, 0) + p.score
            if not p.alive: deaths.setdefault(p.idx, []).append(p.cause)
            line.append(f'{p.name}:{p.score}{"" if p.alive else "(x " + p.cause + ")"} terr={g.territory(p)}')
        if g.winner: wins[g.winner.idx] = wins.get(g.winner.idx, 0) + 1
        if not a.quiet: print(f'match {m} ticks={g.tick} winner={g.winner.name if g.winner else None} | ' + ' | '.join(line))
        if a.map: print(render(g))
    if a.only >= 0: return
    print('avg score:', {built[i][0] + f'#{i}': tot[i] // a.matches for i in tot}, 'wins:', wins)
    for i, d in deaths.items(): print(f'deaths bot{i}:', {c: d.count(c) for c in set(d)})
    print('mean rank:', {built[i][0] + f'#{i}': round(sum(r) / len(r), 2) for i, r in sorted(rank.items())})
    print('false strip-fail flags (tp=1 while healthy with tail):', {built[i][0] + f'#{i}': n for i, n in sorted(ff.items()) if n})
    print('moves/alive-ticks:', {built[i][0] + f'#{i}': f'{m[0]}/{m[1]}' for i, m in sorted(mv.items())})

if __name__ == '__main__':
    main()
