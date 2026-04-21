import re
from unittest.mock import MagicMock, patch

import pytest

from check_models import _normalize, _normalize_key, _make_label, _slug_type, fetch_model_slugs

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


def test_slug_type_explicit_suffixes():
    assert _slug_type("wan-2-6-t2i") == "t2i"
    assert _slug_type("seedream-4-0-i2v") == "i2v"
    assert _slug_type("wan-2-6-t2v") == "t2v"
    assert _slug_type("some-model-i2i") == "i2i"


def test_slug_type_image_convention():
    assert _slug_type("wan-2-7-image") == "t2i"
    assert _slug_type("wan-2-7-image-pro") == "t2i"
    assert _slug_type("qwen-image-2-0") == "t2i"
    assert _slug_type("some-image-edit") == "i2i"
    assert _slug_type("flux-image-edit-pro") == "i2i"


def test_slug_type_unrecognized():
    assert _slug_type("kling-avatar") is None
    assert _slug_type("video-edit-pro") is None
    assert _slug_type("reference-to-video") is None


def test_make_label_t2i():
    assert _make_label("alibaba", "wan2.6-t2i") == "Alibaba — Wan2.6 T2I"


def test_make_label_i2v():
    assert _make_label("bytedance", "seedream-4.0-i2v") == "ByteDance — Seedream 4.0 I2V"


def test_make_label_unknown_provider():
    assert _make_label("openai", "model-x-t2i") == "Openai — Model X T2I"


def test_fetch_model_slugs_returns_all_slugs():
    mock_resp = MagicMock()
    mock_resp.text = SAMPLE_LLMS_TXT

    with patch("check_models.requests.get", return_value=mock_resp):
        result = fetch_model_slugs()

    assert "wan-2-6-t2i" in result.get("alibaba", [])
    assert "wan-2-6-i2v" in result.get("alibaba", [])
    # t2v and non-suffixed slugs are now included (used for removal detection)
    assert "wan-2-6-t2v" in result.get("alibaba", [])
    assert "kling-avatar" in result.get("kling", [])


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
    assert _make_label("alibaba", "wan2.6-t2i") == "Alibaba — Wan2.6 T2I"
    assert _make_label("google", "veo-3.1-i2v") == "Google — Veo 3.1 I2V"
    assert _make_label("kling", "kling-v1.5-i2v") == "Kuaishou — Kling V1.5 I2V"

from check_models import _fetch_api_path, find_model_changes


def test_fetch_api_path_extracts_path():
    mock_resp = MagicMock()
    mock_resp.text = "some content\n/wan2.6-t2i/async\nmore content"

    with patch("check_models.requests.get", return_value=mock_resp):
        result = _fetch_api_path("alibaba", "wan-2-6-t2i")

    assert result == "alibaba/wan2.6-t2i"


def test_fetch_api_path_returns_none_on_error():
    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = Exception("HTTP 404")

    with patch("check_models.requests.get", return_value=mock_resp):
        result = _fetch_api_path("alibaba", "no-such-model-t2i")

    assert result is None


def test_fetch_api_path_returns_none_when_no_path_in_content():
    mock_resp = MagicMock()
    mock_resp.text = "no async path here"

    with patch("check_models.requests.get", return_value=mock_resp):
        result = _fetch_api_path("alibaba", "wan-2-6-t2i")

    assert result is None


def test_find_new_models_returns_new_entries():
    existing_t2i = {"Alibaba — Wan 2.6 T2I": "alibaba/wan2.6-t2i"}
    existing_i2v = {}

    def fake_fetch_slugs():
        return {
            "alibaba": ["wan-2-6-t2i", "wan-2-7-t2i"],   # wan-2-6 known; wan-2-7 new
            "bytedance": ["seedream-4-0-i2v"],              # new i2v
        }

    def fake_fetch_api_path(provider, slug):
        paths = {
            ("alibaba", "wan-2-7-t2i"): "alibaba/wan2.7-t2i",
            ("bytedance", "seedream-4-0-i2v"): "bytedance/seedream-4.0-i2v",
        }
        return paths.get((provider, slug))

    with patch("check_models.fetch_model_slugs", side_effect=fake_fetch_slugs):
        with patch("check_models._fetch_api_path", side_effect=fake_fetch_api_path):
            new_t2i, _ = find_model_changes(existing_t2i, "t2i")
            new_i2v, _ = find_model_changes(existing_i2v, "i2v")

    assert len(new_t2i) == 1
    assert new_t2i[0][1] == "alibaba/wan2.7-t2i"
    assert len(new_i2v) == 1
    assert new_i2v[0][1] == "bytedance/seedream-4.0-i2v"


