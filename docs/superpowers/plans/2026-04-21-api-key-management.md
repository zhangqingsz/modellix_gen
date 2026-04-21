# API Key Management Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the hardcoded API key in all generate modules with a user-managed key stored in `user_settings.json`, accessed via a first-run wizard and a persistent footer button.

**Architecture:** A new `config.py` centralises `get_api_key()` / `set_api_key()` backed by the existing `settings.py`. All three generate modules call `get_api_key()` at request time. `app.py` gains an `APIKeyDialog` modal (shown on first launch if no key is saved) and a footer bar with a "🔑 Change API Key" button.

**Tech Stack:** Python 3, CustomTkinter, existing `settings.py` / `user_settings.json`

---

## File Map

| File | Change |
|------|--------|
| `config.py` | **Create** — `get_api_key()` / `set_api_key()` |
| `tests/test_config.py` | **Create** — unit tests for config |
| `generate_image.py` | Remove hardcoded `API_KEY`, use `get_api_key()` |
| `generate_video.py` | Remove hardcoded `API_KEY`, use `get_api_key()` |
| `generate_i2i.py` | Remove hardcoded `API_KEY`, use `get_api_key()` |
| `app.py` | Add `APIKeyDialog`, footer bar, startup check |

---

## Task 1: Create config.py

**Files:**
- Create: `config.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_config.py
import config as c
import settings as s


def test_get_api_key_returns_empty_when_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    assert c.get_api_key() == ""


def test_set_and_get_api_key(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    c.set_api_key("mdlx-testkey123")
    assert c.get_api_key() == "mdlx-testkey123"


def test_set_api_key_does_not_overwrite_other_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    s.save_settings({"last_model": {"t2i": "Model A"}})
    c.set_api_key("mdlx-testkey123")
    assert s.load_settings()["last_model"]["t2i"] == "Model A"
    assert c.get_api_key() == "mdlx-testkey123"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_config.py -v
```

Expected: `ModuleNotFoundError: No module named 'config'`

- [ ] **Step 3: Create config.py**

```python
# config.py
from settings import load_settings, save_settings


def get_api_key() -> str:
    return load_settings().get("api_key", "")


def set_api_key(key: str) -> None:
    save_settings({"api_key": key})
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_config.py -v
```

Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add config.py tests/test_config.py
git commit -m "feat: add config.py for API key persistence"
```

---

## Task 2: Update generate modules to use config.get_api_key()

**Files:**
- Modify: `generate_image.py`
- Modify: `generate_video.py`
- Modify: `generate_i2i.py`

- [ ] **Step 1: Update generate_image.py**

Replace line 13:
```python
API_KEY = "mdlx-omML0Nh2xVlP7xnQYOIgDAbfXzyhy9kOZSQuPqcoZdyTldaG"
```
with:
```python
from config import get_api_key
```

Then replace every occurrence of `API_KEY` in the headers dicts. There are two — in `submit_task` and `poll_result`:

```python
headers = {
    "Authorization": f"Bearer {get_api_key()}",
    "Content-Type": "application/json",
}
```

and:

```python
headers = {"Authorization": f"Bearer {get_api_key()}"}
```

- [ ] **Step 2: Update generate_video.py**

Replace line 15:
```python
API_KEY = "mdlx-omML0Nh2xVlP7xnQYOIgDAbfXzyhy9kOZSQuPqcoZdyTldaG"
```
with:
```python
from config import get_api_key
```

Then replace all three `API_KEY` header references (in `submit_video_task`, `poll_video_result`, `submit_t2v_task`) with `get_api_key()`:

```python
headers = {
    "Authorization": f"Bearer {get_api_key()}",
    "Content-Type": "application/json",
}
```

and:

```python
headers = {"Authorization": f"Bearer {get_api_key()}"}
```

- [ ] **Step 3: Update generate_i2i.py**

Replace line 15:
```python
API_KEY = "mdlx-omML0Nh2xVlP7xnQYOIgDAbfXzyhy9kOZSQuPqcoZdyTldaG"
```
with:
```python
from config import get_api_key
```

Then replace all `API_KEY` header references (in `submit_i2i_task` and `poll_i2i_result`) with `get_api_key()`.

- [ ] **Step 4: Run the full test suite**

```bash
pytest -v
```

Expected: all 39 tests pass (36 existing + 3 new config tests)

- [ ] **Step 5: Commit**

```bash
git add generate_image.py generate_video.py generate_i2i.py
git commit -m "feat: replace hardcoded API key with config.get_api_key()"
```

---

## Task 3: Add APIKeyDialog to app.py

**Files:**
- Modify: `app.py`

- [ ] **Step 1: Add config import to app.py**

In `app.py`, find the existing imports block (around line 27):
```python
from check_models import find_model_changes
from settings import load_settings, save_settings
```

Add after it:
```python
from config import get_api_key, set_api_key
```

- [ ] **Step 2: Add APIKeyDialog class**

Add the class just before the `# ── main app ───` section (before `class App:`), after `class NewModelsDialog`:

```python
class APIKeyDialog(ctk.CTkToplevel):
    def __init__(self, parent: tk.Tk, on_cancel_exit: bool = False):
        super().__init__(parent)
        self.title("API Key")
        self.resizable(False, False)
        self.geometry("380x230")
        self._on_cancel_exit = on_cancel_exit
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        ctk.CTkLabel(self, text="Modellix API Key",
                     font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(24, 4))
        ctk.CTkLabel(self, text="Find your key at modellix.ai/settings",
                     text_color=_FG2, font=ctk.CTkFont(size=12)).pack(pady=(0, 16))

        self._entry = ctk.CTkEntry(self, width=320, placeholder_text="mdlx-…",
                                   font=ctk.CTkFont(size=13))
        self._entry.pack(padx=30)
        current = get_api_key()
        if current:
            self._entry.insert(0, current)

        self._error_lbl = ctk.CTkLabel(self, text="", text_color=_RED,
                                        font=ctk.CTkFont(size=12))
        self._error_lbl.pack(pady=(4, 0))

        ctk.CTkButton(
            self, text="Continue", command=self._on_save,
            width=320, height=38,
            fg_color=_ACCENT, hover_color=_ACCENT_H,
            font=ctk.CTkFont(size=14, weight="bold"),
            corner_radius=10,
        ).pack(padx=30, pady=(12, 24))

        self.grab_set()
        self.focus_force()
        self.lift()

    def _on_save(self):
        key = self._entry.get().strip()
        if not key.startswith("mdlx-") or len(key) <= 10:
            self._error_lbl.configure(
                text="Key must start with mdlx- and be at least 11 characters")
            return
        set_api_key(key)
        self.grab_release()
        self.destroy()

    def _on_close(self):
        should_exit = self._on_cancel_exit
        self.grab_release()
        self.destroy()
        if should_exit:
            self.master.destroy()
```

- [ ] **Step 3: Run the full test suite to confirm no regressions**

```bash
pytest -v
```

Expected: all 39 tests pass

- [ ] **Step 4: Commit**

```bash
git add app.py
git commit -m "feat: add APIKeyDialog modal for API key entry"
```

---

## Task 4: Add footer bar and startup check to app.py

**Files:**
- Modify: `app.py`

- [ ] **Step 1: Add footer bar to _build_ui**

In `_build_ui`, locate the line that packs `content_area`:

```python
content_area = ctk.CTkFrame(self.root, fg_color=_BG, corner_radius=0)
content_area.pack(fill="both", expand=True)
```

Add the footer **immediately before** that block (pack order matters — `side="bottom"` must be packed before `fill="both", expand=True`):

```python
# Footer — must be packed before content_area
footer = ctk.CTkFrame(self.root, fg_color=_CARD, corner_radius=0, height=36)
footer.pack(side="bottom", fill="x")
footer.pack_propagate(False)
ctk.CTkFrame(footer, fg_color=_BORDER, corner_radius=0, height=1).pack(fill="x")
ctk.CTkButton(
    footer, text="🔑 Change API Key",
    command=lambda: APIKeyDialog(self.root, on_cancel_exit=False),
    fg_color="transparent", hover_color=_PILL_BG,
    text_color=_ACCENT, font=ctk.CTkFont(size=12),
    corner_radius=0, height=35, width=150,
).pack(side="right", padx=8)

content_area = ctk.CTkFrame(self.root, fg_color=_BG, corner_radius=0)
content_area.pack(fill="both", expand=True)
```

- [ ] **Step 2: Add startup check to App.__init__**

In `App.__init__`, after `self._restore_last_models()`:

```python
self.root.after(1, self._check_api_key_on_start)
```

- [ ] **Step 3: Add _check_api_key_on_start method**

Add to `App` class, after `_restore_last_models`:

```python
def _check_api_key_on_start(self) -> None:
    if not get_api_key():
        APIKeyDialog(self.root, on_cancel_exit=True)
```

- [ ] **Step 4: Run the full test suite**

```bash
pytest -v
```

Expected: all 39 tests pass

- [ ] **Step 5: Launch app and verify first-run wizard**

```bash
# Remove the api_key field from user_settings.json (edit it manually or delete the file),
# then launch the app:
python3 app.py
```

Expected:
- Wizard dialog appears immediately on launch
- Tabs are blocked behind the modal
- Entering an invalid key (e.g. `abc`) shows the error label
- Entering a valid key (e.g. `mdlx-12345678901`) dismisses the wizard and enables the app
- Closing the dialog without saving quits the app

- [ ] **Step 6: Verify footer "Change API Key" button**

With the app running normally (key already saved):
- Footer bar visible at bottom of window with "🔑 Change API Key" link
- Clicking it opens the dialog pre-filled with the current key
- Saving a new key persists it (check `user_settings.json`)
- Dismissing without saving leaves the existing key unchanged

- [ ] **Step 7: Final commit**

```bash
git add app.py
git commit -m "feat: first-run wizard + footer change-key button"
```
