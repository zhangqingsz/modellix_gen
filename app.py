"""
ModellixGen — CustomTkinter UI (iOS-style)
Run: python3 app.py
"""

import io
import json
import os
import pathlib
import subprocess
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog
from tkinterdnd2 import TkinterDnD, DND_FILES

import tkinter.font as tkfont
import customtkinter as ctk
import requests
from PIL import Image

from generate_image import generate_image
from generate_video import generate_video as generate_video_fn, generate_t2v as generate_t2v_fn
from generate_i2i import generate_i2i as generate_i2i_fn
from models import (
    MODELS, VIDEO_MODELS, T2V_MODELS, I2I_MODELS,
    DEFAULT_VIDEO_MODEL, DEFAULT_T2V_MODEL, DEFAULT_I2I_MODEL,
)
from check_models import find_model_changes
from config import get_api_key, set_api_key
from prompts import (
    add_history, add_favorite, get_history, get_favorites,
    add_template, remove_template, get_templates,
)
from settings import load_settings, save_settings

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

# ── iOS color tokens ───────────────────────────────────────────────────────────
_BG      = "#F2F2F7"   # system grouped background
_CARD    = "#FFFFFF"   # card / surface
_ACCENT  = "#007AFF"   # iOS blue
_ACCENT_H = "#0063D6"  # hover
_FG      = "#000000"   # primary text
_FG2     = "#6C6C70"   # secondary text
_RED     = "#FF3B30"   # destructive / error
_PILL_BG = "#E5E5EA"   # segmented control background
_BORDER  = "#C6C6C8"   # separator / border

USER_MODELS_FILE = pathlib.Path(__file__).parent / "user_models.json"
MODEL_LOG_FILE   = pathlib.Path(__file__).parent / "model_updates.log"
TAB_NAMES = ["Text → Image", "Image → Video", "Text → Video", "Image → Image"]


# ── persistence ────────────────────────────────────────────────────────────────

def _load_user_models() -> None:
    if not USER_MODELS_FILE.exists():
        return
    try:
        data = json.loads(USER_MODELS_FILE.read_text(encoding="utf-8"))
        if "t2i" in data: MODELS.clear();       MODELS.update(data["t2i"])
        if "i2v" in data: VIDEO_MODELS.clear(); VIDEO_MODELS.update(data["i2v"])
        if "t2v" in data: T2V_MODELS.clear();   T2V_MODELS.update(data["t2v"])
        if "i2i" in data: I2I_MODELS.clear();   I2I_MODELS.update(data["i2i"])
    except Exception:
        pass


