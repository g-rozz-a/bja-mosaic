"""Turn a chart into row-by-row written instructions (US terms)."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from . import notes, plain
from .chart import Chart
from .rules import Problem, check
from .settings import Foundation, PatternSettings, RowMethod, RowStart, Technique

SC = "sc blo"
MDC = "mdc"
ANCH_DC = "anch-dc"


@dataclass(frozen=True)
class RowInstruction:
    number: int
    color: str
    text: str
    stitches: tuple[str, ...]
    """Chart stitches in working order (edge stitches not included)."""

    stitch_count: int
    """All stitches in the row, edges included."""

    counts: dict[str, int] = field(default_factory=dict)
    steps: tuple[plain.Step, ...] = ()
    """The row as plain-English steps (labels for buttons, sentences for beginners)."""

    plain: str = ""
    """The whole row in plain English, no abbreviations."""


@dataclass(frozen=True)
class Pattern:
    chart: Chart
    settings: PatternSettings
    rows: tuple[RowInstruction, ...]
    problems: tuple[Problem, ...]
    notes: tuple[str, ...]
    abbreviations: dict[str, str]
    stitch_guide: dict[str, str]
    finishing: str

    @property
    def ok(self) -> bool:
        return not self.problems

    @property
    def tails(self) -> int:
        if self.settings.row_method is RowMethod.CONTINUOUS:
            return 4  # a start and end tail for each color
        return 2 * len(self.rows)


# ----- stitch sequence ------------------------------------------------------------


def row_stitches(chart: Chart, r: int, settings: PatternSettings) -> tuple[str, ...]:
    """The chart stitches of row r (0-based, bottom first) in the order they are worked."""
    columns = range(chart.width) if settings.left_handed else range(chart.width - 1, -1, -1)
    out = []
    for c in columns:
        if chart.has_mdc(r, c):
            out.append(MDC)
        elif (
            settings.technique is Technique.REVERSIBLE
            and r >= 2
            and chart.has_mdc(r - 1, c)
        ):
            out.append(ANCH_DC)
        else:
            out.append(SC)
    return tuple(out)


def _runs(stitches: tuple[str, ...]) -> list[tuple[str, int]]:
    runs: list[tuple[str, int]] = []
    for st in stitches:
        if runs and runs[-1][0] == st:
            runs[-1] = (st, runs[-1][1] + 1)
        else:
            runs.append((st, 1))
    return runs


def _phrase(run: tuple[str, int]) -> str:
    st, n = run
    return f"{st} in next st" if n == 1 else f"{st} in next {n} sts"


def _best_repeat(runs: list[tuple[str, int]]) -> tuple[int, int, int] | None:
    """Find (start, unit_length, times) of the repeat that saves the most words."""
    best: tuple[int, int, int] | None = None
    best_saved = 0
    n = len(runs)
    for unit in range(1, n // 2 + 1):
        for start in range(0, n - 2 * unit + 1):
            times = 1
            while (
                start + (times + 1) * unit <= n
                and runs[start + times * unit: start + (times + 1) * unit] == runs[start: start + unit]
            ):
                times += 1
            saved = (times - 1) * unit
            if times >= 2 and saved > best_saved:
                best, best_saved = (start, unit, times), saved
    return best


def describe_stitches(stitches: tuple[str, ...]) -> str:
    """Written form of a stitch sequence, using '*...; rep from *' for the biggest repeat."""
    runs = _runs(stitches)
    if not runs:
        return ""
    rep = _best_repeat(runs)
    if rep is None or len(runs) < 2:
        return ", ".join(_phrase(r) for r in runs)
    start, unit, times = rep
    parts = [_phrase(r) for r in runs[:start]]
    body = ", ".join(_phrase(r) for r in runs[start:start + unit])
    more = times - 1
    parts.append(f"*{body}; rep from * {more} more time{'s' if more > 1 else ''}")
    parts.extend(_phrase(r) for r in runs[start + unit * times:])
    return ", ".join(parts)


# ----- row text -------------------------------------------------------------------


def _start_phrase(settings: PatternSettings, color: str, row_no: int) -> str:
    if settings.row_method is RowMethod.CONTINUOUS and row_no > 2:
        parts = [
            f"Pick up {color} where you left it at the starting edge (end of row {row_no - 2}), "
            "letting the carried strand lie flat behind the work",
            "sc in first st (border st, both loops)",
        ]
    elif settings.row_start is RowStart.SL_ST_CH1:
        parts = [
            f"Join {color} with a sl st in first st, ch 1 (does not count as a st)",
            "sc in same st (border st, both loops)",
        ]
    else:
        parts = [f"Join {color} with a standing sc in first st (border st, both loops)"]
    remaining = settings.edge_stitches - 1
    if remaining > 0:
        plural = "s" if remaining > 1 else ""
        parts.append(f"sc in next {remaining} st{plural} (border st{plural}, both loops)")
    return ", ".join(parts)


def _end_phrase(settings: PatternSettings, row_no: int, height: int) -> tuple[str, str]:
    e = settings.edge_stitches
    edge = f"sc in last {e} sts (border sts, both loops)" if e > 1 else "sc in last st (border st, both loops)"
    if settings.row_method is RowMethod.CONTINUOUS and row_no + 2 <= height:
        tail = (
            f"Do not fasten off. Bring the yarn back to the starting edge and leave it hanging, "
            f"to be used again in row {row_no + 2}."
        )
    else:
        tail = f"Fasten off, leaving a tail of {notes.tail_length(settings)}."
    return edge, tail


def _counts(stitches: tuple[str, ...], edges: int) -> dict[str, int]:
    c = Counter(stitches)
    c["sc (border)"] = 2 * edges
    return dict(c)


def build_pattern(chart: Chart, settings: PatternSettings | None = None) -> Pattern:
    """Write the full pattern. Check ``pattern.ok`` / ``pattern.problems`` before using it."""
    settings = settings or PatternSettings()
    problems = tuple(check(chart, settings))
    total = chart.width + 2 * settings.edge_stitches
    rows: list[RowInstruction] = []

    for r in range(chart.height):
        row_no = r + 1
        color = settings.color_names[chart.row_color(r)]
        if r == 0:
            stitches = ("sc",) * chart.width
            start = (
                f"With {color}, work {total} fsc. "
                if settings.foundation is Foundation.FSC
                else f"With {color}, ch {total + 1}. Sc in 2nd ch from hook and in each ch across. "
            )
            text = (
                start
                + (
                    "Do not fasten off. Bring the yarn back to the starting edge and leave it "
                    "hanging, to be used again in row 3."
                    if settings.row_method is RowMethod.CONTINUOUS and chart.height >= 3
                    else f"Fasten off, leaving a tail of {notes.tail_length(settings)}."
                )
                + f" ({total} sts)"
            )
            counts = {"sc": total}
        else:
            stitches = row_stitches(chart, r, settings)
            start = _start_phrase(settings, color, row_no)
            middle = describe_stitches(stitches)
            end, tail = _end_phrase(settings, row_no, chart.height)
            body = ", ".join(p for p in (start, middle, end) if p)
            text = f"{body}. {tail} ({total} sts)"
            counts = _counts(stitches, settings.edge_stitches)
        steps = plain.row_steps(row_no, color, stitches, total, settings, chart.height)
        rows.append(RowInstruction(row_no, color, text, stitches, total, counts, tuple(steps),
                                   plain.row_plain(row_no, color, steps, total, settings)))

    return Pattern(
        chart=chart,
        settings=settings,
        rows=tuple(rows),
        problems=problems,
        notes=tuple(notes.setting_notes(settings)),
        abbreviations=dict(notes.ABBREVIATIONS),
        stitch_guide={
            k: v
            for k, v in notes.STITCHES.items()
            if (k != "anch-dc" or settings.technique is Technique.REVERSIBLE)
            and (k != "fsc" or settings.foundation is Foundation.FSC)
        },
        finishing=notes.FINISHING_NOTES[settings.finishing],
    )


def render_text(pattern: Pattern) -> str:
    """A plain-text version of the whole pattern."""
    s = pattern.settings
    out = [
        "OVERLAY MOSAIC PATTERN",
        f"Size: {pattern.chart.width} chart stitches + {s.edge_stitches} border st(s) each side, "
        f"{pattern.chart.height} rows",
        f"Colors: {s.color_names[0]} (odd rows), {s.color_names[1]} (even rows)",
        "",
    ]
    if pattern.problems:
        out.append("THIS CHART CAN'T BE CROCHETED YET. Fix these squares first:")
        for p in pattern.problems:
            out.append(f"  Row {p.row}, column {p.column} from the left: {p.message}")
        out.append("")
    out.append("ABOUT THIS PATTERN")
    out.extend(f"- {n}" for n in pattern.notes)
    out += ["", "ABBREVIATIONS (US terms)"]
    out.extend(f"  {k}: {v}" for k, v in pattern.abbreviations.items())
    out += ["", "STITCH GUIDE"]
    out.extend(f"  {k}: {v}" for k, v in pattern.stitch_guide.items())
    out += ["", "CHART (top row first; row 1 is at the bottom)"]
    preview = pattern.chart.with_edges(s.edge_stitches).to_strings()
    for i, line in enumerate(preview):
        out.append(f"  {line}  {pattern.chart.height - i}")
    if s.technique is Technique.REVERSIBLE:
        out += ["", "BACK OF THE WORK (as seen from the back)"]
        back = pattern.chart.back_view().with_edges(s.edge_stitches).to_strings()
        for i, line in enumerate(back):
            out.append(f"  {line}  {pattern.chart.height - i}")
    out += ["", "INSTRUCTIONS"]
    for row in pattern.rows:
        out.append(f"Row {row.number} ({row.color}): {row.text}")
    out += ["", "ROW BY ROW IN PLAIN ENGLISH"]
    for row in pattern.rows:
        out.append(f"Row {row.number}: {row.plain}")
    out += ["", "FINISHING", pattern.finishing]
    return "\n".join(out) + "\n"
