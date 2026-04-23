"""ModellixGen — CustomTkinter UI (iOS-style)
Run: python3 app.py
"""

import tkinter as tk
from tkinterdnd2 import TkinterDnD

import customtkinter as ctk

from config import get_api_key
from dialogs import APIKeyDialog
from settings import load_settings
from tabs.i2i import I2ITab
from tabs.i2v import I2VTab
from tabs.t2i import T2ITab
from tabs.t2v import T2VTab
from ui_widgets import _BG, _CARD, _FG, _ACCENT, _PILL_BG, _BORDER

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

TAB_NAMES = ["Text → Image", "Image → Video", "Text → Video", "Image → Image"]


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("ModellixGen")
        self.root.resizable(True, True)
        self.root.minsize(700, 640)
        self.root.geometry("720x800")
        self.root.configure(bg=_BG)
        self._alive = [True]
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_ui()
        self._restore_last_models()
        self.root.after(1, self._check_api_key_on_start)
        self.root.after(1500, self._startup_check_models)

    def _check_api_key_on_start(self) -> None:
        if not get_api_key():
            APIKeyDialog(self.root, on_cancel_exit=True)

    def _startup_check_models(self) -> None:
        self._t2i._on_check()
        self._i2v._on_check()
        self._t2v._on_check()
        self._i2i._on_check()

    def _restore_last_models(self) -> None:
        last = load_settings().get("last_model", {})
        self._t2i.restore_model(last.get("t2i"))
        self._i2v.restore_model(last.get("i2v"))
        self._t2v.restore_model(last.get("t2v"))
        self._i2i.restore_model(last.get("i2i"))

    def _build_ui(self) -> None:
        navbar = ctk.CTkFrame(self.root, fg_color=_CARD, corner_radius=0, height=52)
        navbar.pack(fill="x")
        navbar.pack_propagate(False)
        ctk.CTkLabel(navbar, text="ModellixGen",
                     font=ctk.CTkFont(size=17, weight="bold"),
                     text_color=_FG).place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkFrame(self.root, fg_color=_BORDER, corner_radius=0, height=1).pack(fill="x")

        tab_wrap = ctk.CTkFrame(self.root, fg_color=_BG, height=54)
        tab_wrap.pack(fill="x", padx=16)
        tab_wrap.pack_propagate(False)
        self._tab_seg = ctk.CTkSegmentedButton(
            tab_wrap, values=TAB_NAMES, command=self._on_tab_change,
            fg_color=_PILL_BG, selected_color=_CARD, selected_hover_color=_CARD,
            unselected_color=_PILL_BG, unselected_hover_color=_PILL_BG,
            text_color=_FG, font=ctk.CTkFont(size=12, weight="bold"),
            corner_radius=8, height=36,
        )
        self._tab_seg.pack(fill="x", pady=9)
        self._tab_seg.set(TAB_NAMES[0])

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

        alive_fn = lambda: self._alive[0]
        self._t2i = T2ITab(self._tab_frames["Text → Image"],  self.root, alive_fn)
        self._i2v = I2VTab(self._tab_frames["Image → Video"], self.root, alive_fn)
        self._t2v = T2VTab(self._tab_frames["Text → Video"],  self.root, alive_fn)
        self._i2i = I2ITab(self._tab_frames["Image → Image"], self.root, alive_fn)

        self._current_tab = TAB_NAMES[0]
        self._tab_frames[TAB_NAMES[0]].pack(fill="both", expand=True)

    def _on_tab_change(self, name: str) -> None:
        if name == self._current_tab:
            return
        self._tab_frames[self._current_tab].pack_forget()
        self._current_tab = name
        self._tab_frames[name].pack(fill="both", expand=True)

    def _on_close(self) -> None:
        self._alive[0] = False
        self.root.destroy()


if __name__ == "__main__":
    root = TkinterDnD.Tk()
    App(root)
    root.mainloop()
