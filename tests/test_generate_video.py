import base64
from unittest.mock import MagicMock, patch

import pytest

from generate_video import _encode_image, submit_video_task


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
    assert payload["image"][0]["data"].startswith("data:image/jpeg;base64,")


def test_submit_video_task_raises_on_http_error(tmp_path):
    img_file = tmp_path / "test.jpg"
    img_file.write_bytes(b"\xff\xd8\xff")

    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = Exception("HTTP 401")

    with patch("generate_video.requests.post", return_value=mock_resp):
        with pytest.raises(Exception, match="HTTP 401"):
            submit_video_task(str(img_file), "prompt")
    mock_resp.raise_for_status.assert_called_once()
