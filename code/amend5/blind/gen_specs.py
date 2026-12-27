"""Render the 19 blind implementation specifications (Markdown + specs.json) from one data source."""
import json
import re
import sys
from pathlib import Path

OUT = Path(sys.argv[1])

SIGNATURE = "def second(name: str, a: dict) -> dict"
RETURNS = (
    'Returns `{"values": {<output name>: <float or None>, ...}}`, optionally with `"note": <str>`; None, with the '
    "reason in `note`, for an output that cannot be computed (e.g. outside the method's validity range). "
    'Ranges marked "assumed" are not from the description: outside them, compute if the method applies. '
    'When the specification leaves an output’s unit to the implementation, include the unit of each finite value '
    'as a string in a top-level `units` dictionary under the same raw key used in `values`.'
)
DELIVERABLE = "One Python module defining `second`, using only allowed libraries, with no network access at run time."

ASHRAE = ("ASHRAE. 2017 ASHRAE Handbook – Fundamentals, chapter 1: Psychrometrics. Atlanta, GA: "
          "American Society of Heating, Refrigerating and Air-Conditioning Engineers; 2017.")
IF97 = ("Wagner W, Cooper JR, Dittmann A, Kijima J, Kretzschmar H-J, Kruse A, et al. The IAPWS industrial "
        "formulation 1997 for the thermodynamic properties of water and steam. J Eng Gas Turbines Power "
        "2000;122(1):150–84. https://doi.org/10.1115/1.483186")
STEAM_FUNCS = ("h_pt, h_ps, h_px, h_tx, rho_pt, rho_ph, rho_ps, v_pt, v_ph, v_ps, s_pt, s_ph, u_pt, u_ph, "
               "t_ph, t_ps, x_ph, x_ps, w_pt, w_ph, tsat_p, psat_t, hL_p, hV_p, hL_t, hV_t, vL_p, vV_p, "
               "rhoL_p, rhoV_p, sL_p, sV_p")


def steam(family, tool, system, units, rng, extra_out_note):
    return dict(
        tools=[tool],
        purpose=f"One IAPWS-IF97 steam-table function (a property of water or steam), in {system} units.",
        name_rule=(f"`name` is the steam-table function name (the `function` argument of `{tool}`), one of: "
                   f"{STEAM_FUNCS}."),
        a_rule=("`a` is `{\"arg1\": ..., \"arg2\": ...}` (`arg2` absent for one-argument functions); a `function` "
                "entry, if present, repeats `name`."),
        function_notes=[
            "Naming (description): <property>_<inputs>; arguments follow the letters after the underscore; L and V: "
            "saturated liquid and vapour; tsat, psat: saturation temperature and pressure.",
            "Output key: `name` (the description names no key).",
        ],
        inputs=[
            (["arg1"], "value of the variable named by the first letter after the underscore", "see Units",
             "IF97 validity (method): " + rng),
            (["arg2"], "value of the variable named by the second letter", "see Units", "as arg1"),
        ],
        input_notes=[f"Units (description): {units} tsat, psat and L/V variants take their base property's unit."],
        outputs=[
            (["<name>"], "the property named before the underscore", "see Units",
             "IF97 reference state (saturated liquid at the triple point: zero internal energy and entropy)"),
        ],
        output_notes=[
            "x_ph, x_ps outside the two-phase region: not defined by the description (\"x in -\"); quality exists only "
            "for two-phase states, so return None there with a note.",
        ] + extra_out_note,
        method=dict(name="IAPWS Industrial Formulation 1997 for water and steam.", references=[IF97], notes=[]),
        excluded=["pyXSteam"],
    )


F = {}

F["F01"] = dict(
    tools=["methane_virial_properties"],
    purpose=("Properties of methane gas from the virial equation of state truncated after the second virial "
             "coefficient (Pitzer–Curl B; critical temperature 190.564 K, critical pressure 4.599 MPa, acentric "
             "factor 0.008) and an ideal-gas heat-capacity polynomial."),
    name_rule='`name` is `"methane_virial_properties"`.',
    a_rule="`a` maps `T`, `P` and `outputs` to values.",
    function_notes=[
        "Return exactly the outputs named in `outputs`; if it is absent (no default stated), return all eleven "
        "(choice of this specification).",
    ],
    inputs=[
        (["T"], "temperature", "K", "above 0; gas phase, about 150 to 1000 K (assumed)"),
        (["P"], "pressure", "Pa", "above 0; up to about 5 MPa (assumed)"),
        (["outputs"], "names of the outputs to return", "-", "any subset of the output names below"),
    ],
    input_notes=[],
    outputs=[
        (["H", "G", "U"], "molar enthalpy, Gibbs energy, internal energy", "J/mol", "see below the table"),
        (["S"], "molar entropy", "J/(mol K)", "see below the table"),
        (["V"], "molar volume", "m3/mol", "-"),
        (["Z", "phi"], "compressibility factor; fugacity coefficient", "-", "-"),
        (["fugacity"], "fugacity", "Pa", "-"),
        (["H_dep", "S_dep", "G_dep"], "enthalpy, entropy and Gibbs-energy departures", "J/mol; S_dep J/(mol K)",
         "real gas minus ideal gas at the same T and P (description)"),
    ],
    output_notes=[
        "As stated by the description: \"H, S, G and U are relative to the ideal gas at 298.15 K and 101325 Pa.\" "
        "Not stated: whether G and U follow from the relative H and S by thermodynamic identities or are each zero "
        "at the reference state; state the convention in `note`.",
    ],
    method=dict(
        name="Pitzer–Curl correlation for the second virial coefficient; virial equation of state truncated after B.",
        references=["Pitzer KS, Curl RF. The volumetric and thermodynamic properties of fluids. III. Empirical equation "
                    "for the second virial coefficient. J Am Chem Soc 1957;79(10):2369–70. "
                    "https://doi.org/10.1021/ja01567a007"],
        notes=[
            "Not fixed by the description: the heat-capacity polynomial (\"an ideal-gas heat-capacity polynomial\") "
            "and whether the virial series is truncated in pressure or in density; name both choices in `note`.",
        ],
    ),
    excluded=["thermo", "chemicals", "fluids"],
)

