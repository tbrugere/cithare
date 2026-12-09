"""Plain-float geometry for the layout's collision tests.

Everything here is in millimetres, page coordinates (y down), as bare
floats: the layout runs these tests many times, and Pint quantities
would be too slow there (see docs/stack.md).
"""

from dataclasses import dataclass

EPS = 1e-9

type Pt = tuple[float, float]


@dataclass(frozen=True)
class Rect:
    left: float
    top: float
    right: float
    bottom: float

    def shifted(self, dx: float, dy: float) -> "Rect":
        return Rect(self.left + dx, self.top + dy, self.right + dx, self.bottom + dy)

    def grown(self, margin: float) -> "Rect":
        return Rect(
            self.left - margin,
            self.top - margin,
            self.right + margin,
            self.bottom + margin,
        )

    def apart(self, other: "Rect") -> bool:
        """True if the boxes, edges included, do not meet: a cheap test
        before the exact ones."""
        return (
            self.right < other.left
            or other.right < self.left
            or self.bottom < other.top
            or other.bottom < self.top
        )

    def overlaps(self, other: "Rect") -> bool:
        """True if the interiors intersect (touching edges do not count)."""
        return (
            self.left < other.right - EPS
            and other.left < self.right - EPS
            and self.top < other.bottom - EPS
            and other.top < self.bottom - EPS
        )


def bounding(points: list[Pt], rects: tuple[Rect, ...] = ()) -> Rect:
    """Smallest box holding the points and boxes."""
    return Rect(
        min([*(p[0] for p in points), *(r.left for r in rects)]),
        min([*(p[1] for p in points), *(r.top for r in rects)]),
        max([*(p[0] for p in points), *(r.right for r in rects)]),
        max([*(p[1] for p in points), *(r.bottom for r in rects)]),
    )


def _orient(a: Pt, b: Pt, c: Pt) -> float:
    """> 0 if a, b, c turn one way, < 0 the other way, 0 if aligned."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a: Pt, b: Pt, p: Pt) -> bool:
    """p, known to be aligned with a-b, lies within the segment's box."""
    return (
        min(a[0], b[0]) - EPS <= p[0] <= max(a[0], b[0]) + EPS
        and min(a[1], b[1]) - EPS <= p[1] <= max(a[1], b[1]) + EPS
    )


def _same(p: Pt, q: Pt) -> bool:
    return abs(p[0] - q[0]) < EPS and abs(p[1] - q[1]) < EPS


def segments_cross(a: Pt, b: Pt, c: Pt, d: Pt) -> bool:
    """True if segments a-b and c-d meet anywhere but at one shared end."""
    shared = [(p, q) for p in (a, b) for q in (c, d) if _same(p, q)]
    o1, o2 = _orient(a, b, c), _orient(a, b, d)
    o3, o4 = _orient(c, d, a), _orient(c, d, b)
    collinear = all(abs(o) < EPS for o in (o1, o2, o3, o4))
    if shared:
        if not collinear:
            return False
        # Aligned with a common end: they overlap unless they point away
        # from each other.
        p = shared[0][0]
        other_ab = b if _same(p, a) else a
        other_cd = d if _same(p, c) else c
        dot = (other_ab[0] - p[0]) * (other_cd[0] - p[0]) + (other_ab[1] - p[1]) * (
            other_cd[1] - p[1]
        )
        return dot > EPS
    if ((o1 > EPS and o2 < -EPS) or (o1 < -EPS and o2 > EPS)) and (
        (o3 > EPS and o4 < -EPS) or (o3 < -EPS and o4 > EPS)
    ):
        return True
    return (
        (abs(o1) < EPS and _on_segment(a, b, c))
        or (abs(o2) < EPS and _on_segment(a, b, d))
        or (abs(o3) < EPS and _on_segment(c, d, a))
        or (abs(o4) < EPS and _on_segment(c, d, b))
    )


def segment_hits_rect(a: Pt, b: Pt, r: Rect) -> bool:
    """True if segment a-b passes through the interior of `r`
    (Liang-Barsky clipping)."""
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for p, q in (
        (-dx, a[0] - r.left),
        (dx, r.right - a[0]),
        (-dy, a[1] - r.top),
        (dy, r.bottom - a[1]),
    ):
        if abs(p) < EPS:
            if q <= EPS:  # parallel to this edge and outside (or on it)
                return False
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 >= t1 - EPS:
            return False
    return True
