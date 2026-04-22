"""
Modellix Image-to-Image Generator
API docs: https://docs.modellix.ai
"""

import base64
import mimetypes
import time

import logging
import requests

from api_error import raise_for_status, task_failure_message

_log = logging.getLogger(__name__)
from models import I2I_MODELS

API_BASE = "https://api.modellix.ai/api/v1"
from config import get_api_key


def _encode_image(image_path: str) -> str:
    """Read image file and return a base64 data URI string."""
    mime_type, _ = mimetypes.guess_type(image_path)
    if mime_type is None:
        mime_type = "image/jpeg"
    with open(image_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime_type};base64,{data}"


def _build_i2i_payload(provider: str, image_data_uri: str, prompt: str) -> dict:
    """Build the correct payload for each provider's I2I API."""
    if provider == "minimax":
        # MiniMax uses a different field name and expects an array
        return {"prompt": prompt, "subject_reference_images": [image_data_uri]}
    elif provider == "bytedance":
        # ByteDance expects image as an array
        return {"prompt": prompt, "image": [image_data_uri]}
    else:
        # Kling (and others) expect image as a plain string
        return {"prompt": prompt, "image": image_data_uri}


def submit_i2i_task(image_path: str, prompt: str, model_label: str) -> str:
    """Submit an image-to-image task. Returns task_id."""
    model_path = I2I_MODELS[model_label]
    provider = model_path.split("/")[0]
    url = f"{API_BASE}/{model_path}/async"
    headers = {
        "Authorization": f"Bearer {get_api_key()}",
        "Content-Type": "application/json",
    }
    payload = _build_i2i_payload(provider, _encode_image(image_path), prompt)
    try:
        response = requests.post(url, json=payload, headers=headers)
    except requests.exceptions.ConnectionError:
        raise RuntimeError("Could not connect to Modellix. Check your internet connection.")
    raise_for_status(response)
    return response.json()["data"]["task_id"]


def poll_i2i_result(task_id: str, poll_interval: int = 3, timeout: int = 300,
                    cancel_event=None) -> list[str]:
    """Poll task result until complete. Returns list of image URLs."""
    url = f"{API_BASE}/tasks/{task_id}"
    headers = {"Authorization": f"Bearer {get_api_key()}"}
    elapsed = 0
    while elapsed < timeout:
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("Cancelled")
        try:
            response = requests.get(url, headers=headers)
        except requests.exceptions.ConnectionError:
            raise RuntimeError("Could not connect to Modellix. Check your internet connection.")
        raise_for_status(response)
        data = response.json()
        status = data["data"]["status"]
        if status == "success":
            result = data["data"]["result"]
            resources = result.get("resources", [])
            urls = [r["url"] for r in resources if "url" in r]
            if not urls and "url" in result:
                urls = [result["url"]]
            if not urls and "images" in result:
                urls = result["images"]
            return urls
        if status == "failed":
            raise RuntimeError(task_failure_message(data["data"]))
        time.sleep(poll_interval)
        elapsed += poll_interval
    raise TimeoutError(f"Task did not complete within {timeout} seconds")


def generate_i2i(image_path: str, prompt: str, model_label: str,
                 cancel_event=None) -> list[str]:
    """Generate image(s) from an input image and prompt. Returns image URLs."""
    _log.debug("Generating I2I with model '%s', image=%s: %s", model_label, image_path, prompt)
    task_id = submit_i2i_task(image_path, prompt, model_label)
    return poll_i2i_result(task_id, cancel_event=cancel_event)
