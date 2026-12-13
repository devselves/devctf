#!/usr/bin/env python3
"""Collect PRACTICE firmware for a seed range over one TLS connection -> fw/<seed>.hex"""
import os, re, socket, ssl, sys, time

HOST, PORT = 'thegardensofbabylonii.challsa.nitectf.com', 1337
ANSI = re.compile(rb'\x1b\[[0-9;?]*[A-Za-z]')

class Conn:
    def __init__(self):
        ctx = ssl.create_default_context()
        self.s = ctx.wrap_socket(socket.create_connection((HOST, PORT), timeout=20), server_hostname=HOST)
        self.buf = b''
    def until(self, token, timeout=20):
        t0 = time.time()
        while token not in self.buf:
            if time.time() - t0 > timeout: raise TimeoutError(repr(self.buf[-200:]))
            d = self.s.recv(65536)
            if not d: raise EOFError(repr(self.buf[-200:]))
            self.buf += d
        i = self.buf.index(token) + len(token)
        out, self.buf = self.buf[:i], self.buf[i:]
        return ANSI.sub(b'', out)
    def line(self, timeout=20):
        return self.until(b'\n', timeout).decode('utf-8', 'replace').rstrip('\r\n')
    def send(self, s):
        self.s.sendall(s.encode() + b'\n')

def main():
    lo, hi = int(sys.argv[1]), int(sys.argv[2])
    os.makedirs('fw', exist_ok=True)
    c = Conn(); c.until(b'Type HELP.')
    for seed in range(lo, hi):
        c.send(f'PRACTICE {seed}')
        while True:
            ln = c.line()
            if ln.startswith('FW '):
                open(f'fw/{seed}.hex', 'w').write(ln[3:].strip() + '\n'); break
            if ln.strip(): print('extra:', ln[:200])
    print('done', hi - lo)

if __name__ == '__main__':
    main()
