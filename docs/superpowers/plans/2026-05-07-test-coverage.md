# Test Coverage: generate_image, generate_i2i, model_state Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add 36 unit tests across three new test files to reach full coverage parity for `generate_image.py`, `generate_i2i.py`, and `model_state.py`.

**Architecture:** Three independent test files. `test_generate_image.py` and `test_generate_i2i.py` follow the `test_generate_video.py` pattern: mock `requests` at the module boundary, patch `time.sleep` to keep tests fast, use `threading.Event` for cancellation. `test_model_state.py` uses an `autouse` fixture to save/restore global dicts and redirect file paths per test.

**Tech Stack:** Python 3.11+, pytest, unittest.mock

---

### Task 1: tests/test_generate_image.py

**Files:**
- Create: `tests/test_generate_image.py`

- [ ] **Step 1: Write the test file**

Create `tests/test_generate_image.py` with the following content:

```python
import threading
from unittest.mock import MagicMock, patch

import pytest
from requests.exceptions import ConnectionError as ReqConnError

from generate_image import submit_task, poll_result, generate_image

_MODEL = "Alibaba — Qwen Image"  # maps to "alibaba/qwen-image"


# ── submit_task ───────────────────────────────────────────────────────────────

def test_submit_task_returns_task_id():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"data": {"task_id": "task-t2i-001"}}
    with patch("generate_image.requests.post", return_value=mock_resp) as mock_post:
        task_id = submit_task("a red apple", _MODEL)
    assert task_id == "task-t2i-001"
    _, kwargs = mock_post.call_args
    assert kwargs["json"]["prompt"] == "a red apple"


def test_submit_task_includes_negative_prompt():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"data": {"task_id": "task-t2i-002"}}
    with patch("generate_image.requests.post", return_value=mock_resp) as mock_post:
        submit_task("a red apple", _MODEL, negative_prompt="blurry")
    _, kwargs = mock_post.call_args
    assert kwargs["json"]["negative_prompt"] == "blurry"


def test_submit_task_raises_on_http_error():
    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = Exception("HTTP 401")
    with patch("generate_image.requests.post", return_value=mock_resp):
        with pytest.raises(Exception, match="HTTP 401"):
            submit_task("a red apple", _MODEL)


def test_submit_task_raises_on_connection_error():
    with patch("generate_image.requests.post", side_effect=ReqConnError()):
        with pytest.raises(RuntimeError, match="connect"):
            submit_task("a red apple", _MODEL)


# ── poll_result ───────────────────────────────────────────────────────────────

def test_poll_result_returns_result_on_success():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "data": {
            "status": "success",
            "result": {"resources": [{"url": "https://cdn.example.com/img.jpg"}]},
        }
    }
    with patch("generate_image.requests.get", return_value=mock_resp):
        with patch("generate_image.time.sleep"):
            result = poll_result("task-001")
    assert result == {"resources": [{"url": "https://cdn.example.com/img.jpg"}]}


def test_poll_result_raises_on_failed():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "data": {"status": "failed", "error": "quota exceeded"}
    }
    with patch("generate_image.requests.get", return_value=mock_resp):
        with patch("generate_image.time.sleep"):
            with pytest.raises(RuntimeError, match="quota exceeded"):
                poll_result("task-001")


def test_poll_result_raises_on_timeout():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"data": {"status": "processing"}}
    with patch("generate_image.requests.get", return_value=mock_resp):
        with patch("generate_image.time.sleep"):
            with pytest.raises(TimeoutError):
                poll_result("task-001", poll_interval=1, timeout=2)


def test_poll_result_raises_interrupted_when_cancelled():
    cancel = threading.Event()
    cancel.set()
    with patch("generate_image.requests.get"):
        with pytest.raises(InterruptedError, match="Cancelled"):
            poll_result("task-001", cancel_event=cancel)


# ── generate_image ────────────────────────────────────────────────────────────

def test_generate_image_extracts_url_from_resources():
    with patch("generate_image.submit_task", return_value="task-xyz"):
        with patch("generate_image.poll_result", return_value={
            "resources": [{"url": "https://cdn.example.com/img.jpg"}]
        }):
            urls = generate_image("a cat", _MODEL)
    assert urls == ["https://cdn.example.com/img.jpg"]


def test_generate_image_falls_back_to_result_url():
    with patch("generate_image.submit_task", return_value="task-xyz"):
        with patch("generate_image.poll_result", return_value={
            "resources": [], "url": "https://cdn.example.com/img.jpg"
        }):
            urls = generate_image("a cat", _MODEL)
    assert urls == ["https://cdn.example.com/img.jpg"]


def test_generate_image_falls_back_to_images_list():
    with patch("generate_image.submit_task", return_value="task-xyz"):
        with patch("generate_image.poll_result", return_value={
            "resources": [],
            "images": ["https://cdn.example.com/img1.jpg", "https://cdn.example.com/img2.jpg"],
        }):
            urls = generate_image("a cat", _MODEL)
    assert urls == ["https://cdn.example.com/img1.jpg", "https://cdn.example.com/img2.jpg"]
```

