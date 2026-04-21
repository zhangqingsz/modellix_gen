# Group A UX Improvements Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add progress bar with elapsed time, cancel button, drag-and-drop zone, copy-to-clipboard, open-in-player, and last-used model memory to the ModellixGen Tkinter app.

**Architecture:** New `settings.py` handles user preference persistence (`user_settings.json`). All UI changes stay in `app.py`. Poll functions in the three generate modules gain an optional `cancel_event` parameter. Root window changes from `ctk.CTk()` to `TkinterDnD.Tk()` for drag-and-drop.

**Tech Stack:** Python 3, CustomTkinter, tkinterdnd2 (new), PIL/Pillow, subprocess (macOS `osascript` for clipboard, `open` for video player)

---

## File Map

| File | Change |
|------|--------|
| `settings.py` | **Create** — `load_settings()` / `save_settings()` |
| `tests/test_settings.py` | **Create** — unit tests for settings |
| `generate_image.py` | **Modify** — add `cancel_event` param to `poll_result` and `generate_image` |
| `generate_video.py` | **Modify** — add `cancel_event` param to `poll_video_result`, `generate_video`, `generate_t2v` |
| `generate_i2i.py` | **Modify** — add `cancel_event` param to `poll_i2i_result` and `generate_i2i` |
| `tests/test_generate_video.py` | **Modify** — add cancel tests |
| `app.py` | **Modify** — all UI features |
| `requirements.txt` | **Modify** — add `tkinterdnd2` |

---

## Task 1: Create settings.py

**Files:**
- Create: `settings.py`
- Create: `tests/test_settings.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_settings.py
import pytest
import settings as s


def test_load_settings_returns_empty_dict_when_file_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "nonexistent.json")
    assert s.load_settings() == {}


def test_save_and_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    s.save_settings({"last_model": {"t2i": "Model A"}})
    assert s.load_settings()["last_model"]["t2i"] == "Model A"


def test_save_merges_nested_keys(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    s.save_settings({"last_model": {"t2i": "Model A"}})
    s.save_settings({"last_model": {"i2v": "Model B"}})
    result = s.load_settings()
    assert result["last_model"]["t2i"] == "Model A"
    assert result["last_model"]["i2v"] == "Model B"


def test_save_overwrites_same_key(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    s.save_settings({"last_model": {"t2i": "Model A"}})
    s.save_settings({"last_model": {"t2i": "Model B"}})
    assert s.load_settings()["last_model"]["t2i"] == "Model B"


def test_load_returns_empty_on_corrupt_file(tmp_path, monkeypatch):
    f = tmp_path / "settings.json"
    f.write_text("not json")
    monkeypatch.setattr(s, "_SETTINGS_FILE", f)
    assert s.load_settings() == {}
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_settings.py -v
```
Expected: `ModuleNotFoundError: No module named 'settings'`

- [ ] **Step 3: Create settings.py**

```python
# settings.py
import json
import pathlib

_SETTINGS_FILE = pathlib.Path(__file__).parent / "user_settings.json"


def load_settings() -> dict:
    if not _SETTINGS_FILE.exists():
        return {}
    try:
        return json.loads(_SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(data: dict) -> None:
    try:
        existing = load_settings()
        _deep_update(existing, data)
        _SETTINGS_FILE.write_text(
            json.dumps(existing, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass


def _deep_update(base: dict, updates: dict) -> None:
    for k, v in updates.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _deep_update(base[k], v)
        else:
            base[k] = v
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_settings.py -v
```
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add settings.py tests/test_settings.py
git commit -m "feat: add settings.py for user preference persistence"
```

---

## Task 2: Add cancel_event to poll functions

**Files:**
- Modify: `generate_image.py:35-57`
- Modify: `generate_video.py:56-80` and `generate_video.py:104-130`
- Modify: `generate_i2i.py:58-85`
- Modify: `tests/test_generate_video.py`

- [ ] **Step 1: Write failing cancel tests for poll_video_result**

Add to `tests/test_generate_video.py`:

```python
import threading
from generate_video import poll_video_result


def test_poll_video_result_raises_interrupted_when_cancelled():
    cancel = threading.Event()
    cancel.set()

    mock_resp = MagicMock()
    mock_resp.json.return_value = {"data": {"status": "processing"}}

    with patch("generate_video.requests.get", return_value=mock_resp):
        with pytest.raises(InterruptedError, match="Cancelled"):
            poll_video_result("task-123", cancel_event=cancel)


def test_poll_video_result_continues_when_not_cancelled():
    cancel = threading.Event()  # not set

    responses = [
        MagicMock(json=lambda: {"data": {"status": "processing"}}),
        MagicMock(json=lambda: {"data": {"status": "success",
            "result": {"resources": [{"url": "https://example.com/vid.mp4"}]}}}),
    ]
    responses[0].raise_for_status = lambda: None
    responses[1].raise_for_status = lambda: None

    with patch("generate_video.requests.get", side_effect=responses):
        with patch("generate_video.time.sleep"):
            url = poll_video_result("task-123", cancel_event=cancel)

    assert url == "https://example.com/vid.mp4"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_generate_video.py::test_poll_video_result_raises_interrupted_when_cancelled -v
