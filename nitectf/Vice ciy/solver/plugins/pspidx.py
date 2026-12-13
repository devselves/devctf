import struct
from volatility3.framework import interfaces, renderers
from volatility3.framework.configuration import requirements

def h(v):
    try: return hex(int(v))
    except Exception: return str(v)

class PspIdx(interfaces.plugins.PluginInterface):
    _required_framework_version=(2,0,0)
    @classmethod
    def get_requirements(cls):
        return [requirements.ModuleRequirement(name="kernel",description="k",architectures=["Intel32","Intel64"])]
    def _generator(self):
        kernel=self.context.modules[self.config["kernel"]]
        layer=self.context.layers[kernel.layer_name]
        modname=self.config["kernel"]
        # resolve the array symbol
        sym = kernel.get_symbol("PspCreateProcessNotifyRoutine")
        arr_va = kernel.get_absolute_symbol_address("PspCreateProcessNotifyRoutine")
        yield (0,("array VA", h(arr_va),"","",""))
        # build module ranges for attribution
        import volatility3.plugins.windows.modules as modmod
        mods=[]
        try:
            for m in modmod.Modules.list_modules(self.context, modname):
                try:
                    nm=m.BaseDllName.get_string()
                except Exception:
                    nm="?"
                mods.append((int(m.DllBase), int(m.DllBase)+int(m.SizeOfImage), nm))
        except Exception as e:
            yield (0,("modwarn",str(e),"","",""))
        def who(p):
            for b,e,nm in mods:
                if b<=p<e: return nm
            return "-"
        for i in range(64):
            raw = layer.read(arr_va + i*8, 8)
            val = struct.unpack("<Q", raw)[0]
            if val==0:
                yield (0,(str(i),"0x0","<EMPTY>","",""))
            else:
                blk = val & ~0xF
                # _EX_CALLBACK_ROUTINE_BLOCK.Function at +0x8
                try:
                    fn = struct.unpack("<Q", layer.read(blk+8,8))[0]
                except Exception:
                    fn = 0
                yield (0,(str(i),h(val),"blk="+h(blk),"fn="+h(fn),who(fn)))
    def run(self):
        return renderers.TreeGrid([("idx",str),("raw",str),("blk",str),("fn",str),("module",str)], self._generator())
