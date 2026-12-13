#!/usr/bin/env python3
"""RUN client: solve each instance as it arrives; log the transcript to run_transcript.txt."""
import re, sys, time
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from collect import Conn
import n26

c = Conn(); c.until(b'Type HELP.')
log = open('run_transcript.txt', 'w')
c.send('RUN'); log.write('>>> RUN\n')
t_end = time.time() + 240
while time.time() < t_end:
    try:
        ln = c.line(timeout=30)
    except (EOFError, TimeoutError) as e:
        log.write(f'[conn end: {e!r}]\n'); break
    log.write(ln + '\n'); log.flush()
    if ln.startswith('FW '):
        t = time.time(); key = n26.solve_hex(ln[3:].strip())
        k = key.decode() if key else 'A' * 32
        print(f'instance solved in {time.time() - t:.2f}s -> {k}')
        c.send(k); log.write(f'>>> {k}\n')
    else:
        print(ln[:200])
    if 'nite{' in ln: break
log.close()
