"""Command line: python -m bja_mosaic.photo_cli PHOTO --width 120 --out my-blanket

Writes chart.txt, pattern.txt and preview.png (before | after, with changed
squares marked) into the output folder. Nothing is uploaded anywhere.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import PatternSettings, Technique, build_pattern, render_text
from .photo import ANCHORS, PhotoOptions, TextOverlay, photo_to_chart
from .preview import render_chart, side_by_side


def _gauge(value: str) -> tuple[float, float]:
    try:
        sts, rows = value.lower().split("x")
        return float(sts), float(rows)
    except ValueError:
        raise argparse.ArgumentTypeError("gauge looks like 18x20 (stitches x rows in the same square)") from None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bja_mosaic.photo_cli", description="Make an overlay mosaic chart from a photo.")
    ap.add_argument("photo", type=Path)
    ap.add_argument("--width", type=int, required=True, help="chart width in stitches")
    ap.add_argument("--rows", type=int, help="chart height in rows (default: keep the photo's shape)")
    ap.add_argument("--gauge", type=_gauge, help="your swatch, e.g. 18x20 stitches x rows per 4 in")
    ap.add_argument("--threshold", type=int, help="0-255 light/dark split (default: automatic)")
    ap.add_argument("--light", choices=["A", "B", "auto"], default="auto", help="yarn for the light parts")
    ap.add_argument("--technique", choices=[t.value for t in Technique], default=Technique.STANDARD.value)
    ap.add_argument("--text", help="lettering to add; use \\n for a new line")
    ap.add_argument("--text-height", type=int, default=14, help="letter height in rows (multiples of 7)")
    ap.add_argument("--text-position", choices=ANCHORS, default="bottom")
    ap.add_argument("--text-colour", choices=["A", "B", "auto"], default="auto")
    ap.add_argument("--text-box", type=int, default=0, help="overlay only: solid box around the text, in stitches")
    ap.add_argument("--text-placement", choices=["band", "overlay"], default="band",
                    help="band (default): add clean rows for the text; overlay: draw on the picture")
    ap.add_argument("--colours", nargs=2, metavar=("HEX_A", "HEX_B"),
                    help="preview colours (default: the two main colours of the photo)")
    ap.add_argument("--names", nargs=2, metavar=("A", "B"), default=["Colour A", "Colour B"])
    ap.add_argument("--out", type=Path, required=True, help="folder for the results")
    args = ap.parse_args(argv)

    try:
        texts = ()
        if args.text:
            texts = (TextOverlay(
                args.text.replace("\\n", "\n"), height_rows=args.text_height, position=args.text_position,
                colour=args.text_colour, box=args.text_box, placement=args.text_placement,
            ),)
        technique = Technique(args.technique)
        opts = PhotoOptions(
            width=args.width, rows=args.rows, gauge=args.gauge, threshold=args.threshold,
            light_colour=args.light, technique=technique, texts=texts,
        )
        result = photo_to_chart(args.photo, opts)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    args.out.mkdir(parents=True, exist_ok=True)
    settings = PatternSettings(technique=technique, colour_names=(args.names[0], args.names[1]))
    pattern = build_pattern(result.chart, settings)
    (args.out / "chart.txt").write_text("\n".join(result.chart.to_strings()) + "\n", encoding="utf-8")
    (args.out / "pattern.txt").write_text(render_text(pattern), encoding="utf-8")

    row_h = 1.0 if args.gauge is None else args.gauge[0] / args.gauge[1]
    colours = (args.colours[0], args.colours[1]) if args.colours else result.colours
    cell = max(3, min(10, 900 // result.chart.width))
    before = render_chart(result.target, colours, cell, row_h)
    after = render_chart(result.chart, colours, cell, row_h, marks=result.changed)
    side_by_side(before, after).save(args.out / "preview.png")
    if technique is Technique.REVERSIBLE:
        render_chart(result.chart.back_view(), colours, cell, row_h).save(args.out / "back.png")

    print(
        f"{result.chart.width} stitches x {result.chart.height} rows, threshold {result.threshold}. "
        f"Suggested yarns: {colours[0]} (A, background) and {colours[1]} (B, design). "
        f"{len(result.changed)} squares adjusted to make it crochetable (marked in preview.png). "
        f"Files written to {args.out}/"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
