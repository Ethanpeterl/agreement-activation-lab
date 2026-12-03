"""Execute the analysis from the source design through a browser-ready results file."""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
import tomllib

import duckdb

from .inference import analyze
from .simulate import generate
from .warehouse import ROOT, build


def run(work_dir: Path, output: Path, design_file: Path = ROOT / "design.toml") -> dict:
    with design_file.open("rb") as source:
        design = tomllib.load(source)
    truth = generate(work_dir / "raw", design)
    cells, health = build(work_dir / "raw", work_dir / "processed", datetime.fromisoformat(design["as_of"]))
    report = analyze(cells, health, design)
    report["simulation_truth"] = truth
    rendered = json.dumps(report, indent=2, allow_nan=False) + "\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=output.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(rendered)
    try:
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=ROOT / ".local")
    parser.add_argument("--out", type=Path, default=ROOT / "demo" / "results.json")
    parser.add_argument("--design", type=Path, default=ROOT / "design.toml")
    options = parser.parse_args()
    try:
        report = run(options.work, options.out, options.design)
    except (OSError, ValueError, duckdb.Error) as error:
        sys.exit(f"Analysis stopped. {error}")
    print(f"Synthetic accounts: {report['metadata']['accounts']:,} | Decision: {report['decision']['status']}")


if __name__ == "__main__":
    main()
