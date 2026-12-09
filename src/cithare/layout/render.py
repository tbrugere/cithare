"""Drawing a sheet with Cairo.

For now: the strings, the thick leftmost string and the cut line, a smoke
test of the geometry until notes are laid out.
"""

import cairo

from cithare.layout.instrument import Sheet
from cithare.layout.units import to_pt


def draw_sheet[S: cairo.Surface](cr: cairo.Context[S], sheet: Sheet) -> None:
    height = to_pt(sheet.page.height)
    cr.set_source_rgb(0.8, 0.8, 0.8)
    cr.set_line_width(0.5)
    for i in range(sheet.string_count()):
        x = to_pt(sheet.string_x(i))
        cr.move_to(x, 0)
        cr.line_to(x, height)
        cr.stroke()

    cr.set_source_rgb(0.2, 0.2, 0.2)
    cr.set_line_width(2.0)
    x = to_pt(sheet.string_x(0))
    cr.move_to(x, 0)
    cr.line_to(x, height)
    cr.stroke()

    cut = sheet.cut_line()
    if cut is None:
        return
    top, bottom = cut
    cr.set_dash([6.0, 3.0])
    cr.set_line_width(0.8)
    cr.move_to(to_pt(top.x), to_pt(top.y))
    cr.line_to(to_pt(bottom.x), to_pt(bottom.y))
    cr.stroke()
