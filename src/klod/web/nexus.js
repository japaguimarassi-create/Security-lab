const $ = (id) => document.getElementById(id);
const state = { messages: [], busy: false, history: [] };

const apiBase = () => (sessionStorage.getItem("nexus_api_base") || window.location.origin).replace(/\/$/, "");
const apiKey = () => sessionStorage.getItem("nexus_api_key") || "";

function showSettings() {
  $("api-base").value = sessionStorage.getItem("nexus_api_base") || window.location.origin;
  $("api-key").value = apiKey();
  $("settings-message").textContent = "";
  $("settings-dialog").showModal();
}

function setConnection(online, text) {
  $("connection").classList.toggle("online", online);
  $("connection").lastChild.textContent = text;
}

function addMessage(role, content) {
  const row = document.createElement("article");
  row.className = "message-row " + role;
  const avatar = document.createElement("div");
  avatar.className = "message-avatar";
  avatar.textContent = role === "user" ? "U" : "N";
  const body = document.createElement("div");
  body.className = "message-content";
  body.textContent = content;
  row.append(avatar, body);
  $("messages").append(row);
  $("conversation").scrollTop = $("conversation").scrollHeight;
  return body;
}

function addThinking() {
  const row = document.createElement("article");
  row.className = "message-row assistant";
  row.id = "thinking";
  const avatar = document.createElement("div");
  avatar.className = "message-avatar";
  avatar.textContent = "N";
  const body = document.createElement("div");
  body.className = "message-content thinking";
  const dot = document.createElement("span");
  dot.className = "thinking-dot";
  body.append(dot, document.createTextNode(" Pensando..."));
  row.append(avatar, body);
  $("messages").append(row);
  $("conversation").scrollTop = $("conversation").scrollHeight;
}

function updateHistory() {
  const list = $("history-list");
  list.replaceChildren();
  if (!state.history.length) {
    const empty = document.createElement("p");
    empty.className = "muted small";
    empty.textContent = "Suas conversas desta sessão aparecerão aqui.";
    list.append(empty);
    return;
  }
  for (const item of state.history.slice().reverse()) {
    const button = document.createElement("button");
    button.className = "history-item";
    button.type = "button";
    button.textContent = item.title;
    button.addEventListener("click", () => {
      state.messages = item.messages.map(message => ({...message}));
      renderConversation();
    });
    list.append(button);
  }
}

function renderConversation() {
  $("welcome").hidden = state.messages.length > 0;
  $("messages").replaceChildren();
  for (const message of state.messages) addMessage(message.role, message.content);
}

async function loadModelStatus() {
  if (!apiKey()) {
    setConnection(false, "Chave necessária");
    $("load-model").hidden = true;
    return;
  }
  try {
    const response = await fetch(apiBase() + "/v1/nexus/status", {
      headers: {"X-API-Key": apiKey()}
    });
    if (!response.ok) throw new Error("API " + response.status);
    const data = await response.json();
    const model = data.model_id || "NEXUS";
    $("model-mini").textContent = model;
    $("token-hint").textContent = data.model_ready ? model : "Modelo não carregado";
    $("load-model").hidden = Boolean(data.model_ready && !data.model_update_available);
    $("load-model").textContent = data.model_update_available ? "Carregar versão estável" : "Carregar modelo";
    setConnection(Boolean(data.model_ready && !data.model_update_available), data.model_update_available ? "Nova versão disponível" : data.model_ready ? "Modelo pronto" : "Aguardando modelo");
  } catch (error) {
    $("load-model").hidden = true;
    setConnection(false, "Backend indisponível");
  }
}

