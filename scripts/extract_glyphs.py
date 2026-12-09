"""Extract music symbol outlines from a SMuFL font into lib/glyphs.ml.

Usage (from the repository root):

    uv run --with fonttools python -I scripts/extract_glyphs.py \\
        PATH/TO/Bravura.otf PATH/TO/bravura_metadata.json [lib/glyphs.ml]

The metadata file is the one shipped with the font (named `Bravura.json` in
the font's repository, `bravura_metadata.json` in older releases).

Output units are SMuFL staff spaces (1 em = 4 staff spaces). The y axis is
flipped at extraction so that it points DOWN, like our page coordinates. Each
glyph's origin is the font origin: left side bearing point on the baseline,
which SMuFL puts on the centre staff line of the glyph's usual position (for
a note head, the line through its middle).

Cubic outlines (CFF) are copied as is; quadratic segments (TrueType) are
converted to cubics, so the module only ever holds move/line/cubic/close.
"""

import json
import sys
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

# SMuFL canonical name -> code point. Taken from the SMuFL specification
# (glyphnames.json); the font's own glyph names are just "uniXXXX".
GLYPHS = [
    ("noteheadWhole", 0xE0A2),
    ("noteheadHalf", 0xE0A3),
    ("noteheadBlack", 0xE0A4),
    ("flag8thUp", 0xE240),
    ("flag8thDown", 0xE241),
    ("flag16thUp", 0xE242),
    ("flag16thDown", 0xE243),
    ("restWhole", 0xE4E3),
    ("restHalf", 0xE4E4),
    ("restQuarter", 0xE4E5),
    ("rest8th", 0xE4E6),
    ("rest16th", 0xE4E7),
    ("augmentationDot", 0xE1E7),
    ("repeatLeft", 0xE040),
    ("repeatRight", 0xE041),
    ("repeatDots", 0xE043),
    ("repeatDot", 0xE044),
    ("segno", 0xE047),
    ("coda", 0xE048),
]

# How far our outline bounds may differ from the metadata's, in staff spaces.
BBOX_TOLERANCE = 0.01


def ocaml_ident(name):
    """noteheadBlack -> notehead_black, flag8thUp -> flag_8th_up."""
    out = []
    prev = ""
    for c in name:
        if c.isupper():
            out.append("_" + c.lower())
        elif c.isdigit() and not prev.isdigit():
            out.append("_" + c)
        else:
            out.append(c)
        prev = c
    return "".join(out)


class CommandPen(BasePen):
    """Records move/line/cubic/close commands, in staff spaces, y down.

    BasePen splits multi-point curves and turns quadratic segments into cubic
    ones before calling _curveToOne, so nothing quadratic gets through."""

    def __init__(self, glyph_set, scale):
        super().__init__(glyph_set)
        self.scale = scale
        self.commands = []

    def pt(self, p):
        return (p[0] * self.scale, -p[1] * self.scale)

    def _moveTo(self, p):
        self.commands.append(("Move_to", [self.pt(p)]))

    def _lineTo(self, p):
        self.commands.append(("Line_to", [self.pt(p)]))

    def _curveToOne(self, p1, p2, p3):
        self.commands.append(("Curve_to", [self.pt(p1), self.pt(p2), self.pt(p3)]))

    def _closePath(self):
        self.commands.append(("Close_path", []))

    def _endPath(self):
        # An open contour cannot be filled meaningfully; close it anyway.
        self.commands.append(("Close_path", []))


