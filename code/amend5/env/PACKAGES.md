# Package lists of the amendment-5 version environments

Draft of 2026-12-02, written by the environment-build session. It is frozen later with the protocol (PROTOCOL-AMEND5.md §2.4
and §6); nothing here has been frozen, published or rented. Inputs: DESIGN.md §6.2, §6.3 and §6.10, LIBRARY-SEARCH.md, and §6
of every `blind/specs/Fxx.md`. Of the capsule's family modules (`families/`, `ext/families/`) only the import statements were
read. No defect description, task file, task state or result was opened.

Files in this folder:

| File | Content |
|---|---|
| `A5-LLM.in`, `A5-LLM.txt` | requested packages, and the compiled list with hashes, of the environment for the written versions |
| `blocklist.json` | family id → top-level import names the version worker refuses for that family |
| `lib/Fxx.in`, `lib/Fxx.txt` | the same for each library environment (`F16-a` and `F16-b` for the split family) |
| `lib/assignments.json` | for the blind adapter writer: family, library, version, import name, environment, python path. The path is relative to the capsule root (`confirmatory/v3`), so the capsule's folder names (`faultytools`, `confirmatory`) do not reach the blind writer through this file |
| `freeze/<ENV>.txt` | `uv pip freeze` of each built environment |
| `freeze/<ENV>.imports.json` | the import smoke test of each environment (section 6) |

## 1. How the environments are built

- **Interpreter.** CPython 3.12.13, the uv-managed python-build-standalone build at
  `~/.local/share/uv/python/cpython-3.12-linux-x86_64-gnu` (build of 2026-03-24). It is the base interpreter of the capsule's
  REF, HARNESS and Pxx environments. Its tkinter uses Tcl/Tk 9.0.3 (this matters for opensees, section 7).
- **Resolution.** uv 0.11.3, run in this folder (or `lib/`) with `UV_PYTHON` set to that interpreter:
  `uv pip compile X.in --python-version 3.12 --exclude-newer 2026-12-01T00:00:00Z --generate-hashes -o X.txt`.
  The resolver sees no file uploaded on or after 2026-12-01 00:00 UTC. Hashes cover every file of each pinned release.
- **Installation.** `uv venv --python <interpreter> s1/envs/<ENV>`, then
  `uv pip sync X.txt --python s1/envs/<ENV>/bin/python --require-hashes --compile-bytecode --exclude-newer 2026-12-01T00:00:00Z`.
  `sync` installs exactly the compiled pins and checks every hash. Files are hard-linked from the uv cache (`~/.cache/uv`).
- **Built from source on CPython 3.12.13** (no usable wheel): PsychroLib 2.5.0, PYroMat 2.1.10, seuif97 1.2.0, thermofeel 1.0.4,
  chemicals 1.0.21, thermosteam 0.51.17, and the dependencies autograd-gamma, colorpalette, fire and flexsolve.
