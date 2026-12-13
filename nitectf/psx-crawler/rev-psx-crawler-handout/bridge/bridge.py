#!/usr/bin/env python3
"""
  --link serial:/dev/ttyUSB0@115200   real console via USB-serial (pip install pyserial-asyncio)
  --link tcp://127.0.0.1:6699         PCSX-Redux SIO1 server
  --link listen://127.0.0.1:6700      wait for a program to connect (tests)
  --server host:port   (TLS by default; add --insecure for plain TCP)

  python3 bridge/bridge.py --link tcp://127.0.0.1:6699 --server game.example.com:7777
"""
import argparse, asyncio, os, re, secrets, ssl, sys


async def pump(r, w):
    try:
        while d := await r.read(256):
            w.write(d); await w.drain()
    except (ConnectionError, ssl.SSLError, OSError):
        pass
    finally:
        w.close()


def load_player_id(path):
    path = os.path.expanduser(path)
    if os.path.exists(path):
        v = open(path).read().strip()
        if not re.fullmatch(r"[0-9a-f]{32}", v):
            sys.exit(f"{path} is not a valid player id (32 lowercase hex characters). Delete it to get a new identity (progress is lost).")
        return v
    if os.path.dirname(path): os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    v = secrets.token_hex(16)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f: f.write(v + "\n")
    print(f"bridge: created a new player id in {path} (keep this file: it is your progress)", flush=True)
    return v


async def session(lr, lw, a, ctx):
    host, port = a.server.rsplit(":", 1)
    try:
        sr, sw = await asyncio.open_connection(host, int(port), ssl=ctx, server_hostname=host if ctx else None)
    except (OSError, ssl.SSLError) as e:
        print("bridge: cannot reach server:", e, file=sys.stderr); lw.close(); return
    sw.write(b"CRAWLER1 " + a.player_id.encode() + b"\n")
    print("bridge up", "(PLAIN TCP)" if a.insecure else "(TLS)", flush=True)
    tasks = [asyncio.create_task(pump(lr, sw)), asyncio.create_task(pump(sr, lw))]
    await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for t in tasks: t.cancel()
    lw.close(); sw.close()
    print("bridge session ended", flush=True)


async def open_link(spec):
    if spec.startswith("tcp://"):
        host, port = spec[6:].rsplit(":", 1)
        return await asyncio.open_connection(host, int(port))
    if spec.startswith("serial:"):
        import serial_asyncio
        dev, _, baud = spec[7:].partition("@")
        return await serial_asyncio.open_serial_connection(url=dev, baudrate=int(baud or 115200))
    raise SystemExit("link must be tcp://host:port, listen://host:port or serial:/dev/x@baud")


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--link", required=True); ap.add_argument("--server", required=True, help="host:port")
    ap.add_argument("--id-file", default="~/.crawler/player_id")
    ap.add_argument("--insecure", action="store_true", help="use plain TCP instead of TLS")
    a = ap.parse_args()
    ctx = None if a.insecure else ssl.create_default_context()
    a.player_id = load_player_id(a.id_file)
    if a.link.startswith("listen://"):
        lhost, lport = a.link[9:].rsplit(":", 1)
        srv = await asyncio.start_server(lambda r, w: session(r, w, a, ctx), lhost, int(lport))
        print(f"bridge listening on {lhost}:{lport}", flush=True)
        async with srv: await srv.serve_forever()
    while True:
        try:
            await session(*await open_link(a.link), a, ctx)
        except OSError as e:
            print("bridge:", e, file=sys.stderr)
        print("bridge down, retrying in 2 s", flush=True); await asyncio.sleep(2)


if __name__ == "__main__":
    asyncio.run(main())
