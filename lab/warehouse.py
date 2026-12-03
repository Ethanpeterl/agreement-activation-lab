"""Validate source contracts and derive the account-level evidence in DuckDB."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import duckdb

from .simulate import ARMS, STRATA

ROOT = Path(__file__).resolve().parents[1]
METRICS = ("exposed", "draft", "sent", "activated", "support", "canceled")
EVENT_KINDS = (
    "onboarding_seen", "draft_created", "envelope_sent",
    "envelope_completed", "support_contacted", "account_canceled",
)


def build(raw: Path, processed: Path, as_of: datetime) -> tuple[list[tuple], dict[str, int]]:
    """Return small aggregate tables. The account mart stays local as Parquet."""
    processed.mkdir(parents=True, exist_ok=True)
    with duckdb.connect() as database:
        database.execute(
            "CREATE TABLE assignments AS SELECT * FROM read_csv(?, header=true, columns="
            "{'account_id':'VARCHAR','stratum':'VARCHAR','arm':'VARCHAR','assigned_at':'TIMESTAMP'})",
            [str(raw / "assignments.csv")],
        )
        database.execute(
            "CREATE TABLE raw_events AS SELECT * FROM read_csv(?, header=true, columns="
            "{'event_id':'VARCHAR','account_id':'VARCHAR','kind':'VARCHAR',"
            "'occurred_at':'TIMESTAMP','ingested_at':'TIMESTAMP'})",
            [str(raw / "events.csv")],
        )
        checks = [
            ("invalid assignment", """SELECT count(*) FROM assignments
                WHERE account_id IS NULL OR stratum IS NULL OR arm IS NULL OR assigned_at IS NULL
                OR NOT list_contains(?, stratum) OR NOT list_contains(?, arm)""", [list(STRATA), list(ARMS)]),
            ("duplicate assignment", "SELECT count(*) - count(DISTINCT account_id) FROM assignments", []),
            ("immature assignment", "SELECT count(*) FROM assignments WHERE assigned_at + INTERVAL 60 DAY > ?", [as_of]),
            ("null, unexpected, or impossible event", """SELECT count(*) FROM raw_events AS e
                LEFT JOIN assignments AS a USING (account_id)
                WHERE e.event_id IS NULL OR a.account_id IS NULL OR e.kind IS NULL
                OR NOT list_contains(?, e.kind) OR e.occurred_at IS NULL OR e.ingested_at IS NULL
                OR e.occurred_at < a.assigned_at OR e.ingested_at < e.occurred_at""", [list(EVENT_KINDS)]),
            ("conflicting retry", """SELECT count(*) FROM (
                SELECT event_id FROM raw_events GROUP BY event_id
                HAVING count(DISTINCT (account_id, kind, occurred_at)) > 1)""", []),
            ("late arrivals inside a decision window", """SELECT count(*) FROM raw_events AS e
                JOIN assignments AS a USING (account_id) WHERE e.ingested_at >= ?
                AND e.occurred_at < a.assigned_at + CASE e.kind
                    WHEN 'support_contacted' THEN INTERVAL 30 DAY
                    WHEN 'account_canceled' THEN INTERVAL 60 DAY
                    ELSE INTERVAL 14 DAY END
                AND NOT EXISTS (SELECT 1 FROM raw_events AS receipt
                    WHERE receipt.event_id = e.event_id AND receipt.ingested_at < ?)""", [as_of, as_of]),
        ]
        for name, query, parameters in checks:
            count, = database.execute(query, parameters).fetchone()
            if count:
                raise ValueError(f"{name}: {count} record(s). Decision frozen.")

        query = (ROOT / "sql" / "account_mart.sql").read_text(encoding="utf-8")
        database.execute("CREATE TABLE mart AS " + query, {"as_of": as_of})
        count, = database.execute(
            """WITH chronology AS (
                SELECT e.account_id,
                    min(e.occurred_at) FILTER (WHERE kind = 'draft_created') AS first_draft,
                    min(e.occurred_at) FILTER (WHERE kind = 'envelope_sent') AS first_send,
                    min(e.occurred_at) FILTER (WHERE kind = 'envelope_completed') AS first_completion
                FROM raw_events AS e
                JOIN assignments AS a USING (account_id)
                WHERE e.occurred_at < a.assigned_at + INTERVAL 14 DAY AND e.ingested_at < ?
                GROUP BY e.account_id
            )
            SELECT count(*) FROM chronology
            WHERE (first_send IS NOT NULL AND (first_draft IS NULL OR first_draft > first_send))
                OR (first_completion IS NOT NULL AND (first_send IS NULL OR first_send > first_completion))""",
            [as_of],
        ).fetchone()
        if count:
            raise ValueError(f"Inconsistent funnel: {count} record(s). Decision frozen.")
        aggregate_columns = ", ".join(f"sum({metric})" for metric in METRICS)
        cells = database.execute(
            f"SELECT stratum, arm, count(*), {aggregate_columns} FROM mart GROUP BY stratum, arm"
        ).fetchall()
        if len(cells) != len(ARMS) * len(STRATA) or any(cell[2] < 2 for cell in cells):
            raise ValueError("Missing or undersized arm-by-stratum cell. Decision frozen.")
        database.execute("COPY mart TO ? (FORMAT PARQUET)", [str(processed / "account_mart.parquet")])
        events, duplicates = database.execute(
            "SELECT count(*), count(*) - count(DISTINCT event_id) FROM raw_events"
        ).fetchone()
    return cells, {"raw_events": events, "duplicates": duplicates, "cells": len(cells)}
