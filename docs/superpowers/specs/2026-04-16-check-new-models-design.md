# Spec: Check for New Models

**Date:** 2026-04-16
**Feature:** Button to discover and add new Modellix models from the documentation

---

## Overview

A "Check for new models" button in each tab fetches the Modellix docs index, compares against the hardcoded model dicts, and shows a checklist dialog for new models. Selected models are added to the in-memory dicts and become immediately usable — no restart required.

---

## Architecture

**New module: `check_models.py`**

Responsibilities:
1. Fetch `https://docs.modellix.ai/llms.txt`
2. Parse all model doc URLs, filter to `t2i` (text-to-image) and `i2v` (image-to-video) types
3. Derive a slug key per URL (e.g. `https://docs.modellix.ai/alibaba/wan-2-6-t2i.md` → slug key `alibaba/wan-2-6-t2i`)
4. Diff against slug keys derived from the current `MODELS` and `VIDEO_MODELS` dict values
5. For each new slug, fetch its doc page in parallel to extract the exact API path from the embedded OpenAPI spec
6. Return `list[tuple[str, str]]` — `(display_label, api_path)` — separately for T2I and I2V

**`app.py` changes**

- Add a "Check for new models" button below the model combobox in each tab
- Button click fires a daemon thread; on completion marshals result to main thread via `root.after()`
- Opens `NewModelsDialog` if new models found; writes to status box if none found

---

## New Model Detection & API Path Resolution

1. Fetch `llms.txt` (1 HTTP request)
2. Extract model doc URLs using regex: lines matching `https://docs.modellix.ai/{provider}/{slug}.md`
3. Filter slugs ending in `-t2i` or `-i2v`
4. Build a **normalized key** per model: `{provider}/{model_name_normalized}` where normalization strips all `-` and `.` from the model name (e.g. `alibaba/wan-2-6-t2i` → `alibaba/wan26t2i`; `alibaba/wan2.6-t2i` → `alibaba/wan26t2i`)
5. Compare normalized keys from `llms.txt` against normalized keys derived from the existing `MODELS`/`VIDEO_MODELS` dict values — models present in the docs but absent from the dicts are "new"
6. For each new slug, fetch its doc page and extract the API path from the OpenAPI path (e.g. `/wan2.6-t2i/async` → `alibaba/wan2.6-t2i`)
7. Doc page fetches for new models are fired in parallel threads

**Why individual doc page fetches instead of regex derivation:**
The slug-to-API-path conversion is inconsistent across model families (`wan-2-6` → `wan2.6` vs `seedream-4-0` → `seedream-4.0`). Fetching the doc page gives the exact path without special-casing.

**Display label generation** (from `{provider}/{slug}`):
- Provider friendly names: `alibaba` → `Alibaba`, `bytedance` → `ByteDance`, `google` → `Google`, `kling` → `Kuaishou`, `minimax` → `MiniMax`
- Slug words title-cased; task type suffixes uppercased: `t2i` → `T2I`, `i2v` → `I2V`
- Format: `"{Provider} — {Model Name}"` (matches existing label style)

---

## UI Changes

**Button placement:** Directly below the model combobox in each tab.

**Button states:**
- Normal: `"Check for new models"`
- While checking: `"Checking…"` (disabled)
- After: re-enabled

**Outcomes:**
- No new models → status box shows `"No new models found."`
- New models found → `NewModelsDialog` opens (modal)

**`NewModelsDialog`:**
- Scrollable checklist of new models grouped by provider
- Each row: checkbox + display label
- "Select All" / "Deselect All" convenience buttons
- "Add Selected" button: appends chosen entries to the in-memory dict, refreshes combobox `values`, closes dialog
- Closing dialog without confirming makes no changes

---

## Error Handling

| Failure | Behaviour |
|---------|-----------|
| Network error fetching `llms.txt` | Status box: "Could not reach Modellix docs. Check your connection." |
| Individual doc page fetch fails | That model silently skipped; remaining new models still shown |
| User confirms with nothing selected | No-op, dialog closes |
| Dialog dismissed | No changes |

---

## Out of Scope

- Persisting added models across sessions (session-only)
- Detecting removed/deprecated models
- Text-to-video (`t2v`) models (app doesn't currently support T2V)
