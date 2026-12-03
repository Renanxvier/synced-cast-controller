const API_HOST = window.location.hostname || "localhost";
const API_BASE = `http://${API_HOST}:8000`;
const WS_URL = `ws://${API_HOST}:8000/ws`;

let socket;
let state = {
    currentScene: "",
    scenes: [],
    audioInputs: {},
    rundown: [
        { title: "Abertura e Bate-Papo Inicial", minutes: 10, done: false },
        { title: "Partida Principal / Gameplay", minutes: 45, done: false },
        { title: "Leitura do Chat e Encerramento", minutes: 10, done: false }
    ]
};

// Relógio ao vivo no cabeçalho
setInterval(() => {
    document.getElementById("live-clock").textContent = new Date().toLocaleTimeString("pt-BR");
}, 1000);

// Conecta WebSocket para sincronização instantânea entre telas
function connectWebSocket() {
    socket = new WebSocket(WS_URL);

    socket.onopen = () => {
        document.getElementById("ws-status").classList.add("online");
    };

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
            state.audioInputs[msg.input] = msg.muted;
            renderAudio();
        } else if (msg.event === "rundown_sync") {
            state.rundown = msg.rundown;
            renderRundown();
        }
    };
}

// Busca estado inicial da API FastAPI
async function fetchInitialStatus() {
    try {
        const res = await fetch(`${API_BASE}/api/status`);
        const data = await res.json();
        state.currentScene = data.current_scene;
        state.scenes = data.scenes;
        state.audioInputs = data.audio_inputs;

        const badge = document.getElementById("mode-badge");
        badge.textContent = data.mode === "simulation" ? "MODO SIMULAÇÃO" : "OBS CONECTADO";
        badge.style.color = data.mode === "simulation" ? "#d29922" : "#3fb950";

        renderScenes();
        renderAudio();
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
    Object.entries(state.audioInputs).forEach(([name, isMuted]) => {
        const btn = document.createElement("button");
        btn.className = `deck-btn ${isMuted ? "muted" : "active"}`;
        btn.innerHTML = `<span>${isMuted ? "🔇" : "🔊"} ${name}</span><small>${isMuted ? "MUTADO" : "ATIVO"}</small>`;
        btn.onclick = () => toggleAudio(name);
        grid.appendChild(btn);
    });
}

async function switchScene(sceneName) {
    await fetch(`${API_BASE}/api/scenes/${encodeURIComponent(sceneName)}`, { method: "POST" });
}

async function toggleAudio(inputName) {
    await fetch(`${API_BASE}/api/audio/${encodeURIComponent(inputName)}/toggle`, { method: "POST" });
}

// Controle de Roteiro (Rundown)
function renderRundown() {
    const list = document.getElementById("rundown-list");
    list.innerHTML = "";
    state.rundown.forEach((item, index) => {
        const li = document.createElement("li");
        li.className = `rundown-item ${item.done ? "done" : ""}`;
        li.innerHTML = `
            <span>${item.done ? "✅" : "⬜"} ${item.title}</span>
            <span class="badge">${item.minutes} min</span>
        `;
        li.onclick = () => {
            state.rundown[index].done = !state.rundown[index].done;
            syncRundown();
        };
        list.appendChild(li);
    });
}

function addTopic() {
    const titleInput = document.getElementById("topic-input");
    const minInput = document.getElementById("minutes-input");
    if (!titleInput.value.trim()) return;

    state.rundown.push({
        title: titleInput.value.trim(),
        minutes: parseInt(minInput.value) || 5,
        done: false
    });
    titleInput.value = "";
    syncRundown();
}

function syncRundown() {
    renderRundown();
    if (socket && socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ event: "rundown_sync", rundown: state.rundown }));
    }
}

// Cronômetro regressivo de bloco
let timerSeconds = 300;
let timerInterval = null;

function updateTimerDisplay() {
    const mins = String(Math.floor(timerSeconds / 60)).padStart(2, "0");
    const secs = String(timerSeconds % 60).padStart(2, "0");
    document.getElementById("block-timer").textContent = `${mins}:${secs}`;
}

function toggleTimer() {
    const btn = document.getElementById("btn-timer");
    if (timerInterval) {
        clearInterval(timerInterval);
        timerInterval = null;
        btn.textContent = "Retomar";
    } else {
        btn.textContent = "Pausar";
        timerInterval = setInterval(() => {
            if (timerSeconds > 0) {
                timerSeconds--;
                updateTimerDisplay();
            } else {
                clearInterval(timerInterval);
                timerInterval = null;
                btn.textContent = "Iniciar";
            }
        }, 1000);
    }
}

function resetTimer() {
    clearInterval(timerInterval);
    timerInterval = null;
    timerSeconds = 300;
    document.getElementById("btn-timer").textContent = "Iniciar";
    updateTimerDisplay();
}

// Inicialização
connectWebSocket();
fetchInitialStatus();
renderRundown();