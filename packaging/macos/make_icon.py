"""Make the Mac app icon (.icns) from the web logo, in the usual macOS rounded-square shape.

Usage: python packaging/macos/make_icon.py OUT.icns
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

LOGO = Path(__file__).resolve().parents[2] / "src" / "bja_mosaic" / "web" / "static" / "logo.png"


def icon(size: int = 1024) -> Image.Image:
    # Apple's grid: the shape fills about 80% of the canvas, with a soft shadow below.
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    box = round(size * 0.805)
    off = (size - box) // 2
    radius = round(box * 0.225)
    art = Image.open(LOGO).convert("RGBA").resize((box, box), Image.Resampling.LANCZOS)
    mask = Image.new("L", (box, box), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, box - 1, box - 1], radius=radius, fill=255)
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [off, off + size // 64, off + box, off + box + size // 64], radius=radius, fill=(40, 20, 10, 90))
    canvas = Image.alpha_composite(canvas, shadow.filter(ImageFilter.GaussianBlur(size / 80)))
    canvas.paste(art, (off, off), mask)
    return canvas


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "TidyMosaics.icns")
    out.parent.mkdir(parents=True, exist_ok=True)
    img = icon()
    img.save(out, sizes=[(16, 16), (32, 32), (64, 64), (128, 128), (256, 256), (512, 512), (1024, 1024)])
    img.resize((256, 256), Image.Resampling.LANCZOS).save(out.with_suffix(".preview.png"))
    print(f"wrote {out}")