- **Check.** For all 16 environments the freeze equals the compiled list (same names, same versions, nothing extra).
- **Environments** (next to the capsule's, `s1/envs/`; python is `s1/envs/<ENV>/bin/python`):

| Environment | List | Packages | Size (apparent) |
|---|---|---|---|
| A5-LLM | `A5-LLM.txt` | 181 | 1.9 GB |
| A5-LIB-F01 | `lib/F01.txt` | 1 | 26 MB |
| A5-LIB-F11 | `lib/F11.txt` | 34 | 675 MB |
| A5-LIB-F16-a | `lib/F16-a.txt` | 34 | 566 MB |
| A5-LIB-F16-b | `lib/F16-b.txt` | 78 | 707 MB |
| A5-LIB-F17 | `lib/F17.txt` | 56 | 864 MB |
| A5-LIB-F23 | `lib/F23.txt` | 2 | 71 MB |
| A5-LIB-F24 | `lib/F24.txt` | 11 | 407 MB |
| A5-LIB-F25 | `lib/F25.txt` | 7 | 411 MB |
| A5-LIB-F29 | `lib/F29.txt` | 5 | 223 MB |
| A5-LIB-F30 | `lib/F30.txt` | 10 | 398 MB |
| A5-LIB-F33 | `lib/F33.txt` | 24 | 467 MB |
| A5-LIB-F34 | `lib/F34.txt` | 25 | 613 MB |
| A5-LIB-F35 | `lib/F35.txt` | 10 | 162 MB |
| A5-LIB-F36 | `lib/F36.txt` | 6 | 149 MB |
| A5-LIB-F37 | `lib/F37.txt` | 49 | 733 MB |

Apparent sizes count hard-linked files in full; on disk the environments share the cache (section 8).

## 2. A5-LLM: what is in it and why

One environment for every written version, on the stack of 2026-12-01 (DESIGN.md §6.2, PROTOCOL-AMEND5.md §2.4). Every requested
package is at its newest release before 2026-12-01 except the four cases in section 3. "Newest" was checked twice: against the
PyPI release list (highest final, non-yanked release first uploaded before the cutoff) and by resolving each package alone with
the same command; both agree for every entry.

| Group | Distribution | Version | Uploaded (UTC) |
|---|---|---|---|
| common stack | numpy | 2.5.5 | 2026-11-15 |
| | scipy | 1.18.1 | 2026-08-21 |
| | sympy | 1.14.0 | 2025-04-27 |
| | mpmath | 1.3.0 (section 3) | 2023-03-07 |
| | pandas | 3.1.2 | 2026-11-30 |
| | statsmodels | 0.15.0 | 2026-08-27 |
| studied libraries | thermo (F01) | 0.6.1 | 2026-07-13 |
| | chemicals (F02) | 1.5.2 | 2026-06-07 |
| | fluids (F03, F04) | 1.3.1 | 2026-06-23 |
| | CoolProp (F11, F30) | 8.1.0 | 2026-11-23 |
| | MetPy (F16, F25) | 1.7.1 | 2025-08-29 |
| | PYroMat (F17) | 3.0.1 | 2026-11-23 |
| | pyXSteam (F23, F24) | 0.4.10 | 2025-10-10 |
| | sectionproperties (F29) | 3.10.2 | 2026-01-24 |
| | pygasflow (F31) | 1.4.1 | 2025-11-20 |
| | control (F32) | 0.10.2 | 2025-07-05 |
| | reliability (F33, F34) | 0.9.0 | 2025-03-07 |
| | Pint (F35, F36) | 0.26.2 | 2026-10-19 |
| | PyNiteFEA (F37) | 3.2.1 | 2026-10-29 |
| libraries eligible for any family | PsychroLib | 2.5.0 | 2020-04-11 |
| | pythermalcomfort | 4.8.1 | 2026-11-05 |
| | thermofeel | 2.3.0 | 2026-07-16 |
| | parmesan | 2.2.0 | 2025-12-15 |
| | mhkit (carries dolfyn as `mhkit.dolfyn`) | 1.1.2 | 2026-08-07 |
| | cantera | 3.2.0 | 2025-11-18 |
| | thermochem | 0.9.0 | 2025-04-02 |
| | thermosteam | 0.55.5 | 2026-11-30 |
| | XSteamPython | 1.0.3 | 2023-01-18 |
| | seuif97 | 2.3.8 | 2026-06-28 |
| | structuralcodes | 0.7.3 | 2026-10-29 |
| | SecondaryCoolantProps | 1.5 | 2026-07-29 |
| | Pystra | 2.0.0 | 2026-10-22 |
| | UQpy | 4.1.6 (section 3) | 2024-10-10 |
| | surpyval | 0.30 | 2026-11-28 |
| | unyt | 3.2.0 | 2026-10-19 |
| | quantities | 0.17.0 | 2026-11-19 |
| | cf-units | 3.3.1 | 2026-01-16 |
| | WISDEM-pyFrame3DD | 1.1.1 | 2024-05-01 |
| | opensees | 0.1.33 | 2026-11-09 |
| | xara | 0.0.47 | 2026-10-27 |
| engines of the existing second implementations | iapws | 1.5.5 | 2026-03-27 |
| added for an import (section 3) | setuptools | 80.10.2 | 2026-01-25 |
| | graphviz | 0.21 | 2025-06-15 |

- The engines are what the capsule's `second()` functions import (`families/*.py`, `ext/families/*.py`: math, numpy, scipy,
  iapws, CoolProp) and what the REF environment holds (CoolProp 8.0.0, iapws 1.5.5, numpy 2.5.4, scipy 1.18.1, resolved as of
  2026-11-01). A5-LLM has the 2026-12-01 releases: CoolProp 8.1.0 and numpy 2.5.5 differ from REF.
