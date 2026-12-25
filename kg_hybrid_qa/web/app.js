const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

const METHOD_NAMES = {
  hybrid: "混合框架",
  bfs: "BFS",
  astar: "A*",
  mcts: "MCTS",
  rag: "RAG",
};
const TYPE_NAMES = {
  person: "人物",
  institution: "机构",
  city: "城市",
  topic: "研究主题",
  venue: "会议/期刊",
  paper: "论文",
};

const state = {
  meta: null,
  currentGold: null,
  busy: false,
};

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  let data;
  try {
    data = await res.json();
  } catch (e) {
    throw new Error("服务返回了无法解析的内容");
  }
  if (!res.ok || data.ok === false) {
    throw new Error(data.error || `请求失败（${res.status}）`);
  }
  return data;
}

function setTab(name) {
  $$(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${name}`));
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function renderStats(stats) {
  const box = $("#dataset-stats");
  box.innerHTML = "";
  const items = [
    ["实体", stats.n_entities],
    ["关系", stats.n_relations],
    ["三元组", stats.n_triples],
    ["平均出度", stats.avg_out_degree],
  ];
  items.forEach(([k, v]) => {
    const node = el("div", "stat");
    node.appendChild(el("div", "k", k));
    node.appendChild(el("div", "v", String(v)));
    box.appendChild(node);
  });
  $("#calibrator-note").textContent = state.meta && state.meta.calibrator_loaded
    ? "校准器已加载：候选级逻辑回归 + 答案级 Platt 缩放。"
    : "未找到已训练校准器，系统将使用未校准打分。";
}

function renderExamples(examples) {
  const box = $("#examples");
  box.innerHTML = "";
  examples.slice(0, 5).forEach((ex) => {
    const chip = el("button", "chip", ex.question);
    chip.title = `跳数 ${ex.hop}｜参考答案：${ex.gold}`;
    chip.addEventListener("click", () => {
      fillQuestion(ex.question, ex.gold);
    });
    box.appendChild(chip);
  });
}

function fillQuestion(text, gold = null) {
  $("#question").value = text;
  state.currentGold = gold;
  $("#reference").classList.add("hidden");
  $("#empty").classList.remove("hidden");
  $("#result").classList.add("hidden");
  $("#compare-result").classList.add("hidden");
}

function confidenceText(value) {
  const pct = Math.max(0, Math.min(100, value * 100));
  return `${pct.toFixed(1)}%`;
}

function renderPath(path) {
  const box = $("#path");
  box.innerHTML = "";
  if (!path || !path.length) {
    box.appendChild(el("div", "note", "未返回路径。"));
    return;
  }
  path.forEach((step, idx) => {
    if (idx > 0) {
      box.appendChild(el("div", "path-arrow arrow", "→"));
    }
    const node = el("div", "path-step");
    node.appendChild(el("div", "path-head", step.head_name));
    node.appendChild(el("div", "path-relation", step.relation_name));
    node.appendChild(el("div", "path-tail", step.tail_name));
    box.appendChild(node);
  });
}

function renderEvidence(evidence) {
  const box = $("#evidence");
  box.innerHTML = "";
  if (!evidence || !evidence.length) {
    box.appendChild(el("div", "note", "没有检索到额外证据；答案来自图谱路径本身。"));
    return;
  }
  evidence.forEach((ev) => {
    const item = el("div", "evidence-item" + (ev.valid ? "" : " invalid"));
    item.appendChild(el("div", "ev-text", ev.text));
    const meta = el("div", "evidence-meta");
    meta.appendChild(el("span", "badge " + (ev.valid ? "valid" : "invalid"), ev.valid ? "有效证据" : "与图谱冲突"));
    if (ev.source === "noisy") meta.appendChild(el("span", "badge noisy", "噪声语料"));
    meta.appendChild(el("span", "", `检索分数 ${Number(ev.score || 0).toFixed(3)}`));
    item.appendChild(meta);
    box.appendChild(item);
  });
}

function renderCandidates(candidates) {
  const box = $("#top-candidates");
  box.innerHTML = "";
  if (!candidates || !candidates.length) {
    box.appendChild(el("div", "note", "没有候选路径。"));
    return;
  }
  candidates.forEach((c, idx) => {
    const row = el("div", "candidate");
    row.appendChild(el("div", "rank", String(idx + 1)));
    row.appendChild(el("div", "answer", c.answer));
    row.appendChild(el("div", "rel", c.relations.join(" → ")));
    row.appendChild(el("div", "conf", confidenceText(c.confidence)));
    box.appendChild(row);
  });
}

function renderFailure(data) {
  $("#empty").classList.add("hidden");
  $("#compare-result").classList.add("hidden");
  $("#result").classList.remove("hidden");
  $("#result-method").textContent = METHOD_NAMES[data.method] || data.method || "系统";
  $("#result-confidence").textContent = "0.0%";
  $("#result-answer").textContent = "未能作答";
  $("#result-sub").textContent = data.error || "没有找到满足约束的路径";
  $("#confidence-fill").style.width = "0%";
  $("#result-meta").textContent = "";
  $("#reference").classList.add("hidden");
  $("#path").innerHTML = "";
  $("#path").appendChild(el("div", "note", "可以尝试增加搜索预算、启用语义引导，或检查问题中的实体名称。"));
  $("#explanation").textContent = "";
  $("#evidence").innerHTML = "";
  $("#evidence").appendChild(el("div", "note", "没有可展示的证据。"));
  $("#search-stats").innerHTML = "";
  $("#top-candidates").innerHTML = "";
}

function renderResult(data) {
  if (!data.ok) {
    renderFailure(data);
    return;
  }
  $("#empty").classList.add("hidden");
  $("#compare-result").classList.add("hidden");
  $("#result").classList.remove("hidden");

  const conf = Number(data.confidence || 0);
  $("#result-method").textContent = METHOD_NAMES[data.method] || data.method;
  $("#result-confidence").textContent = `置信度 ${confidenceText(conf)}`;
  $("#result-answer").textContent = data.answer;
  $("#result-sub").textContent = data.analysis
    ? `起始实体：${data.analysis.start} ｜ ${data.analysis.hops} 跳 ｜ 答案类型：${TYPE_NAMES[data.analysis.answer_type] || data.analysis.answer_type}`
    : "";
  $("#confidence-fill").style.width = `${Math.max(0, Math.min(100, conf * 100))}%`;

  const meta = $("#result-meta");
  meta.innerHTML = "";
  if (data.search) {
    const parts = [
      ["访问实体", data.search.visited_entities],
      ["候选路径", data.search.candidates],
      ["耗时", `${Number(data.latency_ms || 0).toFixed(0)} ms`],
    ];
    parts.forEach(([k, v]) => {
      const span = el("span", "");
      span.appendChild(el("b", "", String(v)));
      span.appendChild(document.createTextNode(` ${k}`));
      meta.appendChild(span);
    });
  }

  const ref = $("#reference");
  if (state.currentGold) {
    const ok = data.answer === state.currentGold;
    ref.textContent = `演示参考答案：${state.currentGold}（${ok ? "一致" : "不一致"}）`;
    ref.classList.remove("hidden");
  } else {
    ref.classList.add("hidden");
  }

  renderPath(data.path);
  $("#explanation").textContent = data.explanation || "";
  renderEvidence(data.evidence);
  renderCandidates(data.top_candidates);

  const statsBox = $("#search-stats");
  statsBox.innerHTML = "";
  const stats = [
    ["访问实体数", data.search ? data.search.visited_entities : "-"],
    ["扩展状态数", data.search ? data.search.expanded : "-"],
    ["候选路径数", data.search ? data.search.candidates : "-"],
    ["推理耗时", `${Number(data.latency_ms || 0).toFixed(1)} ms`],
  ];
  stats.forEach(([k, v]) => {
    const node = el("div", "stat");
    node.appendChild(el("div", "k", k));
    node.appendChild(el("div", "v", String(v)));
    statsBox.appendChild(node);
  });
}

async function runAnswer() {
  const question = $("#question").value.trim();
  if (!question) {
    $("#question").focus();
    return;
  }
  if (state.busy) return;
  state.busy = true;
  const btn = $("#run");
  btn.disabled = true;
  btn.textContent = "推理中…";
  try {
    const data = await api("/api/answer", {
      method: "POST",
      body: JSON.stringify({
        question,
        method: $("#method").value,
        use_semantic: $("#use_semantic").checked,
        use_ga: $("#use_ga").checked,
        use_calibration: $("#use_calibration").checked,
        use_contrastive: $("#use_contrastive").checked,
        use_verification: $("#use_verification").checked,
      }),
    });
    renderResult(data);
  } catch (err) {
    renderFailure({ ok: false, method: $("#method").value, error: err.message });
  } finally {
    state.busy = false;
    btn.disabled = false;
    btn.textContent = "开始推理";
  }
}

async function runCompare() {
  const question = $("#question").value.trim();
  if (!question) {
    $("#question").focus();
    return;
  }
  if (state.busy) return;
  state.busy = true;
  const btn = $("#compare");
  btn.disabled = true;
  btn.textContent = "对比中…";
  try {
    const data = await api("/api/compare", {
      method: "POST",
      body: JSON.stringify({ question }),
    });
    renderCompare(data);
  } catch (err) {
    renderFailure({ ok: false, method: "compare", error: err.message });
  } finally {
    state.busy = false;
    btn.disabled = false;
    btn.textContent = "对比实验";
  }
}

function renderCompare(data) {
  $("#empty").classList.add("hidden");
  $("#result").classList.add("hidden");
  $("#compare-result").classList.remove("hidden");
  $("#compare-question").textContent = `问题：${data.question}`;

  const table = $("#compare-table");
  table.innerHTML = "";
  const thead = document.createElement("thead");
  const headRow = document.createElement("tr");
  ["方法", "答案", "置信度", "访问实体数", "耗时"].forEach((h) => headRow.appendChild(el("th", "", h)));
  thead.appendChild(headRow);
  table.appendChild(thead);

  const tbody = document.createElement("tbody");
  data.results.forEach((row) => {
    const tr = document.createElement("tr");
    if (row.name === "Hybrid") tr.className = "highlight";
    tr.appendChild(el("td", "", row.name));
    tr.appendChild(el("td", "", row.ok ? row.answer : (row.error || "—")));
    tr.appendChild(el("td", "", row.ok ? confidenceText(row.confidence) : "—"));
    tr.appendChild(el("td", "", row.ok && row.nodes !== undefined ? String(row.nodes) : "—"));
    tr.appendChild(el("td", "", row.latency_ms !== undefined ? `${Number(row.latency_ms).toFixed(0)} ms` : "—"));
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
}

async function randomQuestion() {
  try {
    const data = await api("/api/random_question");
    fillQuestion(data.question, data.gold);
    $("#question").focus();
  } catch (err) {
    renderFailure({ ok: false, method: "random", error: err.message });
  }
}

async function searchEntities() {
  const q = $("#entity-search").value.trim();
  try {
    const data = await api(`/api/entity_search?q=${encodeURIComponent(q)}`);
    const box = $("#entity-results");
    box.innerHTML = "";
    if (!data.entities.length) {
      box.appendChild(el("div", "note", "没有匹配的实体。"));
      return;
    }
    data.entities.forEach((e) => {
      const chip = el("button", "entity-chip", e.name);
      chip.appendChild(el("small", "", TYPE_NAMES[e.type] || e.type));
      chip.addEventListener("click", () => loadEntity(e.id));
      box.appendChild(chip);
    });
  } catch (err) {
    $("#entity-results").textContent = err.message;
  }
}

function renderEntity(entity, triples) {
  const box = $("#entity-detail");
  box.innerHTML = "";
  const wrap = el("div", "entity-detail");
  wrap.appendChild(el("div", "etype", TYPE_NAMES[entity.type] || entity.type));
  wrap.appendChild(el("h3", "", entity.name));
  wrap.appendChild(el("div", "note", entity.description || ""));

  if (triples && triples.length) {
    const list = el("div", "entity-triples");
    triples.slice(0, 30).forEach((t) => {
      const row = el("div", "entity-triple");
      row.appendChild(el("span", "", entity.name));
      row.appendChild(el("span", "r", t.relation));
      row.appendChild(el("span", "", t.tail_name || t.tail));
      list.appendChild(row);
    });
    wrap.appendChild(el("div", "sub-title", `出边（${triples.length}）`));
    wrap.appendChild(list);
  } else {
    wrap.appendChild(el("div", "note", "该实体没有出边。"));
  }
  box.appendChild(wrap);
}

async function loadEntity(id) {
  try {
    const data = await api(`/api/entity?id=${encodeURIComponent(id)}`);
    renderEntity(data.entity, data.triples);
  } catch (err) {
    $("#entity-detail").textContent = err.message;
  }
}

async function randomEntity() {
  try {
    const data = await api("/api/random_entity");
    const triples = data.triples.map((t) => ({ ...t, tail_name: t.tail }));
    renderEntity(data.entity, triples);
  } catch (err) {
    $("#entity-detail").textContent = err.message;
  }
}

function syncMethodOptions() {
  const isHybrid = $("#method").value === "hybrid";
  $("#use_ga").disabled = !isHybrid;
  $("#use_calibration").disabled = !isHybrid;
}

function bindEvents() {
  $$(".tab").forEach((b) => b.addEventListener("click", () => setTab(b.dataset.tab)));
  $("#run").addEventListener("click", runAnswer);
  $("#compare").addEventListener("click", runCompare);
  $("#random").addEventListener("click", randomQuestion);
  $("#method").addEventListener("change", syncMethodOptions);
  $("#question").addEventListener("input", () => {
    state.currentGold = null;
    $("#reference").classList.add("hidden");
  });
  $("#entity-search-btn").addEventListener("click", searchEntities);
  $("#entity-search").addEventListener("keydown", (e) => {
    if (e.key === "Enter") searchEntities();
  });
  $("#entity-random").addEventListener("click", randomEntity);
  $("#question").addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") runAnswer();
  });
}

async function init() {
  bindEvents();
  syncMethodOptions();
  try {
    state.meta = await api("/api/meta");
    renderStats(state.meta.stats);
    renderExamples(state.meta.examples || []);
  } catch (err) {
    $("#dataset-stats").textContent = "元数据加载失败";
  }

  const params = new URLSearchParams(window.location.search);
  if (params.get("tab")) setTab(params.get("tab"));
  if (params.get("q")) $("#question").value = params.get("q");
  if (params.get("method")) $("#method").value = params.get("method");
  syncMethodOptions();
  if (params.get("autorun") === "1" && $("#question").value.trim()) {
    setTimeout(runAnswer, 350);
  }
}

document.addEventListener("DOMContentLoaded", init);
