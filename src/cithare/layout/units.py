"""Physical units, through a single Pint registry.

Lengths on the page are Pint quantities at API boundaries (instrument
parameters, layout results). Drawing code converts them to plain floats in
points with `to_pt` just before calling Cairo.
"""

import pint

ureg = pint.UnitRegistry()
Q_ = ureg.Quantity

mm = ureg.millimeter
pt = ureg.point  # PostScript/PDF point, 1/72 inch: Cairo's PDF unit
degree = ureg.degree

type Length = pint.Quantity
type Angle = pint.Quantity


def to_pt(length: Length) -> float:
    """Magnitude of a length in PDF points."""
    return float(length.m_as(pt))


def to_mm(length: Length) -> float:
    """Magnitude of a length in millimetres."""
    return float(length.m_as(mm))