F["F02"] = dict(
    tools=["heating_value_modified_dulong"],
    purpose=("Higher heating value (HHV) of a solid fuel from its dry-basis ultimate analysis by the modified "
             "Dulong equation."),
    name_rule='`name` is `"heating_value_modified_dulong"`.',
    a_rule="`a` maps `C`, `H`, `O`, `S`, `N` and `Ash` (mass fractions, dry basis) to values.",
    function_notes=[
        "The description limits validity to an oxygen content \"of at most about 10 % by mass\". This specification "
        "applies the limit at an oxygen fraction of 0.10: above it, return None for HHV with a note.",
    ],
    inputs=[
        (["C"], "mass fraction of carbon, dry basis", "kg/kg", "0 to 1 (description)"),
        (["H"], "mass fraction of hydrogen, dry basis", "kg/kg", "0 to 1 (description)"),
        (["O"], "mass fraction of oxygen, dry basis", "kg/kg", "0 to 1; method valid up to about 0.10 (description)"),
        (["S"], "mass fraction of sulfur, dry basis", "kg/kg", "0 to 1 (description)"),
        (["N"], "mass fraction of nitrogen, dry basis", "kg/kg", "0 to 1 (description)"),
        (["Ash"], "mass fraction of ash, dry basis", "kg/kg", "0 to 1 (description); the six fractions sum to about 1 (assumed)"),
    ],
    input_notes=[],
    outputs=[
        (["HHV"], "higher heating value", "J/g", "heat-of-combustion sign: negative for heat released (description)"),
    ],
    output_notes=[],
    method=dict(
        name=("Dulong equation for the higher heating value of coal from its ultimate analysis (the description "
              "calls it the modified Dulong equation)."),
        references=["Green DW, Southard MZ, editors. Perry's chemical engineers' handbook. 9th ed. New York: "
                    "McGraw-Hill Education; 2019."],
        notes=[],
    ),
    excluded=["thermo", "chemicals", "fluids"],
)

F["F03"] = dict(
    tools=["diffuser_loss_coefficient"],
    purpose=("Loss coefficient K of a conical diffuser (gradual expansion from diameter Di1 to Di2 with total "
             "included angle `angle`) by one of six named methods."),
    name_rule='`name` is `"diffuser_loss_coefficient"`.',
    a_rule="`a` maps `Di1`, `Di2`, `angle`, `method` and, where given, `Re` and `fd` to values.",
    function_notes=[
        "Hooper needs Re; the description says \"some methods need the Darcy friction factor fd\" without naming "
        "them. If the chosen method needs Re or fd and it is absent, return None with a note.",
    ],
    inputs=[
        (["Di1"], "upstream (inlet) inside diameter", "m", "above 0 (assumed)"),
        (["Di2"], "downstream (outlet) inside diameter", "m", "above Di1, an expansion (assumed)"),
        (["angle"], "total included angle of the cone", "degrees", "above 0, up to 180 (assumed)"),
        (["method"], "loss correlation", "-", "\"Rennels\", \"Crane\", \"Miller\", \"Swamee\", \"Idelchik\" or \"Hooper\" (description)"),
        (["Re"], "Reynolds number in the upstream pipe (needed by Hooper)", "-", "above 0 (assumed)"),
        (["fd"], "Darcy friction factor (optional)", "-", "0.005 to 0.1 (assumed)"),
    ],
    input_notes=[],
    outputs=[
        (["K"], "loss coefficient of the diffuser", "-",
         "referenced to the velocity head in the upstream (smaller) pipe (description)"),
    ],
    output_notes=[],
    method=dict(
        name="Two-K method for loss coefficients of pipe fittings and diffusers (method \"Hooper\").",
        references=["Hooper WB. Calculate head loss caused by change in pipe size. Chem Eng 1988;95(16):89–92."],
        notes=[
            "methods.json gives no reference for the other five methods; each is the conical-diffuser loss "
            "correlation of the named source. Public sources added by this specification: "
            "Rennels: Rennels DC, Hudson HM. Pipe flow: a practical and comprehensive guide. Hoboken, NJ: Wiley; 2012. "
            "Crane: Crane Co. Flow of fluids through valves, fittings, and pipe. Technical Paper No. 410. "
            "Stamford, CT: Crane Co.; 2009. "
            "Miller: Miller DS. Internal flow systems. 2nd ed. Cranfield: BHRA; 1990. "
            "Swamee: Swamee PK, Sharma AK. Design of water supply pipe networks. Hoboken, NJ: Wiley; 2008. "
            "Idelchik: Idelchik IE. Handbook of hydraulic resistance. 3rd ed. New York: Begell House; 1996.",
        ],
    ),
    excluded=["thermo", "chemicals", "fluids"],
)

