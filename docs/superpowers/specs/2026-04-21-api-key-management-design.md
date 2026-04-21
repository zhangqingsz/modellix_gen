# API Key Management — Design Spec

**Date:** 2026-04-21
**Scope:** Replace hardcoded API key with persistent user-managed key; first-run wizard + footer "Change" link.

---

## Problem

The Modellix API key is hardcoded as a string literal in three generate modules (`generate_image.py`, `generate_video.py`, `generate_i2i.py`). Any user wanting to use their own key must edit source code.

---

## Solution Overview

1. A new `config.py` module centralises key access via `settings.py`.
2. All three generate modules call `config.get_api_key()` at request time instead of reading a module-level constant.
3. On first launch (no key saved), a modal wizard blocks the UI until the user enters a valid key.
4. A footer button lets the user change the key at any time.

---

## Architecture

### `config.py` (new file)

```python
from settings import load_settings, save_settings

def get_api_key() -> str:
    return load_settings().get("api_key", "")

def set_api_key(key: str) -> None:
    save_settings({"api_key": key})
```

No caching — reads from disk on every call so a key change takes effect immediately without restart.

### Generate modules

Each of the three generate modules currently has:

```python
API_KEY = "mdlx-omML0Nh2xVlP7xnQYOIgDAbfXzyhy9kOZSQuPqcoZdyTldaG"
```

Replace with:

```python
from config import get_api_key
```

And replace every `API_KEY` reference in the `headers` dict with `get_api_key()`:

```python
headers = {"Authorization": f"Bearer {get_api_key()}"}
```

### `APIKeyDialog` (in `app.py`)

A `ctk.CTkToplevel` modal with:
- Title: "API Key"
- Label: brief instruction referencing modellix.ai/settings
- Entry field (show/hide toggle): pre-filled with current key, or empty placeholder `mdlx-…`
- "Continue" button: disabled until entry starts with `mdlx-` and has length > 10
- Error label (red): shown if user submits an invalid key format
- On save: calls `config.set_api_key(key)`, closes dialog, re-enables tabs

The dialog is `grab_set()` (modal) so the user cannot interact with the main window until it's dismissed.

### Startup logic (`App.__init__`)

After `_build_ui()` and `_restore_last_models()`:

```python
if not config.get_api_key():
    self._open_api_key_dialog(on_cancel_exit=True)
```

`on_cancel_exit=True` means closing the dialog without saving quits the app (no key = app is unusable).

### Footer

A `ctk.CTkFrame` packed at the **bottom** of the root window, **outside** the `CTkTabview`:

```
[ window content / tabs ]
[ ─────────────────────────────────────  🔑 Change API Key ]
```

Height: ~32px. The "🔑 Change API Key" button sits right-aligned, opens `APIKeyDialog` with `on_cancel_exit=False` (user can dismiss without saving).

---

## Data

Key is stored in `user_settings.json` (already managed by `settings.py`):

```json
{
  "api_key": "mdlx-xxxxxxxxxxxxxxxxxxxx",
  "last_model": { ... }
}
```

---

## Validation

- Client-side only: key must start with `mdlx-` and be longer than 10 characters.
- No live API ping on save (avoids latency; a bad key will surface as an HTTP 401 on first generation).

---

## Error Handling

- If `get_api_key()` returns empty at generation time (e.g. settings file was manually wiped), the API call will fail with a 401 and the existing error handler will surface the message to the user.
- No special handling needed in the generate modules beyond what already exists.

---

## Testing

- `tests/test_config.py` — unit tests for `get_api_key` / `set_api_key` (using `tmp_path` monkeypatch like `test_settings.py`).
- Manual: delete `user_settings.json`, relaunch app → wizard appears; enter key → tabs unlock; click "Change API Key" → dialog opens pre-filled.

---

## Files Changed

| File | Change |
|------|--------|
| `config.py` | **Create** |
| `tests/test_config.py` | **Create** |
| `generate_image.py` | Replace `API_KEY` constant with `get_api_key()` |
| `generate_video.py` | Replace `API_KEY` constant with `get_api_key()` |
| `generate_i2i.py` | Replace `API_KEY` constant with `get_api_key()` |
| `app.py` | Add `APIKeyDialog`, startup check, footer bar |

---

## Out of Scope

- Usage tracking or cost estimation (deferred).
- Live key validation via API ping.
- Multiple key profiles.
