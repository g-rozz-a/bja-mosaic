"""Turn a photo (plus optional lettering) into a chart that can be crocheted.

Steps:

1. Open the image safely, shrink it to the chosen number of stitches and rows,
   and split it into light and dark at a threshold (picked automatically
   unless one is given).
2. Stamp any text on top using the 5x7 stitch font.
3. Make it crochetable. Every overlay mosaic rule is about squares directly
   above and below each other, so each column is fixed on its own, with a
   small dynamic program that changes as few squares as possible. Squares
   whose brightness was close to the threshold are cheapest to change, and
   lettering is the most expensive, so the picture and text keep their shape.

The photo never leaves the machine: everything happens in memory.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

import numpy as np
from PIL import Image, ImageOps

from . import font5x7
from .chart import Chart
from .settings import Technique
from .twotone import two_tone

ALLOWED_FORMATS = ("PNG", "JPEG", "WEBP", "GIF", "BMP", "TIFF")
MAX_INPUT_PIXELS = 50_000_000  # refuse anything larger (guards against decompression bombs)
MAX_STITCHES = 400
MAX_ROWS = 600

TEXT_WEIGHT = 1000.0
ANCHORS = ("top", "bottom", "center", "left", "right",
           "top-left", "top-right", "bottom-left", "bottom-right")


@dataclass(frozen=True)
class TextOverlay:
    text: str
    height_rows: int = 14
    """Wanted letter height in rows. Rounded down to a multiple of 7 (the font height)."""

    position: str = "bottom"
    """One of ANCHORS. Ignored when ``x`` and ``y`` are given."""

    margin: int = 3
    """Stitches/rows between the text and the chart edge when using ``position``."""

    x: int | None = None
    """Left edge of the text, in stitches from the left of the chart."""

    y: int | None = None
    """Top edge of the text, in rows from the top of the chart."""

    color: str = "auto"
    """'A', 'B', or 'auto' (the opposite of whatever is mostly behind the text)."""

    box: int = 0
    """Overlay only: a solid box of the other color this many stitches around the text."""

    placement: str = "band"
    """'band' (recommended): add new rows of plain background for the text, so it never mixes
    with the picture. 'overlay': draw the text on top of the picture."""


@dataclass(frozen=True)
class PhotoOptions:
    width: int
    """Chart width in stitches (edge stitches are added on top of this)."""

    rows: int | None = None
    """Chart height in rows. Leave out to keep the photo's proportions."""

    gauge: tuple[float, float] | None = None
    """(stitches, rows) in the same measured square, e.g. (18, 20) per 4 in. None = square stitches."""

    threshold: int | None = None
    """0-255 brightness split between the two colors. None = choose automatically."""

    light_color: str = "auto"
    """Which yarn the light parts of the photo become: 'A', 'B', or 'auto'.

    'auto' makes Color A the background (whichever shade fills most of the
    picture's outer edge), since row 1 is always Color A.
    """

    technique: Technique = Technique.STANDARD
    texts: tuple[TextOverlay, ...] = ()

    style: str = "detailed"
    """'detailed' (recommended for photos): shapes plus outlines, judged against their
    surroundings. 'silhouette': one brightness cut-off, best for logos and drawings that
    already have two clear colors."""

    detail: int = 4
    """Detailed style only: 1 (bold shapes, few lines) to 5 (fine lines and small shapes)."""

    plain_background: bool = False
    """Detailed style only: make the background one solid color and outline the subject."""

    def __post_init__(self) -> None:
        if not 4 <= self.width <= MAX_STITCHES:
            raise ValueError(f"width must be between 4 and {MAX_STITCHES} stitches")
        if self.rows is not None and not 4 <= self.rows <= MAX_ROWS:
            raise ValueError(f"rows must be between 4 and {MAX_ROWS}")
        if self.threshold is not None and not 0 <= self.threshold <= 255:
            raise ValueError("threshold must be between 0 and 255")
        if self.light_color not in ("A", "B", "auto"):
            raise ValueError("light_color must be 'A', 'B' or 'auto'")
        if self.gauge is not None and (self.gauge[0] <= 0 or self.gauge[1] <= 0):
            raise ValueError("gauge values must be positive")
        if self.style not in ("detailed", "silhouette"):
            raise ValueError("style must be 'detailed' or 'silhouette'")
        if not 1 <= self.detail <= 5:
            raise ValueError("detail must be between 1 and 5")