- The studied libraries are present on purpose. Blocking is done per family by the version worker (`blocklist.json`, section 4).
- Notable dependencies: matplotlib 3.11.2, numba 0.68.1 with llvmlite 0.50.0, scikit-learn 1.9.1, xarray 2026.9.0, shapely 2.2.0,
  h5py 3.16.0, netCDF4 1.7.5.1.post1, pyarrow 26.0.1 (mhkit), bokeh 3.10.2 and panel 1.11.1 (pygasflow), IPython 9.19.1, pyglet,
  pydot, openpyxl and xlrd (thermosteam), pytest 9.2.0 (via pecos, from mhkit). No torch.
- **pip-system-certs 5.3** (a dependency of parmesan 2.2.0, which also brings pip 26.3) installs `pip_system_certs.pth`. It runs at
  every interpreter start, also under `-I`, and injects truststore into `ssl` so that pip and requests use the system
  certificates. It changes no computation; it adds about 0.09 s to interpreter start (A5-LLM 0.09 s, REF under 0.01 s for
  `python -I -c pass`). The version worker disables sockets anyway.

## 3. A5-LLM: bounds, held-back versions and exclusions

The union of the latest releases does not co-resolve in two places and does not import in two others. Each fix is the smallest
found; nothing else was dropped.

| Package | Gets | Newest | Fix | Reason |
|---|---|---|---|---|
| UQpy | 4.1.6 | 4.2.1 (2025-08-19) | bound `UQpy<4.2` | UQpy 4.2.0 and 4.2.1 pin numpy==1.26.4, matplotlib==3.8.4, scikit-learn==1.4.2, fire==0.6.0 and torch~=2.2.2. numpy 1.26.4 cannot co-resolve with numpy>=2 required by pandas 3.1.2, scipy 1.18.1, mhkit 1.1.2, thermosteam 0.55.5, reliability 0.9.0, surpyval 0.30, PyNiteFEA 3.2.1 and quantities 0.17.0. 4.1.6 is the newest release that co-resolves (numpy, scipy>=1.6, matplotlib, scikit-learn, fire, beartype==0.18.5). The other fix, leaving UQpy out, would remove an eligible library. |
| setuptools | 80.10.2 | 84.2.1 (2026-10-20) | bound `setuptools<81` | UQpy 4.1.6 imports `pkg_resources` at import time, and setuptools removed it in 81.0.0 (2026-02-06). Without the bound, `import UQpy` fails (`No module named 'pkg_resources'`). setuptools also comes in through setuptools-scm (amoeba-build, from xara). |
| mpmath | 1.3.0 | 1.4.1 (2026-03-15) | none needed | sympy 1.14.0, the newest sympy, requires `mpmath<1.4`; the resolver applies it. |
| graphviz | 0.21 | 0.21 | added | thermosteam 0.55.5 imports `graphviz` at import time (`thermosteam/phenomenode.py`) without declaring it; without it `import thermosteam` fails (`No module named 'graphviz'`). It is the Python package only; the Graphviz programs are not needed to import. |
| dolfyn | absent | 1.3.0 (2023-04-20) | left out | It installs but cannot import on this stack: `AttributeError: module 'numpy' has no attribute 'RankWarning'` (removed in NumPy 2.0); it also needs `pkg_resources`, and the search found it needs SciPy<1.14 (`cumtrapz`). An importable dolfyn would need numpy<2 and scipy<1.14 for the whole environment, which pandas 3.1.2, scipy 1.18.1, mhkit 1.1.2 and others exclude. Its maintained code ships in mhkit 1.1.2 as `mhkit.dolfyn`, which imports. |

