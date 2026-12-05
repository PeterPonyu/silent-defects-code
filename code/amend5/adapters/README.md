# Independent library adapters

All 33 assignments across 14 families have an importable adapter and produced at least one finite result through their assigned worker. The validation set contains 382 requests, including unsupported outputs, invalid inputs, and examples with known answers. Every request received an `ok` worker reply. An `ok` reply can contain `null` for an unavailable property. There are no whole-library exclusions.

Each file defines `second(name, a)` and returns `values` keyed according to its family specification. The returned `note` gives conventions and the reason for an unavailable output. The worker exposes numeric values and raw keys, and can rename keys according to its interface. Each table row below represents one installed version. Different methods and reference states can give different numerical answers even when the dimensions agree.

## F01 · Methane

At 340 K and 150 kPa, the adapter returned all eleven properties. A separate low-pressure check used 350 K and 1 kPa. Inputs are kelvin and pascals. Energies are J/mol, entropy is J/(mol K), volume is m³/mol, fugacity is Pa, and Z and the fugacity coefficient are dimensionless.

| Library | Library calls and coverage |
|---|---|
| CoolProp 6.7.0 | `AbstractState("HEOS", "Methane")`, `update`, molar enthalpy, entropy, Gibbs energy, density, residual molar properties, compressibility and fugacity methods. At 340 K, Z was 0.998450. The backend uses the full Setzmann–Wagner methane equation, including its own ideal-gas part. It has no Pitzer–Curl truncated-virial backend. The adapter references H and S to the ideal gas at 298.15 K and 101325 Pa, then uses G = H − TS and U = H − PV. Departures are relative to the ideal gas at the same T and P. |

## F11 · Humid air

The neutral state was 296.15 K, 100 kPa, and 50% RH. All nine output names were requested. Additional cases used dry air and a pressure, humidity ratio, and dew point that cannot determine dry-bulb temperature. Inputs and outputs use K, Pa, fractional RH, kg water/kg dry air, J/kg dry air, m³/kg dry air, and J/(kg dry air K). The state pairs below are the two inputs in addition to pressure.

| Library | Library calls, supported inputs and unavailable outputs |
|---|---|
| PsychroLib 2.5.0 | SI `GetHumRatioFrom*`, `GetTDryBulbFromEnthalpyAndHumRatio`, `GetRelHumFromHumRatio`, dew- and wet-bulb functions, `GetMoistAirEnthalpy`, and `GetMoistAirVolume`. Accepts T with R, W, Tdp, Twb, or H, and H with W or Tdp. Computed properties include all except cp. H uses dry air and liquid water at 0 °C as reference. Its minimum humidity ratio gives a finite limiting dew point at zero RH. |
| MetPy 1.7.1 | `metpy.calc` humidity, dew-point, psychrometric vapor-pressure, density, moist heat-capacity, and `wet_bulb_temperature` functions. Accepts T with R, W, Tdp or Twb. The wet-bulb inversion uses the library's psychrometer relation. V and cp convert the moist-air mass basis to dry air. No psychrometric enthalpy function. |
| pythermalcomfort 4.0.2 | `utilities.psy_ta_rh`, `hr_to_rh`, and `enthalpy_air` handle T with R or W. Returns W, R, Tdp, Twb, and H where determined. H is referenced to dry air and liquid water at 0 °C. Twb uses the pressure-independent Stull regression. No V or cp. |
| thermofeel 2.2.0 | `calculate_relative_humidity_percent`, `calculate_dew_point_from_relative_humidity`, and `calculate_wbt` handle T with R or Tdp. These functions use pressure-independent approximations. They provide R, Tdp and Twb. W, H, V and cp are unavailable. |

Each module can also return an already supplied property for a determinate state. Unsupported inversions and redundant W/Tdp pairs return an explanation. The psychrometric reference in the specification is *ASHRAE Handbook—Fundamentals* (2017), chapter 1.

## F16 · Wind record

The real worker received a temporary F16 capsule containing a synthetic four-sample record with u = [1, 2, 3, 4], v = [1, 1, 1, 1] and w = [0, 2, 0, 2] m/s. The known means are 2.5, 1, and 1 m/s. The population variances are 1.25, 0, and 1 (m/s)², giving TKE 1.125 m²/s². Both workers also received an unknown ID. Production record access is exclusively through the worker-injected `load_record`. Finite TKE replies include `units["turbulence_kinetic_energy"]` with `J/kg` from parmesan and `m2 s-2` from DOLfYN.

