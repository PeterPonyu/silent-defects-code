# Alternative-library search for the 19 families (amendment 5, §6.3)

Search of 2026-12-02 for existing open-source Python libraries that could serve as an independent second channel (D-lib) for each
family. It is read-only: nothing was installed outside throwaway CPython 3.12 virtual environments in the session scratchpad, and no
study defect description, task file or task state was opened. Every numerical check below uses textbook inputs.

## Rules applied

From DESIGN.md §6.3 and the "Libraries studied in another family" bullet of §6.10:

1. A maintained open-source Python implementation of the same quantity.
2. Pinned at its latest release before the studied library's corrected release.
3. It computes the decision quantity itself. An adapter may only call the library and convert units; where the adapter would have
   to implement the method, the library does not count.
4. Excluded: D-oracle's engine (iapws for F23 and F24); packages by the studied library's author or wrapping it; the studied
   library's sister packages (thermo, chemicals and fluids are siblings; CoolProp wrappers count as CoolProp).
5. Allowed: a library studied in another family, if it computes the quantity itself and is not this family's library, its sisters or
   D-oracle's engine. §6.10 names CoolProp, MetPy and thermo; this search applies the same rule to chemicals, fluids, PYroMat and Pint.
6. Added by the request: it must install from PyPI on CPython 3.12.

Flags, not exclusions: the library implements the same published equations as the existing second implementation; it shares other
lineage with the studied library.

## Method

- **Search.** PyPI JSON API, GitHub code search (`gh search code`) for each method's characteristic names, package documentation,
  and web search. About 110 PyPI projects were examined.
- **Pin.** The highest final release (no pre-releases, no yanked files) whose first file upload precedes the first upload of the
  studied library's corrected release, with UTC timestamps from PyPI.
- **Python 3.12.** First the wheel tags of the pinned release (cp312, abi3 or pure-Python). Where there was no usable wheel,
  `pip wheel` from PyPI in a throwaway CPython 3.12.13 environment. For every candidate that passed the other tests, `pip install`
  with dependencies resolved on 2026-12-02 and a spot check of the API. Where an old pin breaks against current NumPy, SciPy or
  setuptools, the table says which upper bounds made it run.
- **Maintained.** A release or repository activity within about two years before the cutoff; archived or long-dormant projects are
  marked.

## Cutoffs: corrected releases of the studied libraries

| Family | Studied library, corrected release | First upload (UTC) | Existing second implementation (Table 1) |
|---|---|---|---|
| F01 | thermo 0.4.2 | 2025-03-16 21:42 | Pitzer–Curl virial equation, same correlation |
| F02 | chemicals 1.5.2 | 2026-06-07 23:25 | Handbook Dulong equation, same equation |
| F03 | fluids 1.0.27 | 2024-11-10 21:35 | Two-K method, same method |
| F04 | fluids 1.1.0 | 2024-12-07 22:58 | International-standard equations, same equations |
| F11 | CoolProp 8.0.0 | 2026-06-27 15:53 | Own ASHRAE psychrometrics, other wet-bulb definition |
| F16 | MetPy 1.7.0 | 2025-04-30 23:47 | Variances from the records |
| F17 | PYroMat 2.2.6 | 2025-07-09 18:30 | NASA polynomials |
| F23 | pyXSteam 0.4.2 | 2019-07-07 07:38 | IAPWS-IF97 via iapws |
| F24 | pyXSteam 0.4.9 | 2022-05-25 13:14 | IAPWS-IF97 via iapws |
| F25 | MetPy 1.1.0 | 2021-08-09 17:20 | Own ASHRAE psychrometrics, other wet-bulb definition |
| F30 | CoolProp 8.0.0 | 2026-06-27 15:53 | Another glycol model of CoolProp |
| F35 | Pint 0.26.1 | 2026-09-10 21:16 | Statutory definition |
| F29 | sectionproperties 3.4.0 | 2024-10-04 00:01 | Strip integration from first principles |
| F31 | pygasflow 1.3.1 | 2025-10-16 20:45 | Isentropic relations |
| F32 | control (python-control) 0.10.0 | 2024-03-31 17:18 | Matched mapping with the steady-state gain |
| F33 | reliability 0.8.14 | 2023-10-07 04:57 | Adaptive quadrature |
| F34 | reliability 0.8.7 | 2023-01-28 10:38 | Rank regression with the shape fixed |
| F36 | Pint 0.26.2 | 2026-10-19 19:49 | Maximum minus minimum, as a difference |
| F37 | PyNiteFEA 1.5.0 | 2025-10-03 14:52 | Statics of a simply supported member |

Column key for the family tables: **Pin** is the version and upload date of the pinned release; **Py 3.12** is whether that release
installs from PyPI on CPython 3.12; **Oracle / same eqs** flags D-oracle's engine or the same published equations as the existing
second implementation; **Other family** says whether the library is studied in another family.

