"""Plain-language explanations for the printed pattern.

Written for beginners: each setting says what it does and why it is the
recommended choice. US crochet terms throughout.
"""

from __future__ import annotations

from .settings import Finishing, Foundation, PatternSettings, RowMethod, RowStart, Technique

ABBREVIATIONS: dict[str, str] = {
    "ch": "chain",
    "fsc": "foundation single crochet",
    "sc": "single crochet",
    "sl st": "slip stitch",
    "st(s)": "stitch(es)",
    "yo": "yarn over",
    "blo": "back loop only",
    "flo": "front loop only",
    "rep": "repeat",
}

STITCHES: dict[str, str] = {
    "fsc": (
        "Foundation single crochet: ch 2, insert the hook in the 2nd ch from the hook, yo and pull "
        "up a loop, yo and pull through 1 loop (this is the chain), yo and pull through 2 loops. "
        "For each next fsc: insert the hook in the chain at the base of the stitch just made, yo "
        "and pull up a loop, yo and pull through 1 loop, yo and pull through 2 loops."
    ),
    "standing sc": (
        "Standing single crochet: start with a slip knot on your hook, insert the hook in the "
        "stitch, yo and pull up a loop, yo and pull through both loops."
    ),
    "sc blo": (
        "Single crochet in the back loop only of the stitch in the row below. This leaves the "
        "front loop free for a double crochet to use later."
    ),
    "mdc": (
        "Mosaic double crochet: a dc worked in the free front loop of the stitch two rows below "
        "(the last row in the same colour), in front of the work. It hides the stitch of the "
        "row below. The stitch behind it in the row below is skipped."
    ),
    "anch-dc": (
        "Anchored double crochet (reversible only): worked above an mdc. Yo, insert the hook in "
        "the back loop of the next stitch, then tilt the work and also through the back loop of "
        "the same-colour stitch two rows below, behind the mdc. Yo, pull up a loop, then (yo, "
        "pull through 2) twice. It looks like a single crochet from the front and makes a double "
        "crochet on the back, which draws the design on the back."
    ),
}

ROW_METHOD_NOTES: dict[RowMethod, str] = {
    RowMethod.CUT: (
        "Every row is worked with the right side facing you, and the yarn is cut at the end of "
        "each row. This is the classic overlay mosaic method and the easiest one to learn. It "
        "leaves yarn tails on both sides, which you can finish however you like at the end."
    ),
    RowMethod.CONTINUOUS: (
        "Every row is worked with the right side facing you, but the yarn is not cut. At the end "
        "of a row, bring the yarn back to the starting edge and leave it hanging. It is picked up "
        "again two rows later, and the carried strand is hidden under the following rows. This "
        "gives far fewer tails, but it takes practice to keep the carried yarn at the right tension."
    ),
}

FOUNDATION_NOTES: dict[Foundation, str] = {
    Foundation.FSC: (
        "Row 1 is made with foundation single crochet (recommended). It makes the chain and the "
        "first row in one go, stays as stretchy as the rows above, and there is no long chain to "
        "count."
    ),
    Foundation.CHAIN: (
        "Row 1 is a starting chain with single crochet worked into it. Keep the chain loose (go "
        "up a hook size if needed) so the bottom edge doesn't pull in."
    ),
}

ROW_START_NOTES: dict[RowStart, str] = {
    RowStart.STANDING_SC: (
        "Rows begin with a standing single crochet (recommended). It makes a neat edge and leaves "
        "no extra chain that could be mistaken for a stitch."
    ),
    RowStart.SL_ST_CH1: (
        "Rows begin by joining with a slip stitch and chaining 1. The ch 1 does not count as a "
        "stitch. Use this if you find standing stitches fiddly."
    ),
}

FINISHING_NOTES: dict[Finishing, str] = {
    Finishing.FRINGE: (
        "Leave the tails as fringe on both sides. Nothing else is needed, but you can trim them "
        "evenly or knot neighbouring tails together. You can still choose a border or weave the "
        "ends in later."
    ),
    Finishing.BORDER: (
        "Crochet a border around the blanket, working over the tails so they are hidden inside "
        "the border stitches, then trim what is left."
    ),
    Finishing.WEAVE: (
        "Weave every tail into the back of the work with a yarn needle. This is the slowest option "
        "but gives clean sides with no border."
    ),
}

TECHNIQUE_NOTES: dict[Technique, str] = {
    Technique.STANDARD: (
        "Standard overlay mosaic: the design shows on the front, and the back shows stripes."
    ),
    Technique.REVERSIBLE: (
        "Reversible overlay mosaic: the design also shows on the back, in the opposite colour and "
        "mirrored. Each single crochet that sits directly above a mosaic double crochet becomes an "
        "anchored double crochet. It uses a little more yarn than the standard method."
    ),
}


def edge_note(edge_stitches: int) -> str:
    plural = "s" if edge_stitches > 1 else ""
    return (
        f"Each row begins and ends with {edge_stitches} border stitch{'es' if edge_stitches > 1 else ''}: "
        f"a plain single crochet{plural} worked through both loops, outside the chart. One at each "
        "end is the usual choice (recommended). It keeps the sides straight and gives the tails a "
        "firm stitch to sit against. Border stitches never get a double crochet."
    )


def tail_length(settings: PatternSettings) -> str:
    """How long to leave tails, given the finishing plan."""
    if settings.row_method is RowMethod.CONTINUOUS:
        return "about 6 in (15 cm)"
    if settings.finishing is Finishing.FRINGE:
        return "about 6 in (15 cm), for fringe"
    return "about 4 in (10 cm)"


def setting_notes(settings: PatternSettings) -> list[str]:
    hand = (
        "Left-handed: work every row from left to right."
        if settings.left_handed
        else "Work every row from right to left (left-handed crocheters: choose the left-handed "
        "option so the written rows match your direction)."
    )
    return [
        TECHNIQUE_NOTES[settings.technique],
        ROW_METHOD_NOTES[settings.row_method],
        hand,
        FOUNDATION_NOTES[settings.foundation],
        edge_note(settings.edge_stitches),
        ROW_START_NOTES[settings.row_start],
        FINISHING_NOTES[settings.finishing],
    ]
