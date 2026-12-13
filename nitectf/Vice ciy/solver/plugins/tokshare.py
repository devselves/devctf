from volatility3.framework import interfaces, renderers, constants
from volatility3.framework.configuration import requirements
from volatility3.plugins.windows import psscan


class TokShare(interfaces.plugins.PluginInterface):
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
        for task in psscan.PsScan.scan_processes(
                self.context, self.config["kernel"]):
            try:
                pid = int(task.UniqueProcessId)
                ppid = int(task.InheritedFromUniqueProcessId)
                name = task.ImageFileName.cast(
                    "string", max_length=15, errors="replace")
            except Exception:
                continue
            luid = ""
            taddr = ""
            try:
                # read the EX_FAST_REF pointer value and mask low bits
                ptr = self.context.object(
                    symtab + constants.BANG + "pointer",
                    layer_name=layer, offset=task.Token.vol.offset)
                addr = int(ptr) & ~0xF
                taddr = hex(addr)
                tok = self.context.object(
                    symtab + constants.BANG + "_TOKEN",
                    layer_name=layer, offset=addr)
                auth = tok.AuthenticationId
                luid = hex((int(auth.HighPart) << 32) | int(auth.LowPart))
            except Exception as e:
                luid = f"ERR:{type(e).__name__}"
            yield (0, (pid, ppid, str(name), luid, taddr))

    def run(self):
        return renderers.TreeGrid(
            [("PID", int), ("PPID", int), ("Name", str),
             ("LUID", str), ("TokenObj", str)], self._generator())
