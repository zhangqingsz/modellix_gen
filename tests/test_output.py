import output
from PIL import Image


def test_auto_save_image_creates_file(tmp_path, monkeypatch):
    monkeypatch.setattr(output, "OUTPUT_DIR", tmp_path / "Modellix")
    img = Image.new("RGB", (10, 10), color=(255, 0, 0))
    path = output.auto_save_image(img)
    assert path.exists()
    assert path.suffix == ".png"


def test_auto_save_image_creates_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(output, "OUTPUT_DIR", tmp_path / "Modellix")
    img = Image.new("RGB", (10, 10))
    output.auto_save_image(img)
    assert (tmp_path / "Modellix").is_dir()


def test_auto_save_video_creates_file(tmp_path, monkeypatch):
    monkeypatch.setattr(output, "OUTPUT_DIR", tmp_path / "Modellix")
    path = output.auto_save_video(b"fake video data")
    assert path.exists()
    assert path.suffix == ".mp4"
    assert path.read_bytes() == b"fake video data"


def test_auto_save_returns_path_inside_output_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(output, "OUTPUT_DIR", tmp_path / "Modellix")
    img = Image.new("RGB", (10, 10))
    path = output.auto_save_image(img)
    assert path.parent == tmp_path / "Modellix"
