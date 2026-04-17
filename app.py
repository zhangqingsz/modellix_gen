"""
ModellixGen — Tkinter UI
Run: python3 app.py
"""

import io
import json
import os
import pathlib
import threading
import tkinter as tk
from tkinter import filedialog, ttk

import requests
from PIL import Image, ImageTk

from generate_image import generate_image
from generate_video import generate_video as generate_video_fn, generate_t2v as generate_t2v_fn
from generate_i2i import generate_i2i as generate_i2i_fn
from models import (
    MODELS, VIDEO_MODELS, T2V_MODELS, I2I_MODELS,
    DEFAULT_VIDEO_MODEL, DEFAULT_T2V_MODEL, DEFAULT_I2I_MODEL,
)
from check_models import find_model_changes

USER_MODELS_FILE = pathlib.Path(__file__).parent / "user_models.json"
MODEL_LOG_FILE = pathlib.Path(__file__).parent / "model_updates.log"


def _load_user_models() -> None:
    """Replace model dicts with saved state if the file exists."""
    if not USER_MODELS_FILE.exists():
        return
    try:
        data = json.loads(USER_MODELS_FILE.read_text(encoding="utf-8"))
        if "t2i" in data:
            MODELS.clear()
            MODELS.update(data["t2i"])
        if "i2v" in data:
            VIDEO_MODELS.clear()
            VIDEO_MODELS.update(data["i2v"])
        if "t2v" in data:
            T2V_MODELS.clear()
            T2V_MODELS.update(data["t2v"])
        if "i2i" in data:
            I2I_MODELS.clear()
            I2I_MODELS.update(data["i2i"])
    except Exception:
        pass  # corrupt file — silently fall back to hardcoded defaults


def _append_log(lines: list[str]) -> None:
    """Append timestamped lines to the model update log."""
    import datetime
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with MODEL_LOG_FILE.open("a", encoding="utf-8") as f:
            for line in lines:
                f.write(f"[{ts}] {line}\n")
    except Exception:
        pass


