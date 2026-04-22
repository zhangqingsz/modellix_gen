"""
Modellix Video Generator — Image-to-Video
API docs: https://docs.modellix.ai
"""

import base64
import mimetypes
import time

import logging
import requests

from api_error import raise_for_status, task_failure_message

_log = logging.getLogger(__name__)
from models import VIDEO_MODELS, DEFAULT_VIDEO_MODEL, T2V_MODELS, DEFAULT_T2V_MODEL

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


def submit_video_task(
    image_path: str,
    prompt: str,
    model_label: str = DEFAULT_VIDEO_MODEL,
    duration: int = 5,
    resolution: str = "720p",
) -> str:
    """Submit an image-to-video task. Returns task_id."""
    model_path = VIDEO_MODELS[model_label]
    url = f"{API_BASE}/{model_path}/async"
    headers = {
        "Authorization": f"Bearer {get_api_key()}",
        "Content-Type": "application/json",
    }
    payload = {
        "prompt": prompt,
        "image": [{"url": _encode_image(image_path), "role": "first_frame"}],
        "duration": duration,
        "resolution": resolution,
    }
    try:
        response = requests.post(url, json=payload, headers=headers)
    except requests.exceptions.ConnectionError:
        raise RuntimeError("Could not connect to Modellix. Check your internet connection.")
    raise_for_status(response)
    return response.json()["data"]["task_id"]


def poll_video_result(task_id: str, poll_interval: int = 3, timeout: int = 300,
                      cancel_event=None) -> str:
    """Poll task result until complete. Returns video URL."""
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
            if urls:
                return urls[0]
            if "url" in result:
                return result["url"]
            raise RuntimeError("No video URL found in result")
        if status == "failed":
            raise RuntimeError(task_failure_message(data["data"]))
        time.sleep(poll_interval)
        elapsed += poll_interval
    raise TimeoutError(f"Task did not complete within {timeout} seconds")


def submit_t2v_task(
    prompt: str,
    model_label: str = DEFAULT_T2V_MODEL,
    duration: int = 5,
    resolution: str = "720p",
) -> str:
    """Submit a text-to-video task. Returns task_id."""
    model_path = T2V_MODELS[model_label]
    url = f"{API_BASE}/{model_path}/async"
    headers = {
        "Authorization": f"Bearer {get_api_key()}",
        "Content-Type": "application/json",
    }
    payload = {"prompt": prompt, "duration": duration, "resolution": resolution}
    try:
        response = requests.post(url, json=payload, headers=headers)
    except requests.exceptions.ConnectionError:
        raise RuntimeError("Could not connect to Modellix. Check your internet connection.")
    raise_for_status(response)
    return response.json()["data"]["task_id"]


def generate_t2v(
    prompt: str,
    model_label: str = DEFAULT_T2V_MODEL,
    duration: int = 5,
    resolution: str = "720p",
    cancel_event=None,
) -> str:
    """Generate a video from a text prompt. Returns video URL."""
    _log.debug("Generating T2V with model '%s': %s", model_label, prompt)
    task_id = submit_t2v_task(prompt, model_label, duration, resolution)
    return poll_video_result(task_id, cancel_event=cancel_event)


def generate_video(
    image_path: str,
    prompt: str,
    model_label: str = DEFAULT_VIDEO_MODEL,
    duration: int = 5,
    resolution: str = "720p",
    cancel_event=None,
) -> str:
    """Generate a video from an image and prompt. Returns video URL."""
    _log.debug("Generating I2V with model '%s', image=%s: %s", model_label, image_path, prompt)
    task_id = submit_video_task(image_path, prompt, model_label, duration, resolution)
    return poll_video_result(task_id, cancel_event=cancel_event)
