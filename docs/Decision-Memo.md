# Growth decision memo

**Recommendation — Hold the simulated rollout and fix the support uncertainty.**

In a factorial simulation with 64,000 new workspaces, checklist assignment increased 14-day first agreement completion by **4.47 percentage points** (95% CI **3.45–5.48**). Per 1,000 similar synthetic assignments, that corresponds to about 45 additional activations, with an interval of about 35–55.

The estimated 30-day support increase was 0.43 pp. Its one-sided 97.5% upper bound reached **1.05 pp**, above the modeled **0.90 pp** tolerance. At that bound, about 10.5 additional workspaces per 1,000 would contact support at least once, against a modeled tolerance of 9. Cancellation passed its protocol rule. Its upper bound was 0.25 pp against a tolerance of 0.80 pp. These are implications of the synthetic study.

| Option | Consequence |
|---|---|
| Ramp the checklist broadly | More synthetic activations and an unresolved chance of excess support load. Fails the decision rule. |
| Revise checklist and run a real, instrumented pilot | Can distinguish confusing onboarding steps from higher productive usage. Requires support categorization, event reconciliation and guardrail-sized traffic. |
| Keep current onboarding | Avoids near-term support exposure and defers the chance to validate a promising activation mechanism. |

For a real pilot, use agreements completed within 14 days of assignment as the first gate, confirm sustained repeat usage and paid conversion, involve support in setting acceptable ticket rates and severity, and size on the tightest guardrail. Investigate independently measured ingestion completeness by arm before reading results. Use a fixed horizon or a formally designed sequential rule, monitored business protections and named rollback ownership. The synthetic result provides a worked decision process. Live customer impact and subscription economics are unmeasured.
