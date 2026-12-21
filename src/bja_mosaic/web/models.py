"""Request and storage models, with strict validation."""

from __future__ import annotations

import re

from pydantic import BaseModel, Field, field_validator, model_validator

from ..photo import MAX_ROWS, MAX_STITCHES
from ..settings import Finishing, Foundation, RowMethod, RowStart, Technique

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class ProjectSettings(BaseModel):
    technique: Technique = Technique.STANDARD
    row_method: RowMethod = RowMethod.CUT
    row_start: RowStart = RowStart.STANDING_SC
    foundation: Foundation = Foundation.FSC
    finishing: Finishing = Finishing.FRINGE
    edge_stitches: int = Field(1, ge=1, le=3)
    left_handed: bool = False
    color_names: tuple[str, str] = ("Color A", "Color B")
    color_hex: tuple[str, str] = ("#f3e6cc", "#a64421")

    @model_validator(mode="before")
    @classmethod
    def _from_older_versions(cls, data):
        """Read patterns saved before the switch to US spelling ("colour_hex", "Colour A")."""
        if isinstance(data, dict):
            data = dict(data)
            for old, new in (("colour_hex", "color_hex"), ("colour_names", "color_names")):
                if old in data and new not in data:
                    data[new] = data.pop(old)
            names = data.get("color_names")
            if names:
                data["color_names"] = [
                    n.replace("Colour", "Color") if n in ("Colour A", "Colour B") else n for n in names
                ]
        return data

    @field_validator("color_names")
    @classmethod
    def _names(cls, v: tuple[str, str]) -> tuple[str, str]:
        cleaned = tuple(n.strip() for n in v)
        if not all(1 <= len(n) <= 30 for n in cleaned):
            raise ValueError("color names must be 1 to 30 characters")
        return cleaned  # type: ignore[return-value]

    @field_validator("color_hex")
    @classmethod
    def _hex(cls, v: tuple[str, str]) -> tuple[str, str]:
        if not all(HEX_RE.match(h) for h in v):
            raise ValueError("colors must look like #rrggbb")
        return v


def _check_chart(rows: list[str]) -> list[str]:
    if not 4 <= len(rows) <= MAX_ROWS:
        raise ValueError(f"a chart needs 4 to {MAX_ROWS} rows")
    width = len(rows[0])
    if not 4 <= width <= MAX_STITCHES:
        raise ValueError(f"a chart needs 4 to {MAX_STITCHES} stitches")
    for r in rows:
        if len(r) != width or r.strip(".#"):
            raise ValueError("chart rows must all be the same length and use only '.' and '#'")
    return rows


class Project(BaseModel):
    id: str
    name: str = Field(min_length=1, max_length=80)
    chart: list[str]
    """Top row first, '.' = Color A, '#' = Color B, edge stitches not included."""
    settings: ProjectSettings = ProjectSettings()
    current_row: int = Field(1, ge=1)
    created: str
    updated: str

    @field_validator("chart")
    @classmethod
    def _chart(cls, v: list[str]) -> list[str]:
        return _check_chart(v)

    @model_validator(mode="after")
    def _row_in_range(self) -> "Project":
        self.current_row = min(self.current_row, len(self.chart))
        return self


class ProjectUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    chart: list[str] | None = None
    settings: ProjectSettings | None = None
    current_row: int | None = Field(None, ge=1)

    @field_validator("chart")
    @classmethod
    def _chart(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else _check_chart(v)


class BlankProject(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    width: int = Field(ge=4, le=MAX_STITCHES)
    rows: int = Field(ge=4, le=MAX_ROWS)


class FixRequest(BaseModel):
    locked: list[tuple[int, int]] = Field(default_factory=list, max_length=240_000)
    """(row, column) squares to keep if possible: row 1 is the bottom, column 1 the left."""
