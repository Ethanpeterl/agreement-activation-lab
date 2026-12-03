# Architecture

```mermaid
flowchart LR
  Plan["Fixed study design<br/>design.toml"] --> Generator["Seeded assignment and outcome generator"]
  Generator --> Raw["Local raw CSVs<br/>assignment ledger · timestamped product events"]
  Raw --> Checks["DuckDB data contracts<br/>schema · uniqueness · follow-up · as-of"]
  Checks --> Mart["Event replay and account mart<br/>dedupe → UTC windows → one account row"]
  Mart --> Cells["16 aggregate cells<br/>4 baseline strata × 4 arms"]
  Cells --> Stats["SciPy + NumPy<br/>ITT · confidence bounds · Holm · power"]
  Stats --> Report["Aggregate JSON"]
  Report --> Demo["Static decision console"]
  Report --> Memo["Executive recommendation"]
  Bad["Invalid data"] -. "gate" .-> Checks
```

- **Runtime.** Python 3.13, DuckDB, NumPy and SciPy. A static HTML, CSS and JavaScript console reads only aggregate results. No service, database credentials, trackers or backend API are required.
- **Data placement.** The pipeline writes raw CSV to `.local/raw/` and validated Parquet to `.local/processed/`. Both directories are ignored by Git. The reproducible artifact is `demo/results.json`. Use separate `--work` paths for concurrent executions.
- **Invariants.** Assignments are immutable and every assigned account must have 60 days of follow-up. Identical retries may re-enter the ledger. Contradictory retries, unsupported status, missing accounts, impossible timestamps, and newly arrived events after the analysis cutoff within a metric window stop execution. The single synthetic journey per account must exhibit draft, send, and completion in order whenever these stages occur. A live multi-agreement product needs a separate envelope key. CI regenerates results in a separate directory and compares the report.
- **Live extension.** A real implementation needs authenticated event intake, idempotency tokens, independent source reconciliation, delayed-receipt monitoring, event/schema versioning, exposure and assignment integrity logs, access control and private-data retention rules. The local simulator exercises event semantics and missing-receipt tests.
