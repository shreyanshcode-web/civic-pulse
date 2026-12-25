const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const CRORE = 10_000_000;
const REQUEST_TIMEOUT_MS = 8_000;
const numberFormatter = new Intl.NumberFormat("en-IN");

const FALLBACK_HOTSPOTS = [
  { id: "fallback-bahraich", region_name: "Bahraich, Uttar Pradesh", infrastructure_type: "water", priority_level: "critical", request_count: 3821, affected_population: 127400, priority_score: 94, latitude: 27.57, longitude: 81.59 },
  { id: "fallback-kalahandi", region_name: "Kalahandi, Odisha", infrastructure_type: "healthcare", priority_level: "critical", request_count: 2786, affected_population: 96800, priority_score: 91, latitude: 19.91, longitude: 83.16 },
  { id: "fallback-barmer", region_name: "Barmer, Rajasthan", infrastructure_type: "road", priority_level: "high", request_count: 2440, affected_population: 85200, priority_score: 88, latitude: 25.75, longitude: 71.39 },
  { id: "fallback-raichur", region_name: "Raichur, Karnataka", infrastructure_type: "water", priority_level: "high", request_count: 1905, affected_population: 71400, priority_score: 84, latitude: 16.21, longitude: 77.35 },
  { id: "fallback-nandurbar", region_name: "Nandurbar, Maharashtra", infrastructure_type: "education", priority_level: "emerging", request_count: 1654, affected_population: 59400, priority_score: 76, latitude: 21.37, longitude: 74.24 },
  { id: "fallback-ramanathapuram", region_name: "Ramanathapuram, Tamil Nadu", infrastructure_type: "road", priority_level: "emerging", request_count: 1210, affected_population: 48000, priority_score: 72, latitude: 9.36, longitude: 78.83 },
  { id: "fallback-gaya", region_name: "Gaya, Bihar", infrastructure_type: "healthcare", priority_level: "high", request_count: 6800, affected_population: 1540000, priority_score: 82, latitude: 24.79, longitude: 85 },
  { id: "fallback-dhubri", region_name: "Dhubri, Assam", infrastructure_type: "water", priority_level: "high", request_count: 6400, affected_population: 1420000, priority_score: 81, latitude: 26.02, longitude: 89.97 },
  { id: "fallback-malkangiri", region_name: "Malkangiri, Odisha", infrastructure_type: "road", priority_level: "emerging", request_count: 5800, affected_population: 1230000, priority_score: 79, latitude: 18.35, longitude: 81.9 },
  { id: "fallback-dantewada", region_name: "Dantewada, Chhattisgarh", infrastructure_type: "education", priority_level: "emerging", request_count: 5200, affected_population: 1140000, priority_score: 77, latitude: 18.9, longitude: 81.35 },
  { id: "fallback-gadchiroli", region_name: "Gadchiroli, Maharashtra", infrastructure_type: "healthcare", priority_level: "emerging", request_count: 5000, affected_population: 1320000, priority_score: 75, latitude: 20.18, longitude: 80 },
  { id: "fallback-gumla", region_name: "Gumla, Jharkhand", infrastructure_type: "water", priority_level: "emerging", request_count: 5376, affected_population: 1461800, priority_score: 74, latitude: 23.04, longitude: 84.54 }
];

const FALLBACK_RECOMMENDATIONS = [
  { id: "fallback-water-network", title: "Expand rural drinking-water network", region_name: "Bahraich, Uttar Pradesh", infrastructure_type: "water", priority_score: 94, estimated_beneficiaries: 74000, estimated_cost: 420000000, currency: "INR", confidence: 0.93, action_code: "water_network" },
  { id: "fallback-healthcare", title: "Strengthen primary healthcare access", region_name: "Kalahandi, Odisha", infrastructure_type: "healthcare", priority_score: 91, estimated_beneficiaries: 61800, estimated_cost: 360000000, currency: "INR", confidence: 0.91, action_code: "healthcare_access" },
  { id: "fallback-road-access", title: "Upgrade all-weather rural road access", region_name: "Barmer, Rajasthan", infrastructure_type: "road", priority_score: 88, estimated_beneficiaries: 55200, estimated_cost: 520000000, currency: "INR", confidence: 0.88, action_code: "road_access" },
  { id: "fallback-water-supply", title: "Restore reliable drinking-water supply", region_name: "Raichur, Karnataka", infrastructure_type: "water", priority_score: 84, estimated_beneficiaries: 46300, estimated_cost: 280000000, currency: "INR", confidence: 0.86, action_code: "water_supply" }
];

const FALLBACK_OVERVIEW = {
  total_requests: 48392,
  active_hotspots: 12,
  critical_hotspots: 2,
  population_affected: 8600000,
  average_priority_score: 84,
  infrastructure_mix: [
    { infrastructure_type: "water", signal_count: 17502, share: 0.362 },
    { infrastructure_type: "healthcare", signal_count: 14586, share: 0.301 },
    { infrastructure_type: "road", signal_count: 9450, share: 0.195 },
    { infrastructure_type: "education", signal_count: 6854, share: 0.142 }
  ],
  priority_projects: FALLBACK_RECOMMENDATIONS,
  data_mode: "preview"
};

