# Group A — UX Improvements Design

**Date:** 2026-04-21  
**Scope:** Progress bar, Cancel button, Drag & drop, Copy to clipboard, Open in Player, Last used model memory

---

## Architecture

Two files change:

**New `settings.py`**  
Handles all user preference persistence. Loads/saves `user_settings.json` alongside the existing `user_models.json`. Exposes two functions:
- `load_settings() → dict`
- `save_settings(data: dict)`

**`app.py`**  
All UI changes land here. `_make_picker_row()` is replaced by `_make_drop_zone()`. Each tab gains a progress frame that swaps in during generation. Cancel uses one `threading.Event` per tab. Root window type changes to `TkinterDnD.Tk` (from `tkinterdnd2`) to enable drag-and-drop.

No other files are created or modified.

---

## Feature: Progress Bar + Cancel Button

During generation, the status label is replaced by an inline progress frame containing:
- A `CTkProgressBar` in indeterminate (pulsing) mode
- An elapsed time label ticking every second via `root.after(1000, ...)` — format: `"Generating… 23s"`
- A **Cancel** button (ghost style, red text) inline to the right

**Cancel behaviour:**
- One `threading.Event` per tab: `_cancel_t2i`, `_cancel_i2v`, `_cancel_t2v`, `_cancel_i2i`
- Clicking Cancel sets the event
- The poll loop in the background thread checks `cancel_event.is_set()` each 3s iteration and exits early
- On cancel: status shows `"Cancelled."`, generate button re-enables, progress frame hides
- On success or error: same — progress frame hides, normal status text returns

No shared cancel state between tabs.

---

## Feature: Drag & Drop Zone

`_make_picker_row()` is replaced by `_make_drop_zone()`, used by both I2V and I2I tabs.

**Visual:**  
A `CTkFrame` (90px tall, `_ACCENT`-colored dashed border via canvas underlay) containing a centered image icon + `"Drop image here  or  Browse…"` label.

**Interactions:**
- Click anywhere → opens file dialog (same behaviour as old Browse button)
- Drag a file onto the zone → validates extension (`.jpg .jpeg .png .webp`), sets path, updates label to filename, enables generate button
- After file selected: zone shows filename + a small `✕` clear button to reset

**Integration:**  
`tkinterdnd2` is added to `requirements.txt`. The `if __name__ == "__main__"` block changes from `ctk.CTk()` to `TkinterDnD.Tk()` as the root window — customtkinter widgets work with any `tk.Tk` subclass, so all existing CTk widgets continue to work unchanged. `ctk.set_appearance_mode()` and `ctk.set_default_color_theme()` are called on startup as before.

---

## Feature: Copy to Clipboard

Applies to T2I and I2I tabs (images only).

**UI:** A `"Copy"` ghost button appears next to `"Save Image…"` after successful generation. Hidden until an image is available.

**Implementation (macOS):**
1. Save the PIL image to a temp PNG file
2. Run: `osascript -e 'set the clipboard to (read (POSIX file "<path>") as «class PNGf»)'`
3. Delete the temp file

**Feedback:** Button label changes to `"Copied!"` for 1.5s then resets to `"Copy"`.

---

## Feature: Open in Player

Applies to I2V and T2V tabs (videos only).

**UI:** An `"Open in Player"` ghost button appears after a video is saved successfully. Hidden until a video has been saved in the current session.

**State:** Save path stored in `_i2v_saved_path` and `_t2v_saved_path` instance attributes.

**Implementation:** `subprocess.run(["open", path])` — launches macOS default video player.

---

## Feature: Last Used Model Memory

**Storage:** `user_settings.json` in the project root:

```json
{
  "last_model": {
    "t2i": "ByteDance — Seedream 4.5",
    "i2v": "ByteDance — Seedance 2.0 I2V",
    "t2v": "ByteDance — Seedance 1.5 Pro T2V",
    "i2i": "ByteDance — Seedream 4.5 I2I"
  }
}
```

**On startup:** `load_settings()` reads the file; each tab's model `StringVar` is set to the stored value only if that model still exists in the current model list (guards against removed models).

**On generate:** `save_settings()` writes the currently selected model for that tab immediately before dispatching the generation thread.

**`settings.py`** is ~30 lines. `app.py` imports `load_settings` and `save_settings` only.

---

## Dependencies Added

| Package | Purpose |
|---------|---------|
| `tkinterdnd2` | Native drag-and-drop support for Tkinter |

---

## Out of Scope

- Windows/Linux clipboard (macOS `osascript` only for now)
- Windows/Linux drag-and-drop differences (handled by `tkinterdnd2` cross-platform)
- Cancelling the server-side task via API call (not supported by Modellix API)
