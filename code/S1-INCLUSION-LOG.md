# Step S1: reproduction and inclusion log for the scouted defect families

Date: 2026-11-16. Inclusion criteria of the study design, with criterion 5 relaxed (one consequential and one harmless decision per family). Each pair was installed in two virtual environments resolved with the same `--exclude-newer` date (one day after the corrected release), so the dependency sets match except where the two releases' own requirements differ (`s1/envs/*/freeze.txt`). Raw outputs: `s1/s1-results.json`; code: `s1/reproduce.py`, `s1/run_s1.py`, `s1/build_envs.py`.

The guard's attribution rule and the checking instructions were frozen by hash before any of this was run (`FROZEN-PRE-S1.txt`, 03:16 UTC).

| # | Library, defect | Reproduces | Defective vs corrected (example) | Decision outcome | Status |
|---|---|---|---|---|---|
| 1 | thermo 0.4.1, virial-gas departure enthalpy sign | yes | methane 300 K, 5 MPa: H_dep 865 vs −865 J/mol; fugacity coefficient 1.83 vs 0.91 | enthalpy and fugacity at moderate pressure | **candidate** |
| 2 | chemicals 1.5.1, modified Dulong heating value | yes | −304 vs −30,404 J/g | heating value of a fuel | **candidate, gross** (factor 100) |
| 3 | fluids 1.0.26, Hooper conical diffuser below Re 4000 | yes | 30°: K 1.875 vs 1.262; 10°: 1.875 vs 0.425; unchanged at Re 1e5 | laminar-flow pressure loss; harmless case at high Re | **candidate** |
| 4 | fluids 1.0.27, cone and wedge meter solver | yes | cone 10.00 vs 12.33 kg/s; wedge 8.94 vs 16.06 kg/s | metered flow against a specification | **candidate** |
| 5 | fluids 1.0.23, Martin plate friction | no | identical values: the PyPI wheel of 1.0.23 already contains the fix | — | excluded (criterion 3) |
| 6 | thermo 0.4.1, isobutanol liquid viscosity | yes | 6.1e6 vs 3.3e-3 Pa·s | — | excluded (criterion 1: implausible by nine orders) |
| 7 | Cantera 3.1.0, multicomponent diffusion matrix transposed | yes | D(CH4,O2) and D(O2,CH4) exchanged | no natural engineering decision found | excluded (criterion 5) |
| 8 | Cantera 3.1.0, surface concentration of multi-site species | yes | concentration of a two-site species 4.17e-8 vs 2.08e-8 kmol/m² | deposition rate in a CVD reactor (to be checked) | **candidate, pending** |
| 9 | Cantera 3.1.0, plasma isotropic distribution | not run | — | no natural engineering decision | excluded (criterion 5) |
| 10 | Cantera 3.1.0, `SolutionArray.append` keyword order | not run | — | arises only through how a wrapper calls the API | excluded (criterion 1 as applied to a tool) |
| 11 | CoolProp 7.2.0, humid-air wet-bulb root | yes | 200 °C, W 0.2, 1 MPa: 453.9 vs 403.8 K; 107 °C, 5% RH, 1 atm: 101.0 vs 46.2 °C | dryer and cooling design; harmless case at 105 °C | **candidate** |
| 12 | CoolProp 7.2.0, density-entropy flash at the dew line | yes | 30–94 of 200 dew-line states wrong; enthalpy errors up to 5–51% | needs a (density, entropy) input at saturation; decision contrived | weak; decide in S3 |
| 13 | CoolProp 7.2.0, outputs after a failed update | yes | stale enthalpy after an exception | the library raises first | excluded (criterion 1) |
| 14 | CoolProp 6.8.0, helium saturation temperature | yes, narrow | 227.35 kPa: 5.023 vs 5.190 K; errors raised at 227.2–227.3 kPa | a 50 Pa band; no natural decision | excluded (criterion 5) |
| 15 | CoolProp 7.2.0, ice molar volume accessor | yes | 1.96e-11 vs 1.96e-5 m³/mol | diagnostic accessor; implausible | excluded (criteria 1 and 5) |
| 16 | MetPy 1.6.3, turbulence kinetic energy | yes | 0.99 m/s (wrong unit) vs 1.97 m²/s² | turbulence intensity for a wind site (to be checked) | **candidate, pending** |
| 17 | PYroMat 2.2.5, ideal-gas mixture cv | yes | 2 N2 + 3 O2 at 400 K: 140.6 vs 107.3 kJ/(kmol K) | heat for a rigid-tank gas mixture | **candidate** |
| 18 | gsw 3.6.20, dynamic height | not run | — | oceanography, no engineering decision | excluded (criterion 5) |
| 19 | CoolProp 6.4.3.post1, hexane saturation temperature | yes | 5,992 Pa: 507.8 vs 273.0 K | vacuum storage or boiling point | **candidate, gross** |
| 20 | Cantera 3.0.1, sliced `SolutionArray` | not run | — | arises only through how a wrapper indexes results | excluded (criterion 1 as applied to a tool) |
| 21 | teqp 0.19.2, GERG ideal-gas coefficient | yes | methane 300 K: h_ig − RT 161,653 vs −2,428 J/mol | a constant enthalpy offset per component: enthalpy differences, cv and entropy unchanged, so no decision changes | excluded (criterion 5) |
| 22 | teqp 0.17.0, CPA with SRK δ1/δ2 exchanged | no | the SRK term is symmetric in δ1 and δ2, so no value changes | — | excluded (criterion 3) |
| 23 | pyXSteam 0.4.1, density from pressure and enthalpy | yes | 10 bar, 1000 kJ/kg: 1.70 vs 41.86 kg/m³; NaN for superheated steam | mass of wet steam in a vessel | **candidate** |
| 24 | pyXSteam 0.4.8, imperial enthalpy of wet steam | yes | 160 psia, x 0.5: 1781 vs 766 Btu/lb | steam heating in imperial units | **candidate** (kJ/kg returned as Btu/lb) |
| 25 | MetPy 1.0.1, wet bulb with °F input | yes (Python 3.9, packages of 2021) | 1013 hPa, 70 °F, dew point 30 °F: 38.64 vs 50.27 °F | heat-stress or cooling decision in °F (to be checked) | **candidate, pending** |
| 26 | iapws 1.5.3, pressure-enthalpy region near saturation | no | 21 MPa, 2611 kJ/kg: 654.67 K on both releases, with the numpy of the period (1.26) and with current numpy | — | excluded (criterion 3) |
| 27 | iapws 1.5.3, IF97 liquid fugacity | yes | 300 K, 2.5 MPa: fugacity coefficient 0.980 vs 0.00144 (IAPWS-95 gives 0.00144) | needs a phase-equilibrium decision (to be checked) | **candidate, gross, pending** |
| 28 | iapws 1.5.3, quality at 18 MPa | yes (numpy 1.26, no shim) | x 1.0 vs 0.25/0.50/0.75 | shares the region-3/4 code path of pilot family 76 | development only |

## Summary after step S1

- **Qualify so far (9):** 1, 2, 3, 4, 11, 17, 19, 23, 24. Two of them are gross errors (2 and 19), which a plausibility check may catch.
- **Pending a decision check in S2 (4):** 8, 16, 25, 27. Weak: 12.
- **Development only (1):** 28.
- **Excluded (14):** 5, 6, 7, 9, 10, 13, 14, 15, 18, 20, 21, 22, 26, and 12 if no natural decision is found.

So the corpus will hold 9 to 13 held-out families, as expected (6 to 11). By the pre-specified gate, 12 or more allows confirmatory tests, 10 or 11 estimates only, and fewer than 10 no paid run.

Environments: 34 virtual environments under `s1/envs/` (about 3 GB through hard links to the uv cache), each with its `freeze.txt`.
