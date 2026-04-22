import datetime
import pathlib

from PIL import Image

OUTPUT_DIR = pathlib.Path.home() / "Pictures" / "Modellix"


def auto_save_image(img: Image.Image) -> pathlib.Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    path = OUTPUT_DIR / f"{ts}.png"
    img.save(path)
    return path


def auto_save_video(data: bytes) -> pathlib.Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    path = OUTPUT_DIR / f"{ts}.mp4"
    path.write_bytes(data)
    return path
