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
    ap.add_argument("--style", choices=["detailed", "silhouette"], default="detailed",
                    help="detailed (default): shapes and outlines, for photos; silhouette: one light/dark split")
    ap.add_argument("--detail", type=int, default=4, help="detailed style: 1 (bold) to 5 (fine)")
    ap.add_argument("--plain-background", action="store_true",
                    help="detailed style: make the background one color and outline the subject")
    ap.add_argument("--threshold", type=int, help="silhouette style: 0-255 light/dark split (default: automatic)")
    ap.add_argument("--light", choices=["A", "B", "auto"], default="auto", help="yarn for the light parts")
    ap.add_argument("--technique", choices=[t.value for t in Technique], default=Technique.STANDARD.value)
    ap.add_argument("--text", help="lettering to add; use \\n for a new line")
    ap.add_argument("--text-height", type=int, default=14, help="letter height in rows (multiples of 7)")
    ap.add_argument("--text-position", choices=ANCHORS, default="bottom")
    ap.add_argument("--text-color", choices=["A", "B", "auto"], default="auto")
    ap.add_argument("--text-box", type=int, default=0, help="overlay only: solid box around the text, in stitches")
    ap.add_argument("--text-placement", choices=["band", "overlay"], default="band",
                    help="band (default): add clean rows for the text; overlay: draw on the picture")
    ap.add_argument("--colors", nargs=2, metavar=("HEX_A", "HEX_B"),
                    help="preview colors (default: the two main colors of the photo)")
    ap.add_argument("--names", nargs=2, metavar=("A", "B"), default=["Color A", "Color B"])
    ap.add_argument("--out", type=Path, required=True, help="folder for the results")
    args = ap.parse_args(argv)

    try:
        texts = ()
        if args.text:
            texts = (TextOverlay(
                args.text.replace("\\n", "\n"), height_rows=args.text_height, position=args.text_position,
                color=args.text_color, box=args.text_box, placement=args.text_placement,
            ),)
        technique = Technique(args.technique)
        opts = PhotoOptions(
            width=args.width, rows=args.rows, gauge=args.gauge, threshold=args.threshold,
            light_color=args.light, technique=technique, texts=texts,
            style=args.style, detail=args.detail, plain_background=args.plain_background,
        )
        result = photo_to_chart(args.photo, opts)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    args.out.mkdir(parents=True, exist_ok=True)
    settings = PatternSettings(technique=technique, color_names=(args.names[0], args.names[1]))
    pattern = build_pattern(result.chart, settings)
    (args.out / "chart.txt").write_text("\n".join(result.chart.to_strings()) + "\n", encoding="utf-8")
    (args.out / "pattern.txt").write_text(render_text(pattern), encoding="utf-8")

    row_h = 1.0 if args.gauge is None else args.gauge[0] / args.gauge[1]
    colors = (args.colors[0], args.colors[1]) if args.colors else result.colors
    cell = max(3, min(10, 900 // result.chart.width))
    before = render_chart(result.target, colors, cell, row_h)
    after = render_chart(result.chart, colors, cell, row_h, marks=result.changed)
    side_by_side(before, after).save(args.out / "preview.png")
    if technique is Technique.REVERSIBLE:
        render_chart(result.chart.back_view(), colors, cell, row_h).save(args.out / "back.png")

    split = f", threshold {result.threshold}" if result.threshold >= 0 else ""
    print(
        f"{result.chart.width} stitches x {result.chart.height} rows{split}. "
        f"Suggested yarns: {colors[0]} (A, background) and {colors[1]} (B, design). "
        f"{len(result.changed)} squares adjusted to make it crochetable (marked in preview.png). "
        f"Files written to {args.out}/"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
