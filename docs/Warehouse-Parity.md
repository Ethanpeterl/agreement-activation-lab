# dbt and Snowflake experiment mart

The dbt project independently implements the randomized-account mart from the same two synthetic seed files as the original SQL pipeline. It keeps every mature assignment, deduplicates by first available event receipt, and applies the same 14-, 30-, and 60-day half-open windows. Adapter-specific macros choose Snowflake `TIMESTAMP_NTZ` and `DATEADD` or their DuckDB equivalents. The original input validation runs before loading either target.

## Verified locally

dbt 2.0.14 with its DuckDB adapter passed eight data tests and matched the original DuckDB SQL pipeline on **64,000 account rows**, six outcome flags per account, and all **16 arm-by-stratum cells**. Recomputing inference from those rows reproduced the published **+4.47 percentage-point** checklist effect and **Hold** decision.

The verifier compares exact account-level values before rebuilding the statistical report. Floating-point scalars in that report use relative tolerance `1e-9` and absolute tolerance `1e-12`. Both paths use the same downstream estimator after independent SQL transformations.

```sh
python -m pip install -r requirements.txt -r requirements-dbt.txt
python -m lab.dbt_parity
```

The verifier stages a temporary dbt project and generated CSVs under `.local/` by default. It returns a short JSON summary. Use `--work /path/to/scratch` to change the working directory.

## Verified in Snowflake

On December 3, 2026, the Snowflake trial warehouse ran the dbt-compiled mart through Snowsight. The sandbox had 64,000 synthetic assignments and 161,664 event receipts. All 16 arm-by-stratum groups matched DuckDB on account counts and SHA-256 fingerprints of the ordered account rows, including assignment and all six outcome flags.

The cloud verification ran SQL compiled by dbt 2.0.14. The trial lacked a configured SAML identity provider, so the dbt CLI could compile the Snowflake target but could not authenticate with browser SSO. The signed-in worksheet loaded the synthetic sources and executed the compiled SQL. The dbt CLI data tests passed separately on DuckDB.

## Run against a connected Snowflake sandbox

1. Use a dedicated sandbox database/schema and a role allowed to read and write in that schema. dbt seeds load two generated tables, and dbt materializes the account mart in the target schema.
2. Use an external `profiles.yml` directory. The [example profile](../dbt/snowflake.profiles.example.yml) shows browser SSO for accounts configured for it. For a different supported authentication method, configure the `agreement_activation` profile with a `snowflake` target using dbt's connection instructions. [Snowflake adapter setup](https://docs.getdbt.com/docs/local/connect-data-platform/snowflake-setup)
3. Authenticate directly with Snowflake, then run the same full-row comparison from the repository root.

```sh
python -m lab.dbt_parity --target snowflake --profiles-dir /path/to/private-profile-directory
```

Keep generated seeds and authentication settings outside version control. The comparison prints only aggregate verification results. The Snowflake command repeats the warehouse comparison through the dbt CLI when a supported connection is available.
