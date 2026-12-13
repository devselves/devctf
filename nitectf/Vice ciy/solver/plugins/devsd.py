from volatility3.framework import interfaces, renderers, constants
from volatility3.framework.configuration import requirements

# device truncated + canonical, symlink object
CASES = [0xffff9387c9217e10, 0x9387c9217e10, 0xffffdf0baddde670, 0xdf0baddde670]


class DevSD(interfaces.plugins.PluginInterface):
    _required_framework_version = (2, 0, 0)

    @classmethod
    def get_requirements(cls):
        return [
            requirements.ModuleRequirement(
                name="kernel", description="Windows kernel",
                architectures=["Intel32", "Intel64"]),
        ]

    def _generator(self):
        kernel = self.context.modules[self.config["kernel"]]
        symtab = kernel.symbol_table_name
        layer = kernel.layer_name
        B = constants.BANG
        oh = kernel.get_type("_OBJECT_HEADER")
        body = oh.relative_child_offset("Body")
        sdo = oh.relative_child_offset("SecurityDescriptor")
        for base in CASES:
            try:
                raw = int(self.context.object(
                    symtab + B + "unsigned long long",
                    layer_name=layer, offset=base - body + sdo))
                yield (0, (hex(base), hex(raw), hex(raw & ~0xF)))
            except Exception as e:
                yield (0, (hex(base), f"ERR {type(e).__name__}", ""))

    def run(self):
        return renderers.TreeGrid(
            [("Base", str), ("SD_raw", str), ("SD_masked", str)],
            self._generator())
