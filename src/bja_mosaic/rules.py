"""Checks that a chart can actually be crocheted.

Overlay mosaic rules this module enforces (see ``chart.py`` for conventions):

1. Row 1 must be all Colour A. Covering a row-1 cell would need an mdc in
   row 2, and an mdc reaches two rows down, below the foundation.
2. The top row must be all its own colour. Nothing is worked above it, so
   nothing can cover it.
3. Two cells directly on top of each other cannot both be covered. That
   would need mdc stitches in the same column on two rows in a row, and an
   mdc can never be worked on top of an mdc.
4. Reversible only: the top row cannot contain an mdc (so the second row from
   the top must be all its own colour). Each mdc needs an anchored dc in the
   row above it to finish the back.
"""

from __future__ import annotations

from dataclasses import dataclass

from .chart import Chart
from .settings import PatternSettings, Technique


@dataclass(frozen=True)
class Problem:
    row: int
    """Pattern row number, starting at 1 for the bottom row."""

    column: int
    """Column number counted from the LEFT as you look at the front, starting at 1."""

    rule: str
    message: str


def check(chart: Chart, settings: PatternSettings | None = None) -> list[Problem]:
    """Return every rule the chart breaks. An empty list means it can be crocheted."""
    settings = settings or PatternSettings()
    problems: list[Problem] = []
    top = chart.height - 1

    for c in range(chart.width):
        if chart.is_covered(0, c):
            problems.append(Problem(
                1, c + 1, "first-row",
                "Row 1 must be all Colour A: there is no row below it for a double crochet to reach.",
            ))
        if chart.height > 1 and chart.is_covered(top, c):
            problems.append(Problem(
                top + 1, c + 1, "top-row",
                "The top row must be all its own colour: nothing is worked above it to cover it.",
            ))

    for r in range(chart.height - 1):
        for c in range(chart.width):
            if chart.is_covered(r, c) and chart.is_covered(r + 1, c):
                problems.append(Problem(
                    r + 2, c + 1, "stacked-mdc",
                    f"Rows {r + 1} and {r + 2} both show the other colour here. That would need a "
                    f"double crochet on top of a double crochet in rows {r + 2} and {r + 3}, which "
                    "can't be done. Change one of the two squares.",
                ))

    if settings.technique is Technique.REVERSIBLE and chart.height >= 2:
        for c in range(chart.width):
            if chart.has_mdc(top, c):
                problems.append(Problem(
                    top, c + 1, "reversible-top",
                    "For a reversible piece the second row from the top must be all its own colour, "
                    "so every double crochet has a row above it to anchor the back.",
                ))

    return problems
