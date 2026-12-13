import struct
from volatility3.framework import interfaces, renderers
from volatility3.framework.configuration import requirements

def h(v):
    try: return hex(int(v))
    except Exception: return str(v)

class SdCheck(interfaces.plugins.PluginInterface):
    _required_framework_version = (2, 0, 0)
    @classmethod
    def get_requirements(cls):
        return [requirements.ModuleRequirement(name="kernel", description="kernel", architectures=["Intel32","Intel64"])]
    def _generator(self):
        kernel = self.context.modules[self.config["kernel"]]
        layer = self.context.layers[kernel.layer_name]
        dev_t = kernel.get_type("_DEVICE_OBJECT")
        hdr_t = kernel.get_type("_OBJECT_HEADER")
        has_dev_sd = "SecurityDescriptor" in dev_t.vol.members
        yield (0, ("FACT", "_DEVICE_OBJECT.size", h(dev_t.vol.size), "has_SD_member", str(has_dev_sd)))
        if has_dev_sd:
            yield (0, ("FACT", "_DEVICE_OBJECT.SecurityDescriptor@", h(dev_t.vol.members["SecurityDescriptor"][0]), "", ""))
        hdr_sd_off = hdr_t.vol.members["SecurityDescriptor"][0]
        body_off = hdr_t.vol.members["Body"][0]
        yield (0, ("FACT", "OBJHDR.SecDesc@", h(hdr_sd_off), "OBJHDR.Body@", h(body_off)))
        # list every device member + offset (to spot any pointer field)
        for nm,(off,_t) in sorted(dev_t.vol.members.items(), key=lambda kv: kv[1][0]):
            yield (0, ("MEMBER", nm, h(off), "", ""))
        devs = {"BiosTool":0x9387c9217e10, "ctrl1":0x9387c2741cf0, "ctrl2":0x9387c2752cf0}
        for name,body in devs.items():
            cbody = body | 0xffff000000000000
            hdr = cbody - body_off
            hsd = struct.unpack("<Q", layer.read(hdr + hdr_sd_off, 8))[0]
            yield (0, (name, "hdr_SD_raw", h(hsd), "masked", h(hsd & ~0xF)))
            if has_dev_sd:
                doff = dev_t.vol.members["SecurityDescriptor"][0]
                dsd = struct.unpack("<Q", layer.read(cbody + doff, 8))[0]
                yield (0, (name, "devbody_SD", h(dsd), "@off", h(doff)))
            yield (0, (name, "body+0x100..120", layer.read(cbody+0x100, 0x20).hex(), "", ""))
    def run(self):
        return renderers.TreeGrid([("c0",str),("c1",str),("c2",str),("c3",str),("c4",str)], self._generator())
