import socket, ssl, time, re, json, sys
HOST="antfarm-8fb455f76e02fe12.challsa.nitectf.com"; PORT=1337
s=socket.create_connection((HOST,PORT),timeout=12)
ctx=ssl._create_unverified_context()
ss=ctx.wrap_socket(s,server_hostname=HOST); ss.settimeout(12)
buf=b""
def readline():
    global buf
    while b"\n" not in buf:
        d=ss.recv(4096)
        if not d: raise EOFError
        buf+=d
    line,buf=buf.split(b"\n",1)
    return line.decode(errors='replace')
def send(x): ss.sendall((x+"\n").encode())
def read_menu():
    # read until we see line "5) hang up"
    while True:
        l=readline()
        if l.startswith("5)"): return
data={}
read_menu()
# tap A (e-check only)
send("1")
la=[readline() for _ in range(3)]  # splice line, P, Q
data['tapA']=la
read_menu()
# tap B (working tap)
send("1")
lb=[readline() for _ in range(3)]
data['tapB']=lb
read_menu()
# 3 intercepts
leaks=[]
for i in range(3):
    send("2")
    l1=readline()  # "a transmission slips..."
    l2=readline()  # "out 0x...."
    leaks.append(l2)
    read_menu()
data['leaks']=leaks
# call bob
send("3")
b1=readline()  # bob picks up
bG=readline(); bB=readline(); bct=readline()
data['bob']=[b1,bG,bB,bct]
read_menu()
# sign #1 with message "A"
send("4")
v1=readline()  # no answer...voicemail
send("A")
r1=[]
# could be "tape is full" OR sign output (3 lines: bob's..., msg, r, s)
l=readline(); r1.append(l)
if "signs your message" in l:
    r1.append(readline()); r1.append(readline()); r1.append(readline())  # msg,r,s
data['sign1']=[v1]+r1
read_menu()
# sign #2 with message "B"
send("4")
v2=readline()
send("B")
r2=[]
l=readline(); r2.append(l)
if "signs your message" in l:
    r2.append(readline()); r2.append(readline()); r2.append(readline())
data['sign2']=[v2]+r2
read_menu()
send("5")
try:
    print(readline())
except: pass
ss.close()
json.dump(data, open("session.json","w"), indent=1)
print(json.dumps(data, indent=1))