```
Expected: `FAILED` — `poll_video_result` doesn't accept `cancel_event` yet

- [ ] **Step 3: Update generate_image.py**

Replace `poll_result` and `generate_image`:

```python
def poll_result(task_id: str, poll_interval: int = 3, timeout: int = 300,
                cancel_event=None) -> dict:
    """Poll for task result until completed or timeout."""
    url = f"{API_BASE}/tasks/{task_id}"
    headers = {"Authorization": f"Bearer {API_KEY}"}
    elapsed = 0
    while elapsed < timeout:
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("Cancelled")
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        data = response.json()
        status = data["data"]["status"]
        print(f"Status: {status} ({elapsed}s elapsed)")
        if status == "success":
            return data["data"]["result"]
        elif status == "failed":
            raise RuntimeError(f"Task failed: {data['data'].get('error', 'Unknown error')}")
        time.sleep(poll_interval)
        elapsed += poll_interval
    raise TimeoutError(f"Task did not complete within {timeout} seconds")


def generate_image(prompt: str, model_label: str, cancel_event=None) -> list[str]:
    """Generate image(s) from a text prompt. Returns a list of image URLs."""
    print(f"Generating image with model '{model_label}'...")
    print(f"Prompt: {prompt}\n")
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
```

- [ ] **Step 4: Update generate_video.py**

Replace `poll_video_result`, `generate_video`, `generate_t2v`:

```python
def poll_video_result(task_id: str, poll_interval: int = 3, timeout: int = 300,
                      cancel_event=None) -> str:
    """Poll task result until complete. Returns video URL."""
    url = f"{API_BASE}/tasks/{task_id}"
    headers = {"Authorization": f"Bearer {API_KEY}"}
    elapsed = 0
    while elapsed < timeout:
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("Cancelled")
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


def generate_video(image_path: str, prompt: str, model_label: str = DEFAULT_VIDEO_MODEL,
                   duration: int = 5, resolution: str = "720p",
                   cancel_event=None) -> str:
    """Generate a video from an image and prompt. Returns video URL."""
    print(f"Generating video with model '{model_label}'...")
    print(f"Image: {image_path}")
    print(f"Prompt: {prompt}\n")
    task_id = submit_video_task(image_path, prompt, model_label, duration, resolution)
    return poll_video_result(task_id, cancel_event=cancel_event)


def generate_t2v(prompt: str, model_label: str = DEFAULT_T2V_MODEL,
                 duration: int = 5, resolution: str = "720p",
                 cancel_event=None) -> str:
    """Generate a video from a text prompt. Returns video URL."""
    print(f"Generating T2V with model '{model_label}'...")
    print(f"Prompt: {prompt}\n")
    task_id = submit_t2v_task(prompt, model_label, duration, resolution)
    return poll_video_result(task_id, cancel_event=cancel_event)
```

- [ ] **Step 5: Update generate_i2i.py**

Replace `poll_i2i_result` and `generate_i2i`:

```python
def poll_i2i_result(task_id: str, poll_interval: int = 3, timeout: int = 300,
                    cancel_event=None) -> list[str]:
    """Poll task result until complete. Returns list of image URLs."""
    url = f"{API_BASE}/tasks/{task_id}"
    headers = {"Authorization": f"Bearer {API_KEY}"}
    elapsed = 0
    while elapsed < timeout:
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("Cancelled")
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        data = response.json()
        status = data["data"]["status"]
        print(f"I2I status: {status} ({elapsed}s elapsed)")
        if status == "success":
            result = data["data"]["result"]
            resources = result.get("resources", [])
            urls = [r["url"] for r in resources if "url" in r]
            if not urls and "url" in result:
                urls = [result["url"]]
            if not urls and "images" in result:
                urls = result["images"]
            return urls
        if status == "failed":
            raise RuntimeError(f"Task failed: {data['data'].get('error', 'Unknown error')}")
        time.sleep(poll_interval)
        elapsed += poll_interval
    raise TimeoutError(f"Task did not complete within {timeout} seconds")


def generate_i2i(image_path: str, prompt: str, model_label: str,
                 cancel_event=None) -> list[str]:
    """Generate image(s) from an input image and prompt. Returns image URLs."""
    print(f"Generating I2I with model '{model_label}'...")
    print(f"Image: {image_path}")
    print(f"Prompt: {prompt}\n")
    task_id = submit_i2i_task(image_path, prompt, model_label)
    return poll_i2i_result(task_id, cancel_event=cancel_event)
