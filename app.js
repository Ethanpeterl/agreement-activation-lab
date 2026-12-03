const metrics = {
  activated: {
    description: "At least one completed agreement within 14 days of assignment.",
    note: "Activation is the primary checklist outcome. Reminder and combined effects are secondary comparisons."
  },
  support: {
    description: "At least one support contact within 30 days of assignment.",
    note: "The checklist decision uses an upper confidence bound to rule out excess support contacts above the harm margin."
  },
  canceled: {
    description: "Workspace cancellation within 60 days of assignment.",
    note: "The checklist decision uses an upper confidence bound to rule out excess cancellations above the harm margin."
  }
};

const number = new Intl.NumberFormat("en-US");
const signedPoints = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2, minimumFractionDigits: 2, signDisplay: "exceptZero" });
const unsignedPoints = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2, minimumFractionDigits: 2 });
const percent = new Intl.NumberFormat("en-US", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });

function get(id) {
  return document.getElementById(id);
}

function points(value, signed = true) {
  return (signed ? signedPoints : unsignedPoints).format(value * 100) + " pp";
}

function pValue(value) {
  return value < 0.001 ? "p < .001" : "p = " + value.toFixed(3);
}

function node(tag, className, value) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (value != null) element.textContent = value;
  return element;
}

function chartScale(values) {
  const bound = Math.max(0.01, ...values.flatMap(item => [Math.abs(item.low), Math.abs(item.high)]));
  const unit = 0.005;
  const radius = Math.ceil(bound * 1.09 / unit) * unit;
  return { radius, position: value => 50 + value * 50 / radius };
}

function renderChart(results, key) {
  const arms = results.arms.filter(arm => arm.id !== "control");
  const scale = chartScale(arms.map(arm => results.comparisons[arm.id][key]));
  const comparisonRows = arms.map(arm => {
    const estimate = results.comparisons[arm.id][key];
    const primary = arm.id === "checklist";
    const row = node("div", "chart-row" + (primary ? " is-primary" : ""));
    const title = node("h3", "", arm.label);
    title.append(node("small", "", primary ? (key === "activated" ? "Primary comparison" : "Checklist guardrail") : "Secondary comparison"));
    const chart = node("div", "track");
    chart.setAttribute("aria-hidden", "true");
    const ref = node("span", "midline");
    ref.style.left = "50%";
    const line = node("span", "interval");
    line.style.left = scale.position(estimate.low) + "%";
    line.style.width = scale.position(estimate.high) - scale.position(estimate.low) + "%";
    const marker = node("span", "estimate");
    marker.style.left = scale.position(estimate.effect) + "%";
    chart.append(ref, line, marker);
    const stat = node("div", "stat");
    stat.append(node("strong", "", points(estimate.effect)));
    stat.append(node("span", "", "95% CI " + points(estimate.low) + " to " + points(estimate.high)));
    if (key === "activated" && results.secondary?.[arm.id]?.adjusted_p != null) {
      stat.append(node("span", "", "Adjusted " + pValue(results.secondary[arm.id].adjusted_p)));
    }
    row.append(title, chart, stat);
    return row;
  });

  const axis = node("div", "chart-row is-axis");
  axis.setAttribute("aria-hidden", "true");
  const ticks = node("div", "axis");
  [-scale.radius, -scale.radius / 2, 0, scale.radius / 2, scale.radius].forEach(tick => {
    const label = node("span", "", tick === 0 ? "0" : points(tick).replace(/\.00(?= pp)/, "").replace(/(\.\d)0(?= pp)/, "$1"));
    label.style.left = scale.position(tick) + "%";
    ticks.append(label);
  });
  axis.append(node("span"), ticks, node("span"));

  const control = results.arms.find(arm => arm.id === "control");
  get("metric-description").textContent = metrics[key].description + " Standardized control rate " + percent.format(control.rates[key]) + ".";
  get("effect-note").textContent = metrics[key].note + " Intervals shown are nominal.";
  get("effect-chart").replaceChildren(...comparisonRows, axis);
}