## F01: virial-gas properties of methane

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| polykin | MIT | Partly. Truncated virial EOS (`Virial`: Z, fugacity coefficient, departure A, G, H, S, U via `DX`), but B from Abbott's form of the Pitzer correlation, not Pitzer–Curl (1957): B differs by −1.3 %, −2.2 % and +1.6 % at 250, 300 and 400 K. No methane ideal-gas heat capacity, so H, S, G and U relative to 298.15 K would need an adapter-supplied ideal-gas part | 0.5.6 (2024-10-29) | Yes (pure wheel; installed and run) | No | No | **No**: other correlation; totals need adapter code |
| CoolProp | MIT | Methane from its reference Helmholtz equation of state (real-gas H, S, B, residual properties), not the truncated virial model; the reference-state shift would be adapter code | 6.7.0 (2025-02-22) | Yes (cp312 wheel) | No | Yes (F11, F30) | **No**: other model (see doubts) |
| teqp | NIST public-domain notice | Virial coefficients and residual properties of multiparameter, cubic and SAFT models; no Pitzer–Curl | 0.23.1 (2025-02-04) | Yes (cp312 wheel) | No | No | **No**: other model |
| thermopack | MIT | Second virial coefficient of its cubic, SAFT and CPA models; no Pitzer–Curl | 2.2.3 (2024-05-15) | Yes (wheel) | No | No | **No**: other model |
| feos | MIT or Apache-2.0 | PC-SAFT family; no Pitzer–Curl | 0.8.0 (2025-01-08) | Yes (abi3 wheel) | No | No | **No**: other model |
| phasepy | MIT | Tsonopoulos or Abbott virial for vapour fugacity only | 0.0.54 (2024-10-18) | No: cp39 wheel only; the sdist fails to build (`NameError: build_ext`) | No | No | **No** |
| thermosteam | MIT / NCSA | Depends on thermo (wraps the studied library) | 0.51.5 (2025-03-09) | sdist builds | n/a | n/a | **Excluded** |
| chemicals | MIT | `BVirial_Pitzer_Curl` | n/a | n/a | n/a | sister of thermo | **Excluded** |
| PyThermoModels | MIT | not assessed | none: first release 2025-04-23 | n/a | n/a | No | **No** |

Searches: "Pitzer-Curl" and "second virial coefficient" on GitHub code search, PyPI and documentation. pychemqt implements Pitzer–Curl
but is a GUI application that is not on PyPI. **No eligible library.**

## F02: coal higher heating value (modified Dulong)

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| prommis (DOE PrOMMiS) | BSD | Only as a Pyomo `Expression` (`HHV_Dulong`) inside its rare-earth feed-roaster unit model; evaluating it needs an IDAES flowsheet with that unit. Coefficients are the classic Dulong ones (145.44, 620, 41 Btu/lb per %, i.e. about 338.3 C + 1442 (H − O/8) + 95.4 S J/g), not the modified Dulong ones | 0.10.0 (2026-04-01) | Pure wheel; depends on idaes-pse ≥ 2.11 and pyomo ≥ 6.9.5 (install not tested) | Flag: Dulong family of equations | No | **No**: no callable API for the quantity (see doubts) |
| chemics | MIT | No heating-value function (ultimate-analysis basis conversion only) | 24.1 (2024-01-02) | Yes | n/a | No | **No** |
| thermosteam, biosteam | MIT / NCSA | Heating values through chemicals and thermo (wrap the studied library) | 0.53.5, 2.53.11 (2026-05-21) | sdist | n/a | n/a | **Excluded** |

Searches: "Dulong", "HHV", "heating value" on GitHub code search and PyPI; the other hits (ChemEng-Toolkit, chemical_equilibrium,
apps and notebooks) are not PyPI libraries. **No eligible library.**

## F03: diffuser loss coefficient

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| polykin | MIT | Pipe friction and drag only; no fittings or diffusers | 0.5.6 (2024-10-29) | Yes | n/a | No | **No** |
| aguaclara | MIT | `headloss_exp(FlowRate, Diam, KMinor)` takes K as an input; no diffuser K | not pinned | not tested | n/a | No | **No** |
| fluids, ht, thermo | MIT | `diffuser_conical` with all six methods | n/a | n/a | n/a | studied library and siblings | **Excluded** |

Searches: "Rennels diffuser", "conical diffuser loss coefficient", "gradual expansion loss coefficient", "Idelchik diffuser" (GitHub
code search), PyPI and documentation. Outside fluids and its siblings, no Python library implements any of the six methods.
**No eligible library.**

## F04: cone and wedge flowmeters

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| pvtlib (Equinor) | MIT | Cone meter (ISO 5167-5:2022, C = 0.82, Stewart expansibility) today; no wedge meter | none: first release 1.0.0 on 2025-01-07 | n/a | Flag: same ISO 5167-5 equations | No | **No**: no release before the cutoff |
| ccp-performance (Petrobras) | Apache-2.0 | Its `FlowCone` (ISO 5167-5) is absent from the pinned release | 0.3.13 (2024-11-18) | Yes | n/a | No | **No** |

Searches: "cone meter discharge coefficient", "wedge meter", "ISO 5167-5", "ISO 5167-6" (GitHub code search) and PyPI. No library
outside fluids implements the wedge meter (ISO 5167-6) at all. **No eligible library.**

