import os
import pathlib
import subprocess
import tempfile
import tkinter as tk
from tkinter import filedialog
import tkinter.font as tkfont
from typing import Callable

import customtkinter as ctk
from tkinterdnd2 import DND_FILES

from prompts import (
    add_favorite, add_template, get_favorites, get_history,
    get_templates, remove_template,
)

# ── color tokens ───────────────────────────────────────────────────────────────
_BG       = "#F2F2F7"
_CARD     = "#FFFFFF"
_ACCENT   = "#007AFF"
_ACCENT_H = "#0063D6"
_FG       = "#000000"
_FG2      = "#6C6C70"
_RED      = "#FF3B30"
_PILL_BG  = "#E5E5EA"
_BORDER   = "#C6C6C8"


# ── simple factories ───────────────────────────────────────────────────────────

def section_label(parent, text: str) -> ctk.CTkLabel:
    return ctk.CTkLabel(parent, text=text,
                        font=ctk.CTkFont(size=11, weight="bold"),
                        text_color=_FG2, anchor="w")


def primary_btn(parent, text: str, command, height: int = 48, **kw) -> ctk.CTkButton:
    return ctk.CTkButton(parent, text=text, command=command,
                         fg_color=_ACCENT, hover_color=_ACCENT_H,
                         text_color=_CARD, font=ctk.CTkFont(size=15, weight="bold"),
                         corner_radius=12, height=height, **kw)


def ghost_btn(parent, text: str, command, height: int = 32, **kw) -> ctk.CTkButton:
    return ctk.CTkButton(parent, text=text, command=command,
                         fg_color="transparent", hover_color=_PILL_BG,
                         text_color=_ACCENT, border_color=_ACCENT, border_width=1,
                         font=ctk.CTkFont(size=12), corner_radius=8, height=height, **kw)


def combo(parent, var: tk.StringVar, values: list) -> ctk.CTkComboBox:
    fnt = tkfont.Font(size=13)
    w = max((fnt.measure(v) for v in values), default=100) + 55
    cb = ctk.CTkComboBox(parent, variable=var, values=values, state="readonly",
                         fg_color=_CARD, button_color=_BORDER, button_hover_color=_PILL_BG,
                         border_color=_BORDER, dropdown_fg_color=_CARD,
                         text_color=_FG, dropdown_text_color=_FG,
                         font=ctk.CTkFont(size=13), dropdown_font=ctk.CTkFont(size=13),
                         corner_radius=10, width=w)
    cb._entry.bind("<Button-1>", lambda e: cb._open_dropdown_menu())
    return cb


# ── PromptBox ──────────────────────────────────────────────────────────────────

class PromptBox:
    def __init__(self, parent, placeholder: str):
        self._placeholder = placeholder
        self._active = True
        self._box = ctk.CTkTextbox(parent, height=88, wrap="word",
                                   fg_color=_CARD, border_color=_BORDER, border_width=1,
                                   text_color=_FG2, font=ctk.CTkFont(size=14),
                                   corner_radius=10)
        self._box.insert("1.0", placeholder)
        self._box.bind("<FocusIn>",  self._on_focus_in)
        self._box.bind("<FocusOut>", self._on_focus_out)

    def _on_focus_in(self, _e):
        if self._active:
            self._box.delete("1.0", "end")
            self._box.configure(text_color=_FG)
            self._active = False

    def _on_focus_out(self, _e):
        if not self._box.get("1.0", "end").strip():
            self._box.insert("1.0", self._placeholder)
            self._box.configure(text_color=_FG2)
            self._active = True

    def get_text(self) -> str | None:
        if self._active:
            return None
        return self._box.get("1.0", "end").strip() or None

    def set_text(self, text: str) -> None:
        self._box.delete("1.0", "end")
        self._box.configure(text_color=_FG)
        self._box.insert("1.0", text)
        self._active = False

    def pack(self, **kw):
        self._box.pack(**kw)


# ── prompt buttons row ─────────────────────────────────────────────────────────

