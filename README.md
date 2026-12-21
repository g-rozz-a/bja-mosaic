# bja-mosaic

Turns a photo (with optional lettering) or a hand-drawn chart into a row-by-row
**overlay mosaic crochet** pattern (US terms), for standard and reversible overlay mosaic.
A web app and PDF export are planned next.

## Status

Step 1, the pattern engine:

- Chart model: what each square looks like from the front.
- Rule checks: first row, top row, no double crochet on top of a double crochet, and the
  reversible top-row rule. Problems are reported by row and column in plain language.
- Written rows: mdc and anchored dc placement, repeats written as `*...; rep from *`,
  stitch counts, and right- or left-handed working direction.
- Beginner settings with recommended defaults and an explanation of each one.

Step 2, photo and text to chart:

- The image is shrunk to your stitch and row count, and an optional gauge keeps the
  proportions true. It is then split into two colours at an automatic or chosen brightness
  threshold.
- The background (whatever fills most of the picture's edge) becomes Colour A, since row 1
  is always Colour A. One row is added if needed so the top row matches the background.
- Lettering uses a built-in 5x7 block font at any whole-number scale, with a position or
  exact x/y, a colour, and an optional solid box behind it.
- A "make it crochetable" pass fixes each column with a small dynamic program, changing as
  few squares as possible. Squares near the light/dark threshold are cheapest to change, and
  lettering is the most expensive. The preview marks every changed square.

## Try it

Requires Python 3.11+. No third-party packages are needed to run it. pytest is needed for the tests.

```bash
python -m pip install -e ".[dev]"
python -m bja_mosaic examples/small-steps.txt --colours Cream Navy
python -m bja_mosaic examples/small-steps.txt --technique reversible
python -m pytest

# From a photo: writes chart.txt, pattern.txt, preview.png (and back.png for reversible)
python -m bja_mosaic.photo_cli my-photo.jpg --width 120 --text "Bobbie Jo" --text-box 2 --out out/
```

Bold, high-contrast pictures work best, such as silhouettes, line art and logos. Two
colours can't hold much photo detail.

Draw a chart in a text file like a picture, **top row first**, with `.` for Colour A
and `#` for Colour B. Row 1 (the bottom line) is Colour A, row 2 is Colour B, and so on.
A `#` in an odd (A) row, or a `.` in an even (B) row, means "the double crochet from the
row above covers this square".

## Settings and defaults

| Setting | Default (recommended) | Options |
|---|---|---|
| `technique` | `standard` | `reversible` (anchored dc; the back shows the design in the opposite colour, mirrored) |
| `row_method` | `cut`: right side only, fasten off each row | `continuous` (carry the yarn back, no cutting) |
| `row_start` | `standing_sc` | `sl_st_ch1` |
| `edge_stitches` | `1` sc each end, through both loops | `2`, `3` |
| `finishing` | `fringe` (leave tails, decide later) | `border`, `weave` |
| `left_handed` | `False` | `True` reverses the working direction |

## Assumptions to check with a swatch

- The anchored dc (reversible) wording and the continuous-method wording follow published
  tutorials, but both still need checking by crocheting a swatch.
- In reversible mode, the second row from the top must be plain, so every mdc has a row
  above it to anchor.

## Privacy and safety

- Photos are processed in memory on your own machine. Nothing is uploaded or stored apart
  from the output files you ask for.
- Only PNG, JPEG, WebP, GIF, BMP and TIFF are opened, and images over 50 megapixels are
  refused, which guards against "decompression bomb" files. Charts are capped at 400
  stitches by 600 rows.
- iPhone HEIC photos aren't supported yet. Export them as JPEG first, or we can add
  `pillow-heif` later.
