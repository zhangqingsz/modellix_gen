"""
Modellix Image-to-Image Generator
API docs: https://docs.modellix.ai
"""

import base64
import mimetypes
import time

import requests

from models import I2I_MODELS

API_BASE = "https://api.modellix.ai/api/v1"
API_KEY = "mdlx-omML0Nh2xVlP7xnQYOIgDAbfXzyhy9kOZSQuPqcoZdyTldaG"


def _encode_image(image_path: str) -> str:
    """Read image file and return a base64 data URI string."""
    mime_type, _ = mimetypes.guess_type(image_path)
    if mime_type is None:
        mime_type = "image/jpeg"
    with open(image_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime_type};base64,{data}"


def submit_i2i_task(image_path: str, prompt: str, model_label: str) -> str:
    """Submit an image-to-image task. Returns task_id."""
    model_path = I2I_MODELS[model_label]
    url = f"{API_BASE}/{model_path}/async"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {"prompt": prompt, "image": _encode_image(image_path)}
    response = requests.post(url, json=payload, headers=headers)
    response.raise_for_status()
    task_id = response.json()["data"]["task_id"]
    print(f"I2I task submitted: {task_id}")
    return task_id


def poll_i2i_result(task_id: str, poll_interval: int = 3, timeout: int = 300) -> list[str]:
    """Poll task result until complete. Returns list of image URLs."""
    url = f"{API_BASE}/tasks/{task_id}"
    headers = {"Authorization": f"Bearer {API_KEY}"}
    elapsed = 0
    while elapsed < timeout:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        data = response.json()
        status = data["data"]["status"]
        print(f"I2I status: {status} ({elapsed}s elapsed)")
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
            raise RuntimeError(f"Task failed: {data['data'].get('error', 'Unknown error')}")
        time.sleep(poll_interval)
        elapsed += poll_interval
    raise TimeoutError(f"Task did not complete within {timeout} seconds")


def generate_i2i(image_path: str, prompt: str, model_label: str) -> list[str]:
    """Generate image(s) from an input image and prompt. Returns image URLs."""
    print(f"Generating I2I with model '{model_label}'...")
    print(f"Image: {image_path}")
    print(f"Prompt: {prompt}\n")
    task_id = submit_i2i_task(image_path, prompt, model_label)
    return poll_i2i_result(task_id)