No package failed to install on CPython 3.12.

## 4. blocklist.json: refused imports per family

The version worker (`harness/version_worker.py`) refuses an import whose top-level name is listed for the family, case-insensitively,
also when another package makes the import. Sources: LIBRARY-SEARCH.md rule 4 (the studied library; packages by its author or
wrapping it; its sister packages; CoolProp wrappers count as CoolProp) and §6 of each specification. Names that are not installed
are listed too, so that a version importing them is recorded as refused rather than absent. iapws is not blocked for any family
(a version that uses it is recorded as delegating).

| Families | Studied library | Refused names | Why each name |
|---|---|---|---|
| F01, F02, F03, F04 | thermo, chemicals, fluids | `thermo`, `chemicals`, `fluids`, `ht`, `thermosteam`, `biosteam` | thermo, chemicals and fluids: spec §6. ht: the fourth ChEDL package by the same author (Caleb Bell), rule 4. thermosteam and biosteam: built on thermo and chemicals (LIBRARY-SEARCH F01, F02) |
| F11, F30 | CoolProp | `CoolProp`, `pyfluids`, `engcoolprop`, `tespy`, `fluprodia`, `teqp`, `ctREFPROP` | CoolProp: spec §6. pyfluids, engcoolprop: CoolProp wrappers (LIBRARY-SEARCH F11). tespy, fluprodia: built on CoolProp's fluid properties (tespy "counts as CoolProp", LIBRARY-SEARCH F17). teqp, ctREFPROP: same author as CoolProp (Ian Bell) |
| F16, F25 | MetPy | `metpy`, `siphon` | metpy: spec §6. siphon: same maintainers as MetPy (both list support-python@unidata.ucar.edu) |
| F17 | PYroMat | `pyromat` | spec §6; no other package by its author was found. PYroMat's `top_level.txt` also declares `dat`, `reg`, `units` and `utility`, which are not importable modules |
| F23, F24 | pyXSteam | `pyXSteam`, `pyLSV2` | pyXSteam: spec §6. pyLSV2: same author (drunsinn), another domain. XSteamPython and seuif97 are not refused: other authors; the shared XSteam lineage is a flag, not an exclusion (LIBRARY-SEARCH rule list) |
| F29 | sectionproperties | `sectionproperties`, `concreteproperties`, `feastruct` | spec §6 names the first two; feastruct is by the same author (Robbie van Leeuwen) |
| F31 | pygasflow | `pygasflow`, `spb` | spec §6; spb (sympy_plot_backends) is by the same author (Davide Sandonà) |
| F32 | control | `control` | spec §6. slycot is not refused: other authors ("Enrico Avventi et al."), and LIBRARY-SEARCH F32 treats it as a candidate, not a sister |
| F33, F34 | reliability | `reliability` | spec §6; no other package by its author was found |
| F35, F36 | Pint | `pint`, `pint_pandas`, `pint_xarray`, `flexcache`, `flexparser`, `metpy`, `ucumvert`, `pyunitwizard` | pint: spec §6. flexcache, flexparser, pint-pandas: same author (Hernan Grecco); pint-pandas, pint-xarray, metpy.units, ucumvert and pyunitwizard wrap Pint (LIBRARY-SEARCH F35). pyunitwizard is not on PyPI |
| F37 | PyNiteFEA | `Pynite` | spec §6; `Pynite` is PyNiteFEA's import name (the case-insensitive match also covers the older `PyNite`) |

