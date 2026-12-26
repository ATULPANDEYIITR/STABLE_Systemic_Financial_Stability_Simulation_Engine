'use strict';

const $ = (id) => document.getElementById(id);
const percent = (value) => (Number(value || 0) * 100).toFixed(2) + '%';
const amount = (value) => new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 }).format(Number(value || 0));
const svgNS = 'http://www.w3.org/2000/svg';
let basePayload = null;
let latestReport = null;
let latestAssumptions = null;
let latestComparison = null;
let latestReverseStress = null;
let latestSensitivity = null;
let authenticationRequired = false;
let tokenPromptPromise = null;
let historyOffset = 0;
const historyPageSize = 10;

const presets = {
  baseline: { name: 'Baseline', asset_loss_rate: 0.025, funding_outflow_rate: 0.04, recovery_rate: 0.50, fire_sale_haircut: 0.12 },
  adverse: { name: 'Adverse', asset_loss_rate: 0.075, funding_outflow_rate: 0.09, recovery_rate: 0.35, fire_sale_haircut: 0.22 },
  severe: { name: 'Severe', asset_loss_rate: 0.14, funding_outflow_rate: 0.16, recovery_rate: 0.20, fire_sale_haircut: 0.35 }
};

function setMessage(message, type) {
  const element = $('form-message');
  element.textContent = message;
  element.className = ('form-message ' + (type || '')).trim();
}

function updateAccessButton() {
  const tokenPresent = Boolean(sessionStorage.getItem('stable_api_token'));
  $('access-button').textContent = authenticationRequired
    ? (tokenPresent ? 'API access unlocked' : 'Unlock API access')
    : 'Local API access';
}

function requestApiToken(message) {
  if (tokenPromptPromise) return tokenPromptPromise;
  tokenPromptPromise = new Promise((resolve) => {
    const dialog = $('auth-dialog');
    const form = $('auth-form');
    const field = $('api-token');
    $('auth-message').textContent = message || 'Enter the server API token to access simulation and run history endpoints.';
    field.value = '';
    const submit = (event) => {
      event.preventDefault();
      const token = field.value.trim();
      if (token.length < 32) {
        $('auth-message').textContent = 'The access token must contain at least 32 characters.';
        return;
      }
      sessionStorage.setItem('stable_api_token', token);
      field.value = '';
      dialog.close();
      updateAccessButton();
      resolve(true);
    };
    const cancel = (event) => event.preventDefault();
    form.addEventListener('submit', submit, { once: true });
    dialog.addEventListener('cancel', cancel, { once: true });
    dialog.showModal();
  });
  return tokenPromptPromise.finally(() => {
    tokenPromptPromise = null;
  });
}

async function apiFetch(url, options = {}) {
  const send = () => {
    const headers = new Headers(options.headers || {});
    const token = sessionStorage.getItem('stable_api_token');
    if (authenticationRequired && token) headers.set('Authorization', 'Bearer ' + token);
    return fetch(url, { ...options, headers });
  };
  let response = await send();
  if (response.status === 401 && authenticationRequired) {
    sessionStorage.removeItem('stable_api_token');
    updateAccessButton();
    await requestApiToken('The API token was rejected. Enter the correct token to retry this request.');
    response = await send();
  }
  return response;
}

function readScenario() {
  const preset = $('preset').value;
  return {
    name: preset === 'custom' ? 'Custom assumptions' : presets[preset].name,
    asset_loss_rate: Number($('asset-loss').value) / 100,
    funding_outflow_rate: Number($('funding-outflow').value) / 100,
    recovery_rate: Number($('recovery-rate').value) / 100,
    fire_sale_haircut: Number($('haircut').value) / 100,
    liquidity_facility_coverage: Number($('facility-coverage').value) / 100,
    netting_effectiveness: Number($('netting-effectiveness').value) / 100
  };
}

function syncOutputs() {
  $('asset-loss-value').textContent = Number($('asset-loss').value).toFixed(1) + '%';
  $('funding-outflow-value').textContent = Number($('funding-outflow').value).toFixed(1) + '%';
  $('recovery-rate-value').textContent = Number($('recovery-rate').value).toFixed(1) + '%';
  $('haircut-value').textContent = Number($('haircut').value).toFixed(1) + '%';
  $('facility-coverage-value').textContent = Number($('facility-coverage').value).toFixed(0) + '%';
  $('netting-effectiveness-value').textContent = Number($('netting-effectiveness').value).toFixed(0) + '%';
  $('runs-value').textContent = $('runs').value + ' runs';
}

