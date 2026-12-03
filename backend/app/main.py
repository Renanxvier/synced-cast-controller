from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.obs_client import OBSController

app = FastAPI(title="SyncedCast Controller API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

obs_controller = OBSController()


class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            await connection.send_json(message)


manager = ConnectionManager()


@app.get("/api/status")
def get_system_status():
    try:
        return obs_controller.get_status()
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Erro ao conectar no OBS: {str(e)}")


@app.post("/api/scenes/{scene_name:path}")
async def switch_scene(scene_name: str):
    try:
        active_scene = obs_controller.set_scene(scene_name)
        await manager.broadcast({"event": "scene_changed", "scene": active_scene})
        return {"status": "ok", "active_scene": active_scene}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/audio/{input_name:path}/toggle")
async def toggle_audio_mute(input_name: str):
    try:
        is_muted = obs_controller.toggle_mute(input_name)
        await manager.broadcast({
            "event": "audio_changed",
            "input": input_name,
            "muted": is_muted
        })
        return {"status": "ok", "input": input_name, "muted": is_muted}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/audio/{input_name:path}/volume/{volume_pct}")
async def set_audio_volume(input_name: str, volume_pct: int):
    try:
        applied_vol = obs_controller.set_volume(input_name, volume_pct)
        await manager.broadcast({
            "event": "volume_changed",
            "input": input_name,
            "volume": applied_vol
        })
        return {"status": "ok", "input": input_name, "volume": applied_vol}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/stream/metadata")
async def update_stream_metadata(payload: dict):
    updated = obs_controller.update_stream_metadata(
        title=payload.get("title", ""),
        description=payload.get("description", ""),
        topic=payload.get("topic", "")
    )
    await manager.broadcast({
        "event": "metadata_updated",
        "metadata": updated
    })
    return {"status": "ok", "metadata": updated}


@app.post("/api/stream/{action}")
async def control_stream(action: str):
    if action not in {"start", "stop"}:
        raise HTTPException(status_code=400, detail="Ação inválida")
    try:
        is_streaming = obs_controller.set_stream_state(action)
        await manager.broadcast({
            "event": "stream_status_changed",
            "is_streaming": is_streaming
        })
        return {"status": "ok", "is_streaming": is_streaming}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/replay/save")
async def save_replay():
    try:
        result = obs_controller.save_replay_buffer()
        await manager.broadcast({
            "event": "replay_saved",
            "details": result
        })
        return {"status": "ok", **result}
    except RuntimeError as warn:
        raise HTTPException(status_code=400, detail=str(warn))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao salvar replay: {str(e)}")


@app.post("/api/alerts/simulate")
async def simulate_alert(alert: dict):
    await manager.broadcast({
        "event": "alert_triggered",
        "platform": alert.get("platform", "LivePix"),
        "user": alert.get("user", "Viewer_Teste"),
        "message": alert.get("message", "Testando alerta na live!")
    })
    return {"status": "ok"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            await manager.broadcast(data)
    except WebSocketDisconnect:
        manager.disconnect(websocket)


FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")