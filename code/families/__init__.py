"""Held-out defect families for the confirmatory study. Each module defines FAMILY, TOOLS, serve(), second(), TASKS and optionally
provider() or guard_rows() for the identity guard, plus SYMBOLS (output -> thermodynamic symbol, by definition)."""
import importlib

MODULES = ['f01_virial', 'f02_dulong', 'f03_diffuser', 'f04_dpmeter', 'f11_wetbulb', 'f16_tke', 'f17_igmix', 'f23_rhoph', 'f24_hpx', 'f25_metpy_wb', 'f30_mpg2', 'f35_pint_gallon']
DEV_MODULES = ['dev_d28']


def module_name(fid):
    """Module name for a family id: held-out F.. ids map to f.._*, development D.. ids to dev_d.."""
    f = fid.lower()
    for m in MODULES + DEV_MODULES:
        if m.startswith(f + '_') or m == 'dev_' + f:
            return m
    raise KeyError(fid)


def load(fid=None, dev=False):
    mods = {}
    for m in (DEV_MODULES if dev else MODULES):
        mod = importlib.import_module(f'{__name__}.{m}')
        mods[mod.FAMILY['id']] = mod
    return mods if fid is None else mods[fid]