@dataclass(frozen=True)
class PhotoResult:
    chart: Chart
    """The crochetable chart."""

    target: Chart
    """The picture before the crochetable pass (may break the rules)."""

    changed: tuple[tuple[int, int], ...]
    """(row, column) of every square the pass changed; row 1 is the bottom, column 1 the left."""

    threshold: int
    text_boxes: tuple[tuple[int, int, int, int], ...] = field(default=())
    colors: tuple[str, str] = ("#1f3a2b", "#f2b233")
    """Suggested yarn colors from the photo: (Color A / background, Color B / design)."""
    """(left column, top row from top, width, height) of each text block, 0-based."""


# ----- loading -------------------------------------------------------------------


def load_rgb(source: str | Path | BinaryIO) -> Image.Image:
    """Open an image safely and return it upright, in RGB, on a white background."""
    with Image.open(source, formats=ALLOWED_FORMATS) as img:
        if img.width * img.height > MAX_INPUT_PIXELS:
            raise ValueError("that image is too large; please use one under 50 megapixels")
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA", "P", "PA"):
            rgba = img.convert("RGBA")
            background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            img = Image.alpha_composite(background, rgba)
        return img.convert("RGB")


def load_grayscale(source: str | Path | BinaryIO) -> Image.Image:
    """Open an image safely and return it upright, in grayscale, on a white background."""
    return load_rgb(source).convert("L")


# ----- colors -----------------------------------------------------------------------


def _hex(rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*(int(v) for v in rgb[:3]))