- [ ] **Step 2: Run the tests**

```bash
pytest tests/test_generate_image.py -v
```

Expected: `11 passed`

- [ ] **Step 3: Commit**

```bash
git add tests/test_generate_image.py
git commit -m "test: add tests for generate_image.py"
```

---

### Task 2: tests/test_generate_i2i.py

**Files:**
- Create: `tests/test_generate_i2i.py`

- [ ] **Step 1: Write the test file**

Create `tests/test_generate_i2i.py` with the following content:

```python
import base64
import threading
from unittest.mock import MagicMock, patch

import pytest
from requests.exceptions import ConnectionError as ReqConnError

from generate_i2i import (
    _encode_image, _build_i2i_payload,
    submit_i2i_task, poll_i2i_result, generate_i2i,
)

_MINIMAX_MODEL  = "MiniMax — Image-01 I2I"      # maps to "minimax/minimax-image-01-i2i"
_BYTEDANCE_MODEL = "ByteDance — Seedream 4.5 I2I" # maps to "bytedance/seedream-4.5-i2i"
_KLING_MODEL    = "Kuaishou — Kling V2 I2I"      # maps to "kling/kling-v2-i2i"


# ── _encode_image ─────────────────────────────────────────────────────────────

def test_encode_image_jpeg_returns_data_uri(tmp_path):
    img = tmp_path / "test.jpg"
    img.write_bytes(b"\xff\xd8\xff")
    result = _encode_image(str(img))
    assert result.startswith("data:image/jpeg;base64,")
    assert base64.b64decode(result.split(",", 1)[1]) == b"\xff\xd8\xff"


def test_encode_image_png_returns_data_uri(tmp_path):
    img = tmp_path / "test.png"
    img.write_bytes(b"\x89PNG")
    result = _encode_image(str(img))
    assert result.startswith("data:image/png;base64,")


# ── _build_i2i_payload ────────────────────────────────────────────────────────

def test_build_i2i_payload_minimax():
    payload = _build_i2i_payload("minimax", "data:image/jpeg;base64,abc", "a cat")
    assert isinstance(payload["subject_reference_images"], list)
    assert payload["subject_reference_images"][0] == "data:image/jpeg;base64,abc"


def test_build_i2i_payload_bytedance():
    payload = _build_i2i_payload("bytedance", "data:image/jpeg;base64,abc", "a cat")
    assert isinstance(payload["image"], list)
    assert payload["image"][0] == "data:image/jpeg;base64,abc"


def test_build_i2i_payload_other_provider():
    payload = _build_i2i_payload("kling", "data:image/jpeg;base64,abc", "a cat")
    assert payload["image"] == "data:image/jpeg;base64,abc"
    assert not isinstance(payload["image"], list)


def test_build_i2i_payload_includes_negative_prompt():
    payload = _build_i2i_payload("kling", "data:image/jpeg;base64,abc", "a cat",
                                  negative_prompt="blurry")
    assert payload["negative_prompt"] == "blurry"


def test_build_i2i_payload_excludes_negative_prompt_when_none():
    payload = _build_i2i_payload("kling", "data:image/jpeg;base64,abc", "a cat")
    assert "negative_prompt" not in payload


# ── submit_i2i_task ───────────────────────────────────────────────────────────

def test_submit_i2i_task_returns_task_id(tmp_path):
    img = tmp_path / "test.jpg"
    img.write_bytes(b"\xff\xd8\xff")
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"data": {"task_id": "task-i2i-001"}}
    with patch("generate_i2i.requests.post", return_value=mock_resp):
        task_id = submit_i2i_task(str(img), "a dog", _KLING_MODEL)
    assert task_id == "task-i2i-001"


def test_submit_i2i_task_raises_on_http_error(tmp_path):
    img = tmp_path / "test.jpg"
    img.write_bytes(b"\xff\xd8\xff")
    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = Exception("HTTP 403")
    with patch("generate_i2i.requests.post", return_value=mock_resp):
        with pytest.raises(Exception, match="HTTP 403"):
            submit_i2i_task(str(img), "a dog", _KLING_MODEL)


def test_submit_i2i_task_raises_on_connection_error(tmp_path):
    img = tmp_path / "test.jpg"
    img.write_bytes(b"\xff\xd8\xff")
    with patch("generate_i2i.requests.post", side_effect=ReqConnError()):
        with pytest.raises(RuntimeError, match="connect"):
            submit_i2i_task(str(img), "a dog", _KLING_MODEL)


# ── poll_i2i_result ───────────────────────────────────────────────────────────

def test_poll_i2i_result_returns_url_from_resources():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "data": {
            "status": "success",
            "result": {"resources": [{"url": "https://cdn.example.com/i2i.jpg"}]},
        }
    }
    with patch("generate_i2i.requests.get", return_value=mock_resp):
        with patch("generate_i2i.time.sleep"):
            urls = poll_i2i_result("task-001")
    assert urls == ["https://cdn.example.com/i2i.jpg"]


def test_poll_i2i_result_falls_back_to_result_url():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "data": {
            "status": "success",
            "result": {"resources": [], "url": "https://cdn.example.com/i2i.jpg"},
        }
    }
    with patch("generate_i2i.requests.get", return_value=mock_resp):
        with patch("generate_i2i.time.sleep"):
            urls = poll_i2i_result("task-001")
    assert urls == ["https://cdn.example.com/i2i.jpg"]


def test_poll_i2i_result_falls_back_to_images_list():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "data": {
            "status": "success",
            "result": {
                "resources": [],
                "images": ["https://cdn.example.com/a.jpg", "https://cdn.example.com/b.jpg"],
            },
        }
    }
    with patch("generate_i2i.requests.get", return_value=mock_resp):
        with patch("generate_i2i.time.sleep"):
            urls = poll_i2i_result("task-001")
    assert urls == ["https://cdn.example.com/a.jpg", "https://cdn.example.com/b.jpg"]


def test_poll_i2i_result_raises_on_failed():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "data": {"status": "failed", "error": "out of credits"}
    }
    with patch("generate_i2i.requests.get", return_value=mock_resp):
        with patch("generate_i2i.time.sleep"):
            with pytest.raises(RuntimeError, match="out of credits"):
                poll_i2i_result("task-001")


def test_poll_i2i_result_raises_on_timeout():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"data": {"status": "processing"}}
    with patch("generate_i2i.requests.get", return_value=mock_resp):
        with patch("generate_i2i.time.sleep"):
            with pytest.raises(TimeoutError):
                poll_i2i_result("task-001", poll_interval=1, timeout=2)


def test_poll_i2i_result_raises_interrupted_when_cancelled():
    cancel = threading.Event()
    cancel.set()
    with patch("generate_i2i.requests.get"):
        with pytest.raises(InterruptedError, match="Cancelled"):
            poll_i2i_result("task-001", cancel_event=cancel)


# ── generate_i2i ──────────────────────────────────────────────────────────────

def test_generate_i2i_combines_submit_and_poll(tmp_path):
    img = tmp_path / "test.jpg"
    img.write_bytes(b"\xff\xd8\xff")
    with patch("generate_i2i.submit_i2i_task", return_value="task-xyz") as mock_sub:
        with patch("generate_i2i.poll_i2i_result",
                   return_value=["https://cdn.example.com/out.jpg"]) as mock_poll:
            urls = generate_i2i(str(img), "a cat", _KLING_MODEL)
    mock_sub.assert_called_once_with(str(img), "a cat", _KLING_MODEL, None)
    mock_poll.assert_called_once_with("task-xyz", cancel_event=None)
    assert urls == ["https://cdn.example.com/out.jpg"]
```

