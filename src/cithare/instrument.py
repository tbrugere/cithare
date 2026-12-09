"""Instrument and page geometry.

Coordinates: origin at the top-left corner of the page, x to the right, y
down. Default values are measured on the example sheets (see
docs/exploratory_research/notation-cithare.md); real measurements on the
instrument will replace them.
"""

import math
from dataclasses import dataclass

from cithare.units import Q_, Angle, Length, degree, mm


@dataclass(frozen=True)
class Point:
    x: Length
    y: Length


@dataclass(frozen=True)
class Instrument:
    page_width: Length = Q_(210.0, mm)
    page_height: Length = Q_(297.0, mm)
    string_spacing: Length = Q_(9.0, mm)
    first_string_x: Length = Q_(11.5, mm)
    """Distance from the page's left edge to the instrument's lowest string."""
    cut_angle: Angle = Q_(33.0, degree)
    """Angle of the cut line from the vertical; the line goes down-right."""
    cut_top_offset: Length = Q_(117.0, mm)
    """Where the cut line crosses the page top, from the lowest string."""

    def string_x(self, index: int) -> Length:
        """Abscissa of string `index`, 0 being the leftmost on the page."""
        return self.first_string_x + index * self.string_spacing

    def string_count(self) -> int:
        """Number of strings that fit on the page."""
        free = (self.page_width - self.first_string_x) / self.string_spacing
        return math.floor(free.m_as("")) + 1

    def cut_line(self, shift: int) -> tuple[Point, Point]:
        """End points of the cut line, on the page border.

        `shift` is how many strings above the instrument's lowest one the
        score's leftmost string is. The sheet then sits `shift` strings
        further right on the instrument, so, on the sheet, the cut moves left
        by `shift` string spacings.
        """
        x0 = self.first_string_x + self.cut_top_offset - shift * self.string_spacing
        slope = math.tan(self.cut_angle.m_as("radian"))  # dx per dy
        y_right = (self.page_width - x0) / slope
        if y_right <= self.page_height:
            bottom = Point(self.page_width, y_right)
        else:
            bottom = Point(x0 + self.page_height * slope, self.page_height)
        return Point(x0, Q_(0.0, mm)), bottom