```

- [ ] **Step 6: Run all tests**

```bash
pytest -v
```
Expected: all pass

- [ ] **Step 7: Commit**

```bash
git add generate_image.py generate_video.py generate_i2i.py tests/test_generate_video.py
git commit -m "feat: add cancel_event support to all poll functions"
```

---

## Task 3: Wire last-used model memory into app.py

**Files:**
- Modify: `app.py`

- [ ] **Step 1: Add settings import to app.py**

At the top of `app.py`, after the existing imports, add:

```python
from settings import load_settings, save_settings
```

- [ ] **Step 2: Add _restore_last_models to App**

Add this method to `App` class, just before `_build_ui`:

```python
def _restore_last_models(self) -> None:
    last = load_settings().get("last_model", {})
    pairs = [
        ("t2i", self.model_var, MODELS),
        ("i2v", self._video_model_var, VIDEO_MODELS),
        ("t2v", self._t2v_model_var, T2V_MODELS),
        ("i2i", self._i2i_model_var, I2I_MODELS),
    ]
    for key, var, models in pairs:
        saved = last.get(key)
        if saved and saved in models:
            var.set(saved)
```

- [ ] **Step 3: Call _restore_last_models at end of __init__**

In `App.__init__`, add after `self._build_ui()`:

```python
self._restore_last_models()
```

- [ ] **Step 4: Save model on each generate — T2I**

In `_on_generate`, just before the `threading.Thread(...)` call, add:

```python
save_settings({"last_model": {"t2i": self.model_var.get()}})
```

- [ ] **Step 5: Save model on each generate — I2V, T2V, I2I**

Same pattern in `_on_video_generate` (key `"i2v"`, var `self._video_model_var`), `_on_t2v_generate` (key `"t2v"`, var `self._t2v_model_var`), `_on_i2i_generate` (key `"i2i"`, var `self._i2i_model_var`).

- [ ] **Step 6: Run app and verify**

```bash
python3 app.py
```
Pick a non-default model, click Generate (or just switch model), quit, reopen — model should be remembered.

- [ ] **Step 7: Commit**

```bash
git add app.py
git commit -m "feat: persist last-used model per tab across restarts"
```

---

## Task 4: Progress bar + cancel — infrastructure

**Files:**
- Modify: `app.py`

- [ ] **Step 1: Add cancel events and elapsed counters to App.__init__**

In `App.__init__`, after `self._i2i_photo = None`, add:

```python
import threading as _threading
self._cancel_t2i = _threading.Event()
self._cancel_i2v = _threading.Event()
self._cancel_t2v = _threading.Event()
self._cancel_i2i = _threading.Event()
self._elapsed_t2i: int | None = None
self._elapsed_i2v: int | None = None
self._elapsed_t2v: int | None = None
self._elapsed_i2i: int | None = None
```

Note: `threading` is already imported at the top of app.py — no new import needed. Remove the `_threading` alias and use `threading.Event()` directly.

- [ ] **Step 2: Add _make_progress_frame helper**

Add after `_make_resolution_menu` in the widget helpers section:

```python
def _make_progress_frame(self, parent, cancel_cmd) -> tuple:
    frame = ctk.CTkFrame(parent, fg_color="transparent")
    bar = ctk.CTkProgressBar(
        frame, mode="indeterminate",
        progress_color=_ACCENT, fg_color=_PILL_BG,
        height=6, corner_radius=3,
    )
    bar.pack(fill="x", pady=(0, 6))
    row = ctk.CTkFrame(frame, fg_color="transparent")
    row.pack(fill="x")
    lbl = ctk.CTkLabel(row, text="Generating… 0s",
                        text_color=_FG2, font=ctk.CTkFont(size=13), anchor="w")
    lbl.pack(side="left", fill="x", expand=True)
    ctk.CTkButton(
        row, text="Cancel", command=cancel_cmd,
        fg_color="transparent", hover_color=_PILL_BG,
        text_color=_RED, border_color=_RED, border_width=1,
        font=ctk.CTkFont(size=12), corner_radius=8, height=28, width=70,
    ).pack(side="right")
    return frame, lbl, bar
```

- [ ] **Step 3: Add _start_progress, _stop_progress, _tick helpers**

Add after `_make_progress_frame`:

```python
def _start_progress(self, frame: ctk.CTkFrame, bar: ctk.CTkProgressBar,
                    lbl: ctk.CTkLabel, elapsed_attr: str) -> None:
    setattr(self, elapsed_attr, 0)
    bar.start()
    frame.pack(fill="x", padx=16, pady=(0, 4))
    self._tick(lbl, elapsed_attr)

def _stop_progress(self, frame: ctk.CTkFrame, bar: ctk.CTkProgressBar,
                   elapsed_attr: str) -> None:
    setattr(self, elapsed_attr, None)
    bar.stop()
    frame.pack_forget()

def _tick(self, lbl: ctk.CTkLabel, elapsed_attr: str) -> None:
    n = getattr(self, elapsed_attr, None)
    if n is None or self._destroyed:
        return
    lbl.configure(text=f"Generating… {n}s")
    setattr(self, elapsed_attr, n + 1)
    self.root.after(1000, self._tick, lbl, elapsed_attr)
