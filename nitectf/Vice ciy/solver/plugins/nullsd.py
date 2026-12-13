from volatility3.framework import interfaces, renderers, constants
from volatility3.framework.configuration import requirements
from volatility3.plugins.windows import driverscan


class NullSD(interfaces.plugins.PluginInterface):
    _required_framework_version = (2, 0, 0)

    @classmethod
    def get_requirements(cls):
        return [
            requirements.ModuleRequirement(
                name="kernel", description="Windows kernel",
                architectures=["Intel32", "Intel64"]),
        ]

    def _sd(self, kernel, symtab, layer, dev):
        oh = kernel.get_type("_OBJECT_HEADER")
        body = oh.relative_child_offset("Body")
        sdo = oh.relative_child_offset("SecurityDescriptor")
        return int(self.context.object(
            symtab + constants.BANG + "unsigned long long",
            layer_name=layer, offset=dev - body + sdo))

    def _name(self, kernel, symtab, layer, dev):
        try:
            oh = kernel.get_type("_OBJECT_HEADER")
            body = oh.relative_child_offset("Body")
            hdr = self.context.object(
                symtab + constants.BANG + "_OBJECT_HEADER",
                layer_name=layer, offset=dev - body)
            return str(hdr.NameInfo.Name.String)
        except Exception:
            return ""

    def _generator(self):
        kernel = self.context.modules[self.config["kernel"]]
        symtab = kernel.symbol_table_name
        layer = kernel.layer_name
        B = constants.BANG
        for drv in driverscan.DriverScan.scan_drivers(
                self.context, kernel.layer_name, symtab):
            try:
                dname = str(drv.DriverName.String)
            except Exception:
                dname = "?"
            dev = drv.DeviceObject
            n = 0
            while dev and int(dev) and n < 12:
                dv = int(dev)
                try:
                    sd = self._sd(kernel, symtab, layer, dv)
                    if sd == 0:
                        nm = self._name(kernel, symtab, layer, dv)
                        yield (0, (dname, hex(dv), hex(sd), nm))
                except Exception:
                    pass
                try:
                    dev = dev.NextDevice
                except Exception:
                    break
                n += 1

    def run(self):
        return renderers.TreeGrid(
            [("Driver", str), ("DeviceVA", str), ("SD", str), ("DevName", str)],
            self._generator())