const FALLBACK_RECOMMENDATION_DETAIL = {
  explanation: "High demand, a severe service gap and low investment overlap make this the highest-impact water intervention available.",
  score_components: {
    demand_intensity: 94,
    infrastructure_gap: 89,
    expected_impact: 91,
    equity_factor: 86
  },
  evidence: [
    { metric_name: "Citizen signals", value: 3821, unit: "signals", source_ref: "preview dataset" },
    { metric_name: "Affected population", value: 127400, unit: "people", source_ref: "preview dataset" }
  ]
};

const SECTOR_LABELS = {
  road: "Roads",
  water: "Water",
  healthcare: "Healthcare",
  education: "Education",
  sanitation: "Water & sanitation",
  energy: "Energy",
  other: "Other"
};

const SECTOR_CLASSES = {
  road: "roads",
  water: "water",
  healthcare: "health",
  education: "education",
  sanitation: "water",
  energy: "roads",
  other: "education"
};

const PRIORITY_CLASSES = {
  critical: "critical",
  high: "high",
  emerging: "emerging",
  adequately_served: "served"
};

const SCENARIOS = {
  water: {
    objective: "maximize_infrastructure_improvement",
    label: "Water + Education",
    detail: "Prioritize service restoration while preserving education investment.",
    allocation: { water: 0.46, education: 0.3, road: 0.16, healthcare: 0.08 },
    constraints: { water: 0.46, education: 0.3, road: 0.16, healthcare: 0.08 }
  },
  education: {
    objective: "maximize_beneficiaries",
    label: "Education + Water",
    detail: "Focus spending on the widest estimated beneficiary reach.",
    allocation: { water: 0.3, education: 0.46, road: 0.12, healthcare: 0.12 },
    constraints: { water: 0.3, education: 0.46, road: 0.12, healthcare: 0.12 }
  },
  roads: {
    objective: "maximize_equity",
    label: "Roads + Water",
    detail: "Improve access for communities with the largest delivery gaps.",
    allocation: { water: 0.3, education: 0.14, road: 0.44, healthcare: 0.12 },
    constraints: { water: 0.3, education: 0.14, road: 0.44, healthcare: 0.12 }
  }
};

const MAP_FALLBACK_POSITIONS = [
  { x: 48, y: 33 },
  { x: 33, y: 47 },
  { x: 58, y: 56 },
  { x: 42, y: 69 },
  { x: 62, y: 75 },
  { x: 52, y: 86 },
  { x: 53, y: 42 },
  { x: 68, y: 35 },
  { x: 57, y: 61 },
  { x: 55, y: 65 },
  { x: 55, y: 58 },
  { x: 55, y: 48 }
];

const RENDER_PRODUCTION_API_URL = "https://civic-pulse-shreyansh-api.onrender.com/api/v1";
const apiMeta = $('meta[name="civicpulse-api-base"]');

function normaliseBase(value) {
  return String(value || "").trim().replace(/\/+$/, "");
}

function getApiCandidates() {
  const queryBase = new URLSearchParams(window.location.search).get("apiBase");
  let storedBase = "";
  try {
    storedBase = window.localStorage.getItem("civicpulse_api_url") || "";
  } catch {
    storedBase = "";
  }
  const globalBase = window.CIVICPULSE_API_URL || window.PLE_API_URL || "";
  const metaBase = apiMeta && apiMeta.content ? apiMeta.content : "";
  const explicitBase = normaliseBase(queryBase || globalBase || storedBase);
  const configuredBase = normaliseBase(explicitBase || metaBase || "/api/v1");
  const candidates = [];

  if (/^https?:\/\//i.test(configuredBase)) {
    candidates.push(configuredBase);
    return [...new Set(candidates)];
  }

  const hostname = window.location.hostname || "";
  const isLocalHost =
    window.location.protocol === "file:" ||
    hostname === "localhost" ||
    hostname === "127.0.0.1";

  if (isLocalHost) {
    if (window.location.protocol === "file:" || (window.location.port && window.location.port !== "8000")) {
      const host = hostname || "127.0.0.1";
      const scheme = window.location.protocol === "https:" ? "https:" : "http:";
      candidates.push(normaliseBase(scheme + "//" + host + ":8000" + (configuredBase.startsWith("/") ? configuredBase : "/" + configuredBase)));
    }
    candidates.push(configuredBase);
  } else if (hostname.endsWith(".onrender.com")) {
    candidates.push(configuredBase);
  } else {
    candidates.push(RENDER_PRODUCTION_API_URL);
    candidates.push(configuredBase);
  }

  return [...new Set(candidates.filter(Boolean))];
}