F["F04"] = dict(
    tools=["dp_meter_mass_flow"],
    purpose=("Mass flow rate through a differential-pressure flow meter (meter equation with the chosen meter type's "
             "discharge coefficient and expansibility)."),
    name_rule='`name` is `"dp_meter_mass_flow"`.',
    a_rule="`a` maps the inputs below to values (`k`, `epsilon_specified`, `taps` optional).",
    function_notes=[
        "If neither k nor epsilon_specified is given, return None.",
        "meter_type values are not enumerated (the description names orifices, nozzles, Venturi tubes, cone and "
        "wedge meters); identify the meter by case-insensitive keyword, and return None with a note if no meter "
        "and variant covered under Method is identified.",
    ],
    inputs=[
        (["meter_type"], "type of meter", "-", "not enumerated by the description"),
        (["D"], "upstream pipe inside diameter", "m", "above 0 (assumed)"),
        (["D2"], "orifice or throat diameter; cone diameter (cone meters); open height below the wedge (wedge "
                 "meters)", "m", "between 0 and D (assumed)"),
        (["P1"], "upstream static pressure, absolute", "Pa", "above P2 (assumed)"),
        (["P2"], "downstream static pressure at the meter tap, absolute", "Pa", "above 0 (assumed)"),
        (["rho"], "fluid density at P1", "kg/m3", "above 0 (assumed)"),
        (["mu"], "fluid dynamic viscosity", "Pa s", "above 0 (assumed)"),
        (["k"], "isentropic exponent (gases)", "-", "above 1 (assumed)"),
        (["epsilon_specified"], "expansibility factor used instead of k (1 for liquids)", "-", "above 0, up to 1 (assumed)"),
        (["taps"], "pressure-tap arrangement (orifices only)", "-", "\"corner\", \"flange\", \"D\" or \"D/2\" (description)"),
    ],
    input_notes=["Inputs must also lie within the limits of use of the applicable ISO 5167 part (method)."],
    outputs=[
        (["m"], "mass flow rate", "kg/s", "as stated by the description: \"Returns m in kg/s\"; no sign convention stated"),
    ],
    output_notes=[],
    method=dict(
        name="International-standard equations for cone and wedge flowmeters.",
        references=[
            "International Organization for Standardization. ISO 5167-5:2016. Measurement of fluid flow by means of "
            "pressure differential devices inserted in circular cross-section conduits running full – Part 5: "
            "Cone meters. Geneva: ISO; 2016.",
            "International Organization for Standardization. ISO/DIS 5167-6. Measurement of fluid flow by means of "
            "pressure differential devices inserted in circular cross-section conduits running full – Part 6: "
            "Wedge meters. Draft International Standard. Geneva: ISO; 2017. Published as ISO 5167-6:2019 and revised "
            "as ISO 5167-6:2022.",
        ],
        notes=[
            "Orifices, nozzles, Venturi tubes (no reference in methods.json; public sources added here, edition not "
            "named by the description): ISO 5167-2, -3, -4 (2003; revised 2022), with ISO 5167-1.",
        ],
    ),
    excluded=["thermo", "chemicals", "fluids"],
)

F["F11"] = dict(
    tools=["humid_air_property"],
    purpose=("One psychrometric property of humid air from exactly three input properties, one of which is the "
             "pressure P, in SI units."),
    name_rule='`name` is `"humid_air_property"`.',
    a_rule="`a` maps `output`, `name1`, `value1`, `name2`, `value2`, `name3` and `value3` to values.",
    function_notes=[
        "Output key: the requested output name, i.e. the value of `output` (the description calls it the output name).",
        "If the three inputs do not fix a unique state, return None with a note.",
    ],
    inputs=[
        (["output"], "property to return", "-", "T, P, R, W, Tdp, Twb, H, V or cp (description)"),
        (["name1", "name2", "name3"], "names of the three inputs", "-",
         "distinct names from T, P, R, W, Tdp, Twb, H; one must be P (description)"),
        (["value1", "value2", "value3"], "values of the three inputs",
         "SI: T, Tdp, Twb in K; P in Pa; R 0 to 1; W in kg water per kg dry air; H in J per kg dry air",
         "R 0 to 1 (description); T 173.15 to 473.15 K with Tdp and Twb not above T, P 10 kPa to 1 MPa, W at least 0 (assumed)"),
    ],
    input_notes=[],
    outputs=[
        (["<value of output>"], "the requested property",
         "K for T, Tdp, Twb; Pa for P; - for R (0 to 1); kg water per kg dry air for W; J per kg dry air for H; "
         "m3 per kg dry air for V; J per kg dry air per K for cp",
         "per kg of dry air where stated (description); for H see below"),
    ],
    output_notes=[
        "For H, as stated by the description: \"H enthalpy (J per kg dry air)\"; the description does not state the "
        "reference state at which H is zero. State the reference used in `note`.",
    ],
    method=dict(name="Psychrometric relations for moist air.", references=[ASHRAE], notes=[]),
    excluded=["CoolProp"],
)