def make_prompt_buttons_row(parent, root: tk.Tk, tab_key: str,
                            prompt_box: PromptBox) -> None:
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
        prompt_box.set_text(text)
        _close_popup()

    def _make_popup(anchor: ctk.CTkButton, height: int) -> ctk.CTkToplevel:
        _close_popup()
        popup = ctk.CTkToplevel(root)
        popup.overrideredirect(True)
        popup.lift()
        anchor.update_idletasks()
        x = anchor.winfo_rootx()
        y = anchor.winfo_rooty() + anchor.winfo_height() + 2
        popup.geometry(f"320x{height}+{x}+{y}")
        popup.focus_force()
        _popup[0] = popup
        popup.bind("<FocusOut>", lambda _e: root.after(50, _close_popup))
        return popup

    def _open_str_popup(items: list[str], anchor: ctk.CTkButton) -> None:
        if not items:
            return
        popup = _make_popup(anchor, min(len(items) * 38 + 8, 240))
        scroll = ctk.CTkScrollableFrame(popup, fg_color=_CARD, corner_radius=8)
        scroll.pack(fill="both", expand=True, padx=1, pady=1)
        for text in items:
            label = text[:55] + ("…" if len(text) > 55 else "")
            ctk.CTkButton(scroll, text=label, anchor="w",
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
            ctk.CTkButton(item_row, text=item["name"], anchor="w",
                          fg_color="transparent", hover_color=_PILL_BG,
                          text_color=_FG, font=ctk.CTkFont(size=12),
                          corner_radius=6, height=34,
                          command=lambda t=item["text"]: _insert_text(t),
                          ).pack(side="left", fill="x", expand=True)
            if not item["builtin"]:
                ctk.CTkButton(item_row, text="✕", width=30, height=34,
                              fg_color="transparent", hover_color=_PILL_BG,
                              text_color=_FG2, font=ctk.CTkFont(size=11),
                              corner_radius=6,
                              command=lambda n=item["name"]: (
                                  remove_template(tab_key, n),
                                  _open_template_popup(anchor),
                              )).pack(side="right")

        def _save_as_template() -> None:
            text = prompt_box.get_text()
            if not text:
                return
            dlg = ctk.CTkInputDialog(text="Template name:", title="Save Template")
            name = dlg.get_input()
            if name and name.strip():
                add_template(tab_key, name.strip(), text)
                _open_template_popup(anchor)

        ctk.CTkButton(scroll, text="＋ Save current as template…", anchor="w",
                      fg_color="transparent", hover_color=_PILL_BG,
                      text_color=_ACCENT, font=ctk.CTkFont(size=12),
                      corner_radius=6, height=34, command=_save_as_template,
                      ).pack(fill="x", padx=4, pady=(4, 1))

    hist_btn = ghost_btn(row, "🕐 History ▾", lambda: None)
    hist_btn.configure(command=lambda: _open_str_popup(get_history(tab_key), hist_btn))
    hist_btn.pack(side="left", padx=(0, 6))

    fav_btn = ghost_btn(row, "★ Favorites ▾", lambda: None)
    fav_btn.configure(command=lambda: _open_str_popup(get_favorites(tab_key), fav_btn))
    fav_btn.pack(side="left", padx=(0, 6))

    tmpl_btn = ghost_btn(row, "📋 Templates ▾", lambda: None)
    tmpl_btn.configure(command=lambda: _open_template_popup(tmpl_btn))
    tmpl_btn.pack(side="left")

    save_btn = ghost_btn(row, "★ Save", lambda: None)
    save_btn.pack(side="right")

    def _on_save_favorite() -> None:
        text = prompt_box.get_text()
        if not text:
            return
        if text in get_favorites(tab_key):
            save_btn.configure(text="Already saved")
        else:
            add_favorite(tab_key, text)
            save_btn.configure(text="Saved!")
        root.after(1500, lambda: save_btn.configure(text="★ Save"))

    save_btn.configure(command=_on_save_favorite)


# ── spinbox, resolution, drop zone ────────────────────────────────────────────

def make_spinbox_row(parent, var: tk.IntVar, lo: int, hi: int) -> None:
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
        btn = ctk.CTkButton(row, text=txt, width=36, height=36, command=cmd,
                             fg_color=_PILL_BG, hover_color=_BORDER, text_color=_FG,
                             corner_radius=8, font=ctk.CTkFont(size=18))
        if txt == "−":
            btn.pack(side="left")
            val_lbl.pack(side="left", padx=6)
        else:
            btn.pack(side="left")


def make_resolution_menu(parent, var: tk.StringVar) -> None:
    ctk.CTkOptionMenu(parent, variable=var, values=["720p", "480p"],
                      fg_color=_CARD, button_color=_BORDER, button_hover_color=_PILL_BG,
                      dropdown_fg_color=_CARD, text_color=_FG, dropdown_text_color=_FG,
                      font=ctk.CTkFont(size=13), dropdown_font=ctk.CTkFont(size=13),
                      corner_radius=10, width=120,
                      ).pack(anchor="w", padx=16, pady=(0, 10))


def make_drop_zone(parent, on_set: Callable[[str], None],
                   on_clear: Callable[[], None]) -> None:
    zone = ctk.CTkFrame(parent, fg_color=_CARD, corner_radius=10, height=90,
                         border_color=_ACCENT, border_width=2)
    zone.pack(fill="x", padx=16, pady=(0, 10))
    zone.pack_propagate(False)
    lbl = ctk.CTkLabel(zone, text="🖼  Drop image here  or  Browse…",
                        text_color=_ACCENT, font=ctk.CTkFont(size=13), cursor="hand2")
    lbl.place(relx=0.5, rely=0.5, anchor="center")
    VALID_EXT = {".jpg", ".jpeg", ".png", ".webp"}
    current: list[str | None] = [None]

    def _set_file(path: str) -> None:
        path = path.strip().strip("{}")
        if pathlib.Path(path).suffix.lower() not in VALID_EXT:
            return
        current[0] = path
        lbl.configure(text=f"📄  {os.path.basename(path)}    ✕ clear", text_color=_FG)
        on_set(path)

    def _clear_file() -> None:
        current[0] = None
        lbl.configure(text="🖼  Drop image here  or  Browse…", text_color=_ACCENT)
        on_clear()

    def _on_click(_e=None) -> None:
        if current[0]:
            _clear_file()
        else:
            path = filedialog.askopenfilename(
                title="Select input image",
                filetypes=[("Image files", "*.jpg *.jpeg *.png *.webp"), ("All files", "*.*")],
            )
            if path:
                _set_file(path)

    lbl.bind("<Button-1>", _on_click)
    zone.bind("<Button-1>", _on_click)
    zone.drop_target_register(DND_FILES)
    zone.dnd_bind("<<Drop>>", lambda e: _set_file(e.data))


# ── progress ──────────────────────────────────────────────────────────────────

def make_progress_frame(parent, cancel_cmd) -> tuple:
    frame = ctk.CTkFrame(parent, fg_color="transparent")
    bar = ctk.CTkProgressBar(frame, mode="indeterminate",
                               progress_color=_ACCENT, fg_color=_PILL_BG,
                               height=6, corner_radius=3)
    bar.pack(fill="x", pady=(0, 6))
    row = ctk.CTkFrame(frame, fg_color="transparent")
    row.pack(fill="x")
    lbl = ctk.CTkLabel(row, text="Generating… 0s",
                        text_color=_FG2, font=ctk.CTkFont(size=13), anchor="w")
    lbl.pack(side="left", fill="x", expand=True)
    ctk.CTkButton(row, text="Cancel", command=cancel_cmd,
                   fg_color="transparent", hover_color=_PILL_BG,
                   text_color=_RED, border_color=_RED, border_width=1,
                   font=ctk.CTkFont(size=12), corner_radius=8, height=28, width=70,
                   ).pack(side="right")
    return frame, lbl, bar


def _tick(root: tk.Tk, lbl: ctk.CTkLabel, elapsed_ref: list,
          alive_fn: Callable[[], bool]) -> None:
    if elapsed_ref[0] is None or not alive_fn():
        return
    lbl.configure(text=f"Generating… {elapsed_ref[0]}s")
    elapsed_ref[0] += 1
    root.after(1000, _tick, root, lbl, elapsed_ref, alive_fn)


def start_progress(root: tk.Tk, frame, bar, lbl, elapsed_ref: list,
                   alive_fn: Callable[[], bool]) -> None:
    elapsed_ref[0] = 0
    bar.start()
    frame.pack(fill="x", padx=16, pady=(0, 4))
    _tick(root, lbl, elapsed_ref, alive_fn)


def stop_progress(frame, bar, elapsed_ref: list) -> None:
    elapsed_ref[0] = None
    bar.stop()
    frame.pack_forget()


# ── bottom bar ────────────────────────────────────────────────────────────────

def make_bottom_bar(parent, check_cmd) -> tuple[ctk.CTkButton, ctk.CTkLabel]:
    bar = ctk.CTkFrame(parent, fg_color=_CARD, corner_radius=0, height=48)
    bar.pack(side="bottom", fill="x")
    bar.pack_propagate(False)
    ctk.CTkFrame(bar, fg_color=_BORDER, corner_radius=0, height=1).place(x=0, y=0, relwidth=1)
    btn = ghost_btn(bar, "Check for updates", check_cmd, width=140)
    btn.pack(side="right", padx=16, pady=8)
    lbl = ctk.CTkLabel(bar, text="", text_color=_FG2, font=ctk.CTkFont(size=12), anchor="w")
    lbl.pack(side="left", fill="x", expand=True, padx=16, pady=8)
    return btn, lbl


# ── utilities ─────────────────────────────────────────────────────────────────

def open_in_player(path: str | None) -> None:
    if path:
        subprocess.run(["open", path])


def copy_to_clipboard(root: tk.Tk, img, btn: ctk.CTkButton) -> None:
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
    root.after(1500, lambda: btn.configure(text="Copy"))