| Library | Library calls and coverage |
|---|---|
| parmesan 2.1.1 | `turbulence.turbulence_kinetic_energy_per_unit_mass` on parmesan quantities returned 1.125 J/kg. Its adapter reports the nine component statistics as unavailable because the assigned turbulence library has no statistics routine for a record. |
| dolfyn 1.3.0 | `VelBinner.mean`, `std`, `calc_tke(detrend=False)`, and `Velocity.tke` over one ensemble. The DOLfYN dataset builder supplies the library's labeled velocity array. Returns means and population SDs in m/s, each component's sample count, and TKE in m²/s². Its variance output uses float32. |

## F17 · Ideal-gas mixtures

Tested 0.8 kmol N₂ plus 0.2 kmol O₂ at 350 K and 1 bar, doubling both amounts, and CO₂/H₂O, CH₄/Ar, CO₂/He, and unknown-species inputs. Doubling the amount doubled the available extensive properties and preserved molecular weight and the available heat-capacity ratio. Inputs are K, bar, and kmol. Totals are kJ/K for cp, cv, and s and kJ for h and e. Molar mass is kg/kmol, and gam is dimensionless.

| Library | Library calls, reference states and unavailable outputs |
|---|---|
| cantera 3.1.0 | `Species.list_from_file` and `Solution(thermo="ideal-gas")` with `TPX`, `cp_mole`, `cv_mole`, `enthalpy_mole`, `int_energy_mole`, `entropy_mole` and `mean_molecular_weight`. All seven outputs. Species use GRI-Mech 3.0 where available, then Cantera's bundled NASA gas tables. Standard enthalpies include formation enthalpy, absolute entropies use the species reference pressure and ideal mixing. |
| CoolProp 6.8.0 | HEOS `AbstractState`, `cp0molar`, `hmolar` and `smolar` less their residuals at ideal-gas density, and `molar_mass`. Returns cp, h, s, and mw. H and S retain CoolProp's fluid reference zeros and ideal mixing convention. No ideal-only CV, U or ratio accessor was available in this release. Ambiguous species formulas or missing binary interaction data can prevent evaluation. |
| thermo 0.4.2 | `ChemicalConstantsPackage.from_IDs`, `IdealGas.Cp`, `Cv`, `H_reactive`, `U_reactive`, `S_reactive`, `Cp_Cv_ratio` and `MW`. All seven outputs. Uses the package's ideal heat-capacity correlations, gas formation enthalpies and tabulated absolute standard entropies at 298.15 K and 101325 Pa. S includes the pressure and ideal-mixing contributions. |
| thermochem 0.9.0 | Bundled `burcat.Elementdb` gas-phase species, `Mixture.cp_`, `Mixture.mm` and the component `Element.ho` values weighted by their kmol amounts. Returns cp, h, and mw. H uses the Burcat polynomial constants. This API lacks cv, e, gam, and a mixed-gas entropy with pressure and mixing terms. Gas-phase formula matches prefer an exact entry or the reference-element entry. CH₄ uses the tabulated RRHO entry. No online JANAF lookup. |
| thermosteam 0.51.17 | `Thermo`, gas-phase `Stream`, `C`, `Hnet`, `S` and `MW`. The amount is one hour of kmol/h throughput, so the corresponding hour of its extensive properties has the requested units. The standard reference is 298.15 K and 101325 Pa. Hnet includes heats of formation. S uses the library's absolute pure-species values and its own `IdealEntropyModel` mixing expression. No Stream accessor for cv, e, or gam. |

## F23 and F24 · Water and steam

Each worker checked all 32 named steam functions. Ordinary inputs used 2 bar, 160 °C, 2820 kJ/kg, 7.3 kJ/(kg K), and quality 0.35, as applicable. Quality inversions used 1500 kJ/kg or 4.1 kJ/(kg K) inside the dome. Separate checks exercised single-phase quality, negative pressure, and an input quality of 1.1. At 2 bar the pressure-saturation temperature is about 120.2 °C (248.4 °F).

F23 returns bar, °C, kJ/kg, kJ/(kg K), kg/m³, m³/kg and m/s. F24 converts the same quantities to psia, °F, Btu/lb, Btu/(lb °F), lb/ft³, ft³/lb and ft/s using the International Table Btu. Quality is a mass fraction. Single-phase quality is unavailable. Every adapter receives the steam function as its `name`.

