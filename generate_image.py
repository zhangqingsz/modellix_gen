"""
Modellix Image Generator
Uses Modellix API to generate images from text prompts.
API docs: https://docs.modellix.ai
"""

import logging
import time
import requests

from api_error import raise_for_status, task_failure_message

_log = logging.getLogger(__name__)
from models import MODELS

API_BASE = "https://api.modellix.ai/api/v1"
from config import get_api_key


def submit_task(prompt: str, model_label: str) -> str:
    """Submit a text-to-image generation task and return task_id."""
    model_path = MODELS[model_label]
    url = f"{API_BASE}/{model_path}/async"
    headers = {
        "Authorization": f"Bearer {get_api_key()}",
        "Content-Type": "application/json",
    }
    payload = {"prompt": prompt}

    try:
        response = requests.post(url, json=payload, headers=headers)
    except requests.exceptions.ConnectionError:
        raise RuntimeError("Could not connect to Modellix. Check your internet connection.")
    raise_for_status(response)

    task_id = response.json()["data"]["task_id"]
    return task_id


def poll_result(task_id: str, poll_interval: int = 3, timeout: int = 300,
                cancel_event=None) -> dict:
    """Poll for task result until completed or timeout."""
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
            return data["data"]["result"]
        elif status == "failed":
            raise RuntimeError(task_failure_message(data["data"]))
        time.sleep(poll_interval)
        elapsed += poll_interval
    raise TimeoutError(f"Task did not complete within {timeout} seconds")


def generate_image(prompt: str, model_label: str, cancel_event=None) -> list[str]:
    """
    Generate image(s) from a text prompt.

    Returns a list of image URLs.
    Note: Results are only saved for 24 hours — download promptly.
    """
    _log.debug("Generating image with model '%s': %s", model_label, prompt)
    task_id = submit_task(prompt, model_label)
    result = poll_result(task_id, cancel_event=cancel_event)
    resources = result.get("resources", [])
    urls = [r["url"] for r in resources if "url" in r]
    if not urls:
        if "url" in result:
            urls = [result["url"]]
        elif "images" in result:
            urls = result["images"]
    return urls


def download_image(url: str, filename: str) -> None:
    """Download an image from URL to a local file."""
    response = requests.get(url, stream=True)
    response.raise_for_status()
    with open(filename, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)
    print(f"Saved: {filename}")


if __name__ == "__main__":
    prompt = "A cute cat playing in a sunny garden, photorealistic"
    model = "Alibaba — Qwen Image Plus"

    image_urls = generate_image(prompt, model)

    if image_urls:
        print(f"\nGenerated {len(image_urls)} image(s):")
        for i, url in enumerate(image_urls):
            print(f"  {i + 1}. {url}")
            download_image(url, f"output_{i + 1}.jpg")
    else:
        print("No images returned in result.")
