# tests/test_settings.py
import pytest
import settings as s


def test_load_settings_returns_empty_dict_when_file_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "nonexistent.json")
    assert s.load_settings() == {}


def test_save_and_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    s.save_settings({"last_model": {"t2i": "Model A"}})
    assert s.load_settings()["last_model"]["t2i"] == "Model A"


def test_save_merges_nested_keys(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    s.save_settings({"last_model": {"t2i": "Model A"}})
    s.save_settings({"last_model": {"i2v": "Model B"}})
    result = s.load_settings()
    assert result["last_model"]["t2i"] == "Model A"
    assert result["last_model"]["i2v"] == "Model B"


def test_save_overwrites_same_key(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    s.save_settings({"last_model": {"t2i": "Model A"}})
    s.save_settings({"last_model": {"t2i": "Model B"}})
    assert s.load_settings()["last_model"]["t2i"] == "Model B"


def test_load_returns_empty_on_corrupt_file(tmp_path, monkeypatch):
    f = tmp_path / "settings.json"
    f.write_text("not json")
    monkeypatch.setattr(s, "_SETTINGS_FILE", f)
    assert s.load_settings() == {}
