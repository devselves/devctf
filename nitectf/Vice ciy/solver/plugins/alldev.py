from volatility3.framework import interfaces, renderers, constants
from volatility3.framework.configuration import requirements


class AllDev(interfaces.plugins.PluginInterface):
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
        drivers = [int(x, 16) for x in open("/tmp/drivers.txt").read().split()]
        rows = []
        sdcount = {}
        for doff in drivers:
            try:
                drv = self.context.object(
                    symtab + B + "_DRIVER_OBJECT", layer_name=layer,
                    offset=doff)
                dname = str(drv.DriverName.String)
            except Exception:
                continue
            dev = drv.DeviceObject
            n = 0
            while dev and int(dev) and n < 16:
                dv = int(dev)
                try:
                    sd = int(self.context.object(
                        symtab + B + "unsigned long long",
                        layer_name=layer, offset=dv - body + sdo)) & ~0xF
                except Exception:
                    sd = -1
                if sd > 0:
                    nm = ""
                    try:
                        hdr = self.context.object(
                            symtab + B + "_OBJECT_HEADER", layer_name=layer,
                            offset=dv - body)
                        nm = str(hdr.NameInfo.Name.String)
                    except Exception:
                        nm = ""
                    rows.append((dname, dv, sd, nm))
                    sdcount[sd] = sdcount.get(sd, 0) + 1
                try:
                    dev = dev.NextDevice
                except Exception:
                    break
                n += 1
        # report devices whose SD is UNIQUE (appears once)
        for dname, dv, sd, nm in rows:
            if sdcount[sd] <= 2:
                yield (0, (dname, hex(dv), hex(sd), str(sdcount[sd]), nm))

    def run(self):
        return renderers.TreeGrid(
            [("Driver", str), ("DeviceVA", str), ("SD", str),
             ("SDshared#", str), ("DevName", str)], self._generator())
