"""Generate a fictional SaaS event ledger from known outcome probabilities."""

from __future__ import annotations

import csv
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

ARMS = ("control", "checklist", "reminder", "combined")
STRATA = ("solo_monthly", "solo_annual", "team_monthly", "team_annual")
STRATUM_EFFECT = (0.0, 0.025, 0.075, 0.09)


def generate(raw: Path, design: dict[str, Any]) -> dict[str, list[float]]:
    """Write two deterministic source files and return finite-population design effects."""
    raw.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(design["seed"])
    start = datetime.fromisoformat(design["signup_start"])
    count = design["accounts"]
    strata = rng.choice(4, size=count, p=[0.40, 0.22, 0.23, 0.15])
    assigned = rng.integers(0, len(ARMS), size=count)
    exposures = rng.random(count) < 0.72
    behavior = rng.random((count, 8))
    days = rng.integers(0, design["signup_days"], size=count)
    truth = np.zeros((3, len(ARMS)))
    with (raw / "assignments.csv").open("w", newline="", encoding="utf-8") as assignments, (
        raw / "events.csv"
    ).open("w", newline="", encoding="utf-8") as events:
        assignment_writer = csv.writer(assignments, lineterminator="\n")
        event_writer = csv.writer(events, lineterminator="\n")
        assignment_writer.writerow(("account_id", "stratum", "arm", "assigned_at"))
        event_writer.writerow(("event_id", "account_id", "kind", "occurred_at", "ingested_at"))
        for index in range(count):
            account = f"a{index:07}"
            segment = int(strata[index])
            arm = int(assigned[index])
            date = start + timedelta(days=int(days[index]))
            base = 0.265 + STRATUM_EFFECT[segment]
            checklist = (0.046 if segment < 2 else 0.067) * exposures[index]
            reminder = 0.012 * exposures[index]
            probability = np.array([
                [base, base + checklist, base + reminder, base + checklist + reminder - 0.005 * exposures[index]],
                [0.085, 0.085 + 0.010 * exposures[index], 0.086, 0.085 + 0.012 * exposures[index]],
                [0.045, 0.045 - 0.001 * exposures[index], 0.046, 0.046],
            ])
            truth += probability
            activation, support, cancellation = behavior[index, :3] < probability[:, arm]
            sent = activation or behavior[index, 3] < 0.31 + 0.02 * (arm in (1, 3))
            drafted = sent or behavior[index, 4] < 0.34
            increments = [
                ("onboarding_seen", bool(exposures[index]), 0.1),
                ("draft_created", drafted, 0.2 + behavior[index, 5] * 2),
                ("envelope_sent", sent, 2.3 + behavior[index, 6] * 3),
                ("envelope_completed", activation, 5.5 + behavior[index, 7] * 8),
                ("envelope_completed", sent and not activation and behavior[index, 7] < 0.15, 15.5),
                ("support_contacted", support, 18.0),
                ("account_canceled", cancellation, 45.0),
            ]
            assignment_writer.writerow((account, STRATA[segment], ARMS[arm], date.isoformat()))
            for event_number, (kind, happened, offset) in enumerate(increments):
                if not happened:
                    continue
                occurred = date + timedelta(days=float(offset))
                received = occurred + timedelta(minutes=1)
                event_id = f"{account}-{event_number}"
                event_writer.writerow((event_id, account, kind, occurred.isoformat(), received.isoformat()))
                if (index + event_number) % 31 == 0:
                    retry = received + timedelta(minutes=3)
                    event_writer.writerow((event_id, account, kind, occurred.isoformat(), retry.isoformat()))
    effects = (truth - truth[:, :1]) / count
    return dict(zip(("activated", "support", "canceled"), effects.tolist(), strict=True))
