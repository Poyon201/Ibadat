# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec file to build standalone Ibadat.exe for Windows."""

from pathlib import Path

block_cipher = None
SPEC_DIR = Path(SPECPATH)

datas = [
    (str(SPEC_DIR / "assets"), "assets"),
]

hiddenimports = [
    "pystray._win32",
    "pystray._xorg",
    "plyer.platforms.win.notification",
    "plyer.platforms.linux.notification",
    "PIL._imaging",
    "pygame",
    "pygame.mixer",
    "winreg",
]

a = Analysis(
    [str(SPEC_DIR / "main.py")],
    pathex=[str(SPEC_DIR)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "scipy", "pandas"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="Ibadat",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(SPEC_DIR / "assets" / "icons" / "ibadat.ico"),
)
