"""Bundle the release allowlist, never local configuration or the user's .opencode tree."""
import runpy
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parents[1]
files = runpy.run_path(str(root / "scripts/launch-latest.py"))["_PACKAGE_FILES"]
with ZipFile(sys.argv[1], "w", compression=ZIP_DEFLATED) as archive:
    for name in sorted(files):
        print(f"cargo:rerun-if-changed=../../{name}")
        archive.write(root / name, name)
    print("cargo:rerun-if-changed=../bridge.py")
    archive.write(root / "studio/bridge.py", "bridge.py")
