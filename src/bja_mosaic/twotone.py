"""Turn a full-color photo into a clear two-tone picture on the stitch grid.

The plain approach (one brightness cut-off for the whole photo) tends to give big
blocks of one color: a dark coat and a dark background merge, and the shapes inside
a bright area vanish. This module keeps the gist of the photo instead:

1. Simplify: shrink to a few pixels per stitch and smooth away texture and noise.
2. Fill: split light from dark using brightness *relative to the area around it*
   as well as overall brightness, so shapes inside a big dark or light area survive.
3. Outline: find strong color edges (also between colors of similar brightness, like
   red against green) and draw them as one-stitch lines where the fill alone would
   not show the edge.
4. Optionally plain background: work out what is background from the colors along
   the photo's edge, make it one solid color and outline the subject.
5. Tidy: remove specks and stray one-stitch bits that only add noise.

Only Pillow and numpy are used, so no new dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageFilter

def _px(grid_w: int, grid_h: int) -> int:
    """Working pixels per stitch, each way: fewer for big charts so it stays quick."""
    cells = grid_w * grid_h
    return 4 if cells <= 30_000 else 3 if cells <= 80_000 else 2

MIN_EDGE = 3.0
"""Weakest color change (Lab units across two pixels) that can become a line."""


@dataclass(frozen=True)
class TwoTone:
    light: np.ndarray
    """Top-first boolean grid: True where the picture is the light tone."""

    strength: np.ndarray
    """How sure each square is (0 = could go either way). Used to weight the crochet fix."""

    subject: np.ndarray | None
    """Top-first boolean grid of the subject, when the background was simplified."""


# ----- color helpers ---------------------------------------------------------------


def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """sRGB (0-255, ...x3) to CIE Lab (D65)."""
    c = rgb.astype(np.float32) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]], np.float32)
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883], np.float32)
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    lab = np.empty_like(f)
    lab[..., 0] = 116 * f[..., 1] - 16
    lab[..., 1] = 500 * (f[..., 0] - f[..., 1])
    lab[..., 2] = 200 * (f[..., 1] - f[..., 2])
    return lab


def _box(a: np.ndarray, r: int, axis: int) -> np.ndarray:
    """Mean over a window of 2r+1 along one axis, with edge values repeated."""
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
    n = a.shape[axis]
    hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
    lo = np.take(c, np.arange(0, n), axis=axis)
    return ((hi - lo) / (2 * r + 1)).astype(np.float32)


def _blur(a: np.ndarray, radius: float) -> np.ndarray:
    """Close to a Gaussian blur with this standard deviation (three box blurs each way)."""
    if radius <= 0.3:
        return a.astype(np.float32)
    r = max(1, int(round(np.sqrt(12 * radius * radius / 3 + 1) / 2 - 0.5)))
    out = a.astype(np.float32)
    for _ in range(3):
        out = _box(_box(out, r, 0), r, 1)
    return out


def _pool(a: np.ndarray, gh: int, gw: int) -> np.ndarray:
    """Mean of each block of working pixels that makes up one square."""
    px = a.shape[0] // gh
    return a.reshape(gh, px, gw, px, *a.shape[2:]).mean(axis=(1, 3))


def _otsu(values: np.ndarray, weights: np.ndarray | None = None) -> float:
    v = values.ravel().astype(np.float64)
    w = np.ones_like(v) if weights is None else weights.ravel().astype(np.float64)
    order = np.argsort(v)
    v, w = v[order], w[order]
    cw = np.cumsum(w)
    cm = np.cumsum(w * v)
    total, mean_all = cw[-1], cm[-1]
    w1 = total - cw
    with np.errstate(divide="ignore", invalid="ignore"):
        between = (mean_all * cw / total - cm) ** 2 / (cw * w1 / total)
    between[~np.isfinite(between)] = -1
    i = int(np.argmax(between[:-1])) if len(v) > 1 else 0
    return float((v[i] + v[min(i + 1, len(v) - 1)]) / 2)


# ----- grid helpers ----------------------------------------------------------------


def _neighbors(mask: np.ndarray) -> np.ndarray:
    """Count of the 8 neighbors that are True."""
    p = np.pad(mask.astype(np.int8), 1)
    h, w = mask.shape
    return sum(p[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] for dy in (-1, 0, 1) for dx in (-1, 0, 1)
               if dy or dx)


def _components(mask: np.ndarray, eight: bool = False) -> tuple[np.ndarray, int]:
    """Label connected components of a boolean grid (0 = not in mask)."""
    steps = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    if eight:
        steps += [(-1, -1), (-1, 1), (1, -1), (1, 1)]
    h, w = mask.shape
    labels = np.zeros((h, w), dtype=np.int32)
    n = 0
    for y0, x0 in zip(*np.nonzero(mask)):
        if labels[y0, x0]:
            continue
        n += 1
        labels[y0, x0] = n
        stack = [(y0, x0)]
        while stack:
            y, x = stack.pop()
            for dy, dx in steps:
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not labels[ny, nx]:
                    labels[ny, nx] = n
                    stack.append((ny, nx))
    return labels, n


def _drop_specks(light: np.ndarray, min_size: int) -> np.ndarray:
    """Flip any patch of either tone smaller than min_size squares."""
    out = light.copy()
    for tone in (True, False):
        labels, n = _components(out == tone)
        if n == 0:
            continue
        sizes = np.bincount(labels.ravel())
        small = sizes < min_size
        small[0] = False
        out[small[labels]] = not tone
    return out


def _fill_holes(mask: np.ndarray) -> np.ndarray:
    """Fill parts of ~mask not connected to the grid's edge."""
    labels, n = _components(~mask)
    edge = set(np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]])))
    out = mask.copy()
    for k in range(1, n + 1):
        if k not in edge:
            out[labels == k] = True
    return out


