"""Prepare a persistent release tree or run the published, CPU-only checks."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from minifact.workspace import check, prepare

# Algorithms, filenames and the historical source digests are part of the protocol.
# Run the actual study entry points, with their original import and file layout.
STAGES = {
    "archive": ["scripts/verify_research_archive.py"],
    "mechanism": ["mechanism_study/verify.py", "-m mechanism_study.bundle verify"],
    "accuracy": ["-m accuracy_study.verify verify", "-m accuracy_study.report verify",
                 "-m accuracy_study.bounds verify"],
    "direct": ["-m direct_study.bundle verify"],
    "transfer": ["-m transfer_study.bundle verify"],
    "qa": ["-m qa_study.bundle verify"],
    "evidence": ["-m evidence_study.bundle verify"],
    "retrieval": ["-m retrieval_study.bundle verify"],
    "alignment": ["-m alignment_study.release verify"],
    "essential": ["-m essential_study.release verify", "-I -S essential_study/crosscheck.py",
                  "-I -S essential_study/audit_tables.py"],
    "grounding": ["-m grounding_study.release verify", "-I -S grounding_study/crosscheck.py",
                  "-I -S grounding_study/report_tables.py"],
    "record": ["-m record_study.verify"],
    "repair": ["-m repair_study.verify"],
}


@contextmanager
def release_tree():
    with tempfile.TemporaryDirectory(prefix="minifact-") as directory:
        working = Path(directory) / "release"
        prepare(working)
        yield working


def run_tests():
    with release_tree() as working:
        subprocess.run(["node", "--test", "tests/annotation_app.test.cjs"], cwd=working, check=True)
        subprocess.run([sys.executable, "-B", "-X", "utf8", "-m", "unittest", "discover",
                        "-s", "tests", "-v"], cwd=working, check=True)


def verify(stages):
    with release_tree() as working:
        for stage in stages:
            for command in STAGES[stage]:
                subprocess.run([sys.executable, "-B", "-X", "utf8", *command.split()],
                               cwd=working, check=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(required=True, dest="action")
    sub.add_parser("check", help="Verify the relocated files without writing a workspace")
    sub.add_parser("test", help="Run the original Node and Python tests in isolation")
    build = sub.add_parser("prepare", help="Restore a separate tree for the original commands")
    build.add_argument("destination", type=Path, help="A directory that does not yet exist")
    replay = sub.add_parser("verify", help="Recompute published results in a temporary tree")
    replay.add_argument("--stage", action="append", choices=STAGES,
                        help="Repeat to select stages. Default: all public checks.")
    args = cli.parse_args()
    if args.action == "prepare":
        print(f"Prepared {prepare(args.destination)} files in {args.destination.resolve()}")
    elif args.action == "test":
        run_tests()
    elif args.action == "check":
        print(f"Verified {check()} published files")
    else:
        verify(args.stage or STAGES)


if __name__ == "__main__":
    main()