## F11: humid-air wet bulb (HAPropsSI interface)

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| psychrolib | MIT | Yes: `GetTWetBulbFromTDewPoint`, `…FromRelHum`, `…FromHumRatio`, with pressure, SI or IP units. Check: 25 °C, dew point 15 °C, 101325 Pa gives 18.50 °C | 2.5.0 (2020-04-11) | Yes (pure sdist; built and run) | **Flag: same ASHRAE Handbook (2017, ch. 1) equations as the existing second implementation** | No | **Yes, flagged**. Last release 2020-04, last commit 2023-01 |
| MetPy | BSD-3 | Yes: `wet_bulb_temperature(p, T, Td)` (Normand: LCL, then moist adiabat). Same case gives 18.38 °C; relative humidity or humidity ratio inputs go through MetPy's own dew-point functions | 1.7.1 (2025-08-29) | Yes | No (other wet-bulb definition) | Yes (F16, F25): allowed by §6.10 | **Yes** |
| pythermalcomfort | MIT | Partly: `utilities.wet_bulb_tmp(tdb, rh)`, the Stull (2011) regression for sea-level pressure with no pressure input. Same case gives 18.58 °C | 4.0.2 (2026-06-23) | Yes | No | No | **Yes, flagged**: approximation, pressure ignored, needs relative humidity |
| thermofeel (ECMWF) | Apache-2.0 | Partly: `calculate_wbt(t2_k, rh)`, the same Stull regression (18.58 °C) | 2.2.0 (2026-06-20) | Yes | No | No | **Yes, flagged**: as pythermalcomfort, same formula |
| atmos | MIT | Stull regression | 0.2.6 (2021-05-25) | No: installs, but import fails on 3.12 (`inspect.getargspec`) | n/a | No | **No** |
| wrf-python | Apache-2.0 | `wetbulb` (Fortran) | 1.3.4.1 (2022-05-26) | No: cp38 wheel only; sdist needs `numpy.distutils` | n/a | No | **No** |
| SHARPpy | BSD | `wetbulb(p, t, td)` | none: PyPI has only 1.4.0a3 to a5 alphas (2018–2019) | No: 1.4.0a5 pins numpy 1.15 | n/a | No | **No** |
| psychro | "Newtonia freeware" (not OSI) | `wetBulbTemperature(T, RH, p)` | 1.0.0 (2023-02-16) | Yes | n/a | No | **No**: not open source |
| psychrochart | MIT | Calls psychrolib | 0.11.1 (2024-04-12) | Yes | n/a | No | **No**: duplicate of psychrolib |
| xclim, meteocalc, iapws (humid air), thermo, fluids | various | No wet-bulb function found | various | n/a | n/a | n/a | **No** |
| pyfluids, engcoolprop | MIT, GPL-3 | CoolProp wrappers | n/a | n/a | n/a | n/a | **Excluded** |

**Eligible:** psychrolib (flagged), MetPy, pythermalcomfort and thermofeel (flagged).

## F16: turbulence kinetic energy

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| parmesan | GPL-3.0+ | Yes: `turbulence.turbulence_kinetic_energy_per_unit_mass(u, v, w)` = (var u + var v + var w)/2, population variances about the mean, returned in J/kg. A 6000-sample check matches the reference exactly | 2.1.1 (2024-07-25) | Yes (requires numpy < 2; resolved) | Same definition (unavoidable) | No (depends on Pint) | **Yes** |
| dolfyn, now maintained inside MHKiT | Apache-2.0 (PyPI); MHKiT BSD-3 | Yes: `VelBinner(n_bin=N, fs).calc_tke(vel, detrend=False)` gives u′u′, v′v′, w′w′; `ds.velds.tke` gives half their sum (check: 0.945888, float32) | dolfyn 1.3.0 (2023-04-20); mhkit 0.9.0 (2024-12-11) | dolfyn 1.3.0 installs; imports only with setuptools < 81 (`pkg_resources`) and SciPy < 1.14 (`cumtrapz`). mhkit 0.9.0 has a pure wheel (not install-tested) | Same definition. Flag: the default `detrend=True` removes a linear trend, not the record mean | No | **Yes, flagged** |
| pymicra | GPL-3 | not assessed | 0.4.1 (2017-12-20) | n/a | n/a | No | **No**: unmaintained since 2017 |
| micromet, pytoast-core, ecpet, taylorswift-spectra | various | not assessed | none: first final release after the cutoff, or betas only | n/a | n/a | No | **No** |
| numpy, scipy | BSD | Variances only; the TKE formula would sit in the adapter | n/a | n/a | n/a | n/a | **No** |

**Eligible:** parmesan; dolfyn/MHKiT (flagged). MetPy is the studied library.