def _save_user_models() -> None:
    """Persist current model dicts to disk."""
    try:
        USER_MODELS_FILE.write_text(
            json.dumps(
                {
                    "t2i": dict(MODELS),
                    "i2v": dict(VIDEO_MODELS),
                    "t2v": dict(T2V_MODELS),
                    "i2i": dict(I2I_MODELS),
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    except Exception:
        pass


_load_user_models()


class NewModelsDialog(tk.Toplevel):
    """Modal checklist dialog for selecting new models to add."""

    def __init__(
        self,
        parent: tk.Tk,
        new_t2i: list,
        new_i2v: list,
        removed_t2i: list,
        removed_i2v: list,
        on_apply,
    ):
        super().__init__(parent)
        self.transient(parent)
        self.title("New Models Available")
        self.resizable(True, True)
        self.minsize(500, 350)
        self._vars: dict = {}
        self._remove_vars: dict = {}
        self._on_add = on_apply
        self._build(new_t2i, new_i2v, removed_t2i, removed_i2v)
        self.update_idletasks()
        pw = parent.winfo_rootx() + parent.winfo_width() // 2
        ph = parent.winfo_rooty() + parent.winfo_height() // 2
        w = self.winfo_width()
        h = self.winfo_height()
        self.geometry(f"+{pw - w // 2}+{ph - h // 2}")
        self.grab_set()
        self.focus_set()

    def _build(self, new_t2i: list, new_i2v: list, removed_t2i: list, removed_i2v: list):
        tk.Label(self, text="New models found:", font=("Helvetica", 12, "bold")).pack(
            anchor="w", padx=16, pady=(12, 4)
        )

        # Scrollable checklist
        container = tk.Frame(self)
        container.pack(fill="both", expand=True, padx=16)

        canvas = tk.Canvas(container, width=480, height=280)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas)
        inner.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind("<MouseWheel>", _on_mousewheel)
        inner.bind("<MouseWheel>", _on_mousewheel)

        def _add_section(title: str, entries: list):
            tk.Label(inner, text=title, font=("Helvetica", 10, "bold"), fg="gray").pack(
                anchor="w", pady=(8, 2)
            )
            for label, api_path in entries:
                var = tk.BooleanVar(value=True)
                self._vars[(label, api_path)] = var
                tk.Checkbutton(inner, text=label, variable=var, anchor="w").pack(
                    fill="x", padx=4
                )

        if new_t2i:
            _add_section("Text \u2192 Image", new_t2i)
        if new_i2v:
            _add_section("Image \u2192 Video", new_i2v)

        def _add_removed_section(title: str, entries: list):
            tk.Label(inner, text=title, font=("Helvetica", 10, "bold"), fg="#cc4444").pack(
                anchor="w", pady=(8, 2)
            )
            for label, api_path in entries:
                var = tk.BooleanVar(value=False)
                self._remove_vars[(label, api_path)] = var
                tk.Checkbutton(inner, text=label, variable=var, anchor="w",
                               fg="#cc4444").pack(fill="x", padx=4)

        if removed_t2i:
            _add_removed_section("Removed \u2014 Text \u2192 Image", removed_t2i)
        if removed_i2v:
            _add_removed_section("Removed \u2014 Image \u2192 Video", removed_i2v)

        # Buttons
        btn_row = tk.Frame(self)
        btn_row.pack(fill="x", padx=16, pady=10)
        tk.Button(btn_row, text="Check All", command=self._select_all).pack(side="left")
        tk.Button(btn_row, text="Uncheck All", command=self._deselect_all).pack(side="left", padx=6)
        tk.Button(
            btn_row,
            text="Apply Changes",
            command=self._apply_changes,
            font=("Helvetica", 11, "bold"),
        ).pack(side="right")

    def _select_all(self):
        for var in self._vars.values():
            var.set(True)
        for var in self._remove_vars.values():
            var.set(True)

    def _deselect_all(self):
        for var in self._vars.values():
            var.set(False)
        for var in self._remove_vars.values():
            var.set(False)

    def _apply_changes(self):
        to_add = [
            (label, api_path)
            for (label, api_path), var in self._vars.items()
            if var.get()
        ]
        to_remove = [
            (label, api_path)
            for (label, api_path), var in self._remove_vars.items()
            if var.get()
        ]
        if not to_add and not to_remove:
            return
        self._on_add(to_add, to_remove)
        self.destroy()


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("ModellixGen")
        self.root.resizable(False, False)
        self.root.geometry("680x680")

        self._photo = None
        self._destroyed = False
        self._placeholder_active = True
        self._video_placeholder_active = True
        self._image_path: str | None = None

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_ui()

    def _build_ui(self):
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=8)

        image_tab = ttk.Frame(self.notebook)
        video_tab = ttk.Frame(self.notebook)
        t2v_tab = ttk.Frame(self.notebook)
        i2i_tab = ttk.Frame(self.notebook)
        self.notebook.add(image_tab, text="Text → Image")
        self.notebook.add(video_tab, text="Image → Video")
        self.notebook.add(t2v_tab, text="Text → Video")
        self.notebook.add(i2i_tab, text="Image → Image")

        self._build_image_tab(image_tab)
        self._build_video_tab(video_tab)
        self._build_t2v_tab(t2v_tab)
        self._build_i2i_tab(i2i_tab)

    def _build_image_tab(self, tab: ttk.Frame):
        pad = {"padx": 16, "pady": 6}

        # Bottom bar (packed first so it anchors to the bottom)
        bottom_bar = tk.Frame(tab)
        bottom_bar.pack(side="bottom", fill="x", padx=16, pady=8)
        self._check_t2i_btn = tk.Button(
            bottom_bar,
            text="Check for updates",
            command=self._on_check_t2i,
            cursor="hand2",
        )
        self._check_t2i_btn.pack(side="right")
        self._check_t2i_label = tk.Label(bottom_bar, text="", fg="gray", anchor="w")
        self._check_t2i_label.pack(side="left", fill="x", expand=True)

        tk.Label(
            tab,
            text="ModellixGen",
            font=("Helvetica", 16, "bold"),
        ).pack(**pad)

        tk.Label(tab, text="Prompt:", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16)
        self.prompt_box = tk.Text(tab, width=72, height=4, wrap="word")
        self.prompt_box.pack(**pad)
        self._set_placeholder()

        tk.Label(tab, text="Model:", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16)
        model_labels = list(MODELS.keys())
        self.model_var = tk.StringVar(value=model_labels[0])
        self._model_combo = ttk.Combobox(
            tab, textvariable=self.model_var, values=model_labels, state="readonly", width=58, height=25
        )
        self._model_combo.pack(padx=16, pady=6, anchor="w")

        self.gen_btn = tk.Button(
            tab,
            text="✦  Generate  ✦",
            command=self._on_generate,
            font=("Helvetica", 15, "bold"),
            padx=20,
            pady=10,
            relief="raised",
            bd=3,
            cursor="hand2",
        )
        self.gen_btn.pack(padx=16, pady=12, fill="x")

        self.status_box = tk.Text(
            tab, height=2, wrap="word", relief="flat",
            font=("Helvetica", 11), fg="gray", state="disabled",
        )
        self.status_box.pack(padx=16, pady=4, fill="x")

        self.image_label = tk.Label(tab)
        self.image_label.pack(**pad)

    def _build_video_tab(self, tab: ttk.Frame):
        pad = {"padx": 16, "pady": 6}

        # Bottom bar
        bottom_bar = tk.Frame(tab)
        bottom_bar.pack(side="bottom", fill="x", padx=16, pady=8)
        self._check_i2v_btn = tk.Button(
            bottom_bar,
            text="Check for updates",
            command=self._on_check_i2v,
            cursor="hand2",
        )
        self._check_i2v_btn.pack(side="right")
        self._check_i2v_label = tk.Label(bottom_bar, text="", fg="gray", anchor="w")
        self._check_i2v_label.pack(side="left", fill="x", expand=True)

        # Image picker
        tk.Label(tab, text="Input Image:", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16, pady=(12, 0))
        picker_frame = tk.Frame(tab)
        picker_frame.pack(fill="x", padx=16, pady=4)
        self._video_image_label = tk.Label(picker_frame, text="No file selected", fg="gray", anchor="w")
        self._video_image_label.pack(side="left", fill="x", expand=True)
        tk.Button(picker_frame, text="Browse…", command=self._on_pick_image).pack(side="right")

        # Prompt
        tk.Label(tab, text="Prompt:", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16)
        self._video_prompt_box = tk.Text(tab, width=72, height=4, wrap="word")
        self._video_prompt_box.pack(**pad)
        self._set_video_placeholder()

        # Duration
        tk.Label(tab, text="Duration (seconds):", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16)
        self._duration_var = tk.IntVar(value=5)
        ttk.Spinbox(tab, from_=4, to=15, textvariable=self._duration_var, width=6).pack(
            padx=16, pady=4, anchor="w"
        )

        # Resolution
        tk.Label(tab, text="Resolution:", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16)
        self._resolution_var = tk.StringVar(value="720p")
        ttk.OptionMenu(tab, self._resolution_var, "720p", "720p", "480p").pack(
            padx=16, pady=4, anchor="w"
        )

        # Model
        tk.Label(tab, text="Model:", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16)
        video_model_labels = list(VIDEO_MODELS.keys())
        self._video_model_var = tk.StringVar(value=DEFAULT_VIDEO_MODEL)
        self._video_model_combo = ttk.Combobox(
            tab, textvariable=self._video_model_var, values=video_model_labels, state="readonly", width=44, height=25
        )
        self._video_model_combo.pack(padx=16, pady=4, anchor="w")

        # Generate button (disabled until image is picked)
        self._video_gen_btn = tk.Button(
            tab,
            text="✦  Generate Video  ✦",
            command=self._on_video_generate,
            font=("Helvetica", 15, "bold"),
            padx=20,
            pady=10,
            relief="raised",
            bd=3,
            cursor="hand2",
            state="disabled",
        )
        self._video_gen_btn.pack(padx=16, pady=12, fill="x")

        # Status
        self._video_status_box = tk.Text(
            tab, height=2, wrap="word", relief="flat",
            font=("Helvetica", 11), fg="gray", state="disabled",
        )
        self._video_status_box.pack(padx=16, pady=4, fill="x")

    def _build_t2v_tab(self, tab: ttk.Frame):
        pad = {"padx": 16, "pady": 6}

        # Bottom bar
        bottom_bar = tk.Frame(tab)
        bottom_bar.pack(side="bottom", fill="x", padx=16, pady=8)
        self._check_t2v_btn = tk.Button(
            bottom_bar,
            text="Check for updates",
            command=self._on_check_t2v,
            cursor="hand2",
        )
        self._check_t2v_btn.pack(side="right")
        self._check_t2v_label = tk.Label(bottom_bar, text="", fg="gray", anchor="w")
        self._check_t2v_label.pack(side="left", fill="x", expand=True)

        # Prompt
        tk.Label(tab, text="Prompt:", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16, pady=(12, 0))
        self._t2v_prompt_box = tk.Text(tab, width=72, height=4, wrap="word")
        self._t2v_prompt_box.pack(**pad)
        self._set_t2v_placeholder()

        # Duration
        tk.Label(tab, text="Duration (seconds):", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16)
        self._t2v_duration_var = tk.IntVar(value=5)
        ttk.Spinbox(tab, from_=4, to=15, textvariable=self._t2v_duration_var, width=6).pack(
            padx=16, pady=4, anchor="w"
        )

        # Resolution
        tk.Label(tab, text="Resolution:", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16)
        self._t2v_resolution_var = tk.StringVar(value="720p")
        ttk.OptionMenu(tab, self._t2v_resolution_var, "720p", "720p", "480p").pack(
            padx=16, pady=4, anchor="w"
        )

        # Model
        tk.Label(tab, text="Model:", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16)
        t2v_model_labels = list(T2V_MODELS.keys())
        self._t2v_model_var = tk.StringVar(value=DEFAULT_T2V_MODEL)
        self._t2v_model_combo = ttk.Combobox(
            tab, textvariable=self._t2v_model_var, values=t2v_model_labels, state="readonly", width=44, height=25
        )
        self._t2v_model_combo.pack(padx=16, pady=4, anchor="w")

        # Generate button
        self._t2v_gen_btn = tk.Button(
            tab,
            text="✦  Generate Video  ✦",
            command=self._on_t2v_generate,
            font=("Helvetica", 15, "bold"),
            padx=20,
            pady=10,
            relief="raised",
            bd=3,
            cursor="hand2",
        )
        self._t2v_gen_btn.pack(padx=16, pady=12, fill="x")

        # Status
        self._t2v_status_box = tk.Text(
            tab, height=2, wrap="word", relief="flat",
            font=("Helvetica", 11), fg="gray", state="disabled",
        )
        self._t2v_status_box.pack(padx=16, pady=4, fill="x")

    def _build_i2i_tab(self, tab: ttk.Frame):
        pad = {"padx": 16, "pady": 6}

        # Bottom bar
        bottom_bar = tk.Frame(tab)
        bottom_bar.pack(side="bottom", fill="x", padx=16, pady=8)
        self._check_i2i_btn = tk.Button(
            bottom_bar,
            text="Check for updates",
            command=self._on_check_i2i,
            cursor="hand2",
        )
        self._check_i2i_btn.pack(side="right")
        self._check_i2i_label = tk.Label(bottom_bar, text="", fg="gray", anchor="w")
        self._check_i2i_label.pack(side="left", fill="x", expand=True)

        # Image picker
        tk.Label(tab, text="Input Image:", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16, pady=(12, 0))
        picker_frame = tk.Frame(tab)
        picker_frame.pack(fill="x", padx=16, pady=4)
        self._i2i_image_label = tk.Label(picker_frame, text="No file selected", fg="gray", anchor="w")
        self._i2i_image_label.pack(side="left", fill="x", expand=True)
        tk.Button(picker_frame, text="Browse…", command=self._on_pick_i2i_image).pack(side="right")
        self._i2i_image_path: str | None = None

        # Prompt
        tk.Label(tab, text="Prompt:", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16)
        self._i2i_prompt_box = tk.Text(tab, width=72, height=4, wrap="word")
        self._i2i_prompt_box.pack(**pad)
        self._set_i2i_placeholder()

        # Model
        tk.Label(tab, text="Model:", anchor="w", bg="#f0f0f0").pack(fill="x", padx=16)
        i2i_model_labels = list(I2I_MODELS.keys())
        self._i2i_model_var = tk.StringVar(value=DEFAULT_I2I_MODEL)
        self._i2i_model_combo = ttk.Combobox(
            tab, textvariable=self._i2i_model_var, values=i2i_model_labels, state="readonly", width=44, height=25
        )
        self._i2i_model_combo.pack(padx=16, pady=6, anchor="w")

        # Generate button (disabled until image is picked)
        self._i2i_gen_btn = tk.Button(
            tab,
            text="✦  Generate  ✦",
            command=self._on_i2i_generate,
            font=("Helvetica", 15, "bold"),
            padx=20,
            pady=10,
            relief="raised",
            bd=3,
            cursor="hand2",
            state="disabled",
        )
        self._i2i_gen_btn.pack(padx=16, pady=12, fill="x")

        # Status
        self._i2i_status_box = tk.Text(
            tab, height=2, wrap="word", relief="flat",
            font=("Helvetica", 11), fg="gray", state="disabled",
        )
        self._i2i_status_box.pack(padx=16, pady=4, fill="x")

        # Image display
        self._i2i_result_label = tk.Label(tab)
        self._i2i_result_label.pack(**pad)
        self._i2i_photo = None

    # --- Status helpers ---

    def _set_status(self, text: str, color: str = "gray"):
        self.status_box.config(state="normal")
        self.status_box.delete("1.0", "end")
        self.status_box.insert("1.0", text)
        self.status_box.config(state="disabled", fg=color)

    def _set_t2v_status(self, text: str, color: str = "gray"):
        self._t2v_status_box.config(state="normal")
        self._t2v_status_box.delete("1.0", "end")
        self._t2v_status_box.insert("1.0", text)
        self._t2v_status_box.config(state="disabled", fg=color)

    def _set_i2i_status(self, text: str, color: str = "gray"):
        self._i2i_status_box.config(state="normal")
        self._i2i_status_box.delete("1.0", "end")
        self._i2i_status_box.insert("1.0", text)
        self._i2i_status_box.config(state="disabled", fg=color)

    def _set_video_status(self, text: str, color: str = "gray"):
        self._video_status_box.config(state="normal")
        self._video_status_box.delete("1.0", "end")
        self._video_status_box.insert("1.0", text)
        self._video_status_box.config(state="disabled", fg=color)

    # --- Placeholder helpers ---

    def _set_placeholder(self):
        self.prompt_box.insert("1.0", "A cute cat playing in a sunny garden, photorealistic")
        self.prompt_box.config(fg="gray")
        self._placeholder_active = True
        self.prompt_box.bind("<FocusIn>", self._clear_placeholder)
        self.prompt_box.bind("<FocusOut>", self._restore_placeholder)

    def _clear_placeholder(self, _event):
        if self._placeholder_active:
            self.prompt_box.delete("1.0", "end")
            self.prompt_box.config(fg="black")
            self._placeholder_active = False

    def _restore_placeholder(self, _event):
        if not self.prompt_box.get("1.0", "end").strip():
            self.prompt_box.insert("1.0", "A cute cat playing in a sunny garden, photorealistic")
            self.prompt_box.config(fg="gray")
            self._placeholder_active = True

    def _set_video_placeholder(self):
        placeholder = "The cat slowly turns its head and blinks"
        self._video_prompt_box.insert("1.0", placeholder)
        self._video_prompt_box.config(fg="gray")
        self._video_placeholder_active = True
        self._video_prompt_box.bind("<FocusIn>", self._clear_video_placeholder)
        self._video_prompt_box.bind("<FocusOut>", self._restore_video_placeholder)

    def _clear_video_placeholder(self, _event):
        if self._video_placeholder_active:
            self._video_prompt_box.delete("1.0", "end")
            self._video_prompt_box.config(fg="black")
            self._video_placeholder_active = False

    def _restore_video_placeholder(self, _event):
        if not self._video_prompt_box.get("1.0", "end").strip():
            self._video_prompt_box.insert("1.0", "The cat slowly turns its head and blinks")
            self._video_prompt_box.config(fg="gray")
            self._video_placeholder_active = True

    def _set_t2v_placeholder(self):
        placeholder = "A dragon soaring through stormy clouds"
        self._t2v_prompt_box.insert("1.0", placeholder)
        self._t2v_prompt_box.config(fg="gray")
        self._t2v_placeholder_active = True
        self._t2v_prompt_box.bind("<FocusIn>", self._clear_t2v_placeholder)
        self._t2v_prompt_box.bind("<FocusOut>", self._restore_t2v_placeholder)

    def _clear_t2v_placeholder(self, _event):
        if self._t2v_placeholder_active:
            self._t2v_prompt_box.delete("1.0", "end")
            self._t2v_prompt_box.config(fg="black")
            self._t2v_placeholder_active = False

    def _restore_t2v_placeholder(self, _event):
        if not self._t2v_prompt_box.get("1.0", "end").strip():
            self._t2v_prompt_box.insert("1.0", "A dragon soaring through stormy clouds")
            self._t2v_prompt_box.config(fg="gray")
            self._t2v_placeholder_active = True

    def _set_i2i_placeholder(self):
        placeholder = "Transform into a watercolor painting style"
        self._i2i_prompt_box.insert("1.0", placeholder)
        self._i2i_prompt_box.config(fg="gray")
        self._i2i_placeholder_active = True
        self._i2i_prompt_box.bind("<FocusIn>", self._clear_i2i_placeholder)
        self._i2i_prompt_box.bind("<FocusOut>", self._restore_i2i_placeholder)

    def _clear_i2i_placeholder(self, _event):
        if self._i2i_placeholder_active:
            self._i2i_prompt_box.delete("1.0", "end")
            self._i2i_prompt_box.config(fg="black")
            self._i2i_placeholder_active = False

    def _restore_i2i_placeholder(self, _event):
        if not self._i2i_prompt_box.get("1.0", "end").strip():
            self._i2i_prompt_box.insert("1.0", "Transform into a watercolor painting style")
            self._i2i_prompt_box.config(fg="gray")
            self._i2i_placeholder_active = True

    def _on_pick_image(self):
        path = filedialog.askopenfilename(
            title="Select input image",
            filetypes=[
                ("Image files", "*.jpg *.jpeg *.png *.webp"),
                ("All files", "*.*"),
            ],
        )
        if path:
            self._image_path = path
            self._video_image_label.config(text=os.path.basename(path), fg="black")
            self._video_gen_btn.config(state="normal")

    def _on_pick_i2i_image(self):
        path = filedialog.askopenfilename(
            title="Select input image",
            filetypes=[
                ("Image files", "*.jpg *.jpeg *.png *.webp"),
                ("All files", "*.*"),
            ],
        )
        if path:
            self._i2i_image_path = path
            self._i2i_image_label.config(text=os.path.basename(path), fg="black")
            self._i2i_gen_btn.config(state="normal")

    def _on_video_generate(self):
        prompt = self._video_prompt_box.get("1.0", "end").strip()
        if not prompt or self._video_placeholder_active:
            self._set_video_status("Please enter a prompt.")
            return

        if not self._image_path:
            self._set_video_status("Please select an input image.")
            return

        if not VIDEO_MODELS:
            self._set_video_status("No models available. Check for updates to restore.")
            return

        self._video_gen_btn.config(state="disabled")
        self._set_video_status("Generating… this may take a few minutes.")

        duration = self._duration_var.get()
        resolution = self._resolution_var.get()
        model_label = self._video_model_var.get()
        threading.Thread(
            target=self._run_video_generation,
            args=(self._image_path, prompt, model_label, duration, resolution),
            daemon=True,
        ).start()

    def _run_video_generation(
        self, image_path: str, prompt: str, model_label: str, duration: int, resolution: str
    ):
        try:
            video_url = generate_video_fn(image_path, prompt, model_label, duration, resolution)
            response = requests.get(video_url, timeout=60)
            response.raise_for_status()
            video_bytes = response.content
        except Exception as e:
            self.root.after(0, self._on_video_error, str(e))
            return
        self.root.after(0, self._on_video_success, video_bytes)

    def _on_video_success(self, video_bytes: bytes):
        if self._destroyed:
            return

        save_path = filedialog.asksaveasfilename(
            defaultextension=".mp4",
            filetypes=[("MP4 video", "*.mp4")],
            initialfile="output.mp4",
        )
        if not save_path:
            self._set_video_status("Save cancelled.")
            self._video_gen_btn.config(state="normal")
            return

        try:
            with open(save_path, "wb") as f:
                f.write(video_bytes)
        except Exception as e:
            self._on_video_error(f"Failed to save video: {e}")
            return

        self._set_video_status(f"Saved: {save_path}")
        self._video_gen_btn.config(state="normal")

    def _on_video_error(self, message: str):
        if self._destroyed:
            return
        self._set_video_status(message)
        self._video_gen_btn.config(state="normal")

    # --- T2V generation ---

    def _on_t2v_generate(self):
        prompt = self._t2v_prompt_box.get("1.0", "end").strip()
        if not prompt or self._t2v_placeholder_active:
            self._set_t2v_status("Please enter a prompt.")
            return
        if not T2V_MODELS:
            self._set_t2v_status("No models available. Check for updates to restore.")
            return
        self._t2v_gen_btn.config(state="disabled")
        self._set_t2v_status("Generating… this may take a few minutes.")
        duration = self._t2v_duration_var.get()
        resolution = self._t2v_resolution_var.get()
        model_label = self._t2v_model_var.get()
        threading.Thread(
            target=self._run_t2v_generation,
            args=(prompt, model_label, duration, resolution),
            daemon=True,
        ).start()

    def _run_t2v_generation(self, prompt: str, model_label: str, duration: int, resolution: str):
        try:
            video_url = generate_t2v_fn(prompt, model_label, duration, resolution)
            response = requests.get(video_url, timeout=60)
            response.raise_for_status()
            video_bytes = response.content
        except Exception as e:
            self.root.after(0, self._on_t2v_error, str(e))
            return
        self.root.after(0, self._on_t2v_success, video_bytes)

    def _on_t2v_success(self, video_bytes: bytes):
        if self._destroyed:
            return
        save_path = filedialog.asksaveasfilename(
            defaultextension=".mp4",
            filetypes=[("MP4 video", "*.mp4")],
            initialfile="output.mp4",
        )
        if not save_path:
            self._set_t2v_status("Save cancelled.")
            self._t2v_gen_btn.config(state="normal")
            return
        try:
            with open(save_path, "wb") as f:
                f.write(video_bytes)
        except Exception as e:
            self._on_t2v_error(f"Failed to save video: {e}")
            return
        self._set_t2v_status(f"Saved: {save_path}")
        self._t2v_gen_btn.config(state="normal")

    def _on_t2v_error(self, message: str):
        if self._destroyed:
            return
        self._set_t2v_status(message)
        self._t2v_gen_btn.config(state="normal")

    # --- I2I generation ---

    def _on_i2i_generate(self):
        prompt = self._i2i_prompt_box.get("1.0", "end").strip()
        if not prompt or self._i2i_placeholder_active:
            self._set_i2i_status("Please enter a prompt.")
            return
        if not self._i2i_image_path:
            self._set_i2i_status("Please select an input image.")
            return
        if not I2I_MODELS:
            self._set_i2i_status("No models available. Check for updates to restore.")
            return
        self._i2i_gen_btn.config(state="disabled")
        self._set_i2i_status("Generating…")
        self._i2i_result_label.config(image="")
        self._i2i_photo = None
        model_label = self._i2i_model_var.get()
        threading.Thread(
            target=self._run_i2i_generation,
            args=(self._i2i_image_path, prompt, model_label),
            daemon=True,
        ).start()

    def _run_i2i_generation(self, image_path: str, prompt: str, model_label: str):
        try:
            urls = generate_i2i_fn(image_path, prompt, model_label)
        except Exception as e:
            self.root.after(0, self._on_i2i_error, str(e))
            return
        if not urls:
            self.root.after(0, self._on_i2i_no_image)
            return
        try:
            response = requests.get(urls[0], timeout=30)
            response.raise_for_status()
            img = Image.open(io.BytesIO(response.content))
        except Exception as e:
            self.root.after(0, self._on_i2i_error, f"Failed to download image: {e}")
            return
        self.root.after(0, self._on_i2i_success, img)

    def _on_i2i_success(self, img: Image.Image):
        if self._destroyed:
            return
        max_w, max_h = 468, 350
        w, h = img.size
        scale = min(max_w / w, max_h / h, 1.0)
        if scale < 1.0:
            img = img.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
        self._i2i_photo = ImageTk.PhotoImage(img)
        self._i2i_result_label.config(image=self._i2i_photo)
        self._set_i2i_status("Done!")
        self._i2i_gen_btn.config(state="normal")

    def _on_i2i_no_image(self):
        if self._destroyed:
            return
        self._set_i2i_status("No image returned.")
        self._i2i_gen_btn.config(state="normal")

    def _on_i2i_error(self, message: str):
        if self._destroyed:
            return
        self._set_i2i_status(message)
        self._i2i_gen_btn.config(state="normal")

    # --- Check for new models ---

    def _on_check_t2i(self):
        self._check_t2i_btn.config(state="disabled", text="Checking\u2026")
        threading.Thread(target=self._run_check_t2i, daemon=True).start()

    def _run_check_t2i(self):
        try:
            new_t2i, _, removed_t2i, _ = find_model_changes(dict(MODELS), dict(VIDEO_MODELS))
        except Exception as e:
            self.root.after(0, self._on_check_error, "t2i", str(e))
            return
        self.root.after(0, self._on_check_t2i_done, new_t2i, removed_t2i)

    def _on_check_t2i_done(self, new_t2i: list, removed_t2i: list):
        self._check_t2i_btn.config(state="normal", text="Check for updates")
        _append_log([f"CHECK T2I: {len(new_t2i)} new, {len(removed_t2i)} removed"])
        if not new_t2i and not removed_t2i:
            self._check_t2i_label.config(text="Model list is up to date.")
            return
        self._check_t2i_label.config(text="")
        NewModelsDialog(self.root, new_t2i, [], removed_t2i, [], self._apply_t2i_changes)

    def _apply_t2i_changes(self, to_add: list, to_remove: list):
        log_lines = []
        for label, api_path in to_add:
            MODELS[label] = api_path
            log_lines.append(f"ADDED T2I: {label} ({api_path})")
        for label, api_path in to_remove:
            MODELS.pop(label, None)
            log_lines.append(f"REMOVED T2I: {label} ({api_path})")
        if log_lines:
            _append_log(log_lines)
        if self.model_var.get() not in MODELS:
            self.model_var.set(next(iter(MODELS)) if MODELS else "")
        self._model_combo.config(values=list(MODELS.keys()))
        added, removed = len(to_add), len(to_remove)
        parts = []
        if added:
            parts.append(f"Added {added}")
        if removed:
            parts.append(f"Removed {removed}")
        if parts:
            self._check_t2i_label.config(text=f"{', '.join(parts)} model(s).")
        _save_user_models()

    def _on_check_i2v(self):
        self._check_i2v_btn.config(state="disabled", text="Checking\u2026")
        threading.Thread(target=self._run_check_i2v, daemon=True).start()

    def _run_check_i2v(self):
        try:
            _, new_i2v, _, removed_i2v = find_model_changes(dict(MODELS), dict(VIDEO_MODELS))
        except Exception as e:
            self.root.after(0, self._on_check_error, "i2v", str(e))
            return
        self.root.after(0, self._on_check_i2v_done, new_i2v, removed_i2v)

    def _on_check_i2v_done(self, new_i2v: list, removed_i2v: list):
        self._check_i2v_btn.config(state="normal", text="Check for updates")
        _append_log([f"CHECK I2V: {len(new_i2v)} new, {len(removed_i2v)} removed"])
        if not new_i2v and not removed_i2v:
            self._check_i2v_label.config(text="Model list is up to date.")
            return
        self._check_i2v_label.config(text="")
        NewModelsDialog(self.root, [], new_i2v, [], removed_i2v, self._apply_i2v_changes)

    def _apply_i2v_changes(self, to_add: list, to_remove: list):
        log_lines = []
        for label, api_path in to_add:
            VIDEO_MODELS[label] = api_path
            log_lines.append(f"ADDED I2V: {label} ({api_path})")
        for label, api_path in to_remove:
            VIDEO_MODELS.pop(label, None)
            log_lines.append(f"REMOVED I2V: {label} ({api_path})")
        if log_lines:
            _append_log(log_lines)
        if self._video_model_var.get() not in VIDEO_MODELS:
            self._video_model_var.set(next(iter(VIDEO_MODELS)) if VIDEO_MODELS else "")
        self._video_model_combo.config(values=list(VIDEO_MODELS.keys()))
        added, removed = len(to_add), len(to_remove)
        parts = []
        if added:
            parts.append(f"Added {added}")
        if removed:
            parts.append(f"Removed {removed}")
        if parts:
            self._check_i2v_label.config(text=f"{', '.join(parts)} model(s).")
        _save_user_models()

    def _on_check_error(self, tab: str, message: str):
        msg = f"Could not reach Modellix docs. ({message})"
        if tab == "t2i":
            self._check_t2i_btn.config(state="normal", text="Check for updates")
            self._check_t2i_label.config(text=msg)
        elif tab == "i2v":
            self._check_i2v_btn.config(state="normal", text="Check for updates")
            self._check_i2v_label.config(text=msg)
        elif tab == "t2v":
            self._check_t2v_btn.config(state="normal", text="Check for updates")
            self._check_t2v_label.config(text=msg)
        else:
            self._check_i2i_btn.config(state="normal", text="Check for updates")
            self._check_i2i_label.config(text=msg)

    def _on_check_t2v(self):
        self._check_t2v_btn.config(state="disabled", text="Checking\u2026")
        threading.Thread(target=self._run_check_t2v, daemon=True).start()

    def _run_check_t2v(self):
        try:
            new_t2v, _, removed_t2v, _ = find_model_changes(dict(T2V_MODELS), {})
        except Exception as e:
            self.root.after(0, self._on_check_error, "t2v", str(e))
            return
        self.root.after(0, self._on_check_t2v_done, new_t2v, removed_t2v)

    def _on_check_t2v_done(self, new_t2v: list, removed_t2v: list):
        self._check_t2v_btn.config(state="normal", text="Check for updates")
        _append_log([f"CHECK T2V: {len(new_t2v)} new, {len(removed_t2v)} removed"])
        if not new_t2v and not removed_t2v:
            self._check_t2v_label.config(text="Model list is up to date.")
            return
        self._check_t2v_label.config(text="")
        NewModelsDialog(self.root, new_t2v, [], removed_t2v, [], self._apply_t2v_changes)

    def _apply_t2v_changes(self, to_add: list, to_remove: list):
        log_lines = []
        for label, api_path in to_add:
            T2V_MODELS[label] = api_path
            log_lines.append(f"ADDED T2V: {label} ({api_path})")
        for label, api_path in to_remove:
            T2V_MODELS.pop(label, None)
            log_lines.append(f"REMOVED T2V: {label} ({api_path})")
        if log_lines:
            _append_log(log_lines)
        if self._t2v_model_var.get() not in T2V_MODELS:
            self._t2v_model_var.set(next(iter(T2V_MODELS)) if T2V_MODELS else "")
        self._t2v_model_combo.config(values=list(T2V_MODELS.keys()))
        added, removed = len(to_add), len(to_remove)
        parts = []
        if added:
            parts.append(f"Added {added}")
        if removed:
            parts.append(f"Removed {removed}")
        if parts:
            self._check_t2v_label.config(text=f"{', '.join(parts)} model(s).")
        _save_user_models()

    def _on_check_i2i(self):
        self._check_i2i_btn.config(state="disabled", text="Checking\u2026")
        threading.Thread(target=self._run_check_i2i, daemon=True).start()

    def _run_check_i2i(self):
        try:
            _, new_i2i, _, removed_i2i = find_model_changes({}, dict(I2I_MODELS))
        except Exception as e:
            self.root.after(0, self._on_check_error, "i2i", str(e))
            return
        self.root.after(0, self._on_check_i2i_done, new_i2i, removed_i2i)

    def _on_check_i2i_done(self, new_i2i: list, removed_i2i: list):
        self._check_i2i_btn.config(state="normal", text="Check for updates")
        _append_log([f"CHECK I2I: {len(new_i2i)} new, {len(removed_i2i)} removed"])
        if not new_i2i and not removed_i2i:
            self._check_i2i_label.config(text="Model list is up to date.")
            return
        self._check_i2i_label.config(text="")
        NewModelsDialog(self.root, [], new_i2i, [], removed_i2i, self._apply_i2i_changes)

    def _apply_i2i_changes(self, to_add: list, to_remove: list):
        log_lines = []
        for label, api_path in to_add:
            I2I_MODELS[label] = api_path
            log_lines.append(f"ADDED I2I: {label} ({api_path})")
        for label, api_path in to_remove:
            I2I_MODELS.pop(label, None)
            log_lines.append(f"REMOVED I2I: {label} ({api_path})")
        if log_lines:
            _append_log(log_lines)
        if self._i2i_model_var.get() not in I2I_MODELS:
            self._i2i_model_var.set(next(iter(I2I_MODELS)) if I2I_MODELS else "")
        self._i2i_model_combo.config(values=list(I2I_MODELS.keys()))
        added, removed = len(to_add), len(to_remove)
        parts = []
        if added:
            parts.append(f"Added {added}")
        if removed:
            parts.append(f"Removed {removed}")
        if parts:
            self._check_i2i_label.config(text=f"{', '.join(parts)} model(s).")
        _save_user_models()

    # --- Generation ---

    def _on_generate(self):
        prompt = self.prompt_box.get("1.0", "end").strip()
        if not prompt or self._placeholder_active:
            self._set_status("Please enter a prompt.")
            return

        if not MODELS:
            self._set_status("No models available. Check for updates to restore.")
            return

        self.gen_btn.config(state="disabled")
        self._set_status("Generating…")
        self.image_label.config(image="")
        self._photo = None

        model_label = self.model_var.get()
        threading.Thread(target=self._run_generation, args=(prompt, model_label), daemon=True).start()

    def _run_generation(self, prompt: str, model_key: str):
        try:
            urls = generate_image(prompt, model_key)
        except Exception as e:
            self.root.after(0, self._on_error, str(e))
            return

        if not urls:
            self.root.after(0, self._on_no_image)
            return

        try:
            response = requests.get(urls[0], timeout=30)
            response.raise_for_status()
            img = Image.open(io.BytesIO(response.content))
        except Exception as e:
            self.root.after(0, self._on_error, f"Failed to download image: {e}")
            return

        self.root.after(0, self._on_success, img)

    def _on_success(self, img: Image.Image):
        if self._destroyed:
            return
        # Scale image to fit within 468x350px
        max_w, max_h = 468, 350
        w, h = img.size
        scale = min(max_w / w, max_h / h, 1.0)
        if scale < 1.0:
            img = img.resize((round(w * scale), round(h * scale)), Image.LANCZOS)

        self._photo = ImageTk.PhotoImage(img)
        self.image_label.config(image=self._photo)
        self._set_status("Done!")
        self.gen_btn.config(state="normal")

    def _on_no_image(self):
        if self._destroyed:
            return
        self._set_status("No image returned")
        self.gen_btn.config(state="normal")

    def _on_error(self, message: str):
        if self._destroyed:
            return
        self._set_status(message)
        self.gen_btn.config(state="normal")

    def _on_close(self):
        self._destroyed = True
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
