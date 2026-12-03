"""Account-standardized risk differences and fixed-horizon decision gates."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.optimize import brentq
from scipy.stats import binomtest, chisquare, norm

from .simulate import ARMS, STRATA
from .warehouse import METRICS

ARM_LABELS = ("Control", "Checklist", "Reminder", "Checklist + reminder")
OUTCOMES = ("activated", "support", "canceled")
VS = np.array([[0, 0, 0, 0], [-1, 1, 0, 0], [-1, 0, 1, 0], [-1, 0, 0, 1]])
INTERACTION = np.array([1, -1, -1, 1])


def estimate(counts: np.ndarray, successes: np.ndarray, contrast: np.ndarray, alpha: float) -> dict[str, float]:
    """Compute a weighted risk difference and a sample-variance-based standard error."""
    weights = counts.sum(axis=1) / counts.sum()
    rates = successes / counts
    within_cell_variance = rates * (1 - rates) / (counts - 1)
    effect = float(weights @ (rates @ contrast))
    se = float(np.sqrt(weights**2 @ (within_cell_variance @ (contrast**2))))
    if se == 0:
        raise ValueError("Degenerate contrast. Use exact or score-based inference for sparse events.")
    critical = float(norm.isf(alpha / 2))
    return {
        "effect": effect, "se": se, "low": effect - critical * se, "high": effect + critical * se,
        "upper": effect + critical * se, "p": float(2 * norm.sf(abs(effect / se))),
    }


def holm(pvalues: list[float]) -> list[float]:
    """Adjust a prespecified family under arbitrary dependence."""
    running_max = 0.0
    adjusted = [0.0] * len(pvalues)
    ordered = sorted(enumerate(pvalues), key=lambda pair: pair[1])
    for rank, (index, raw) in enumerate(ordered):
        running_max = max(running_max, (len(pvalues) - rank) * raw)
        adjusted[index] = min(1.0, running_max)
    return adjusted


def planning(design: dict[str, Any]) -> dict[str, Any]:
    """Approximate one-contrast MDE and a separate illustrative all-gate design power."""
    n = design["accounts"] / len(ARMS)
    baseline = design["planning_activation_rate"]
    critical = norm.isf(design["nominal_alpha"] / 2)

    def activation_power(delta: float, use_floor: bool) -> float:
        treated = baseline + delta
        se = math.sqrt((baseline * (1 - baseline) + treated * (1 - treated)) / n)
        threshold = max(critical * se, design["activation_floor"] if use_floor else 0)
        power = norm.sf((threshold - delta) / se)
        if not use_floor:
            power += norm.cdf((-threshold - delta) / se)
        return float(power)

    def harm_power(control: float, delta: float, margin: float) -> float:
        treated = control + delta
        se = math.sqrt((control * (1 - control) + treated * (1 - treated)) / n)
        return float(norm.cdf((margin - critical * se - delta) / se))

    mde = brentq(lambda delta: activation_power(delta, False) - design["planning_power"], 0, 0.15)
    activation_gate = activation_power(0.030, True)
    support_gate = harm_power(0.085, 0.004, design["support_margin"])
    cancellation_gate = harm_power(0.045, 0.000, design["cancellation_margin"])
    return {
        "per_arm": int(n),
        "primary_mde": mde,
        "joint_approval_power": activation_gate * support_gate * cancellation_gate,
        "gate_powers": {"activation": activation_gate, "support": support_gate, "cancellation": cancellation_gate},
        "assumptions": "Normal approximation at +3 pp activation, +0.4 pp support and 0 pp cancellation. "
        "Equal arm sizes and independent metric estimates. No telemetry failures.",
    }


def null_recovery(counts: np.ndarray, control_rates: np.ndarray, alpha: float) -> dict[str, Any]:
    """Stress the analytic primary interval under an identical-arm Bernoulli null."""
    rng = np.random.default_rng(8942)
    iterations = 4000
    cell_sizes = counts[:, :2]
    weights = counts.sum(axis=1) / counts.sum()
    successes = rng.binomial(cell_sizes, control_rates[:, None], size=(iterations, *cell_sizes.shape))
    rates = successes / cell_sizes
    effects = (rates[:, :, 1] - rates[:, :, 0]) @ weights
    variances = rates * (1 - rates) / (cell_sizes - 1)
    errors = np.sqrt(variances.sum(axis=2) @ (weights**2))
    false_positives = int((np.abs(effects) > norm.isf(alpha / 2) * errors).sum())
    interval = binomtest(false_positives, iterations).proportion_ci()
    return {"trials": iterations, "rejections": false_positives, "rate": false_positives / iterations,
            "mc_interval": [interval.low, interval.high]}


def analyze(cells: list[tuple], quality: dict[str, int], design: dict[str, Any]) -> dict[str, Any]:
    tagged = {(row[0], row[1]): row[2:] for row in cells}
    table = np.array([[tagged[(stratum, arm)] for arm in ARMS] for stratum in STRATA])
    counts, successes = table[:, :, 0], table[:, :, 1:]
    totals = counts.sum(axis=0)
    weights = counts.sum(axis=1) / counts.sum()
    aggregate_p = float(chisquare(totals).pvalue)
    stratum_p = [float(chisquare(row).pvalue) for row in counts]
    valid = aggregate_p >= design["srm_alpha"] and min(stratum_p) >= design["srm_alpha"] / len(STRATA)
    alpha = design["nominal_alpha"]
    comparisons = {
        arm: {metric: estimate(counts, successes[:, :, METRICS.index(metric)], VS[i], alpha) for metric in OUTCOMES}
        for i, arm in enumerate(ARMS) if arm != "control"
    }
    activated = successes[:, :, METRICS.index("activated")]
    secondary = {
        "reminder": comparisons["reminder"]["activated"].copy(),
        "combined": comparisons["combined"]["activated"].copy(),
        "interaction": estimate(counts, activated, INTERACTION, alpha),
    }
    for item, pvalue in zip(secondary.values(), holm([value["p"] for value in secondary.values()]), strict=True):
        item["adjusted_p"] = pvalue

    solo = estimate(counts[:2], activated[:2], VS[1], alpha)
    team = estimate(counts[2:], activated[2:], VS[1], alpha)
    difference = team["effect"] - solo["effect"]
    subgroup_half_width = norm.isf(alpha / 2) * math.hypot(team["se"], solo["se"])
    checklist = comparisons["checklist"]
    gates = {
        "activation": checklist["activated"]["low"] > 0 and checklist["activated"]["effect"] >= design["activation_floor"],
        "support": checklist["support"]["upper"] < design["support_margin"],
        "cancellation": checklist["canceled"]["upper"] < design["cancellation_margin"],
    }
    status = "Freeze"
    if valid:
        status = "Eligible for pilot" if all(gates.values()) else "Hold"

    standardized_rates = np.einsum("s,sam->am", weights, successes / counts[:, :, None])
    effect = checklist["activated"]["effect"]
    std_base, std_treat = standardized_rates[:2, METRICS.index("activated")]
    sensitivity = []
    for missing in (0, 0.005, 0.010, 0.020, 0.040):
        sensitivity.append({"missing_per_arm": missing, "low_effect": effect - min(missing, 1 - std_base),
                            "high_effect": effect + min(missing, 1 - std_treat)})

    return {
        "metadata": {"synthetic": True, "accounts": int(totals.sum()), "as_of": design["as_of"], "seed": design["seed"]},
        "health": {**quality, "srm_p": aggregate_p, "valid": valid, "stratum_srm": dict(zip(STRATA, stratum_p, strict=True))},
        "arms": [
            {
                "id": arm, "label": ARM_LABELS[i], "n": int(totals[i]),
                "rates": dict(zip(METRICS, standardized_rates[i].tolist(), strict=True)),
                "observed_counts": dict(zip(METRICS, successes.sum(axis=0)[i].tolist(), strict=True)),
            }
            for i, arm in enumerate(ARMS)
        ],
        "comparisons": comparisons, "secondary": secondary,
        "decision": {
            "status": status, "gates": gates, "activation_floor": design["activation_floor"],
            "support_margin": design["support_margin"], "cancellation_margin": design["cancellation_margin"],
        },
        "planning": planning(design),
        "sensitivity": {"activation_worst_case": sensitivity, "subgroups": {
            "solo": solo, "team": team, "team_minus_solo": {"effect": difference, "low": difference - subgroup_half_width,
                                                          "high": difference + subgroup_half_width},
        }},
        "null_recovery": null_recovery(counts, activated[:, 0] / counts[:, 0], alpha),
    }
