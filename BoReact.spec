import sys
import tomllib
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files


root = Path(SPECPATH)
icons = "BoReact/ui/icons"
analysis = Analysis(
    ["BoReact/ui/main_window.py"],
    pathex=[str(root)],
    datas=[(icons, icons)] + collect_data_files("rdkit"),
)
pyz = PYZ(analysis.pure)

if sys.platform == "win32":
    exe = EXE(
        pyz, analysis.scripts, analysis.binaries, analysis.datas,
        name="BoReact", console=True, icon=str(root / icons / "app.ico"),
    )
elif sys.platform == "darwin":
    from PIL import Image, ImageOps

    version = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    icon = Path(workpath) / "BoReact.icns"
    with Image.open(root / icons / "BoReact_logo_transparent.png") as logo:
        ImageOps.pad(logo, (1024, 1024)).save(icon)

    exe = EXE(
        pyz, analysis.scripts, name="BoReact",
        exclude_binaries=True, console=False, target_arch="arm64",
    )
    collection = COLLECT(exe, analysis.binaries, analysis.datas, name="BoReact")
    app = BUNDLE(
        collection,
        name="BoReact.app",
        icon=str(icon),
        bundle_identifier="org.chimie-paristech-ctm.boreact",
        version=version,
        info_plist={"CFBundleVersion": version},
    )
else:
    raise SystemExit("Build BoReact on Windows or macOS.")