function loadPreset(name) {
  const scenario = presets[name];
  if (!scenario) return;
  $('asset-loss').value = scenario.asset_loss_rate * 100;
  $('funding-outflow').value = scenario.funding_outflow_rate * 100;
  $('recovery-rate').value = scenario.recovery_rate * 100;
  $('haircut').value = scenario.fire_sale_haircut * 100;
  $('facility-coverage').value = 0;
  $('netting-effectiveness').value = 0;
  syncOutputs();
}

function formatMoney(value) { return amount(value) + ' units'; }

function renderReport(report) {
  latestReport = report;
  const stress = report.stress_test;
  const mc = report.monte_carlo;
  $('metric-institutions').textContent = stress.institution_count;
  $('metric-defaults').textContent = stress.defaulted_institutions + ' / ' + stress.institution_count;
  $('metric-defaults-foot').textContent = percent(stress.defaulted_asset_share) + ' of system assets in defaulted institutions';
  $('metric-loss').textContent = percent(stress.system_loss_to_assets);
  $('metric-cvar').textContent = percent(mc.cvar_95_system_loss_ratio);
  $('loss-total-value').textContent = formatMoney(stress.total_system_losses);
  $('direct-value').textContent = formatMoney(stress.total_direct_losses);
  $('contagion-value').textContent = formatMoney(stress.total_contagion_losses);
  const total = stress.total_system_losses || 0;
  const directShare = total > 0 ? stress.total_direct_losses / total * 100 : 0;
  const contagionShare = total > 0 ? stress.total_contagion_losses / total * 100 : 0;
  $('direct-bar').setAttribute('width', String(directShare));
  $('contagion-bar').setAttribute('x', String(directShare));
  $('contagion-bar').setAttribute('width', String(contagionShare));
  $('loss-insight').textContent = total === 0
    ? 'No modeled losses occurred under these assumptions. This does not imply that the institutions are risk-free.'
    : directShare.toFixed(1) + '% of modeled losses are direct; ' + contagionShare.toFixed(1) + '% arise from interbank credit transmission. The deterministic stress test produced ' + stress.contagion_rounds + ' contagion round(s).';
  $('mean-loss').textContent = percent(mc.mean_system_loss_ratio);
  $('var-loss').textContent = percent(mc.var_95_system_loss_ratio);
  $('p99-loss').textContent = percent(mc.p99_system_loss_ratio);
  $('run-seed').textContent = mc.runs.toLocaleString() + ' runs · Seed ' + mc.seed;
  $('last-run').textContent = 'Last run: ' + new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  renderHistogram(mc.histogram);
  renderInstitutions(stress.institutions, mc.institution_metrics);
  renderNetwork(basePayload.network, stress.institutions);
  renderNetworkDiagnostics(report.network_analysis);
  $('download-report').disabled = false;
}

function renderHistogram(bins) {
  const svg = $('distribution-chart');
  svg.replaceChildren();
  const width = 640, height = 190, left = 36, right = 12, top = 10, bottom = 26;
  const plotWidth = width - left - right, plotHeight = height - top - bottom;
  const maxCount = Math.max(1, ...bins.map((bin) => bin.count));
  for (let step = 0; step <= 4; step += 1) {
    const y = top + plotHeight * step / 4;
    const line = document.createElementNS(svgNS, 'line');
    line.setAttribute('x1', left); line.setAttribute('x2', width - right);
    line.setAttribute('y1', y); line.setAttribute('y2', y); line.setAttribute('class', 'chart-grid');
    svg.append(line);
  }
  const slot = plotWidth / bins.length;
  bins.forEach((bin, index) => {
    const barHeight = Math.max(1, (bin.count / maxCount) * plotHeight);
    const rect = document.createElementNS(svgNS, 'rect');
    rect.setAttribute('x', left + index * slot + 5);
    rect.setAttribute('y', top + plotHeight - barHeight);
    rect.setAttribute('width', Math.max(2, slot - 10));
    rect.setAttribute('height', barHeight);
    rect.setAttribute('rx', '3'); rect.setAttribute('class', 'chart-bar');
    const title = document.createElementNS(svgNS, 'title');
    title.textContent = bin.count + ' runs · ' + percent(bin.lower) + ' to ' + percent(bin.upper);
    rect.append(title); svg.append(rect);
  });
  [0, 2, 4, 6, 8, 10].forEach((index) => {
    const x = left + plotWidth * index / 10;
    const label = document.createElementNS(svgNS, 'text');
    label.setAttribute('x', x); label.setAttribute('y', height - 6);
    label.setAttribute('text-anchor', index === 0 ? 'start' : index === 10 ? 'end' : 'middle');
    label.setAttribute('class', 'chart-label');
    label.textContent = (bins[bins.length - 1].upper * index / 10 * 100).toFixed(1) + '%';
    svg.append(label);
  });
}