- [ ] **Step 2: Run the tests**

```bash
pytest tests/test_generate_i2i.py -v
```

Expected: `17 passed`

- [ ] **Step 3: Commit**

```bash
git add tests/test_generate_i2i.py
git commit -m "test: add tests for generate_i2i.py"
```

---

### Task 3: tests/test_model_state.py

**Files:**
- Create: `tests/test_model_state.py`

- [ ] **Step 1: Write the test file**

Create `tests/test_model_state.py` with the following content:

```python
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
    assert MODELS      == {"Test T2I": "test/t2i"}
    assert VIDEO_MODELS == {"Test I2V": "test/i2v"}
    assert T2V_MODELS  == {"Test T2V": "test/t2v"}
    assert I2I_MODELS  == {"Test I2I": "test/i2i"}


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
```

- [ ] **Step 2: Run the tests**

```bash
pytest tests/test_model_state.py -v
```

Expected: `8 passed`

- [ ] **Step 3: Commit**

```bash
git add tests/test_model_state.py
git commit -m "test: add tests for model_state.py"
```

---

### Task 4: Final verification

**Files:** none

- [ ] **Step 1: Run the full test suite**

```bash
pytest -v
```

Expected: `104 passed, 0 failed` in under 0.3s

- [ ] **Step 2: Done**

No additional commit needed. The three task commits above are sufficient.
