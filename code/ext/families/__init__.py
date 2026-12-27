"""Held-out defect families for the extension study (second scout round); the registry code is the main study's, only the list differs. Each module defines FAMILY, TOOLS, serve(), second(), TASKS and optionally
provider() or guard_rows() for the identity guard, plus SYMBOLS (output -> thermodynamic symbol, by definition)."""
import importlib

MODULES = ['f29_composite_mp', 'f31_gasflow', 'f32_control_matched', 'f33_stress_strength', 'f34_weibull_fit', 'f36_pint_ptp', 'f37_pynite_rotation']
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
