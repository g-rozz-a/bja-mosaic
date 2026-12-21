"""Command line: python -m bja_mosaic CHART.txt [options]

The chart file is drawn like a picture, top row first, using '.' for
Colour A and '#' for Colour B (change with --symbols).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import Chart, Finishing, Foundation, PatternSettings, RowMethod, RowStart, Technique, build_pattern, render_text


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bja_mosaic", description="Write an overlay mosaic pattern from a chart.")
    ap.add_argument("chart", type=Path, help="text file, top row first")
    ap.add_argument("--symbols", default=".#", help="two characters for Colour A and Colour B (default .#)")
    ap.add_argument("--technique", choices=[t.value for t in Technique], default=Technique.STANDARD.value)
    ap.add_argument("--row-method", choices=[m.value for m in RowMethod], default=RowMethod.CUT.value)
    ap.add_argument("--row-start", choices=[s.value for s in RowStart], default=RowStart.STANDING_SC.value)
    ap.add_argument("--foundation", choices=[f.value for f in Foundation], default=Foundation.FSC.value)
    ap.add_argument("--finishing", choices=[f.value for f in Finishing], default=Finishing.FRINGE.value)
    ap.add_argument("--edge-stitches", type=int, default=1)
    ap.add_argument("--left-handed", action="store_true")
    ap.add_argument("--colours", nargs=2, metavar=("A", "B"), default=["Colour A", "Colour B"])
    args = ap.parse_args(argv)

    if len(args.symbols) != 2:
        ap.error("--symbols needs exactly two characters")
    lines = [ln.rstrip("\n") for ln in args.chart.read_text(encoding="utf-8").splitlines() if ln.strip()]
    try:
        chart = Chart.from_strings(lines, (args.symbols[0], args.symbols[1]))
        settings = PatternSettings(
            technique=Technique(args.technique),
            row_method=RowMethod(args.row_method),
            row_start=RowStart(args.row_start),
            finishing=Finishing(args.finishing),
            foundation=Foundation(args.foundation),
            edge_stitches=args.edge_stitches,
            left_handed=args.left_handed,
            colour_names=(args.colours[0], args.colours[1]),
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    pattern = build_pattern(chart, settings)
    sys.stdout.write(render_text(pattern))
    return 0 if pattern.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