| Assignment | Library calls and coverage at the test states |
|---|---|
| F23 · PYroMat 2.0.12 | `mp.H2O.h/d/e/s`, `T_h/T_s(quality=True)`, `hs/ds/ss`, `Ts` and `ps`. Returned 30/32. Speed of sound (`w_pt`, `w_ph`) is unavailable. Uses the installed multiparameter water equation and its own temperature and pressure limits. |
| F24 · PYroMat 2.1.10 | Same `mp.H2O` property, saturation and inversion functions with FLS unit conversions. Returned 30/32. The two sound-speed functions are unavailable. Both PYroMat releases use the multiparameter water equation rather than the industrial IF97 equations. |
| F24 · thermo 0.2.21 | `FlashPureVLS.flash` with `IAPWS95Liquid`, `IAPWS95Gas`, and thermo's bundled water constants. Reads `H_mass`, `S_mass`, `U_mass`, `rho_mass`, `speed_of_sound_mass`, T, P and VF. Returned 32/32. Uses IAPWS-95 with its triple-point reference. Wet-region sound speed, when returned, uses the library's bulk mixing rule. |
| F24 · XSteamPython 1.0.2 | Calls the case-mapped IF97 functions such as `h_pT`, `T_ph`, `Psat_T`, `hV_p`, and `w_ph` in the library's SI mode (kPa, °C). Density is the reciprocal of its specific volume. Returned 32/32. Its unavailable-state sentinel maps to None. Its wet-region speed of sound is unavailable. |
| F24 · seuif97 1.2.0 | `pt`, `ph`, `ps`, `px`, and `tx` use property IDs and the region indicator. Saturated endpoints are library states at quality 0 or 1. Returned 32/32. Two-phase density and sound speed retain the package's native property conventions, including its phase-weighted density. |

## F25 · Wet-bulb temperature

Inputs of 23 °C dry bulb, 13 °C dew point and 100 kPa were repeated as 73.4 °F, 55.4 °F and 1000 hPa. Each adapter returned the same value for its two representations. A separate run used 90 kPa and kelvin inputs. An unknown pressure unit returned None. Each finite result includes `units["wet_bulb_temperature"] = "degC"`, matching its numeric value in °C.

| Library | Library calls and limitations |
|---|---|
| PsychroLib 2.5.0 | `GetTWetBulbFromTDewPoint` in SI mode uses the actual pressure in Pa. Returned 16.718 °C at 100 kPa. |
| pythermalcomfort 1.7.0 | `psychrometrics.p_sat` at dry bulb and dew point supplies the vapor-pressure ratio for RH, then `t_wb` gives 16.8 °C. The Stull regression has no pressure input and the library rounds its result to 0.1 °C. |
| thermofeel 1.0.4 | `calculate_relative_humidity_percent` with both temperatures in K, then `calculate_wbt` with dry bulb in °C. Returned 16.760 °C. Its Stull regression uses standard-pressure conditions. |

## F29 and F30 · Section and coolant properties

| Assignment | Library calls, units, checks and limitations |
|---|---|
| F29 · structuralcodes 0.0.2 | The library's `_create_I_section` constructs the filleted profile. `SurfaceGeometry`, `CompoundGeometry` and `ElasticPlastic` feed `GenericSection` with the Marin integrator. `calculate_bending_strength` solves zero axial force about each axis. Geometry is in mm and stress in MPa. Positive capacities are returned in kN m. A 180 × 100 mm section, 7 mm flanges, 5 mm web and 300 MPa yield with zero fillet gave 46.6635 and 10.81125 kN m. Also exercised 6 mm fillets, a full panel and incomplete panel data. A panel has equal tensile and compressive strengths and its modulus sets the initial slope. A long perfectly plastic plateau ending at strain 5 approximates full yielding. |
| F30 · SecondaryCoolantProps 1.4 | `PropyleneGlycol` and `EthyleneGlycol` with mass fraction and °C, then `viscosity`, `density`, `specific_heat`, `conductivity` and `prandtl`. All five outputs in Pa s, kg/m³, J/(kg K), W/(m K) and dimensionless units. Uses the pressure-independent Melinder correlations and each solution's liquid temperature limits. Both glycols were tested at 25% by mass and 298.15 K. |
| F30 · thermo 0.6.0 | Liquid-phase `Mixture` with water and glycol mass fractions, temperature in K and pressure in Pa. `mul/rhol/Cpl/kl/Prl` returned the five SI properties for each glycol at 25% mass, 298.15 K and 120 kPa. Uses thermo's native liquid mixing rules, which differ from Melinder. |

## F33 and F34 · Reliability