function renderInstitutions(institutions, metrics) {
  const body = $('institution-rows');
  body.replaceChildren();
  const metricById = new Map((metrics || []).map((metric) => [metric.id, metric]));
  institutions.forEach((institution) => {
    const row = document.createElement('tr');
    const metric = metricById.get(institution.id);
    const values = [
      institution.name,
      formatMoney(institution.direct_loss),
      formatMoney(institution.contagion_loss),
      formatMoney(institution.remaining_equity),
      metric ? percent(metric.probability_of_default) : '—',
      metric ? formatMoney(metric.expected_total_loss) : '—'
    ];
    values.forEach((value) => {
      const cell = document.createElement('td');
      cell.textContent = value;
      row.append(cell);
    });
    const statusCell = document.createElement('td');
    const pill = document.createElement('span');
    pill.className = 'status-pill ' + (institution.defaulted ? 'status-default' : 'status-healthy');
    pill.textContent = institution.defaulted ? 'Default · R' + (institution.failure_round ?? 0) : 'Capital positive';
    statusCell.append(pill);
    row.append(statusCell);
    body.append(row);
  });
}

function renderNetwork(network, results) {
  const canvas = $('network-canvas'); canvas.replaceChildren();
  const svg = document.createElementNS(svgNS, 'svg');
  svg.setAttribute('viewBox', '0 0 520 160'); svg.setAttribute('role', 'presentation');
  const nodes = [
    { x: 88, y: 81 }, { x: 218, y: 35 }, { x: 350, y: 55 }, { x: 420, y: 124 }, { x: 205, y: 125 }
  ];
  const exposures = network.exposures;
  const maxExposure = Math.max(1, ...exposures.flat());
  exposures.forEach((row, lender) => row.forEach((value, borrower) => {
    if (value <= 0 || lender === borrower) return;
    const line = document.createElementNS(svgNS, 'line');
    line.setAttribute('x1', nodes[lender].x); line.setAttribute('y1', nodes[lender].y);
    line.setAttribute('x2', nodes[borrower].x); line.setAttribute('y2', nodes[borrower].y);
    line.setAttribute('stroke', '#5c9cba'); line.setAttribute('stroke-opacity', String(.2 + .55 * value / maxExposure));
    line.setAttribute('stroke-width', String(.8 + 2.1 * value / maxExposure));
    line.setAttribute('marker-end', 'url(#arrow)'); svg.append(line);
  }));
  const defs = document.createElementNS(svgNS, 'defs');
  const marker = document.createElementNS(svgNS, 'marker');
  marker.setAttribute('id', 'arrow'); marker.setAttribute('viewBox', '0 0 10 10'); marker.setAttribute('refX', '8'); marker.setAttribute('refY', '5');
  marker.setAttribute('markerWidth', '3'); marker.setAttribute('markerHeight', '3'); marker.setAttribute('orient', 'auto-start-reverse');
  const arrow = document.createElementNS(svgNS, 'path'); arrow.setAttribute('d', 'M 0 0 L 10 5 L 0 10 z'); arrow.setAttribute('fill', '#75a9c6'); marker.append(arrow); defs.append(marker); svg.prepend(defs);
  network.banks.forEach((bank, index) => {
    const failed = results[index] && results[index].defaulted;
    const circle = document.createElementNS(svgNS, 'circle');
    circle.setAttribute('cx', nodes[index].x); circle.setAttribute('cy', nodes[index].y); circle.setAttribute('r', '15');
    circle.setAttribute('fill', failed ? '#4a252f' : '#153e3e');
    circle.setAttribute('stroke', failed ? '#ff777f' : '#55d4a0'); circle.setAttribute('stroke-width', '1.5'); svg.append(circle);
    const label = document.createElementNS(svgNS, 'text');
    label.setAttribute('x', nodes[index].x); label.setAttribute('y', nodes[index].y + 3.5);
    label.setAttribute('text-anchor', 'middle'); label.setAttribute('fill', '#e6f4ff'); label.setAttribute('font-size', '9');
    label.setAttribute('font-family', 'Consolas, monospace'); label.textContent = bank.id.replace('bank-', '').toUpperCase(); svg.append(label);
    const name = document.createElementNS(svgNS, 'text');
    name.setAttribute('x', nodes[index].x); name.setAttribute('y', nodes[index].y + 29);
    name.setAttribute('text-anchor', 'middle'); name.setAttribute('fill', '#9cb0c8'); name.setAttribute('font-size', '9');
    name.textContent = bank.name.replace(' Bank', ''); svg.append(name);
  });
  canvas.append(svg);
}