function renderFunnel(results) {
  const table = node("table", "funnel-table");
  const header = node("thead");
  const headers = node("tr");
  ["Study group", "Drafted", "Sent", "Completed"].forEach(name => {
    const cell = node("th", "", name);
    cell.scope = "col";
    headers.append(cell);
  });
  header.append(headers);
  const body = node("tbody");
  results.arms.forEach(arm => {
    const row = node("tr", arm.id === "checklist" ? "is-primary" : "");
    const title = node("th", "", arm.label);
    title.scope = "row";
    title.append(node("small", "", "n = " + number.format(arm.n)));
    row.append(title);
    ["draft", "sent", "activated"].forEach(stage => {
      const cell = node("td");
      cell.append(node("span", "funnel-value", percent.format(arm.rates[stage])));
      const bar = node("span", "funnel-bar");
      bar.setAttribute("aria-hidden", "true");
      bar.style.setProperty("--rate", 100 * arm.rates[stage] + "%");
      bar.append(node("i"));
      cell.append(bar);
      row.append(cell);
    });
    body.append(row);
  });
  table.append(header, body);
  get("funnel-table").replaceChildren(table);
}

function gates(results, supportMargin, cancellationMargin) {
  const { decision, health } = results;
  const primary = results.comparisons.checklist;
  return [
    {
      title: "Reliable experiment data",
      passed: health.valid,
      detail: "Assignment-balance " + pValue(health.srm_p) + " · " + number.format(health.duplicates) + " duplicate events handled."
    },
    {
      title: "Meaningful activation evidence",
      passed: primary.activated.low > 0 && primary.activated.effect >= decision.activation_floor,
      detail: "Estimate " + points(primary.activated.effect) + " must reach " + points(decision.activation_floor) +
        ". The lower 95% bound (" + points(primary.activated.low) + ") must be above zero."
    },
    {
      title: "Support contact guardrail",
      passed: primary.support.upper < supportMargin,
      detail: "Upper harm bound " + points(primary.support.upper) + " must be below " + points(supportMargin, false) + "."
    },
    {
      title: "Cancellation guardrail",
      passed: primary.canceled.upper < cancellationMargin,
      detail: "Upper harm bound " + points(primary.canceled.upper) + " must be below " + points(cancellationMargin, false) + "."
    }
  ];
}

function renderPolicy(results) {
  const support = Number(get("support-margin").value) / 100;
  const canceled = Number(get("cancellation-margin").value) / 100;
  const activeGates = gates(results, support, canceled);
  get("support-value").value = points(support, false);
  get("cancellation-value").value = points(canceled, false);

  get("gates").replaceChildren(...activeGates.map(gate => {
    const item = node("li");
    const evidence = node("div");
    evidence.append(node("strong", "", gate.title), node("p", "", gate.detail));
    item.append(evidence, node("span", "gate-status" + (gate.passed ? " pass" : ""), gate.passed ? "Pass" : "Blocked"));
    return item;
  }));

  const changed = Math.abs(support - results.decision.support_margin) > 1e-9 ||
    Math.abs(canceled - results.decision.cancellation_margin) > 1e-9;
  const status = !results.health.valid ? "Freeze" : activeGates.every(gate => gate.passed) ? "Eligible for pilot" : "Hold";
  get("policy-label").textContent = changed ? "Illustrative decision" : "Default policy";
  get("policy-status").textContent = changed ? status : results.decision.status;
}

