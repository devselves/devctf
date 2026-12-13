import socket, ssl, sys, time

HOST, PORT = "vicecity.challsa.nitectf.com", 1337
answers = [l.rstrip("\n") for l in open(sys.argv[1])] if len(sys.argv) > 1 else []

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
raw = socket.create_connection((HOST, PORT), timeout=20)
s = ctx.wrap_socket(raw, server_hostname=HOST)

buf = b""
def recv_until_prompt(timeout=8):
    global buf
    s.settimeout(timeout)
    data = b""
    try:
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
            if data.rstrip().endswith(b">") or b"> " in data[-4:]:
                break
    except socket.timeout:
        pass
    return data.decode(errors="replace")

out = recv_until_prompt()
print(out, end="")
for i, a in enumerate(answers):
    print(f"\n[>>> sending answer {i+1}]: {a}")
    s.sendall(a.encode() + b"\n")
    time.sleep(0.4)
    out = recv_until_prompt()
    print(out, end="")
print("\n[--- end of exchange ---]")
try:
    s.close()
except Exception:
    pass
