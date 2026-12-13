from volatility3.framework import interfaces, renderers, constants
from volatility3.framework.configuration import requirements

DEV = 0x9387c9217e10


class DevHdr(interfaces.plugins.PluginInterface):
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
        layer = self.context.layers[kernel.layer_name]
        # dump body-0x40 .. body+0x10 as qwords with their VA
        start = DEV - 0x40
        data = layer.read(start, 0x60)
        for i in range(0, 0x60, 8):
            va = start + i
            q = int.from_bytes(data[i:i+8], "little")
            tag = ""
            off = va - (DEV - 0x30)
            if off == 0x28:
                tag = "<-- OBJHDR.SecurityDescriptor"
            if off == 0x30:
                tag = "<-- Body start (Type/Size)"
            yield (0, (hex(va), f"off{off:+#x}" if -0x40 <= off <= 0x30 else "",
                       hex(q), tag))

    def run(self):
        return renderers.TreeGrid(
            [("VA", str), ("rel", str), ("qword", str), ("note", str)],
            self._generator())
