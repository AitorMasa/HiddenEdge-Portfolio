"""Small, explicit orchestrator for the public HiddenEdge workflow."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "scripts" / "build_trendline_v6_dataset.py"
TRAIN = ROOT / "scripts" / "train_trendline_selector_v7.py"
VERIFY_TESTS = (
    "tests/test_trendline_engine_v6.py",
    "tests/test_teacher_ranker.py",
    "tests/test_trade_outcomes.py",
    "tests/test_exit_management.py",
)


def run(label: str, command: list[str], *, dry_run: bool) -> None:
    print(f"\n[STAGE] {label}")
    print("        " + " ".join(command))
    if dry_run:
        return
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(ROOT / "src")
    subprocess.run(command, cwd=ROOT, env=environment, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Orquesta el pipeline público de HiddenEdge")
    parser.add_argument(
        "--stage",
        choices=("build", "train", "verify", "all"),
        default="verify",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    python = sys.executable

    if args.stage in {"build", "train", "all"}:
        run("dataset", [python, str(BUILD)], dry_run=args.dry_run)
    if args.stage in {"train", "all"}:
        run("selector-v7", [python, str(TRAIN)], dry_run=args.dry_run)
    if args.stage in {"verify", "all"}:
        command = [
            python,
            "-m",
            "pytest",
            *VERIFY_TESTS,
            "-q",
            "-p",
            "no:cacheprovider",
            "--basetemp",
            str(ROOT / "artifacts" / "test_tmp"),
        ]
        run("tests", command, dry_run=args.dry_run)

    print("\n[OK] Pipeline completado")


if __name__ == "__main__":
    main()
