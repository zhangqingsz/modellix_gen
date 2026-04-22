import tkinter as tk
import customtkinter as ctk

from config import get_api_key, set_api_key
from ui_widgets import (
    _BG, _CARD, _FG, _FG2, _RED, _ACCENT, _ACCENT_H, _BORDER, _PILL_BG,
    ghost_btn, primary_btn,
)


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
        ctk.CTkLabel(self, text="Model Updates",
                     font=ctk.CTkFont(size=17, weight="bold"),
                     text_color=_FG).pack(anchor="w", padx=20, pady=(16, 8))
        scroll = ctk.CTkScrollableFrame(self, fg_color=_BG, corner_radius=0)
        scroll.pack(fill="both", expand=True, padx=12, pady=4)

        def _section(title, entries, color=_FG2):
            ctk.CTkLabel(scroll, text=title, font=ctk.CTkFont(size=12, weight="bold"),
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
            ctk.CTkLabel(scroll, text=title, font=ctk.CTkFont(size=12, weight="bold"),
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
        ghost_btn(btn_row, "Check All",   self._select_all).pack(side="left")
        ghost_btn(btn_row, "Uncheck All", self._deselect_all).pack(side="left", padx=8)
        primary_btn(btn_row, "Apply Changes", self._apply_changes, height=36).pack(side="right")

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
        ctk.CTkButton(self, text="Continue", command=self._on_save,
                      width=320, height=38, fg_color=_ACCENT, hover_color=_ACCENT_H,
                      font=ctk.CTkFont(size=14, weight="bold"), corner_radius=10,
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
