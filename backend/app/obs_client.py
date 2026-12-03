import os
from pathlib import Path
import obsws_python as obs
from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)


class OBSController:
    def __init__(self):
        self.mock_mode = os.getenv("MOCK_OBS", "true").lower() == "true"
        self.host = os.getenv("OBS_HOST", "localhost")
        self.port = int(os.getenv("OBS_PORT", 4455))
        self.password = os.getenv("OBS_PASSWORD", "")

        # Estado simulado para quando MOCK_OBS=true
        self._mock_scenes = [
            "Intro / Iniciando Live",
            "Gameplay Principal",
            "Just Chatting / Tela Cheia",
            "Intervalo / Voltamos Já",
            "Encerramento"
        ]
        self._mock_current_scene = "Gameplay Principal"
        self._mock_audio_inputs = {
            "Microfone Principal": False,  # False = não mutado (ativo)
            "Áudio do Desktop": False,
            "Trilha Sonora": True          # True = mutado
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
                "audio_inputs": self._mock_audio_inputs
            }

        client = self._get_client()
        scene_resp = client.get_scene_list()
        scenes = [s["sceneName"] for s in reversed(scene_resp.scenes)]

        inputs_resp = client.get_input_list()
        audio_inputs = {}
        for inp in inputs_resp.inputs:
            name = inp["inputName"]
            try:
                mute_resp = client.get_input_mute(name)
                audio_inputs[name] = mute_resp.input_muted
            except Exception:
                continue

        return {
            "mode": "live",
            "current_scene": scene_resp.current_program_scene_name,
            "scenes": scenes,
            "audio_inputs": audio_inputs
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
            current = self._mock_audio_inputs.get(input_name, False)
            self._mock_audio_inputs[input_name] = not current
            return self._mock_audio_inputs[input_name]

        client = self._get_client()
        resp = client.toggle_input_mute(input_name)
        return resp.input_muted
