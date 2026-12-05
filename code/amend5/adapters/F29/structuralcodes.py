"""Plastic bending strength of a filleted I-section with an optional surface panel."""
import math
from structuralcodes.geometry import CompoundGeometry, SurfaceGeometry
from structuralcodes.geometry._steel_sections import _create_I_section
from structuralcodes.materials.constitutive_laws import ElasticPlastic
from structuralcodes.sections import GenericSection


def second(name: str, a: dict) -> dict:
    keys = ("mp_xx", "mp_yy")
    try:
        h, b, tf, tw, r, fy = (float(a[k]) for k in ("d", "b", "t_f", "t_w", "r", "fy_steel"))
        if not all(map(math.isfinite, (h, b, tf, tw, r, fy))) or min(h, b, tf, tw, fy) <= 0 or r < 0:
            raise ValueError("Positive dimensions and strength and a nonnegative root radius are required")
        if 2 * (tf + r) > h or tw + 2 * r > b or 2 * tf >= h:
            raise ValueError("The flanges, web and root fillets must fit within the specified dimensions")
        # A long perfectly plastic plateau lets the library approach the fully plastic moment.
        steel = ElasticPlastic(E=200000, fy=fy, eps_su=5)
        section = SurfaceGeometry(_create_I_section(h, b, tw, tf, r), steel)
        panel_keys = ("panel_depth", "panel_width", "panel_strength", "panel_modulus")
        panel = [a.get(k) for k in panel_keys]
        if any(v is not None for v in panel):
            if any(v is None for v in panel):
                raise ValueError("A composite panel requires all four panel inputs")
            t, width, strength, modulus = map(float, panel)
            if not all(math.isfinite(v) and v > 0 for v in (t, width, strength, modulus)):
                raise ValueError("Panel dimensions, strength and modulus must be positive and finite")
            material = ElasticPlastic(E=modulus, fy=strength, eps_su=5)
            # A full-width web with flush flanges is the panel rectangle, centered in both axes.
            shape = _create_I_section(t, width, width, t / 4, 0)
            top = SurfaceGeometry(shape, material).translate(dy=(h + t) / 2)
            section = CompoundGeometry([section, top])
        calculator = GenericSection(section, integrator="marin").section_calculator
        horizontal = calculator.calculate_bending_strength(theta=0, n=0)
        vertical = calculator.calculate_bending_strength(theta=math.pi / 2, n=0)
        values = {"mp_xx": abs(horizontal.m_y) / 1e6, "mp_yy": abs(vertical.m_z) / 1e6}
        return {"values": values, "note": "Marin integration with matched strains and symmetric tensile/compressive yield. "
                "The panel modulus sets its initial slope. A perfectly plastic plateau extends to strain 5. "
                "Steel E=200000 MPa. Positive capacities are in kN m."}
    except Exception as exc:
        return {"values": dict.fromkeys(keys), "note": str(exc)}