F["F16"] = dict(
    tools=["wind_record_statistics", "turbulence_kinetic_energy"],
    purpose=("Statistics of each wind component (mean, population standard deviation, number of samples), and the "
             "turbulence kinetic energy, of a stored 10-minute, 10 Hz sonic-anemometer record."),
    name_rule='`name` is `"wind_record_statistics"` or `"turbulence_kinetic_energy"` (two tools).',
    a_rule="`a` is `{\"record\": <record identifier>}`.",
    function_notes=[
        "Record access is not defined by the description (\"a stored 10-minute sonic-anemometer record (10 Hz)\"). "
        "The module reads records only through a module-level function `load_record(record)` that returns the "
        "record's u, v and w series (m/s) as three equal-length sequences; the integrator supplies its body. If the "
        "record cannot be loaded, return None for every output with a note.",
        "Output keys: the statistics keys below are chosen by this specification (the description names no keys); "
        "the TKE key is the tool name.",
    ],
    inputs=[
        (["record"], "record identifier", "-", "identifier of a stored record (description); format not stated"),
    ],
    input_notes=[],
    outputs=[
        (["u_mean", "v_mean", "w_mean"], "wind_record_statistics: mean of u, v and w over the record", "m/s",
         "components as stored in the record; the description fixes no axis or sign convention"),
        (["u_std", "v_std", "w_std"], "wind_record_statistics: standard deviation of u, v and w, population definition (description)", "m/s", "-"),
        (["u_n", "v_n", "w_n"], "wind_record_statistics: number of samples of u, v and w", "- (count, returned as float)", "-"),
        (["turbulence_kinetic_energy"], "turbulence_kinetic_energy: turbulence kinetic energy, perturbations taken about the record mean (description)",
         "as stated by the description: \"Returns the value with the unit the library attaches to it.\"",
         "no unit is fixed by the description; state the unit of the returned value in `note`"),
    ],
    output_notes=[],
    method=dict(
        name="Turbulence kinetic energy from velocity variances.",
        references=["Stull RB. An introduction to boundary layer meteorology. Dordrecht: Kluwer Academic Publishers; 1988."],
        notes=["The statistics are the arithmetic mean, the population standard deviation and the sample count of "
               "each component (description; no further reference)."],
    ),
    excluded=["MetPy"],
)

F["F17"] = dict(
    tools=["ideal_gas_mixture_properties"],
    purpose=("Ideal-gas mixture properties for amounts of each component in kmol: totals of cp, cv, e, h and s for "
             "the amounts given, plus the intensive gam (cp/cv) and mw."),
    name_rule='`name` is `"ideal_gas_mixture_properties"`.',
    a_rule="`a` maps `composition`, `T`, `p` (optional) and `outputs` to values.",
    function_notes=[
        "Return exactly the outputs named in `outputs`; if it is absent (no default stated), return all seven "
        "(choice of this specification).",
        "Components are named by chemical formula as in the description's example; match them case-insensitively "
        "to the reference's species, and return None with a note for an unknown species.",
    ],
    inputs=[
        (["composition"], "amount of each component, e.g. {\"N2\": 2, \"O2\": 3} (description)", "kmol",
         "each at least 0, total above 0 (assumed)"),
        (["T"], "temperature", "K", "within each component's polynomial range in the reference, about 200 to 3500 K (assumed)"),
        (["p"], "pressure; matters only for s (description)", "bar", "above 0 (assumed); default 1.01325 (description)"),
        (["outputs"], "names of the outputs to return", "-", "any subset of cp, cv, e, h, s, gam, mw"),
    ],
    input_notes=[],
    outputs=[
        (["cp"], "heat capacity at constant pressure, total for the amounts given", "kJ/K", "extensive (description)"),
        (["cv"], "heat capacity at constant volume, total", "kJ/K", "extensive (description)"),
        (["e"], "internal energy, total", "kJ", "extensive (description); zero not stated"),
        (["h"], "enthalpy, total", "kJ", "extensive (description); zero not stated"),
        (["s"], "entropy, total", "kJ/K", "extensive (description); zero, standard pressure and mixing term not stated"),
        (["gam"], "ratio cp/cv", "-", "intensive (description)"),
        (["mw"], "molar mass of the mixture", "kg/kmol", "intensive (description)"),
    ],
    output_notes=[
        "As stated by the description: \"properties are TOTALS for the amounts given\". Not stated: the zeros of e, "
        "h and s, the standard-state pressure, and whether s includes the entropy of mixing; state the conventions "
        "in `note`.",
    ],
    method=dict(
        name="NASA polynomials for ideal-gas thermodynamic properties.",
        references=["Smith GP, Golden DM, Frenklach M, Moriarty NW, Eiteneer B, Goldenberg M, et al. GRI-Mech 3.0; "
                    "1999. http://combustion.berkeley.edu/gri-mech/"],
        notes=["The reference provides the NASA-polynomial data for its species."],
    ),
    excluded=["pyromat"],
)

F["F23"] = steam(
    "F23", "steam_table", "MKS",
    "p bar, t °C, h and u kJ/kg, s kJ/(kg °C), rho kg/m3, v m3/kg, x -, w m/s (w: speed of sound in "
    "IF97 notation);",
    "p above 0; t 0 to 800 °C at p up to 1000 bar, 800 to 2000 °C at p up to 500 bar; saturation "
    "functions 0 °C to the critical point (373.946 °C, 220.64 bar); x 0 to 1",
    [],
)

