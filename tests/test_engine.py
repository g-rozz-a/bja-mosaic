"""Tests against small charts worked out by hand.

Sample chart (top row first). '.' is Color A, '#' is Color B.
Rows 1, 3, 5 are Color A; rows 2, 4, 6 are Color B.

    ######   row 6
    ......   row 5
    ###.##   row 4: column 4 shows A in a B row -> mdc in row 5, column 4
    ..#...   row 3: column 3 shows B in an A row -> mdc in row 4, column 3
    #.####   row 2: column 2 shows A in a B row -> mdc in row 3, column 2
    ......   row 1

Right-handed rows are worked right to left, so row 3 (columns 6..1) is:
sc, sc, sc, sc, mdc, sc.
"""

import pytest

from bja_mosaic import (
    Chart, PatternSettings, RowMethod, RowStart, Technique, build_pattern, check, render_text,
)

SAMPLE = ["######", "......", "###.##", "..#...", "#.####", "......"]


def sample() -> Chart:
    return Chart.from_strings(SAMPLE)


def test_round_trip_and_orientation():
    c = sample()
    assert c.to_strings() == SAMPLE
    assert c.height == 6 and c.width == 6
    assert c.cells[0] == (0,) * 6  # row 1 is the bottom line
    assert c.is_covered(1, 1)  # row 2, column 2


def test_mdc_positions():
    c = sample()
    mdcs = {(r + 1, col + 1) for r in range(c.height) for col in range(c.width) if c.has_mdc(r, col)}
    assert mdcs == {(3, 2), (4, 3), (5, 4)}


def test_sample_is_valid():
    assert check(sample()) == []
    assert check(sample(), PatternSettings(technique=Technique.REVERSIBLE)) == []


def test_standard_rows_right_handed():
    rows = build_pattern(sample()).rows
    assert rows[0].text.startswith("With Color A, work 8 fsc.")
    assert rows[1].stitches == ("sc blo",) * 6
    assert rows[2].stitches == ("sc blo",) * 4 + ("mdc", "sc blo")
    assert rows[2].text == (
        "Join Color A with a standing sc in first st (border st, both loops), sc blo in next 4 sts, "
        "mdc in next st, sc blo in next st, sc in last st (border st, both loops). "
        "Fasten off, leaving a tail of about 6 in. for fringe. (8 sts)"
    )
    assert rows[3].stitches == ("sc blo",) * 3 + ("mdc",) + ("sc blo",) * 2
    assert rows[4].stitches == ("sc blo",) * 2 + ("mdc",) + ("sc blo",) * 3
    assert all(r.stitch_count == 8 for r in rows)


def test_left_handed_reverses_order():
    rows = build_pattern(sample(), PatternSettings(left_handed=True)).rows
    assert rows[2].stitches == ("sc blo", "mdc") + ("sc blo",) * 4


def test_reversible_adds_anchored_dc_above_each_mdc():
    rows = build_pattern(sample(), PatternSettings(technique=Technique.REVERSIBLE)).rows
    # Row 4: mdc in column 3, anch-dc in column 2 (above row 3's mdc). Worked 6..1.
    assert rows[3].stitches == ("sc blo", "sc blo", "sc blo", "mdc", "anch-dc", "sc blo")
    assert rows[4].stitches == ("sc blo", "sc blo", "mdc", "anch-dc", "sc blo", "sc blo")
    assert rows[5].stitches == ("sc blo", "sc blo", "anch-dc", "sc blo", "sc blo", "sc blo")


def test_back_view_is_mirrored_opposite_color():
    back = sample().back_view().to_strings()
    # Back row r shows the other color where row r has an mdc, mirrored left to right:
    # row 5 col 4 -> col 3, row 4 col 3 -> col 4, row 3 col 2 -> col 5.
    assert back == ["######", "..#...", "###.##", "....#.", "######", "......"]


def test_stacked_covered_cells_are_rejected():
    bad = Chart.from_strings(["######", "..#...", "##.###", "......"])
    # row 2 col 3 and row 3 col 3 are both covered -> mdc in rows 3 and 4 on top of each other
    problems = check(bad)
    assert [(p.row, p.column, p.rule) for p in problems] == [(3, 3, "stacked-mdc")]