## F17: gas-mixture heat capacity (ideal gas)

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| Cantera | BSD-3 | Yes: `Solution('gri30.yaml')`, `TPX`, `cp_mole`. 2 kmol N₂ + 3 kmol O₂ at 500 K gives 152.52 kJ/K | 3.1.0 (2024-12-18) | Yes (cp312 wheel) | **Flag: NASA 7-coefficient polynomials, as the existing second implementation** | No | **Yes, flagged** |
| CoolProp | MIT | Yes: HEOS mixture `AbstractState`, `cp0molar` (ideal-gas parts of the reference equations), 152.44 kJ/K. The mixture flash needs `specify_phase(iphase_gas)` | 6.8.0 (2025-04-21) | Yes | No | Yes (F11, F30): allowed | **Yes** |
| thermo | MIT | Yes: `Mixture([...], zs, T, P).Cpgm`, 152.44 kJ/K | 0.4.2 (2025-03-16) | Yes, but it imports with fluids 1.1.0 and not with the current fluids (no `numerics.PY37`) | No | Yes (F01): allowed | **Yes, flagged** |
| thermochem | BSD | Yes: `burcat.Elementdb().getmixturedata(...).cp_(T)` (Burcat NASA polynomials), 152.45 kJ/K | 0.9.0 (2025-04-02) | Yes | **Flag: NASA polynomials** | No | **Yes, flagged** |
| thermosteam | MIT / NCSA | Yes, by ideal mixing on thermo and chemicals data | 0.51.17 (2025-06-23) | sdist builds (pure Python); not run | No | Wraps thermo (allowed here) | **Yes, but not independent of thermo** |
| tespy | MIT | Ideal mixing of CoolProp pure-fluid properties | 0.9.0.post2 (2025-07-06) | Yes | No | Wraps CoolProp | **Counts as CoolProp** |
| chemicals | MIT | Pure-component correlations only; the adapter would pick correlations and do the mixing | 1.3.3 (2025-03-16) | Yes | No | Yes (F02) | **No** |
| rocketcea | GPL-3 | Propellant-performance API (NASA CEA), not a mixture-property call | 1.2.1 (2024-07-13) | No cp312 Linux wheel; sdist needs Fortran | n/a | No | **No** |
| cea (NASA) | Apache-2.0 | not assessed | none: first release 2026-02-20 | n/a | n/a | No | **No** |

**Eligible:** Cantera (flagged), CoolProp, thermo (flagged), thermochem (flagged), thermosteam (not independent of thermo).

## F23: steam density from p and h (MKS units)

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| PYroMat | GPL-3 | Yes: `mp.H2O` (its own Helmholtz-energy equation of state, IAPWS-95 type), `T_h(h, p, quality=True)` then `d(T, p, x)`. 10 bar gives 4.065 kg/m³ at 3000 kJ/kg and 13.91 kg/m³ at 1500 kJ/kg (x = 0.366) | 2.0.12 (2019-01-04) | Yes (pure wheel; ran with NumPy 2) | No (Helmholtz form, not IF97) | Yes (F17): allowed | **Yes** |
| XSteamPython | GPL-2 | Yes: `rho_ph` (IAPWS-IF97; SI pressure in kPa, so the adapter converts bar) | 1.0.0 (2019-03-02) | No: it pins `scipy==1.2.1`, which does not build on 3.12. It runs with `--no-deps` and current SciPy | **Flag: IF97. Flag: port of the same XSteam source (M. Holmgren) as pyXSteam** | No | **No** (install) |
| CoolProp | MIT | Yes (HEOS or IF97 backend) | 6.3.0 (2019-05-19) | No: wheels up to cp37; the sdist fails on 3.12 (`longintrepr.h` in its Cython output) | n/a | Yes (F11, F30) | **No** (install) |
| iapws | GPL-3 | Yes | 1.4 (2019-04-28) | n/a | **D-oracle's engine** | No | **Excluded** |
| seuif97, Cantera, pyIAPWS | various | Yes | none before the cutoff (first PyPI releases 2021, 2022, 2023) | n/a | n/a | n/a | **No** |
| pysteam | MIT | not assessed | 0.1.3 (2014-08-20) | sdist builds | n/a | No | **No**: unmaintained since 2014 |

**Eligible:** PYroMat.

## F24: wet-steam enthalpy in US units (FLS)

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| PYroMat | GPL-3 | Yes, with native US units (`config` psi, BTU, lbm, F): `h(p=100, x=0.5)` gives 743.51 Btu/lb. Its BTU is the thermochemical Btu, 0.07 % from the International Table Btu | 2.1.10 (2021-10-04) | Yes (pure sdist; built and run) | No (Helmholtz form, not IF97) | Yes (F17): allowed | **Yes** |
| XSteamPython | GPL-2 | Yes, with native English units (`useEnglish()`): `h_px(100, 0.5)` gives 743.03 Btu/lb | 1.0.2 (2021-02-19) | Yes (pure wheel) | **Flag: IF97. Flag: XSteam lineage shared with pyXSteam** | No | **Yes, flagged** (repository archived since 2021-02) |
| seuif97 | MIT | Yes: `px2h` (IF97, SI only; the adapter converts units), 743.03 Btu/lb | 1.2.0 (2021-06-24) | Yes (the sdist ships a prebuilt `libseuif97.so`) | **Flag: IF97** | No | **Yes, flagged**: binary core |
| thermo | MIT | Yes: `FlashPureVLS` with IAPWS-95 phases, `flash(P, VF=x).H()`, 743.00 Btu/lb after unit conversion | 0.2.21 (2022-05-14) | Yes, with chemicals 1.0.21 and fluids 1.0.21 pinned | No (IAPWS-95) | Yes (F01): allowed | **Yes** |
| chemicals | MIT | IAPWS-97 ρ, P and T only; no enthalpy | 1.0.21 (2022-05-14) | Yes (sdist) | n/a | Yes (F02) | **No** (thermo covers it) |
| CoolProp | MIT | Yes | 6.4.1 (2020-08-04) | No: wheels up to cp310; the sdist fails on 3.12 (`longintrepr.h`) | n/a | Yes (F11, F30) | **No** (install) |
| Cantera | BSD-3 | Its own pure-fluid water model (not IAPWS) | 2.6.0 (2022-05-01) | No: wheels up to cp310; the sdist needs Boost | n/a | No | **No** (install) |
| iapws | GPL-3 | Yes | 1.5.2 (2020-06-19) | n/a | **D-oracle's engine** | No | **Excluded** |
| pysteam | MIT | not assessed | 0.1.3 (2014) | n/a | n/a | No | **No**: unmaintained |