def num(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    s = "0" if s in ("-0", "") else s
    return s if "." in s or "e" in s else s + "."


def point(p):
    return f"{{x = {num(p[0])}; y = {num(p[1])}}}"


def command(cmd):
    tag, pts = cmd
    match tag:
        case "Close_path":
            return "Close_path"
        case "Curve_to":
            return f"Curve_to ({', '.join(point(p) for p in pts)})"
        case _:
            return f"{tag} {point(pts[0])}"


def check_bbox(name, bbox, meta_bbox):
    left, top, right, bottom = bbox
    (msw_x, msw_y), (mne_x, mne_y) = meta_bbox["bBoxSW"], meta_bbox["bBoxNE"]
    expected = (msw_x, -mne_y, mne_x, -msw_y)
    diff = max(abs(a - b) for a, b in zip(bbox, expected))
    if diff > BBOX_TOLERANCE:
        sys.exit(f"{name}: bbox {bbox} differs from metadata {expected}")


def main(font_path, metadata_path, out_path):
    font = TTFont(font_path)
    metadata = json.loads(Path(metadata_path).read_text())
    upm = font["head"].unitsPerEm
    scale = 4.0 / upm
    is_cff = "CFF " in font or "CFF2" in font
    print(f"{metadata['fontName']} {metadata['fontVersion']}: "
          f"{'CFF (cubic)' if is_cff else 'TrueType (quadratic, converted)'}, "
          f"{upm} units per em", file=sys.stderr)
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()
    hmtx = font["hmtx"]

    entries = []
    for name, cp in GLYPHS:
        if cp not in cmap:
            print(f"skipping {name}: U+{cp:04X} not in font", file=sys.stderr)
            continue
        gname = cmap[cp]
        pen = CommandPen(glyph_set, scale)
        glyph_set[gname].draw(pen)
        bounds_pen = BoundsPen(glyph_set)
        glyph_set[gname].draw(bounds_pen)
        xmin, ymin, xmax, ymax = bounds_pen.bounds
        bbox = (xmin * scale, -ymax * scale, xmax * scale, -ymin * scale)
        check_bbox(name, bbox, metadata["glyphBBoxes"][name])
        anchors = sorted(metadata["glyphsWithAnchors"].get(name, {}).items())
        advance = hmtx[gname][0] * scale
        entries.append((name, cp, pen.commands, bbox, anchors, advance))

    lines = [
        "(* GENERATED FILE, DO NOT EDIT.",
        f"   Glyph outlines from the {metadata['fontName']} SMuFL font, version "
        f"{metadata['fontVersion']}",
        "   (https://github.com/steinbergmedia/bravura), SIL Open Font License 1.1:",
        "   see lib/GLYPHS_LICENSE.",
        "   Regenerate with:",
        "     uv run --with fonttools python -I scripts/extract_glyphs.py \\",
        "       Bravura.otf bravura_metadata.json lib/glyphs.ml",
        "   Units: staff spaces, y pointing down, origin at the glyph origin. *)",
        "",
        '[@@@ocamlformat "disable"]',
        "",
        "type point = {x : float; y : float}",
        "",
        "type command =",
        "  | Move_to of point",
        "  | Line_to of point",
        "  | Curve_to of point * point * point",
        "  | Close_path",
        "",
        "type bbox = {left : float; top : float; right : float; bottom : float}",
        "",
        "type glyph = {",
        "  name : string;",
        "  codepoint : int;",
        "  outline : command list;",
        "  bbox : bbox;",
        "  anchors : (string * point) list;",
        "  advance : float;",
        "}",
        "",
    ]
    for name, cp, commands, bbox, anchors, advance in entries:
        left, top, right, bottom = bbox
        lines.append(f"let {ocaml_ident(name)} = {{")
        lines.append(f'  name = "{name}";')
        lines.append(f"  codepoint = 0x{cp:04X};")
        lines.append("  outline = [")
        lines.extend(f"    {command(c)};" for c in commands)
        lines.append("  ];")
        lines.append(
            f"  bbox = {{left = {num(left)}; top = {num(top)}; "
            f"right = {num(right)}; bottom = {num(bottom)}}};")
        anchor_items = "; ".join(
            f'("{a}", {point((v[0], -v[1]))})' for a, v in anchors)
        lines.append(f"  anchors = [{anchor_items}];")
        lines.append(f"  advance = {num(advance)};")
        lines.append("}")
        lines.append("")
    lines.append("let all = [")
    lines.extend(f"  {ocaml_ident(e[0])};" for e in entries)
    lines.append("]")
    Path(out_path).write_text("\n".join(lines) + "\n")
    print(f"wrote {len(entries)} glyphs to {out_path}", file=sys.stderr)


if __name__ == "__main__":
    match sys.argv[1:]:
        case [font_path, metadata_path]:
            main(font_path, metadata_path, "lib/glyphs.ml")
        case [font_path, metadata_path, out_path]:
            main(font_path, metadata_path, out_path)
        case _:
            sys.exit(__doc__)