```

- [ ] **Step 4: Commit**

```bash
git add app.py
git commit -m "feat: add progress bar infrastructure (helpers, cancel events)"
```

---

## Task 5: Wire progress + cancel into T2I tab

**Files:**
- Modify: `app.py:415-445` (`_build_image_tab` and T2I generation methods)

- [ ] **Step 1: Add progress frame + cancel method to _build_image_tab**

In `_build_image_tab`, after the `self.gen_btn.pack(...)` line and before `self._t2i_status = ...`, add:

```python
# Progress frame wrapper (0-height when hidden)
_t2i_prog_wrap = ctk.CTkFrame(scroll, fg_color="transparent")
_t2i_prog_wrap.pack(fill="x")
self._t2i_progress_frame, self._t2i_elapsed_lbl, self._t2i_bar = \
    self._make_progress_frame(_t2i_prog_wrap, self._on_cancel_t2i)
```

- [ ] **Step 2: Add _on_cancel_t2i method**

Add to App class:

```python
def _on_cancel_t2i(self):
    self._cancel_t2i.set()
```

- [ ] **Step 3: Update _on_generate to start progress and pass cancel_event**

Replace `_on_generate`:

```python
def _on_generate(self):
    prompt = self.prompt_box.get("1.0", "end").strip()
    if not prompt or self._placeholder_active:
        self._set_status("Please enter a prompt.")
        return
    if not MODELS:
        self._set_status("No models available. Check for updates.")
        return
    self._cancel_t2i.clear()
    self.gen_btn.configure(state="disabled")
    self._set_status("")
    self._start_progress(self._t2i_progress_frame, self._t2i_bar,
                         self._t2i_elapsed_lbl, "_elapsed_t2i")
    save_settings({"last_model": {"t2i": self.model_var.get()}})
    self.image_label.configure(image=None, text="")
    self._photo = None
    threading.Thread(target=self._run_generation,
                     args=(prompt, self.model_var.get(), self._cancel_t2i),
                     daemon=True).start()
```

- [ ] **Step 4: Update _run_generation to accept and pass cancel_event**

Replace `_run_generation`:

```python
def _run_generation(self, prompt: str, model_key: str, cancel_event):
    try:
        urls = generate_image(prompt, model_key, cancel_event=cancel_event)
    except InterruptedError:
        self.root.after(0, self._on_t2i_cancelled)
        return
    except Exception as e:
        self.root.after(0, self._on_error, str(e))
        return
    if not urls:
        self.root.after(0, self._on_no_image)
        return
    try:
        r = requests.get(urls[0], timeout=30)
        r.raise_for_status()
        img = Image.open(io.BytesIO(r.content))
    except Exception as e:
        self.root.after(0, self._on_error, f"Failed to download image: {e}")
        return
    self.root.after(0, self._on_success, img)
```

- [ ] **Step 5: Add _on_t2i_cancelled and stop progress in existing handlers**

Add `_on_t2i_cancelled`:

```python
def _on_t2i_cancelled(self):
    if self._destroyed: return
    self._stop_progress(self._t2i_progress_frame, self._t2i_bar, "_elapsed_t2i")
    self._set_status("Cancelled.", _FG2)
    self.gen_btn.configure(state="normal")
```

In `_on_success`, add at start of method body:
```python
self._stop_progress(self._t2i_progress_frame, self._t2i_bar, "_elapsed_t2i")
```

In `_on_no_image`, add at start:
```python
self._stop_progress(self._t2i_progress_frame, self._t2i_bar, "_elapsed_t2i")
```

In `_on_error`, add at start:
```python
self._stop_progress(self._t2i_progress_frame, self._t2i_bar, "_elapsed_t2i")
```

- [ ] **Step 6: Remove save_settings from _on_generate (already added in Step 3)**

(Already included in the replacement above — no extra step needed.)

- [ ] **Step 7: Run app and verify T2I cancel works**

```bash
python3 app.py
```
Start a T2I generation → progress bar appears with ticking counter → click Cancel → bar disappears, status shows "Cancelled."

- [ ] **Step 8: Commit**

```bash
git add app.py
git commit -m "feat: progress bar + cancel for Text→Image tab"
```

---

## Task 6: Wire progress + cancel into I2V tab

**Files:**
- Modify: `app.py` (`_build_video_tab` and I2V generation methods)

- [ ] **Step 1: Add progress frame to _build_video_tab**

In `_build_video_tab`, after `self._video_gen_btn.pack(...)` and before `self._i2v_status = ...`, add:

```python
_i2v_prog_wrap = ctk.CTkFrame(scroll, fg_color="transparent")
_i2v_prog_wrap.pack(fill="x")
self._i2v_progress_frame, self._i2v_elapsed_lbl, self._i2v_bar = \
    self._make_progress_frame(_i2v_prog_wrap, self._on_cancel_i2v)
```

- [ ] **Step 2: Add _on_cancel_i2v**

```python
def _on_cancel_i2v(self):
    self._cancel_i2v.set()
