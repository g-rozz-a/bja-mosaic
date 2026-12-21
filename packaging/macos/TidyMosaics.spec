# PyInstaller recipe for the Mac app. Run it through build.sh, not directly.
# -*- mode: python ; coding: utf-8 -*-
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

HERE = Path(SPECPATH)
ROOT = HERE.parents[1]
SRC = ROOT / "src"
VERSION = os.environ.get("TIDY_VERSION", "0.1.0")
ICON = os.environ.get("TIDY_ICON", str(ROOT / "build" / "macos" / "TidyMosaics.icns"))

a = Analysis(
    [str(HERE / "launcher.py")],
    pathex=[str(SRC)],
    datas=[(str(SRC / "bja_mosaic" / "web" / "static"), "bja_mosaic/web/static")],
    hiddenimports=(
        collect_submodules("uvicorn")
        + collect_submodules("bja_mosaic")
        + ["webview.platforms.cocoa", "multipart", "python_multipart"]
    ),
    excludes=["tkinter", "pytest", "IPython", "matplotlib", "scipy"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Tidy Mosaics",
    console=False,           # a windowed app: no Terminal window
    argv_emulation=False,
    target_arch=None,        # the architecture of the Python doing the build
    codesign_identity=os.environ.get("TIDY_CODESIGN_IDENTITY") or None,
    entitlements_file=None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Tidy Mosaics")
app = BUNDLE(
    coll,
    name="Tidy Mosaics.app",
    icon=ICON,
    bundle_identifier="app.tidymosaics.desktop",
    version=VERSION,
    info_plist={
        "CFBundleDisplayName": "Tidy Mosaics",
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION,
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
        "LSApplicationCategoryType": "public.app-category.lifestyle",
        # The app talks only to its own server on 127.0.0.1.
        "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True},
    },
)
