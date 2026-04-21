"""
Modellix model discovery — fetches docs index and finds models not in local dicts.
"""

import re
import concurrent.futures
from typing import Optional

import requests

LLMS_TXT_URL = "https://docs.modellix.ai/llms.txt"

_MAX_FETCH_WORKERS = 8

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
    """Generate a display label from provider and the model portion of an API path."""
    friendly = PROVIDER_LABELS.get(provider, provider.title())
    words = model_path.split("-")
    formatted = []
    for w in words:
        if w.upper() in {"T2I", "I2V", "T2V", "I2I"}:
            formatted.append(w.upper())
        else:
            formatted.append(w.title())
    return f"{friendly} \u2014 {' '.join(formatted)}"


def _slug_type(slug: str) -> Optional[str]:
    """Return 't2i', 'i2v', 't2v', 'i2i', or None if the slug type is unrecognized.

    Handles both the old suffix convention (-t2i, -i2v, -t2v, -i2i) and the
    newer Modellix naming style where image-generation models use '-image'
    (e.g. wan2.7-image, qwen-image-2-0, wan-2-7-image-pro).
    """
    # Explicit type suffixes (old convention)
    if slug.endswith("-t2i"):
        return "t2i"
    if slug.endswith("-i2v"):
        return "i2v"
    if slug.endswith("-t2v"):
        return "t2v"
    if slug.endswith("-i2i"):
        return "i2i"

    # New convention: slug contains the word "image"
    parts = slug.split("-")
    if "image" in parts:
        img_idx = parts.index("image")
        after = parts[img_idx + 1:]
        # "image-edit" and variants → Image-to-Image
        if "edit" in after:
            return "i2i"
        # plain "-image", "-image-pro", "-image-max", "-image-2-0" etc. → Text-to-Image
        return "t2i"

    return None  # Reference-to-video, video-edit, and other exotic types: ignore


def fetch_model_slugs() -> dict[str, list[str]]:
    """Fetch llms.txt and return {provider: [slug, ...]} for ALL listed models."""
    resp = requests.get(LLMS_TXT_URL, timeout=15)
    resp.raise_for_status()

    result: dict[str, list[str]] = {}
    pattern = re.compile(r"https://docs\.modellix\.ai/(\w+)/([\w-]+)\.md")

    for line in resp.text.splitlines():
        m = pattern.search(line)
        if not m:
            continue
        provider, slug = m.group(1), m.group(2)
        result.setdefault(provider, []).append(slug)

    return result


def _fetch_api_path(provider: str, slug: str) -> Optional[str]:
    """Fetch a model's doc page and extract its exact API path.

    Returns provider/model-path (e.g. 'alibaba/wan2.7-image') or None on failure.
    """
    url = f"https://docs.modellix.ai/{provider}/{slug}.md"
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        m = re.search(r"/([\w][\w.\-]+)/async", resp.text)
        if m:
            return f"{provider}/{m.group(1)}"
        return None
    except Exception:
        return None


def find_model_changes(
    existing: dict[str, str],
    model_type: str,
) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Compare existing models against Modellix docs for the given type.

    Args:
        existing: current model dict {label: api_path}
        model_type: one of "t2i", "i2v", "t2v", "i2i"

    Returns:
        (new_models, removed_models) — each entry is (display_label, api_path),
        sorted alphabetically.
    """
    slugs_by_provider = fetch_model_slugs()

    known_keys = {_normalize_key(path) for path in existing.values()}

    # All normalized keys present anywhere in docs — used for removal detection.
    doc_all_keys: set[str] = {
        f"{provider}/{_normalize(slug)}"
        for provider, slugs in slugs_by_provider.items()
        for slug in slugs
    }

    # Collect slugs of the requested type that aren't already known locally.
    new_slugs: list[tuple[str, str]] = []
    for provider, slugs in slugs_by_provider.items():
        for slug in slugs:
            if _slug_type(slug) != model_type:
                continue
            norm = f"{provider}/{_normalize(slug)}"
            if norm not in known_keys:
                new_slugs.append((provider, slug))

    # Models that exist locally but have vanished from the docs entirely.
    removed: list[tuple[str, str]] = sorted(
        (label, path)
        for label, path in existing.items()
        if _normalize_key(path) not in doc_all_keys
    )

    if not new_slugs:
        return [], removed

    # Fetch each candidate's doc page to get the exact API path and label.
    new_models: list[tuple[str, str]] = []

    def resolve(provider: str, slug: str) -> Optional[tuple[str, str]]:
        api_path = _fetch_api_path(provider, slug)
        if api_path is None:
            return None
        model_part = api_path.split("/", 1)[1]
        label = _make_label(provider, model_part)
        return label, api_path

    with concurrent.futures.ThreadPoolExecutor(max_workers=_MAX_FETCH_WORKERS) as executor:
        futures = {executor.submit(resolve, p, s): (p, s) for p, s in new_slugs}
        for future in concurrent.futures.as_completed(futures):
            try:
                result = future.result()
                if result:
                    new_models.append(result)
            except Exception:
                pass

    new_models.sort()
    return new_models, removed