# ----- the conversion --------------------------------------------------------------


def two_tone(rgb: Image.Image, grid_w: int, grid_h: int, detail: int = 3,
             plain_background: bool = False) -> TwoTone:
    """Convert a (cropped) photo to a two-tone grid of grid_w x grid_h squares.

    detail runs 1 (bold shapes, few lines) to 5 (more lines and small shapes).
    """
    detail = max(1, min(5, int(detail)))
    px = _px(grid_w, grid_h)
    work = rgb.convert("RGB").resize((grid_w * px, grid_h * px), Image.Resampling.LANCZOS)
    # Smooth away texture but keep edges: a median filter, run twice.
    work = work.filter(ImageFilter.MedianFilter(5 if px >= 4 else 3)).filter(ImageFilter.MedianFilter(3))
    lab = rgb_to_lab(np.asarray(work))
    L = lab[..., 0]

    # ---- fill: global brightness mixed with brightness relative to the surroundings
    local_mix = (0.25, 0.35, 0.45, 0.55, 0.65)[detail - 1]
    surround = _blur(L, radius=max(grid_w, grid_h) * px / 10)
    rel = L - surround
    rel_scaled = rel * (L.std() / (rel.std() + 1e-6))
    tone = (1 - local_mix) * L + local_mix * (L.mean() + rel_scaled)
    tone_g = _pool(tone, grid_h, grid_w)
    if float(tone_g.max() - tone_g.min()) < 4.0:
        thr = 50.0  # practically one shade all over: split at mid-gray
        tone_g = np.full_like(tone_g, float(L.mean()))
    else:
        thr = _otsu(tone_g)
    light = tone_g >= thr
    spread = max(float(tone_g.std()), 4.0)
    strength = np.abs(tone_g - thr) / spread  # in standard deviations

    # ---- edges: color difference (Lab), so red-vs-green counts even at equal brightness
    sm = np.stack([_blur(lab[..., i], px * 0.5) for i in range(3)], axis=-1)
    gx = np.zeros(L.shape, np.float32)
    gy = np.zeros(L.shape, np.float32)
    for i, wgt in ((0, 1.0), (1, 0.6), (2, 0.6)):
        ch = sm[..., i]
        dx = np.zeros_like(ch)
        dy = np.zeros_like(ch)
        dx[:, 1:-1] = ch[:, 2:] - ch[:, :-2]
        dy[1:-1, :] = ch[2:, :] - ch[:-2, :]
        gx += wgt * dx * dx
        gy += wgt * dy * dy
    mag = np.sqrt(gx + gy)
    edge_g = _pool(mag, grid_h, grid_w)
    # Thin to one square: keep squares that are a peak across the edge.
    p = np.pad(edge_g, 1, mode="edge")
    peak_h = (edge_g >= p[1:-1, :-2]) & (edge_g >= p[1:-1, 2:])
    peak_v = (edge_g >= p[:-2, 1:-1]) & (edge_g >= p[2:, 1:-1])
    peaks = peak_h | peak_v
    # Hysteresis: strong edges start a line, weaker ones connected to them continue it.
    strong_pct = (4, 6, 8, 10, 13)[detail - 1]
    # (a floor stops flat photos from turning noise into lines)
    strong = peaks & (edge_g >= max(np.percentile(edge_g, 100 - strong_pct), MIN_EDGE))
    weak = peaks & (edge_g >= max(np.percentile(edge_g, 100 - strong_pct * 2.5), MIN_EDGE / 2))
    labels, n = _components(weak, eight=True)
    edges = np.zeros_like(weak)
    if n:
        has_strong = np.zeros(n + 1, dtype=bool)
        has_strong[np.unique(labels[strong])] = True
        has_strong[0] = False
        sizes = np.bincount(labels.ravel(), minlength=n + 1)
        long_enough = sizes >= (8, 6, 5, 4, 3)[detail - 1]
        edges = (has_strong & long_enough)[labels]

    # ---- tidy the fill before drawing lines
    min_patch = (8, 6, 4, 3, 2)[detail - 1]
    light = _drop_specks(light, min_patch)

    # ---- optional plain background
    subject = None
    if plain_background:
        subject = _subject_mask(lab, grid_h, grid_w)
        if subject is not None:
            bg_light = bool(light[~subject].mean() >= 0.5) if (~subject).any() else True
            light[~subject] = bg_light
            edges &= subject
            # outline the subject in the other tone wherever it would blend into the background
            ring = subject & (_neighbors(~subject) > 0)
            light[ring & (light == bg_light)] = not bg_light
            strength = np.where(~subject | ring, np.maximum(strength, 3.0), strength)

    # ---- draw lines where the fill doesn't already show the edge
    same_around = _neighbors(light)
    uniform_light = same_around >= 7
    uniform_dark = same_around <= 1
    line_light = edges & uniform_dark   # dark area: draw a light line
    line_dark = edges & uniform_light   # light area: draw a dark line
    light = np.where(line_light, True, np.where(line_dark, False, light))
    strength = np.where(line_light | line_dark, np.maximum(strength, 2.0), strength)

    return TwoTone(light=light, strength=strength.astype(np.float32), subject=subject)


