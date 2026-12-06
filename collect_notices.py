# SPDX-License-Identifier: AGPL-3.0-only

from importlib.metadata import distribution
from pathlib import Path
from shutil import copy2
import sys
import sysconfig


if __name__ == "__main__":
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=True)
    for path in (Path("LICENSE"), Path("THIRD-PARTY-NOTICES.md"), *Path("licenses").glob("*.txt")):
        copy2(path, output)

    for name in ("pypdf", "PySide6", "PySide6-Essentials", "PySide6-Addons", "shiboken6", "PyInstaller"):
        package = distribution(name)
        for entry in package.files or ():
            if not any(part.lower().startswith(("license", "copying", "notice")) for part in entry.parts):
                continue
            source = package.locate_file(entry)
            if source.is_file():
                target = output / name / entry.name
                target.parent.mkdir(exist_ok=True)
                copy2(source, target)

    python_license = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
    if not python_license.is_file():
        python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if python_license.is_file():
        copy2(python_license, output / "Python-LICENSE.txt")
    (output / "Python-version.txt").write_text(sys.version + "\n", encoding="utf-8")