async function runSimulation() {
  if (!basePayload) return;
  const button = $('run-button');
  button.disabled = true;
  button.querySelector('span:first-child').textContent = 'Calculating…';
  setMessage('Calculating deterministic stress outcomes and Monte Carlo distribution…');
  const payload = structuredClone(basePayload);
  payload.scenario = readScenario();
  payload.monte_carlo.runs = Number($('runs').value);
  try {
    const response = await apiFetch('/api/simulate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.message || 'Simulation request failed.');
    latestAssumptions = {
      network: structuredClone(payload.network),
      scenario: structuredClone(payload.scenario),
      monte_carlo: structuredClone(payload.monte_carlo)
    };
    renderReport(result);
    refreshHistoryQuietly();
    setMessage('Completed ' + result.monte_carlo.runs.toLocaleString() + ' seeded simulations. Results are reproducible with seed ' + result.monte_carlo.seed + '.', 'success');
  } catch (error) {
    setMessage(error.message || 'Unable to run the simulation. Check the server and input values.', 'error');
  } finally {
    button.disabled = false;
    button.querySelector('span:first-child').textContent = 'Run simulation';
  }
}


function renderNetworkDiagnostics(analysis) {
  if (!analysis) return;
  const network = analysis.network;
  $('network-density').textContent = percent(network.density);
  $('network-total-exposure').textContent = formatMoney(network.total_interbank_exposure);
  $('network-hhi').textContent = Number(network.borrower_concentration_hhi).toFixed(3);
  $('network-edges').textContent = network.directed_edges;
  const body = $('network-ranked-rows');
  body.replaceChildren();
  analysis.institutions.slice(0, 8).forEach((institution) => {
    const row = document.createElement('tr');
    const values = [
      institution.name,
      formatMoney(institution.incoming_exposure),
      Number(institution.pagerank).toFixed(4),
      Number(institution.betweenness_centrality).toFixed(4),
      String(institution.in_degree)
    ];
    values.forEach((value) => {
      const cell = document.createElement('td');
      cell.textContent = value;
      row.append(cell);
    });
    body.append(row);
  });
}

function renderComparison(report) {
  latestComparison = report;
  const panel = $('scenario-comparison');
  panel.hidden = false;
  $('comparison-meta').textContent =
    report.monte_carlo.runs.toLocaleString() + ' matched Monte Carlo runs · seed ' +
    report.monte_carlo.seed + ' · reference: ' + report.reference_scenario;
  const body = $('comparison-rows');
  body.replaceChildren();
  report.comparison.forEach((item, index) => {
    const row = document.createElement('tr');
    const delta = item.delta_loss_to_reference;
    const values = [
      item.scenario,
      item.defaulted_institutions,
      percent(item.system_loss_to_assets),
      percent(item.var_95_system_loss_ratio),
      percent(item.cvar_95_system_loss_ratio),
      (delta > 0 ? '+' : '') + (delta * 100).toFixed(2) + ' pp'
    ];
    values.forEach((value, cellIndex) => {
      const cell = document.createElement('td');
      cell.textContent = value;
      if (index === 0) cell.className = 'comparison-reference';
      if (cellIndex === 5 && delta > 0) cell.className = 'comparison-negative';
      if (cellIndex === 5 && delta < 0) cell.className = 'comparison-positive';
      row.append(cell);
    });
    body.append(row);
  });
}

async function runComparison() {
  if (!basePayload) return;
  const button = $('compare-button');
  button.disabled = true;
  button.textContent = 'Comparing scenarios…';
  setMessage('Running matched-seed scenario comparison. This is separate from the active single-scenario result.');
  const current = readScenario();
  current.name = 'Current assumptions';
  const policy = {
    ...presets.adverse,
    name: 'Adverse + policy package',
    liquidity_facility_coverage: 0.60,
    netting_effectiveness: 0.50
  };
  const scenarios = [
    { ...presets.baseline, liquidity_facility_coverage: 0, netting_effectiveness: 0 },
    { ...presets.adverse, liquidity_facility_coverage: 0, netting_effectiveness: 0 },
    { ...presets.severe, liquidity_facility_coverage: 0, netting_effectiveness: 0 },
    current,
    policy
  ];
  const unique = new Map(scenarios.map((scenario) => [scenario.name, scenario]));
  const payload = {
    network: structuredClone(basePayload.network),
    scenarios: Array.from(unique.values()),
    monte_carlo: {
      runs: Math.min(Number($('runs').value), 750),
      seed: Number(basePayload.monte_carlo.seed),
      macro_volatility: Number(basePayload.monte_carlo.macro_volatility),
      idiosyncratic_volatility: Number(basePayload.monte_carlo.idiosyncratic_volatility)
    }
  };
  try {
    const response = await apiFetch('/api/compare', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.message || 'Scenario comparison failed.');
    renderComparison(result);
    refreshHistoryQuietly();
    setMessage('Compared ' + result.comparison.length + ' scenarios with ' +
      result.monte_carlo.runs.toLocaleString() + ' matched Monte Carlo runs per scenario.', 'success');
    panelScrollToComparison();
  } catch (error) {
    setMessage(error.message || 'Unable to compare scenarios.', 'error');
  } finally {
    button.disabled = false;
    button.textContent = '⇄ Compare scenarios and policy package';
  }
}

function panelScrollToComparison() {
  $('scenario-comparison').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}


function renderReverseStress(response, assumptions) {
  latestReverseStress = { assumptions, response };
  const result = response.reverse_stress;
  const targetLabel = result.target.defaulted_institutions !== undefined
    ? result.target.defaulted_institutions + ' institution default(s)'
    : percent(result.target.system_loss_to_assets) + ' system loss / assets';
  const container = $('reverse-result');
  container.replaceChildren();
  const title = document.createElement('strong');
  const detail = document.createElement('p');
  if (result.attainable) {
    title.textContent = 'Minimum asset shock: ' + percent(result.threshold_asset_loss_rate);
    detail.textContent = 'Target: ' + targetLabel + '. Search iterations: ' + result.iterations +
      '. Immediately below the threshold: ' + result.below_threshold.defaulted_institutions +
      ' default(s), ' + percent(result.below_threshold.system_loss_to_assets) +
      ' loss / assets. At threshold: ' + result.at_threshold.defaulted_institutions +
      ' default(s), ' + percent(result.at_threshold.system_loss_to_assets) + ' loss / assets.';
  } else {
    title.textContent = 'Target not attainable within the search range';
    detail.textContent = 'Target: ' + targetLabel + '. At the maximum tested asset shock of ' +
      percent(result.maximum_asset_loss_rate_tested) + ', the model reaches ' +
      result.at_threshold.defaulted_institutions + ' default(s) and ' +
      percent(result.at_threshold.system_loss_to_assets) + ' system loss / assets.';
  }
  container.append(title, detail);
  container.classList.toggle('reverse-unattainable', !result.attainable);
}

async function runReverseStress() {
  if (!basePayload) return;
  const button = $('reverse-button');
  button.disabled = true;
  button.querySelector('span:first-child').textContent = 'Searching…';
  const targetType = $('reverse-target-type').value;
  const inputValue = Number($('reverse-target-value').value);
  const maximum = Number($('reverse-max-shock').value) / 100;
  if (!Number.isFinite(inputValue) || !Number.isFinite(maximum)) {
    setMessage('Enter valid numeric reverse-stress inputs.', 'error');
    button.disabled = false;
    button.querySelector('span:first-child').textContent = 'Find minimum shock';
    return;
  }
  const target = targetType === 'defaulted_institutions'
    ? { defaulted_institutions: Math.floor(inputValue) }
    : { system_loss_to_assets: inputValue / 100 };
  const payload = {
    network: structuredClone(basePayload.network),
    scenario: readScenario(),
    target,
    search: { max_asset_loss_rate: maximum, tolerance: 0.0001, max_iterations: 40 }
  };
  setMessage('Searching for the minimum asset shock that reaches the selected target…');
  try {
    const response = await apiFetch('/api/reverse-stress', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.message || 'Reverse stress search failed.');
    renderReverseStress(result, payload);
    refreshHistoryQuietly();
    setMessage(
      result.reverse_stress.attainable
        ? 'Reverse stress threshold found.'
        : 'The selected target is not attainable within the configured maximum shock.',
      result.reverse_stress.attainable ? 'success' : 'error'
    );
  } catch (error) {
    setMessage(error.message || 'Unable to run reverse stress testing.', 'error');
  } finally {
    button.disabled = false;
    button.querySelector('span:first-child').textContent = 'Find minimum shock';
  }
}


function renderSensitivity(surface) {
  latestSensitivity = surface;
  const svg = $('sensitivity-chart');
  svg.replaceChildren();
  const rows = surface.rows;
  const rowCount = rows.length;
  const columnCount = rows[0].length;
  const left = 82, top = 18, right = 18, bottom = 48;
  const plotWidth = 760 - left - right;
  const plotHeight = 370 - top - bottom;
  const cellWidth = plotWidth / columnCount;
  const cellHeight = plotHeight / rowCount;
  const metric = $('sensitivity-metric').value;
  const values = rows.flat().map((cell) => Number(cell[metric]));
  const maximum = Math.max(1e-12, ...values);
  rows.forEach((row, rowIndex) => {
    row.forEach((cell, columnIndex) => {
      const value = Number(cell[metric]);
      const level = Math.max(0, Math.min(5, Math.ceil((value / maximum) * 5)));
      const x = left + columnIndex * cellWidth;
      const y = top + (rowCount - 1 - rowIndex) * cellHeight;
      const rect = document.createElementNS(svgNS, 'rect');
      rect.setAttribute('x', String(x + 1));
      rect.setAttribute('y', String(y + 1));
      rect.setAttribute('width', String(Math.max(1, cellWidth - 2)));
      rect.setAttribute('height', String(Math.max(1, cellHeight - 2)));
      rect.setAttribute('rx', '3');
      rect.setAttribute('class', 'heat-cell heat-level-' + level);
      const title = document.createElementNS(svgNS, 'title');
      title.textContent = 'Asset shock ' + percent(cell.asset_loss_rate) +
        ' · Funding outflow ' + percent(cell.funding_outflow_rate) +
        ' · System loss ' + percent(cell.system_loss_to_assets) +
        ' · Defaults ' + cell.defaulted_institutions +
        ' · Contagion rounds ' + cell.contagion_rounds;
      rect.append(title);
      svg.append(rect);
    });
  });
  const labelEvery = Math.max(1, Math.floor(columnCount / 5));
  surface.axes.funding_outflow_rates.forEach((value, index) => {
    if (index % labelEvery !== 0 && index !== columnCount - 1) return;
    const label = document.createElementNS(svgNS, 'text');
    label.setAttribute('x', String(left + (index + 0.5) * cellWidth));
    label.setAttribute('y', String(370 - 18));
    label.setAttribute('text-anchor', 'middle');
    label.setAttribute('class', 'heat-axis-label');
    label.textContent = (value * 100).toFixed(0) + '%';
    svg.append(label);
  });
  surface.axes.asset_loss_rates.forEach((value, index) => {
    if (index % labelEvery !== 0 && index !== rowCount - 1) return;
    const label = document.createElementNS(svgNS, 'text');
    label.setAttribute('x', String(left - 12));
    label.setAttribute('y', String(top + (rowCount - 1 - index + 0.5) * cellHeight + 3));
    label.setAttribute('text-anchor', 'end');
    label.setAttribute('class', 'heat-axis-label');
    label.textContent = (value * 100).toFixed(0) + '%';
    svg.append(label);
  });
  const xTitle = document.createElementNS(svgNS, 'text');
  xTitle.setAttribute('x', String(left + plotWidth / 2));
  xTitle.setAttribute('y', '368');
  xTitle.setAttribute('text-anchor', 'middle');
  xTitle.setAttribute('class', 'heat-axis-title');
  xTitle.textContent = 'FUNDING OUTFLOW →';
  svg.append(xTitle);
  const yTitle = document.createElementNS(svgNS, 'text');
  yTitle.setAttribute('x', '15');
  yTitle.setAttribute('y', String(top + plotHeight / 2));
  yTitle.setAttribute('text-anchor', 'middle');
  yTitle.setAttribute('transform', 'rotate(-90 15 ' + (top + plotHeight / 2) + ')');
  yTitle.setAttribute('class', 'heat-axis-title');
  yTitle.textContent = 'ASSET PRICE SHOCK →';
  svg.append(yTitle);

  const worst = surface.summary.worst_case;
  $('sensitivity-summary').textContent =
    surface.summary.evaluated_cells + ' deterministic scenarios evaluated. ' +
    'Worst cell: asset shock ' + percent(worst.asset_loss_rate) +
    ', funding outflow ' + percent(worst.funding_outflow_rate) +
    ', system loss ' + percent(worst.system_loss_to_assets) +
    ', defaults ' + worst.defaulted_institutions + '.';
}

async function runSensitivity() {
  if (!basePayload) return;
  const button = $('sensitivity-button');
  button.disabled = true;
  button.querySelector('span:first-child').textContent = 'Calculating…';
  const assetMax = Number($('sensitivity-asset-max').value) / 100;
  const fundingMax = Number($('sensitivity-funding-max').value) / 100;
  const size = Number($('sensitivity-grid-size').value);
  if (!Number.isFinite(assetMax) || !Number.isFinite(fundingMax) ||
      assetMax <= 0 || assetMax > 0.95 || fundingMax <= 0 || fundingMax > 0.95 ||
      !Number.isInteger(size) || size < 2 || size > 20 || size * size > 400) {
    setMessage('Enter shock maxima between 1% and 95% and a valid grid size.', 'error');
    button.disabled = false;
    button.querySelector('span:first-child').textContent = 'Calculate sensitivity surface';
    return;
  }
  const axis = (maximum) => Array.from({ length: size }, (_, index) => maximum * index / (size - 1));
  const payload = {
    network: structuredClone(basePayload.network),
    scenario: readScenario(),
    axes: {
      asset_loss_rates: axis(assetMax),
      funding_outflow_rates: axis(fundingMax)
    }
  };
  setMessage('Evaluating ' + (size * size) + ' deterministic shock combinations…');
  try {
    const response = await apiFetch('/api/sensitivity', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.message || 'Sensitivity analysis failed.');
    renderSensitivity(result);
    refreshHistoryQuietly();
    setMessage('Completed ' + result.summary.evaluated_cells + ' sensitivity evaluations.', 'success');
  } catch (error) {
    setMessage(error.message || 'Unable to calculate the sensitivity surface.', 'error');
  } finally {
    button.disabled = false;
    button.querySelector('span:first-child').textContent = 'Calculate sensitivity surface';
  }
}

function downloadReport() {
  if (!latestReport) return;
  const blob = new Blob([JSON.stringify({
    generated_at: new Date().toISOString(),
    assumptions: latestAssumptions,
    report: latestReport,
    scenario_comparison: latestComparison,
    reverse_stress: latestReverseStress,
    sensitivity_surface: latestSensitivity
  }, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = 'stable-risk-report.json';
  document.body.append(anchor); anchor.click(); anchor.remove(); URL.revokeObjectURL(url);
}

async function loadHistory(offset = 0) {
  historyOffset = Math.max(0, offset);
  const type = $('history-type').value;
  const query = $('history-search').value.trim();
  const parameters = new URLSearchParams({
    limit: String(historyPageSize),
    offset: String(historyOffset)
  });
  if (type) parameters.set('type', type);
  if (query) parameters.set('q', query);
  const response = await apiFetch('/api/runs?' + parameters.toString());
  const data = await response.json();
  if (!response.ok) throw new Error(data.message || 'Run history could not be loaded.');
  const body = $('history-rows');
  body.replaceChildren();
  if (!data.items.length) {
    const row = document.createElement('tr');
    const cell = document.createElement('td');
    cell.colSpan = 6;
    cell.textContent = 'No saved runs match this filter.';
    row.append(cell);
    body.append(row);
  } else {
    data.items.forEach((item) => {
      const row = document.createElement('tr');
      const values = [
        new Date(item.created_at).toLocaleString(),
        item.run_type,
        item.scenario_name,
        item.system_loss_to_assets == null ? '—' : percent(item.system_loss_to_assets),
        item.defaulted_institutions == null ? '—' : String(item.defaulted_institutions)
      ];
      values.forEach((value) => {
        const cell = document.createElement('td');
        cell.textContent = value;
        row.append(cell);
      });
      const actionCell = document.createElement('td');
      const open = document.createElement('button');
      open.type = 'button';
      open.className = 'button button-quiet history-open';
      open.dataset.runId = item.id;
      open.textContent = 'Open';
      actionCell.append(open);
      row.append(actionCell);
      body.append(row);
    });
  }
  const total = data.pagination.total;
  const first = total ? historyOffset + 1 : 0;
  const last = Math.min(historyOffset + data.items.length, total);
  $('history-page').textContent = first + '–' + last + ' of ' + total;
  $('history-previous').disabled = historyOffset === 0;
  $('history-next').disabled = historyOffset + historyPageSize >= total;
}

async function openHistoryRun(runId) {
  const response = await apiFetch('/api/runs/' + encodeURIComponent(runId));
  const record = await response.json();
  if (!response.ok) throw new Error(record.message || 'Saved run could not be opened.');
  $('history-detail').hidden = false;
  $('history-detail').textContent = JSON.stringify(record, null, 2);
  if (record.run_type === 'simulate') {
    const inputs = record.inputs;
    basePayload.network = structuredClone(inputs.network);
    basePayload.scenario = structuredClone(inputs.scenario);
    basePayload.monte_carlo = structuredClone(inputs.monte_carlo);
    $('asset-loss').value = inputs.scenario.asset_loss_rate * 100;
    $('funding-outflow').value = inputs.scenario.funding_outflow_rate * 100;
    $('recovery-rate').value = inputs.scenario.recovery_rate * 100;
    $('haircut').value = inputs.scenario.fire_sale_haircut * 100;
    $('facility-coverage').value = (inputs.scenario.liquidity_facility_coverage || 0) * 100;
    $('netting-effectiveness').value = (inputs.scenario.netting_effectiveness || 0) * 100;
    $('runs').value = inputs.monte_carlo.runs;
    $('preset').value = 'custom';
    syncOutputs();
    latestAssumptions = structuredClone(inputs);
    renderReport(record.result);
    setMessage('Loaded saved simulation ' + record.id + ' from run history.', 'success');
  } else {
    setMessage('Opened saved ' + record.run_type + ' run ' + record.id + '. Full inputs and results are shown below the run list.', 'success');
  }
}

function refreshHistoryQuietly() {
  loadHistory(0).catch(() => {
    $('history-rows').textContent = 'Run history is temporarily unavailable.';
  });
}

async function init() {
  syncOutputs();
  $('access-button').addEventListener('click', () => {
    if (authenticationRequired) {
      requestApiToken().catch((error) => setMessage(error.message, 'error'));
    } else {
      setMessage('No API token is configured. The server is in local-development access mode.');
    }
  });
  $('history-refresh').addEventListener('click', () => {
    loadHistory(0).catch((error) => setMessage(error.message, 'error'));
  });
  $('history-search-button').addEventListener('click', () => {
    loadHistory(0).catch((error) => setMessage(error.message, 'error'));
  });
  $('history-search').addEventListener('keydown', (event) => {
    if (event.key === 'Enter') loadHistory(0).catch((error) => setMessage(error.message, 'error'));
  });
  $('history-type').addEventListener('change', () => {
    loadHistory(0).catch((error) => setMessage(error.message, 'error'));
  });
  $('history-previous').addEventListener('click', () => {
    loadHistory(Math.max(0, historyOffset - historyPageSize)).catch((error) => setMessage(error.message, 'error'));
  });
  $('history-next').addEventListener('click', () => {
    loadHistory(historyOffset + historyPageSize).catch((error) => setMessage(error.message, 'error'));
  });
  $('history-rows').addEventListener('click', (event) => {
    const button = event.target.closest('button[data-run-id]');
    if (button) openHistoryRun(button.dataset.runId).catch((error) => setMessage(error.message, 'error'));
  });
  document.querySelectorAll('input[type=range]').forEach((input) => input.addEventListener('input', () => {
    syncOutputs();
    if (['asset-loss', 'funding-outflow', 'recovery-rate', 'haircut', 'facility-coverage', 'netting-effectiveness'].includes(input.id)) $('preset').value = 'custom';
    if (latestReport) $('last-run').textContent = 'Assumptions changed · results reflect previous run';
  }));
  $('preset').addEventListener('change', (event) => { if (event.target.value !== 'custom') loadPreset(event.target.value); });
  $('run-button').addEventListener('click', runSimulation);
  $('compare-button').addEventListener('click', runComparison);
  $('reverse-button').addEventListener('click', runReverseStress);
  $('sensitivity-button').addEventListener('click', runSensitivity);
  $('sensitivity-metric').addEventListener('change', () => {
    if (latestSensitivity) renderSensitivity(latestSensitivity);
  });
  $('reverse-target-type').addEventListener('change', () => {
    const lossTarget = $('reverse-target-type').value === 'system_loss_to_assets';
    $('reverse-target-value').min = lossTarget ? '0.01' : '1';
    $('reverse-target-value').max = lossTarget ? '1000' : String(basePayload?.network?.banks?.length || 50);
    $('reverse-target-value').step = lossTarget ? '0.5' : '1';
    $('reverse-target-value').value = lossTarget ? '10' : '1';
    $('reverse-target-help').textContent = lossTarget
      ? 'Target percentage of total system assets.'
      : 'Number of institutions that default.';
  });
  $('reset-button').addEventListener('click', () => {
    $('preset').value = 'adverse';
    $('runs').value = '500';
    $('facility-coverage').value = '0';
    $('netting-effectiveness').value = '0';
    loadPreset('adverse');
    syncOutputs();
    runSimulation();
  });
  $('download-report').addEventListener('click', downloadReport);
  try {
    const authResponse = await fetch('/api/auth/status');
    if (!authResponse.ok) throw new Error('API access configuration could not be loaded.');
    authenticationRequired = Boolean((await authResponse.json()).authentication_required);
    updateAccessButton();
    if (authenticationRequired && !sessionStorage.getItem('stable_api_token')) {
      await requestApiToken();
    }
    const response = await fetch('/api/demo');
    if (!response.ok) throw new Error('Dashboard demo data could not be loaded.');
    basePayload = await response.json();
    $('metric-institutions').textContent = basePayload.network.banks.length;
    await runSimulation();
    await loadHistory(0);
  } catch (error) {
    setMessage(error.message || 'Unable to connect to the local simulation service.', 'error');
  }
}

document.addEventListener('DOMContentLoaded', init);