const state = {
  apiCandidates: getApiCandidates(),
  apiBase: null,
  overview: FALLBACK_OVERVIEW,
  hotspots: FALLBACK_HOTSPOTS,
  recommendations: FALLBACK_RECOMMENDATIONS,
  selectedSector: "",
  selectedHotspot: FALLBACK_HOTSPOTS[0],
  activeRecommendation: FALLBACK_RECOMMENDATIONS[0],
  showAllPriorities: false,
  scenario: "water",
  budgetCrores: 500,
  simulation: null,
  liveEndpointCount: 0
};

class ApiError extends Error {
  constructor(message, options = {}) {
    super(message);
    this.name = "ApiError";
    this.status = options.status || 0;
    this.code = options.code || "API_ERROR";
    this.retriable = options.retriable !== false;
  }
}

function safeNumber(value, fallback = 0) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function isArray(value) {
  return Array.isArray(value);
}

function setText(selector, value) {
  const element = typeof selector === "string" ? $(selector) : selector;
  if (element) element.textContent = value;
}

function formatNumber(value) {
  return numberFormatter.format(Math.round(safeNumber(value)));
}

function formatCompact(value) {
  const amount = safeNumber(value);
  if (amount >= 1_000_000) return (amount / 1_000_000).toFixed(amount >= 10_000_000 ? 0 : 1).replace(/\.0$/, "") + "M";
  if (amount >= 1_000) return (amount / 1_000).toFixed(amount >= 100_000 ? 0 : 1).replace(/\.0$/, "") + "K";
  return formatNumber(amount);
}

function formatScore(value) {
  const score = safeNumber(value);
  return Number.isInteger(score) ? String(score) : score.toFixed(1);
}

function formatPercent(value) {
  const amount = safeNumber(value);
  return Math.round(amount <= 1 ? amount * 100 : amount) + "%";
}

function formatCrores(value) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "Not estimated";
  const crores = Number(value) / CRORE;
  const display = crores >= 100 ? Math.round(crores) : Number(crores.toFixed(1));
  return "₹" + numberFormatter.format(display) + " Cr";
}

function sectorLabel(sector) {
  return SECTOR_LABELS[String(sector || "").toLowerCase()] || "Other";
}

function sectorClass(sector) {
  return SECTOR_CLASSES[String(sector || "").toLowerCase()] || "education";
}

function priorityClass(level, score) {
  if (PRIORITY_CLASSES[level]) return PRIORITY_CLASSES[level];
  if (safeNumber(score) >= 90) return "critical";
  if (safeNumber(score) >= 80) return "high";
  if (safeNumber(score) >= 70) return "emerging";
  return "served";
}

function splitRegionName(regionName) {
  const fragments = String(regionName || "Unspecified region").split(",");
  const name = fragments.shift().trim() || "Unspecified region";
  const detail = fragments.join(",").trim();
  return { name, detail };
}

function setConnectionState(kind, message) {
  const element = $("#connectionStatus");
  if (!element) return;
  element.className = "connection-status " + kind;
  const label = $("span", element);
  if (label) label.textContent = message;
}

function updateSyncLabel(message) {
  setText("#lastSynced", message);
}

function apiPath(base, path) {
  return normaliseBase(base) + (path.startsWith("/") ? path : "/" + path);
}

async function fetchEnvelope(base, path, options = {}) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  let response;

  try {
    response = await fetch(apiPath(base, path), {
      method: options.method || "GET",
      headers: {
        Accept: "application/json",
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...(options.headers || {})
      },
      body: options.body,
      signal: controller.signal
    });
  } catch (error) {
    const message = error && error.name === "AbortError" ? "The API request timed out." : "The API is not reachable.";
    throw new ApiError(message, { code: error && error.name === "AbortError" ? "TIMEOUT" : "NETWORK_ERROR" });
  } finally {
    window.clearTimeout(timeout);
  }

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    throw new ApiError("The API returned an invalid response.", { status: response.status, code: "INVALID_RESPONSE", retriable: response.status >= 500 });
  }

  if (!response.ok) {
    const error = payload && payload.error;
    throw new ApiError((error && error.message) || "The API request failed.", {
      status: response.status,
      code: (error && error.code) || "HTTP_" + response.status,
      retriable: response.status === 404 || response.status >= 500
    });
  }

  if (!payload || typeof payload !== "object" || !Object.prototype.hasOwnProperty.call(payload, "data")) {
    throw new ApiError("The API response is missing its data envelope.", { status: response.status, code: "INVALID_ENVELOPE" });
  }

  return payload;
}

function orderedApiCandidates() {
  if (!state.apiBase) return state.apiCandidates;
  return [state.apiBase, ...state.apiCandidates.filter((candidate) => candidate !== state.apiBase)];
}

async function apiRequest(path, options = {}) {
  const method = String(options.method || "GET").toUpperCase();
  const candidates = orderedApiCandidates();
  let lastError = new ApiError("No API endpoint is configured.", { code: "NO_API_ENDPOINT" });

  for (let index = 0; index < candidates.length; index += 1) {
    const base = candidates[index];
    try {
      const envelope = await fetchEnvelope(base, path, options);
      state.apiBase = base;
      return envelope;
    } catch (error) {
      lastError = error;
      const mayTryAnotherBase = method === "GET" && error.retriable && index < candidates.length - 1;
      if (!mayTryAnotherBase) break;
    }
  }

  throw lastError;
}