**Eligible:** PYroMat, thermo, XSteamPython (flagged), seuif97 (flagged).

## F25: wet-bulb temperature with Fahrenheit input

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| psychrolib | MIT | Yes. IP mode takes °F and psi natively: 77 °F, dew point 59 °F, 14.696 psi gives 65.30 °F | 2.5.0 (2020-04-11) | Yes | **Flag: same ASHRAE equations as the existing second implementation** | No | **Yes, flagged** |
| pythermalcomfort | MIT | Partly: `psychrometrics.t_wb(tdb, rh)`, Stull regression, °C only, rounded to 0.1 °C, no pressure | 1.7.0 (2021-07-29) | Yes | No | No | **Yes, flagged** |
| thermofeel | Apache-2.0 | Partly: `calculate_wbt(t_c, rh)`, Stull regression, °C only | 1.0.4 (2021-07-09) | Yes (sdist built) | No | No | **Yes, flagged** |
| CoolProp | MIT | Yes (`HAPropsSI('Twb', 'T', …, 'P', …, 'Tdp', …)`, SI) | 6.4.1 (2020-08-04) | No: the sdist fails on 3.12 | No | Yes (F11, F30) | **No** (install) |
| SHARPpy | BSD | `wetbulb` (Normand method) | none: alphas only | No (numpy 1.15 pin) | n/a | No | **No** |
| wrf-python | Apache-2.0 | `wetbulb` | 1.3.1 (2019-01-18) | No: sdist only, needs `numpy.distutils` | n/a | No | **No** |
| atmos | MIT | Stull regression | 0.2.6 (2021-05-25) | No: import fails on 3.12 | n/a | No | **No** |
| xclim, meteocalc | Apache-2.0, MIT | No wet-bulb function | 0.28.1, 1.1.0 | n/a | n/a | No | **No** |
| psychro | not OSI | not assessed | none before the cutoff | n/a | n/a | No | **No** |
| MetPy | BSD-3 | studied library | n/a | n/a | n/a | n/a | **Excluded** |

**Eligible:** psychrolib (flagged), pythermalcomfort and thermofeel (flagged).

## F29: composite plastic moment

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| structuralcodes (fib) | Apache-2.0 | Yes: `GenericSection` with `ElasticPlastic` laws; with a large ultimate strain, `calculate_bending_strength(theta)` gives the plastic moment. I-section 300 × 150 × 10 × 6 mm, fy 355 MPa: 196.173 kN m (analytic 196.173); weak axis 40.830 (40.832); with a 300 × 50 mm panel of 30 MPa on the top flange, 251.155 (fibre analytic 251.172) | 0.0.2 (2024-09-20) | Yes | Flag: fibre integration, close in kind to the existing strip integration | No | **Yes, flagged**: the adapter builds the I-section polygon with root fillets (0.0.2 has only named profiles) and sets the ultimate strain; 0.0.x API |
| concreteproperties | MIT | Yes (composite ultimate moment) | 0.6.3 (2024-05-27) | Yes | n/a | Same author as sectionproperties | **Excluded** |
| openseespy | OpenSees licence (free for research, education and internal use; not OSI) | Fibre sections; Mp only through an adapter-scripted moment–curvature analysis | 3.7.0.4 (2024-09-10) | Yes | n/a | No | **No**: licence; the adapter would implement the extraction |
| steelpy | Apache-2.0 | Section geometry only; no plastic or composite capacity | 1.1.1 (2024-04-20) | Yes | n/a | No | **No** |
| abdbeam | BSD-3 | Elastic laminate sections | 0.2.1 (2019) | n/a | n/a | No | **No** |

**Eligible:** structuralcodes (flagged).

## F30: propylene-glycol viscosity

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| SecondaryCoolantProps (NREL) | BSD-3 | Yes: `PropyleneGlycol(x).viscosity(T_C)` in Pa s, Melinder (2010) correlations; 30 % at 20 °C gives 2.96 mPa s | 1.4 (2026-01-09) | Yes | No for the existing second implementation; **flag: same Melinder correlation family as the studied MPG2 model** | No | **Yes, flagged** |
| thermo | MIT | Yes, by a generic liquid-mixture rule, not a glycol correlation: 30 % at 20 °C gives 1.46 mPa s, about half the Melinder value | 0.6.0 (2025-10-26) | Yes | No | Yes (F01): allowed | **Yes, flagged**: large model difference expected |
| pygfunction, GHEtool, GHEDesigner | BSD | Call SecondaryCoolantProps | 2.3.1, 2.4.1, 2.1.1 | Yes | n/a | No | **Duplicates of SecondaryCoolantProps** |
| pyfluids (and CoolProp itself) | MIT | CoolProp | n/a | n/a | **D-oracle's engine** and studied library | n/a | **Excluded** |

**Eligible:** SecondaryCoolantProps (flagged), thermo (flagged).

