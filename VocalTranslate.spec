from PyInstaller.utils.hooks import collect_all

datas = [("assets", "assets"), ("LICENSE", ".")]
binaries = []
hiddenimports = []

for package in (
    "sherpa_onnx",
    "argostranslate",
    "ctranslate2",
    "sentencepiece",
    "_sounddevice_data",
    "faster_whisper",
    "wtpsplit_lite",
    "onnxruntime",
    "tokenizers",
    "huggingface_hub",
    "pynput",
    "pyaudiowpatch",
):
    try:
        found_datas, found_binaries, found_hidden = collect_all(package)
    except Exception:
        continue
    datas += found_datas
    binaries += found_binaries
    hiddenimports += found_hidden

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="VocalTranslate",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon="assets/icon.ico",
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="VocalTranslate",
)
