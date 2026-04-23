import io
import threading
import tkinter as tk
from tkinter import filedialog
from typing import Callable

import customtkinter as ctk
import requests
from PIL import Image

from check_models import find_model_changes
from config import get_api_key
from dialogs import NewModelsDialog
from generate_i2i import generate_i2i as generate_i2i_fn
from model_state import append_log, save_user_models
from models import I2I_MODELS, DEFAULT_I2I_MODEL
from output import auto_save_image
from prompts import add_history
from settings import save_settings
from ui_widgets import (
    _BG, _FG, _FG2, _RED,
    PromptBox, section_label, primary_btn, ghost_btn, combo,
    make_prompt_buttons_row, make_progress_frame, make_bottom_bar,
    make_drop_zone, start_progress, stop_progress, copy_to_clipboard,
)


class I2ITab:
    def __init__(self, frame: ctk.CTkFrame, root: tk.Tk, alive: Callable[[], bool]):
        self._root = root
        self._alive = alive
        self._cancel = threading.Event()
        self._elapsed: list[int | None] = [None]
        self._image_path: str | None = None
        self._image: Image.Image | None = None
        self._photo = None
        self.model_var = tk.StringVar(value=DEFAULT_I2I_MODEL)
        self._compare_mode = False
        self._model_var2 = tk.StringVar(value=DEFAULT_I2I_MODEL)
        self._compare_imgs: list[Image.Image | None] = [None, None]
        self._cmp_photos: list = [None, None]
        self._pending: list[int] = [0]
        self._build(frame)

    def restore_model(self, saved: str | None) -> None:
        if saved and saved in I2I_MODELS:
            self.model_var.set(saved)

    def _build(self, frame: ctk.CTkFrame) -> None:
        self._check_btn, self._check_lbl = make_bottom_bar(frame, self._on_check)
        scroll = ctk.CTkScrollableFrame(frame, fg_color=_BG, corner_radius=0)
        scroll.pack(fill="both", expand=True)

        section_label(scroll, "INPUT IMAGE").pack(fill="x", padx=16, pady=(16, 4))
        make_drop_zone(scroll, on_set=self._on_image_set, on_clear=self._on_image_clear)

        section_label(scroll, "PROMPT").pack(fill="x", padx=16, pady=(0, 4))
        self._prompt = PromptBox(scroll, "Transform into a watercolor painting style")
        self._prompt.pack(fill="x", padx=16, pady=(0, 10))
        make_prompt_buttons_row(scroll, self._root, "i2i", self._prompt)

        # MODEL header row with compare toggle
        model_hdr = ctk.CTkFrame(scroll, fg_color="transparent")
        model_hdr.pack(fill="x", padx=16, pady=(0, 4))
        section_label(model_hdr, "MODEL").pack(side="left")
        self._cmp_toggle_btn = ghost_btn(model_hdr, "⇄ Compare", self._toggle_compare, height=24)
        self._cmp_toggle_btn.pack(side="right")

        self._model_combo = combo(scroll, self.model_var, list(I2I_MODELS.keys()))
        self._model_combo.pack(anchor="w", padx=16, pady=(0, 4))

        # Second model picker — hidden until compare mode is on
        self._cmp_with_lbl = section_label(scroll, "COMPARE WITH")
        self._model_combo2 = combo(scroll, self._model_var2, list(I2I_MODELS.keys()))

        self._gen_btn = primary_btn(scroll, "✦  Generate  ✦", self._on_generate)
        self._gen_btn.configure(state="disabled")
        self._gen_btn.pack(fill="x", padx=16, pady=(8, 8))

        prog_wrap = ctk.CTkFrame(scroll, fg_color="transparent")
        prog_wrap.pack(fill="x")
        self._prog_frame, self._elapsed_lbl, self._bar = make_progress_frame(
            prog_wrap, self._on_cancel)

        self._status_lbl = ctk.CTkLabel(scroll, text="", text_color=_FG2,
                                         wraplength=640, anchor="w",
                                         font=ctk.CTkFont(size=13))
        self._status_lbl.pack(fill="x", padx=16, pady=(0, 4))

        # Single-mode result
        btn_row = ctk.CTkFrame(scroll, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(0, 6))
        self._save_btn = ghost_btn(btn_row, "Save Image…", self._on_save)
        self._save_btn.configure(state="disabled")
        self._save_btn.pack(side="right")
        self._copy_btn = ghost_btn(btn_row, "Copy", self._on_copy)
        self._copy_btn.configure(state="disabled")
        self._copy_btn.pack(side="right", padx=(0, 8))
        self._image_lbl = ctk.CTkLabel(scroll, text="")
        self._image_lbl.pack(pady=(0, 16))

        # Compare-mode result frame — two side-by-side columns
        self._cmp_frame = ctk.CTkFrame(scroll, fg_color="transparent")

        left = ctk.CTkFrame(self._cmp_frame, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=(0, 4))
        self._cmp_left_name = ctk.CTkLabel(left, text="", text_color=_FG2,
                                            font=ctk.CTkFont(size=11), wraplength=300, anchor="w")
        self._cmp_left_name.pack(fill="x", pady=(0, 4))
        self._cmp_left_img = ctk.CTkLabel(left, text="")
        self._cmp_left_img.pack()
        cbl = ctk.CTkFrame(left, fg_color="transparent")
        cbl.pack(fill="x", pady=(4, 0))
        self._cmp_copy_left = ghost_btn(cbl, "Copy", lambda: self._on_copy_compare(0))
        self._cmp_copy_left.configure(state="disabled")
        self._cmp_copy_left.pack(side="right", padx=(0, 6))
        self._cmp_save_left = ghost_btn(cbl, "Save…", lambda: self._on_save_compare(0))
        self._cmp_save_left.configure(state="disabled")
        self._cmp_save_left.pack(side="right")

        right = ctk.CTkFrame(self._cmp_frame, fg_color="transparent")
        right.pack(side="left", fill="both", expand=True, padx=(4, 0))
        self._cmp_right_name = ctk.CTkLabel(right, text="", text_color=_FG2,
                                             font=ctk.CTkFont(size=11), wraplength=300, anchor="w")
        self._cmp_right_name.pack(fill="x", pady=(0, 4))
        self._cmp_right_img = ctk.CTkLabel(right, text="")
        self._cmp_right_img.pack()
        cbr = ctk.CTkFrame(right, fg_color="transparent")
        cbr.pack(fill="x", pady=(4, 0))
        self._cmp_copy_right = ghost_btn(cbr, "Copy", lambda: self._on_copy_compare(1))
        self._cmp_copy_right.configure(state="disabled")
        self._cmp_copy_right.pack(side="right", padx=(0, 6))
        self._cmp_save_right = ghost_btn(cbr, "Save…", lambda: self._on_save_compare(1))
        self._cmp_save_right.configure(state="disabled")
        self._cmp_save_right.pack(side="right")

    # ── drop zone callbacks ───────────────────────────────────────────────────

    def _on_image_set(self, path: str) -> None:
        self._image_path = path
        self._gen_btn.configure(state="normal")

    def _on_image_clear(self) -> None:
        self._image_path = None
        self._gen_btn.configure(state="disabled")

    # ── compare toggle ────────────────────────────────────────────────────────

    def _toggle_compare(self) -> None:
        self._compare_mode = not self._compare_mode
        if self._compare_mode:
            self._cmp_toggle_btn.configure(text="✕ Single")
            self._cmp_with_lbl.pack(fill="x", padx=16, pady=(8, 4))
            self._model_combo2.pack(anchor="w", padx=16, pady=(0, 4))
            self._gen_btn.configure(text="✦  Compare Both  ✦")
            self._image_lbl.configure(image=None, text="")
            self._save_btn.configure(state="disabled")
            self._copy_btn.configure(state="disabled")
        else:
            self._cmp_toggle_btn.configure(text="⇄ Compare")
            self._cmp_with_lbl.pack_forget()
            self._model_combo2.pack_forget()
            self._gen_btn.configure(text="✦  Generate  ✦")
            self._cmp_frame.pack_forget()
            self._compare_imgs = [None, None]

    # ── shared helpers ────────────────────────────────────────────────────────

    def _set_status(self, text: str, color: str = _FG2) -> None:
        self._status_lbl.configure(text=text, text_color=color)

    def _on_cancel(self) -> None:
        self._cancel.set()

    # ── generate ──────────────────────────────────────────────────────────────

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
        if not I2I_MODELS:
            self._set_status("No models available. Check for updates.")
            return
        add_history("i2i", prompt)
        self._cancel.clear()
        self._gen_btn.configure(state="disabled")
        self._set_status("")
        save_settings({"last_model": {"i2i": self.model_var.get()}})
        start_progress(self._root, self._prog_frame, self._bar,
                       self._elapsed_lbl, self._elapsed, self._alive)

        if self._compare_mode:
            self._compare_imgs = [None, None]
            self._pending[0] = 2
            self._cmp_frame.pack_forget()
            self._cmp_left_img.configure(image=None)
            self._cmp_right_img.configure(image=None)
            self._cmp_save_left.configure(state="disabled")
            self._cmp_save_right.configure(state="disabled")
            self._cmp_copy_left.configure(state="disabled")
            self._cmp_copy_right.configure(state="disabled")
            for idx, mkey in enumerate([self.model_var.get(), self._model_var2.get()]):
                threading.Thread(target=self._run_compare,
                                 args=(self._image_path, prompt, mkey, idx),
                                 daemon=True).start()
        else:
            self._image_lbl.configure(image=None, text="")
            self._photo = None
            threading.Thread(
                target=self._run,
                args=(self._image_path, prompt, self.model_var.get()),
                daemon=True,
            ).start()

    # ── single-mode thread ────────────────────────────────────────────────────

    def _run(self, image_path, prompt, model_label) -> None:
        try:
            urls = generate_i2i_fn(image_path, prompt, model_label,
                                   cancel_event=self._cancel)
        except InterruptedError:
            self._root.after(0, self._on_cancelled)
            return
        except Exception as e:
            self._root.after(0, self._on_error, str(e))
            return
        if not urls:
            self._root.after(0, self._on_no_result)
            return
        try:
            r = requests.get(urls[0], timeout=30)
            r.raise_for_status()
            img = Image.open(io.BytesIO(r.content))
        except Exception as e:
            self._root.after(0, self._on_error, f"Failed to download image: {e}")
            return
        self._root.after(0, self._on_success, img)

    # ── compare-mode thread ───────────────────────────────────────────────────

    def _run_compare(self, image_path: str, prompt: str,
                     model_label: str, idx: int) -> None:
        try:
            urls = generate_i2i_fn(image_path, prompt, model_label,
                                   cancel_event=self._cancel)
        except InterruptedError:
            self._root.after(0, self._on_cancelled)
            return
        except Exception as e:
            self._root.after(0, self._on_compare_error, str(e))
            return
        if not urls:
            self._root.after(0, self._on_compare_error, "No image returned.")
            return
        try:
            r = requests.get(urls[0], timeout=30)
            r.raise_for_status()
            img = Image.open(io.BytesIO(r.content))
        except Exception as e:
            self._root.after(0, self._on_compare_error, f"Failed to download image: {e}")
            return
        self._root.after(0, self._on_compare_result, img, idx, model_label)

    # ── callbacks: single mode ────────────────────────────────────────────────

    def _on_cancelled(self) -> None:
        if not self._alive(): return
        self._pending[0] = 0
        stop_progress(self._prog_frame, self._bar, self._elapsed)
        self._set_status("Cancelled.")
        self._gen_btn.configure(state="normal")

    def _on_success(self, img: Image.Image) -> None:
        if not self._alive(): return
        stop_progress(self._prog_frame, self._bar, self._elapsed)
        self._image = img
        saved = auto_save_image(img)
        w, h = img.size
        scale = min(660 / w, 400 / h, 1.0)
        display = img.resize((round(w * scale), round(h * scale)), Image.LANCZOS) \
            if scale < 1.0 else img
        self._photo = ctk.CTkImage(light_image=display, size=display.size)
        self._image_lbl.configure(image=self._photo, text="")
        self._set_status(f"Done! Auto-saved → {saved}")
        self._gen_btn.configure(state="normal")
        self._save_btn.configure(state="normal")
        self._copy_btn.configure(state="normal")

    def _on_no_result(self) -> None:
        if not self._alive(): return
        stop_progress(self._prog_frame, self._bar, self._elapsed)
        self._set_status("No image returned.")
        self._gen_btn.configure(state="normal")

    def _on_error(self, msg: str) -> None:
        if not self._alive(): return
        stop_progress(self._prog_frame, self._bar, self._elapsed)
        self._set_status(msg, _RED)
        self._gen_btn.configure(state="normal")

    # ── callbacks: compare mode ───────────────────────────────────────────────

    def _on_compare_result(self, img: Image.Image, idx: int, model_key: str) -> None:
        if not self._alive(): return
        self._compare_imgs[idx] = img
        auto_save_image(img)
        self._pending[0] -= 1
        if self._pending[0] <= 0:
            stop_progress(self._prog_frame, self._bar, self._elapsed)
            self._show_compare_results()
            self._set_status("Done! Both images auto-saved.")
            self._gen_btn.configure(state="normal")

    def _on_compare_error(self, msg: str) -> None:
        if not self._alive(): return
        self._pending[0] = 0
        stop_progress(self._prog_frame, self._bar, self._elapsed)
        self._set_status(msg, _RED)
        self._gen_btn.configure(state="normal")

    def _show_compare_results(self) -> None:
        pairs = [
            (self._compare_imgs[0], self._cmp_left_img, self._cmp_left_name,
             self._cmp_save_left, self._cmp_copy_left, self.model_var.get()),
            (self._compare_imgs[1], self._cmp_right_img, self._cmp_right_name,
             self._cmp_save_right, self._cmp_copy_right, self._model_var2.get()),
        ]
        for i, (img, img_lbl, name_lbl, save_btn, copy_btn, mkey) in enumerate(pairs):
            if img is None:
                continue
            w, h = img.size
            scale = min(320 / w, 320 / h, 1.0)
            display = img.resize((round(w * scale), round(h * scale)), Image.LANCZOS) \
                if scale < 1.0 else img
            photo = ctk.CTkImage(light_image=display, size=display.size)
            self._cmp_photos[i] = photo
            img_lbl.configure(image=photo)
            name_lbl.configure(text=mkey)
            save_btn.configure(state="normal")
            copy_btn.configure(state="normal")
        self._cmp_frame.pack(fill="x", padx=16, pady=(0, 16))

    # ── save / copy ───────────────────────────────────────────────────────────

    def _on_save(self) -> None:
        if self._image is None: return
        path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG image", "*.png"), ("JPEG image", "*.jpg"), ("All files", "*.*")],
            initialfile="output.png",
        )
        if path:
            self._image.save(path)
            self._set_status(f"Saved: {path}")

    def _on_copy(self) -> None:
        if self._image is None: return
        copy_to_clipboard(self._root, self._image, self._copy_btn)

    def _on_save_compare(self, idx: int) -> None:
        img = self._compare_imgs[idx]
        if img is None: return
        path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG image", "*.png"), ("JPEG image", "*.jpg"), ("All files", "*.*")],
            initialfile=f"compare_{idx + 1}.png",
        )
        if path:
            img.save(path)
            self._set_status(f"Saved: {path}")

    def _on_copy_compare(self, idx: int) -> None:
        img = self._compare_imgs[idx]
        btn = [self._cmp_copy_left, self._cmp_copy_right][idx]
        if img is None: return
        copy_to_clipboard(self._root, img, btn)

    # ── model check ───────────────────────────────────────────────────────────

    def _on_check(self) -> None:
        self._check_btn.configure(state="disabled", text="Checking…")
        threading.Thread(target=self._run_check, daemon=True).start()

    def _run_check(self) -> None:
        try:
            new, removed = find_model_changes(dict(I2I_MODELS), "i2i")
        except Exception as e:
            self._root.after(0, self._on_check_error, str(e))
            return
        self._root.after(0, self._on_check_done, new, removed)

    def _on_check_done(self, new, removed) -> None:
        self._check_btn.configure(state="normal", text="Check for updates")
        append_log([f"CHECK I2I: {len(new)} new, {len(removed)} removed"])
        if not new and not removed:
            self._check_lbl.configure(text="Model list is up to date.")
            return
        self._check_lbl.configure(text="")
        NewModelsDialog(self._root, new, removed, "Image → Image", self._apply_changes)

    def _apply_changes(self, to_add, to_remove) -> None:
        log_lines = []
        for label, api_path in to_add:
            I2I_MODELS[label] = api_path
            log_lines.append(f"ADDED I2I: {label} ({api_path})")
        for label, api_path in to_remove:
            I2I_MODELS.pop(label, None)
            log_lines.append(f"REMOVED I2I: {label} ({api_path})")
        if log_lines: append_log(log_lines)
        if self.model_var.get() not in I2I_MODELS:
            self.model_var.set(next(iter(I2I_MODELS)) if I2I_MODELS else "")
        self._model_combo.configure(values=list(I2I_MODELS.keys()))
        self._model_combo2.configure(values=list(I2I_MODELS.keys()))
        parts = [*(["Added " + str(len(to_add))] if to_add else []),
                 *(["Removed " + str(len(to_remove))] if to_remove else [])]
        if parts: self._check_lbl.configure(text=f"{', '.join(parts)} model(s).")
        save_user_models()

    def _on_check_error(self, msg: str) -> None:
        self._check_btn.configure(state="normal", text="Check for updates")
        self._check_lbl.configure(text=f"Could not reach Modellix docs. ({msg})")