## F31: isentropic critical velocity ratio U/U*

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| gas-dynamics | MIT | Only as `fanno_velocity_star_ratio(M, gas)`, which equals U/U* by identity (adiabatic flow shares T0 and a*); there is no isentropic U/U* function | 0.4.2 (2021-01-11) | Yes (pure wheel) | n/a | No | **No**: unmaintained (last release 2021-01, last commit 2022-09); see doubts |
| compflow | MIT | V/√(cp T0) only; U/U* needs a γ-dependent factor in the adapter | 0.5.0 (2022-07-10) | No: the sdist fails to build | n/a | No | **No**: archived |
| AeroSandbox | MIT | Isentropic T/T0, p/p0, ρ/ρ0 and A/A* only | 4.2.8 (2025-02-17) | Yes | n/a | No | **No** |
| fluids | MIT | Critical-flow T*/T0 and P*/P0 only | 1.1.0 (2024-12-07) | Yes | n/a | Yes (F03, F04) | **No** |
| scikit-aero, proptools | BSD, MIT | No U/U* | 0.1 (2013), 0.2 (2016) | sdist or py2 wheel only; not built | n/a | No | **No**: unmaintained |
| turborocket, pyturb, engineeringkit, rocket-tools | various | U/U* in turborocket | none: first releases 2026 | n/a | n/a | No | **No** |

**No eligible library.**

## F32: matched pole-zero discretisation

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| lcapy | LGPL-2.1+ | Partly: `discretize(method='matched-Z')` maps poles and zeros by z = exp(sΔt) but scales by Δt (impulse-response convention) without DC-gain matching. For 1/(s + 1) at Δt = 0.1 the discrete DC gain is 1.0508 against 1. The steady-state-gain step would be adapter code | 1.21 (2024-02-12) | Yes (imports only with setuptools < 81) | n/a | No | **No** |
| scipy | BSD | `cont2discrete`: gbt, bilinear, euler, backward_diff, zoh, foh, impulse; no matched method | 1.12.0 (2024-01-20) | Yes | n/a | No | **No** (the §6.3 example) |
| harold | MIT | `discretize`: zoh, foh, tustin, forward and backward Euler, lft; no matched method | 1.0.3 (2022-12-04) | Yes | n/a | No | **No** |
| sympy, slycot | BSD; GPL-2 and others | No matched discretisation | 1.12, 0.5.4 | n/a | n/a | No | **No** |

**No eligible library.**

## F33: stress–strength interference

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| pystra | GPL-3.0+ | Yes, approximately: FORM, SORM or Monte Carlo on g = R − S; `Normal`, `Lognormal` (λ, ζ with `input_type`) and `Weibull` (scale, shape). Normal–normal is exact (0.022750). Weibull strength (400, 8) against lognormal stress (ln 300, 0.15): FORM 0.1414 against quadrature 0.1547 (−8.6 %) | 1.2.3 (2023-09-26) | Installs, but FORM fails under NumPy 2 ("setting an array element with a sequence"); runs with NumPy 1.26 and SciPy 1.13 | No (FORM, not quadrature) | No | **Yes, flagged**: approximation; needs NumPy < 2 |
| UQpy | MIT | Yes, approximately: `FORM`, `SORM` or subset simulation on a user limit state with scipy-based distributions. Normal–normal FORM gives 0.022750 | 4.1.3 (2023-09-14) | Yes with NumPy < 2, SciPy < 1.14 and setuptools < 81; pins beartype 0.9.1 | No | No | **Yes, flagged** |
| OpenTURNS | LGPL-3 | Yes | 1.21 (2023-06-21) | No: wheels cp38 to cp311 only, no sdist | n/a | No | **No** (install) |
| scipy | BSD | Distributions and quadrature only; the interference integral would be adapter code | 1.11.3 | Yes | n/a | No | **No** (as §6.3 anticipates) |

**Eligible:** pystra and UQpy (flagged).

## F34: Weibull fit with fixed shape

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| surpyval | MIT | Partly. `Weibull.fit(x, how='MLE', fixed={'beta': β})` gives α = 223.158 (closed form 223.158). With `how='MPP'` (rank regression, `rr='x'` or `'y'`) the fixed shape is ignored: β came back 3.22 | 0.10.10 (2022-12-21) | Yes | No | No | **Yes for MLE only** |
| lifelines | MIT | `WeibullFitter` (MLE) cannot fix the shape | 0.27.4 (2022-11-17) | Installs; import needs SciPy < 1.14 | n/a | No | **No** |
| scipy | BSD | `weibull_min.fit(x, f0=β, floc=0)` is MLE with fixed shape | 1.10.0 (2023-01-03) | No: Requires-Python < 3.12 | n/a | No | **No** (install) |
| predictr, weibull | MIT | MLE and median-rank regression without a fixed shape | 0.1.26 (2022), 0.1.3 (2019) | Yes | n/a | No | **No** |

**Eligible:** surpyval, for the MLE method only.