function getVisibleHotspots() {
  const sector = state.selectedSector;
  return state.hotspots.filter((hotspot) => !sector || hotspot.infrastructure_type === sector);
}

function matchRecommendation(hotspot) {
  if (!hotspot) return state.recommendations[0] || null;
  const name = String(hotspot.region_name || "").toLowerCase();
  return state.recommendations.find((recommendation) => {
    const recommendationName = String(recommendation.region_name || "").toLowerCase();
    return recommendationName === name || recommendationName.includes(name) || name.includes(recommendationName);
  }) || state.recommendations.find((recommendation) => recommendation.infrastructure_type === hotspot.infrastructure_type) || state.recommendations[0] || null;
}

function mapPosition(hotspot, index) {
  const latitude = Number(hotspot.latitude);
  const longitude = Number(hotspot.longitude);
  if (Number.isFinite(latitude) && Number.isFinite(longitude)) {
    return {
      x: Math.max(29, Math.min(74, 28 + ((longitude - 68) / 30) * 45)),
      y: Math.max(15, Math.min(87, 12 + ((35 - latitude) / 27) * 74))
    };
  }
  return MAP_FALLBACK_POSITIONS[index % MAP_FALLBACK_POSITIONS.length];
}

function setMapTip(hotspot) {
  if (!hotspot) return;
  setText("#tipSector", sectorLabel(hotspot.infrastructure_type).toUpperCase() + " · PRIORITY " + formatScore(hotspot.priority_score));
  setText("#tipName", hotspot.region_name || "Unspecified region");
  setText("#tipText", formatNumber(hotspot.request_count) + " signals · " + formatNumber(hotspot.affected_population) + " people affected");
}

function renderOverview() {
  const overview = state.overview;
  setText("#totalSignals", formatNumber(overview.total_requests));
  setText("#criticalAreas", formatNumber(overview.critical_hotspots));
  setText("#peopleAffected", formatCompact(overview.population_affected));
  setText("#averagePriorityScore", formatScore(overview.average_priority_score));
  setText("#priorityCount", formatNumber(overview.active_hotspots));
  setText("#criticalAreasNote", formatNumber(overview.active_hotspots) + " active priority areas");
  setText("#peopleAffectedNote", "across " + formatNumber(overview.active_hotspots) + " priority areas");
  setText("#averagePriorityNote", "current national average");
  setText("#pilotRegion", "India · " + formatNumber(overview.active_hotspots) + " priority areas");
  setText("#signalTotal", formatNumber(overview.total_requests));

  const trend = $(".stat-card .trend");
  if (trend) {
    trend.className = "trend neutral";
    trend.textContent = overview.data_mode === "synthetic" ? "Synthetic" : "Live";
  }
}

function renderSignalMix() {
  const list = $("#signalMix");
  const mix = isArray(state.overview.infrastructure_mix) ? state.overview.infrastructure_mix.slice(0, 4) : [];
  if (!list) return;

  list.replaceChildren();
  mix.forEach((item) => {
    const row = document.createElement("div");
    const heading = document.createElement("div");
    const label = document.createElement("span");
    const dot = document.createElement("i");
    const amount = document.createElement("strong");
    const bar = document.createElement("span");
    const fill = document.createElement("i");
    const share = Math.max(0, Math.min(1, safeNumber(item.share)));

    dot.className = "bar-dot " + sectorClass(item.infrastructure_type);
    label.append(dot, document.createTextNode(sectorLabel(item.infrastructure_type)));
    amount.textContent = formatPercent(share);
    heading.append(label, amount);
    fill.style.width = Math.round(share * 100) + "%";
    bar.className = "bar";
    bar.append(fill);
    row.append(heading, bar);
    list.append(row);
  });
}

function renderHotspotLayer() {
  const layer = $("#hotspotLayer");
  if (!layer) return;
  const visibleHotspots = getVisibleHotspots();
  layer.replaceChildren();

  visibleHotspots.slice(0, 12).forEach((hotspot, index) => {
    const button = document.createElement("button");
    const indicator = document.createElement("i");
    const score = document.createElement("span");
    const position = mapPosition(hotspot, index);
    const selected = state.selectedHotspot && state.selectedHotspot.id === hotspot.id;

    button.type = "button";
    button.className = "hotspot " + priorityClass(hotspot.priority_level, hotspot.priority_score) + (selected ? " selected" : "");
    button.style.setProperty("--x", position.x + "%");
    button.style.setProperty("--y", position.y + "%");
    button.setAttribute("aria-label", (hotspot.region_name || "Hotspot") + ", priority " + formatScore(hotspot.priority_score));
    button.setAttribute("aria-pressed", String(selected));
    score.textContent = formatScore(hotspot.priority_score);
    button.append(indicator, score);
    button.addEventListener("click", () => selectHotspot(hotspot));
    layer.append(button);
  });
}

