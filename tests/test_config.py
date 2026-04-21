import config as c
import settings as s


def test_get_api_key_returns_empty_when_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    assert c.get_api_key() == ""


def test_set_and_get_api_key(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    c.set_api_key("mdlx-testkey123")
    assert c.get_api_key() == "mdlx-testkey123"


def test_set_api_key_does_not_overwrite_other_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    s.save_settings({"last_model": {"t2i": "Model A"}})
    c.set_api_key("mdlx-testkey123")
    assert s.load_settings()["last_model"]["t2i"] == "Model A"
    assert c.get_api_key() == "mdlx-testkey123"
