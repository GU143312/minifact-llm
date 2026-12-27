"""Compare calibration outputs for the pinned and relocated trees on the same host."""
import csv
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPORT = Path("reports/accuracy_20261214")
INPUTS = ("registration.json", "runs.json", "calls.csv", "capacity.json")
OUTPUTS = ("pairs.csv", "risk_coverage.csv", "results.json", "power.json")


def rebuild(root, target):
    target.mkdir()
    for name in INPUTS:
        shutil.copyfile(root / REPORT / name, target / name)
    # Each source tree gets a fresh interpreter. Nothing in the release is overwritten.
    code = ("from accuracy_study.report import rebuild; from pathlib import Path; "
            "import sys; rebuild(Path(sys.argv[1]), save=True)")
    subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", code, str(target)],
                   cwd=root, check=True)


def pairs(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def compare(original, restored):
    with tempfile.TemporaryDirectory() as directory:
        before, after = (Path(directory) / name for name in ("old", "new"))
        rebuild(original, before)
        rebuild(restored, after)
        for name in OUTPUTS:
            if (before / name).read_bytes() != (after / name).read_bytes():
                raise ValueError(f"Migration changed {name}")
            print(f"{name} matches the pre-migration rebuild byte for byte")

        # Separately diagnose the platform difference against the published CSV.
        # The Windows job enforces exact equality with every released artifact.
        archived = pairs(original / REPORT / "pairs.csv")
        computed = pairs(after / "pairs.csv")
        differences = []
        for expected, actual in zip(archived, computed, strict=True):
            expected_score, actual_score = expected.pop("score"), actual.pop("score")
            if expected != actual or bool(expected_score) != bool(actual_score):
                raise ValueError("Non-score change against the original ledger")
            if expected_score != actual_score:
                differences.append(abs(float(expected_score) - float(actual_score)))
        print(f"{len(archived)} decisions and transitions match the release. "
              f"{len(differences)} score strings differ. "
              f"Maximum absolute difference {max(differences, default=0):.6g}")


if __name__ == "__main__":
    compare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
