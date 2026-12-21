"""Pattern settings, with beginner-friendly defaults.

Every setting has a recommended default so a beginner can accept them all
and still get a sensible pattern. ``notes.py`` explains each choice in plain
language for the printed pattern.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Technique(str, Enum):
    """Which overlay mosaic technique the pattern uses."""

    STANDARD = "standard"
    """Classic overlay mosaic: the design shows on the front, stripes on the back."""

    REVERSIBLE = "reversible"
    """Anchored-dc reversible overlay: the back shows the design in the opposite colour."""


class RowMethod(str, Enum):
    """How the yarn is handled at the end of each row. Every row is worked right side facing."""

    CUT = "cut"
    """Fasten off at the end of every row, leaving tails on both sides (the classic way)."""

    CONTINUOUS = "continuous"
    """Do not cut: carry the yarn back to the start edge and pick it up again two rows later."""


class Foundation(str, Enum):
    """How the first row is made."""

    FSC = "fsc"
    """Foundation single crochet: builds the chain and the first row of sc together.
    Stretchier, the same width as the rows above, and no chain to count or miscount."""

    CHAIN = "chain"
    """A starting chain, then single crochet into it."""


class RowStart(str, Enum):
    """How a new row is started."""

    STANDING_SC = "standing_sc"
    """A standing single crochet: neat, and the first stitch is easy to see."""

    SL_ST_CH1 = "sl_st_ch1"
    """Join with a slip stitch, chain 1, then single crochet in the same stitch."""


class Finishing(str, Enum):
    """What to do with the yarn tails on the sides. Can be decided after the blanket is made."""

    FRINGE = "fringe"
    """Leave the tails as fringe on both sides. Needs no extra work."""

    BORDER = "border"
    """Crochet a border over the tails to hide them, then trim."""

    WEAVE = "weave"
    """Weave every tail into the back of the work."""


@dataclass(frozen=True)
class PatternSettings:
    """All the choices that change the written pattern.

    The defaults are the recommended beginner settings.
    """

    technique: Technique = Technique.STANDARD
    row_method: RowMethod = RowMethod.CUT
    row_start: RowStart = RowStart.STANDING_SC
    foundation: Foundation = Foundation.FSC
    finishing: Finishing = Finishing.FRINGE
    edge_stitches: int = 1
    """Border stitches: plain single crochets at each end of every row, outside the chart."""

    left_handed: bool = False
    """Left-handed crocheters work each row left to right instead of right to left."""

    colour_names: tuple[str, str] = ("Colour A", "Colour B")
    """Names for the two yarns. Row 1 uses the first colour, row 2 the second, and so on."""

    def __post_init__(self) -> None:
        if not 1 <= self.edge_stitches <= 3:
            raise ValueError("edge_stitches must be between 1 and 3")
        if len(self.colour_names) != 2 or not all(n.strip() for n in self.colour_names):
            raise ValueError("colour_names must be two non-empty names")
