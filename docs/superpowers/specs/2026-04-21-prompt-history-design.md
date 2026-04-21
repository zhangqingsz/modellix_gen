# Prompt History, Favorites & Templates — Design Spec

**Date:** 2026-04-21
**Scope:** Per-tab prompt history (auto-saved), favorites (manually saved), and templates (built-in + user-created) accessible via three dropdown buttons below each prompt box.

---

## Problem

Users retype prompts from scratch each session. There is no way to recall recent prompts, save good ones, or start from curated starters.

---

## Solution Overview

A new `prompts.py` module handles all persistence. Each of the four tabs gets three small dropdown buttons below its prompt box (History, Favorites, Templates) plus a "Save to Favorites" button. Clicking any list item inserts the text into the prompt box.

---

## Architecture

### `prompts.py` (new file)

All read/write goes through this module. Data is stored in `user_settings.json` via the existing `settings.py`.

**Functions:**

```python
def add_history(tab: str, text: str, max_items: int = 20) -> None
def get_history(tab: str) -> list[str]

def add_favorite(tab: str, text: str) -> None
def get_favorites(tab: str) -> list[str]
def remove_favorite(tab: str, text: str) -> None

def add_template(tab: str, name: str, text: str) -> None
def remove_template(tab: str, name: str) -> None
def get_templates(tab: str) -> list[dict]  # {"name": str, "text": str, "builtin": bool}
```

**`add_history` behaviour:** prepends to list, deduplicates (moves to top if already present), caps at `max_items` (20).

**`add_favorite` behaviour:** adds only if not already in the list (no duplicates).

**`get_templates` behaviour:** returns built-in templates first (with `"builtin": True`), then user-created (with `"builtin": False`), merged into one list. The `"builtin"` flag is added by `get_templates` at call time — it is never stored on disk.

**`BUILTIN_TEMPLATES`:** hardcoded dict (see Built-in Templates section).

**Storage layout in `user_settings.json`:**

```json
{
  "history":   {"t2i": ["..."], "i2v": ["..."], "t2v": ["..."], "i2i": ["..."]},
  "favorites": {"t2i": ["..."], "i2v": ["..."], "t2v": ["..."], "i2i": ["..."]},
  "templates": {"t2i": [{"name": "...", "text": "..."}], ...}
}
```

Only user-created templates are stored; built-ins are hardcoded and never written to disk.

---

## UI

### Prompt row addition

Below each prompt box, a `CTkFrame` row is packed containing four elements left-to-right:

```
[ 🕐 History ▾ ]  [ ★ Favorites ▾ ]  [ 📋 Templates ▾ ]        [ ★ Save ]
```

The three left buttons are small ghost-style `CTkButton` widgets. "★ Save" is right-aligned.

### Dropdown popup

Each of the three buttons opens a `CTkToplevel` popup (undecorated, no title bar) positioned directly below the button. The popup contains a `CTkScrollableFrame` with one row per item.

- Clicking a row inserts the item's text into the prompt box and destroys the popup.
- The Templates popup shows `name` as the label. User-created template rows have a small `✕` button on the right that calls `remove_template` and refreshes the popup. Built-in rows have no `✕`.
- Clicking anywhere outside the popup destroys it (bind `<FocusOut>` on the popup).
- Only one popup can be open at a time — opening a new one closes any existing one.

### "★ Save" button

Reads the current prompt box text. If it is non-empty and not the placeholder, calls `add_favorite(tab, text)`. Shows a brief "Saved!" label flash (1.5 s) on success, "Already saved" if duplicate.

### History auto-save

`add_history(tab, prompt)` is called at the top of `_on_generate`, `_on_video_generate`, `_on_t2v_generate`, and `_on_i2i_generate` — before threading — whenever the prompt is non-empty and not the placeholder.

### Tab key mapping

| Tab name | Key |
|---|---|
| Text → Image | `"t2i"` |
| Image → Video | `"i2v"` |
| Text → Video | `"t2v"` |
| Image → Image | `"i2i"` |

---

## Built-in Templates

```python
BUILTIN_TEMPLATES = {
    "t2i": [
        {"name": "Cinematic landscape",     "text": "Cinematic landscape at golden hour, dramatic lighting"},
        {"name": "Watercolor portrait",     "text": "Watercolor portrait, soft pastel colors"},
        {"name": "Cyberpunk city",          "text": "Neon city street at night, cyberpunk style"},
        {"name": "Aerial mountains",        "text": "Aerial mountain range, epic scale"},
    ],
    "i2v": [
        {"name": "Pan left",                "text": "Camera slowly pans left, revealing the scene"},
        {"name": "Subject smiles",          "text": "Subject turns head and smiles"},
        {"name": "Gentle zoom",             "text": "Gentle zoom in, shallow depth of field"},
    ],
    "t2v": [
        {"name": "Fantasy battle",          "text": "Epic fantasy battle in a medieval castle, cinematic"},
        {"name": "City time-lapse",         "text": "Time-lapse of a city waking up at dawn"},
        {"name": "Ocean waves",             "text": "Ocean waves crashing on rocks, slow motion"},
    ],
    "i2i": [
        {"name": "Oil painting",            "text": "Transform into oil painting style, rich textures"},
        {"name": "Anime style",             "text": "Convert to anime illustration, vibrant colors"},
        {"name": "Watercolor sketch",       "text": "Make it look like a watercolor sketch, soft edges"},
    ],
}
```

---

## Testing

- `tests/test_prompts.py` — unit tests for all `prompts.py` functions using `tmp_path` / `monkeypatch` on `settings._SETTINGS_FILE`, same pattern as `test_settings.py` and `test_config.py`.
- Key cases: deduplication in history, cap at 20, duplicate prevention in favorites, built-ins always present in `get_templates`, user templates persisted, remove only user templates.

---

## Files Changed

| File | Change |
|---|---|
| `prompts.py` | **Create** |
| `tests/test_prompts.py` | **Create** |
| `app.py` | Add prompt row to all 4 tabs; auto-save history in 4 generate methods |

---

## Out of Scope

- Editing existing favorites or templates in-place (delete + re-add).
- Searching / filtering within dropdowns.
- Syncing prompts across devices.
- Template sharing or export.
