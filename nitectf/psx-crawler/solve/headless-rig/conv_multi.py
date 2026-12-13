import struct, zlib, glob, os
S="/private/tmp/claude-502/s/438900243291/scratchpad/"
sizes={153600:(320,240),126464:(256,247),122880:(256,240)}
def conv(binpath):
    raw=open(binpath,"rb").read(); n=len(raw)
    if n in sizes: w,h=sizes[n]
    else: w=320; h=n//(2*w)
    out=bytearray(w*h*3)
    for i in range(w*h):
        px=raw[2*i]|(raw[2*i+1]<<8)
        out[3*i]=(px&0x1f)<<3; out[3*i+1]=((px>>5)&0x1f)<<3; out[3*i+2]=((px>>10)&0x1f)<<3
    def chunk(t,d):
        c=t+d; return struct.pack(">I",len(d))+c+struct.pack(">I",zlib.crc32(c)&0xffffffff)
    rp=bytearray()
    for y in range(h): rp.append(0); rp+=out[y*w*3:(y+1)*w*3]
    png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(bytes(rp),9))+chunk(b"IEND",b"")
    outp=binpath[:-4]+".png"; open(outp,"wb").write(png)
    print("conv",os.path.basename(outp),"%dx%d"%(w,h))
for b in sorted(glob.glob(S+"nav_s*.bin"))+[S+"nav_cur.bin"]:
    if os.path.exists(b): conv(b)