| Assignment | Library calls, units, checks and limitations |
|---|---|
| F33 · Pystra 1.2.3 | `StochasticModel`, `Normal`, `Lognormal`, `Weibull`, `LimitState`, `Form.run`, and `getFailure` for independent stress and strength. The limit state is strength minus stress. Lognormal and Weibull parameters use Pystra's direct-parameter mode. All three families are supported. The result is a dimensionless first-order reliability estimate. |
| F33 · UQpy 4.1.3 | `Normal`, `Lognormal`, `GeneralizedExtreme`, `RunModel` and `FORM`. Positive Weibull is the reflection of UQpy's type-III generalized extreme-value variable, using c = 1/β, loc = −α, scale = α/β. The in-memory limit state restores its sign. All three families are supported. The result is a dimensionless first-order reliability estimate. |
| F34 · surpyval 0.10.10 | `Weibull.fit(how="MLE")` optionally accepts `fixed={"beta": ...}`. RRX/RRY use `how="MPP"`, `rr="x"/"y"`, and library `heuristic="Median"`, corresponding to (i − 0.3)/(n + 0.4). Scale has the data's unit and shape is dimensionless. For times [5, 7, 11, 14, 19] the MLE at fixed β = 2 gave α = 12.26377. The installed MPP method ignores a fixed shape. For either fixed-shape rank regression the adapter returns the specified β and None for α. |

Both F33 libraries returned 0.244037 for independent normal stress N(35, 4²) and strength N(40, 6²), as obtained from the normal difference distribution. Reversing the two distributions gave 0.755963 and identical Weibull or lognormal marginals gave 0.5. The FORM approximation can differ from direct numerical integration for nonlinear transformed limit states.

## F35 and F36 · Units

Each F35 worker converted the four default imperial units, explicitly named US gallons and fluid ounces, cm³, m³ and SI-prefixed litres. The statutory UK gallon is 4.54609 L and a UK fluid ounce is 0.0284130625 L. Unknown names return None. All F36 workers handled kelvin, Celsius, Fahrenheit and Rankine, and returned None for an unknown scale. For [32, 50, 68] °F or °R, the swing is 20 K.

| Assignment | Library calls and conventions |
|---|---|
| F35 · unyt 3.1.0 | `Unit` and `unyt_quantity.to_value`, with registered UK/US volume names. Unqualified gallon, quart, pint and fluid ounce select the imperial definition. |
| F35 · quantities 0.16.4 | UK/US liquid units and regional fluid ounces, library SI prefixes applied to `liter`, and cubic length quantities. The unit ratio uses `.simplified` to convert the numeric magnitude to the requested unit. |
| F35 · cf-units 3.3.1 | `Unit.convert` against UDUNITS regional names such as `UK_liquid_gallon`. Native US conversion constants have slightly less precision than the statutory definitions, e.g. 3.785412 L per US gallon. |
| F36 · unyt 3.2.0 | `unyt_array.to("K")`, then maximum minus minimum in kelvin. Rankine uses its registered symbol R. |
| F36 · quantities 0.16.4 | `Quantity.max/min` in the reported unit, then `.rescale(K)` on the difference. Absolute temperature offsets cancel before the interval conversion. |

## F37 · Frame analysis

Both models use ft and kip, a 3D elastic post with end translations pinned, a single torsion restraint, and no self-weight. A 12 ft post with 3 kip at 5 ft has the hand-calculated resultant 3 × 5 × 7 / 12 = 8.75 kip ft. Both workers reproduced it at rotations 0°, 30°, 90°, and −30°. Positive 30° gave My = 7.57772 and Mz = −4.375 kip ft. Loads applied directly to either pin gave zero bending. A reversed load reversed the signed components.

| Library | Library calls and convention |
|---|---|
| WISDEM-pyFrame3DD 1.1.1 | `NodeData`, `ReactionData`, `ElementData`, `StaticLoadCase.changePointLoads`, `Frame.run`, and local `ElementEndForces.Myy/Mzz`. Frame3DD member roll is in degrees. My and Mz are the lower element's local end moments at the load point. |
| opensees 0.1.21 | `opensees.openseespy.Model.eval` builds a linear geometric transformation and `elasticBeamColumn` elements, runs a static analysis, and reads `eleResponse 1 localForce`. Local x points up global +Y, local z initially points along global +Z, and rotation follows the right-hand rule about local x. |

## Worker checks

Tests used each interpreter in `env/lib/assignments.json` with `-I -B harness/version_worker.py --family Fxx --version adapters/Fxx/<library>.py`. F16 also received `--capsule` pointing at the temporary synthetic loader above. Checking the serialized replies exercised library imports, blocklisted dependency handling, key translation, native solvers, unavailable-property reports, and each worker's per-call time limit. The examples describe coverage on these inputs, not an error bound over the full operating range.
