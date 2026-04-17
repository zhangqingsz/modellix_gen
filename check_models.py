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


def _fetch_api_path(provider: str, slug: str) -> Optional[str]:
    """Fetch a model's doc page and extract its exact API path.

    Returns provider/model-path (e.g. 'alibaba/wan2.6-t2i') or None on failure.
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
    existing_t2i: dict[str, str],
    existing_i2v: dict[str, str],
) -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]]]:
    """Compare Modellix docs against existing model dicts.

    Returns (new_t2i, new_i2v, removed_t2i, removed_i2v) where each entry
    is (display_label, api_path). Results are sorted alphabetically.
    removed_* contains entries present locally but absent from the docs.
    """
    slugs_by_provider = fetch_model_slugs()

    known_t2i = {_normalize_key(path) for path in existing_t2i.values()}
    known_i2v = {_normalize_key(path) for path in existing_i2v.values()}

    new_t2i_slugs: list[tuple[str, str]] = []
    new_i2v_slugs: list[tuple[str, str]] = []

    doc_t2i_keys: set[str] = set()
    doc_i2v_keys: set[str] = set()
    for provider, slugs in slugs_by_provider.items():
        for slug in slugs:
            norm = f"{provider}/{_normalize(slug)}"
            if slug.endswith("-t2i"):
                doc_t2i_keys.add(norm)
            elif slug.endswith("-i2v"):
                doc_i2v_keys.add(norm)

    for provider, slugs in slugs_by_provider.items():
        for slug in slugs:
            norm = f"{provider}/{_normalize(slug)}"
            if slug.endswith("-t2i") and norm not in known_t2i:
                new_t2i_slugs.append((provider, slug))
            elif slug.endswith("-i2v") and norm not in known_i2v:
                new_i2v_slugs.append((provider, slug))

    all_slugs = [("t2i", ps) for ps in new_t2i_slugs] + [("i2v", ps) for ps in new_i2v_slugs]

    new_t2i: list[tuple[str, str]] = []
    new_i2v: list[tuple[str, str]] = []

    removed_t2i: list[tuple[str, str]] = sorted(
        (label, path)
        for label, path in existing_t2i.items()
        # Only flag removal for models whose path ends in -t2i; others (e.g.
        # qwen-image) aren't tracked in llms.txt under that suffix and can't
        # be reliably compared against the docs index.
        if path.split("/", 1)[-1].endswith("-t2i")
        and _normalize_key(path) not in doc_t2i_keys
    )
    removed_i2v: list[tuple[str, str]] = sorted(
        (label, path)
        for label, path in existing_i2v.items()
        if path.split("/", 1)[-1].endswith("-i2v")
        and _normalize_key(path) not in doc_i2v_keys
    )

    if not all_slugs:
        return new_t2i, new_i2v, removed_t2i, removed_i2v

    def resolve(kind_provider_slug: tuple) -> Optional[tuple]:
        kind, provider, slug = kind_provider_slug
        api_path = _fetch_api_path(provider, slug)
        if api_path is None:
            return None
        model_part = api_path.split("/", 1)[1]
        label = _make_label(provider, model_part)
        return kind, (label, api_path)

    with concurrent.futures.ThreadPoolExecutor(max_workers=_MAX_FETCH_WORKERS) as executor:
        futures = [
            executor.submit(resolve, (kind, provider, slug))
            for kind, (provider, slug) in all_slugs
        ]
        for future in concurrent.futures.as_completed(futures):
            try:
                result = future.result()
            except Exception:
                continue
            if result is None:
                continue
            kind, entry = result
            if kind == "t2i":
                new_t2i.append(entry)
            else:
                new_i2v.append(entry)

    new_t2i.sort()
    new_i2v.sort()
    return new_t2i, new_i2v, removed_t2i, removed_i2v