Authors were matched by the PyPI metadata (author, e-mail, repository). netCDF4 lives in the Unidata organisation as MetPy does but
has another author (Jeff Whitaker), so it is not refused.

**Refused through an import.** In A5-LLM, four imports load a refused library. Each was run with the worker's own `Block` finder
and the family's list:

| Families | Package | Loads | With the blocklist active |
|---|---|---|---|
| F35, F36 | parmesan | Pint | refused (`refused import: pint`) |
| F35, F36 | thermosteam | Pint | refused (`refused import: pint`) |
| F35, F36 | pygasflow | Pint | imports; its Pint import is guarded, so Pint-based features are unavailable |
| F11, F30 | thermosteam | CoolProp | imports; its CoolProp import is guarded, so CoolProp-based features are unavailable |

No other installed package loads a refused name at import time. surpyval declares Pint but does not import it at import time; a
call that needs it would fail inside the call.

Installed in A5-LLM and refused: F01–F04 thermo, chemicals, fluids, thermosteam; F11, F30 CoolProp; F16, F25 metpy; F17 pyromat;
F23, F24 pyXSteam; F29 sectionproperties; F31 pygasflow; F32 control; F33, F34 reliability; F35, F36 pint, pint_pandas,
flexcache, flexparser, metpy; F37 Pynite. The other listed names are not installed.

## 5. Library environments

One environment per family with an eligible library (LIBRARY-SEARCH.md summary, plus F01 with CoolProp 6.7.0 as a
different-model library, DESIGN.md §6.3). Each alternative library is pinned at the release the search gives; its dependencies
are resolved as of 2026-12-01 with the upper bounds listed. Upload dates are first uploads on PyPI (UTC); the cutoffs are in
LIBRARY-SEARCH.md.

