"""Build the dbt mart and compare exact account assignments and six outcomes."""

import argparse
from collections import defaultdict
import csv
from datetime import datetime
import json
from math import isclose
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib

import duckdb

from .inference import analyze
from .simulate import generate
from .warehouse import ROOT, METRICS, build

KEYS = ("account_id", "stratum", "arm")
COLUMN_HEADER = ",".join((*KEYS, *METRICS))


def parse_show(output: str) -> list[tuple]:
    lines = output.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip().lower() == COLUMN_HEADER), None)
    if start is None:
        raise ValueError("dbt show did not return the expected account mart CSV header.")
    result = []
    for row in csv.reader(lines[start + 1:]):
        if not row:
            continue
        if len(row) != len(KEYS) + len(METRICS):
            raise ValueError("Unexpected dbt account mart CSV row.")
        result.append((*row[:len(KEYS)], *(int(value) for value in row[len(KEYS):])))
    return sorted(result)


def metrics_by_cell(rows: list[tuple]) -> list[tuple]:
    cells = defaultdict(lambda: [0] * (len(METRICS) + 1))
    for _, stratum, arm, *flags in rows:
        summary = cells[(stratum, arm)]
        for index, value in enumerate((1, *flags)):
            summary[index] += value
    return [(stratum, arm, *summary) for (stratum, arm), summary in cells.items()]


def reports_match(actual, expected) -> bool:
    """Allow the same cross-platform floating tolerance as the release checker."""
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(reports_match(actual[k], expected[k]) for k in actual)
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(reports_match(x, y) for x, y in zip(actual, expected))
    if isinstance(actual, float) and isinstance(expected, float):
        return isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12)
    return type(actual) is type(expected) and actual == expected


def run_dbt(workspace: Path, design: dict, target: str, profile: Path | None) -> list[tuple]:
    project = workspace / "dbt"
    shutil.copytree(ROOT / "dbt", project)
    seeds = project / "seeds"
    seeds.mkdir(exist_ok=True)
    for name in ("assignments.csv", "events.csv"):
        shutil.copyfile(workspace / "raw" / name, seeds / name)

    args = [
        "--project-dir", str(project),
        "--profiles-dir", str(profile or project),
        "--target", target,
        "--vars", json.dumps({"as_of": datetime.fromisoformat(design["as_of"]).isoformat()}),
        "--static-analysis", "off",
    ]
    env = {**os.environ, "ACTIVATION_DBT_DATABASE": str(workspace / "dbt.duckdb")}
    subprocess.run(["dbt", "build", *args], env=env, check=True)
    result = subprocess.run(
        ["dbt", "show", "--inline", "select * from {{ ref('account_mart') }}",
         "--quiet", "--output", "csv", "--limit", "-1", *args],
        env=env, check=True, stdout=subprocess.PIPE, encoding="utf-8",
    )
    return parse_show(result.stdout)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=ROOT / ".local")
    parser.add_argument("--target", choices=("local", "snowflake"), default="local")
    parser.add_argument("--profiles-dir", type=Path)
    options = parser.parse_args()
    if options.target == "snowflake" and options.profiles_dir is None:
        parser.error("Provide --profiles-dir for an authorized Snowflake sandbox profile.")
    design = tomllib.loads((ROOT / "design.toml").read_text(encoding="utf-8"))
    options.work.mkdir(parents=True, exist_ok=True)

    try:
        with TemporaryDirectory(prefix="activation-dbt-", dir=options.work.resolve()) as directory:
            workspace = Path(directory)
            generate(workspace / "raw", design)
            cells, health = build(workspace / "raw", workspace / "canonical", datetime.fromisoformat(design["as_of"]))
            with duckdb.connect() as database:
                expected = database.execute(
                    "SELECT " + ", ".join((*KEYS, *METRICS)) + " FROM read_parquet(?) ORDER BY account_id",
                    [str(workspace / "canonical" / "account_mart.parquet")],
                ).fetchall()
            actual = run_dbt(workspace, design, options.target,
                             options.profiles_dir.resolve() if options.profiles_dir else None)
            if actual != expected:
                raise ValueError("Account IDs, strata, assignment arms, or their six outcome flags differ.")
            observed_cells = metrics_by_cell(actual)
            if sorted(observed_cells) != sorted(cells):
                raise ValueError("Arm-by-stratum totals differ.")
            report = analyze(observed_cells, health, design)
            published = json.loads((ROOT / "demo" / "results.json").read_text(encoding="utf-8"))
            published.pop("simulation_truth")
            if not reports_match(report, published):
                raise ValueError("The statistical report differs from the published release.")
            print(json.dumps({
                "target": options.target,
                "account_rows_matched": len(actual),
                "outcomes_per_account": len(METRICS),
                "cells_matched": len(observed_cells),
                "decision": report["decision"]["status"],
                "checklist_activation_pp": round(report["comparisons"]["checklist"]["activated"]["effect"] * 100, 2),
                "published_report_match": True,
            }))
    except (OSError, ValueError, subprocess.CalledProcessError, duckdb.Error) as error:
        sys.exit(f"dbt verification stopped. {error}")


if __name__ == "__main__":
    main()
