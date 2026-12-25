"""Verify the six closed S01 trials without dependencies or writing any data."""
from hashlib import file_digest
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "results/S01_manifest_20261225_165941.json"


def verify():
    trials = json.loads(MANIFEST.read_text(encoding="utf-8"))["recordings"]
    expected = [f"T{i:02}_{'positive' if i <= 3 else 'negative'}" for i in range(1, 7)]
    if [t["trial"] for t in trials] != expected:
        raise ValueError("Unexpected S01 trial list")
    for trial in trials:
        files = trial["files"]
        paths = [Path(name) for name in files]
        if (len(paths) != 2 or {p.suffix for p in paths} != {".csv", ".json"}
                or len({p.stem for p in paths}) != 1):
            raise ValueError("Expected matching CSV and JSON")
        for name, digest in files.items():
            path = (ROOT / name).resolve(strict=True)
            if (path.parent != ROOT / "dataset/raw/S01"
                    or not path.stem.startswith(trial["trial"] + "_")
                    or ".partial." in path.name):
                raise ValueError(f"Unexpected file: {name}")
            with path.open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError(f"SHA-256 mismatch: {name}")
        print(trial["trial"], "CSV + JSON OK")
    print("S01: 12/12 files verified")


if __name__ == "__main__":
    verify()
