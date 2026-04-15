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
