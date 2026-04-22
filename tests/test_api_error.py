from unittest.mock import MagicMock

import pytest
import requests

import api_error


def _make_http_error(status_code: int):
    mock_response = MagicMock()
    mock_response.status_code = status_code
    err = requests.exceptions.HTTPError(response=mock_response)
    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = err
    return mock_resp


def _make_ok_response():
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    return mock_resp


# ── raise_for_status ──────────────────────────────────────────────────────────

def test_raise_for_status_ok_does_not_raise():
    api_error.raise_for_status(_make_ok_response())


def test_raise_for_status_401_mentions_api_key():
    with pytest.raises(RuntimeError, match="API key"):
        api_error.raise_for_status(_make_http_error(401))


def test_raise_for_status_403_mentions_permission():
    with pytest.raises(RuntimeError, match="permission"):
        api_error.raise_for_status(_make_http_error(403))


def test_raise_for_status_429_mentions_rate_limit():
    with pytest.raises(RuntimeError, match="[Rr]ate limit"):
        api_error.raise_for_status(_make_http_error(429))


def test_raise_for_status_500_mentions_server_error():
    with pytest.raises(RuntimeError, match="server error"):
        api_error.raise_for_status(_make_http_error(500))


def test_raise_for_status_503_mentions_server_error():
    with pytest.raises(RuntimeError, match="server error"):
        api_error.raise_for_status(_make_http_error(503))


# ── task_failure_message ──────────────────────────────────────────────────────

def test_task_failure_message_string_error():
    msg = api_error.task_failure_message({"error": "quota exceeded"})
    assert "quota exceeded" in msg


def test_task_failure_message_dict_error_with_message_key():
    msg = api_error.task_failure_message({"error": {"message": "out of credits"}})
    assert "out of credits" in msg


def test_task_failure_message_dict_error_with_code_key():
    msg = api_error.task_failure_message({"error": {"code": "INVALID_INPUT"}})
    assert "INVALID_INPUT" in msg


def test_task_failure_message_no_error_field():
    msg = api_error.task_failure_message({})
    assert msg  # not empty
