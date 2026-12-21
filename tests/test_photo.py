import io

import numpy as np
import pytest
from PIL import Image, ImageDraw

from bja_mosaic import Chart, PatternSettings, Technique, check
from bja_mosaic import font5x7
from bja_mosaic.photo import (
    PhotoOptions, TextOverlay, contrast_ratio, make_crochetable, otsu_threshold, photo_to_chart,
)
from bja_mosaic.preview import render_chart


def png(img: Image.Image) -> io.BytesIO:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def square_photo(size=(200, 100)) -> io.BytesIO:
    """White picture with a black block in the middle."""
    img = Image.new("L", size, 255)
    w, h = size
    ImageDraw.Draw(img).rectangle([w // 4, h // 4, 3 * w // 4, 3 * h // 4], fill=0)
    return png(img)


# ----- font ----------------------------------------------------------------------------


def test_font_size_and_scale():
    grid = font5x7.render("HI", scale=2)
    assert len(grid) == 14
    assert len(grid[0]) == (5 + 1 + 5) * 2
    assert font5x7.render("hi") == font5x7.render("HI")


def test_font_rejects_unknown_letters():
    with pytest.raises(ValueError):
        font5x7.render("€")


# ----- threshold and the crochetable pass ---------------------------------------------


def test_otsu_splits_two_groups():
    values = np.array([20] * 50 + [230] * 50, dtype=np.uint8)
    t = otsu_threshold(values)
    assert 20 < t <= 230


def test_valid_grid_is_left_alone():
    chart = Chart.from_strings(["######", "......", "###.##", "..#...", "#.####", "......"])
    cells = np.array(chart.cells)
    assert (make_crochetable(cells) == cells).all()


def test_single_violation_fixed_with_one_change():
    # rows 2 and 3 both covered in column 3 (bottom-first)
    bad = Chart.from_strings(["######", "..#...", "##.###", "......"])
    fixed = make_crochetable(np.array(bad.cells))
    assert int((fixed != np.array(bad.cells)).sum()) == 1
    assert check(Chart.from_rows(fixed.tolist())) == []


def test_weights_decide_which_square_changes():
    bad = np.array(Chart.from_strings(["######", "..#...", "##.###", "......"]).cells)
    weights = np.ones(bad.shape)
    weights[1, 2] = 50  # row 2, column 3 is precious
    fixed = make_crochetable(bad, weights)
    assert fixed[1, 2] == bad[1, 2]
    assert fixed[2, 2] != bad[2, 2]


def test_random_grids_always_come_out_valid():
    rng = np.random.default_rng(7)
    for technique in Technique:
        for _ in range(20):
            grid = rng.integers(0, 2, size=(int(rng.integers(4, 30)), int(rng.integers(4, 30))))
            fixed = make_crochetable(grid, technique=technique)
            assert check(Chart.from_rows(fixed.tolist()), PatternSettings(technique=technique)) == []


# ----- the whole photo pipeline ---------------------------------------------------------


def test_photo_keeps_proportions_and_is_valid():
    res = photo_to_chart(square_photo((200, 100)), PhotoOptions(width=40))
    assert res.chart.width == 40
    assert res.chart.height in (20, 21)  # may add one row so the top row matches the background
    assert check(res.chart) == []


def test_background_becomes_color_a_and_top_row_matches():
    res = photo_to_chart(square_photo(), PhotoOptions(width=40))
    assert set(res.chart.cells[0]) == {0}
    assert set(res.chart.cells[-1]) == {0}
    assert res.chart.height % 2 == 1  # top row is an A row


def test_light_color_can_be_forced():
    res = photo_to_chart(square_photo(), PhotoOptions(width=40, light_color="B"))
    # the black block becomes Color A, the white background Color B
    middle = res.target.cells[res.target.height // 2]
    assert middle[20] == 0 and middle[1] == 1


def test_gauge_changes_row_count():
    square = photo_to_chart(square_photo((100, 100)), PhotoOptions(width=40))
    short_rows = photo_to_chart(square_photo((100, 100)), PhotoOptions(width=40, gauge=(16, 20)))
    assert short_rows.chart.height > square.chart.height


def test_explicit_rows_crop_to_fit():
    res = photo_to_chart(square_photo((200, 100)), PhotoOptions(width=30, rows=30))
    assert (res.chart.width, res.chart.height) == (30, 30)


def test_text_is_stamped_where_asked():
    blank = png(Image.new("L", (100, 100), 255))
    t = TextOverlay("HI", height_rows=7, x=5, y=5, color="B", placement="overlay")
    res = photo_to_chart(blank, PhotoOptions(width=40, rows=40, texts=(t,)))
    top_first = res.target.to_strings()
    assert top_first[5][5:16] == "#...#..###."  # top line of H, 1-stitch gap, top line of I
    assert res.text_boxes == ((5, 5, 11, 7),)
    assert check(res.chart) == []


def test_text_that_does_not_fit_is_refused():
    blank = png(Image.new("L", (100, 100), 255))
    with pytest.raises(ValueError, match="doesn't fit"):
        photo_to_chart(blank, PhotoOptions(width=20, texts=(TextOverlay("BOBBIE JO", placement="overlay"),)))
    with pytest.raises(ValueError, match="only 20 wide"):
        photo_to_chart(blank, PhotoOptions(width=20, texts=(TextOverlay("BOBBIE JO"),)))


def busy_photo() -> io.BytesIO:
    """Vertical stripes: no plain background anywhere in the picture."""
    img = Image.new("L", (120, 120), 255)
    d = ImageDraw.Draw(img)
    for x in range(0, 120, 12):
        d.rectangle([x, 0, x + 5, 119], fill=0)
    return png(img)


@pytest.mark.parametrize("position", ["bottom", "top", "center"])
def test_text_band_adds_clean_rows(position):
    plain = photo_to_chart(busy_photo(), PhotoOptions(width=40, rows=40, light_color="B"))
    t = TextOverlay("HI", height_rows=7, position=position, margin=2)
    res = photo_to_chart(busy_photo(), PhotoOptions(width=40, rows=40, light_color="B", texts=(t,)))
    x, y, w, h = res.text_boxes[0]
    assert (w, h) == (11, 7)
    added = res.target.height - plain.target.height
    assert added in (12, 13)  # 7 text rows + 2 + 2 padding, rounded up to even (+1 parity row at top)
    rows = res.target.to_strings()
    band = rows[y - 2:y + h + 2]
    # outside the letters the band is one solid color, and the letters are the other
    letters = {row[c] for row in band[2:2 + h] for c in range(x, x + w)}
    border = {ch for row in band[:2] + band[-2:] for ch in row} | {row[c] for row in band for c in range(x)}
    assert len(border) == 1 and letters == {".", "#"}
    assert check(res.chart) == []


def test_text_band_keeps_picture_rows_unchanged():
    plain = photo_to_chart(busy_photo(), PhotoOptions(width=40, rows=40, light_color="B"))
    t = TextOverlay("HI", height_rows=7, position="bottom", margin=2)
    res = photo_to_chart(busy_photo(), PhotoOptions(width=40, rows=40, light_color="B", texts=(t,)))
    # bottom band: the picture keeps its rows, on the same color parity, above the band
    assert res.target.to_strings()[:40] == plain.target.to_strings()
    assert res.chart.to_strings()[:39] == plain.chart.to_strings()[:39]


def test_reversible_rules_hold():
    res = photo_to_chart(square_photo(), PhotoOptions(width=40, technique=Technique.REVERSIBLE))
    assert check(res.chart, PatternSettings(technique=Technique.REVERSIBLE)) == []


def test_not_an_image_is_refused():
    with pytest.raises(OSError):
        photo_to_chart(io.BytesIO(b"definitely not a picture"), PhotoOptions(width=20))


def test_size_limits():
    with pytest.raises(ValueError):
        PhotoOptions(width=1000)
    with pytest.raises(ValueError):
        PhotoOptions(width=40, rows=2)


def test_preview_size_and_marks():
    chart = Chart.from_strings(["######", "......", "###.##", "......"])
    img = render_chart(chart, cell=10, marks=((2, 3),))
    assert img.size == (60, 40)
    # the mark is drawn in the center of row 2 (second from the bottom), column 3
    assert img.getpixel((25, 25)) == (0xE0, 0x21, 0x8A)


def test_band_picks_the_letter_row_that_needs_fewer_fixes():
    from bja_mosaic.photo import _add_text_band, _violations

    base = np.zeros((10, 30), dtype=np.int8)
    for r in range(10):  # a plain, valid background: each row its own color, bottom row = A
        base[9 - r] = r % 2
    t = TextOverlay("HE", height_rows=7, position="bottom", margin=2, color="B")
    colors, _, (x, y, w, h), at = _add_text_band(base.copy(), np.ones(base.shape), t)
    band = colors[at:]
    chosen = _violations(band, 0)
    # the same letters one row up or down
    other_top = (y - at) + (1 if y - at == 2 else -1)
    alt = np.full(band.shape, 0, dtype=np.int8)
    from bja_mosaic import font5x7
    ink = np.array(font5x7.render("HE"), dtype=bool)
    alt[other_top:other_top + h, x:x + w][ink] = 1
    assert chosen <= _violations(alt, 0)
    assert band.shape[0] % 2 == 0


def colored_photo(bg=(200, 30, 40), fg=(250, 240, 220)) -> io.BytesIO:
    """A red background with a cream disc."""
    img = Image.new("RGB", (160, 120), bg)
    ImageDraw.Draw(img).ellipse([40, 20, 120, 100], fill=fg)
    return png(img)


def close(hex_color: str, rgb: tuple[int, int, int], tol: int = 24) -> bool:
    got = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
    return all(abs(a - b) <= tol for a, b in zip(got, rgb))


def test_suggested_colors_come_from_the_photo():
    from bja_mosaic.photo import load_rgb, suggest_colors

    s = suggest_colors(load_rgb(colored_photo()))
    assert close(s.background, (200, 30, 40))  # the red edge is the background
    assert close(s.design, (250, 240, 220))
    assert not s.light_is_background
    assert s.contrast > 3


def test_photo_result_colors_follow_the_light_setting():
    auto = photo_to_chart(colored_photo(), PhotoOptions(width=40))
    assert close(auto.colors[0], (200, 30, 40)) and close(auto.colors[1], (250, 240, 220))
    forced = photo_to_chart(colored_photo(), PhotoOptions(width=40, light_color="A"))
    assert close(forced.colors[0], (250, 240, 220)) and close(forced.colors[1], (200, 30, 40))


def test_contrast_ratio():
    from bja_mosaic.photo import contrast_ratio

    assert contrast_ratio("#000000", "#ffffff") == 21.0
    assert contrast_ratio("#777777", "#777777") == 1.0


# ----- detailed (photo) style ----------------------------------------------------------


def same_brightness_photo() -> io.BytesIO:
    """A red disc on a green background of about the same brightness, plus a dark bar.

    A single brightness cut-off can't see the disc; the detailed style should outline it.
    """
    img = Image.new("RGB", (240, 240), (90, 150, 90))
    d = ImageDraw.Draw(img)
    d.ellipse([60, 60, 180, 180], fill=(200, 110, 100))
    d.rectangle([20, 200, 220, 220], fill=(20, 20, 20))
    return png(img)


def test_detailed_style_outlines_shapes_a_brightness_split_misses():
    from bja_mosaic.twotone import two_tone

    rgb = Image.open(same_brightness_photo()).convert("RGB")
    res = two_tone(rgb, 48, 48, detail=4)
    # Along the middle row, the disc's left and right edges (stitches ~12 and ~36) are marked.
    mid = res.light[24]
    background = bool(np.round(res.light[2:8, 2:8].mean()))
    marks = [c for c in range(48) if mid[c] != background]
    assert any(9 <= c <= 15 for c in marks) and any(33 <= c <= 39 for c in marks)


def test_detailed_style_keeps_flat_photos_flat():
    from bja_mosaic.twotone import two_tone

    res = two_tone(Image.new("RGB", (100, 80), (200, 180, 150)), 40, 32)
    assert res.light.all() or not res.light.any()


def test_detailed_chart_follows_the_rules_and_picks_readable_yarns():
    for technique in (Technique.STANDARD, Technique.REVERSIBLE):
        res = photo_to_chart(same_brightness_photo(), PhotoOptions(width=40, technique=technique))
        assert check(res.chart, PatternSettings(technique=technique)) == []
    assert contrast_ratio(*res.colors) >= 3.5


def test_plain_background_is_one_color():
    res = photo_to_chart(same_brightness_photo(), PhotoOptions(width=48, plain_background=True))
    top_first = res.target.to_strings()
    # the corners are background, and all the same color
    corners = {top_first[r][c] for r in (1, 2, -3, -2) for c in (1, 2, -3, -2)}
    assert len(corners) == 1


def test_style_and_detail_are_checked():
    with pytest.raises(ValueError, match="style"):
        PhotoOptions(width=40, style="cartoon")
    with pytest.raises(ValueError, match="detail"):
        PhotoOptions(width=40, detail=9)
