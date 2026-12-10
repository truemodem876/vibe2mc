# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
root = Path(SPECPATH).parent

a = Analysis([str(root / 'main.py')], pathex=[str(root)], binaries=[],
    datas=[(str(root / 'icons'), 'icons'), (str(root / 'translations_en.json'), '.')],
    hiddenimports=['PySide6.QtSvg', 'hid'], hookspath=[], hooksconfig={},
    runtime_hooks=[], excludes=[], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='Vibe2MC',
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
    console=False, icon=str(root / 'icons' / 'app.ico'),
    version=str(root / 'packaging' / 'version_info.txt'))
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='Vibe2MC')