function renderPriorityList() {
  const list = $("#priorityList");
  const control = $("#viewAllPriorities");
  const visibleHotspots = getVisibleHotspots();
  const displayed = state.showAllPriorities ? visibleHotspots : visibleHotspots.slice(0, 4);
  if (!list) return;

  list.replaceChildren();
  displayed.forEach((hotspot, index) => {
    const row = document.createElement("button");
    const rank = document.createElement("span");
    const dot = document.createElement("span");
    const area = document.createElement("span");
    const name = document.createElement("strong");
    const detail = document.createElement("small");
    const score = document.createElement("span");
    const scoreSuffix = document.createElement("small");
    const region = splitRegionName(hotspot.region_name);
    const selected = state.selectedHotspot && state.selectedHotspot.id === hotspot.id;

    row.type = "button";
    row.className = "priority-row" + (selected ? " selected" : "");
    rank.className = "rank";
    rank.textContent = String(index + 1).padStart(2, "0");
    dot.className = "sector-dot " + sectorClass(hotspot.infrastructure_type);
    name.textContent = region.name;
    detail.textContent = (region.detail ? region.detail + " · " : "") + sectorLabel(hotspot.infrastructure_type);
    area.className = "area";
    area.append(name, detail);
    score.className = "score";
    score.append(document.createTextNode(formatScore(hotspot.priority_score)), scoreSuffix);
    scoreSuffix.textContent = "/100";
    row.append(rank, dot, area, score);
    row.addEventListener("click", () => selectHotspot(hotspot));
    list.append(row);
  });

  if (control) {
    const shouldOfferAll = visibleHotspots.length > 4;
    control.hidden = !shouldOfferAll;
    control.textContent = state.showAllPriorities ? "Show top priority areas " : "View all " + visibleHotspots.length + " priority areas ";
    const arrow = document.createElement("span");
    arrow.textContent = state.showAllPriorities ? "↑" : "→";
    control.append(arrow);
  }
}

function renderRecommendation(recommendation) {
  if (!recommendation) return;
  const rank = Math.max(1, state.recommendations.findIndex((item) => item.id === recommendation.id) + 1);
  const reason = recommendation.explanation || "Its priority score combines citizen demand, service gaps and expected impact to identify a high-value intervention.";

  setText("#recommendationTitle", recommendation.title || "Recommended intervention");
  setText("#recommendationRegion", recommendation.region_name || "India");
  setText("#recommendationPriority", "Priority #" + rank);
  setText("#recommendationBeneficiaries", formatNumber(recommendation.estimated_beneficiaries));
  setText("#recommendationCost", formatCrores(recommendation.estimated_cost));
  setText("#recommendationConfidence", formatPercent(recommendation.confidence));
  setText("#recommendationReason", reason);
}

