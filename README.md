# bja-mosaic

Turns a photo (with optional lettering) or a hand-drawn chart into a row-by-row
**overlay mosaic crochet** pattern (US terms), for standard and reversible overlay mosaic.
It includes **Tidy Mosaics**, a small web app for use on your home network.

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
  proportions true. It is then turned into two colors in one of two styles:
  - **Photo** (default, `twotone.py`): smooths away texture, splits light from dark using
    brightness relative to the surrounding area as well as overall brightness, draws one-stitch
    outlines along strong color edges (including colors of similar brightness), and removes
    specks. A detail level from 1 (bold) to 5 (fine) controls how many lines and small shapes
    are kept. An optional "plain background" setting finds the background from the colors along
    the top and sides, makes it one solid color and outlines the subject.
  - **Drawing or logo**: one automatic or chosen brightness threshold, best for pictures that
    already have two clear colors.
- Yarn colors are the typical photo colors of each side, nudged apart if needed so the two
  contrast clearly.
- The background (whatever fills most of the picture's edge) becomes Color A, since row 1
  is always Color A. One row is added if needed so the top row matches the background.
- Lettering uses a built-in 5x7 block font at any whole-number scale. By default it goes in
  its own band of new rows (top, bottom or middle). The band is plain background, with letters
  in the contrasting color, and has an even number of rows so the picture is not disturbed.
  It can also be drawn over the picture, at a position or exact x/y with an optional solid
  box behind it.
- A "make it crochetable" pass fixes each column with a small dynamic program, changing as
  few squares as possible. Squares near the light/dark threshold are cheapest to change, and
  lettering is the most expensive. The preview marks every changed square.

Step 3, the web app:

- Start a pattern from a photo (with lettering) or from a blank chart.
- The editor lets you paint squares and shows any that can't be crocheted outlined in red.
  "Fix automatically" repairs them. It also shows front and back previews, the settings, and
  the written rows as you go.
- The follow-along page for a tablet shows one row at a time, with stitch groups you tap off,
  the chart with the current row highlighted, and a saved place. It can keep the screen on.
- The print page holds the full pattern, which you can save as a PDF from the browser's print
  window.

Yarn colors: when you choose a photo, the app picks its two main colors, one from the
light parts and one from the dark parts. The color along the picture's edge becomes the
background (Color A). Both colors appear in full-palette color pickers that you can
change, along with a contrast check. The editor also lets you change or swap them later.

## Run the web app

```bash
python -m pip install -e .
python -m bja_mosaic.web          # Tidy Mosaics on this computer: http://127.0.0.1:8000
python -m bja_mosaic.web --lan    # also other devices on your home Wi-Fi
```

It prints the address to open and the **access code**. The code is made once and kept in
`~/bja-mosaic-data/access-code.txt`, readable only by you, along with your saved projects.
Each device signs in once and stays signed in for 30 days. On Windows, allow Python
through the firewall for **Private** networks only when asked.

## Try it

Requires Python 3.11+. No third-party packages are needed to run it. pytest is needed for the tests.

```bash
python -m pip install -e ".[dev]"
python -m bja_mosaic examples/small-steps.txt --colors Cream Navy
python -m bja_mosaic examples/small-steps.txt --technique reversible
python -m pytest

# From a photo: writes chart.txt, pattern.txt, preview.png (and back.png for reversible)
python -m bja_mosaic.photo_cli my-photo.jpg --width 120 --text "Bobbie Jo" --text-box 2 --out out/
# Options: --style detailed|silhouette, --detail 1-5, --plain-background
```

Bold, high-contrast pictures work best, such as silhouettes, line art and logos. Two
colors can't hold much photo detail.

Draw a chart in a text file like a picture, **top row first**, with `.` for Color A
and `#` for Color B. Row 1 (the bottom line) is Color A, row 2 is Color B, and so on.
A `#` in an odd (A) row, or a `.` in an even (B) row, means "the double crochet from the
row above covers this square".

## Settings and defaults

| Setting | Default (recommended) | Options |
|---|---|---|
| `technique` | `standard` | `reversible` (anchored dc; the back shows the design in the opposite color, mirrored) |
| `row_method` | `cut`: right side only, fasten off each row | `continuous` (carry the yarn back, no cutting) |
| `foundation` | `fsc` (foundation single crochet) | `chain` (starting chain, then sc) |
| `row_start` | `standing_sc` | `sl_st_ch1` |
| `edge_stitches` | `1` border sc each end, through both loops | `2`, `3` |
| `finishing` | `fringe` (leave tails, decide later) | `border`, `weave` |
| `left_handed` | `False` | `True` reverses the working direction |

## Assumptions to check with a swatch

- The anchored dc (reversible) wording and the continuous-method wording follow published
  tutorials, but both still need checking by crocheting a swatch.
- In reversible mode, the second row from the top must be plain, so every mdc has a row
  above it to anchor.

## Privacy and safety

- The web app needs the access code for every page and API call. Wrong codes are
  rate-limited (8 tries per 15 minutes). Sessions are random tokens in HttpOnly,
  SameSite=Strict cookies.
- It answers only on this computer unless you start it with `--lan`. Never forward its
  port on your router. On the home network, traffic is plain HTTP, so anyone able to snoop
  your Wi-Fi could see it. That's fine for a trusted home network, but not for public Wi-Fi.
- It uses strict browser security headers (a Content-Security-Policy that only allows this
  app's own files, no framing, and no sniffing). There are no third-party scripts or fonts,
  write requests must come from the app's own pages, and the API docs pages are turned off.

- Photos are processed in memory on your own machine. Nothing is uploaded or stored apart
  from the output files you ask for.
- Only PNG, JPEG, WebP, GIF, BMP and TIFF are opened, and images over 50 megapixels are
  refused, which guards against "decompression bomb" files. Charts are capped at 400
  stitches by 600 rows.
- iPhone HEIC photos aren't supported yet. Export them as JPEG first, or we can add
  `pillow-heif` later.

## Mac app

Tidy Mosaics also runs as a normal Mac app, in its own window, with nothing to type to get in.

- It is the same app, started by `python -m bja_mosaic.desktop` and shown in a native
  WebKit window via [pywebview](https://pywebview.flowrl.com/).
- Its built-in server listens only on `127.0.0.1`, on a free port picked at each launch, so
  nothing on the network can reach it. Instead of the access code, each launch makes a new
  random secret that only the app's window knows (`/desktop-login`, desktop mode only).
- Patterns are kept in `~/Library/Application Support/Tidy Mosaics`, separate from the
  home-network server's folder.
- Printing and "Save as PDF" use the normal macOS print dialog.

Building it (needs a Mac; the app matches the Mac that builds it):

```sh
packaging/macos/build.sh      # tests, icon, PyInstaller, self-test, then dist/TidyMosaics-<version>-<arch>.dmg
```

Or let GitHub build it: Actions > "Mac app" > Run workflow, then download the .dmg for Apple
Silicon or Intel from the run's page. Builds are not signed with an Apple Developer ID, so the
first time it's opened on a Mac, macOS asks for confirmation (System Settings > Privacy &
Security > Open Anyway).
