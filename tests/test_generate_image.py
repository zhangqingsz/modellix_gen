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
