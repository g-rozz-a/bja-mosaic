"""The visual chart: what each square looks like from the front.

Conventions used throughout the package:

* ``cells[r][c]`` is the colour shown at row ``r``, column ``c``.
  Row 0 is the bottom row (crocheted first, "Row 1" in the pattern) and
  column 0 is the leftmost column as you look at the front of the work.
* Colour 0 is the first yarn (Colour A) and colour 1 is the second (Colour B).
* Rows alternate colours: row 0 is worked in colour 0, row 1 in colour 1, ...
* A cell showing its own row's colour is "plain". A cell showing the other
  colour is "covered": the row above has a mosaic double crochet (mdc) there,
  dropped down in front of it.

So the stitches are fully determined by the picture: row ``r`` has an mdc in
column ``c`` exactly when the cell below it, ``(r - 1, c)``, is covered.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Chart:
    cells: tuple[tuple[int, ...], ...]
    symbols: tuple[str, str] = field(default=(".", "#"), compare=False)

    def __post_init__(self) -> None:
        if not self.cells or not self.cells[0]:
            raise ValueError("a chart needs at least one row and one column")
        width = len(self.cells[0])
        for r, row in enumerate(self.cells):
            if len(row) != width:
                raise ValueError(f"row {r + 1} has {len(row)} cells, expected {width}")
            if any(v not in (0, 1) for v in row):
                raise ValueError(f"row {r + 1} has a value other than 0 or 1")

    # ----- construction -------------------------------------------------

    @classmethod
    def from_strings(cls, rows: list[str], symbols: tuple[str, str] = (".", "#")) -> "Chart":
        """Build a chart from text drawn like a picture: the first string is the TOP row.

        ``symbols[0]`` marks Colour A and ``symbols[1]`` marks Colour B.
        """
        lookup = {symbols[0]: 0, symbols[1]: 1}
        parsed = []
        for line_no, line in enumerate(rows, start=1):
            try:
                parsed.append(tuple(lookup[ch] for ch in line))
            except KeyError as exc:
                raise ValueError(
                    f"line {line_no} contains {exc.args[0]!r}; use only {symbols[0]!r} and {symbols[1]!r}"
                ) from None
        return cls(tuple(reversed(parsed)), symbols)

    @classmethod
    def from_rows(cls, cells: list[list[int]]) -> "Chart":
        """Build from a bottom-first list of rows of 0/1 values."""
        return cls(tuple(tuple(row) for row in cells))

    def to_strings(self) -> list[str]:
        """The chart as text, top row first, like a picture."""
        return ["".join(self.symbols[v] for v in row) for row in reversed(self.cells)]

    # ----- basic queries --------------------------------------------------

    @property
    def width(self) -> int:
        return len(self.cells[0])

    @property
    def height(self) -> int:
        return len(self.cells)

    @staticmethod
    def row_colour(r: int) -> int:
        return r % 2

    def is_covered(self, r: int, c: int) -> bool:
        """True when cell (r, c) shows the other row's colour (an mdc from above covers it)."""
        return self.cells[r][c] != self.row_colour(r)

    def has_mdc(self, r: int, c: int) -> bool:
        """True when row r has a mosaic double crochet in column c."""
        return r >= 1 and self.is_covered(r - 1, c)

    # ----- previews ---------------------------------------------------------

    def with_edges(self, edge_stitches: int) -> "Chart":
        """The front view including the plain edge stitches on each side."""
        rows = []
        for r, row in enumerate(self.cells):
            edge = (self.row_colour(r),) * edge_stitches
            rows.append(edge + row + edge)
        return Chart(tuple(rows), self.symbols)

    def back_view(self) -> "Chart":
        """What the back of a REVERSIBLE (anchored-dc) piece shows, as seen from the back.

        Every mdc on the front is paired with an anchored dc in the row above,
        whose back post drops down behind the mdc's row. So on the back, row r
        shows the other colour exactly where row r itself has an mdc. The
        result is mirrored left to right because you are looking from behind.
        """
        rows = []
        for r in range(self.height):
            own = self.row_colour(r)
            row = tuple(1 - own if self.has_mdc(r, c) else own for c in range(self.width))
            rows.append(tuple(reversed(row)))
        return Chart(tuple(rows), self.symbols)