function prettifyComponentName(name) {
  const labels = {
    demand_intensity: "Demand intensity",
    infrastructure_gap: "Infrastructure gap",
    expected_impact: "Expected impact",
    equity_factor: "Equity factor",
    feasibility: "Implementation feasibility",
    vulnerability: "Vulnerability factor",
    service_gap: "Infrastructure gap"
  };
  return labels[name] || String(name || "Priority factor").replace(/_/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function normaliseScoreComponent(value) {
  const amount = safeNumber(value);
  return Math.max(0, Math.min(100, amount <= 1 ? amount * 100 : amount));
}

function renderExplanation(recommendation, detail = null) {
  const source = detail || recommendation || {};
  const components = source.score_components && typeof source.score_components === "object" ? source.score_components : FALLBACK_RECOMMENDATION_DETAIL.score_components;
  const evidence = isArray(source.evidence) ? source.evidence : FALLBACK_RECOMMENDATION_DETAIL.evidence;
  const breakdown = $("#scoreBreakdown");
  const title = (recommendation && recommendation.title) || "Recommended intervention";
  const explanation = source.explanation || FALLBACK_RECOMMENDATION_DETAIL.explanation;

  setText("#explanationTitle", "Why " + title + "?");
  setText("#explanationIntro", explanation);
  if (breakdown) {
    breakdown.replaceChildren();
    Object.entries(components).slice(0, 4).forEach(([name, value]) => {
      const row = document.createElement("div");
      const label = document.createElement("span");
      const track = document.createElement("b");
      const fill = document.createElement("i");
      const score = document.createElement("strong");
      const amount = normaliseScoreComponent(value);

      label.textContent = prettifyComponentName(name);
      fill.style.width = amount + "%";
      track.append(fill);
      score.textContent = formatScore(amount);
      row.append(label, track, score);
      breakdown.append(row);
    });
  }

  const evidenceSummary = evidence.slice(0, 2).map((item) => {
    const value = typeof item.value === "number" ? formatNumber(item.value) : String(item.value || "");
    return (item.metric_name || "Evidence") + ": " + value + (item.unit ? " " + item.unit : "");
  }).join(" · ");
  setText("#auditNote", evidenceSummary ? "Evidence: " + evidenceSummary + ". Source records remain available for audit." : "Evidence and methodology remain available for audit.");
}

function renderAllocation(budgetCrores, allocation) {
  const budget = Math.max(0, safeNumber(budgetCrores));
  const sectors = [
    { key: "water", valueSelector: ".water-value", fillSelector: ".water-fill" },
    { key: "education", valueSelector: ".education-value", fillSelector: ".education-fill" },
    { key: "road", valueSelector: ".roads-value", fillSelector: ".roads-fill" },
    { key: "healthcare", valueSelector: ".health-value", fillSelector: ".health-fill" }
  ];

  setText("#allocationBudget", "₹" + formatNumber(budget) + " Cr");
  sectors.forEach((sector) => {
    const fraction = Math.max(0, Math.min(1, safeNumber(allocation[sector.key])));
    const amount = Math.round(budget * fraction);
    setText(sector.valueSelector, "₹" + formatNumber(amount) + " Cr");
    const fill = $(sector.fillSelector);
    if (fill) fill.style.width = Math.round(fraction * 100) + "%";
  });
}

function renderScenarioPreview() {
  const scenario = SCENARIOS[state.scenario];
  renderAllocation(state.budgetCrores, scenario.allocation);
  setText("#resultMix", scenario.label);
  setText("#resultText", scenario.detail);
  setText("#allocationImpactScore", "— /100");
  setText("#allocationImpactTrend", "Apply the scenario to calculate impact");
}

function renderSimulation(simulation) {
  const projects = isArray(simulation.recommended_projects) ? simulation.recommended_projects : [];
  const allocation = { water: 0, education: 0, road: 0, healthcare: 0 };
  const budget = safeNumber(simulation.budget);
  projects.forEach((project) => {
    const sector = String(project.infrastructure_type || "").toLowerCase();
    if (Object.prototype.hasOwnProperty.call(allocation, sector)) {
      allocation[sector] += safeNumber(project.simulated_cost || project.estimated_cost) / Math.max(budget, 1);
    }
  });

  renderAllocation(budget / CRORE, allocation);
  const topSectors = [...new Set(projects.slice(0, 2).map((project) => sectorLabel(project.infrastructure_type)))];
  setText("#resultMix", topSectors.length ? topSectors.join(" + ") : "No projects within this budget");
  setText("#resultText", projects.length
    ? "Funds " + formatCrores(simulation.total_cost) + " across " + projects.length + " project" + (projects.length === 1 ? "" : "s") + ", reaching " + formatCompact(simulation.estimated_beneficiaries) + " people."
    : "No current recommendations fit within this budget and sector mix.");
  setText("#allocationImpactScore", formatScore(simulation.impact_score) + " /100");
  setText("#allocationImpactTrend", "Live simulation · " + formatCompact(simulation.estimated_beneficiaries) + " estimated beneficiaries");
}

function selectHotspot(hotspot) {
  state.selectedHotspot = hotspot;
  const recommendation = matchRecommendation(hotspot);
  if (recommendation) {
    state.activeRecommendation = recommendation;
    renderRecommendation(recommendation);
  }
  setMapTip(hotspot);
  renderHotspotLayer();
  renderPriorityList();
}

function renderDashboard() {
  if (!state.selectedHotspot || !state.hotspots.some((hotspot) => hotspot.id === state.selectedHotspot.id)) {
    state.selectedHotspot = getVisibleHotspots()[0] || state.hotspots[0] || null;
  }
  state.activeRecommendation = matchRecommendation(state.selectedHotspot) || state.recommendations[0] || null;
  renderOverview();
  renderSignalMix();
  setMapTip(state.selectedHotspot);
  renderHotspotLayer();
  renderPriorityList();
  renderRecommendation(state.activeRecommendation);
}

function setSectorFilterLabel() {
  const control = $("#sectorFilter");
  if (!control) return;
  const label = state.selectedSector ? sectorLabel(state.selectedSector) : "All sectors";
  control.replaceChildren(document.createTextNode(label + " "));
  const icon = document.createElement("span");
  icon.textContent = "⌄";
  control.append(icon);
}

function updateDataFromEndpoint(result, type) {
  if (!result || !Object.prototype.hasOwnProperty.call(result, "data")) return false;
  const data = result.data;
  if (type === "overview" && data && typeof data === "object") {
    state.overview = { ...FALLBACK_OVERVIEW, ...data };
    if (isArray(data.priority_projects) && data.priority_projects.length) state.recommendations = data.priority_projects;
  }
  if (type === "hotspots" && isArray(data) && data.length) state.hotspots = data;
  if (type === "recommendations" && isArray(data) && data.length) state.recommendations = data;
  return true;
}

function describeEndpointError(error) {
  if (!error) return "API connection unavailable";
  if (error.status === 401 || error.status === 403) return "API access requires an analyst account";
  if (error.status === 422) return "The API rejected the request data";
  return error.message || "API connection unavailable";
}

async function loadDashboard() {
  setConnectionState("checking", "Checking live data…");
  updateSyncLabel("Checking API connection");

  const results = await Promise.allSettled([
    apiRequest("/analytics/overview"),
    apiRequest("/hotspots?limit=12"),
    apiRequest("/recommendations?limit=6")
  ]);

  const labels = ["overview", "hotspots", "recommendations"];
  state.liveEndpointCount = 0;
  results.forEach((result, index) => {
    if (result.status === "fulfilled" && updateDataFromEndpoint(result.value, labels[index])) {
      state.liveEndpointCount += 1;
    }
  });

  renderDashboard();

  if (state.liveEndpointCount === results.length) {
    const mode = state.overview.data_mode || (results[0].value.meta && results[0].value.meta.data_mode) || "live";
    setConnectionState("connected", "Live " + mode + " data");
    updateSyncLabel("Live data · synced just now");
  } else if (state.liveEndpointCount > 0) {
    setConnectionState("fallback", "Live data with preview fallback");
    updateSyncLabel("Partially synced · preview fills unavailable data");
  } else {
    const failure = results.find((result) => result.status === "rejected");
    setConnectionState("fallback", "Preview data · API unavailable");
    updateSyncLabel(describeEndpointError(failure && failure.reason));
  }
}

function openDialog(dialog) {
  if (dialog && !dialog.open && typeof dialog.showModal === "function") dialog.showModal();
}

async function openExplanation() {
  const dialog = $("#explanationDialog");
  const recommendation = state.activeRecommendation;
  if (!recommendation) return;

  renderExplanation(recommendation);
  openDialog(dialog);
  if (String(recommendation.id).startsWith("fallback-")) return;

  if (dialog) dialog.setAttribute("aria-busy", "true");
  try {
    const envelope = await apiRequest("/recommendations/" + encodeURIComponent(recommendation.id));
    renderExplanation(recommendation, envelope.data);
  } catch {
    renderExplanation(recommendation);
  } finally {
    if (dialog) dialog.removeAttribute("aria-busy");
  }
}

function setFormStatus(message, kind = "") {
  const status = $("#signalFormStatus");
  if (!status) return;
  status.textContent = message;
  status.dataset.state = kind;
}

async function submitSignal(event) {
  event.preventDefault();
  const form = event.currentTarget;
  if (!form.checkValidity()) {
    form.reportValidity();
    return;
  }

  const submitButton = $("#submitSignal");
  const rawText = $("#signalText").value.trim();
  const locationHint = $("#signalLocation").value.trim();
  const language = $("#signalLanguage").value;
  const payload = {
    source: "web",
    raw_text: rawText,
    ...(language ? { language } : {}),
    ...(locationHint ? { location_hint: locationHint } : {}),
    metadata: { submission_channel: "civicpulse_dashboard" }
  };

  if (submitButton) {
    submitButton.disabled = true;
    submitButton.textContent = "Submitting…";
  }
  setFormStatus("Sending your signal securely…", "pending");

  try {
    const envelope = await apiRequest("/requests", {
      method: "POST",
      body: JSON.stringify(payload)
    });
    const accepted = envelope.data || {};
    setFormStatus("Signal received and queued for processing" + (accepted.status ? " (" + accepted.status + ")." : "."), "success");
    form.reset();
    setConnectionState("connected", "Connected · signal received");
  } catch (error) {
    setFormStatus("Unable to submit right now. Your signal has not been sent. " + describeEndpointError(error), "error");
    setConnectionState("fallback", "API unavailable · preview data remains visible");
  } finally {
    if (submitButton) {
      submitButton.disabled = false;
      submitButton.innerHTML = "Submit signal <span>→</span>";
    }
  }
}

function setSimulationStatus(message, kind = "") {
  const status = $("#simulationStatus");
  if (!status) return;
  status.textContent = message;
  status.dataset.state = kind;
}

async function runSimulation() {
  const button = $("#applyScenario");
  const scenario = SCENARIOS[state.scenario];
  const payload = {
    budget: state.budgetCrores * CRORE,
    currency: "INR",
    objective: scenario.objective,
    sector_constraints: scenario.constraints
  };

  if (button) {
    button.disabled = true;
    button.textContent = "Running simulation…";
  }
  setSimulationStatus("Evaluating live demand and project options…", "pending");

  try {
    const envelope = await apiRequest("/simulations", {
      method: "POST",
      body: JSON.stringify(payload)
    });
    state.simulation = envelope.data;
    renderSimulation(state.simulation);
    setSimulationStatus("Live simulation complete.", "success");
    setConnectionState("connected", "Live API · simulation complete");
  } catch (error) {
    state.simulation = null;
    renderScenarioPreview();
    setSimulationStatus("Simulation unavailable. The allocation shown is an illustrative preview. " + describeEndpointError(error), "error");
    setConnectionState("fallback", "API unavailable · preview data remains visible");
  } finally {
    if (button) {
      button.disabled = false;
      button.innerHTML = "Apply scenario <span>→</span>";
    }
  }
}

function initialiseInteractions() {
  const simulatorDialog = $("#simulatorDialog");
  const signalDialog = $("#signalDialog");
  const budgetRange = $("#budgetRange");

  $("#explainButton").addEventListener("click", openExplanation);
  $("#tipOpen").addEventListener("click", openExplanation);
  $("#openSimulator").addEventListener("click", () => openDialog(simulatorDialog));
  $("#openSignalForm").addEventListener("click", () => {
    setFormStatus("");
    openDialog(signalDialog);
  });
  $("#signalForm").addEventListener("submit", submitSignal);
  $("#applyScenario").addEventListener("click", runSimulation);
  $("#viewAllPriorities").addEventListener("click", () => {
    state.showAllPriorities = !state.showAllPriorities;
    renderPriorityList();
  });

  $$(".dialog-close").forEach((button) => button.addEventListener("click", () => button.closest("dialog").close()));
  $$("dialog").forEach((dialog) => dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  }));

  budgetRange.addEventListener("input", () => {
    state.budgetCrores = safeNumber(budgetRange.value, 500);
    state.simulation = null;
    setText("#budgetOutput", "₹" + formatNumber(state.budgetCrores) + " Cr");
    renderScenarioPreview();
    setSimulationStatus("");
  });

  $$(".scenario").forEach((scenario) => scenario.addEventListener("click", () => {
    state.scenario = scenario.dataset.focus;
    state.simulation = null;
    $$(".scenario").forEach((item) => item.classList.toggle("active", item === scenario));
    renderScenarioPreview();
    setSimulationStatus("");
  }));

  $("#sectorFilter").addEventListener("click", () => {
    const sectors = ["", "water", "road", "healthcare", "education"];
    const current = sectors.indexOf(state.selectedSector);
    state.selectedSector = sectors[(current + 1) % sectors.length];
    state.showAllPriorities = false;
    const visible = getVisibleHotspots();
    state.selectedHotspot = visible[0] || null;
    setSectorFilterLabel();
    renderDashboard();
  });
}