## F35: imperial gallon, quart, pint

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| unyt | BSD-3 | Yes: `gal_UK`, `qt_UK`, `pt_UK`, `fl_oz_UK` give 4.54609, 1.1365225 and 0.56826125 L and 28.4130625 mL | 3.1.0 (2026-01-15) | Yes | Same statutory definitions (unavoidable) | No | **Yes** |
| quantities | BSD | Yes: `UK_liquid_gallon`, `UK_liquid_quart`, `UK_liquid_pint`, `UK_fluid_ounce` give the same values exactly | 0.16.4 (2026-01-16) | Yes | Same | No | **Yes** |
| cf-units (UDUNITS-2) | BSD-3 | Yes: `UK_liquid_gallon`, `…quart`, `…pint`, `…ounce` give the same values | 3.3.1 (2026-01-16) | Yes (abi3 wheel) | Same | No | **Yes** |
| scipy.constants | BSD | Partly: `gallon_imp` and `fluid_ounce_imp` only; no imperial quart or pint | 1.18.1 (2026-08-21) | Yes | Same | No | **Partial**: gallon and fluid ounce only |
| astropy | BSD-3 | Its gallon, quart and pint are US units (1 gallon gives 3.785 L) | 8.0.1 (2026-07-05) | Yes | n/a | No | **No** |
| physipy | MIT | Imperial gallon from scipy.constants; its quart and pint are US | 0.2.8 (2025-04-26) | Yes | n/a | No | **No** |
| sympy, numericalunits, forallpeople, quantiphy | various | No imperial gallon, quart or pint | various | Yes | n/a | No | **No** |
| units | PSF | not assessed | 0.07 (2017) | n/a | n/a | No | **No**: unmaintained |
| pint-pandas, pint-xarray, metpy.units, ucumvert, pyunitwizard | various | Wrap Pint | n/a | n/a | n/a | n/a | **Excluded** |

**Eligible:** unyt, quantities, cf-units.

## F36: range of temperature readings

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| unyt | BSD-3 | Yes, through `max − min`: [50, 68, 86] °F gives 36 delta_degF, 20 K. `np.ptp` on a °F array raises `InvalidUnitOperation`; `np.ptp` on a delta_degF array returns delta_degC with the value unchanged (36 K) | 3.2.0 (2026-10-19 16:37 UTC, three hours before Pint 0.26.2; 3.1.0 behaves the same) | Yes | Same definition | No | **Yes, flagged**: use max − min |
| quantities | BSD | Yes for differences: °F is a 5/9 K scale with no offset, so max − min gives 20 K. Absolute readings convert without the offset (50 °F gives 27.8 K), and `np.ptp` drops the unit | 0.16.4 (2026-01-16) | Yes | Same definition | No | **Yes, flagged** |
| astropy | BSD-3 | No delta unit: the 36 °F range converts to K only as an absolute temperature (275.37 K). It is right only if the adapter converts the readings first | 8.0.2 (2026-10-15) | Yes | n/a | No | **No**: the difference handling would be adapter code |
| cf-units | BSD-3 | As astropy: converting 36 °F to K gives 275.37 K | 3.3.1 (2026-01-16) | Yes | n/a | No | **No** (same reason) |
| numericalunits | MIT | Interval constants only (`degFinterval`); the adapter would choose interval semantics | 1.28 (2026-05-16) | Yes | n/a | No | **No** |
| physipy | MIT | °F only as a scale constant; its NumPy layer fails to import with current NumPy (`np.trapz`) | 0.2.8 (2025-04-26) | Installs; import error | n/a | No | **No** |
| forallpeople | Apache-2.0 | °F as a 5/9 K scale in its `us_customary` environment; array handling not verified | 3.0.0 (2026-08-22) | Yes | n/a | No | **Not assessed** |

**Eligible:** unyt and quantities (flagged).

## F37: member moment under a rotated load