```

- [ ] **Step 3: Update _on_video_generate**

Replace `_on_video_generate`:

```python
def _on_video_generate(self):
    prompt = self._video_prompt_box.get("1.0", "end").strip()
    if not prompt or self._video_placeholder_active:
        self._set_video_status("Please enter a prompt.")
        return
    if not self._image_path:
        self._set_video_status("Please select an input image.")
        return
    if not VIDEO_MODELS:
        self._set_video_status("No models available. Check for updates.")
        return
    self._cancel_i2v.clear()
    self._video_gen_btn.configure(state="disabled")
    self._set_video_status("")
    self._start_progress(self._i2v_progress_frame, self._i2v_bar,
                         self._i2v_elapsed_lbl, "_elapsed_i2v")
    save_settings({"last_model": {"i2v": self._video_model_var.get()}})
    threading.Thread(
        target=self._run_video_generation,
        args=(self._image_path, prompt, self._video_model_var.get(),
              self._duration_var.get(), self._resolution_var.get(),
              self._cancel_i2v),
        daemon=True,
    ).start()
```

- [ ] **Step 4: Update _run_video_generation**

Replace `_run_video_generation`:

```python
def _run_video_generation(self, image_path, prompt, model_label, duration, resolution, cancel_event):
    try:
        url = generate_video_fn(image_path, prompt, model_label, duration, resolution,
                                cancel_event=cancel_event)
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        video_bytes = r.content
    except InterruptedError:
        self.root.after(0, self._on_i2v_cancelled)
        return
    except Exception as e:
        self.root.after(0, self._on_video_error, str(e))
        return
    self.root.after(0, self._on_video_success, video_bytes)
```

- [ ] **Step 5: Add _on_i2v_cancelled and stop progress in existing handlers**

Add:
```python
def _on_i2v_cancelled(self):
    if self._destroyed: return
    self._stop_progress(self._i2v_progress_frame, self._i2v_bar, "_elapsed_i2v")
    self._set_video_status("Cancelled.", _FG2)
    self._video_gen_btn.configure(state="normal")
```

In `_on_video_success`, at start:
```python
self._stop_progress(self._i2v_progress_frame, self._i2v_bar, "_elapsed_i2v")
```

In `_on_video_error`, at start:
```python
self._stop_progress(self._i2v_progress_frame, self._i2v_bar, "_elapsed_i2v")
```

- [ ] **Step 6: Commit**

```bash
git add app.py
git commit -m "feat: progress bar + cancel for Image→Video tab"
```

---

## Task 7: Wire progress + cancel into T2V tab

**Files:**
- Modify: `app.py` (`_build_t2v_tab` and T2V generation methods)

- [ ] **Step 1: Add progress frame to _build_t2v_tab**

In `_build_t2v_tab`, after `self._t2v_gen_btn.pack(...)` and before `self._t2v_status = ...`, add:

```python
_t2v_prog_wrap = ctk.CTkFrame(scroll, fg_color="transparent")
_t2v_prog_wrap.pack(fill="x")
self._t2v_progress_frame, self._t2v_elapsed_lbl, self._t2v_bar = \
    self._make_progress_frame(_t2v_prog_wrap, self._on_cancel_t2v)
```

- [ ] **Step 2: Add _on_cancel_t2v**

```python
def _on_cancel_t2v(self):
    self._cancel_t2v.set()
```

- [ ] **Step 3: Update _on_t2v_generate**

Replace `_on_t2v_generate`:

```python
def _on_t2v_generate(self):
    prompt = self._t2v_prompt_box.get("1.0", "end").strip()
    if not prompt or self._t2v_placeholder_active:
        self._set_t2v_status("Please enter a prompt.")
        return
    if not T2V_MODELS:
        self._set_t2v_status("No models available. Check for updates.")
        return
    self._cancel_t2v.clear()
    self._t2v_gen_btn.configure(state="disabled")
    self._set_t2v_status("")
    self._start_progress(self._t2v_progress_frame, self._t2v_bar,
                         self._t2v_elapsed_lbl, "_elapsed_t2v")
    save_settings({"last_model": {"t2v": self._t2v_model_var.get()}})
    threading.Thread(
        target=self._run_t2v_generation,
        args=(prompt, self._t2v_model_var.get(),
              self._t2v_duration_var.get(), self._t2v_resolution_var.get(),
              self._cancel_t2v),
        daemon=True,
    ).start()
```

- [ ] **Step 4: Update _run_t2v_generation**

Replace `_run_t2v_generation`:

```python
def _run_t2v_generation(self, prompt, model_label, duration, resolution, cancel_event):
    try:
        url = generate_t2v_fn(prompt, model_label, duration, resolution,
                              cancel_event=cancel_event)
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        video_bytes = r.content
    except InterruptedError:
        self.root.after(0, self._on_t2v_cancelled)
        return
    except Exception as e:
        self.root.after(0, self._on_t2v_error, str(e))
        return
    self.root.after(0, self._on_t2v_success, video_bytes)