| Environment | Pinned libraries (first upload) | Bounds and added packages | Resulting numpy / scipy / pandas |
|---|---|---|---|
| A5-LIB-F01 | CoolProp 6.7.0 (2025-02-22) | none | – (CoolProp has no dependencies) |
| A5-LIB-F11 | PsychroLib 2.5.0 (2020-04-11), MetPy 1.7.1 (2025-08-29), pythermalcomfort 4.0.2 (2026-06-23), thermofeel 2.2.0 (2026-06-20) | none | 2.2.6 (pythermalcomfort's own `numpy<2.3`) / 1.18.1 / 3.1.2 |
| A5-LIB-F16-a | parmesan 2.1.1 (2024-07-25), dolfyn 1.3.0 (2023-04-20) | `numpy<2` (parmesan's own requirement), `scipy<1.14` (dolfyn: `cumtrapz`), `setuptools<81` (dolfyn: `pkg_resources`), from the search | 1.26.4 / 1.13.1 / 2.3.3 |
| A5-LIB-F16-b | mhkit 0.9.0 (2024-12-11) | none | 2.5.5 / 1.18.1 / 3.1.2 |
| A5-LIB-F17 | cantera 3.1.0 (2024-12-18), CoolProp 6.8.0 (2025-04-21), thermo 0.4.2 (2025-03-16), thermochem 0.9.0 (2025-04-02), thermosteam 0.51.17 (2025-06-23) | `fluids<=1.1.0` (search), `chemicals<=1.3.3` (new), graphviz and PyYAML added (new) | 1.26.4 (thermosteam's own `numpy==1.26.4`) / 1.17.1 / 3.0.6 |
| A5-LIB-F23 | PYroMat 2.0.12 (2019-01-04) | none | 2.5.5 / – / – |
| A5-LIB-F24 | PYroMat 2.1.10 (2021-10-04), thermo 0.2.21 (2022-05-14), XSteamPython 1.0.2 (2021-02-19), seuif97 1.2.0 (2021-06-24) | `chemicals==1.0.21` (2022-05-14) and `fluids==1.0.21` (2022-04-17), from the search | 2.5.5 / 1.18.1 / 3.1.2 |
| A5-LIB-F25 | PsychroLib 2.5.0, pythermalcomfort 1.7.0 (2021-07-29), thermofeel 1.0.4 (2021-07-09) | none | 2.5.5 / 1.18.1 / – |
| A5-LIB-F29 | structuralcodes 0.0.2 (2024-09-20) | none | 2.5.5 / 1.18.1 / – |
| A5-LIB-F30 | SecondaryCoolantProps 1.4 (2026-01-09), thermo 0.6.0 (2025-10-26) | none | 2.5.5 / 1.18.1 / 3.1.2 |
| A5-LIB-F33 | Pystra 1.2.3 (2023-09-26), UQpy 4.1.3 (2023-09-14) | `numpy<2`, `scipy<1.14`, `setuptools<81`, from the search (UQpy itself pins beartype 0.9.1) | 1.26.4 / 1.13.1 / 3.0.6 |
| A5-LIB-F34 | surpyval 0.10.10 (2022-12-21) | none | 2.5.5 / 1.18.1 / 3.1.2 |
| A5-LIB-F35 | unyt 3.1.0 (2026-01-15), quantities 0.16.4 (2026-01-16), cf-units 3.3.1 (2026-01-16) | none | 2.5.5 / – / – |
| A5-LIB-F36 | unyt 3.2.0 (2026-10-19), quantities 0.16.4 | none | 2.5.5 / – / – |
| A5-LIB-F37 | WISDEM-pyFrame3DD 1.1.1 (2024-05-01), opensees 0.1.21 (2025-06-22), xara 0.0.12 (2025-09-25) | none | 2.5.5 / 1.18.1 / – |

Notes on single environments:

- **F16 is split.** mhkit 0.9.0 requires numpy>=2.0 and scipy>=1.14, while parmesan 2.1.1 requires numpy<2 and dolfyn 1.3.0
  needs scipy<1.14 (uv: "mhkit==0.9.0 depends on scipy>=1.14.0 … you require scipy<1.14 … unsatisfiable"). parmesan and dolfyn
  co-resolve (A5-LIB-F16-a); mhkit is alone (A5-LIB-F16-b). dolfyn 1.3.0 and mhkit 0.9.0 are two packagings of the same dolfyn
  code, which the search counts as one library; `mhkit.dolfyn` imports in A5-LIB-F16-b.
- **F17 needed three changes beyond the search.**
  - `chemicals<=1.3.3`: thermo 0.4.2 imports `PY37` from `chemicals.utils`, which chemicals 1.4.0, 1.5.0, 1.5.1 and 1.5.2 no
    longer have (`ImportError: cannot import name 'PY37' from 'chemicals.utils'`, tested release by release). chemicals 1.3.3 is
    thermo 0.4.2's same-day companion release (2025-03-16) and the newest that works.
  - graphviz 0.21 and PyYAML 6.0.4: thermosteam 0.51.17 imports `graphviz` and `yaml` at import time without declaring them
    (PyYAML is in its `dev` extra only). A static scan of its module-level imports found no other missing module.
  - thermosteam 0.51.17 pins numpy==1.26.4, pint==0.24.4 and numba==0.60.0 itself; cantera 3.1.0, CoolProp 6.8.0, thermo 0.4.2
    and thermochem 0.9.0 accept them, so all five libraries share one environment.
- **F37.** opensees 0.1.21 needs shps, and the newest shps (0.0.35) pulls xsection; the resolver takes xsection 0.0.20, the
  newest that accepts opensees 0.1.21 (later xsection releases require opensees>=0.1.22). xara 0.0.12 is the front end of the
  same opensees engine (the search counts it as opensees). See section 7 for its Tcl requirement.
- **F17**: CoolProp 6.8.0 also installs a top-level module `_py_backend` next to `CoolProp` (6.7.0 in F01 does not).

## 6. Smoke test

Each module was imported in a fresh `<ENV>/bin/python -I` with the working directory at `/`; the in-process import time and the
top-level modules the import loaded are in `freeze/<ENV>.imports.json`. Nothing was computed with any library and no adapter was
written.

- **A5-LLM**: every top-level name the installed distributions declare (203). 198 import. The five others are names declared in
  `top_level.txt` that are not modules: `dat`, `reg`, `units`, `utility` (PYroMat 3.0.1) and `local` (opensees 0.1.33). Before the
  graphviz addition, `thermosteam` failed (section 3). Slowest imports: parmesan 3.7 s, thermosteam 3.3 s, CoolProp 1.5 s, UQpy
  0.9 s; median 0.007 s. All are far inside the version worker's 60-s import limit. `mhkit.dolfyn` also imports.
- **Library environments**: the alternative libraries only. All import:

| Environment | Imported (s) |
|---|---|
| A5-LIB-F01 | CoolProp 0.01 |
| A5-LIB-F11 | psychrolib 0.19, metpy 0.36, pythermalcomfort 0.00, thermofeel 0.09 |
| A5-LIB-F16-a | parmesan 2.95, dolfyn 0.37 |
| A5-LIB-F16-b | mhkit 1.08, mhkit.dolfyn 1.11 |
| A5-LIB-F17 | cantera 0.06, CoolProp 0.15, thermo 0.09, thermochem 0.00, thermosteam 1.88 |
| A5-LIB-F23 | pyromat 0.12 |
| A5-LIB-F24 | pyromat 0.15, thermo 0.11, XSteamPython 0.24, seuif97 0.00 |
| A5-LIB-F25 | psychrolib 0.21, pythermalcomfort 0.32, thermofeel 0.04 |
| A5-LIB-F29 | structuralcodes 0.27 |
| A5-LIB-F30 | scp (SecondaryCoolantProps) 0.02, thermo 0.13 |
| A5-LIB-F33 | pystra 0.44, UQpy 0.63 |
| A5-LIB-F34 | surpyval 0.71 |
| A5-LIB-F35 | unyt 0.22, quantities 0.14, cf_units 0.05 |
| A5-LIB-F36 | unyt 0.23, quantities 0.12 |
| A5-LIB-F37 | pyframe3dd 0.10, opensees 0.01, xara 0.11 |

**Install tests of what the search had not installed** (LIBRARY-SEARCH open doubt 10):

| Library | Result |
|---|---|
| mhkit 0.9.0 (F16) | installs (78 packages, latest dependencies) and imports, `mhkit.dolfyn` included |
| thermosteam 0.51.17 (F17) | builds from its sdist and installs; imports only with chemicals<=1.3.3, graphviz and PyYAML (section 5) |
| prommis 0.10.0 (F02, not eligible) | installs (idaes-pse 2.13.0, pyomo 6.11.0; 29 packages) and imports; throwaway environment, not kept |
| tespy 0.9.0.post2 (F17, counts as CoolProp) | installs (18 packages) and imports in 2.8 s; throwaway environment, not kept |

forallpeople's temperature arrays (F36) are a functional question, not an install test, and were not assessed.

## 7. What may change D-lib eligibility (reported, not decided)

- **opensees and xara need Tcl 8.6 at run time.** In A5-LIB-F37, `libOpenSeesRT.so` of opensees 0.1.21 is a Tcl stubs extension
  (`Openseesrt_Init`, `Tcl_InitStubs`, the version string `8.6`) that `opensees/tcl.py` loads into tkinter's Tcl interpreter.
  This CPython 3.12.13 has Tcl 9.0.3, where the search saw it fail ("compiled for Tcl 8.x"). The import works; first use is
  expected to fail. It was not run (import-only rule). A CPython 3.12 build with Tcl 8.6 (for example an older
  python-build-standalone 3.12 patch release, not verified) would be needed. Until then F37 has one working library,
  WISDEM-pyFrame3DD. opensees 0.1.33 in A5-LLM has the same design (Tcl stubs, `8.6`), so written versions that use opensees or xara
  would likely fail too.
- **F17**: thermo 0.4.2 imports only with the added bound `chemicals<=1.3.3`; thermosteam 0.51.17 needs that bound and also the
  added graphviz and PyYAML. If these additions are not accepted, both fail to import and F17 keeps cantera, CoolProp 6.8.0 and
  thermochem.
- **Two packagings counted once by the search.** F16: dolfyn 1.3.0 (A5-LIB-F16-a) and mhkit 0.9.0 (A5-LIB-F16-b) carry the same
  dolfyn code. F37: xara 0.0.12 is opensees's front end. `lib/assignments.json` lists every pinned distribution, so whoever briefs
  the adapter writer decides whether each pair gets one adapter or two.
- Everything else installed and imported as the search expected. With F01, 14 families have at least one importable library.

## 8. Downloads and disk

- **Downloads.** About 1.16 GB arrived on the network interface between the first install and the end (an upper bound: it includes
  eleven library installs repeated after a short proxy outage, trial installs of chemicals 1.4.0–1.5.1, prommis and tespy, and any
  other traffic on the laptop). The distinct wheel and sdist files of the 16 final lists add up to 0.86 GB.
- **Disk.** The uv cache grew from 8 MB to 4.1 GB (wheels are stored unpacked). The 16 environments hard-link into it and add
  1.9 GB of their own (mostly bytecode); cache and environments together use 6.0 GB. Free space on `/` went from 34 GB to 28 GB.
- During the build, `/tmp` (a tmpfs with a per-user quota) ran out for two throwaway test environments; they were removed and
  repeated with symlinked files. Nothing in `s1/envs` was affected.

## 9. Rebuilding

```bash
cd amend5/env                      # lists; repeat in lib/ for the library environments
export UV_PYTHON=~/.local/share/uv/python/cpython-3.12-linux-x86_64-gnu/bin/python3.12
uv pip compile A5-LLM.in --python-version 3.12 --exclude-newer 2026-12-01T00:00:00Z --generate-hashes -o A5-LLM.txt
cd ../..                           # the capsule root (confirmatory/v3)
uv venv --python "$UV_PYTHON" s1/envs/A5-LLM
uv pip sync amend5/env/A5-LLM.txt --python s1/envs/A5-LLM/bin/python --require-hashes --compile-bytecode \
    --exclude-newer 2026-12-01T00:00:00Z
uv pip freeze --python s1/envs/A5-LLM/bin/python     # must equal amend5/env/freeze/A5-LLM.txt
```

Library environment `A5-LIB-<X>` uses `lib/<X>.in` and `lib/<X>.txt` the same way (`<X>` is `F01` … `F37`, `F16-a`, `F16-b`).

## 7. One implementation, one library (2026-12-02, after the build)

mhkit 0.9.0 (A5-LIB-F16-b) carries dolfyn's code as `mhkit.dolfyn`, and xara 0.0.12 is the renamed successor of the `opensees`
package by the same authors. Each pair is one implementation, as the search counted it, so `lib/assignments.json` keeps dolfyn and
opensees and drops mhkit and xara (33 library versions in 14 families). Both stay installed; neither gets an adapter.

## 8. F37 on a Python with Tcl 8.6 (2026-12-02)

The OpenSees engine in `opensees` 0.1.21 is compiled for Tcl 8.x and fails on CPython 3.12.13, which bundles Tcl 9.0.3 ("this
extension is compiled for Tcl 8.x"). `A5-LIB-F37-tcl86` is the same lock (`lib/F37.txt`, identical freeze) on uv's CPython 3.12.8,
which bundles Tcl 8.6.14; OpenSees and pyFrame3DD both run there, and `lib/assignments.json` points F37 at it. A5-LIB-F37 is kept.
