const API_HOST = window.location.hostname || "localhost";
const API_BASE = `http://${API_HOST}:8000`;
const WS_URL = `ws://${API_HOST}:8000/ws`;

let socket;
let volumeTimers = {};
let state = {
    currentScene: "",
    scenes: [],
    audioInputs: {},
    isStreaming: false,
    streamMetadata: {
        title: "",
        description: "",
        topic: ""
    }
};

setInterval(() => {
    document.getElementById("live-clock").textContent = new Date().toLocaleTimeString("pt-BR");
}, 1000);

function connectWebSocket() {
    socket = new WebSocket(WS_URL);

    socket.onopen = () => document.getElementById("ws-status").classList.add("online");
    socket.onclose = () => {
        document.getElementById("ws-status").classList.remove("online");
        setTimeout(connectWebSocket, 2000);
    };

    socket.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        if (msg.event === "scene_changed") {
            state.currentScene = msg.scene;
            renderScenes();
        } else if (msg.event === "audio_changed") {
            if (state.audioInputs[msg.input]) {
                state.audioInputs[msg.input].muted = msg.muted;
                renderAudio();
            }
        } else if (msg.event === "volume_changed") {
            if (state.audioInputs[msg.input]) {
                state.audioInputs[msg.input].volume = msg.volume;
                renderAudio();
            }
        } else if (msg.event === "stream_status_changed") {
            state.isStreaming = msg.is_streaming;
            renderStreamControls();
        } else if (msg.event === "metadata_updated") {
            state.streamMetadata = msg.metadata;
            populateMetadataFields();
        } else if (msg.event === "alert_triggered") {
            showVisualAlert(msg);
        }
    };
}

async function fetchInitialStatus() {
    try {
        const res = await fetch(`${API_BASE}/api/status`);
        const data = await res.json();
        state.currentScene = data.current_scene;
        state.scenes = data.scenes;
        state.audioInputs = data.audio_inputs;
        state.isStreaming = data.is_streaming ?? false;
        if (data.stream_metadata) {
            state.streamMetadata = data.stream_metadata;
        }

        const badge = document.getElementById("mode-badge");
        badge.textContent = data.mode === "simulation" ? "MODO SIMULAÇÃO" : "OBS CONECTADO";
        badge.style.color = data.mode === "simulation" ? "#d29922" : "#3fb950";

        renderScenes();
        renderAudio();
        renderStreamControls();
        populateMetadataFields();
    } catch (err) {
        document.getElementById("mode-badge").textContent = "API Offline";
    }
}

function renderScenes() {
    const grid = document.getElementById("scenes-grid");
    grid.innerHTML = "";
    state.scenes.forEach(scene => {
        const isActive = scene === state.currentScene;
        const btn = document.createElement("button");
        btn.className = `deck-btn ${isActive ? "active" : ""}`;
        btn.innerHTML = `<span>${scene}</span><small>${isActive ? "NO AR" : "Trocar"}</small>`;
        btn.onclick = () => switchScene(scene);
        grid.appendChild(btn);
    });
}

