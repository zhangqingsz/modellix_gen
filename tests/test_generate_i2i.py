import base64
import threading
from unittest.mock import MagicMock, patch

import pytest
from requests.exceptions import ConnectionError as ReqConnError

from generate_i2i import (
    _encode_image, _build_i2i_payload,
    submit_i2i_task, poll_i2i_result, generate_i2i,
)

_MINIMAX_MODEL   = "MiniMax — Image-01 I2I"       # maps to "minimax/minimax-image-01-i2i"
_BYTEDANCE_MODEL = "ByteDance — Seedream 4.5 I2I"  # maps to "bytedance/seedream-4.5-i2i"
_KLING_MODEL     = "Kuaishou — Kling V2 I2I"       # maps to "kling/kling-v2-i2i"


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
