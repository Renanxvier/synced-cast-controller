import os
from pathlib import Path
import obsws_python as obs
from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=True)


class OBSController:
    def __init__(self):
        self.mock_mode = os.getenv("MOCK_OBS", "true").lower() == "true"
        self.host = os.getenv("OBS_HOST", "localhost")
        self.port = int(os.getenv("OBS_PORT", 4455))
        self.password = os.getenv("OBS_PASSWORD", "")

        self._mock_scenes = [
            "Intro / Iniciando Live",
            "Gameplay Principal",
            "Just Chatting / Tela Cheia",
            "Intervalo / Voltamos Já",
            "Encerramento"
        ]
        self._mock_current_scene = "Gameplay Principal"
        self._mock_audio_inputs = {
            "Microfone Principal": {"muted": False, "volume": 100},
            "Áudio do Desktop": {"muted": False, "volume": 80},
            "Trilha Sonora": {"muted": True, "volume": 35}
        }
        self._mock_streaming = False
        self._stream_metadata = {
            "title": "Live da SyncedCorp - Gameplay & Resenha!",
            "description": "Acompanhe a transmissão ao vivo com a galera no chat.",
            "topic": "Just Chatting"
        }

    def _get_client(self):
        if self.mock_mode:
            return None
        return obs.ReqClient(
            host=self.host,
            port=self.port,
            password=self.password,
            timeout=3
        )

    def get_status(self):
        if self.mock_mode:
            return {
                "mode": "simulation",
                "current_scene": self._mock_current_scene,
                "scenes": self._mock_scenes,
                "audio_inputs": self._mock_audio_inputs,
                "is_streaming": self._mock_streaming,
                "stream_metadata": self._stream_metadata
            }

        client = self._get_client()
        scene_resp = client.get_scene_list()
        scenes = [s["sceneName"] for s in reversed(scene_resp.scenes)]

        stream_resp = client.get_stream_status()

        inputs_resp = client.get_input_list()
        audio_inputs = {}
        audio_kinds = {
            "wasapi_input_capture",
            "wasapi_output_capture",
            "ffmpeg_source",
            "browser_source",
            "coreaudio_input_capture",
            "coreaudio_output_capture",
            "pulse_input_capture",
            "pulse_output_capture"
        }

        for inp in inputs_resp.inputs:
            name = inp["inputName"]
            kind = inp.get("inputKind", "")
            if kind not in audio_kinds:
                continue
            try:
                mute_resp = client.get_input_mute(name)
                vol_resp = client.get_input_volume(name)
                vol_pct = round(
                    min(max(vol_resp.input_volume_mul ** 0.5, 0.0), 1.0) * 100)
                audio_inputs[name] = {
                    "muted": mute_resp.input_muted,
                    "volume": vol_pct
                }
            except Exception:
                continue

        return {
            "mode": "live",
            "current_scene": scene_resp.current_program_scene_name,
            "scenes": scenes,
            "audio_inputs": audio_inputs,
            "is_streaming": stream_resp.output_active,
            "stream_metadata": self._stream_metadata
        }

    def set_scene(self, scene_name: str):
        if self.mock_mode:
            if scene_name in self._mock_scenes:
                self._mock_current_scene = scene_name
            return self._mock_current_scene

        client = self._get_client()
        client.set_current_program_scene(scene_name)
        return scene_name

    def toggle_mute(self, input_name: str):
        if self.mock_mode:
            current = self._mock_audio_inputs.get(
                input_name, {"muted": False, "volume": 100})
            current["muted"] = not current["muted"]
            self._mock_audio_inputs[input_name] = current
            return current["muted"]

        client = self._get_client()
        resp = client.toggle_input_mute(input_name)
        return resp.input_muted

    def set_volume(self, input_name: str, volume_pct: int):
        volume_pct = max(0, min(100, volume_pct))
        if self.mock_mode:
            if input_name in self._mock_audio_inputs:
                self._mock_audio_inputs[input_name]["volume"] = volume_pct
            return volume_pct

        client = self._get_client()
        vol_db = -100.0 if volume_pct == 0 else (volume_pct - 100) * 0.6
        client.set_input_volume(name=input_name, vol_db=vol_db)
        return volume_pct

    def set_stream_state(self, action: str):
        start = action == "start"
        if self.mock_mode:
            self._mock_streaming = start
            return self._mock_streaming

        client = self._get_client()
        if start:
            client.start_stream()
        else:
            client.stop_stream()
        return start

    def save_replay_buffer(self):
        if self.mock_mode:
            return {"saved": True, "mode": "simulation"}

        client = self._get_client()
        status = client.get_replay_buffer_status()
        if not status.output_active:
            client.start_replay_buffer()
            raise RuntimeError(
                "O Buffer de Reprodução estava desligado e acabou de ser iniciado. Clique novamente para salvar o próximo clipe.")

        client.save_replay_buffer()
        return {"saved": True}

    def update_stream_metadata(self, title: str, description: str, topic: str):
        self._stream_metadata = {
            "title": title,
            "description": description,
            "topic": topic
        }

        load_dotenv(dotenv_path=ENV_PATH, override=True)

        client_id = os.getenv("TWITCH_CLIENT_ID", "").strip()
        token = os.getenv("TWITCH_ACCESS_TOKEN", "").strip()
        login = os.getenv("TWITCH_BROADCASTER_LOGIN", "").strip()

        print(
            f"\n[TWITCH SYNC] Iniciando para login='{login}' | client_id_ok={bool(client_id)} | token_ok={bool(token)}")

        if not (client_id and token and login):
            print("[TWITCH SYNC] ERRO: Credenciais ausentes no backend/.env")
            return {**self._stream_metadata, "sync_status": "missing_credentials"}

        try:
            import requests
        except ImportError:
            print("[TWITCH SYNC] ERRO: Biblioteca 'requests' não instalada no venv!")
            return {**self._stream_metadata, "sync_status": "missing_requests"}

        headers = {
            "Client-ID": client_id,
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        try:
            user_res = requests.get(
                f"https://api.twitch.tv/helix/users?login={login}",
                headers=headers,
                timeout=5
            )
            if user_res.status_code != 200:
                print(
                    f"[TWITCH SYNC] ERRO ao buscar usuário ({user_res.status_code}): {user_res.text}")
                return {**self._stream_metadata, "sync_status": f"user_error_{user_res.status_code}"}

            user_data = user_res.json().get("data", [])
            if not user_data:
                print(
                    f"[TWITCH SYNC] ERRO: Usuário '{login}' não encontrado na Twitch.")
                return {**self._stream_metadata, "sync_status": "user_not_found"}

            broadcaster_id = user_data[0]["id"]
            payload = {}
            if title:
                payload["title"] = title
            if topic:
                cat_res = requests.get(
                    f"https://api.twitch.tv/helix/search/categories?query={topic}&first=1",
                    headers=headers,
                    timeout=5
                ).json()
                if cat_res.get("data"):
                    payload["game_id"] = cat_res["data"][0]["id"]

            if payload:
                patch_res = requests.patch(
                    f"https://api.twitch.tv/helix/channels?broadcaster_id={broadcaster_id}",
                    headers=headers,
                    json=payload,
                    timeout=5
                )
                if patch_res.status_code == 204:
                    print(
                        "[TWITCH SYNC] SUCESSO! Título e categoria atualizados na Twitch.")
                    return {**self._stream_metadata, "sync_status": "twitch_updated"}
                else:
                    print(
                        f"[TWITCH SYNC] ERRO ao atualizar canal ({patch_res.status_code}): {patch_res.text}")
                    return {**self._stream_metadata, "sync_status": f"patch_error_{patch_res.status_code}"}

            return {**self._stream_metadata, "sync_status": "nothing_to_update"}
        except Exception as e:
            print(f"[TWITCH SYNC] EXCEÇÃO: {str(e)}")
            return {**self._stream_metadata, "sync_status": f"exception: {str(e)}"}
