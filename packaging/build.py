"""Build the double-click package for this computer's system. A package can only be built on its own system, so
GitHub Actions builds both (.github/workflows/build.yml). Run from the repo root:

    python -m pip install -r packaging/requirements.txt
    python packaging/build.py

Output: a zip in dist/ that needs no Python or Node.
"""

from __future__ import annotations

import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
NAME = "Wushiland Planner"
DIST = ROOT / "dist"
MAC = sys.platform == "darwin"


def pyinstaller(tmp: str) -> None:
    icon = Path(tmp) / ("icon.icns" if MAC else "icon.ico")
    Image.open(ROOT / "data/assets/logos/pearl_icon_yellow.png").save(icon, sizes=[(32, 32), (64, 64), (128, 128), (256, 256)])
    extra = ["--windowed", "--osx-bundle-identifier", "com.wushiland.planner",
             "--add-data", f"{ROOT / 'data'}{os.pathsep}starter_data"] if MAC else ["--console"]
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--name", NAME, *extra,
        "--icon", str(icon),
        "--paths", str(ROOT / "backend"),
        *[a for scripts in sorted(ROOT.glob("skills/*/scripts")) for a in ("--paths", str(scripts))],
        "--add-data", f"{ROOT / 'skills'}{os.pathsep}skills",  # SKILL.md and references/, read at run time
        "--add-data", f"{ROOT / 'frontend/dist'}{os.pathsep}web",
        "--collect-submodules", "uvicorn",
        "--collect-data", "tzdata",  # Windows has no time zone database of its own
        "--hidden-import", "openpyxl",
        "--hidden-import", "sqlalchemy.dialects.sqlite",  # loaded by name at run time, so PyInstaller can't see it
        "--exclude-module", "tkinter", "--exclude-module", "matplotlib", "--exclude-module", "pytest",
        "--workpath", str(Path(tmp) / "work"), "--specpath", tmp, "--distpath", str(DIST),
        str(ROOT / "backend/launcher.py"),
    ], check=True)


def package_windows() -> Path:
    app = DIST / NAME
    shutil.copytree(ROOT / "data", app / "data", dirs_exist_ok=True)
    (app / "outputs").mkdir(exist_ok=True)
    shutil.copy(ROOT / "packaging/START HERE.txt", app)
    (app / ".env").unlink(missing_ok=True)  # a package must never carry anyone's key
    (app / "planner.db").unlink(missing_ok=True)  # ...or anyone's accounts and chats
    return Path(shutil.make_archive(str(DIST / f"{NAME} Windows"), "zip", DIST, NAME))


def package_mac() -> Path:
    app = DIST / f"{NAME}.app"
    plist = app / "Contents/Info.plist"
    info = plistlib.loads(plist.read_bytes())
    info["LSUIElement"] = True  # it has no windows of its own, so no Dock icon stuck bouncing
    plist.write_bytes(plistlib.dumps(info))
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True)  # the edit broke the signature

    folder = DIST / "package" / NAME
    shutil.rmtree(folder.parent, ignore_errors=True)
    folder.mkdir(parents=True)
    subprocess.run(["ditto", str(app), str(folder / app.name)], check=True)
    shutil.copy(ROOT / "packaging/START HERE (Mac).txt", folder / "START HERE.txt")
    out = DIST / f"{NAME} Mac.zip"
    out.unlink(missing_ok=True)
    subprocess.run(["ditto", "-c", "-k", "--keepParent", str(folder), str(out)], check=True)  # keeps the app's symlinks
    return out


def main() -> None:
    subprocess.run("npm run build", shell=True, check=True, cwd=ROOT / "frontend")
    subprocess.run(["git", "checkout", "--", "frontend/tsconfig.tsbuildinfo"], cwd=ROOT, check=False)
    with tempfile.TemporaryDirectory() as tmp:  # outside OneDrive, which locks files mid-build
        pyinstaller(tmp)
    print(f"Built {package_mac() if MAC else package_windows()}")


if __name__ == "__main__":
    main()