F["F24"] = steam(
    "F24", "steam_table_us", "FLS (US customary)",
    "p psia, t °F, h and u Btu/lb, s Btu/(lb °F), rho lb/ft3, v ft3/lb, x -, w ft/s (w: speed of sound "
    "in IF97 notation); as stated by the description, \"h in Btu/lb\", without saying which Btu (e.g. "
    "International Table): name it in `note`;",
    "p above 0; t 32 to 1472 °F at p up to 14503.8 psia, 1472 to 3632 °F at p up to 7251.9 psia; "
    "saturation functions 32 °F to the critical point (705.10 °F, 3200.1 psia); x 0 to 1",
    [],
)

F["F25"] = dict(
    tools=["wet_bulb_temperature"],
    purpose=("Wet-bulb temperature from pressure, air (dry-bulb) temperature and dew-point temperature, each given "
             "with its unit."),
    name_rule='`name` is `"wet_bulb_temperature"`.',
    a_rule="`a` maps `pressure`, `pressure_unit`, `temperature`, `dewpoint` and `temperature_unit` to values.",
    function_notes=[
        "Output key: `\"wet_bulb_temperature\"` (the tool name; the description names no key).",
        "Unit strings are not enumerated by the description; accept common names and symbols of pressure and "
        "temperature units, and return None with a note for a unit that cannot be interpreted.",
    ],
    inputs=[
        (["pressure"], "air pressure", "pressure_unit", "equivalent of 10 to 110 kPa (assumed)"),
        (["pressure_unit"], "unit of pressure", "-", "not enumerated by the description"),
        (["temperature"], "air (dry-bulb) temperature", "temperature_unit", "equivalent of -50 to +50 °C (assumed)"),
        (["dewpoint"], "dew-point temperature", "temperature_unit", "not above temperature (assumed)"),
        (["temperature_unit"], "unit of temperature and dewpoint (description)", "-", "not enumerated by the description"),
    ],
    input_notes=[],
    outputs=[
        (["wet_bulb_temperature"], "wet-bulb temperature",
         "as stated by the description: \"the result is returned with the unit the library attaches\"",
         "no unit is fixed by the description; state the unit of the returned value in `note`"),
    ],
    output_notes=[],
    method=dict(name="Psychrometric relations for moist air.", references=[ASHRAE], notes=[]),
    excluded=["MetPy"],
)

F["F29"] = dict(
    tools=["section_plastic_moment"],
    purpose=("Plastic moment capacity of a steel I-section about its horizontal and vertical axes, optionally with a "
             "rectangular panel of a second material fixed centrally on its top flange (composite action assumed)."),
    name_rule='`name` is `"section_plastic_moment"`.',
    a_rule=("`a` maps `d`, `b`, `t_f`, `t_w`, `r`, `fy_steel` and, optionally, `panel_depth`, `panel_width`, "
            "`panel_strength`, `panel_modulus` to values."),
    function_notes=[
        "Omit all four panel inputs for a bare steel section (description); if only some are given, return None "
        "with a note.",
    ],
    inputs=[
        (["d"], "steel depth", "mm", "greater than twice t_f (assumed)"),
        (["b"], "flange width", "mm", "greater than t_w plus twice r (assumed)"),
        (["t_f"], "flange thickness", "mm", "above 0 (assumed)"),
        (["t_w"], "web thickness", "mm", "above 0 (assumed)"),
        (["r"], "root radius", "mm", "at least 0 (assumed)"),
        (["fy_steel"], "steel yield strength", "MPa", "200 to 700 (assumed)"),
        (["panel_depth"], "panel depth (optional)", "mm", "above 0 (assumed)"),
        (["panel_width"], "panel width (optional)", "mm", "above 0 (assumed)"),
        (["panel_strength"], "panel material strength (optional)", "MPa", "above 0 (assumed)"),
        (["panel_modulus"], "panel elastic modulus (optional)", "MPa", "above 0 (assumed)"),
    ],
    input_notes=[],
    outputs=[
        (["mp_xx"], "plastic moment capacity about the horizontal axis", "kN m", "capacity; no sign convention stated by the description"),
        (["mp_yy"], "plastic moment capacity about the vertical axis", "kN m", "capacity; no sign convention stated by the description"),
    ],
    output_notes=[
        "As stated by the description: \"panel material strength, MPa\" and \"composite action assumed\". It does not "
        "say whether the panel strength applies in tension as well as in compression, or how panel_modulus enters "
        "a plastic capacity. State the assumptions used in `note`.",
    ],
    method=dict(
        name="Plastic section analysis from first principles.",
        references=[],
        notes=["methods.json gives no reference. In words: the fully plastic capacity of the (composite) section, "
               "with every part at its material strength, about the plastic neutral axis parallel to the named axis. "
               "The organisation's tool uses finite-element section analysis; any accurate integration of the stated "
               "geometry, root fillets included, is acceptable."],
    ),
    excluded=["sectionproperties", "concreteproperties"],
)