function renderAudio() {
    const grid = document.getElementById("audio-grid");
    grid.innerHTML = "";
    Object.entries(state.audioInputs).forEach(([name, info]) => {
        const isMuted = info.muted;
        const volume = info.volume ?? 100;
        const safeName = name.replace(/'/g, "\\'");

        const card = document.createElement("div");
        card.className = "audio-card";
        card.innerHTML = `
            <div class="audio-header">
                <span class="audio-title">${isMuted ? "🔇" : "🔊"} ${name}</span>
                <button class="btn-mute ${isMuted ? "is-muted" : ""}" onclick="toggleAudio('${safeName}')">
                    ${isMuted ? "MUTADO" : "ATIVO"}
                </button>
            </div>
            <div class="slider-row">
                <input type="range" class="volume-slider" min="0" max="100" value="${volume}"
                    oninput="handleSliderMove('${safeName}', this)">
                <span class="vol-label">${volume}%</span>
            </div>
        `;
        grid.appendChild(card);
    });
}

function handleSliderMove(inputName, sliderEl) {
    const val = sliderEl.value;
    sliderEl.nextElementSibling.textContent = val + "%";

    clearTimeout(volumeTimers[inputName]);
    volumeTimers[inputName] = setTimeout(() => {
        changeVolume(inputName, val);
    }, 80);
}

async function switchScene(sceneName) {
    await fetch(`${API_BASE}/api/scenes/${encodeURIComponent(sceneName)}`, { method: "POST" });
}

async function toggleAudio(inputName) {
    await fetch(`${API_BASE}/api/audio/${encodeURIComponent(inputName)}/toggle`, { method: "POST" });
}

async function changeVolume(inputName, volumePct) {
    await fetch(`${API_BASE}/api/audio/${encodeURIComponent(inputName)}/volume/${volumePct}`, { method: "POST" });
}

// Controle de Começar e Parar Live (com dupla confirmação)
function renderStreamControls() {
    const mainBtn = document.getElementById("btn-stream-main");
    const liveBadge = document.getElementById("stream-live-badge");
    cancelStreamConfirmation();

    if (state.isStreaming) {
        mainBtn.textContent = "⏹️ Parar Live";
        mainBtn.className = "btn-stream stop";
        liveBadge.textContent = "🔴 AO VIVO";
        liveBadge.style.color = "#ff7b72";
    } else {
        mainBtn.textContent = "🔴 Começar Live";
        mainBtn.className = "btn-stream start";
        liveBadge.textContent = "OFFLINE";
        liveBadge.style.color = "#8b949e";
    }
}

function requestStreamConfirmation() {
    const confirmBox = document.getElementById("stream-confirm-box");
    const confirmText = document.getElementById("confirm-text");
    const yesBtn = document.getElementById("btn-confirm-yes");

    if (state.isStreaming) {
        confirmText.textContent = "⚠️ Tem certeza que deseja ENCERRAR a transmissão agora?";
        yesBtn.textContent = "Sim, Parar Live";
        yesBtn.className = "btn-confirm-yes danger";
    } else {
        confirmText.textContent = "🚀 Confirmar início da transmissão no OBS Studio?";
        yesBtn.textContent = "Sim, Começar Live";
        yesBtn.className = "btn-confirm-yes";
    }

    confirmBox.classList.remove("hidden");
}

function cancelStreamConfirmation() {
    document.getElementById("stream-confirm-box").classList.add("hidden");
}

async function executeStreamAction() {
    const action = state.isStreaming ? "stop" : "start";
    cancelStreamConfirmation();
    await fetch(`${API_BASE}/api/stream/${action}`, { method: "POST" });
}

async function saveReplayClip() {
    const feedback = document.getElementById("replay-feedback");
    feedback.style.color = "#58a6ff";
    feedback.textContent = "⏳ Salvando clipe no OBS...";

    try {
        const res = await fetch(`${API_BASE}/api/replay/save`, { method: "POST" });
        const data = await res.json();

        if (!res.ok) {
            feedback.style.color = "#d29922";
            feedback.textContent = `⚠️ ${data.detail}`;
        } else {
            feedback.style.color = "#3fb950";
            feedback.textContent = "✅ Clipe salvo na pasta de vídeos!";
        }
    } catch (err) {
        feedback.style.color = "#ff7b72";
        feedback.textContent = "❌ Erro de conexão ao salvar clipe.";
    }

    setTimeout(() => {
        feedback.textContent = "";
    }, 4500);
}

// Metadados da Live (Título, Descrição e Tópico sem confirmação)
function populateMetadataFields() {
    document.getElementById("stream-title").value = state.streamMetadata.title || "";
    document.getElementById("stream-description").value = state.streamMetadata.description || "";
    document.getElementById("stream-topic").value = state.streamMetadata.topic || "";
}

async function saveStreamMetadata() {
    const title = document.getElementById("stream-title").value.trim();
    const description = document.getElementById("stream-description").value.trim();
    const topic = document.getElementById("stream-topic").value.trim();

    await fetch(`${API_BASE}/api/stream/metadata`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, description, topic })
    });

    const feedback = document.getElementById("meta-feedback");
    feedback.textContent = "✓ Aplicado!";
    setTimeout(() => {
        feedback.textContent = "";
    }, 2500);
}

// Simulador de Alertas
async function triggerTestAlert() {
    const platform = document.getElementById("alert-platform").value;
    const user = document.getElementById("alert-user").value.trim() || "Viewer";
    const message = document.getElementById("alert-msg").value.trim() || "Teste de alerta!";

    await fetch(`${API_BASE}/api/alerts/simulate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ platform, user, message })
    });
}

function showVisualAlert(msg) {
    const banner = document.getElementById("alert-banner");
    banner.textContent = `🔔 [${msg.platform}] ${msg.user}: "${msg.message}"`;
    banner.classList.remove("hidden");

    setTimeout(() => banner.classList.add("hidden"), 5000);
}

connectWebSocket();
fetchInitialStatus();