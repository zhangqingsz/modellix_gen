import re
from unittest.mock import MagicMock, patch

import pytest

from check_models import _normalize, _normalize_key, _make_label, fetch_model_slugs

SAMPLE_LLMS_TXT = """\
https://docs.modellix.ai/alibaba/wan-2-6-t2i.md
https://docs.modellix.ai/alibaba/wan-2-6-t2v.md
https://docs.modellix.ai/alibaba/wan-2-6-i2v.md
https://docs.modellix.ai/bytedance/seedream-4-0-t2i.md
https://docs.modellix.ai/google/veo-3-1-i2v.md
https://docs.modellix.ai/kling/kling-avatar.md
"""


def test_normalize_makes_slug_and_api_path_equal():
    assert _normalize("wan-2-6-t2i") == _normalize("wan2.6-t2i")
    assert _normalize("seedream-4-0-t2i") == _normalize("seedream-4.0-t2i")
    assert _normalize("kling-v1-5-i2v") == _normalize("kling-v1.5-i2v")


def test_normalize_key():
    assert _normalize_key("alibaba/wan2.6-t2i") == "alibaba/wan26t2i"
    assert _normalize_key("alibaba/wan-2-6-t2i") == "alibaba/wan26t2i"


def test_make_label_t2i():
    assert _make_label("alibaba", "wan2.6-t2i") == "Alibaba \u2014 Wan2.6 T2I"


def test_make_label_i2v():
    assert _make_label("bytedance", "seedream-4.0-i2v") == "ByteDance \u2014 Seedream 4.0 I2V"


def test_make_label_unknown_provider():
    assert _make_label("openai", "model-x-t2i") == "Openai \u2014 Model X T2I"


def test_fetch_model_slugs_filters_t2i_and_i2v():
    mock_resp = MagicMock()
    mock_resp.text = SAMPLE_LLMS_TXT

    with patch("check_models.requests.get", return_value=mock_resp):
        result = fetch_model_slugs()

    assert "wan-2-6-t2i" in result.get("alibaba", [])
    assert "wan-2-6-i2v" in result.get("alibaba", [])
    # t2v and non-t2i/i2v excluded
    assert "wan-2-6-t2v" not in result.get("alibaba", [])
    assert "kling-avatar" not in result.get("kling", [])


def test_fetch_model_slugs_raises_on_http_error():
    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = Exception("HTTP 500")

    with patch("check_models.requests.get", return_value=mock_resp):
        with pytest.raises(Exception, match="HTTP 500"):
            fetch_model_slugs()


def test_fetch_model_slugs_includes_google_i2v():
    mock_resp = MagicMock()
    mock_resp.text = SAMPLE_LLMS_TXT

    with patch("check_models.requests.get", return_value=mock_resp):
        result = fetch_model_slugs()

    assert "veo-3-1-i2v" in result.get("google", [])


def test_fetch_model_slugs_raises_on_connection_error():
    with patch("check_models.requests.get", side_effect=Exception("connection refused")):
        with pytest.raises(Exception, match="connection refused"):
            fetch_model_slugs()


def test_make_label_uses_api_path_format():
    # _make_label receives the model part of an API path, which uses dots for versions
    # e.g. "wan2.6-t2i" (not the raw slug "wan-2-6-t2i")
    assert _make_label("alibaba", "wan2.6-t2i") == "Alibaba \u2014 Wan2.6 T2I"
    assert _make_label("google", "veo-3.1-i2v") == "Google \u2014 Veo 3.1 I2V"
    assert _make_label("kling", "kling-v1.5-i2v") == "Kuaishou \u2014 Kling V1.5 I2V"
