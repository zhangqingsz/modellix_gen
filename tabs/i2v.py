import threading
import tkinter as tk
from typing import Callable

import customtkinter as ctk
import requests

from check_models import find_model_changes
from config import get_api_key
from dialogs import NewModelsDialog
from generate_video import generate_video as generate_video_fn
from model_state import append_log, save_user_models
from models import VIDEO_MODELS, DEFAULT_VIDEO_MODEL
from output import auto_save_video
from prompts import add_history
from settings import save_settings
from ui_widgets import (
    _BG, _FG2, _RED,
    PromptBox, section_label, primary_btn, ghost_btn, combo,
    make_prompt_buttons_row, make_progress_frame, make_bottom_bar,
    make_spinbox_row, make_resolution_menu, make_drop_zone,
    start_progress, stop_progress, open_in_player,
)


class I2VTab:
    def __init__(self, frame: ctk.CTkFrame, root: tk.Tk, alive: Callable[[], bool]):
        self._root = root
        self._alive = alive
        self._cancel = threading.Event()
        self._elapsed: list[int | None] = [None]
        self._image_path: str | None = None
        self._saved_path: str | None = None
        self.model_var = tk.StringVar(value=DEFAULT_VIDEO_MODEL)
        self._duration_var = tk.IntVar(value=5)
        self._resolution_var = tk.StringVar(value="720p")
        self._build(frame)

    def restore_model(self, saved: str | None) -> None:
        if saved and saved in VIDEO_MODELS:
            self.model_var.set(saved)

    def _build(self, frame: ctk.CTkFrame) -> None:
        self._check_btn, self._check_lbl = make_bottom_bar(frame, self._on_check)
        scroll = ctk.CTkScrollableFrame(frame, fg_color=_BG, corner_radius=0)
        scroll.pack(fill="both", expand=True)

        section_label(scroll, "INPUT IMAGE").pack(fill="x", padx=16, pady=(16, 4))
        make_drop_zone(scroll, on_set=self._on_image_set, on_clear=self._on_image_clear)

        section_label(scroll, "PROMPT").pack(fill="x", padx=16, pady=(0, 4))
        self._prompt = PromptBox(scroll, "The cat slowly turns its head and blinks")
        self._prompt.pack(fill="x", padx=16, pady=(0, 10))
        make_prompt_buttons_row(scroll, self._root, "i2v", self._prompt)

        section_label(scroll, "NEGATIVE PROMPT (optional)").pack(fill="x", padx=16, pady=(0, 4))
        self._neg_prompt = PromptBox(scroll, "What to avoid, e.g. camera shake, blurry", height=60)
        self._neg_prompt.pack(fill="x", padx=16, pady=(0, 10))

        section_label(scroll, "DURATION (SECONDS)").pack(fill="x", padx=16, pady=(0, 4))
        make_spinbox_row(scroll, self._duration_var, 4, 15)

        section_label(scroll, "RESOLUTION").pack(fill="x", padx=16, pady=(0, 4))
        make_resolution_menu(scroll, self._resolution_var)

        section_label(scroll, "MODEL").pack(fill="x", padx=16, pady=(0, 4))
        self._model_combo = combo(scroll, self.model_var, list(VIDEO_MODELS.keys()))
        self._model_combo.pack(anchor="w", padx=16, pady=(0, 12))

        self._gen_btn = primary_btn(scroll, "✦  Generate Video  ✦", self._on_generate)
        self._gen_btn.configure(state="disabled")
        self._gen_btn.pack(fill="x", padx=16, pady=(0, 8))

        prog_wrap = ctk.CTkFrame(scroll, fg_color="transparent")
        prog_wrap.pack(fill="x")
        self._prog_frame, self._elapsed_lbl, self._bar = make_progress_frame(
            prog_wrap, self._on_cancel)

        self._status_lbl = ctk.CTkLabel(scroll, text="", text_color=_FG2,
                                         wraplength=640, anchor="w",
                                         font=ctk.CTkFont(size=13))
        self._status_lbl.pack(fill="x", padx=16, pady=(0, 16))

        self._open_btn = ghost_btn(scroll, "Open in Player",
                                    lambda: open_in_player(self._saved_path))
        self._open_btn.configure(state="disabled")
        self._open_btn.pack(anchor="e", padx=16, pady=(0, 8))

    def _on_image_set(self, path: str) -> None:
        self._image_path = path
        self._gen_btn.configure(state="normal")

    def _on_image_clear(self) -> None:
        self._image_path = None
        self._gen_btn.configure(state="disabled")

    def _set_status(self, text: str, color: str = _FG2) -> None:
        self._status_lbl.configure(text=text, text_color=color)

    def _on_cancel(self) -> None:
        self._cancel.set()

    def _on_generate(self) -> None:
        prompt = self._prompt.get_text()
        if not prompt:
            self._set_status("Please enter a prompt.")
            return
        if not self._image_path:
            self._set_status("Please select an input image.")
            return
        if not get_api_key():
            self._set_status("No API key — click '🔑 Change API Key' in the footer.", _RED)
            return
        if not VIDEO_MODELS:
            self._set_status("No models available. Check for updates.")
            return
        neg = self._neg_prompt.get_text()
        add_history("i2v", prompt)
        self._cancel.clear()
        self._gen_btn.configure(state="disabled")
        self._set_status("")
        start_progress(self._root, self._prog_frame, self._bar,
                       self._elapsed_lbl, self._elapsed, self._alive)
        save_settings({"last_model": {"i2v": self.model_var.get()}})
        threading.Thread(
            target=self._run,
            args=(self._image_path, prompt, self.model_var.get(),
                  self._duration_var.get(), self._resolution_var.get(), neg),
            daemon=True,
        ).start()

    def _run(self, image_path, prompt, model_label, duration, resolution, neg=None) -> None:
        try:
            url = generate_video_fn(image_path, prompt, model_label, duration, resolution,
                                    cancel_event=self._cancel, negative_prompt=neg)
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            video_bytes = r.content
        except InterruptedError:
            self._root.after(0, self._on_cancelled)
            return
        except Exception as e:
            self._root.after(0, self._on_error, str(e))
            return
        self._root.after(0, self._on_success, video_bytes)

    def _on_cancelled(self) -> None:
        if not self._alive(): return
        stop_progress(self._prog_frame, self._bar, self._elapsed)
        self._set_status("Cancelled.")
        self._gen_btn.configure(state="normal")

    def _on_success(self, video_bytes: bytes) -> None:
        if not self._alive(): return
        stop_progress(self._prog_frame, self._bar, self._elapsed)
        saved = auto_save_video(video_bytes)
        self._saved_path = str(saved)
        self._set_status(f"Done! Auto-saved → {saved}")
        self._open_btn.configure(state="normal")
        self._gen_btn.configure(state="normal")

    def _on_error(self, msg: str) -> None:
        if not self._alive(): return
        stop_progress(self._prog_frame, self._bar, self._elapsed)
        self._set_status(msg, _RED)
        self._gen_btn.configure(state="normal")

    def _on_check(self) -> None:
        self._check_btn.configure(state="disabled", text="Checking…")
        threading.Thread(target=self._run_check, daemon=True).start()

    def _run_check(self) -> None:
        try:
            new, removed = find_model_changes(dict(VIDEO_MODELS), "i2v")
        except Exception as e:
            self._root.after(0, self._on_check_error, str(e))
            return
        self._root.after(0, self._on_check_done, new, removed)

    def _on_check_done(self, new, removed) -> None:
        self._check_btn.configure(state="normal", text="Check for updates")
        append_log([f"CHECK I2V: {len(new)} new, {len(removed)} removed"])
        if not new and not removed:
            self._check_lbl.configure(text="Model list is up to date.")
            return
        self._check_lbl.configure(text="")
        NewModelsDialog(self._root, new, removed, "Image → Video", self._apply_changes)

    def _apply_changes(self, to_add, to_remove) -> None:
        log_lines = []
        for label, api_path in to_add:
            VIDEO_MODELS[label] = api_path
            log_lines.append(f"ADDED I2V: {label} ({api_path})")
        for label, api_path in to_remove:
            VIDEO_MODELS.pop(label, None)
            log_lines.append(f"REMOVED I2V: {label} ({api_path})")
        if log_lines: append_log(log_lines)
        if self.model_var.get() not in VIDEO_MODELS:
            self.model_var.set(next(iter(VIDEO_MODELS)) if VIDEO_MODELS else "")
        self._model_combo.configure(values=list(VIDEO_MODELS.keys()))
        parts = [*(["Added " + str(len(to_add))] if to_add else []),
                 *(["Removed " + str(len(to_remove))] if to_remove else [])]
        if parts: self._check_lbl.configure(text=f"{', '.join(parts)} model(s).")
        save_user_models()

    def _on_check_error(self, msg: str) -> None:
        self._check_btn.configure(state="normal", text="Check for updates")
        self._check_lbl.configure(text=f"Could not reach Modellix docs. ({msg})")
