"""Draw charts as pictures, with changed squares marked."""

from __future__ import annotations

from PIL import Image, ImageDraw

from .chart import Chart

DEFAULT_COLOURS = ("#1f3a2b", "#f2b233")  # dark green and gold
MARK = "#e0218a"


def _rgb(hex_colour: str) -> tuple[int, int, int]:
    h = hex_colour.lstrip("#")
    if len(h) != 6:
        raise ValueError(f"colour {hex_colour!r} should look like #rrggbb")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def render_chart(
    chart: Chart,
    colours: tuple[str, str] = DEFAULT_COLOURS,
    cell: int = 8,
    row_height: float = 1.0,
    marks: tuple[tuple[int, int], ...] = (),
    grid: bool = True,
) -> Image.Image:
    """Picture of the chart's front. ``marks`` are (row, column), 1-based, row 1 at the bottom."""
    ch = max(1, round(cell * row_height))
    w, h = chart.width * cell, chart.height * ch
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    fill = [_rgb(colours[0]), _rgb(colours[1])]
    line = (128, 128, 128)
    for r in range(chart.height):
        y = (chart.height - 1 - r) * ch
        for c in range(chart.width):
            x = c * cell
            draw.rectangle([x, y, x + cell - 1, y + ch - 1], fill=fill[chart.cells[r][c]])
    if grid and cell >= 6:
        for c in range(1, chart.width):
            draw.line([c * cell, 0, c * cell, h], fill=line if c % 10 else (200, 200, 200))
        for r in range(1, chart.height):
            draw.line([0, h - r * ch, w, h - r * ch], fill=line if r % 10 else (200, 200, 200))
    if marks:
        rad = max(1, min(cell, ch) // 3)
        for row, col in marks:
            cx = (col - 1) * cell + cell // 2
            cy = (chart.height - row) * ch + ch // 2
            draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=_rgb(MARK))
    return img


def side_by_side(*images: Image.Image, gap: int = 16) -> Image.Image:
    w = sum(i.width for i in images) + gap * (len(images) - 1)
    h = max(i.height for i in images)
    out = Image.new("RGB", (w, h), (255, 255, 255))
    x = 0
    for i in images:
        out.paste(i, (x, 0))
        x += i.width + gap
    return out