async function loadNexusModel() {
  if (!apiKey()) {
    showSettings();
    return;
  }
  const button = $("load-model");
  button.disabled = true;
  button.textContent = "Carregando...";
  try {
    const response = await fetch(apiBase() + "/v1/nexus/models/load", {
      method: "POST",
      headers: {"X-API-Key": apiKey()}
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || "Falha ao carregar o modelo");
    await loadModelStatus();
  } catch (error) {
    setConnection(false, error.message);
  } finally {
    button.disabled = false;
    button.textContent = "Carregar modelo";
    await loadModelStatus();
  }
}

async function sendMessage(text) {
  const content = text.trim();
  if (!content || state.busy) return;
  if (!apiKey()) {
    showSettings();
    $("settings-message").textContent = "Configure sua chave de API para conversar.";
    return;
  }
  state.messages.push({role: "user", content});
  $("welcome").hidden = true;
  addMessage("user", content);
  $("prompt").value = "";
  $("prompt").style.height = "auto";
  state.busy = true;
  $("send").disabled = true;
  addThinking();
  const selectedMode = $("chat-mode").value;
  const requestBody = {
    messages: state.messages.map(message => ({role: message.role, content: message.content})),
    max_tokens: 1024,
    temperature: 0.7,
    top_p: 0.9,
    auto_route: selectedMode === "auto",
    specialist: selectedMode === "general" || selectedMode === "auto" ? null : selectedMode
  };
  try {
    const response = await fetch(apiBase() + "/v1/nexus/chat/completions", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-API-Key": apiKey()},
      body: JSON.stringify(requestBody)
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || "Erro HTTP " + response.status);
    const answer = data.choices?.[0]?.message?.content;
    if (typeof answer !== "string" || !answer.trim()) throw new Error("O modelo retornou uma resposta vazia.");
    state.messages.push({role: "assistant", content: answer});
    $("thinking")?.remove();
    addMessage("assistant", answer);
    const title = state.messages.find(message => message.role === "user")?.content || "Nova conversa";
    state.history.push({title: title.slice(0, 42), messages: state.messages.map(message => ({...message}))});
    state.history = state.history.slice(-30);
    sessionStorage.setItem("nexus_history", JSON.stringify(state.history));
    updateHistory();
    setConnection(true, "Conectado");
  } catch (error) {
    $("thinking")?.remove();
    addMessage("assistant", "Não foi possível concluir a solicitação. " + error.message);
    setConnection(false, "Falha na solicitação");
  } finally {
    state.busy = false;
    $("send").disabled = false;
    $("prompt").focus();
  }
}

$("composer").addEventListener("submit", event => {
  event.preventDefault();
  sendMessage($("prompt").value);
});
$("prompt").addEventListener("input", () => {
  $("prompt").style.height = "auto";
  $("prompt").style.height = Math.min($("prompt").scrollHeight, 180) + "px";
});
$("prompt").addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    $("composer").requestSubmit();
  }
});
document.querySelectorAll("[data-prompt]").forEach(button => {
  button.addEventListener("click", () => sendMessage(button.dataset.prompt));
});
$("new-chat").addEventListener("click", () => {
  state.messages = [];
  renderConversation();
  $("prompt").focus();
  $("sidebar").classList.remove("open");
});
$("clear-history").addEventListener("click", () => {
  state.history = [];
  sessionStorage.removeItem("nexus_history");
  updateHistory();
});
$("open-settings").addEventListener("click", showSettings);
$("top-settings").addEventListener("click", showSettings);
$("mobile-menu").addEventListener("click", () => $("sidebar").classList.toggle("open"));
$("attach").addEventListener("click", () => {
  $("token-hint").textContent = "Anexos serão habilitados em uma versão futura";
});
$("settings-form").addEventListener("submit", event => {
  if (event.submitter?.id !== "save-settings") return;
  event.preventDefault();
  const rawBase = $("api-base").value.trim();
  let parsed;
  try {
    parsed = new URL(rawBase);
    if (!["https:", "http:"].includes(parsed.protocol)) throw new Error("Protocolo inválido");
  } catch {
    $("settings-message").textContent = "Informe um endereço HTTP ou HTTPS válido.";
    return;
  }
  const key = $("api-key").value.trim();
  if (!key) {
    $("settings-message").textContent = "A chave de API é obrigatória.";
    return;
  }
  sessionStorage.setItem("nexus_api_base", parsed.origin);
  sessionStorage.setItem("nexus_api_key", key);
  $("settings-dialog").close();
  loadModelStatus();
});
try {
  const saved = JSON.parse(sessionStorage.getItem("nexus_history") || "[]");
  if (Array.isArray(saved)) state.history = saved.filter(item => item && Array.isArray(item.messages));
} catch {
  state.history = [];
}
updateHistory();
loadModelStatus();
$("load-model").addEventListener("click", loadNexusModel);
if (!apiKey()) showSettings();
