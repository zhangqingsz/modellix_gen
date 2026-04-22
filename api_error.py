import requests


def raise_for_status(response: requests.Response) -> None:
    try:
        response.raise_for_status()
    except requests.exceptions.HTTPError as e:
        code = e.response.status_code if e.response is not None else None
        if code == 401:
            raise RuntimeError(
                "Invalid API key — click '🔑 Change API Key' in the footer."
            ) from None
        if code == 403:
            raise RuntimeError(
                "Access denied. Your API key may not have permission for this model."
            ) from None
        if code == 429:
            raise RuntimeError(
                "Rate limit reached. Please wait a moment and try again."
            ) from None
        if code is not None and code >= 500:
            raise RuntimeError(
                f"Modellix server error ({code}). Please try again later."
            ) from None
        raise RuntimeError(str(e)) from None


def task_failure_message(task_data: dict) -> str:
    error = task_data.get("error")
    if isinstance(error, dict):
        msg = error.get("message") or error.get("msg") or error.get("code") or str(error)
    elif error:
        msg = str(error)
    else:
        msg = ""
    return f"Generation failed: {msg}" if msg else "Generation failed (no details provided)."
