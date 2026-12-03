import os
import sys
from pathlib import Path
from fastapi.testclient import TestClient

# Garante que o modo simulação esteja ativo durante os testes automatizados
os.environ["MOCK_OBS"] = "true"

# Adiciona a pasta backend ao path para importar o módulo app corretamente
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.main import app

client = TestClient(app)


def test_get_system_status():
    response = client.get("/api/status")
    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == "simulation"
    assert "current_scene" in data
    assert isinstance(data["scenes"], list)
    assert len(data["scenes"]) > 0
    assert isinstance(data["audio_inputs"], dict)


def test_switch_scene():
    target_scene = "Just Chatting / Tela Cheia"
    response = client.post(f"/api/scenes/{target_scene}")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "active_scene": target_scene}

    # Confirma se o estado atual foi realmente atualizado na API
    status_res = client.get("/api/status")
    assert status_res.json()["current_scene"] == target_scene


def test_toggle_audio_mute():
    audio_name = "Microfone Principal"
    
    # Consulta o estado inicial (False = ativo)
    initial_status = client.get("/api/status").json()["audio_inputs"][audio_name]
    
    # Alterna o mute (deve inverter o estado booleano)
    toggle_res = client.post(f"/api/audio/{audio_name}/toggle")
    assert toggle_res.status_code == 200
    data = toggle_res.json()
    assert data["status"] == "ok"
    assert data["input"] == audio_name
    assert data["muted"] is (not initial_status)


def test_websocket_broadcast():
    with client.websocket_connect("/ws") as websocket:
        payload = {"event": "rundown_sync", "rundown": [{"title": "Teste", "minutes": 5, "done": True}]}
        websocket.send_json(payload)
        received = websocket.receive_json()
        assert received == payload