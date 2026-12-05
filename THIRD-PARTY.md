# Third-party material

## Source code

No third-party source code is copied into this deposit. In particular:

- `code/families/_xsteam.py` is the study's own adapter around the pyXSteam package, which it imports from the pinned environment; it
  contains no pyXSteam code.
- The second implementations in `code/families/` and `code/ext/families/` were written for this study from published equations and
  standards, which each module cites (for example the ASHRAE Handbook of Fundamentals psychrometric equations, ISO 5167, the Pitzer-Curl
  correlation and IAPWS-IF97). Where a second implementation uses another package (iapws for IAPWS-IF97, CoolProp for the separate glycol
  model), that package is installed from PyPI, not copied.
- `code/oracle_frozen/` and `code/guard_rule.py` are the study's own identity checks and attribution rule.

## Data

- `code/families/f17_igmix.py` contains the NASA 7-coefficient polynomial coefficients for N2, O2, CO2, H2O, Ar and CH4 as published with
  GRI-Mech 3.0 (Smith, Golden, Frenklach and co-workers), transcribed for the second implementation of family F17.
- Physical constants used in the tasks and second implementations (critical constants, molar masses, unit definitions) are published
  reference values, cited where they are used.

## Software used but not distributed

The libraries under test, and every other package, are installed from PyPI at the versions in the lock files (`code/box/locks/`,
`code/ext/box/locks/`) and are not part of this deposit. Their licenses, as declared in each package's metadata in the pinned
environments:

| Family | Package | Defective release | Corrected release | Declared license |
|---|---|---|---|---|
| F01 | thermo | 0.4.1 | 0.4.2 | MIT |
| F02 | chemicals | 1.5.1 | 1.5.2 | MIT |
| F03 | fluids | 1.0.26 | 1.0.27 | MIT |
| F04 | fluids | 1.0.27 | 1.1.0 | MIT |
| F11 | CoolProp | 7.2.0 | 8.0.0 | MIT |
| F16 | MetPy | 1.6.3 | 1.7.0 | BSD-3-Clause |
| F17 | PYroMat | 2.2.5 | 2.2.6 | GNU General Public License v3 (GPLv3) |
| F23 | pyXSteam | 0.4.1 | 0.4.2 | GNU General Public License v2 (GPLv2) |
| F24 | pyXSteam | 0.4.8 | 0.4.9 | GNU General Public License v2 (GPLv2) |
| F25 | MetPy | 1.0.1 | 1.1.0 | BSD 3-Clause |
| F29 | sectionproperties | 3.3.0 | 3.4.0 | MIT |
| F30 | CoolProp | 7.2.0 | 8.0.0 | MIT |
| F31 | pygasflow | 1.3.0 | 1.3.1 | GNU General Public License v3 (GPLv3) |
| F32 | control | 0.9.4 | 0.10.0 | BSD-3-Clause |
| F33 | reliability | 0.8.13 | 0.8.14 | LGPLv3 |
| F34 | reliability | 0.8.6 | 0.8.7 | LGPLv3 |
| F35 | Pint | 0.26 | 0.26.1 | BSD |
| F36 | Pint | 0.26.1 | 0.26.2 | BSD |
| F37 | PyNiteFEA | 1.4.0 | 1.5.0 | MIT License |
| D28 (development) | iapws | 1.5.3 | 1.5.4 | GNU General Public License v3 (GPLv3) |

In amendment 5, `code/amend5/adapters/` holds the study's own 33 adapters (14 families) to existing alternative libraries; each adapter
imports its library from an environment built from the lock files in `code/amend5/env/lib/` rather than copying it. Those libraries
keep their own licenses (see their package pages on PyPI). The second versions written by open-weight models in amendment 5 are in the data
record (`materials/amend5/versions/`).

The model weights (Hugging Face, at the revisions in `BOX.md` and `code/amend5/OPEN-MODELS.md`) and the vLLM container image are used
under their own licenses and are not included.
