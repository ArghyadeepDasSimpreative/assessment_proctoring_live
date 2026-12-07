# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all

mediapipe_datas, mediapipe_binaries, mediapipe_hiddenimports = collect_all('mediapipe')

a = Analysis(
    ['src/main.py'],
    pathex=[],
    binaries=mediapipe_binaries,
    datas=mediapipe_datas + [
        ('src/models/blaze_face_short_range.tflite', 'src/models'),
        ('models/face_landmarker.task', 'models'),
        ('models/pose_landmarker.task', 'models'),
        ('models/yolov8n.onnx', 'models'),
    ],
    hiddenimports=mediapipe_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='SkolariqProctor',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='SkolariqProctor',
)