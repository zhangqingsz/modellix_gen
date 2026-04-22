import datetime
import json
import pathlib

from models import MODELS, VIDEO_MODELS, T2V_MODELS, I2I_MODELS

USER_MODELS_FILE = pathlib.Path(__file__).parent / "user_models.json"
MODEL_LOG_FILE   = pathlib.Path(__file__).parent / "model_updates.log"


def load_user_models() -> None:
    if not USER_MODELS_FILE.exists():
        return
    try:
        data = json.loads(USER_MODELS_FILE.read_text(encoding="utf-8"))
        if "t2i" in data: MODELS.clear();       MODELS.update(data["t2i"])
        if "i2v" in data: VIDEO_MODELS.clear(); VIDEO_MODELS.update(data["i2v"])
        if "t2v" in data: T2V_MODELS.clear();   T2V_MODELS.update(data["t2v"])
        if "i2i" in data: I2I_MODELS.clear();   I2I_MODELS.update(data["i2i"])
    except Exception:
        pass


def save_user_models() -> None:
    try:
        USER_MODELS_FILE.write_text(
            json.dumps({"t2i": dict(MODELS), "i2v": dict(VIDEO_MODELS),
                        "t2v": dict(T2V_MODELS), "i2i": dict(I2I_MODELS)},
                       indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass


def append_log(lines: list[str]) -> None:
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with MODEL_LOG_FILE.open("a", encoding="utf-8") as f:
            for line in lines:
                f.write(f"[{ts}] {line}\n")
    except Exception:
        pass


load_user_models()