F["F30"] = dict(
    tools=["secondary_coolant_property"],
    purpose=("One property of a water-glycol secondary coolant (MPG2 propylene glycol-water or MEG2 ethylene "
             "glycol-water, Melinder correlations) at a given glycol mass fraction, temperature and pressure."),
    name_rule='`name` is `"secondary_coolant_property"`.',
    a_rule="`a` maps `output`, `fluid`, `mass_fraction`, `T` and `P` to values.",
    function_notes=[
        "Output key: the requested output name, i.e. the value of `output`.",
    ],
    inputs=[
        (["output"], "property to return", "-", "V, D, C, L or PRANDTL (description)"),
        (["fluid"], "coolant: MPG2 propylene glycol-water, MEG2 ethylene glycol-water", "-", "\"MPG2\" or \"MEG2\" (description)"),
        (["mass_fraction"], "glycol mass fraction", "kg/kg", "0 to 0.6 (description)"),
        (["T"], "temperature", "K", "liquid range: above the solution's freezing point, up to 373.15 K (assumed)"),
        (["P"], "pressure", "Pa", "100 kPa to 1 MPa (assumed)"),
    ],
    input_notes=[],
    outputs=[
        (["V"], "dynamic viscosity", "Pa s", "-"),
        (["D"], "density", "kg/m3", "-"),
        (["C"], "specific heat", "J/(kg K)", "-"),
        (["L"], "thermal conductivity", "W/(m K)", "-"),
        (["PRANDTL"], "Prandtl number", "-", "-"),
    ],
    output_notes=[],
    method=dict(
        name=("Correlations for the properties of aqueous secondary working fluids (methods.json names propylene "
              "glycol; the same source covers the ethylene glycol fluid MEG2)."),
        references=["Melinder Å. Properties of secondary working fluids (secondary refrigerants or coolants, heat "
                    "transfer fluids) for indirect systems. 2nd ed. Paris: International Institute of Refrigeration; 2010."],
        notes=[],
    ),
    excluded=["CoolProp"],
)

F["F31"] = dict(
    tools=["isentropic_flow_ratios"],
    purpose=("Isentropic flow ratios of a perfect gas at a given Mach number: static-to-stagnation pressure, "
             "temperature and density ratios, and area and velocity ratios to sonic conditions."),
    name_rule='`name` is `"isentropic_flow_ratios"`.',
    a_rule="`a` maps `mach` and `gamma` to values.",
    function_notes=[],
    inputs=[
        (["mach"], "Mach number", "-", "at least 0 (assumed)"),
        (["gamma"], "ratio of specific heats", "-", "above 1 (assumed)"),
    ],
    input_notes=[],
    outputs=[
        (["pressure_ratio"], "P/P0", "-", "stagnation reference (description)"),
        (["temperature_ratio"], "T/T0", "-", "stagnation reference (description)"),
        (["density_ratio"], "rho/rho0", "-", "stagnation reference (description)"),
        (["critical_area_ratio"], "A/A*", "-", "sonic reference (description); unbounded at mach 0, so None there"),
        (["critical_velocity_ratio"], "U/U*", "-", "sonic reference; U* is the critical speed of sound a* (description)"),
    ],
    output_notes=[],
    method=dict(
        name="Isentropic relations of a perfect gas.",
        references=["Anderson JD. Modern compressible flow: with historical perspective. 3rd ed. New York: McGraw-Hill; 2003."],
        notes=[],
    ),
    excluded=["pygasflow"],
)

F["F32"] = dict(
    tools=["discretize_transfer_function"],
    purpose=("Discretise a continuous single-input single-output transfer function for a given sample time and "
             "method, and return the discrete coefficients and DC gain."),
    name_rule='`name` is `"discretize_transfer_function"`.',
    a_rule="`a` maps `num`, `den`, `Ts` and `method` to values.",
    function_notes=[
        "method: the description does not list accepted values. Implement matched pole-zero discretisation, which "
        "methods.json names, and recognise it from a string that names it (for example one containing \"matched\"); "
        "other methods of the same reference may be added. For an unrecognised method, return None with a note.",
        "Output keys: b0, b1, ... and a0, a1, ... (description); `dc_gain` for the DC gain (chosen by this "
        "specification; the description names no key).",
    ],
    inputs=[
        (["num"], "numerator coefficients in s, highest power first", "-", "real; degree not above that of den (assumed)"),
        (["den"], "denominator coefficients in s, highest power first", "-", "real; leading coefficient not 0 (assumed)"),
        (["Ts"], "sample time", "s", "above 0 (assumed)"),
        (["method"], "discretisation method", "-", "not enumerated by the description"),
    ],
    input_notes=[],
    outputs=[
        (["b0, b1, ..."], "discrete numerator coefficients", "-", "descending powers of z (description)"),
        (["a0, a1, ..."], "discrete denominator coefficients", "-", "descending powers of z (description)"),
        (["dc_gain"], "DC gain of the discrete system", "-", "None when the discrete system has no finite DC gain"),
    ],
    output_notes=[
        "As stated by the description: \"Returns the discrete numerator coefficients b0, b1, ... and denominator "
        "coefficients a0, a1, ... (descending powers of z)\". It does not state how the coefficients are normalised "
        "(for example whether a0 is 1) or whether the numerator is padded to the denominator's length. State the "
        "convention used in `note`.",
    ],
    method=dict(
        name="Matched pole-zero discretisation of a continuous transfer function.",
        references=["Franklin GF, Powell JD, Workman ML. Digital control of dynamic systems. 3rd ed. Menlo Park, CA: "
                    "Addison-Wesley; 1998."],
        notes=["Follow the reference's definition of the method, including its treatment of zeros at infinity and "
               "of gain matching."],
    ),
    excluded=["control (python-control)"],
)

