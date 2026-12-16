"""Extract music symbol outlines from a SMuFL font into src/cithare/glyphs/glyphs.json.

Usage (from the repository root):

    uv run python -I scripts/extract_glyphs.py \\
        PATH/TO/Bravura.otf PATH/TO/bravura_metadata.json [OUT.json]

The metadata file is the one shipped with the font (named `Bravura.json` in
the font's repository, `bravura_metadata.json` in older releases).

Output units are SMuFL staff spaces (1 em = 4 staff spaces). The y axis is
flipped at extraction so that it points DOWN, like our page coordinates. Each
glyph's origin is the font origin: left side bearing point on the baseline,
which SMuFL puts on the centre staff line of the glyph's usual position (for
a note head, the line through its middle).

Cubic outlines (CFF) are copied as is; quadratic segments (TrueType) are
converted to cubics, so the file only ever holds move/line/cubic/close.
"""

import argparse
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
    *((f"tuplet{d}", 0xE880 + d) for d in range(10)),
]

OUT_PATH = "src/cithare/glyphs/glyphs.json"

# How far our outline bounds may differ from the metadata's, in staff spaces.
BBOX_TOLERANCE = 0.01


def num(v):
    """Round to 4 decimals (1/10000 staff space), normalising -0 to 0."""
    r = round(v, 4)
    return 0.0 if r == 0 else r


class CommandPen(BasePen):
    """Records move/line/cubic/close commands, in staff spaces, y down.

    BasePen splits multi-point curves and turns quadratic segments into cubic
    ones before calling _curveToOne, so nothing quadratic gets through."""

    def __init__(self, glyph_set, scale):
        super().__init__(glyph_set)
        self.scale = scale
        self.commands = []

    def pt(self, p):
        return (num(p[0] * self.scale), num(-p[1] * self.scale))

    def _moveTo(self, pt):
        self.commands.append(["M", *self.pt(pt)])

    def _lineTo(self, pt):
        self.commands.append(["L", *self.pt(pt)])

    def _curveToOne(self, pt1, pt2, pt3):
        self.commands.append(["C", *self.pt(pt1), *self.pt(pt2), *self.pt(pt3)])

    def _closePath(self):
        self.commands.append(["Z"])

    def _endPath(self):
        # An open contour cannot be filled meaningfully; close it anyway.
        self.commands.append(["Z"])


def to_json(data):
    """Indented JSON, but each outline command and each short list on one
    line, so the file stays readable and diffs stay small."""

    def dump(v, indent):
        pad = " " * indent
        if isinstance(v, dict):
            items = [
                f"{pad} {json.dumps(k)}: {dump(x, indent + 1).lstrip()}"
                for k, x in v.items()
            ]
            return (
                pad + "{\n" + ",\n".join(items) + "\n" + pad + "}"
                if items
                else pad + "{}"
            )
        if isinstance(v, list) and v and isinstance(v[0], (dict, list)):
            items = [dump(x, indent + 1) for x in v]
            return pad + "[\n" + ",\n".join(items) + "\n" + pad + "]"
        return pad + json.dumps(v, ensure_ascii=False)

    return dump(data, 0)


def check_bbox(name, bbox, meta_bbox):
    (msw_x, msw_y), (mne_x, mne_y) = meta_bbox["bBoxSW"], meta_bbox["bBoxNE"]
    expected = (msw_x, -mne_y, mne_x, -msw_y)
    diff = max(abs(a - b) for a, b in zip(bbox, expected, strict=True))
    if diff > BBOX_TOLERANCE:
        sys.exit(f"{name}: bbox {bbox} differs from metadata {expected}")


def main(font_path, metadata_path, out_path):
    font = TTFont(font_path)
    metadata = json.loads(Path(metadata_path).read_text())
    # fontTools sets table fields dynamically: no static attribute to see.
    upm = font["head"].unitsPerEm  # ty: ignore[missing-attribute]
    scale = 4.0 / upm
    is_cff = "CFF " in font or "CFF2" in font
    print(
        f"{metadata['fontName']} {metadata['fontVersion']}: "
        f"{'CFF (cubic)' if is_cff else 'TrueType (quadratic, converted)'}, "
        f"{upm} units per em",
        file=sys.stderr,
    )
    cmap = font.getBestCmap()
    if cmap is None:
        sys.exit("the font has no Unicode cmap")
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
        if bounds_pen.bounds is None:
            sys.exit(f"{name}: empty outline")
        xmin, ymin, xmax, ymax = bounds_pen.bounds
        bbox = (xmin * scale, -ymax * scale, xmax * scale, -ymin * scale)
        check_bbox(name, bbox, metadata["glyphBBoxes"][name])
        anchors = sorted(metadata["glyphsWithAnchors"].get(name, {}).items())
        advance = hmtx[gname][0] * scale
        entries.append((name, cp, pen.commands, bbox, anchors, advance))

    data = {
        "comment": (
            "GENERATED FILE, DO NOT EDIT. Glyph outlines from the "
            f"{metadata['fontName']} SMuFL font, version {metadata['fontVersion']} "
            "(https://github.com/steinbergmedia/bravura), SIL Open Font License "
            "1.1: see glyphs.json.LICENSE. Regenerate with scripts/extract_glyphs.py. "
            "Units: staff spaces, y pointing down, origin at the glyph origin. "
            "Outline commands: M x y, L x y, C x1 y1 x2 y2 x3 y3, Z."
        ),
        "font": metadata["fontName"],
        "version": str(metadata["fontVersion"]),
        "glyphs": [
            {
                "name": name,
                "codepoint": cp,
                "outline": commands,
                "bbox": [num(v) for v in bbox],
                "anchors": {a: [num(v[0]), num(-v[1])] for a, v in anchors},
                "advance": num(advance),
            }
            for name, cp, commands, bbox, anchors, advance in entries
        ],
    }
    Path(out_path).write_text(to_json(data) + "\n")
    print(f"wrote {len(entries)} glyphs to {out_path}", file=sys.stderr)


def get_argument_parser(parser=None):
    if parser is None:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("font", type=Path, help="Bravura.otf")
    parser.add_argument("metadata", type=Path, help="font metadata (Bravura.json)")
    parser.add_argument(
        "output",
        type=Path,
        nargs="?",
        default=Path(OUT_PATH),
        help=f"default {OUT_PATH}",
    )
    return parser


if __name__ == "__main__":
    parser = get_argument_parser()
    arguments = parser.parse_args()
    main(arguments.font, arguments.metadata, arguments.output)