```

- [ ] **Step 5: Add _on_t2v_cancelled and stop progress in existing handlers**

Add:
```python
def _on_t2v_cancelled(self):
    if self._destroyed: return
    self._stop_progress(self._t2v_progress_frame, self._t2v_bar, "_elapsed_t2v")
    self._set_t2v_status("Cancelled.", _FG2)
    self._t2v_gen_btn.configure(state="normal")
```

In `_on_t2v_success`, at start:
```python
self._stop_progress(self._t2v_progress_frame, self._t2v_bar, "_elapsed_t2v")
```

In `_on_t2v_error`, at start:
```python
self._stop_progress(self._t2v_progress_frame, self._t2v_bar, "_elapsed_t2v")
```

- [ ] **Step 6: Commit**

```bash
git add app.py
git commit -m "feat: progress bar + cancel for Text→Video tab"
```

---

## Task 8: Wire progress + cancel into I2I tab

**Files:**
- Modify: `app.py` (`_build_i2i_tab` and I2I generation methods)

- [ ] **Step 1: Add progress frame to _build_i2i_tab**

In `_build_i2i_tab`, after `self._i2i_gen_btn.pack(...)` and before `self._i2i_status_lbl = ...`, add:

```python
_i2i_prog_wrap = ctk.CTkFrame(scroll, fg_color="transparent")
_i2i_prog_wrap.pack(fill="x")
self._i2i_progress_frame, self._i2i_elapsed_lbl, self._i2i_bar = \
    self._make_progress_frame(_i2i_prog_wrap, self._on_cancel_i2i)
```

- [ ] **Step 2: Add _on_cancel_i2i**

```python
def _on_cancel_i2i(self):
    self._cancel_i2i.set()
```

- [ ] **Step 3: Update _on_i2i_generate**

Replace `_on_i2i_generate`:

```python
def _on_i2i_generate(self):
    prompt = self._i2i_prompt_box.get("1.0", "end").strip()
    if not prompt or self._i2i_placeholder_active:
        self._set_i2i_status("Please enter a prompt.")
        return
    if not self._i2i_image_path:
        self._set_i2i_status("Please select an input image.")
        return
    if not I2I_MODELS:
        self._set_i2i_status("No models available. Check for updates.")
        return
    self._cancel_i2i.clear()
    self._i2i_gen_btn.configure(state="disabled")
    self._set_i2i_status("")
    self._start_progress(self._i2i_progress_frame, self._i2i_bar,
                         self._i2i_elapsed_lbl, "_elapsed_i2i")
    save_settings({"last_model": {"i2i": self._i2i_model_var.get()}})
    self._i2i_result_label.configure(image=None, text="")
    self._i2i_photo = None
    threading.Thread(
        target=self._run_i2i_generation,
        args=(self._i2i_image_path, prompt, self._i2i_model_var.get(),
              self._cancel_i2i),
        daemon=True,
    ).start()
```

- [ ] **Step 4: Update _run_i2i_generation**

Replace `_run_i2i_generation`:

```python
def _run_i2i_generation(self, image_path, prompt, model_label, cancel_event):
    try:
        urls = generate_i2i_fn(image_path, prompt, model_label,
                               cancel_event=cancel_event)
    except InterruptedError:
        self.root.after(0, self._on_i2i_cancelled)
        return
    except Exception as e:
        self.root.after(0, self._on_i2i_error, str(e))
        return
    if not urls:
        self.root.after(0, self._on_i2i_no_image)
        return
    try:
        r = requests.get(urls[0], timeout=30)
        r.raise_for_status()
        img = Image.open(io.BytesIO(r.content))
    except Exception as e:
        self.root.after(0, self._on_i2i_error, f"Failed to download image: {e}")
        return
    self.root.after(0, self._on_i2i_success, img)
```

- [ ] **Step 5: Add _on_i2i_cancelled and stop progress in existing handlers**

Add:
```python
def _on_i2i_cancelled(self):
    if self._destroyed: return
    self._stop_progress(self._i2i_progress_frame, self._i2i_bar, "_elapsed_i2i")
    self._set_i2i_status("Cancelled.", _FG2)
    self._i2i_gen_btn.configure(state="normal")
