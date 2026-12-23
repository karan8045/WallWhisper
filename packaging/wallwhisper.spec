# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for bundling WallWhisper as a local desktop application."""

block_cipher = None

a = Analysis(
    ['../wallwhisper/main.py'],
    pathex=['..'],
    binaries=[],
    datas=[('../assets/models/hand_landmarker.task', 'assets/models')],
    hiddenimports=['mediapipe', 'sklearn.linear_model', 'sklearn.ensemble', 'sounddevice'],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    cipher=block_cipher,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    name='WallWhisper',
    debug=False,
    strip=False,
    upx=True,
    console=False,
)
