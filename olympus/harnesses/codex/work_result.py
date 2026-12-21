"""Private, append-only evidence for a single offline verification attempt."""

import json
import os

from .kovan import digest, directory, plain
from .work_session import require


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _read(path):
    info = plain(path)
    require(info.st_size <= 4 * 1024 * 1024)
    with path.open("rb") as stream:
        require(os.path.samestat(info, os.fstat(stream.fileno())))
        data = stream.read(info.st_size + 1)
    require(len(data) == info.st_size and os.path.samestat(info, plain(path)))
    return data


def _create(path, data):
    require(len(data) <= 4 * 1024 * 1024, "Offline evidence exceeds its recovery limit.")
    with path.open("xb") as stream:
        require(stream.write(data) == len(data))
        stream.flush()
        os.fsync(stream.fileno())


class Journal:
    """The host retains the latest reference outside the worktree and journal."""

    def __init__(self, state, witness):
        self.state = state
        self.witness = witness
        self.length = 0
        self.reference = None

    def capture(self, patch, **binding):
        _create(self.state / "proposal.patch", patch)
        self.record("proposal", sha256=digest(patch), **binding)

    def record(self, phase, **evidence):
        directory(self.state)
        data = encode(dict(phase=phase, previous=self.reference, **evidence))
        _create(self.state / f"{self.length:02d}.json", data)
        reference = digest(data)
        require(self.witness(phase, reference) is True, "The host did not retain the original receipt.")
        self.reference = reference
        self.length += 1

    def check(self):
        if self.length:
            self.read(self.state, self.reference)

    @staticmethod
    def read(state, reference):
        """Read and compare only. Never derive authority from a file in the candidate."""
        directory(state)
        records = []
        last = None
        # At most eight checks before and after, one edit and three status records.
        for i in range(20):
            path = state / f"{i:02d}.json"
            if not os.path.lexists(path):
                break
            data = _read(path)
            row = json.loads(data)
            require(isinstance(row, dict) and row["previous"] == last)
            records.append(row)
            last = digest(data)
        require(records and last == reference and records[0]["phase"] == "proposal",
                "Missing or mismatched host receipt.")
        require({p.name for p in state.glob("*.json")} == {f"{i:02d}.json" for i in range(len(records))})
        patch = _read(state / "proposal.patch")
        require(records[0]["sha256"] == digest(patch), "The original proposal changed.")
        return records, patch
