"""Private interpreter entrypoint. The archive comes exclusively from the executable."""
import io
import json
import sys
import tempfile
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
try:
    stream = sys.stdin.buffer
    size = int.from_bytes(stream.read(4), "little")
    with tempfile.TemporaryDirectory(prefix="olympus-studio-") as folder:
        with zipfile.ZipFile(io.BytesIO(stream.read(size))) as core:
            core.extractall(folder)
        sys.path.insert(0, folder)
        from olympus import studio_bridge as bridge
        from olympus.models_catalog import warning_scope
        with warning_scope():
            data = bridge.dispatch(Path(folder), json.loads(stream.read().decode("utf-8")))
        print(json.dumps({"data": data}))
except Exception as error:
    print(json.dumps({"error": str(error)[:1000]}))