def _relative_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = out
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: str, b: str) -> float:
    """WCAG contrast ratio between two #rrggbb colors (1 = identical, 21 = black on white)."""
    la, lb = sorted((_relative_luminance(a), _relative_luminance(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


@dataclass(frozen=True)
class ColorSuggestion:
    background: str
    """Color A: the yarn for the background (whatever fills most of the picture's edge)."""

    design: str
    """Color B: the yarn for the design."""

    contrast: float
    light_is_background: bool
    threshold: int


def suggest_colors(rgb: Image.Image, threshold: int | None = None) -> ColorSuggestion:
    """Pick the main color of the light parts and of the dark parts of a picture.

    The picture is split into light and dark at the same threshold the chart
    uses, reduced to a small palette, and the most common palette color on
    each side is chosen. The side that fills most of the picture's edge
    becomes the background (Color A).
    """
    thumb = rgb.copy()
    thumb.thumbnail((256, 256), Image.Resampling.BOX)
    lum = np.asarray(thumb.convert("L"), dtype=np.uint8)
    thr = threshold if threshold is not None else otsu_threshold(lum)
    light = lum >= thr
    quant = thumb.quantize(colors=16, method=Image.Quantize.MEDIANCUT)
    idx = np.asarray(quant)
    palette = np.array(quant.getpalette()[: 16 * 3]).reshape(-1, 3)

    def main_color(mask: np.ndarray, fallback: str) -> str:
        if not mask.any():
            return fallback
        counts = np.bincount(idx[mask].ravel(), minlength=len(palette))
        return _hex(palette[int(np.argmax(counts))])

    light_color = main_color(light, "#f2b233")
    dark_color = main_color(~light, "#1f3a2b")
    border = np.concatenate([light[0], light[-1], light[:, 0], light[:, -1]])
    light_bg = bool(border.mean() > 0.5)
    bg, design = (light_color, dark_color) if light_bg else (dark_color, light_color)
    return ColorSuggestion(bg, design, contrast_ratio(bg, design), light_bg, thr)


def _readable_pair(light_hex: str, dark_hex: str, minimum: float = 3.5) -> tuple[str, str]:
    """Nudge two yarn colors apart (lighter and darker) until they contrast enough."""
    def mix(hex_color: str, toward: int, t: float) -> str:
        h = hex_color.lstrip("#")
        rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
        return _hex([round(c + (toward - c) * t) for c in rgb])
    for step in range(11):
        t = step / 10
        a, b = mix(light_hex, 255, t), mix(dark_hex, 0, t)
        if contrast_ratio(a, b) >= minimum:
            return a, b
    return "#ffffff", "#000000"


def _class_colors(rgb: Image.Image, light: np.ndarray) -> tuple[str, str]:
    """The typical photo color of the light squares and of the dark squares."""
    h, w = light.shape
    small = np.asarray(rgb.resize((w, h), Image.Resampling.BOX), dtype=np.float64)

    def typical(mask: np.ndarray, fallback: str) -> str:
        if not mask.any():
            return fallback
        return _hex(np.median(small[mask], axis=0))

    return typical(light, "#f2e6c8"), typical(~light, "#1f3a2b")


def _target_size(img: Image.Image, opts: PhotoOptions) -> tuple[Image.Image, int]:
    """Crop (if both sizes are fixed) and work out the number of rows."""
    # How tall one row is compared with how wide one stitch is.
    row_per_stitch = 1.0 if opts.gauge is None else opts.gauge[0] / opts.gauge[1]
    if opts.rows is None:
        rows = round(opts.width * img.height / img.width / row_per_stitch)
        rows = max(4, min(MAX_ROWS, rows))
        return img, rows
    wanted = opts.width / (opts.rows * row_per_stitch)  # physical width / height
    have = img.width / img.height
    if have > wanted:  # too wide: trim the sides
        new_w = round(img.height * wanted)
        left = (img.width - new_w) // 2
        img = img.crop((left, 0, left + new_w, img.height))
    elif have < wanted:  # too tall: trim top and bottom
        new_h = round(img.width / wanted)
        top = (img.height - new_h) // 2
        img = img.crop((0, top, img.width, top + new_h))
    return img, opts.rows


def otsu_threshold(values: np.ndarray) -> int:
    """Classic Otsu split of 0-255 values into two groups."""
    hist = np.bincount(values.ravel(), minlength=256).astype(np.float64)
    total = hist.sum()
    levels = np.arange(256)
    w0 = np.cumsum(hist)
    w1 = total - w0
    m0 = np.cumsum(hist * levels)
    mean_all = m0[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        between = (mean_all * w0 / total - m0) ** 2 / (w0 * w1 / total)
    between[~np.isfinite(between)] = -1
    return int(np.argmax(between)) + 1


# ----- text ------------------------------------------------------------------------


def _place_text(t: TextOverlay, grid_w: int, grid_h: int, tw: int, th: int) -> tuple[int, int]:
    if t.x is not None and t.y is not None:
        return t.x, t.y
    if t.position not in ANCHORS:
        raise ValueError(f"position must be one of {', '.join(ANCHORS)}")
    m = t.margin + t.box
    x = (grid_w - tw) // 2
    y = (grid_h - th) // 2
    if "left" in t.position:
        x = m
    if "right" in t.position:
        x = grid_w - tw - m
    if "top" in t.position:
        y = m
    if "bottom" in t.position:
        y = grid_h - th - m
    return x, y


def _ink(t: TextOverlay) -> np.ndarray:
    scale = max(1, t.height_rows // font5x7.GLYPH_HEIGHT)
    return np.array(font5x7.render(t.text, scale=scale, spacing=1, line_gap=2), dtype=bool)


def _violations(block_top_first: np.ndarray, bottom_row: int) -> int:
    """Count stacked covered squares in a block whose lowest row is ``bottom_row`` (0-based)."""
    rows = block_top_first[::-1]
    parity = (bottom_row + np.arange(rows.shape[0])) % 2
    covered = rows != parity[:, None]
    return int((covered[:-1] & covered[1:]).sum())


def _add_text_band(
    colors: np.ndarray, weights: np.ndarray, t: TextOverlay
) -> tuple[np.ndarray, np.ndarray, tuple[int, int, int, int], int]:
    """Insert new rows holding only the text, in the background color around it.

    The band has an even number of rows, so every picture row keeps its color
    parity and the picture is not disturbed.
    """
    if t.position not in ANCHORS:
        raise ValueError(f"position must be one of {', '.join(ANCHORS)}")
    ink = _ink(t)
    th, tw = ink.shape
    grid_h, grid_w = colors.shape
    pad = t.margin
    if tw + 2 * pad > grid_w:
        raise ValueError(
            f"the text {t.text!r} needs {tw + 2 * pad} stitches across and the chart is only "
            f"{grid_w} wide; make the letters smaller, use fewer letters, or make the chart wider"
        )

    if t.y is not None:
        at = max(0, min(grid_h, t.y))
    elif "top" in t.position:
        at = 0
    elif "bottom" in t.position:
        at = grid_h
    else:
        at = grid_h // 2

    # Background for the band: the color that fills the picture rows next to it.
    near = colors[max(0, at - 3):at + 3]
    if t.color in ("A", "B"):
        ink_color = 0 if t.color == "A" else 1
    elif t.color == "auto":
        ink_color = 1 - int(round(near.mean()))
    else:
        raise ValueError("text color must be 'A', 'B' or 'auto'")
    bg = 1 - ink_color

    # One spare row lets the letters sit on either row color. The band height stays
    # even, so the picture rows above and below keep their color parity.
    band_h = th + 2 * pad + 1
    band_h += band_h % 2
    if t.x is not None:
        x = max(0, min(grid_w - tw, t.x))
    elif "left" in t.position:
        x = pad
    elif "right" in t.position:
        x = grid_w - tw - pad
    else:
        x = (grid_w - tw) // 2
    # Try the letters one row higher or lower and keep whichever needs fewer squares
    # changed: strokes that start on the right row color crochet exactly as drawn.
    bottom_row = grid_h - at  # 0-based row number (from the bottom) of the band's lowest row
    best = None
    for top in (pad, pad + 1):
        candidate = np.full((band_h, grid_w), bg, dtype=colors.dtype)
        candidate[top:top + th, x:x + tw][ink] = ink_color
        score = _violations(candidate, bottom_row)
        if best is None or score < best[0]:
            best = (score, top, candidate)
    _, top, band = best
    band_w = np.full((band_h, grid_w), TEXT_WEIGHT)

    colors = np.concatenate([colors[:at], band, colors[at:]])
    weights = np.concatenate([weights[:at], band_w, weights[at:]])
    return colors, weights, (x, at + top, tw, th), at


def _stamp_text(colors: np.ndarray, weights: np.ndarray, t: TextOverlay) -> tuple[int, int, int, int]:
    ink = _ink(t)
    th, tw = ink.shape
    grid_h, grid_w = colors.shape
    x, y = _place_text(t, grid_w, grid_h, tw, th)
    b = t.box
    if x - b < 0 or y - b < 0 or x + tw + b > grid_w or y + th + b > grid_h:
        raise ValueError(
            f"the text {t.text!r} needs {tw + 2 * b} stitches by {th + 2 * b} rows and doesn't fit "
            "there; make it smaller, move it, or make the chart bigger"
        )
    region = colors[y - b:y + th + b, x - b:x + tw + b]
    if t.color == "auto":
        ink_color = 0 if region.mean() >= 0.5 else 1
    elif t.color in ("A", "B"):
        ink_color = 0 if t.color == "A" else 1
    else:
        raise ValueError("text color must be 'A', 'B' or 'auto'")
    if b:
        region[:] = 1 - ink_color
        weights[y - b:y + th + b, x - b:x + tw + b] = TEXT_WEIGHT
    sub = colors[y:y + th, x:x + tw]
    sub[ink] = ink_color
    weights[y:y + th, x:x + tw][ink] = TEXT_WEIGHT
    return (x - b, y - b, tw + 2 * b, th + 2 * b)


# ----- the crochetable pass ---------------------------------------------------------


def make_crochetable(
    cells_bottom_first: np.ndarray,
    weights_bottom_first: np.ndarray | None = None,
    technique: Technique = Technique.STANDARD,
) -> np.ndarray:
    """Return the closest grid (by weighted squares changed) that obeys every rule.

    Works on all columns at once. For each row the state is whether the
    previous row's square was "covered" (showing the other color).
    """
    target = np.asarray(cells_bottom_first, dtype=np.int8)
    h, w = target.shape
    weights = np.ones((h, w)) if weights_bottom_first is None else np.asarray(weights_bottom_first, float)

    forced_plain = np.zeros(h, dtype=bool)
    forced_plain[0] = True
    forced_plain[h - 1] = True
    if technique is Technique.REVERSIBLE and h >= 2:
        forced_plain[h - 2] = True

    inf = np.inf
    # dp[s] = best cost so far when the current row's square is covered (s=1) or not (s=0)
    dp = np.full((2, w), inf)
    back = np.zeros((h, 2, w), dtype=np.int8)  # previous state chosen
    for r in range(h):
        own = r % 2
        new = np.full((2, w), inf)
        for s in (0, 1):  # s = covered?
            if s and forced_plain[r]:
                continue
            value = own ^ s
            cost = np.where(target[r] == value, 0.0, weights[r])
            if r == 0:
                new[s] = cost
                continue
            prev_options = dp.copy()
            if s:
                prev_options[1] = inf  # covered above covered is not allowed
            choice = np.argmin(prev_options, axis=0)
            new[s] = prev_options[choice, np.arange(w)] + cost
            back[r, s] = choice
        dp = new

    state = np.argmin(dp, axis=0)
    out = np.empty((h, w), dtype=np.int8)
    for r in range(h - 1, -1, -1):
        out[r] = (r % 2) ^ state
        state = back[r, state, np.arange(w)]
    return out


# ----- the whole pipeline ------------------------------------------------------------


def _detailed(rgb: Image.Image, opts: PhotoOptions, rows: int):
    result = two_tone(rgb, opts.width, rows, opts.detail, opts.plain_background)
    # Squares the conversion is sure about cost more to change in the crochet fix.
    return result.light, 1.0 + 3.0 * np.minimum(result.strength, 3.0)


def photo_to_chart(source: str | Path | BinaryIO, opts: PhotoOptions) -> PhotoResult:
    rgb = load_rgb(source)
    if opts.style == "detailed":
        return _photo_to_chart_detailed(rgb, opts)
    img = rgb.convert("L")
    img, rows = _target_size(img, opts)
    small = img.resize((opts.width, rows), Image.Resampling.BOX)
    lum = np.asarray(small, dtype=np.uint8)
    thr = opts.threshold if opts.threshold is not None else otsu_threshold(lum)

    light = lum >= thr
    light_color = opts.light_color
    if light_color == "auto":
        border = np.concatenate([light[0], light[-1], light[:, 0], light[:, -1]])
        light_color = "A" if border.mean() > 0.5 else "B"
    colors = (light if light_color == "B" else ~light).astype(np.int8)  # top-first

    suggestion = suggest_colors(rgb, thr)
    light_hex, dark_hex = (
        (suggestion.background, suggestion.design) if suggestion.light_is_background
        else (suggestion.design, suggestion.background)
    )
    yarns = (light_hex, dark_hex) if light_color == "A" else (dark_hex, light_hex)

    if opts.rows is None and rows < MAX_ROWS:
        # The top row can only show its own color. If that isn't the color
        # along the picture's top edge, add one row so it is.
        top_row_color = (rows - 1) % 2
        if round(colors[0].mean()) != top_row_color:
            small = img.resize((opts.width, rows + 1), Image.Resampling.BOX)
            lum = np.asarray(small, dtype=np.uint8)
            light = lum >= thr
            colors = (light if light_color == "B" else ~light).astype(np.int8)
            rows += 1
    # Squares close to the threshold are cheap to change; clear-cut ones cost more.
    weights = 1.0 + np.abs(lum.astype(float) - thr) / 16.0
    return _finish(colors, weights, opts, thr, yarns)


def _photo_to_chart_detailed(rgb: Image.Image, opts: PhotoOptions) -> PhotoResult:
    crop, rows = _target_size(rgb, opts)
    light, weights = _detailed(crop, opts, rows)
    light_color = opts.light_color
    if light_color == "auto":
        border = np.concatenate([light[0], light[-1], light[:, 0], light[:, -1]])
        light_color = "A" if border.mean() > 0.5 else "B"

    def to_colors(lt: np.ndarray) -> np.ndarray:
        return (lt if light_color == "B" else ~lt).astype(np.int8)  # top-first

    colors = to_colors(light)
    if opts.rows is None and rows < MAX_ROWS and round(colors[0].mean()) != (rows - 1) % 2:
        # The top row can only show its own color; repeat the top row once so it lines up.
        light = np.concatenate([light[:1], light])
        weights = np.concatenate([weights[:1], weights])
        colors = to_colors(light)

    light_hex, dark_hex = _readable_pair(*_class_colors(crop, light))
    yarns = (light_hex, dark_hex) if light_color == "A" else (dark_hex, light_hex)
    return _finish(colors, weights, opts, -1, yarns)


def _finish(colors: np.ndarray, weights: np.ndarray, opts: PhotoOptions, thr: int,
            yarns: tuple[str, str]) -> PhotoResult:
    boxes = []
    band_at_top = False
    for t in opts.texts:
        if t.placement == "band":
            old_h = colors.shape[0]
            colors, weights, box, at = _add_text_band(colors, weights, t)
            added = colors.shape[0] - old_h
            band_at_top = band_at_top or at == 0
            # text placed earlier that sits below the new band moves down with it
            boxes = [(bx, by + added if by >= at else by, bw, bh) for bx, by, bw, bh in boxes]
        elif t.placement == "overlay":
            box = _stamp_text(colors, weights, t)
        else:
            raise ValueError("text placement must be 'band' or 'overlay'")
        boxes.append(box)
    boxes = tuple(boxes)

    # The top row can only show its own color. If a band at the top put the
    # wrong color there, repeat that row once so the parity lines up.
    if band_at_top and round(colors[0].mean()) != (colors.shape[0] - 1) % 2 and colors.shape[0] < MAX_ROWS:
        colors = np.concatenate([colors[:1], colors])
        weights = np.concatenate([weights[:1], weights])
        boxes = tuple((bx, by + 1, bw, bh) for bx, by, bw, bh in boxes)

    target_bf = colors[::-1]
    fixed_bf = make_crochetable(target_bf, weights[::-1], opts.technique)
    diff = np.argwhere(fixed_bf != target_bf)
    changed = tuple(sorted((int(r) + 1, int(c) + 1) for r, c in diff))

    return PhotoResult(
        chart=Chart.from_rows(fixed_bf.tolist()),
        target=Chart.from_rows(target_bf.tolist()),
        changed=changed,
        threshold=thr,
        text_boxes=boxes,
        colors=yarns,
    )
