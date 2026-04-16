"""
Modellix model discovery — fetches docs index and finds models not in local dicts.
"""

import re
import concurrent.futures
from typing import Optional

import requests

LLMS_TXT_URL = "https://docs.modellix.ai/llms.txt"

PROVIDER_LABELS: dict[str, str] = {
    "alibaba": "Alibaba",
    "bytedance": "ByteDance",
    "google": "Google",
    "kling": "Kuaishou",
    "minimax": "MiniMax",
}


def _normalize(model_name: str) -> str:
    """Strip hyphens and dots so slug and API path compare equal."""
    return re.sub(r"[-.]", "", model_name)


def _normalize_key(api_path: str) -> str:
    """Return provider/normalized_model for comparison."""
    provider, _, model = api_path.partition("/")
    return f"{provider}/{_normalize(model)}"


def _make_label(provider: str, model_path: str) -> str:
    """Generate a display label from provider and the model portion of an API path.

    model_path must be the segment after the provider slash in an API path
    (e.g. 'wan2.6-t2i', 'seedream-4.0-i2v') — not a raw doc slug.
    """
    friendly = PROVIDER_LABELS.get(provider, provider.title())
    words = model_path.split("-")
    formatted = []
    for w in words:
        if w.upper() in {"T2I", "I2V", "T2V", "I2I"}:
            formatted.append(w.upper())
        else:
            formatted.append(w.title())
    return f"{friendly} \u2014 {' '.join(formatted)}"


def fetch_model_slugs() -> dict[str, list[str]]:
    """Fetch llms.txt and return {provider: [slug, ...]} for t2i and i2v models only."""
    resp = requests.get(LLMS_TXT_URL, timeout=15)
    resp.raise_for_status()

    result: dict[str, list[str]] = {}
    pattern = re.compile(r"https://docs\.modellix\.ai/(\w+)/([\w-]+)\.md")

    for line in resp.text.splitlines():
        m = pattern.search(line)
        if not m:
            continue
        provider, slug = m.group(1), m.group(2)
        if not (slug.endswith("-t2i") or slug.endswith("-i2v")):
            continue
        result.setdefault(provider, []).append(slug)

    return result
