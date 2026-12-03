# Data dictionary

Every input is generated. Timestamps are UTC without offset in the files and are interpreted as UTC. The project processes no documents, recipient details or real-user information. The simulator creates at most one agreement journey per workspace. A production multi-agreement instrument would need a separate envelope key before any lineage checks.

| Table | Field | Type and meaning |
|---|---|---|
| assignments.csv | account_id | Synthetic unique workspace ID and analysis unit |
| assignments.csv | stratum | Solo/team crossed with monthly/annual plan, measured before randomization |
| assignments.csv | arm | Control, checklist, reminder, or combined |
| assignments.csv | assigned_at | Enrollment timestamp and origin of every metric window |
| events.csv | event_id | Idempotency key. Exact replays can have later ingest times. |
| events.csv | account_id | Workspace foreign key |
| events.csv | kind | onboarding_seen, draft_created, envelope_sent, envelope_completed, support_contacted, account_canceled |
| events.csv | occurred_at | Time when action occurred. Used to determine window eligibility. |
| events.csv | ingested_at | Time when the record arrived. Must be earlier than the report's UTC cutoff for inclusion. |
| account_mart.parquet | exposed, draft, sent, activated | Binary 14-day indicators. Exposed is descriptive. |
| account_mart.parquet | support, canceled | Binary 30-day and 60-day harm indicators |
| results.json | rates | Standardized arm probabilities at the complete study population’s four-stratum mix |
| results.json | observed_counts | Raw arm event counts. Counts and standardized rates have different uses. |
| results.json | effect, low, high, upper | Risk difference, nominal two-sided 95% endpoints, and one-sided 97.5% upper endpoint |
| results.json | simulation_truth | Mean difference between the simulator’s arm-specific Bernoulli probabilities over this fixed synthetic population |
