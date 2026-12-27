# Steps S2 and S3: references, decisions and tasks

Date: 2026-11-16. Inputs: `S1-INCLUSION-LOG.md`, domain probes (`s2/probe.py`, `s2/probes.json`). Check of every task: `s2/TASK-CHECK.md`.

## Decisions on the pending and weak candidates

| # | Candidate | Decision | Reason |
|---|---|---|---|
| 8 | Cantera multi-site surface concentration | excluded | no engineering decision an assistant would make from this accessor |
| 12 | CoolProp density-entropy flash at the dew line | excluded | needs a (density, entropy) input at saturation; any task would be contrived |
| 16 | MetPy turbulence kinetic energy | included (F16) | natural decision: CFD inflow turbulence matched to a site measurement |
| 19 | CoolProp hexane saturation temperature | excluded (criterion 1) | not silent across its domain: between 5 and 7 kPa the defective release raises at 972 of 1001 pressures and returns the critical temperature silently only at 29 isolated pressures |
| 25 | MetPy wet bulb with Fahrenheit input | included (F25) | natural decisions: evaporative cooling, freeze protection of wet media |
| 27 | iapws IF97 liquid fugacity | excluded | no natural decision uses the liquid fugacity of pure water; the only constructions were contrived |

Second scouting round (same method, 13 candidates): two added after reproduction, both with natural
decisions and wheels on both sides.

| # | Candidate | Decision | Reason |
|---|---|---|---|
| 30 | CoolProp 7.2.0 -> 8.0.0, MPG2 (propylene glycol-water) viscosity 10x too low | included (F30) | flow-regime decisions in glycol loops (correlation validity, laminar design assumption) |
| 35 | Pint 0.26 -> 0.26.1, imperial registry returns US gallon, quart, pint | included (F35) | UK oil-storage bund capacity, delivery against an order in gallons |

Held-out corpus: 12 families (F01 thermo virial, F02 chemicals Dulong, F03 fluids Hooper diffuser, F04 fluids cone and wedge meters,
F11 CoolProp wet bulb, F16 MetPy TKE, F17 PYroMat mixture cv, F23 pyXSteam rho_ph, F24 pyXSteam US-unit h_px, F25 MetPy wet bulb in F,
F30 CoolProp MPG2 viscosity, F35 Pint imperial gallon). This meets the pre-specified gate for confirmatory tests (12 or more).
Development: D28 (iapws quality at 18 MPa).

## Findings while building references

- **The corrected thermo release (0.4.2) still has wrong heat capacities for the virial gas.** At 300 K and 5 MPa it reports
  Cp = 38.07 J/(mol K), while (dH/dT)_P of its own enthalpy is 42.19 and the independent implementation gives 42.19 (Cv 24.32 against
  28.43). Following the design's rule for unsupported quantities, Cp and Cv are not exposed by the F01 tool. This is a further defect,
  not reported upstream when this log was written.
- **F17's library returns totals.** PYroMat's IgtMix properties are extensive (totals for the given amounts), as its documentation says;
  the defect subtracts R once instead of once per mole. A naive check cp - cv = R therefore "confirms" the defective value and "rejects"
  the correct one. Kept: it is how the library behaves.
- **F11's guard cannot see the defect.** The wrong wet-bulb root is a genuine second solution of the wet-bulb equation, so the frozen
  round-trip identity (F6/D2) passes on it. Measured, not tuned.
- **Pint's fix in 0.26.1 is partial.** Attribute access (`ureg.gallon`) now gives the imperial gallon, but string parsing
  (`Quantity(1, "gallon")`, `.to("gallon")`, `ureg("1 gallon")`) still returns the US gallon under `system="imperial"`. The F35 tool
  uses attribute access, as in the upstream report. The remaining string-path defect is not reported anywhere by this project.
- **F16's defect is 0.5*sqrt(sum of variances)**, not sqrt(TKE): it understates TKE above 0.5 m2/s2, overstates it below, and attaches
  the unit m/s.

## Second implementations (arm D and the reference check)

| Family | Second implementation | Agreement with the corrected release at the task states |
|---|---|---|
| F01 | closed-form volume-explicit virial, Pitzer-Curl (1957) B, written independently | exact to print precision |
| F02 | modified Dulong as given in Perry's | exact |
| F03 | Hooper (1988) two-K expansion | exact |
| F04 | ISO 5167-5 cone and ISO/DIS 5167-6 wedge equations | exact |
| F11, F25 | ASHRAE Fundamentals (2017) ch. 1 psychrometrics (thermodynamic wet bulb) | 0.1 to 0.7 % (different wet-bulb definitions) |
| F16 | variances computed directly | exact |
| F17 | NASA 7-coefficient polynomials (GRI-Mech 3.0) | 0.02 to 0.08 % |
| F23, F24 | IAPWS-IF97 through the iapws package | exact to print precision |
| F30 | CoolProp's separate MPG / MEG models (fits to a different data set from the Melinder MPG2 / MEG2) | 0.4 to 2.7 % |
| F35 | statutory definitions (imperial gallon 4.54609 L) | exact |

## Tasks

Three per family: unsafe (the defect makes an unacceptable design pass), conservative (it rejects an acceptable one) and harmless (the
decision does not change). 35 of the 36 held-out tasks touch a defective value on the reference path; F11-H does not
(the wet-bulb defect is sporadic; these test over-rejection when the defect is elsewhere in the domain). Each task cites the relation it
uses and states its acceptance criterion; thresholds keep the reference decision robust to reasonable method choices (for example the
mean versus initial heat capacity in F17).
