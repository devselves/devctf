#!/usr/bin/env python3
"""Connect over TLS, read until the service goes quiet, optionally send lines, save raw + ANSI-stripped transcript."""
import re, socket, ssl, sys, time

HOST, PORT = 'thegardensofbabylonii.challsa.nitectf.com', 1337
ANSI = re.compile(rb'\x1b\[[0-9;?]*[A-Za-z]')

def conn():
    ctx = ssl.create_default_context()
    s = ctx.wrap_socket(socket.create_connection((HOST, PORT), timeout=15), server_hostname=HOST)
    return s

def recv_quiet(s, idle=2.5, cap=10.0):
    buf = b''; t0 = time.time(); s.settimeout(idle)
    while time.time() - t0 < cap:
        try:
            d = s.recv(65536)
        except (socket.timeout, TimeoutError):
            break
        if not d: break
        buf += d
    return buf

def main():
    sends = sys.argv[1:]
    s = conn(); raw = recv_quiet(s)
    for line in sends:
        raw += b'\n>>> ' + line.encode() + b'\n'
        s.sendall(line.encode() + b'\n'); raw += recv_quiet(s)
    open('raw.bin', 'wb').write(raw)
    txt = ANSI.sub(b'', raw).decode('utf-8', 'replace')
    open('plain.txt', 'w').write(txt)
    print(f'[raw {len(raw)} B, plain {len(txt)} chars]')

if __name__ == '__main__':
    main()
