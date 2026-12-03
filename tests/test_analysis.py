"""Contract and statistical regression tests."""

from datetime import datetime, timedelta
import csv
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import tomllib
import unittest

import numpy as np
from scipy.stats import norm

from lab.inference import analyze, estimate, holm
from lab.simulate import ARMS, STRATA, generate
from lab.warehouse import ROOT, build


class StatsTests(unittest.TestCase):
    def test_standardized_difference_and_sampling_variance(self):
        counts = np.array([[80, 20], [20, 80]])
        completed = np.array([[16, 6], [10, 48]])
        result = estimate(counts, completed, np.array([-1, 1]), 0.05)
        expected_se = (0.25 * (0.16 / 79 + 0.21 / 19 + 0.25 / 19 + 0.24 / 79)) ** 0.5
        self.assertAlmostEqual(result["effect"], 0.10)
        self.assertAlmostEqual(result["se"], expected_se)
        self.assertAlmostEqual(result["upper"], 0.10 + norm.isf(0.025) * expected_se)

    def test_holm_restores_order_and_is_monotone(self):
        np.testing.assert_allclose(holm([0.04, 0.005, 0.03, 0.80]), [0.09, 0.02, 0.09, 0.80])

    def test_bad_ratio_freezes_otherwise_passing_example(self):
        design = tomllib.loads((ROOT / "design.toml").read_text(encoding="utf-8"))
        cells = [(stratum, arm, 20000 if arm == "control" else 10000, 2000, 2000, 1900,
                  1000, 100, 100) for stratum in STRATA for arm in ARMS]
        report = analyze(cells, {"duplicates": 0}, design)
        self.assertEqual(report["decision"]["status"], "Freeze")
        self.assertFalse(report["health"]["valid"])


class WarehouseTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.raw = self.root / "raw"
        self.processed = self.root / "processed"
        self.design = tomllib.loads((ROOT / "design.toml").read_text(encoding="utf-8"))
        self.design["accounts"] = 3200
        self.as_of = datetime.fromisoformat(self.design["as_of"])
        generate(self.raw, self.design)

    def test_retries_do_not_change_account_outcomes(self):
        cells, stats = build(self.raw, self.processed, self.as_of)
        self.assertGreater(stats["duplicates"], 0)
        copy = self.root / "unique"
        shutil.copytree(self.raw, copy)
        event_path = copy / "events.csv"
        with event_path.open(newline="", encoding="utf-8") as source:
            rows = list(csv.reader(source))
        first_receipts = {}
        for row in rows[1:]:
            first_receipts.setdefault(row[0], row)
        with event_path.open("w", newline="", encoding="utf-8") as destination:
            csv.writer(destination).writerows([rows[0], *first_receipts.values()])
        canonical, counts = build(copy, self.processed, self.as_of)
        self.assertCountEqual(cells, canonical)
        self.assertEqual(counts["duplicates"], 0)
        self.assertEqual(sum(row[2] for row in canonical), self.design["accounts"])

    def test_duplicate_assignment_is_rejected(self):
        path = self.raw / "assignments.csv"
        first = path.read_text(encoding="utf-8").splitlines()[1]
        with path.open("a", encoding="utf-8", newline="") as handle:
            handle.write(first + "\n")
        with self.assertRaisesRegex(ValueError, "duplicate assignment"):
            build(self.raw, self.processed, self.as_of)

    def test_conflicting_retry_is_rejected(self):
        path = self.raw / "events.csv"
        with path.open(newline="", encoding="utf-8") as handle:
            rows = csv.reader(handle)
            next(rows)
            event = next(rows)
        event[2] = "account_canceled"
        with path.open("a", newline="", encoding="utf-8") as handle:
            csv.writer(handle, lineterminator="\n").writerow(event)
        with self.assertRaisesRegex(ValueError, "conflicting retry"):
            build(self.raw, self.processed, self.as_of)

    def test_immature_followup_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "immature assignment"):
            build(self.raw, self.processed, datetime(2025, 3, 10))

    def test_day_14_completion_is_excluded_but_assignment_remains(self):
        events_path = self.raw / "events.csv"
        with events_path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            fields = reader.fieldnames
            rows = list(reader)
        target = next(row["account_id"] for row in rows if row["kind"] == "envelope_completed"
                      and row["occurred_at"][:10] < "2025-02-15")
        with (self.raw / "assignments.csv").open(newline="", encoding="utf-8") as handle:
            record = next(row for row in csv.DictReader(handle) if row["account_id"] == target)
        assigned = datetime.fromisoformat(record["assigned_at"])
        happened = (assigned + timedelta(days=14)).isoformat()
        received = (assigned + timedelta(days=14, minutes=1)).isoformat()
        initial, _ = build(self.raw, self.processed, self.as_of)
        for row in rows:
            if row["account_id"] == target and row["kind"] == "envelope_completed":
                row.update(occurred_at=happened, ingested_at=received)
        with events_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        later, _ = build(self.raw, self.processed, self.as_of)
        self.assertEqual(sum(row[2] for row in initial), sum(row[2] for row in later))
        self.assertEqual(sum(row[6] for row in initial) - sum(row[6] for row in later), 1)

    def test_new_late_outcome_freezes_analysis(self):
        path = self.raw / "events.csv"
        last_assignment = (self.raw / "assignments.csv").read_text(encoding="utf-8").splitlines()[1].split(",")
        with path.open("a", newline="", encoding="utf-8") as handle:
            csv.writer(handle, lineterminator="\n").writerow(
                ("independent_test_event", last_assignment[0], "support_contacted",
                 last_assignment[3], self.as_of.isoformat())
            )
        with self.assertRaisesRegex(ValueError, "late arrivals"):
            build(self.raw, self.processed, self.as_of)

    def test_completion_before_send_freezes_analysis(self):
        path = self.raw / "events.csv"
        with path.open(newline="", encoding="utf-8") as source:
            rows = list(csv.reader(source))
        target = next(row[1] for row in rows[1:] if row[2] == "envelope_completed")
        send = next(row for row in rows[1:] if row[1] == target and row[2] == "envelope_sent")
        early = datetime.fromisoformat(send[3]) - timedelta(minutes=10)
        for row in rows[1:]:
            if row[1] == target and row[2] == "envelope_completed":
                row[3] = early.isoformat()
                row[4] = max(early, datetime.fromisoformat(row[4])).isoformat()
        with path.open("w", newline="", encoding="utf-8") as destination:
            csv.writer(destination, lineterminator="\n").writerows(rows)
        with self.assertRaisesRegex(ValueError, "Inconsistent funnel"):
            build(self.raw, self.processed, self.as_of)
