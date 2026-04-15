"""
Modellix Video Generator — Seedance 2.0 i2v (image-to-video)
API docs: https://docs.modellix.ai/bytedance/seedance-2-0-i2v
"""

import base64
import mimetypes
import time

import requests

API_BASE = "https://api.modellix.ai/api/v1"
API_KEY = "mdlx-omML0Nh2xVlP7xnQYOIgDAbfXzyhy9kOZSQuPqcoZdyTldaG"
VIDEO_MODEL = "bytedance/seedance-2.0-i2v"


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
    duration: int = 5,
    resolution: str = "720p",
) -> str:
    """Submit an image-to-video task. Returns task_id."""
    url = f"{API_BASE}/{VIDEO_MODEL}/async"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "prompt": prompt,
        "image": [{"role": "first_frame", "data": _encode_image(image_path)}],
        "duration": duration,
        "resolution": resolution,
    }
    response = requests.post(url, json=payload, headers=headers)
    response.raise_for_status()
    data = response.json()
    task_id = data["data"]["task_id"]
    print(f"Video task submitted: {task_id}")
    return task_id


def poll_video_result(task_id: str, poll_interval: int = 3, timeout: int = 300) -> str:
    """Poll task result until complete. Returns video URL."""
    url = f"{API_BASE}/tasks/{task_id}"
    headers = {"Authorization": f"Bearer {API_KEY}"}
    elapsed = 0
    while elapsed < timeout:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        data = response.json()
        status = data["data"]["status"]
        print(f"Status: {status} ({elapsed}s elapsed)")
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
            raise RuntimeError(f"Task failed: {data['data'].get('error', 'Unknown error')}")
        time.sleep(poll_interval)
        elapsed += poll_interval
    raise TimeoutError(f"Task did not complete within {timeout} seconds")


def generate_video(
    image_path: str,
    prompt: str,
    duration: int = 5,
    resolution: str = "720p",
) -> str:
    """Generate a video from an image and prompt. Returns video URL."""
    print(f"Generating video with Seedance 2.0 i2v...")
    print(f"Image: {image_path}")
    print(f"Prompt: {prompt}\n")
    task_id = submit_video_task(image_path, prompt, duration, resolution)
    return poll_video_result(task_id)