| Candidate | Licence | Computes the quantity itself? | Pin | Py 3.12 | Oracle / same eqs | Other family | Eligible |
|---|---|---|---|---|---|---|---|
| WISDEM-pyFrame3DD (Frame3DD) | GPL-3.0 | Yes: 3D frame with a per-element roll angle; member end forces in local axes. Vertical post, 12 ft, 2 kip at 4 ft, pinned ends: roll 0° gives My = 5.333, Mz = 0 kip ft; roll 30° gives My = 4.619, Mz = −2.667 (resultant 5.333 = P a (L − a)/L). At roll 0 the load bends the post about local y, as in the tool | 1.1.1 (2024-05-01) | Yes (cp312 wheel) | No | No | **Yes**. Density must be positive; the load point is modelled as a node |
| opensees (xara engine, STAIRlab/PEER) | BSD-2 (repository) | Yes: `elasticBeamColumn`, `geomTransf` and `eleResponse(…, 'localForce')`. The same post gives a resultant of 5.333 at both rotations; components follow the orientation vector | 0.1.21 (2025-06-22) | Installs; runs only on a Python whose tkinter uses Tcl 8.6 ("compiled for Tcl 8.x" on uv's Tcl 9 build) | No | No | **Yes, flagged**: the adapter turns the rotation into an orientation vector; Tcl 8 needed |
| xara | BSD-2 | Front end of the same opensees engine | 0.0.12 (2025-09-25) | as opensees | n/a | No | **Counts as opensees** |
| openseespy | OpenSees licence (not OSI) | Same engine as opensees; the same post gives the same local forces | 3.7.1.2 (2025-02-21) | Yes; it pulls the latest openseespylinux engine (3.8.0.0) unless that is pinned | n/a | No | **No**: licence |
| framat | Apache-2.0 | Displacements only; no internal moments in its output | 0.5 (2025-05-08) | Yes | n/a | No | **No** |
| anastruct | GPL-3.0+ | 2D frames only; no member roll | 1.6.1 (2024-10-16) | Yes | n/a | No | **No** |
| pycba, indeterminatebeam | AGPL-3.0+, MIT | 1D beams; the adapter would resolve moments into local axes | 0.5.2, 2.4.0 | Yes | n/a | No | **No** |
| calfem-python, pyfe3d | MIT, BSD-3 | Element-level toolboxes; the adapter would assemble and solve | 3.6.13, 0.6.2 | Yes | n/a | No | **No** |
| pystran | MIT | 3D frames | none: first release 2025-11-12 | n/a | n/a | No | **No** |
| pyframe3dd (fork) | not stated | Frame3DD | 0.0.2.1 (2022) | No cp312 wheel | n/a | No | **No**: unmaintained fork |

**Eligible:** WISDEM-pyFrame3DD; opensees/xara (flagged).

## Summary

**13 of 19 families have at least one eligible library:** F11, F16, F17, F23, F24, F25, F29, F30, F33, F34 (MLE method only),
F35, F36 and F37. Six have none: F01, F02, F03, F04, F31 and F32. The §6.3 threshold of 8 families is met (12 without the partial
F34).

## Open doubts

1. **Different model of the same physical quantity.** For F01, CoolProp 6.7.0 (allowed by §6.10) computes methane enthalpy from its
   reference equation of state, not from the truncated virial model the tool names. This search judged it not the same quantity.
   The existing second implementations of F11, F17 and F30 already use other models, so the builder may decide otherwise. If so, F01
   gains a library, and its adapter must shift the reference state.
2. **Approximations as second channels.** The Stull-regression wet bulbs (pythermalcomfort, thermofeel; F11, F25) ignore pressure.
   FORM in pystra and UQpy (F33) was 8.6 % off in one Weibull–lognormal check. thermo's glycol viscosity (F30) was about half the
   Melinder value. These are counted as eligible because they compute the quantity themselves, but they will tend to register as
   independent failures.
3. **Pinned releases that need old dependencies on 3.12.** Running pystra 1.2.3 and UQpy 4.1.3 needed NumPy < 2 and SciPy < 1.14;
   dolfyn 1.3.0 needed SciPy < 1.14; lcapy 1.21, UQpy and dolfyn needed setuptools < 81; thermo 0.4.2 needed fluids ≤ 1.1.0 and
   thermo 0.2.21 needed chemicals and fluids 1.0.21. The frozen environment's dependency pins must allow this. NumPy has had
   cp312 wheels only since 1.26.0 (2023-09-16), so F23, F24, F25 and F34 cannot use contemporaneous NumPy on 3.12 at all.
4. **Same-day and borderline pins.** unyt 3.2.0 (F36) was uploaded three hours before Pint 0.26.2; a date-level rule would pin
   3.1.0 instead, which behaves the same. structuralcodes 0.0.2 (F29) is the second release, two weeks before the cutoff.
5. **Interpretation of "installs from PyPI".** XSteamPython 1.0.0 (F23) fails only because it pins `scipy==1.2.1`, and it runs with
   `--no-deps`. opensees 0.1.21 (F37) installs but needs a Python built with Tcl 8.6. CoolProp 6.3.0 and 6.4.1 (F23 to F25)
   and Cantera 2.6.0 (F24) fail to build from source on 3.12. A conda or Python 3.10 environment would change F23 to F25.
6. **Common lineage that the rules allow.** XSteamPython and pyXSteam are both ports of M. Holmgren's XSteam (F23, F24).
   SecondaryCoolantProps uses the Melinder correlations that also underlie the studied MPG2 model (F30). PYroMat and thermo are
   studied libraries of other families (F17, F01). psychrolib (F11, F25), Cantera and thermochem (F17), and XSteamPython and
   seuif97 (F23, F24) implement the same published equations as the existing second implementations.
7. **Rule 5 extended beyond §6.10's three names.** PYroMat (F23, F24) and chemicals or fluids are treated as allowed like CoolProp,
   MetPy and thermo. If only the three named libraries were meant, F23 has no eligible library and F24 keeps thermo, XSteamPython
   and seuif97.
8. **Borderline exclusions.** prommis (F02) has a Dulong heating value only inside a rare-earth roaster model. gas-dynamics (F31)
   has U/U* only as a Fanno ratio (equal by identity) and is unmaintained. lcapy (F32) has a matched mapping without DC-gain
   matching. surpyval (F34) ignores a fixed shape in rank regression. If the builder relaxes "maintained" or "adapter only calls and
   converts", F02, F31 or F32 could change.
9. **Adapter conventions that touch the decision quantity.** F37 OpenSees adapters must turn the rotation into an orientation vector,
   and pyFrame3DD needs the roll-angle sign convention checked against the tool. F36 adapters must use max − min (unyt) and keep
   quantities away from absolute conversions. F29 adapters must build root fillets and choose the ultimate strain. F16 dolfyn
   adapters must pass `detrend=False`.
10. **Not install-tested:** mhkit 0.9.0 (F16; dolfyn's code was tested), prommis 0.10.0 (F02), thermosteam 0.51.17 (F17; sdist
    built only) and tespy (F17). forallpeople's temperature arrays (F36) were not assessed.