```

In `_on_i2i_success`, `_on_i2i_no_image`, `_on_i2i_error`, add at start of each:
```python
self._stop_progress(self._i2i_progress_frame, self._i2i_bar, "_elapsed_i2i")
```

- [ ] **Step 6: Run all tests**

```bash
pytest -v
```
Expected: all pass

- [ ] **Step 7: Commit**

```bash
git add app.py
git commit -m "feat: progress bar + cancel for Image→Image tab"
```

---

## Task 9: Drag & drop zone

**Files:**
- Modify: `requirements.txt`
- Modify: `app.py`

- [ ] **Step 1: Install tkinterdnd2**

```bash
pip install tkinterdnd2
```

Expected output: `Successfully installed tkinterdnd2-...`

- [ ] **Step 2: Add tkinterdnd2 to requirements.txt**

Replace contents of `requirements.txt`:

```
requests
Pillow
tkinterdnd2
```

- [ ] **Step 3: Update app.py imports**

At the top of `app.py`, replace:

```python
import tkinter as tk
from tkinter import filedialog
```

with:

```python
import tkinter as tk
from tkinter import filedialog
from tkinterdnd2 import TkinterDnD, DND_FILES
```

- [ ] **Step 4: Add _make_drop_zone helper**

Add after `_make_resolution_menu` in app.py:

```python
def _make_drop_zone(self, parent, path_attr: str, gen_btn_attr: str) -> None:
    zone = ctk.CTkFrame(parent, fg_color=_CARD, corner_radius=10, height=90,
                         border_color=_ACCENT, border_width=2)
    zone.pack(fill="x", padx=16, pady=(0, 10))
    zone.pack_propagate(False)

    lbl = ctk.CTkLabel(zone, text="🖼  Drop image here  or  Browse…",
                        text_color=_ACCENT, font=ctk.CTkFont(size=13), cursor="hand2")
    lbl.place(relx=0.5, rely=0.5, anchor="center")

    VALID_EXT = {".jpg", ".jpeg", ".png", ".webp"}

    def _set_file(path: str) -> None:
        import pathlib as _pl
        path = path.strip().strip("{}")  # tkinterdnd2 wraps spaced paths in {}
        if _pl.Path(path).suffix.lower() not in VALID_EXT:
            return
        setattr(self, path_attr, path)
        import os as _os
        lbl.configure(text=f"📄  {_os.path.basename(path)}    ✕ clear", text_color=_FG)
        getattr(self, gen_btn_attr).configure(state="normal")

    def _clear_file() -> None:
        setattr(self, path_attr, None)
        lbl.configure(text="🖼  Drop image here  or  Browse…", text_color=_ACCENT)
        getattr(self, gen_btn_attr).configure(state="disabled")

    def _on_click(_e=None) -> None:
        if getattr(self, path_attr):
            _clear_file()
        else:
            path = filedialog.askopenfilename(
                title="Select input image",
                filetypes=[("Image files", "*.jpg *.jpeg *.png *.webp"),
                           ("All files", "*.*")],
            )
            if path:
                _set_file(path)

    lbl.bind("<Button-1>", _on_click)
    zone.bind("<Button-1>", _on_click)

    zone.drop_target_register(DND_FILES)
    zone.dnd_bind("<<Drop>>", lambda e: _set_file(e.data))
```

- [ ] **Step 5: Replace _make_picker_row calls with _make_drop_zone**

In `_build_video_tab`, replace:
```python
self._make_picker_row(scroll, "_video_image_label", "_image_path", "_video_gen_btn")
```
with:
```python
self._make_drop_zone(scroll, "_image_path", "_video_gen_btn")
```

In `_build_i2i_tab`, replace:
```python
self._make_picker_row(scroll, "_i2i_image_label", "_i2i_image_path", "_i2i_gen_btn")
```
with:
```python
self._make_drop_zone(scroll, "_i2i_image_path", "_i2i_gen_btn")
```

- [ ] **Step 6: Update main block to use TkinterDnD.Tk**

Replace:
```python
if __name__ == "__main__":
    root = ctk.CTk()
    App(root)
    root.mainloop()
```
with:
```python
if __name__ == "__main__":
    root = TkinterDnD.Tk()
    App(root)
    root.mainloop()
```

- [ ] **Step 7: Update App.__init__ type hint**

Change `def __init__(self, root: ctk.CTk):` to `def __init__(self, root: tk.Tk):`.

- [ ] **Step 8: Run app and verify drag and drop**

```bash
python3 app.py
```
- Switch to Image→Video tab — should see the drop zone
- Drag an image onto it — filename should appear, generate button enables
- Click the label again — should clear the file
- Switch to Image→Image — same behaviour

- [ ] **Step 9: Commit**

```bash
git add app.py requirements.txt
git commit -m "feat: drag-and-drop image zone for I2V and I2I tabs"
```

---

## Task 10: Copy to clipboard

**Files:**
- Modify: `app.py`

- [ ] **Step 1: Add _copy_to_clipboard helper**

Add to App class:

```python
def _copy_to_clipboard(self, img, btn: ctk.CTkButton) -> None:
    import tempfile, subprocess, os
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            tmp_path = f.name
        img.save(tmp_path, format="PNG")
        subprocess.run(
            ["osascript", "-e",
             f'set the clipboard to (read (POSIX file "{tmp_path}") as «class PNGf»)'],
            check=True, capture_output=True,
        )
        os.unlink(tmp_path)
    except Exception:
        return
    btn.configure(text="Copied!")
    self.root.after(1500, lambda: btn.configure(text="Copy"))