def test_find_new_models_skips_failed_fetch():
    existing = {}

    def fake_fetch_slugs():
        return {"alibaba": ["wan-2-7-t2i"]}

    with patch("check_models.fetch_model_slugs", side_effect=fake_fetch_slugs):
        with patch("check_models._fetch_api_path", return_value=None):
            new_t2i, _ = find_model_changes(existing, "t2i")
            new_i2v, _ = find_model_changes(existing, "i2v")

    assert new_t2i == []
    assert new_i2v == []


def test_fetch_api_path_returns_none_on_connection_error():
    with patch("check_models.requests.get", side_effect=Exception("connection refused")):
        result = _fetch_api_path("alibaba", "wan-2-6-t2i")
    assert result is None


def test_find_new_models_returns_empty_when_no_docs_models():
    with patch("check_models.fetch_model_slugs", return_value={}):
        new_t2i, removed_t2i = find_model_changes({}, "t2i")
        new_i2v, removed_i2v = find_model_changes({}, "i2v")
    assert new_t2i == []
    assert new_i2v == []
    assert removed_t2i == []
    assert removed_i2v == []


def test_find_new_models_new_entry_has_correct_label():
    existing_t2i = {}

    def fake_fetch_slugs():
        return {"alibaba": ["wan-2-7-t2i"]}

    def fake_fetch_api_path(provider, slug):
        return "alibaba/wan2.7-t2i"

    with patch("check_models.fetch_model_slugs", side_effect=fake_fetch_slugs):
        with patch("check_models._fetch_api_path", side_effect=fake_fetch_api_path):
            new_t2i, _ = find_model_changes(existing_t2i, "t2i")

    assert len(new_t2i) == 1
    assert new_t2i[0][0] == "Alibaba — Wan2.7 T2I"
    assert new_t2i[0][1] == "alibaba/wan2.7-t2i"


def test_find_model_changes_detects_removed_t2i():
    existing_t2i = {
        "Alibaba — Wan 2.6 T2I": "alibaba/wan2.6-t2i",
        "Alibaba — Old Model T2I": "alibaba/old-model-t2i",  # not in docs
    }

    def fake_fetch_slugs():
        return {"alibaba": ["wan-2-6-t2i"]}  # only wan2.6 present

    with patch("check_models.fetch_model_slugs", side_effect=fake_fetch_slugs):
        with patch("check_models._fetch_api_path", return_value=None):
            _, removed_t2i = find_model_changes(existing_t2i, "t2i")
            _, removed_i2v = find_model_changes({}, "i2v")

    assert len(removed_t2i) == 1
    assert removed_t2i[0] == ("Alibaba — Old Model T2I", "alibaba/old-model-t2i")
    assert removed_i2v == []


def test_find_model_changes_no_false_positive_for_non_suffixed_models():
    """Models without a -t2i suffix (e.g. qwen-image) must not be flagged as removed
    when they appear anywhere in the docs index."""
    existing_t2i = {
        "Alibaba — Qwen Image": "alibaba/qwen-image",
        "Alibaba — Wan 2.6 T2I": "alibaba/wan2.6-t2i",
    }

    def fake_fetch_slugs():
        # qwen-image has no -t2i suffix but IS in the docs
        return {"alibaba": ["qwen-image", "wan-2-6-t2i"]}

    with patch("check_models.fetch_model_slugs", side_effect=fake_fetch_slugs):
        with patch("check_models._fetch_api_path", return_value=None):
            _, removed_t2i = find_model_changes(existing_t2i, "t2i")

    assert removed_t2i == []


def test_find_model_changes_no_removed_when_all_present():
    existing_t2i = {"Alibaba — Wan 2.6 T2I": "alibaba/wan2.6-t2i"}

    def fake_fetch_slugs():
        return {"alibaba": ["wan-2-6-t2i"]}

    with patch("check_models.fetch_model_slugs", side_effect=fake_fetch_slugs):
        with patch("check_models._fetch_api_path", return_value=None):
            _, removed_t2i = find_model_changes(existing_t2i, "t2i")
            _, removed_i2v = find_model_changes({}, "i2v")

    assert removed_t2i == []
    assert removed_i2v == []