function ensureId(element, id) {
  if (element && !element.id) element.id = id;
  return element;
}

function ensureDashboardTargets() {
  const statCards = $$(".stat-card");
  ensureId(statCards[0] && $("strong", statCards[0]), "totalSignals");
  ensureId(statCards[1] && $("strong", statCards[1]), "criticalAreas");
  ensureId(statCards[2] && $("strong", statCards[2]), "peopleAffected");
  ensureId(statCards[3] && $("strong", statCards[3]), "averagePriorityScore");
  ensureId(statCards[1] && $("small", statCards[1]), "criticalAreasNote");
  ensureId(statCards[2] && $("small", statCards[2]), "peopleAffectedNote");
  ensureId(statCards[3] && $("small", statCards[3]), "averagePriorityNote");
  ensureId($(".nav-item[href='#map'] b"), "priorityCount");

  const map = $(".india-map");
  if (map && !$("#hotspotLayer")) {
    const layer = document.createElement("div");
    layer.id = "hotspotLayer";
    $$(".hotspot", map).forEach((hotspot) => hotspot.remove());
    map.insertBefore(layer, $(".map-tip", map));
  }

  ensureId($(".priority-list"), "priorityList");
  ensureId($(".view-all"), "viewAllPriorities");
  ensureId($(".signal-total strong"), "signalTotal");
  ensureId($(".bar-list"), "signalMix");

  const recommendation = $(".recommendation");
  if (recommendation) {
    ensureId($(".rec-header h2", recommendation), "recommendationTitle");
    ensureId($(".rec-header p:last-child", recommendation), "recommendationRegion");
    ensureId($(".priority-pill", recommendation), "recommendationPriority");
    const impactValues = $$(".impact-data strong", recommendation);
    ensureId(impactValues[0], "recommendationBeneficiaries");
    ensureId(impactValues[1], "recommendationCost");
    ensureId(impactValues[2], "recommendationConfidence");
    ensureId($(".reason p", recommendation), "recommendationReason");
  }

  const explanation = $("#explanationDialog");
  if (explanation) {
    ensureId($("h2", explanation), "explanationTitle");
    ensureId($(".dialog-intro", explanation), "explanationIntro");
    ensureId($(".score-breakdown", explanation), "scoreBreakdown");
    ensureId($(".audit-note", explanation), "auditNote");
  }

  const allocationResult = $(".allocation-result");
  if (allocationResult) {
    ensureId($("strong", allocationResult), "allocationImpactScore");
    ensureId($("b", allocationResult), "allocationImpactTrend");
  }

  const simulator = $("#simulatorDialog");
  if (simulator) {
    ensureId($(".dialog-action", simulator), "applyScenario");
    if (!$("#simulationStatus", simulator)) {
      const status = document.createElement("p");
      status.id = "simulationStatus";
      status.className = "form-status";
      status.setAttribute("role", "status");
      status.setAttribute("aria-live", "polite");
      $(".dialog-result", simulator).insertAdjacentElement("afterend", status);
    }
  }
}

function initialiseDashboard() {
  ensureDashboardTargets();
  setSectorFilterLabel();
  renderDashboard();
  renderScenarioPreview();
  initialiseInteractions();
  loadDashboard();
}

initialiseDashboard();
