from volatility3.framework import interfaces, renderers
from volatility3.framework.configuration import requirements

def h(v):
    try: return hex(int(v))
    except Exception: return str(v)

class TokPa(interfaces.plugins.PluginInterface):
    _required_framework_version=(2,0,0)
    @classmethod
    def get_requirements(cls):
        return [requirements.ModuleRequirement(name="kernel",description="k",architectures=["Intel32","Intel64"])]
    def _generator(self):
        kernel=self.context.modules[self.config["kernel"]]
        layer=self.context.layers[kernel.layer_name]
        eproc_t=kernel.get_type("_EPROCESS")
        toff=eproc_t.vol.members["Token"][0]
        yield (0,("_EPROCESS.Token offset", h(toff),"","" ))
        eproc_va = 0x9387c9f330c0 | 0xffff000000000000
        tok_va = eproc_va + toff
        yield (0,("_EPROCESS VA", h(eproc_va), "Token VA", h(tok_va)))
        # read the fast-ref value currently there
        import struct
        raw = layer.read(tok_va, 8)
        yield (0,("Token field value(raw)", raw.hex(), "masked ~0xF", h(struct.unpack('<Q',raw)[0] & ~0xF)))
        # translate token VA -> physical
        for va,lbl in [(tok_va,"TokenVA"),(eproc_va,"EprocVA")]:
            try:
                pads = list(layer.mapping(va, 8, ignore_errors=False))
                for (off, size, mapped_off, mapped_size, mapped_layer) in pads:
                    yield (0,(lbl+" -> phys", h(mapped_off), "size", h(mapped_size)))
            except Exception as e:
                yield (0,(lbl+" translate FAIL", str(e), "", ""))
    def run(self):
        return renderers.TreeGrid([("c0",str),("c1",str),("c2",str),("c3",str)], self._generator())
