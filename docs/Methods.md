# Study protocol and methodology

## Estimand and hypotheses

The target is the average assignment effect of a checklist alone on 14-day first envelope completion for the simulated cohort of new workspaces. Control is the existing fictional onboarding workflow. Independently assign each eligible workspace with probability 1/4 to each cell of checklist × reminder, inside predefined solo/team × monthly/annual analysis strata. Randomization is probabilistic, so small allocation deviations are expected. Members within a workspace share the assigned experience. Cross-workspace spillover is absent by construction and needs evaluation in a real pilot.

Keep all assignments in the analysis. Viewing the onboarding screen, creating an envelope, and sending are downstream states. Conditioning on any can answer a different question and break randomization. Count one activation when an envelope is first completed after assignment and before day 14. Track any support contact by day 30 and any account cancellation by day 60. Metric windows are left-closed and right-open. Fix the 60-day maturity rule and analysis cutoff before evaluating effects.

## Estimation and quality

Calculate each arm’s probability in every stratum and standardize using the full assigned cohort’s stratum proportions. For a contrast with coefficients c and stratum weights w, the estimate is the weighted sum of within-stratum contrasts. Variance is the sum over strata and arm cells of w² c² p(1−p)/(n−1). Key assumptions include independent workspaces, adequate observations per cell, and eligibility measured before treatment. The large-sample Wald intervals suit this large simulated cohort. Low-count production guardrails need score, exact, or simulation-backed inference.

Analyze only after source and sample-ratio checks. Global four-cell chi-square threshold is 0.001. Apply a separate within-strata screen at 0.001/4 per stratum. SRM is diagnostic evidence only. A plausible allocation can coexist with arm-specific telemetry gaps. The checks detect contradictions and late arrivals present in a snapshot. An event that never reaches any ledger is intrinsically absent, so live evidence requires independent reconciliation.

## Outcome tests and gate

The primary test is two-sided at nominal 0.05. Operational eligibility requires the lower bound above zero, the point estimate at least +1.5 percentage points, and upper one-sided 97.5% excess harm bounds below +0.9 pp for support and +0.8 pp for cancellation. Exceeding the practical floor with the point estimate is a decision heuristic. There is no formal claim that the true effect exceeds +1.5 pp. Eligibility is the intersection of all gates. The 95% two-sided upper endpoint equals the 97.5% one-sided upper endpoint. The support/cancellation p-values in JSON test zero and have a different interpretation from the decision bounds. With broad harmful uncertainty, hold even when the point estimate is within margin.

The secondary activation family includes reminder-only vs. control, combined vs. control, and the additive interaction (combined − checklist − reminder + control). Holm controls family-wise error for these p-values. Intervals are nominal and need compatible simultaneous bands for familywise inference by interval. Solo/team splits and cross-arm guardrail comparisons are descriptive and exploratory. The solo/team contrast compares treatment effects on the risk-difference scale and its weighting uses subgroup-specific plan mixes.

## Design sensitivity and validation

At 16,000 accounts per arm, control rate 30%, fixed alpha 0.05 and 80% single-metric power, the approximate activation MDE is 1.445 pp. A separate planning scenario at +3 pp activation, +0.4 pp support, and zero cancellation change gives an approximate 33.0% all-gate pass probability under independent outcome estimates. Support alone has only 35.5% power in that scenario. A live design needs stakeholder tolerances and joint simulation with experienced correlation and traffic assumptions.

A 4,000-run binomial null simulation keeps study cell sizes and baseline stratum risks fixed. It checks approximate type I error under its stated model. Point-estimate sensitivity treats up to k pp of independently missed completions in each compared arm as false negatives and reports the least and most favorable standardized difference. It excludes false positives, changes in precision and assumptions about who was missed. The results file also makes the synthetic data-generating effects inspectable. Those are unavailable in a live trial.

## References

- Docusign Connect for representative envelope event semantics. [Event triggers](https://developers.docusign.com/platform/webhooks/connect/event-triggers)
- Microsoft for empirical examples of SRM diagnosis. [Fabijan et al.](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/)
- Spotify for multi-metric launch rules and guardrail design. [Risk-aware product decisions](https://engineering.atspotify.com/2024/03/risk-aware-product-decisions-in-a-b-tests-with-multiple-metrics)
- Holm for sequential familywise testing. [A simple sequentially rejective multiple test procedure](https://www.jstor.org/stable/4615733)