def _save_user_models() -> None:
    try:
        USER_MODELS_FILE.write_text(
            json.dumps({"t2i": dict(MODELS), "i2v": dict(VIDEO_MODELS),
                        "t2v": dict(T2V_MODELS), "i2i": dict(I2I_MODELS)},
                       indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass


def _append_log(lines: list[str]) -> None:
    import datetime
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with MODEL_LOG_FILE.open("a", encoding="utf-8") as f:
            for line in lines:
                f.write(f"[{ts}] {line}\n")
    except Exception:
        pass


_load_user_models()


# ── widget helpers ─────────────────────────────────────────────────────────────

def _section_label(parent, text: str) -> ctk.CTkLabel:
    return ctk.CTkLabel(
        parent, text=text,
        font=ctk.CTkFont(size=11, weight="bold"),
        text_color=_FG2, anchor="w",
    )


def _primary_btn(parent, text: str, command, height: int = 48, **kw) -> ctk.CTkButton:
    return ctk.CTkButton(
        parent, text=text, command=command,
        fg_color=_ACCENT, hover_color=_ACCENT_H,
        text_color=_CARD, font=ctk.CTkFont(size=15, weight="bold"),
        corner_radius=12, height=height, **kw,
    )


def _ghost_btn(parent, text: str, command, height: int = 32, **kw) -> ctk.CTkButton:
    return ctk.CTkButton(
        parent, text=text, command=command,
        fg_color="transparent", hover_color=_PILL_BG,
        text_color=_ACCENT, border_color=_ACCENT, border_width=1,
        font=ctk.CTkFont(size=12),
        corner_radius=8, height=height, **kw,
    )


def _combo(parent, var: tk.StringVar, values: list) -> ctk.CTkComboBox:
    fnt = tkfont.Font(size=13)
    w = max((fnt.measure(v) for v in values), default=100) + 55
    cb = ctk.CTkComboBox(
        parent, variable=var, values=values, state="readonly",
        fg_color=_CARD, button_color=_BORDER, button_hover_color=_PILL_BG,
        border_color=_BORDER, dropdown_fg_color=_CARD,
        text_color=_FG, dropdown_text_color=_FG,
        font=ctk.CTkFont(size=13), dropdown_font=ctk.CTkFont(size=13),
        corner_radius=10, width=w,
    )
    cb._entry.bind("<Button-1>", lambda e: cb._open_dropdown_menu())
    return cb


# ── dialog ─────────────────────────────────────────────────────────────────────

class NewModelsDialog(ctk.CTkToplevel):
    def __init__(self, parent, new_models, removed_models, section_name, on_apply):
        super().__init__(parent)
        self.transient(parent)
        self.title("Model Updates")
        self.resizable(True, True)
        self.minsize(520, 380)
        self.configure(fg_color=_BG)
        self._vars: dict = {}
        self._remove_vars: dict = {}
        self._on_add = on_apply
        self._build(new_models, removed_models, section_name)
        self.update_idletasks()
        pw = parent.winfo_rootx() + parent.winfo_width() // 2
        ph = parent.winfo_rooty() + parent.winfo_height() // 2
        w, h = self.winfo_width(), self.winfo_height()
        self.geometry(f"+{pw - w // 2}+{ph - h // 2}")
        self.grab_set()
        self.focus_set()

    def _build(self, new_models, removed_models, section_name):
        ctk.CTkLabel(
            self, text="Model Updates",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color=_FG,
        ).pack(anchor="w", padx=20, pady=(16, 8))

        scroll = ctk.CTkScrollableFrame(self, fg_color=_BG, corner_radius=0)
        scroll.pack(fill="both", expand=True, padx=12, pady=4)

        def _section(title, entries, color=_FG2):
            ctk.CTkLabel(scroll, text=title,
                         font=ctk.CTkFont(size=12, weight="bold"),
                         text_color=color, anchor="w").pack(anchor="w", pady=(10, 4), padx=4)
            for label, api_path in entries:
                var = tk.BooleanVar(value=True)
                self._vars[(label, api_path)] = var
                ctk.CTkCheckBox(scroll, text=label, variable=var,
                                fg_color=_ACCENT, hover_color=_ACCENT_H,
                                checkmark_color=_CARD, border_color=_BORDER,
                                text_color=_FG, font=ctk.CTkFont(size=13),
                                ).pack(anchor="w", padx=8, pady=2)

        def _removed_section(title, entries):
            ctk.CTkLabel(scroll, text=title,
                         font=ctk.CTkFont(size=12, weight="bold"),
                         text_color=_RED, anchor="w").pack(anchor="w", pady=(10, 4), padx=4)
            for label, api_path in entries:
                var = tk.BooleanVar(value=False)
                self._remove_vars[(label, api_path)] = var
                ctk.CTkCheckBox(scroll, text=label, variable=var,
                                fg_color=_RED, hover_color="#CC3028",
                                checkmark_color=_CARD, border_color=_RED,
                                text_color=_RED, font=ctk.CTkFont(size=13),
                                ).pack(anchor="w", padx=8, pady=2)

        if new_models:     _section(section_name, new_models)
        if removed_models: _removed_section(f"Removed — {section_name}", removed_models)

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=12)
        _ghost_btn(btn_row, "Check All",   self._select_all).pack(side="left")
        _ghost_btn(btn_row, "Uncheck All", self._deselect_all).pack(side="left", padx=8)
        _primary_btn(btn_row, "Apply Changes", self._apply_changes, height=36).pack(side="right")

    def _select_all(self):
        for v in self._vars.values():        v.set(True)
        for v in self._remove_vars.values(): v.set(True)

    def _deselect_all(self):
        for v in self._vars.values():        v.set(False)
        for v in self._remove_vars.values(): v.set(False)

    def _apply_changes(self):
        to_add    = [(l, p) for (l, p), v in self._vars.items()        if v.get()]
        to_remove = [(l, p) for (l, p), v in self._remove_vars.items() if v.get()]
        if not to_add and not to_remove:
            return
        self._on_add(to_add, to_remove)
        self.destroy()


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


# ── main app ───────────────────────────────────────────────────────────────────

class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("ModellixGen")
        self.root.resizable(True, True)
        self.root.minsize(700, 640)
        self.root.geometry("720x800")
        self.root.configure(bg=_BG)

        self._destroyed = False
        self._image_path: str | None = None
        self._i2i_image_path: str | None = None
        self._placeholder_active = True
        self._video_placeholder_active = True
        self._t2v_placeholder_active = True
        self._i2i_placeholder_active = True
        self._t2i_image = None
        self._i2i_image = None
        self._photo = None
        self._i2i_photo = None
        self._i2v_saved_path: str | None = None
        self._t2v_saved_path: str | None = None

        self._cancel_t2i = threading.Event()
        self._cancel_i2v = threading.Event()
        self._cancel_t2v = threading.Event()
        self._cancel_i2i = threading.Event()
        self._elapsed_t2i: int | None = None
        self._elapsed_i2v: int | None = None
        self._elapsed_t2v: int | None = None
        self._elapsed_i2i: int | None = None

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_ui()
        self._restore_last_models()
        self.root.after(1, self._check_api_key_on_start)

    def _check_api_key_on_start(self) -> None:
        if not get_api_key():
            APIKeyDialog(self.root, on_cancel_exit=True)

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

    # ── Layout ─────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # Navigation bar
        navbar = ctk.CTkFrame(self.root, fg_color=_CARD, corner_radius=0, height=52)
        navbar.pack(fill="x")
        navbar.pack_propagate(False)
        ctk.CTkLabel(
            navbar, text="ModellixGen",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color=_FG,
        ).place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkFrame(self.root, fg_color=_BORDER, corner_radius=0, height=1).pack(fill="x")

        # Segmented tab bar
        tab_wrap = ctk.CTkFrame(self.root, fg_color=_BG, height=54)
        tab_wrap.pack(fill="x", padx=16)
        tab_wrap.pack_propagate(False)
        self._tab_seg = ctk.CTkSegmentedButton(
            tab_wrap,
            values=TAB_NAMES,
            command=self._on_tab_change,
            fg_color=_PILL_BG,
            selected_color=_CARD,
            selected_hover_color=_CARD,
            unselected_color=_PILL_BG,
            unselected_hover_color=_PILL_BG,
            text_color=_FG,
            font=ctk.CTkFont(size=12, weight="bold"),
            corner_radius=8,
            height=36,
        )
        self._tab_seg.pack(fill="x", pady=9)
        self._tab_seg.set(TAB_NAMES[0])

        # One frame per tab — pack/forget to switch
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

        self._tab_frames: dict[str, ctk.CTkFrame] = {}
        for name in TAB_NAMES:
            f = ctk.CTkFrame(content_area, fg_color=_BG, corner_radius=0)
            self._tab_frames[name] = f

        self._build_image_tab(self._tab_frames["Text → Image"])
        self._build_video_tab(self._tab_frames["Image → Video"])
        self._build_t2v_tab(self._tab_frames["Text → Video"])
        self._build_i2i_tab(self._tab_frames["Image → Image"])

        self._current_tab = TAB_NAMES[0]
        self._tab_frames[TAB_NAMES[0]].pack(fill="both", expand=True)

    def _on_tab_change(self, name: str):
        if name == self._current_tab:
            return
        self._tab_frames[self._current_tab].pack_forget()
        self._current_tab = name
        self._tab_frames[name].pack(fill="both", expand=True)

    # ── Build helpers ──────────────────────────────────────────────────────────

    def _make_prompt_box(self, parent, placeholder: str, flag_attr: str) -> ctk.CTkTextbox:
        box = ctk.CTkTextbox(
            parent, height=88, wrap="word",
            fg_color=_CARD, border_color=_BORDER, border_width=1,
            text_color=_FG2, font=ctk.CTkFont(size=14),
            corner_radius=10,
        )
        box.insert("1.0", placeholder)
        setattr(self, flag_attr, True)

        def on_focus_in(_e):
            if getattr(self, flag_attr):
                box.delete("1.0", "end")
                box.configure(text_color=_FG)
                setattr(self, flag_attr, False)

        def on_focus_out(_e):
            if not box.get("1.0", "end").strip():
                box.insert("1.0", placeholder)
                box.configure(text_color=_FG2)
                setattr(self, flag_attr, True)

        box.bind("<FocusIn>",  on_focus_in)
        box.bind("<FocusOut>", on_focus_out)
        return box

    def _make_prompt_buttons_row(
        self, parent,
        tab_key: str,
        prompt_box_attr: str,
        placeholder_attr: str,
    ) -> None:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(0, 8))

        _popup: list = [None]

        def _close_popup() -> None:
            if _popup[0]:
                try:
                    _popup[0].destroy()
                except Exception:
                    pass
                _popup[0] = None

        def _insert_text(text: str) -> None:
            box = getattr(self, prompt_box_attr)
            box.delete("1.0", "end")
            box.configure(text_color=_FG)
            box.insert("1.0", text)
            setattr(self, placeholder_attr, False)
            _close_popup()

        def _make_popup(anchor: ctk.CTkButton, height: int) -> ctk.CTkToplevel:
            _close_popup()
            popup = ctk.CTkToplevel(self.root)
            popup.overrideredirect(True)
            popup.lift()
            anchor.update_idletasks()
            x = anchor.winfo_rootx()
            y = anchor.winfo_rooty() + anchor.winfo_height() + 2
            popup.geometry(f"320x{height}+{x}+{y}")
            popup.focus_force()
            _popup[0] = popup
            popup.bind("<FocusOut>", lambda _e: self.root.after(50, _close_popup))
            return popup

        def _open_str_popup(items: list[str], anchor: ctk.CTkButton) -> None:
            if not items:
                return
            popup = _make_popup(anchor, min(len(items) * 38 + 8, 240))
            scroll = ctk.CTkScrollableFrame(popup, fg_color=_CARD, corner_radius=8)
            scroll.pack(fill="both", expand=True, padx=1, pady=1)
            for text in items:
                label = text[:55] + ("…" if len(text) > 55 else "")
                ctk.CTkButton(
                    scroll, text=label, anchor="w",
                    fg_color="transparent", hover_color=_PILL_BG,
                    text_color=_FG, font=ctk.CTkFont(size=12),
                    corner_radius=6, height=34,
                    command=lambda t=text: _insert_text(t),
                ).pack(fill="x", padx=4, pady=1)

        def _open_template_popup(anchor: ctk.CTkButton) -> None:
            items = get_templates(tab_key)
            popup = _make_popup(anchor, min((len(items) + 1) * 38 + 8, 280))
            scroll = ctk.CTkScrollableFrame(popup, fg_color=_CARD, corner_radius=8)
            scroll.pack(fill="both", expand=True, padx=1, pady=1)
            for item in items:
                item_row = ctk.CTkFrame(scroll, fg_color="transparent")
                item_row.pack(fill="x", padx=4, pady=1)
                ctk.CTkButton(
                    item_row, text=item["name"], anchor="w",
                    fg_color="transparent", hover_color=_PILL_BG,
                    text_color=_FG, font=ctk.CTkFont(size=12),
                    corner_radius=6, height=34,
                    command=lambda t=item["text"]: _insert_text(t),
                ).pack(side="left", fill="x", expand=True)
                if not item["builtin"]:
                    ctk.CTkButton(
                        item_row, text="✕", width=30, height=34,
                        fg_color="transparent", hover_color=_PILL_BG,
                        text_color=_FG2, font=ctk.CTkFont(size=11),
                        corner_radius=6,
                        command=lambda n=item["name"]: (
                            remove_template(tab_key, n),
                            _open_template_popup(anchor),
                        ),
                    ).pack(side="right")

            def _save_as_template() -> None:
                box = getattr(self, prompt_box_attr)
                text = box.get("1.0", "end").strip()
                if not text or getattr(self, placeholder_attr, False):
                    return
                dlg = ctk.CTkInputDialog(text="Template name:", title="Save Template")
                name = dlg.get_input()
                if name and name.strip():
                    add_template(tab_key, name.strip(), text)
                    _open_template_popup(anchor)

            ctk.CTkButton(
                scroll, text="＋ Save current as template…", anchor="w",
                fg_color="transparent", hover_color=_PILL_BG,
                text_color=_ACCENT, font=ctk.CTkFont(size=12),
                corner_radius=6, height=34,
                command=_save_as_template,
            ).pack(fill="x", padx=4, pady=(4, 1))

        hist_btn = _ghost_btn(row, "🕐 History ▾", lambda: None)
        hist_btn.configure(command=lambda: _open_str_popup(get_history(tab_key), hist_btn))
        hist_btn.pack(side="left", padx=(0, 6))

        fav_btn = _ghost_btn(row, "★ Favorites ▾", lambda: None)
        fav_btn.configure(command=lambda: _open_str_popup(get_favorites(tab_key), fav_btn))
        fav_btn.pack(side="left", padx=(0, 6))

        tmpl_btn = _ghost_btn(row, "📋 Templates ▾", lambda: None)
        tmpl_btn.configure(command=lambda: _open_template_popup(tmpl_btn))
        tmpl_btn.pack(side="left")

        save_btn = _ghost_btn(row, "★ Save", lambda: None)
        save_btn.pack(side="right")

        def _on_save_favorite() -> None:
            box = getattr(self, prompt_box_attr)
            text = box.get("1.0", "end").strip()
            if not text or getattr(self, placeholder_attr, False):
                return
            if text in get_favorites(tab_key):
                save_btn.configure(text="Already saved")
            else:
                add_favorite(tab_key, text)
                save_btn.configure(text="Saved!")
            self.root.after(1500, lambda: save_btn.configure(text="★ Save"))

        save_btn.configure(command=_on_save_favorite)

    def _make_spinbox_row(self, parent, var: tk.IntVar, lo: int, hi: int) -> ctk.CTkFrame:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(anchor="w", padx=16, pady=(0, 10))

        val_lbl = ctk.CTkLabel(row, text=str(var.get()), width=48,
                                font=ctk.CTkFont(size=15, weight="bold"), text_color=_FG)

        def decr():
            if var.get() > lo:
                var.set(var.get() - 1)
                val_lbl.configure(text=str(var.get()))

        def incr():
            if var.get() < hi:
                var.set(var.get() + 1)
                val_lbl.configure(text=str(var.get()))

        for txt, cmd in [("−", decr), ("+", incr)]:
            btn = ctk.CTkButton(
                row, text=txt, width=36, height=36, command=cmd,
                fg_color=_PILL_BG, hover_color=_BORDER, text_color=_FG,
                corner_radius=8, font=ctk.CTkFont(size=18),
            )
            if txt == "−":
                btn.pack(side="left")
                val_lbl.pack(side="left", padx=6)
            else:
                btn.pack(side="left")

        return row

    def _make_bottom_bar(self, parent, check_cmd
                         ) -> tuple[ctk.CTkButton, ctk.CTkLabel]:
        bar = ctk.CTkFrame(parent, fg_color=_CARD, corner_radius=0, height=48)
        bar.pack(side="bottom", fill="x")
        bar.pack_propagate(False)

        # thin top separator
        ctk.CTkFrame(bar, fg_color=_BORDER, corner_radius=0, height=1).place(x=0, y=0, relwidth=1)

        btn = _ghost_btn(bar, "Check for updates", check_cmd, width=140)
        btn.pack(side="right", padx=16, pady=8)

        lbl = ctk.CTkLabel(bar, text="", text_color=_FG2,
                            font=ctk.CTkFont(size=12), anchor="w")
        lbl.pack(side="left", fill="x", expand=True, padx=16, pady=8)

        return btn, lbl

    def _make_resolution_menu(self, parent, var: tk.StringVar) -> None:
        ctk.CTkOptionMenu(
            parent, variable=var, values=["720p", "480p"],
            fg_color=_CARD, button_color=_BORDER, button_hover_color=_PILL_BG,
            dropdown_fg_color=_CARD, text_color=_FG, dropdown_text_color=_FG,
            font=ctk.CTkFont(size=13), dropdown_font=ctk.CTkFont(size=13),
            corner_radius=10, width=120,
        ).pack(anchor="w", padx=16, pady=(0, 10))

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
            path = path.strip().strip("{}")
            if pathlib.Path(path).suffix.lower() not in VALID_EXT:
                return
            setattr(self, path_attr, path)
            lbl.configure(text=f"📄  {os.path.basename(path)}    ✕ clear",
                           text_color=_FG)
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

    # ── Tab: Text → Image ──────────────────────────────────────────────────────

    def _build_image_tab(self, tab: ctk.CTkFrame):
        self._check_t2i_btn, self._check_t2i_label = self._make_bottom_bar(tab, self._on_check_t2i)

        scroll = ctk.CTkScrollableFrame(tab, fg_color=_BG, corner_radius=0)
        scroll.pack(fill="both", expand=True)

        _section_label(scroll, "PROMPT").pack(fill="x", padx=16, pady=(16, 4))
        self.prompt_box = self._make_prompt_box(scroll,
            "A cute cat playing in a sunny garden, photorealistic",
            "_placeholder_active")
        self.prompt_box.pack(fill="x", padx=16, pady=(0, 10))
        self._make_prompt_buttons_row(scroll, "t2i", "prompt_box", "_placeholder_active")

        _section_label(scroll, "MODEL").pack(fill="x", padx=16, pady=(0, 4))
        self.model_var = tk.StringVar(value=list(MODELS.keys())[0])
        self._model_combo = _combo(scroll, self.model_var, list(MODELS.keys()))
        self._model_combo.pack(anchor="w", padx=16, pady=(0, 12))

        self.gen_btn = _primary_btn(scroll, "✦  Generate  ✦", self._on_generate)
        self.gen_btn.pack(fill="x", padx=16, pady=(0, 8))

        _t2i_prog_wrap = ctk.CTkFrame(scroll, fg_color="transparent")
        _t2i_prog_wrap.pack(fill="x")
        self._t2i_progress_frame, self._t2i_elapsed_lbl, self._t2i_bar = \
            self._make_progress_frame(_t2i_prog_wrap, self._on_cancel_t2i)

        self._t2i_status = ctk.CTkLabel(scroll, text="", text_color=_FG2,
                                         wraplength=640, anchor="w",
                                         font=ctk.CTkFont(size=13))
        self._t2i_status.pack(fill="x", padx=16, pady=(0, 4))

        _t2i_btn_row = ctk.CTkFrame(scroll, fg_color="transparent")
        _t2i_btn_row.pack(fill="x", padx=16, pady=(0, 6))
        self._save_t2i_btn = _ghost_btn(_t2i_btn_row, "Save Image…", self._on_save_t2i)
        self._save_t2i_btn.configure(state="disabled")
        self._save_t2i_btn.pack(side="right")
        self._copy_t2i_btn = _ghost_btn(
            _t2i_btn_row, "Copy",
            lambda: self._copy_to_clipboard(self._t2i_image, self._copy_t2i_btn)
        )
        self._copy_t2i_btn.configure(state="disabled")
        self._copy_t2i_btn.pack(side="right", padx=(0, 8))

        self.image_label = ctk.CTkLabel(scroll, text="")
        self.image_label.pack(pady=(0, 16))

    # ── Tab: Image → Video ─────────────────────────────────────────────────────

    def _build_video_tab(self, tab: ctk.CTkFrame):
        self._check_i2v_btn, self._check_i2v_label = self._make_bottom_bar(tab, self._on_check_i2v)

        scroll = ctk.CTkScrollableFrame(tab, fg_color=_BG, corner_radius=0)
        scroll.pack(fill="both", expand=True)

        _section_label(scroll, "INPUT IMAGE").pack(fill="x", padx=16, pady=(16, 4))
        self._make_drop_zone(scroll, "_image_path", "_video_gen_btn")

        _section_label(scroll, "PROMPT").pack(fill="x", padx=16, pady=(0, 4))
        self._video_prompt_box = self._make_prompt_box(scroll,
            "The cat slowly turns its head and blinks",
            "_video_placeholder_active")
        self._video_prompt_box.pack(fill="x", padx=16, pady=(0, 10))
        self._make_prompt_buttons_row(scroll, "i2v", "_video_prompt_box", "_video_placeholder_active")

        _section_label(scroll, "DURATION (SECONDS)").pack(fill="x", padx=16, pady=(0, 4))
        self._duration_var = tk.IntVar(value=5)
        self._make_spinbox_row(scroll, self._duration_var, 4, 15)

        _section_label(scroll, "RESOLUTION").pack(fill="x", padx=16, pady=(0, 4))
        self._resolution_var = tk.StringVar(value="720p")
        self._make_resolution_menu(scroll, self._resolution_var)

        _section_label(scroll, "MODEL").pack(fill="x", padx=16, pady=(0, 4))
        self._video_model_var = tk.StringVar(value=DEFAULT_VIDEO_MODEL)
        self._video_model_combo = _combo(scroll, self._video_model_var, list(VIDEO_MODELS.keys()))
        self._video_model_combo.pack(anchor="w", padx=16, pady=(0, 12))

        self._video_gen_btn = _primary_btn(scroll, "✦  Generate Video  ✦", self._on_video_generate)
        self._video_gen_btn.configure(state="disabled")
        self._video_gen_btn.pack(fill="x", padx=16, pady=(0, 8))

        _i2v_prog_wrap = ctk.CTkFrame(scroll, fg_color="transparent")
        _i2v_prog_wrap.pack(fill="x")
        self._i2v_progress_frame, self._i2v_elapsed_lbl, self._i2v_bar = \
            self._make_progress_frame(_i2v_prog_wrap, self._on_cancel_i2v)

        self._i2v_status = ctk.CTkLabel(scroll, text="", text_color=_FG2,
                                         wraplength=640, anchor="w",
                                         font=ctk.CTkFont(size=13))
        self._i2v_status.pack(fill="x", padx=16, pady=(0, 16))

        self._open_i2v_btn = _ghost_btn(scroll, "Open in Player",
                                         lambda: self._open_in_player(self._i2v_saved_path))
        self._open_i2v_btn.configure(state="disabled")
        self._open_i2v_btn.pack(anchor="e", padx=16, pady=(0, 8))

    # ── Tab: Text → Video ──────────────────────────────────────────────────────

    def _build_t2v_tab(self, tab: ctk.CTkFrame):
        self._check_t2v_btn, self._check_t2v_label = self._make_bottom_bar(tab, self._on_check_t2v)

        scroll = ctk.CTkScrollableFrame(tab, fg_color=_BG, corner_radius=0)
        scroll.pack(fill="both", expand=True)

        _section_label(scroll, "PROMPT").pack(fill="x", padx=16, pady=(16, 4))
        self._t2v_prompt_box = self._make_prompt_box(scroll,
            "A dragon soaring through stormy clouds",
            "_t2v_placeholder_active")
        self._t2v_prompt_box.pack(fill="x", padx=16, pady=(0, 10))
        self._make_prompt_buttons_row(scroll, "t2v", "_t2v_prompt_box", "_t2v_placeholder_active")

        _section_label(scroll, "DURATION (SECONDS)").pack(fill="x", padx=16, pady=(0, 4))
        self._t2v_duration_var = tk.IntVar(value=5)
        self._make_spinbox_row(scroll, self._t2v_duration_var, 4, 15)

        _section_label(scroll, "RESOLUTION").pack(fill="x", padx=16, pady=(0, 4))
        self._t2v_resolution_var = tk.StringVar(value="720p")
        self._make_resolution_menu(scroll, self._t2v_resolution_var)

        _section_label(scroll, "MODEL").pack(fill="x", padx=16, pady=(0, 4))
        self._t2v_model_var = tk.StringVar(value=DEFAULT_T2V_MODEL)
        self._t2v_model_combo = _combo(scroll, self._t2v_model_var, list(T2V_MODELS.keys()))
        self._t2v_model_combo.pack(anchor="w", padx=16, pady=(0, 12))

        self._t2v_gen_btn = _primary_btn(scroll, "✦  Generate Video  ✦", self._on_t2v_generate)
        self._t2v_gen_btn.pack(fill="x", padx=16, pady=(0, 8))

        _t2v_prog_wrap = ctk.CTkFrame(scroll, fg_color="transparent")
        _t2v_prog_wrap.pack(fill="x")
        self._t2v_progress_frame, self._t2v_elapsed_lbl, self._t2v_bar = \
            self._make_progress_frame(_t2v_prog_wrap, self._on_cancel_t2v)

        self._t2v_status = ctk.CTkLabel(scroll, text="", text_color=_FG2,
                                         wraplength=640, anchor="w",
                                         font=ctk.CTkFont(size=13))
        self._t2v_status.pack(fill="x", padx=16, pady=(0, 16))

        self._open_t2v_btn = _ghost_btn(scroll, "Open in Player",
                                         lambda: self._open_in_player(self._t2v_saved_path))
        self._open_t2v_btn.configure(state="disabled")
        self._open_t2v_btn.pack(anchor="e", padx=16, pady=(0, 8))

    # ── Tab: Image → Image ─────────────────────────────────────────────────────

    def _build_i2i_tab(self, tab: ctk.CTkFrame):
        self._check_i2i_btn, self._check_i2i_label = self._make_bottom_bar(tab, self._on_check_i2i)

        scroll = ctk.CTkScrollableFrame(tab, fg_color=_BG, corner_radius=0)
        scroll.pack(fill="both", expand=True)

        _section_label(scroll, "INPUT IMAGE").pack(fill="x", padx=16, pady=(16, 4))
        self._make_drop_zone(scroll, "_i2i_image_path", "_i2i_gen_btn")

        _section_label(scroll, "PROMPT").pack(fill="x", padx=16, pady=(0, 4))
        self._i2i_prompt_box = self._make_prompt_box(scroll,
            "Transform into a watercolor painting style",
            "_i2i_placeholder_active")
        self._i2i_prompt_box.pack(fill="x", padx=16, pady=(0, 10))
        self._make_prompt_buttons_row(scroll, "i2i", "_i2i_prompt_box", "_i2i_placeholder_active")

        _section_label(scroll, "MODEL").pack(fill="x", padx=16, pady=(0, 4))
        self._i2i_model_var = tk.StringVar(value=DEFAULT_I2I_MODEL)
        self._i2i_model_combo = _combo(scroll, self._i2i_model_var, list(I2I_MODELS.keys()))
        self._i2i_model_combo.pack(anchor="w", padx=16, pady=(0, 12))

        self._i2i_gen_btn = _primary_btn(scroll, "✦  Generate  ✦", self._on_i2i_generate)
        self._i2i_gen_btn.configure(state="disabled")
        self._i2i_gen_btn.pack(fill="x", padx=16, pady=(0, 8))

        _i2i_prog_wrap = ctk.CTkFrame(scroll, fg_color="transparent")
        _i2i_prog_wrap.pack(fill="x")
        self._i2i_progress_frame, self._i2i_elapsed_lbl, self._i2i_bar = \
            self._make_progress_frame(_i2i_prog_wrap, self._on_cancel_i2i)

        self._i2i_status_lbl = ctk.CTkLabel(scroll, text="", text_color=_FG2,
                                              wraplength=640, anchor="w",
                                              font=ctk.CTkFont(size=13))
        self._i2i_status_lbl.pack(fill="x", padx=16, pady=(0, 4))

        _i2i_btn_row = ctk.CTkFrame(scroll, fg_color="transparent")
        _i2i_btn_row.pack(fill="x", padx=16, pady=(0, 6))
        self._save_i2i_btn = _ghost_btn(_i2i_btn_row, "Save Image…", self._on_save_i2i)
        self._save_i2i_btn.configure(state="disabled")
        self._save_i2i_btn.pack(side="right")
        self._copy_i2i_btn = _ghost_btn(
            _i2i_btn_row, "Copy",
            lambda: self._copy_to_clipboard(self._i2i_image, self._copy_i2i_btn)
        )
        self._copy_i2i_btn.configure(state="disabled")
        self._copy_i2i_btn.pack(side="right", padx=(0, 8))

        self._i2i_result_label = ctk.CTkLabel(scroll, text="")
        self._i2i_result_label.pack(pady=(0, 16))
        self._i2i_photo = None

    # ── Status helpers ─────────────────────────────────────────────────────────

    def _set_status(self, text: str, color: str = _FG2):
        self._t2i_status.configure(text=text, text_color=color)

    def _set_video_status(self, text: str, color: str = _FG2):
        self._i2v_status.configure(text=text, text_color=color)

    def _set_t2v_status(self, text: str, color: str = _FG2):
        self._t2v_status.configure(text=text, text_color=color)

    def _set_i2i_status(self, text: str, color: str = _FG2):
        self._i2i_status_lbl.configure(text=text, text_color=color)

    # ── T2I generation ─────────────────────────────────────────────────────────

    def _on_cancel_t2i(self):
        self._cancel_t2i.set()

    def _on_generate(self):
        prompt = self.prompt_box.get("1.0", "end").strip()
        if not prompt or self._placeholder_active:
            self._set_status("Please enter a prompt.")
            return
        if not MODELS:
            self._set_status("No models available. Check for updates.")
            return
        add_history("t2i", prompt)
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

    def _on_t2i_cancelled(self):
        if self._destroyed: return
        self._stop_progress(self._t2i_progress_frame, self._t2i_bar, "_elapsed_t2i")
        self._set_status("Cancelled.", _FG2)
        self.gen_btn.configure(state="normal")

    def _on_success(self, img: Image.Image):
        if self._destroyed: return
        self._stop_progress(self._t2i_progress_frame, self._t2i_bar, "_elapsed_t2i")
        self._t2i_image = img
        w, h = img.size
        scale = min(660 / w, 400 / h, 1.0)
        display = img.resize((round(w * scale), round(h * scale)), Image.LANCZOS) if scale < 1.0 else img
        self._photo = ctk.CTkImage(light_image=display, size=display.size)
        self.image_label.configure(image=self._photo, text="")
        self._set_status("Done!")
        self.gen_btn.configure(state="normal")
        self._save_t2i_btn.configure(state="normal")
        self._copy_t2i_btn.configure(state="normal")

    def _on_no_image(self):
        if self._destroyed: return
        self._stop_progress(self._t2i_progress_frame, self._t2i_bar, "_elapsed_t2i")
        self._set_status("No image returned.")
        self.gen_btn.configure(state="normal")

    def _on_error(self, message: str):
        if self._destroyed: return
        self._stop_progress(self._t2i_progress_frame, self._t2i_bar, "_elapsed_t2i")
        self._set_status(message, _RED)
        self.gen_btn.configure(state="normal")

    # ── I2V generation ─────────────────────────────────────────────────────────

    def _on_cancel_i2v(self):
        self._cancel_i2v.set()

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
        add_history("i2v", prompt)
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

    def _on_i2v_cancelled(self):
        if self._destroyed: return
        self._stop_progress(self._i2v_progress_frame, self._i2v_bar, "_elapsed_i2v")
        self._set_video_status("Cancelled.", _FG2)
        self._video_gen_btn.configure(state="normal")

    def _on_video_success(self, video_bytes: bytes):
        if self._destroyed: return
        self._stop_progress(self._i2v_progress_frame, self._i2v_bar, "_elapsed_i2v")
        save_path = filedialog.asksaveasfilename(
            defaultextension=".mp4", filetypes=[("MP4 video", "*.mp4")], initialfile="output.mp4",
        )
        if not save_path:
            self._set_video_status("Save cancelled.")
            self._video_gen_btn.configure(state="normal")
            return
        try:
            with open(save_path, "wb") as f:
                f.write(video_bytes)
        except Exception as e:
            self._on_video_error(f"Failed to save video: {e}")
            return
        self._set_video_status(f"Saved: {save_path}")
        self._i2v_saved_path = save_path
        self._open_i2v_btn.configure(state="normal")
        self._video_gen_btn.configure(state="normal")

    def _on_video_error(self, message: str):
        if self._destroyed: return
        self._stop_progress(self._i2v_progress_frame, self._i2v_bar, "_elapsed_i2v")
        self._set_video_status(message, _RED)
        self._video_gen_btn.configure(state="normal")

    # ── T2V generation ─────────────────────────────────────────────────────────

    def _on_cancel_t2v(self):
        self._cancel_t2v.set()

    def _on_t2v_generate(self):
        prompt = self._t2v_prompt_box.get("1.0", "end").strip()
        if not prompt or self._t2v_placeholder_active:
            self._set_t2v_status("Please enter a prompt.")
            return
        if not T2V_MODELS:
            self._set_t2v_status("No models available. Check for updates.")
            return
        add_history("t2v", prompt)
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

    def _on_t2v_cancelled(self):
        if self._destroyed: return
        self._stop_progress(self._t2v_progress_frame, self._t2v_bar, "_elapsed_t2v")
        self._set_t2v_status("Cancelled.", _FG2)
        self._t2v_gen_btn.configure(state="normal")

    def _on_t2v_success(self, video_bytes: bytes):
        if self._destroyed: return
        self._stop_progress(self._t2v_progress_frame, self._t2v_bar, "_elapsed_t2v")
        save_path = filedialog.asksaveasfilename(
            defaultextension=".mp4", filetypes=[("MP4 video", "*.mp4")], initialfile="output.mp4",
        )
        if not save_path:
            self._set_t2v_status("Save cancelled.")
            self._t2v_gen_btn.configure(state="normal")
            return
        try:
            with open(save_path, "wb") as f:
                f.write(video_bytes)
        except Exception as e:
            self._on_t2v_error(f"Failed to save video: {e}")
            return
        self._set_t2v_status(f"Saved: {save_path}")
        self._t2v_saved_path = save_path
        self._open_t2v_btn.configure(state="normal")
        self._t2v_gen_btn.configure(state="normal")

    def _on_t2v_error(self, message: str):
        if self._destroyed: return
        self._stop_progress(self._t2v_progress_frame, self._t2v_bar, "_elapsed_t2v")
        self._set_t2v_status(message, _RED)
        self._t2v_gen_btn.configure(state="normal")

    # ── I2I generation ─────────────────────────────────────────────────────────

    def _on_cancel_i2i(self):
        self._cancel_i2i.set()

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
        add_history("i2i", prompt)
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

    def _on_i2i_cancelled(self):
        if self._destroyed: return
        self._stop_progress(self._i2i_progress_frame, self._i2i_bar, "_elapsed_i2i")
        self._set_i2i_status("Cancelled.", _FG2)
        self._i2i_gen_btn.configure(state="normal")

    def _on_i2i_success(self, img: Image.Image):
        if self._destroyed: return
        self._stop_progress(self._i2i_progress_frame, self._i2i_bar, "_elapsed_i2i")
        self._i2i_image = img
        w, h = img.size
        scale = min(660 / w, 400 / h, 1.0)
        display = img.resize((round(w * scale), round(h * scale)), Image.LANCZOS) if scale < 1.0 else img
        self._i2i_photo = ctk.CTkImage(light_image=display, size=display.size)
        self._i2i_result_label.configure(image=self._i2i_photo, text="")
        self._set_i2i_status("Done!")
        self._i2i_gen_btn.configure(state="normal")
        self._save_i2i_btn.configure(state="normal")
        self._copy_i2i_btn.configure(state="normal")

    def _on_i2i_no_image(self):
        if self._destroyed: return
        self._stop_progress(self._i2i_progress_frame, self._i2i_bar, "_elapsed_i2i")
        self._set_i2i_status("No image returned.")
        self._i2i_gen_btn.configure(state="normal")

    def _on_i2i_error(self, message: str):
        if self._destroyed: return
        self._stop_progress(self._i2i_progress_frame, self._i2i_bar, "_elapsed_i2i")
        self._set_i2i_status(message, _RED)
        self._i2i_gen_btn.configure(state="normal")

    # ── Save ───────────────────────────────────────────────────────────────────

    def _on_save_t2i(self):
        img = getattr(self, "_t2i_image", None)
        if img is None: return
        path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG image", "*.png"), ("JPEG image", "*.jpg"), ("All files", "*.*")],
            initialfile="output.png",
        )
        if path:
            img.save(path)
            self._set_status(f"Saved: {path}")

    def _on_save_i2i(self):
        img = getattr(self, "_i2i_image", None)
        if img is None: return
        path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG image", "*.png"), ("JPEG image", "*.jpg"), ("All files", "*.*")],
            initialfile="output.png",
        )
        if path:
            img.save(path)
            self._set_i2i_status(f"Saved: {path}")

    def _open_in_player(self, path: str | None) -> None:
        if path:
            subprocess.run(["open", path])

    def _copy_to_clipboard(self, img, btn: ctk.CTkButton) -> None:
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
                tmp_path = f.name
            img.save(tmp_path, format="PNG")
            subprocess.run(
                ["osascript", "-e",
                 f'set the clipboard to (read (POSIX file "{tmp_path}") as «class PNGf»)'],
                check=True, capture_output=True,
            )
        except Exception:
            return
        finally:
            if tmp_path:
                os.unlink(tmp_path)
        btn.configure(text="Copied!")
        self.root.after(1500, lambda: btn.configure(text="Copy"))

    # ── Check for model updates ────────────────────────────────────────────────

    def _on_check_t2i(self):
        self._check_t2i_btn.configure(state="disabled", text="Checking…")
        threading.Thread(target=self._run_check_t2i, daemon=True).start()

    def _run_check_t2i(self):
        try:
            new_t2i, removed_t2i = find_model_changes(dict(MODELS), "t2i")
        except Exception as e:
            self.root.after(0, self._on_check_error, "t2i", str(e))
            return
        self.root.after(0, self._on_check_t2i_done, new_t2i, removed_t2i)

    def _on_check_t2i_done(self, new_t2i, removed_t2i):
        self._check_t2i_btn.configure(state="normal", text="Check for updates")
        _append_log([f"CHECK T2I: {len(new_t2i)} new, {len(removed_t2i)} removed"])
        if not new_t2i and not removed_t2i:
            self._check_t2i_label.configure(text="Model list is up to date.")
            return
        self._check_t2i_label.configure(text="")
        NewModelsDialog(self.root, new_t2i, removed_t2i, "Text → Image", self._apply_t2i_changes)

    def _apply_t2i_changes(self, to_add, to_remove):
        log_lines = []
        for label, api_path in to_add:
            MODELS[label] = api_path
            log_lines.append(f"ADDED T2I: {label} ({api_path})")
        for label, api_path in to_remove:
            MODELS.pop(label, None)
            log_lines.append(f"REMOVED T2I: {label} ({api_path})")
        if log_lines: _append_log(log_lines)
        if self.model_var.get() not in MODELS:
            self.model_var.set(next(iter(MODELS)) if MODELS else "")
        self._model_combo.configure(values=list(MODELS.keys()))
        parts = [*(["Added " + str(len(to_add))] if to_add else []),
                 *(["Removed " + str(len(to_remove))] if to_remove else [])]
        if parts: self._check_t2i_label.configure(text=f"{', '.join(parts)} model(s).")
        _save_user_models()

    def _on_check_i2v(self):
        self._check_i2v_btn.configure(state="disabled", text="Checking…")
        threading.Thread(target=self._run_check_i2v, daemon=True).start()

    def _run_check_i2v(self):
        try:
            new_i2v, removed_i2v = find_model_changes(dict(VIDEO_MODELS), "i2v")
        except Exception as e:
            self.root.after(0, self._on_check_error, "i2v", str(e))
            return
        self.root.after(0, self._on_check_i2v_done, new_i2v, removed_i2v)

    def _on_check_i2v_done(self, new_i2v, removed_i2v):
        self._check_i2v_btn.configure(state="normal", text="Check for updates")
        _append_log([f"CHECK I2V: {len(new_i2v)} new, {len(removed_i2v)} removed"])
        if not new_i2v and not removed_i2v:
            self._check_i2v_label.configure(text="Model list is up to date.")
            return
        self._check_i2v_label.configure(text="")
        NewModelsDialog(self.root, new_i2v, removed_i2v, "Image → Video", self._apply_i2v_changes)

    def _apply_i2v_changes(self, to_add, to_remove):
        log_lines = []
        for label, api_path in to_add:
            VIDEO_MODELS[label] = api_path
            log_lines.append(f"ADDED I2V: {label} ({api_path})")
        for label, api_path in to_remove:
            VIDEO_MODELS.pop(label, None)
            log_lines.append(f"REMOVED I2V: {label} ({api_path})")
        if log_lines: _append_log(log_lines)
        if self._video_model_var.get() not in VIDEO_MODELS:
            self._video_model_var.set(next(iter(VIDEO_MODELS)) if VIDEO_MODELS else "")
        self._video_model_combo.configure(values=list(VIDEO_MODELS.keys()))
        parts = [*(["Added " + str(len(to_add))] if to_add else []),
                 *(["Removed " + str(len(to_remove))] if to_remove else [])]
        if parts: self._check_i2v_label.configure(text=f"{', '.join(parts)} model(s).")
        _save_user_models()

    def _on_check_t2v(self):
        self._check_t2v_btn.configure(state="disabled", text="Checking…")
        threading.Thread(target=self._run_check_t2v, daemon=True).start()

    def _run_check_t2v(self):
        try:
            new_t2v, removed_t2v = find_model_changes(dict(T2V_MODELS), "t2v")
        except Exception as e:
            self.root.after(0, self._on_check_error, "t2v", str(e))
            return
        self.root.after(0, self._on_check_t2v_done, new_t2v, removed_t2v)

    def _on_check_t2v_done(self, new_t2v, removed_t2v):
        self._check_t2v_btn.configure(state="normal", text="Check for updates")
        _append_log([f"CHECK T2V: {len(new_t2v)} new, {len(removed_t2v)} removed"])
        if not new_t2v and not removed_t2v:
            self._check_t2v_label.configure(text="Model list is up to date.")
            return
        self._check_t2v_label.configure(text="")
        NewModelsDialog(self.root, new_t2v, removed_t2v, "Text → Video", self._apply_t2v_changes)

    def _apply_t2v_changes(self, to_add, to_remove):
        log_lines = []
        for label, api_path in to_add:
            T2V_MODELS[label] = api_path
            log_lines.append(f"ADDED T2V: {label} ({api_path})")
        for label, api_path in to_remove:
            T2V_MODELS.pop(label, None)
            log_lines.append(f"REMOVED T2V: {label} ({api_path})")
        if log_lines: _append_log(log_lines)
        if self._t2v_model_var.get() not in T2V_MODELS:
            self._t2v_model_var.set(next(iter(T2V_MODELS)) if T2V_MODELS else "")
        self._t2v_model_combo.configure(values=list(T2V_MODELS.keys()))
        parts = [*(["Added " + str(len(to_add))] if to_add else []),
                 *(["Removed " + str(len(to_remove))] if to_remove else [])]
        if parts: self._check_t2v_label.configure(text=f"{', '.join(parts)} model(s).")
        _save_user_models()

    def _on_check_i2i(self):
        self._check_i2i_btn.configure(state="disabled", text="Checking…")
        threading.Thread(target=self._run_check_i2i, daemon=True).start()

    def _run_check_i2i(self):
        try:
            new_i2i, removed_i2i = find_model_changes(dict(I2I_MODELS), "i2i")
        except Exception as e:
            self.root.after(0, self._on_check_error, "i2i", str(e))
            return
        self.root.after(0, self._on_check_i2i_done, new_i2i, removed_i2i)

    def _on_check_i2i_done(self, new_i2i, removed_i2i):
        self._check_i2i_btn.configure(state="normal", text="Check for updates")
        _append_log([f"CHECK I2I: {len(new_i2i)} new, {len(removed_i2i)} removed"])
        if not new_i2i and not removed_i2i:
            self._check_i2i_label.configure(text="Model list is up to date.")
            return
        self._check_i2i_label.configure(text="")
        NewModelsDialog(self.root, new_i2i, removed_i2i, "Image → Image", self._apply_i2i_changes)

    def _apply_i2i_changes(self, to_add, to_remove):
        log_lines = []
        for label, api_path in to_add:
            I2I_MODELS[label] = api_path
            log_lines.append(f"ADDED I2I: {label} ({api_path})")
        for label, api_path in to_remove:
            I2I_MODELS.pop(label, None)
            log_lines.append(f"REMOVED I2I: {label} ({api_path})")
        if log_lines: _append_log(log_lines)
        if self._i2i_model_var.get() not in I2I_MODELS:
            self._i2i_model_var.set(next(iter(I2I_MODELS)) if I2I_MODELS else "")
        self._i2i_model_combo.configure(values=list(I2I_MODELS.keys()))
        parts = [*(["Added " + str(len(to_add))] if to_add else []),
                 *(["Removed " + str(len(to_remove))] if to_remove else [])]
        if parts: self._check_i2i_label.configure(text=f"{', '.join(parts)} model(s).")
        _save_user_models()

    def _on_check_error(self, tab: str, message: str):
        msg = f"Could not reach Modellix docs. ({message})"
        mapping = {
            "t2i": (self._check_t2i_btn, self._check_t2i_label),
            "i2v": (self._check_i2v_btn, self._check_i2v_label),
            "t2v": (self._check_t2v_btn, self._check_t2v_label),
            "i2i": (self._check_i2i_btn, self._check_i2i_label),
        }
        btn, lbl = mapping[tab]
        btn.configure(state="normal", text="Check for updates")
        lbl.configure(text=msg)

    # ── Close ──────────────────────────────────────────────────────────────────

    def _on_close(self):
        self._destroyed = True
        self.root.destroy()


if __name__ == "__main__":
    root = TkinterDnD.Tk()
    App(root)
    root.mainloop()
