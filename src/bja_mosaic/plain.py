"""Rows written in plain English, step by step, for beginners.

Each row becomes a list of steps. Every step has a short label (for buttons)
and a full sentence that explains it without abbreviations.
"""

from __future__ import annotations

from dataclasses import dataclass

from .settings import Finishing, Foundation, PatternSettings, RowMethod, RowStart


@dataclass(frozen=True)
class Step:
    kind: str
    """foundation, join, border, sc blo, mdc, anch-dc, end"""

    count: int
    label: str
    """Short button label, e.g. "sc blo × 4"."""

    plain: str
    """Full explanation of how to do this step."""

    short: str = ""
    """The step as a short English phrase for the written row, e.g. "4 single crochets in the back loop"."""


def _n(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


SHORT = {
    "sc blo": ("single crochet in the back loop", "single crochets in the back loop"),
    "mdc": ("mosaic double crochet", "mosaic double crochets"),
    "anch-dc": ("anchored double crochet", "anchored double crochets"),
}


def _short(kind: str, count: int) -> str:
    one, many = SHORT[kind]
    return f"{count} {one if count == 1 else many}"


def tail_plain(settings: PatternSettings) -> str:
    if settings.finishing is Finishing.FRINGE:
        return "about 6 inches long, for the fringe"
    return "about 4 inches long"


def run_step(kind: str, count: int) -> Step:
    step = _run_step(kind, count)
    return Step(step.kind, step.count, step.label, step.plain, _short(kind, count))


def _run_step(kind: str, count: int) -> Step:
    if kind == "sc blo":
        return Step(kind, count, f"sc blo × {count}" if count > 1 else "sc blo",
                    f"Single crochet into the back loop only of the next {_n(count, 'stitch', 'stitches')}. "
                    "The back loop is the one farther from you; leave the front loop free.")
    if kind == "mdc":
        what = "a mosaic double crochet" if count == 1 else f"{count} mosaic double crochets, one in each of the next {count} stitches"
        return Step(kind, count, f"mdc × {count}" if count > 1 else "mdc",
                    f"Make {what}. {'To make each one' if count > 1 else 'To make it'}: yarn over, reach down two rows to the free front loop "
                    "of the stitch in this row's color, and make a double crochet there so it lies over "
                    "the front of the row below. Skip the stitch behind it.")
    if kind == "anch-dc":
        what = "an anchored double crochet" if count == 1 else f"{count} anchored double crochets, one in each of the next {count} stitches"
        return Step(kind, count, f"anch-dc × {count}" if count > 1 else "anch-dc",
                    f"Make {what}. {'To make each one' if count > 1 else 'To make it'}: yarn over, put the hook through the back loop of the next "
                    "stitch and also through the back loop of the same-color stitch two rows below (behind "
                    "the mosaic double crochet), then finish it like a double crochet. From the front it "
                    "looks like a single crochet.")
    raise ValueError(kind)


def row_steps(row_no: int, color: str, stitches: tuple[str, ...], total: int,
              settings: PatternSettings, height: int) -> list[Step]:
    e = settings.edge_stitches
    carry = settings.row_method is RowMethod.CONTINUOUS
    steps: list[Step] = []

    if row_no == 1:
        if settings.foundation is Foundation.FSC:
            steps.append(Step("foundation", total, f"{total} fsc",
                              f"With {color}, make {total} foundation single crochets. Each one makes its "
                              "own chain and single crochet together (see the stitch guide).",
                              f"With {color}, make {total} foundation single crochets"))
        else:
            steps.append(Step("foundation", total, f"ch {total + 1}, sc across",
                              f"With {color}, chain {total + 1} loosely. Then single crochet into the "
                              f"second chain from the hook and into every chain after it: {total} stitches.",
                              f"With {color}, chain {total + 1}, then single crochet into the second chain "
                              "from the hook and into every chain after it"))
    else:
        if carry and row_no > 2:
            first = (f"Pick up {color} where you left it at the starting edge (you last used it in row "
                     f"{row_no - 2}). Let the carried strand lie flat behind the work, then single crochet "
                     "into the first stitch through both loops. This is the border stitch.")
        elif settings.row_start is RowStart.SL_ST_CH1:
            first = (f"Attach {color} with a slip stitch in the first stitch and chain 1 (the chain doesn't "
                     "count as a stitch). Single crochet into that same stitch through both loops. This is "
                     "the border stitch.")
        else:
            first = (f"Attach {color} with a standing single crochet in the first stitch, going under both "
                     "loops. This is the border stitch.")
        if carry and row_no > 2:
            first_short = (f"Pick up {color} at the starting edge and single crochet in the first stitch "
                           "(border stitch, both loops)")
        elif settings.row_start is RowStart.SL_ST_CH1:
            first_short = (f"Attach {color} with a slip stitch, chain 1, and single crochet in the same "
                           "stitch (border stitch, both loops)")
        else:
            first_short = (f"Attach {color} with a standing single crochet in the first stitch "
                           "(border stitch, both loops)")
        steps.append(Step("join", 1, "border sc (join)", first, first_short))
        if e > 1:
            steps.append(Step("border", e - 1, f"border sc × {e - 1}" if e > 2 else "border sc",
                              f"Single crochet through both loops of the next {_n(e - 1, 'stitch', 'stitches')}. "
                              "These are border stitches too.",
                              f"{_n(e - 1, 'single crochet', 'single crochets')} through both loops (border)"))
        runs: list[tuple[str, int]] = []
        for st in stitches:
            if runs and runs[-1][0] == st:
                runs[-1] = (st, runs[-1][1] + 1)
            else:
                runs.append((st, 1))
        steps.extend(run_step(k, n) for k, n in runs)
        last = "the last stitch" if e == 1 else f"the last {e} stitches"
        steps.append(Step("border", e, f"border sc × {e}" if e > 1 else "border sc",
                          f"Single crochet through both loops of {last}. "
                          f"{'These are the border stitches.' if e > 1 else 'This is the border stitch.'}",
                          f"{_n(e, 'single crochet', 'single crochets')} in {last} (border, both loops)"))

    if carry and row_no + 2 <= height:
        end = (f"Don't cut the yarn. Bring it back to the starting edge and leave it hanging; "
               f"you'll pick it up again in row {row_no + 2}.")
    else:
        end = f"Cut the yarn, leaving a tail {tail_plain(settings)}, and pull it through the loop to fasten off."
    end_short = end.split(";")[0] if carry and row_no + 2 <= height else (
        f"Cut the yarn, leaving a tail {tail_plain(settings)}")
    steps.append(Step("end", 0, "fasten off" if "Cut" in end else "carry yarn", end, end_short))
    return steps


def row_plain(row_no: int, color: str, steps: list[Step], total: int, settings: PatternSettings) -> str:
    """The whole row as one plain-English sentence or two, with repeats summarized."""
    which = "background" if row_no % 2 == 1 else "design"
    lead = f"{color} ({which} yarn). " if row_no > 1 else ""
    if row_no == 1:
        return f"{steps[0].short}. {steps[-1].short}. You should have {total} stitches."

    first, middle, last_border, end = steps[0], steps[1:-2], steps[-2], steps[-1]
    phrases: list[str] = []
    i = 0
    while i < len(middle):
        best = None
        for unit in (1, 2, 3, 4):
            times = 1
            key = [(m.kind, m.count) for m in middle[i:i + unit]]
            while (i + (times + 1) * unit <= len(middle)
                   and [(m.kind, m.count) for m in middle[i + times * unit:i + (times + 1) * unit]] == key):
                times += 1
            if times >= 2 and unit > 1 and (best is None or times * unit > best[0] * best[1]):
                best = (times, unit)
        if best:
            times, unit = best
            inner = ", ".join(m.short for m in middle[i:i + unit])
            phrases.append(f"[{inner}] {times} times")
            i += times * unit
        else:
            phrases.append(middle[i].short)
            i += 1
    body = "; ".join(phrases)
    return (f"{lead}{first.short}. Then work {body}. Finish with {last_border.short}. "
            f"{end.short}. You should have {total} stitches.")
