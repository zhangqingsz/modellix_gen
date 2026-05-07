import json
import re

import pytest

import model_state
from models import MODELS, VIDEO_MODELS, T2V_MODELS, I2I_MODELS


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    # Save dict state before each test and redirect file paths to tmp_path.
    # model_state.py runs load_user_models() at import time; this fixture
    # ensures each test starts from a known state and tears down cleanly.
    orig = {
        "t2i": dict(MODELS), "i2v": dict(VIDEO_MODELS),
        "t2v": dict(T2V_MODELS), "i2i": dict(I2I_MODELS),
    }
    monkeypatch.setattr(model_state, "USER_MODELS_FILE", tmp_path / "user_models.json")
    monkeypatch.setattr(model_state, "MODEL_LOG_FILE",   tmp_path / "model_updates.log")
    yield
    MODELS.clear();       MODELS.update(orig["t2i"])
    VIDEO_MODELS.clear(); VIDEO_MODELS.update(orig["i2v"])
    T2V_MODELS.clear();   T2V_MODELS.update(orig["t2v"])
    I2I_MODELS.clear();   I2I_MODELS.update(orig["i2i"])


# ── load_user_models ──────────────────────────────────────────────────────────

def test_load_user_models_file_missing():
    before = dict(MODELS)
    model_state.load_user_models()
    assert dict(MODELS) == before


def test_load_user_models_valid_json():
    model_state.USER_MODELS_FILE.write_text(json.dumps({
        "t2i": {"Test T2I": "test/t2i"},
        "i2v": {"Test I2V": "test/i2v"},
        "t2v": {"Test T2V": "test/t2v"},
        "i2i": {"Test I2I": "test/i2i"},
    }))
    model_state.load_user_models()
    assert MODELS       == {"Test T2I": "test/t2i"}
    assert VIDEO_MODELS == {"Test I2V": "test/i2v"}
    assert T2V_MODELS   == {"Test T2V": "test/t2v"}
    assert I2I_MODELS   == {"Test I2I": "test/i2i"}


def test_load_user_models_corrupt_json():
    model_state.USER_MODELS_FILE.write_text("not json")
    before = dict(MODELS)
    model_state.load_user_models()
    assert dict(MODELS) == before


# ── save_user_models ──────────────────────────────────────────────────────────

def test_save_user_models_writes_correct_keys():
    model_state.save_user_models()
    data = json.loads(model_state.USER_MODELS_FILE.read_text())
    assert set(data.keys()) == {"t2i", "i2v", "t2v", "i2i"}


def test_save_user_models_roundtrip():
    MODELS.clear()
    MODELS.update({"My Model": "my/model-path"})
    model_state.save_user_models()
    MODELS.clear()
    model_state.load_user_models()
    assert MODELS == {"My Model": "my/model-path"}


# ── append_log ────────────────────────────────────────────────────────────────

def test_append_log_creates_file_with_timestamp():
    model_state.append_log(["model added"])
    content = model_state.MODEL_LOG_FILE.read_text()
    assert re.match(r"\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\] model added\n", content)


def test_append_log_appends_to_existing_file():
    model_state.append_log(["first line"])
    model_state.append_log(["second line"])
    lines = model_state.MODEL_LOG_FILE.read_text().splitlines()
    assert len(lines) == 2
    assert "first line" in lines[0]
    assert "second line" in lines[1]


def test_append_log_empty_list_writes_nothing():
    model_state.append_log([])
    assert model_state.MODEL_LOG_FILE.read_text() == ""