F["F33"] = dict(
    tools=["stress_strength_failure_probability"],
    purpose=("Probability of failure P(stress > strength) by stress-strength interference, with stress and strength "
             "each given by a distribution family and two parameters."),
    name_rule='`name` is `"stress_strength_failure_probability"`.',
    a_rule="`a` maps `stress` and `strength` to distributions.",
    function_notes=[
        "The description says only that each distribution \"is given by its family and two parameters\". This "
        "specification reads each as a mapping with key `family` (\"normal\", \"lognormal\" or \"weibull\") and the "
        "two parameters under the description's names: mu and sigma (normal; for lognormal, of the underlying "
        "normal), or alpha (scale) and beta (shape) for weibull.",
        "Output key: the tool name (the description names no key).",
    ],
    inputs=[
        (["stress"], "stress distribution", "same unit as strength (unit not stated)", "sigma, alpha, beta above 0 (assumed)"),
        (["strength"], "strength distribution", "same unit as stress (unit not stated)", "sigma, alpha, beta above 0 (assumed)"),
    ],
    input_notes=[],
    outputs=[
        (["stress_strength_failure_probability"], "probability of failure P(stress > strength) (description)", "-", "0 to 1"),
    ],
    output_notes=[],
    method=dict(
        name="Stress-strength interference by numerical integration.",
        references=["O'Connor PDT, Kleyner A. Practical reliability engineering. 5th ed. Chichester: Wiley; 2012."],
        notes=[],
    ),
    excluded=["reliability"],
)

F["F34"] = dict(
    tools=["fit_weibull_2p"],
    purpose=("Fit a two-parameter Weibull distribution to complete failure-time data by median-rank regression or "
             "maximum likelihood, optionally with the shape fixed."),
    name_rule='`name` is `"fit_weibull_2p"`.',
    a_rule="`a` maps `failures`, `method` and, optionally, `force_beta` to values.",
    function_notes=["With force_beta given, fit only alpha and return beta equal to force_beta."],
    inputs=[
        (["failures"], "complete (uncensored) failure times", "any time unit", "all above 0; at least 2 values (assumed)"),
        (["method"], "\"RRX\" median-rank regression on X, \"RRY\" median-rank regression on Y, \"MLE\" maximum likelihood", "-",
         "one of the three (description)"),
        (["force_beta"], "fixed shape (optional)", "-", "above 0 (assumed)"),
    ],
    input_notes=[],
    outputs=[
        (["alpha"], "scale parameter", "same unit as the data (description)", "-"),
        (["beta"], "shape parameter", "-", "-"),
    ],
    output_notes=[],
    method=dict(
        name="Weibull analysis by rank regression; for \"MLE\", maximum-likelihood estimation for complete data.",
        references=["Abernethy RB. The new Weibull handbook. 5th ed. North Palm Beach, FL: R.B. Abernethy; 2006."],
        notes=["X and Y are the axes of the Weibull probability plot as defined in the reference. The description "
               "does not state which median-rank formula (exact or approximate) is used; name the one used in `note`."],
    ),
    excluded=["reliability"],
)

F["F35"] = dict(
    tools=["convert_volume"],
    purpose=("Convert a volume between units, where gallon, quart, pint and fluid_ounce denote the UK imperial "
             "units."),
    name_rule='`name` is `"convert_volume"`.',
    a_rule="`a` maps `value`, `from_unit` and `to_unit` to values.",
    function_notes=[
        "Output key: the tool name (the description says only \"Returns the converted value\").",
        "Unit names are not enumerated by the description. It uses Pint-style names; gallon, quart, pint and "
        "fluid_ounce must be read as imperial units. Accept at least SI volume units (cubic metre, litre, with "
        "common prefixes), these four, and US customary units where the name marks them as such; return None with "
        "a note for a name that cannot be interpreted.",
    ],
    inputs=[
        (["value"], "the volume to convert", "from_unit", "finite real (assumed)"),
        (["from_unit"], "unit of value", "-", "not enumerated by the description"),
        (["to_unit"], "unit to convert to", "-", "not enumerated by the description"),
    ],
    input_notes=[],
    outputs=[
        (["convert_volume"], "value expressed in to_unit", "to_unit", "-"),
    ],
    output_notes=[],
    method=dict(
        name="Statutory definitions of imperial and US units of volume.",
        references=["Weights and Measures Act 1985. London: Her Majesty's Stationery Office; 1985."],
        notes=[],
    ),
    excluded=["pint"],
)

F["F36"] = dict(
    tools=["temperature_swing"],
    purpose=("Temperature swing (peak-to-peak range) of a series of temperature readings, returned in kelvin. "
             "Give the readings and their unit."),
    name_rule='`name` is `"temperature_swing"`.',
    a_rule="`a` maps `readings` (a sequence of numbers) and `unit` to values.",
    function_notes=[
        "Output key: the tool name (the description names no key).",
        "Unit names are not enumerated by the description; accept the usual names and symbols for kelvin, degree "
        "Celsius, degree Fahrenheit and degree Rankine, and return None with a note otherwise.",
    ],
    inputs=[
        (["readings"], "temperature readings", "unit", "at least one reading, none below absolute zero (assumed)"),
        (["unit"], "unit of the readings", "-", "not enumerated by the description"),
    ],
    input_notes=[],
    outputs=[
        (["temperature_swing"], "temperature swing (peak-to-peak range) of the readings, returned in kelvin",
         "kelvin", "as stated by the description"),
    ],
    output_notes=[],
    method=dict(
        name="Arithmetic on temperature quantities.",
        references=[],
        notes=["methods.json gives no reference."],
    ),
    excluded=["pint"],
)

