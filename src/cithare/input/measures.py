"""Measure ranges: which measures of a score to engrave."""

import re
from dataclasses import dataclass
from typing import Self


@dataclass(frozen=True)
class MeasureRange:
    """Measures `first` to `last`, inclusive, numbered as in the file (a
    pickup measure may be 0). `None` leaves that side open."""

    first: int | None = None
    last: int | None = None

    def __post_init__(self) -> None:
        if self.first is not None and self.last is not None and self.first > self.last:
            raise ValueError(f"empty measure range {self}")

    @classmethod
    def parse(cls, text: str) -> Self:
        """Parse "A-B", "A-" or "-B"; a single "A" is measure A alone."""
        m = re.fullmatch(r"(\d*)(-?)(\d*)", text.strip())
        if m is None or not (m[1] or m[3]):
            raise ValueError(f"not a measure range: {text!r} (expected e.g. 9-16)")
        first = int(m[1]) if m[1] else None
        last = int(m[3]) if m[3] else (None if m[2] else first)
        return cls(first, last)

    def __contains__(self, number: int) -> bool:
        return (self.first is None or self.first <= number) and (
            self.last is None or number <= self.last
        )

    def __str__(self) -> str:
        first = "" if self.first is None else str(self.first)
        last = "" if self.last is None else str(self.last)
        return first if self.first == self.last else f"{first}-{last}"
