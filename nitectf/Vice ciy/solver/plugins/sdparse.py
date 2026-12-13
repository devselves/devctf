import struct
from volatility3.framework import interfaces, renderers
from volatility3.framework.configuration import requirements

def sid_str(b):
    if len(b)<8: return "?"
    rev=b[0]; n=b[1]
    auth=int.from_bytes(b[2:8],"big")
    subs=[]
    off=8
    for i in range(n):
        if off+4>len(b): break
        subs.append(str(struct.unpack("<I",b[off:off+4])[0])); off+=4
    return "S-%d-%d-%s"%(rev,auth,"-".join(subs)), 8+4*n

class SdParse(interfaces.plugins.PluginInterface):
    _required_framework_version=(2,0,0)
    @classmethod
    def get_requirements(cls):
        return [requirements.ModuleRequirement(name="kernel",description="k",architectures=["Intel32","Intel64"])]
    def _generator(self):
        kernel=self.context.modules[self.config["kernel"]]
        layer=self.context.layers[kernel.layer_name]
        for name,va in [("BiosTool_SD",0xffffdf0ba64fe660),("ctrl_SD",0xfffff80195a2ed00)]:
            try:
                raw=layer.read(va,0x100)
            except Exception as e:
                yield (0,(name,hex(va),"READ FAIL",str(e),"")); continue
            rev,sbz,ctrl,o_owner,o_group,o_sacl,o_dacl=struct.unpack("<BBHIIII",raw[:20])
            yield (0,(name,hex(va),"rev=%d ctrl=0x%04x"%(rev,ctrl),
                      "owner@%d group@%d sacl@%d dacl@%d"%(o_owner,o_group,o_sacl,o_dacl),
                      raw[:16].hex()))
            # parse DACL
            if o_dacl and o_dacl<0x100:
                acl=raw[o_dacl:]
                arev,asbz,asize,acount,asbz2=struct.unpack("<BBHHH",acl[:8])
                yield (0,(name,"DACL","rev=%d size=%d count=%d"%(arev,asize,acount),"",""))
                p=8
                for i in range(min(acount,12)):
                    if p+4>len(acl): break
                    atype,aflags,asz=struct.unpack("<BBH",acl[p:p+4])
                    mask=struct.unpack("<I",acl[p+4:p+8])[0]
                    sidb=acl[p+8:p+asz]
                    s,_=sid_str(sidb) if len(sidb)>=8 else ("?",0)
                    yield (0,(name,"  ACE%d"%i,"type=%d mask=0x%08x"%(atype,mask),s,""))
                    p+=asz
    def run(self):
        return renderers.TreeGrid([("c0",str),("c1",str),("c2",str),("c3",str),("c4",str)],self._generator())
