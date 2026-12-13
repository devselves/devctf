import struct, zlib, sys
raw = open("/private/tmp/claude-502/s/438900243291/scratchpad/nav_cur.bin", "rb").read()
sizes = {153600:(320,240), 126464:(256,247), 122880:(256,240), 110720:(320,173)}
n = len(raw)
if n in sizes: w,h = sizes[n]
else:
    # assume width 320, derive height
    w = 320; h = n // (2*w)
out = bytearray(w*h*3)
for i in range(w*h):
    px = raw[2*i] | (raw[2*i+1] << 8)
    out[3*i]   = (px & 0x1f) << 3
    out[3*i+1] = ((px >> 5) & 0x1f) << 3
    out[3*i+2] = ((px >> 10) & 0x1f) << 3
def chunk(t,d):
    c=t+d; return struct.pack(">I",len(d))+c+struct.pack(">I",zlib.crc32(c)&0xffffffff)
rawp=bytearray()
for y in range(h):
    rawp.append(0); rawp += out[y*w*3:(y+1)*w*3]
png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(bytes(rawp),9))+chunk(b"IEND",b"")
open("/private/tmp/claude-502/s/438900243291/scratchpad/nav_cur.png","wb").write(png)
print("wrote nav_cur.png %dx%d (%d bytes raw)" % (w,h,n))
