# Agreement Activation Lab

**Would an onboarding checklist earn a rollout? Hold.** In a fictional product experiment, checklist assignment increased the chance that a new workspace completed its first agreement by **4.47 percentage points** (95% CI **3.45–5.48 pp**). The support guardrail’s upper harm bound reached **1.05 pp** against a **0.90 pp** tolerance. The same experiment gave positive activation evidence and insufficient support safety evidence.

This independent, AI-assisted portfolio study uses **64,000 synthetic workspaces**. It has no affiliation with Docusign and uses no employer, user, revenue, or production data.

[Open the live interactive demo](https://ethanlefkowitz.com/agreement-activation-lab/)

![Decision console showing the randomized treatment effects and Hold decision](evidence/demo-desktop.png)

## Decision and evidence

| Primary contrast, checklist vs. control | Effect | Nominal 95% interval | Decision rule |
|---|---:|---:|---|
| First completed envelope by day 14 | +4.47 pp | +3.45 to +5.48 pp | Pass. Positive lower bound and estimate ≥ +1.50 pp. |
| Any support contact by day 30 | +0.43 pp | −0.18 to +1.05 pp | Hold. Upper 97.5% bound exceeds +0.90 pp. |
| Any cancellation by day 60 | −0.22 pp | −0.69 to +0.25 pp | Pass. Upper 97.5% bound below +0.80 pp. |

The experiment randomizes by workspace across checklist × reminder. DuckDB validates assignment and receipt records, removes 5,056 duplicate deliveries and constructs a fixed-horizon intention-to-treat account mart. The analysis standardizes over four prespecified account segments, checks sample ratio (global p = 0.512), adjusts secondary activation tests with Holm, and separates design power from observed effects. Single-metric MDE was 1.44 pp. Joint approval power under a different named planning scenario was approximately 33%. See the [study protocol](docs/Methods.md) and [decision memo](docs/Decision-Memo.md).

## Reproduce and open the demo

Run from the repo root with Python 3.13:

```sh
python -m venv .venv
```

Activate with `source .venv/bin/activate` on macOS or Linux. On Windows PowerShell use `& .\.venv\Scripts\Activate.ps1` or substitute `.\.venv\Scripts\python.exe` for `python`.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m lab.run --out .local/verified-results.json
python tests/compare_report.py demo/results.json .local/verified-results.json
python -m http.server 8051 --bind 127.0.0.1 --directory demo
```

Open [the local decision console](http://127.0.0.1:8051/). Compare the four arms and stress-test support and cancellation margins. The demo uses the checked-in aggregate report. Serving it locally works without regenerating the data. For GitHub Pages, serve the contents of `demo/` from a Pages publishing branch.

## Architecture and artifacts

The [dbt and Snowflake extension](docs/Warehouse-Parity.md) reproduces the published experiment on 64,000 synthetic account rows. The local dbt build matched the original DuckDB pipeline, and running the compiled dbt model in Snowflake matched the same row fingerprints across all 16 arm-by-stratum cells.

- [Architecture diagram](docs/Architecture.md), [study protocol and limitations](docs/Methods.md), [data dictionary](docs/Data-Dictionary.md)
- [Decision memo](docs/Decision-Memo.md), [generated statistical results](demo/results.json), [account-level SQL](sql/account_mart.sql)
- [Validation tests](tests/test_analysis.py), [reproduction workflow](.github/workflows/validate.yml), [MIT license](LICENSE)

The synthetic outcome probabilities are in source code, and the generated report includes the known mechanism effect. A real trial must validate turnover, cross-workspace spillover, independent event completeness, support capacity, and downstream paid usage. The results support practicing a decision under uncertainty and preparing a real pilot.