function renderTechnical(results) {
  const details = node("details", "panel technical");
  const summary = node("summary", "", "Design assumptions and robustness");
  details.append(summary);
  const list = node("dl", "technical-content");
  if (results.planning?.primary_mde != null) {
    list.append(node("dt", "", "Minimum detectable effect"));
    list.append(node("dd", "", points(results.planning.primary_mde, false) + " under the planning model. The pilot uses a separate minimum practical effect."));
  }
  if (results.planning?.joint_approval_power != null) {
    list.append(node("dt", "", "Joint approval power"));
    list.append(node("dd", "", percent.format(results.planning.joint_approval_power) + " probability of clearing the activation and both harm gates under the planning model. " + (results.planning.assumptions ?? "")));
  }
  if (results.secondary?.interaction != null) {
    const interaction = results.secondary.interaction;
    list.append(node("dt", "", "Checklist × reminder interaction"));
    list.append(node("dd", "", "Estimated " + points(interaction.effect) + " with a nominal 95% interval from " + points(interaction.low) +
      " to " + points(interaction.high) + ". Adjusted " + pValue(interaction.adjusted_p) + "."));
  }
  const stress = results.sensitivity?.activation_worst_case;
  if (stress?.length) {
    // Show one stated-budget bound so readers can compare it directly with the clean result.
    const last = stress.at(-1);
    list.append(node("dt", "", "Missing-activation sensitivity"));
    list.append(node("dd", "", "Allowing missed activation for up to " + percent.format(last.missing_per_arm) + " of workspaces per group yields a bound from " +
      points(last.low_effect) + " to " + points(last.high_effect) + " on the checklist effect. This is a sensitivity range."));
  }
  const dataTitle = node("dt", "", "Reproduction data");
  const dataLinks = node("dd");
  const data = node("a", "", "Generated results (JSON)");
  data.href = "./results.json";
  dataLinks.append(data, " · Seed " + number.format(results.metadata.seed) + " · Cutoff " + results.metadata.as_of);
  list.append(dataTitle, dataLinks);
  details.append(list);
  get("funnel").after(details);
}

function populate(results) {
  if (results.metadata.synthetic !== true) throw new Error("Synthetic source attribution missing.");
  const decisionGates = gates(results, results.decision.support_margin, results.decision.cancellation_margin);
  const decision = results.decision.status;
  const blockers = decisionGates.filter(gate => !gate.passed);
  const reason = {
    Freeze: "Data checks failed. Repair the measurement before interpreting treatment effects.",
    Hold: "Evidence remains insufficient for a pilot." + (blockers.length === 1 ? " " + blockers[0].title + " remains unresolved." : ""),
    "Eligible for pilot": "The simulated checklist clears every gate. Take the protocol into a measured real-world pilot."
  };
  get("account-count").textContent = number.format(results.metadata.accounts);
  get("verdict").textContent = decision === "Hold" ? "Hold rollout" : decision;
  get("verdict-reason").textContent = reason[decision];
  get("primary-effect").textContent = points(results.comparisons.checklist.activated.effect);

  const reset = () => {
    const sliders = [[get("support-margin"), results.decision.support_margin], [get("cancellation-margin"), results.decision.cancellation_margin]];
    sliders.forEach(([input, margin]) => {
      input.max = String(Math.max(4, Math.ceil(margin * 150)));
      if (Math.abs(margin * 100 / 0.05 - Math.round(margin * 100 / 0.05)) > 1e-7) input.step = ".005";
      input.value = String(margin * 100);
    });
    renderPolicy(results);
  };

  reset();
  renderChart(results, "activated");
  renderFunnel(results);
  renderTechnical(results);
  get("analysis").hidden = false;
  document.querySelectorAll('input[name="metric"]').forEach(input => {
    input.addEventListener("change", () => renderChart(results, input.value));
  });
  get("policy-form").addEventListener("submit", event => event.preventDefault());
  get("policy-form").addEventListener("input", () => renderPolicy(results));
  get("reset-policy").addEventListener("click", reset);
}

async function load() {
  try {
    const response = await fetch("./results.json");
    if (!response.ok) throw new Error("HTTP " + response.status);
    populate(await response.json());
  } catch (error) {
    get("verdict").textContent = "Evidence unavailable";
    get("verdict-reason").textContent = "The generated results could not be loaded.";
    const report = get("load-error");
    report.textContent = location.protocol === "file:" ?
      "Open this directory through a local web server to load results.json. See the repository README for the command." :
      "Run the experiment pipeline to generate demo/results.json, then reload.";
    report.hidden = false;
    console.error(error);
  } finally {
    get("footer").hidden = false;
  }
}

load();
