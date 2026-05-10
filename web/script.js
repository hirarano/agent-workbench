const RUNS_BASE = "../runs";

const els = {
  runSelect: document.querySelector("#runSelect"),
  backendLabel: document.querySelector("#backendLabel"),
  modelLabel: document.querySelector("#modelLabel"),
  stepsCount: document.querySelector("#stepsCount"),
  promptTokens: document.querySelector("#promptTokens"),
  completionTokens: document.querySelector("#completionTokens"),
  totalTokens: document.querySelector("#totalTokens"),
  scenarioTitle: document.querySelector("#scenarioTitle"),
  scenarioBody: document.querySelector("#scenarioBody"),
  runIdPill: document.querySelector("#runIdPill"),
  timeline: document.querySelector("#timeline"),
  stepTabs: document.querySelector("#stepTabs"),
  stepDetail: document.querySelector("#stepDetail"),
  runsBody: document.querySelector("#runsBody")
};

let cachedManifest = null;

async function fetchJson(path) {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) throw new Error(`failed to load ${path}: ${response.status}`);
  return response.json();
}

async function loadManifest() {
  cachedManifest = await fetchJson(`${RUNS_BASE}/manifest.json`);
  els.runSelect.innerHTML = cachedManifest.runs
    .slice()
    .reverse()
    .map((name) => `<option value="${name}">${name.replace(".json", "")}</option>`)
    .join("");
  await renderRunsTable(cachedManifest.runs);
  if (cachedManifest.latest) await loadRun(cachedManifest.latest);
}

async function loadRun(filename) {
  const trace = await fetchJson(`${RUNS_BASE}/${filename}`);
  renderRun(trace);
}

function renderRun(trace) {
  els.backendLabel.textContent = trace.backend;
  els.modelLabel.textContent = trace.model;
  els.stepsCount.textContent = trace.steps.length;
  els.promptTokens.textContent = trace.total_prompt_tokens.toLocaleString();
  els.completionTokens.textContent = trace.total_completion_tokens.toLocaleString();
  els.totalTokens.textContent = trace.total_tokens.toLocaleString();
  els.scenarioTitle.textContent = trace.scenario;
  els.scenarioBody.textContent = trace.summary || "Run completed.";
  els.runIdPill.textContent = trace.run_id;

  els.timeline.innerHTML = trace.steps.map((step) => `
    <div class="timeline-item ${step.ok ? "done" : "fail"}" data-step="${step.index}">
      <strong>${step.index}. ${step.title}</strong>
      <p><code>${step.tool}</code> &middot; ${step.duration_ms} ms &middot; ${step.prompt_tokens + step.completion_tokens} tokens</p>
    </div>
  `).join("");

  els.stepTabs.innerHTML = trace.steps.map((step, i) => `
    <button data-index="${i}" class="${i === 0 ? "active" : ""}">${step.index}. ${step.tool}</button>
  `).join("");

  showStepDetail(trace, 0);

  els.stepTabs.onclick = (event) => {
    if (!(event.target instanceof HTMLButtonElement)) return;
    document.querySelectorAll("#stepTabs button").forEach((b) => b.classList.remove("active"));
    event.target.classList.add("active");
    showStepDetail(trace, parseInt(event.target.dataset.index, 10));
  };
}

function showStepDetail(trace, index) {
  const step = trace.steps[index];
  if (!step) return;
  const lines = [
    `tool: ${step.tool}`,
    `args: ${JSON.stringify(step.args, null, 2)}`,
    `ok: ${step.ok}`,
    `duration_ms: ${step.duration_ms}`,
    `prompt_tokens: ${step.prompt_tokens}`,
    `completion_tokens: ${step.completion_tokens}`,
    "",
    "--- output preview ---",
    step.output_preview || "(empty)"
  ];
  els.stepDetail.textContent = lines.join("\n");
}

async function renderRunsTable(filenames) {
  const rows = await Promise.all(
    filenames.map(async (name) => {
      const trace = await fetchJson(`${RUNS_BASE}/${name}`);
      return `<tr>
        <td><code>${trace.run_id}</code></td>
        <td>${trace.backend}</td>
        <td>${trace.model}</td>
        <td>${trace.steps.length}</td>
        <td>${trace.total_tokens.toLocaleString()}</td>
      </tr>`;
    })
  );
  els.runsBody.innerHTML = rows.join("");
}

els.runSelect.addEventListener("change", (event) => {
  loadRun(event.target.value);
});

loadManifest().catch((error) => {
  els.scenarioTitle.textContent = "No runs found";
  els.scenarioBody.textContent = `Run the agent first: python3 -m agentops.cli run --scenario "..." --workspace .scratch --runs-dir runs (${error.message})`;
});
