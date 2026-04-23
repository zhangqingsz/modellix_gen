import base64
from unittest.mock import MagicMock, patch

import pytest

from generate_video import _encode_image, submit_video_task, poll_video_result, generate_video
from models import DEFAULT_VIDEO_MODEL


# ── _encode_image ─────────────────────────────────────────────────────────────

def test_encode_image_jpeg_returns_data_uri(tmp_path):
    img_file = tmp_path / "test.jpg"
    img_file.write_bytes(b"\xff\xd8\xff")
    result = _encode_image(str(img_file))
    assert result.startswith("data:image/jpeg;base64,")
    encoded_part = result.split(",", 1)[1]
    assert base64.b64decode(encoded_part) == b"\xff\xd8\xff"


def test_encode_image_png_returns_data_uri(tmp_path):
    img_file = tmp_path / "test.png"
    img_file.write_bytes(b"\x89PNG")
    result = _encode_image(str(img_file))
    assert result.startswith("data:image/png;base64,")


# ── submit_video_task ─────────────────────────────────────────────────────────

def test_submit_video_task_returns_task_id(tmp_path):
    img_file = tmp_path / "test.jpg"
    img_file.write_bytes(b"\xff\xd8\xff")

    mock_resp = MagicMock()
    mock_resp.json.return_value = {"data": {"task_id": "task-abc-123"}}

    with patch("generate_video.requests.post", return_value=mock_resp) as mock_post:
        task_id = submit_video_task(str(img_file), "a dog running", duration=5, resolution="720p")

    assert task_id == "task-abc-123"
    _, kwargs = mock_post.call_args
    payload = kwargs["json"]
    assert payload["prompt"] == "a dog running"
    assert payload["duration"] == 5
    assert payload["resolution"] == "720p"
    assert payload["image"][0]["role"] == "first_frame"
    assert payload["image"][0]["url"].startswith("data:image/jpeg;base64,")


def test_submit_video_task_raises_on_http_error(tmp_path):
    img_file = tmp_path / "test.jpg"
    img_file.write_bytes(b"\xff\xd8\xff")

    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = Exception("HTTP 401")

    with patch("generate_video.requests.post", return_value=mock_resp):
        with pytest.raises(Exception, match="HTTP 401"):
            submit_video_task(str(img_file), "prompt")
    mock_resp.raise_for_status.assert_called_once()


# ── poll_video_result ─────────────────────────────────────────────────────────

def test_poll_video_result_returns_url_on_success():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "data": {
            "status": "success",
            "result": {"resources": [{"url": "https://cdn.example.com/video.mp4"}]},
        }
    }
    with patch("generate_video.requests.get", return_value=mock_resp):
        with patch("generate_video.time.sleep"):
            url = poll_video_result("task-abc-123")
    assert url == "https://cdn.example.com/video.mp4"
    mock_resp.raise_for_status.assert_called_once()


def test_poll_video_result_raises_on_failed():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "data": {"status": "failed", "error": "quota exceeded"}
    }
    with patch("generate_video.requests.get", return_value=mock_resp):
        with patch("generate_video.time.sleep"):
            with pytest.raises(RuntimeError, match="quota exceeded"):
                poll_video_result("task-abc-123")


def test_poll_video_result_raises_on_timeout():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"data": {"status": "processing"}}
    with patch("generate_video.requests.get", return_value=mock_resp):
        with patch("generate_video.time.sleep"):
            with pytest.raises(TimeoutError):
                poll_video_result("task-abc-123", poll_interval=1, timeout=2)


# ── generate_video ────────────────────────────────────────────────────────────

def test_generate_video_combines_submit_and_poll(tmp_path):
    img_file = tmp_path / "test.jpg"
    img_file.write_bytes(b"\xff\xd8\xff")

    with patch("generate_video.submit_video_task", return_value="task-xyz") as mock_submit:
        with patch("generate_video.poll_video_result", return_value="https://cdn.example.com/out.mp4") as mock_poll:
            url = generate_video(str(img_file), "a dog running", duration=7, resolution="480p")

    mock_submit.assert_called_once_with(str(img_file), "a dog running", DEFAULT_VIDEO_MODEL, 7, "480p", None)
    mock_poll.assert_called_once_with("task-xyz", cancel_event=None)
    assert url == "https://cdn.example.com/out.mp4"


def test_poll_video_result_raises_interrupted_when_cancelled():
    import threading
    cancel = threading.Event()
    cancel.set()

    mock_resp = MagicMock()
    mock_resp.json.return_value = {"data": {"status": "processing"}}
    mock_resp.raise_for_status = MagicMock()

    with patch("generate_video.requests.get", return_value=mock_resp):
        with pytest.raises(InterruptedError, match="Cancelled"):
            poll_video_result("task-123", cancel_event=cancel)


def test_poll_video_result_continues_when_not_cancelled():
    import threading
    cancel = threading.Event()  # not set

    resp1 = MagicMock()
    resp1.json.return_value = {"data": {"status": "processing"}}
    resp1.raise_for_status = MagicMock()

    resp2 = MagicMock()
    resp2.json.return_value = {
        "data": {"status": "success",
                 "result": {"resources": [{"url": "https://example.com/vid.mp4"}]}}
    }
    resp2.raise_for_status = MagicMock()

    with patch("generate_video.requests.get", side_effect=[resp1, resp2]):
        with patch("generate_video.time.sleep"):
            url = poll_video_result("task-123", cancel_event=cancel)

    assert url == "https://example.com/vid.mp4"