```

- [ ] **Step 2: Add Copy button to T2I tab**

In `_build_image_tab`, find the `_save_t2i_btn` line and replace the surrounding area with a button row:

Find:
```python
self._save_t2i_btn = _ghost_btn(scroll, "Save Image…", self._on_save_t2i)
self._save_t2i_btn.configure(state="disabled")
self._save_t2i_btn.pack(anchor="e", padx=16, pady=(0, 6))
```

Replace with:
```python
_t2i_btn_row = ctk.CTkFrame(scroll, fg_color="transparent")
_t2i_btn_row.pack(fill="x", padx=16, pady=(0, 6))
self._save_t2i_btn = _ghost_btn(_t2i_btn_row, "Save Image…", self._on_save_t2i)
self._save_t2i_btn.configure(state="disabled")
self._save_t2i_btn.pack(side="right")
self._copy_t2i_btn = _ghost_btn(_t2i_btn_row, "Copy", lambda: self._copy_to_clipboard(self._t2i_image, self._copy_t2i_btn))
self._copy_t2i_btn.configure(state="disabled")
self._copy_t2i_btn.pack(side="right", padx=(0, 8))
```

- [ ] **Step 3: Enable _copy_t2i_btn in _on_success**

In `_on_success`, after `self._save_t2i_btn.configure(state="normal")`, add:
```python
self._copy_t2i_btn.configure(state="normal")
```

- [ ] **Step 4: Add Copy button to I2I tab**

In `_build_i2i_tab`, find:
```python
self._save_i2i_btn = _ghost_btn(scroll, "Save Image…", self._on_save_i2i)
self._save_i2i_btn.configure(state="disabled")
self._save_i2i_btn.pack(anchor="e", padx=16, pady=(0, 6))
```

Replace with:
```python
_i2i_btn_row = ctk.CTkFrame(scroll, fg_color="transparent")
_i2i_btn_row.pack(fill="x", padx=16, pady=(0, 6))
self._save_i2i_btn = _ghost_btn(_i2i_btn_row, "Save Image…", self._on_save_i2i)
self._save_i2i_btn.configure(state="disabled")
self._save_i2i_btn.pack(side="right")
self._copy_i2i_btn = _ghost_btn(_i2i_btn_row, "Copy", lambda: self._copy_to_clipboard(self._i2i_image, self._copy_i2i_btn))
self._copy_i2i_btn.configure(state="disabled")
self._copy_i2i_btn.pack(side="right", padx=(0, 8))
```

- [ ] **Step 5: Enable _copy_i2i_btn in _on_i2i_success**

In `_on_i2i_success`, after `self._save_i2i_btn.configure(state="normal")`, add:
```python
self._copy_i2i_btn.configure(state="normal")
```

- [ ] **Step 6: Run app and verify**

```bash
python3 app.py
```
Generate a T2I image → "Copy" button appears → click it → button briefly shows "Copied!" → paste in another app (e.g. Preview, Notes) to confirm image is on clipboard.

- [ ] **Step 7: Commit**

```bash
git add app.py
git commit -m "feat: copy image to clipboard for T2I and I2I tabs"
```

---

## Task 11: Open in Player

**Files:**
- Modify: `app.py`

- [ ] **Step 1: Add saved path attributes to App.__init__**

In `App.__init__`, after `self._i2i_photo = None`, add:

```python
self._i2v_saved_path: str | None = None
self._t2v_saved_path: str | None = None
```

- [ ] **Step 2: Add Open in Player button to I2V tab**

In `_build_video_tab`, after `self._i2v_status.pack(...)`, add:

```python
self._open_i2v_btn = _ghost_btn(scroll, "Open in Player",
                                 lambda: self._open_in_player(self._i2v_saved_path))
self._open_i2v_btn.configure(state="disabled")
self._open_i2v_btn.pack(anchor="e", padx=16, pady=(0, 8))
```

- [ ] **Step 3: Add Open in Player button to T2V tab**

In `_build_t2v_tab`, after `self._t2v_status.pack(...)`, add:

```python
self._open_t2v_btn = _ghost_btn(scroll, "Open in Player",
                                 lambda: self._open_in_player(self._t2v_saved_path))
self._open_t2v_btn.configure(state="disabled")
self._open_t2v_btn.pack(anchor="e", padx=16, pady=(0, 8))
```

- [ ] **Step 4: Add _open_in_player helper**

Add to App class:

```python
def _open_in_player(self, path: str | None) -> None:
    if path:
        import subprocess
        subprocess.run(["open", path])
```

- [ ] **Step 5: Enable button and store path in _on_video_success**

In `_on_video_success`, after `self._set_video_status(f"Saved: {save_path}")`, add:

```python
self._i2v_saved_path = save_path
self._open_i2v_btn.configure(state="normal")
```

- [ ] **Step 6: Enable button and store path in _on_t2v_success**

In `_on_t2v_success`, after `self._set_t2v_status(f"Saved: {save_path}")`, add:

```python
self._t2v_saved_path = save_path
self._open_t2v_btn.configure(state="normal")
```

- [ ] **Step 7: Run app and verify**

```bash
python3 app.py
```
Generate a video → save it → "Open in Player" button appears → click it → video opens in QuickTime Player (or system default).

- [ ] **Step 8: Run full test suite**

```bash
pytest -v
```
Expected: all pass

- [ ] **Step 9: Final commit**

```bash
git add app.py
git commit -m "feat: open-in-player button for I2V and T2V tabs"
```