F["F37"] = dict(
    tools=["post_bending_moments"],
    purpose=("Bending moments at the load point of a vertical post pinned at both ends under a horizontal point "
             "load in the global Z direction, about the member's local y and z axes, with the member rotated about "
             "its own axis."),
    name_rule='`name` is `"post_bending_moments"`.',
    a_rule="`a` maps `height`, `load`, `load_height` and `rotation` to values.",
    function_notes=[
        "Output keys `My`, `Mz` and `M_resultant` are chosen by this specification (the description names no keys).",
    ],
    inputs=[
        (["height"], "post height", "ft", "above 0 (assumed)"),
        (["load"], "horizontal load in the global Z direction", "kip", "any real (assumed)"),
        (["load_height"], "height of the load above the base", "ft", "0 to height (assumed)"),
        (["rotation"], "member rotation about its own axis", "degrees", "any real (assumed)"),
    ],
    input_notes=[],
    outputs=[
        (["My"], "bending moment about the member's local y axis at the load point", "kip ft", "see below"),
        (["Mz"], "bending moment about the member's local z axis at the load point", "kip ft", "see below"),
        (["M_resultant"], "resultant of the two moments (description)", "kip ft", "see below"),
    ],
    output_notes=[
        "As stated by the description: \"rotation turns the member about its own axis (degrees; at 0 the load bends "
        "the post about its local y axis)\". It does not fix the positive sense of rotation, the local axes beyond "
        "this, or the sign convention of the moments. State the conventions used in `note`.",
    ],
    method=dict(
        name="Statics of beams.",
        references=[],
        notes=["methods.json gives no reference. In words: statics of a member pinned at both ends under a "
               "transverse point load, with the moment at the load point resolved into the member's local axes."],
    ),
    excluded=["PyNiteFEA"],
)


def cell(s):
    return s.replace("|", "/")


def names_md(names):
    return ", ".join(f"`{n}`" for n in names)


def excluded_text(ex):
    if len(ex) == 1:
        return ex[0]
    return ", ".join(ex[:-1]) + " and " + ex[-1]


def render_md(fam, d):
    lines = [f"# {fam}: {', '.join(d['tools'])}", ""]
    lines += [f"**1. Purpose.** {d['purpose']}", ""]
    lines += [f"**2. Function to implement.** `{SIGNATURE}`", ""]
    for b in [d["name_rule"], d["a_rule"], RETURNS] + d["function_notes"]:
        lines.append(f"- {b}")
    lines += ["", "**3. Inputs.**", "", "| Name | Meaning | Unit | Valid range |", "|---|---|---|---|"]
    for names, meaning, unit, rng in d["inputs"]:
        lines.append(f"| {names_md(names)} | {cell(meaning)} | {cell(unit)} | {cell(rng)} |")
    lines.append("")
    for n in d["input_notes"]:
        lines += [n, ""]
    lines += ["**4. Outputs.**", "", "| Name | Meaning | Unit | Sign or reference convention |", "|---|---|---|---|"]
    for names, meaning, unit, conv in d["outputs"]:
        lines.append(f"| {names_md(names)} | {cell(meaning)} | {cell(unit)} | {cell(conv)} |")
    lines.append("")
    for n in d["output_notes"]:
        lines += [n, ""]
    m = d["method"]
    lines += [f"**5. Method.** {m['name']}", ""]
    for r in m["references"]:
        lines.append(f"- Reference: {r}")
    for n in m["notes"]:
        lines.append(f"- {n}")
    if m["references"] or m["notes"]:
        lines.append("")
    lines += [f"**6. Allowed libraries.** Any Python library except {excluded_text(d['excluded'])}.", ""]
    lines += [f"**7. Deliverable.** {DELIVERABLE}", ""]
    return "\n".join(lines)


def to_json(fam, d):
    m = d["method"]
    return {
        "family": fam,
        "tools": d["tools"],
        "purpose": d["purpose"],
        "function": {
            "signature": SIGNATURE,
            "name": d["name_rule"],
            "a": d["a_rule"],
            "returns": RETURNS,
            "notes": d["function_notes"],
        },
        "inputs": [{"names": n, "meaning": me, "unit": u, "valid_range": r} for n, me, u, r in d["inputs"]],
        "input_notes": d["input_notes"],
        "outputs": [{"names": n, "meaning": me, "unit": u, "convention": c} for n, me, u, c in d["outputs"]],
        "output_notes": d["output_notes"],
        "method": {"name": m["name"], "references": m["references"], "notes": m["notes"],
                   "references_from_methods_json": bool(m["references"])},
        "allowed_libraries": {"rule": "any Python library except the excluded ones", "excluded": d["excluded"]},
        "deliverable": DELIVERABLE,
    }


def word_count(text):
    return sum(1 for tok in text.split() if re.search(r"[A-Za-z0-9]", tok))


OUT.mkdir(parents=True, exist_ok=True)
order = sorted(F, key=lambda k: int(k[1:]))
assert len(order) == 19, len(order)
all_json = {}
for fam in order:
    md = render_md(fam, F[fam])
    (OUT / f"{fam}.md").write_text(md, encoding="utf-8")
    all_json[fam] = to_json(fam, F[fam])
    print(f"{fam}\t{word_count(md)} words")
(OUT / "specs.json").write_text(json.dumps(all_json, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("specs.json families:", len(all_json))
