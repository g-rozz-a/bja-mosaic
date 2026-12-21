# bja-mosaic

Turns a two-colour chart into a row-by-row **overlay mosaic crochet** pattern (US terms),
for standard and reversible overlay mosaic. Photo and text input, a web app and PDF export
are planned next.

## Status

Step 1 of the plan: the pattern engine.

- Chart model: what each square looks like from the front.
- Rule checks: first row, top row, no double crochet on top of a double crochet, and the
  reversible top-row rule. Problems are reported by row and column in plain language.
- Written rows: mdc and anchored dc placement, repeats written as `*...; rep from *`,
  stitch counts, and right- or left-handed working direction.
- Beginner settings with recommended defaults and an explanation of each one.

## Try it

Requires Python 3.11+. No third-party packages are needed to run it. pytest is needed for the tests.

```bash
python -m pip install -e ".[dev]"
python -m bja_mosaic examples/small-steps.txt --colours Cream Navy
python -m bja_mosaic examples/small-steps.txt --technique reversible
python -m pytest
```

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