def _subject_mask(lab: np.ndarray, gh: int, gw: int) -> np.ndarray | None:
    """Guess the subject: squares whose color is far from every color along the photo's edge."""
    g = _pool(lab, gh, gw)
    band = max(1, min(gh, gw) // 20)
    # The top edge and the upper part of the sides: in most photos the subject sits low and
    # often runs off the bottom edge, so the bottom is a poor guide to the background.
    side = max(band, int(gh * 0.6))
    border = np.concatenate([g[:band].reshape(-1, 3), g[:side, :band].reshape(-1, 3),
                             g[:side, -band:].reshape(-1, 3)])
    # a few representative border colors (tiny k-means)
    k = min(5, len(border))
    rng = np.random.default_rng(0)
    centers = border[rng.choice(len(border), k, replace=False)]
    for _ in range(10):
        d = ((border[:, None, :] - centers[None]) ** 2).sum(-1)
        nearest = d.argmin(1)
        for j in range(k):
            if (nearest == j).any():
                centers[j] = border[nearest == j].mean(0)
    dist = np.sqrt(((g[:, :, None, :] - centers[None, None]) ** 2).sum(-1)).min(-1)
    dist = _blur(dist, 1.0)
    thr = max(_otsu(dist), 12.0)  # Lab distance under ~12 looks like the same color
    mask = dist >= thr
    labels, n = _components(mask)
    if n == 0:
        return None
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    big = sizes >= max(sizes.max() * 0.15, gh * gw * 0.01)
    mask = big[labels]
    mask = _fill_holes(mask)
    share = mask.mean()
    if share < 0.03 or share > 0.9:
        return None  # couldn't tell subject from background
    return mask