def test_first_and_top_rows_must_be_plain():
    bad = Chart.from_strings(["#.####", "......", "######", "#....."])
    rules = sorted((p.rule, p.row, p.column) for p in check(bad))
    assert rules == [("first-row", 1, 1), ("top-row", 4, 2)]


def test_reversible_needs_plain_second_row_from_top():
    c = Chart.from_strings(["######", "..#...", "######", "......"])
    assert check(c) == []
    assert [p.rule for p in check(c, PatternSettings(technique=Technique.REVERSIBLE))] == ["reversible-top"]


def test_repeats_are_compressed():
    # 12 wide; row 2 shows A in columns 2, 6, 10, so row 3 has mdc there.
    # Worked from column 12 down: sc sc mdc sc sc sc mdc sc sc sc mdc sc
    c = Chart.from_strings(["#" * 12, "." * 12, "#.##" * 3, "." * 12])
    row3 = build_pattern(c).rows[2].text
    assert (
        "(border st, both loops), sc blo in next 2 sts, *mdc in next st, sc blo in next 3 sts; "
        "rep from * 1 more time, mdc in next st, sc blo in next st, sc in last st"
    ) in row3


def test_sl_st_start_and_two_edge_stitches():
    s = PatternSettings(row_start=RowStart.SL_ST_CH1, edge_stitches=2)
    row = build_pattern(sample(), s).rows[1]
    assert row.text.startswith(
        "Join Color B with a sl st in first st, ch 1 (does not count as a st), "
        "sc in same st (border st, both loops), sc in next 1 st (border st, both loops), "
        "sc blo in next 6 sts, sc in last 2 sts (border sts, both loops)."
    )
    assert row.stitch_count == 10


def test_continuous_method_carries_yarn():
    rows = build_pattern(sample(), PatternSettings(row_method=RowMethod.CONTINUOUS)).rows
    assert "Do not fasten off" in rows[0].text
    assert rows[2].text.startswith("Pick up Color A where you left it")
    assert "Fasten off" in rows[5].text and "Do not fasten off" not in rows[5].text


def test_render_text_mentions_problems():
    bad = Chart.from_strings(["######", "..#...", "##.###", "......"])
    text = render_text(build_pattern(bad))
    assert "CAN'T BE CROCHETED YET" in text


def test_bad_inputs():
    with pytest.raises(ValueError):
        Chart.from_strings(["..x"])
    with pytest.raises(ValueError):
        Chart.from_strings(["...", ".."])
    with pytest.raises(ValueError):
        PatternSettings(edge_stitches=0)


def test_chain_foundation_option():
    from bja_mosaic import Foundation

    rows = build_pattern(sample(), PatternSettings(foundation=Foundation.CHAIN)).rows
    assert rows[0].text.startswith("With Color A, ch 9. Sc in 2nd ch from hook and in each ch across.")
    fsc = build_pattern(sample())
    assert "fsc" in fsc.stitch_guide and "fsc" in fsc.abbreviations
    assert "fsc" not in build_pattern(sample(), PatternSettings(foundation=Foundation.CHAIN)).stitch_guide


def test_plain_english_rows_have_no_abbreviations():
    import re

    p = build_pattern(sample(), PatternSettings(technique=Technique.REVERSIBLE))
    for row in p.rows:
        assert not re.search(r"\b(sc|blo|flo|mdc|dc|st|sts|ch|fsc|anch-dc|rep)\b", row.plain), row.plain
        assert row.plain.endswith(f"You should have {row.stitch_count} stitches.")
        assert row.steps[-1].kind == "end"
    row4 = p.rows[3]
    assert [s.kind for s in row4.steps] == ["join", "sc blo", "mdc", "anch-dc", "sc blo", "border", "end"]
    assert "anchored double crochet" in row4.plain
    assert all(s.plain and s.label for s in row4.steps)


def test_plain_english_summarizes_repeats():
    c = Chart.from_strings(["#" * 12, "." * 12, "#.##" * 3, "." * 12])
    row3 = build_pattern(c).rows[2].plain
    assert "[1 mosaic double crochet, 3 single crochets in the back loop] 2 times" in row3
