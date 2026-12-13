const $ = id => document.getElementById(id);
const apiBase = () => (sessionStorage.getItem("nexus_api_base") || window.location.origin).replace(/\/$/, "");
const apiKey = () => sessionStorage.getItem("nexus_api_key") || "";

async function api(path) {
  const response = await fetch(apiBase() + path, {
    headers: {"X-API-Key": apiKey()}
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "HTTP " + response.status);
  return data;
}

function setText(id, value) {
  $(id).textContent = value === null || value === undefined || value === "" ? "—" : String(value);
}

function renderTeachers(teachers) {
  const root = $("teacher-list");
  root.replaceChildren();
  $("teacher-count").textContent = String(teachers.length) + " registrados";
  if (!teachers.length) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "Nenhum professor configurado no backend.";
    root.append(empty);
    return;
  }
  for (const teacher of teachers) {
    const row = document.createElement("article");
    row.className = "teacher-row";
    const identity = document.createElement("div");
    const name = document.createElement("div");
    name.className = "teacher-name";
    name.textContent = teacher.teacher_id + " · " + teacher.model;
    const meta = document.createElement("div");
    meta.className = "teacher-meta";
    meta.textContent = [teacher.provider, (teacher.capabilities || []).join(", "), teacher.local ? "local" : "hosted"].join(" · ");
    identity.append(name, meta);
    const score = document.createElement("div");
    score.className = "teacher-score";
    score.textContent = teacher.reliability === null || teacher.reliability === undefined
      ? "Saúde não medida"
      : "Confiabilidade " + Math.round(teacher.reliability * 100) + "%";
    const status = document.createElement("div");
    const available = teacher.available === true && teacher.enabled;
    const unavailable = teacher.available === false || !teacher.enabled;
    status.className = "teacher-status " + (available ? "available" : unavailable ? "unavailable" : "");
    status.textContent = available ? "DISPONÍVEL" : unavailable ? "INDISPONÍVEL" : "CONFIGURADO";
    row.append(identity, score, status);
    root.append(row);
  }
}

function renderCycles(history) {
  const root = $("cycle-list");
  root.replaceChildren();
  if (!history.length) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "Nenhum ciclo registrado.";
    root.append(empty);
    return;
  }
  for (const item of history.slice().reverse()) {
    const row = document.createElement("article");
    row.className = "cycle-row";
    const details = document.createElement("div");
    const id = document.createElement("div");
    id.className = "cycle-id";
    id.textContent = item.cycle_id || "Ciclo";
    const meta = document.createElement("div");
    meta.className = "cycle-meta";
    const elapsed = Number(item.elapsed_seconds || 0);
    const score = item.evaluation && Number.isFinite(Number(item.evaluation.overall_score))
      ? " · Score: " + Number(item.evaluation.overall_score).toFixed(2)
      : "";
    meta.textContent = "Duração: " + elapsed.toFixed(0) + "s" + score + (item.error ? " · " + item.error : "");
    details.append(id, meta);
    const decision = document.createElement("span");
    decision.className = "decision " + (item.decision || "");
    decision.textContent = item.decision || "unknown";
    row.append(details, decision);
    root.append(row);
  }
}

async function refresh() {
  $("lab-error").textContent = "";
  if (!apiKey()) {
    $("api-state").textContent = "Chave necessária";
    $("api-state").classList.remove("online");
    $("lab-error").textContent = "Configure o backend e a chave de API na tela de Chat e volte ao Intelligence Lab.";
    return;
  }
  try {
    const [status, teacherData] = await Promise.all([
      api("/v1/nexus/status"),
      api("/v1/nexus/teachers")
    ]);
    let cycleData = {history: []};
    try {
      cycleData = await api("/v1/nexus/cycles");
    } catch (error) {
      $("lab-error").textContent = "GPU worker offline or cycle history unavailable: " + error.message;
    }
    $("api-state").textContent = status.worker_online ? "GPU worker conectado" : "API conectada · GPU offline";
    $("api-state").classList.toggle("online", Boolean(status.worker_online));
    setText("model-name", status.model_id);
    setText("model-state", status.model_ready ? status.model_stage === "stable" ? "Checkpoint estável carregado" : "Modelo-base carregado (não treinado)" : "Modelo ainda não carregado");
    setText("stat-model", status.model_ready ? status.model_stage === "stable" ? "ESTÁVEL" : "BASE" : "OFFLINE");
    setText("stat-model-detail", status.model_stage === "stable" ? "Pesos aprovados pelo avaliador" : "Treinamento e avaliação pendentes");
    setText("stat-teachers", status.teacher_count);
    setText("stat-cycles", status.cycle_index);
    setText("stat-score", status.stable_score === null ? "—" : Number(status.stable_score).toFixed(2));
    setText("cycle-state", status.state);
    setText("cycle-duration", Math.round(status.cycle_seconds / 60) + " minutos");
    setText("cycle-index", status.cycle_index);
    setText("cycle-failures", status.non_improving_cycles);
    $("training-note").textContent = !status.worker_online
      ? "O backend da interface está acessível, mas o worker persistente de GPU não respondeu."
      : status.state === "idle"
        ? "O controlador ainda não iniciou um ciclo."
        : "Estado informado pelo controlador: " + status.state + ". O painel não estima progresso.";
    renderTeachers(teacherData.teachers || []);
    renderCycles(cycleData.history || []);
  } catch (error) {
    $("api-state").textContent = "Falha de conexão";
    $("api-state").classList.remove("online");
    $("lab-error").textContent = error.message;
  }
}

$("refresh").addEventListener("click", refresh);
refresh();
window.setInterval(refresh, 15000);
