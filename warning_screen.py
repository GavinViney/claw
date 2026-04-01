"""
Indigo-Nx Release Warning Screen
Drop this file into any project and call show_warning() before launching.
Returns True if the user accepted, False if they bailed.
Supports "do not show again" — stores flag in ~/.indigo-nx/<app_key>_warning.json
"""
from __future__ import annotations
import json
import sys
import random
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
import customtkinter as ctk

_BG       = "#020810"
_SURF     = "#060f1a"
_BORDER   = "#0a2030"
_CYAN     = "#00eeff"
_RED      = "#ff2200"
_AMBER    = "#ffaa00"
_TEXT     = "#b0d8e8"
_DIM      = "#2a4858"
_FONT     = "Segoe UI"

WARNING_LINES = [
    "This is unofficial software — use it on your own terms.",
    "It does what it says, but we make no promises beyond that.",
    "",
    "You know your setup better than we do.",
    "Use your judgement and you'll be fine.",
    "",
    "// BUILT WITH CARE. USED AT YOUR DISCRETION. //",
    "",
    "Continuing means you're cool with that.",
]

# Word(s) in the centrepiece line to censor (set to None to disable)
_CENSOR_WORD = None


class _GlitchCensor(tk.Canvas):
    """Canvas that renders a line of text with an animated glitch censor bar."""

    _INTERVAL = 80  # ms between frames

    def __init__(self, parent, text, censor_word, fg, bar_color, font_tuple, bg):
        fh = font_tuple[1] + 18
        super().__init__(parent, bg=bg, highlightthickness=0, height=fh, bd=0)
        self._text       = text
        self._censor     = censor_word
        self._fg         = fg
        self._bar_color  = bar_color
        self._font_tuple = font_tuple
        self._bg         = bg
        self._tkfont     = None
        self._ticking    = False
        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, _=None):
        if self._tkfont is None:
            family, size, *rest = self._font_tuple
            weight = rest[0] if rest else "normal"
            self._tkfont = tkfont.Font(family=family, size=size, weight=weight)
        self._draw()
        if not self._ticking:
            self._ticking = True
            self.after(self._INTERVAL, self._tick)

    def _draw(self):
        self.delete("all")
        w = self.winfo_width()
        if w < 2:
            return
        h    = self.winfo_height()
        cx   = w // 2
        cy   = h // 2
        fh   = self._tkfont.metrics("linespace")

        # Draw full text (bar will cover the profanity)
        self.create_text(cx, cy, text=self._text, font=self._font_tuple,
                         fill=self._fg, anchor="center")

        # Locate censored word within the string
        idx    = self._text.find(self._censor)
        before = self._text[:idx]
        total_w = self._tkfont.measure(self._text)
        left_edge = cx - total_w // 2

        bar_x1 = left_edge + self._tkfont.measure(before) - 2
        bar_x2 = left_edge + self._tkfont.measure(before + self._censor) + 2
        bar_y1 = cy - fh // 2 - 3
        bar_y2 = cy + fh // 2 + 3

        # Jitter
        jx = random.randint(-2, 2)
        jy = random.randint(-1, 1)
        bx1, bx2 = bar_x1 + jx, bar_x2 + jx
        by1, by2 = bar_y1 + jy, bar_y2 + jy

        # Main bar — rare flicker to cyan
        bar_c = _CYAN if random.random() < 0.04 else self._bar_color
        self.create_rectangle(bx1, by1, bx2, by2, fill=bar_c, outline="")

        # Scan lines
        for sy in range(int(by1) + 1, int(by2), 2):
            if random.random() > 0.25:
                self.create_line(bx1, sy, bx2, sy, fill="#0a0a0a")

        # Glitch artifact — occasional horizontal slice
        if random.random() > 0.72:
            ax  = random.randint(int(bx1) - 6, int(bx2) + 6)
            ay  = random.randint(int(by1), int(by2))
            aw  = random.randint(4, 14)
            ac  = random.choice([_CYAN, _AMBER, "#ffffff"])
            self.create_rectangle(ax, ay, ax + aw, ay + 2, fill=ac, outline="")

        # Occasional edge bleed — thin line poking out the side
        if random.random() > 0.85:
            bleed_y = random.randint(int(by1), int(by2))
            bleed_x = bx2 + random.randint(1, 8)
            self.create_line(bx2, bleed_y, bleed_x, bleed_y, fill=_CYAN)

    def _tick(self):
        self._draw()
        self.after(self._INTERVAL, self._tick)


def _warn_config_path(app_name: str) -> Path:
    """Return path to the per-app warning config file."""
    key = app_name.lower().replace(" ", "-").replace("/", "-")
    return Path.home() / ".indigo-nx" / f"{key}_warning.json"


def _is_suppressed(app_name: str) -> bool:
    """Check if the user has opted out of the warning for this app."""
    cfg = _warn_config_path(app_name)
    if cfg.exists():
        try:
            data = json.loads(cfg.read_text())
            return data.get("suppress", False)
        except Exception:
            pass
    return False


def _save_suppress(app_name: str, suppress: bool):
    """Save the suppress flag for this app."""
    cfg = _warn_config_path(app_name)
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps({"suppress": suppress}, indent=2))


def show_warning(app_name: str = "Indigo-Nx Tool") -> bool:
    """
    Display the branded warning screen.
    Blocks until the user accepts or exits.
    Returns True if accepted (or suppressed), False if rejected/closed.
    """
    # Skip if user previously chose "do not show again"
    if _is_suppressed(app_name):
        return True

    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")

    accepted = [False]

    root = ctk.CTk()
    root.title(f"{app_name}  //  A NOTE FIRST")
    root.geometry("480x460")
    root.resizable(False, False)
    root.configure(fg_color=_BG)
    root.protocol("WM_DELETE_WINDOW", lambda: _reject(root, accepted))

    # Centre on screen
    root.update_idletasks()
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    x  = (sw - 480) // 2
    y  = (sh - 460) // 2
    root.geometry(f"480x460+{x}+{y}")

    # Header bar
    header = ctk.CTkFrame(root, fg_color=_AMBER, corner_radius=0, height=36)
    header.pack(fill="x")
    header.pack_propagate(False)
    ctk.CTkLabel(
        header,
        text="  //  BEFORE YOU DIVE IN",
        font=ctk.CTkFont(_FONT, 11, "bold"),
        text_color=_BG,
        anchor="w",
    ).pack(side="left", padx=12)

    # App name
    ctk.CTkLabel(
        root,
        text=app_name.upper(),
        font=ctk.CTkFont("Courier New", 10),
        text_color=_CYAN,
    ).pack(pady=(12, 4))

    # Warning box
    box = ctk.CTkFrame(root, fg_color=_SURF, corner_radius=4,
                       border_color=_BORDER, border_width=1)
    box.pack(fill="x", padx=24, pady=(4, 12))

    for line in WARNING_LINES:
        if _CENSOR_WORD and _CENSOR_WORD in line:
            _GlitchCensor(
                box,
                text=line,
                censor_word=_CENSOR_WORD,
                fg=_AMBER,
                bar_color="#0d0d0d",
                font_tuple=("Courier New", 11, "bold"),
                bg=_SURF,
            ).pack(fill="x", padx=16, pady=(6, 6))
        elif line == "":
            ctk.CTkLabel(box, text="", height=2).pack()
        else:
            ctk.CTkLabel(
                box,
                text=line,
                font=ctk.CTkFont(_FONT, 11),
                text_color=_TEXT,
                wraplength=400,
                justify="center",
            ).pack(padx=16, pady=1)

    ctk.CTkLabel(box, text="", height=4).pack()

    # "Do not show again" checkbox
    suppress_var = ctk.BooleanVar(value=False)
    ctk.CTkCheckBox(
        root,
        text="Don't show this again",
        variable=suppress_var,
        font=ctk.CTkFont(_FONT, 10),
        text_color=_DIM,
        fg_color=_CYAN,
        hover_color="#3a4858",
        checkmark_color=_BG,
        height=20, width=20,
    ).pack(pady=(0, 8))

    # Buttons
    btn_row = ctk.CTkFrame(root, fg_color="transparent")
    btn_row.pack(pady=(0, 14))

    ctk.CTkButton(
        btn_row,
        text="GOT IT -- LET'S GO",
        font=ctk.CTkFont(_FONT, 12, "bold"),
        fg_color=_CYAN,
        hover_color="#00ccdd",
        text_color=_BG,
        width=180, height=32,
        corner_radius=2,
        command=lambda: _accept(root, accepted, app_name, suppress_var),
    ).pack(side="left", padx=8)

    ctk.CTkButton(
        btn_row,
        text="EXIT",
        font=ctk.CTkFont(_FONT, 12),
        fg_color=_SURF,
        hover_color=_RED,
        text_color=_DIM,
        width=80, height=32,
        corner_radius=2,
        command=lambda: _reject(root, accepted),
    ).pack(side="left", padx=8)

    # Footer
    ctk.CTkLabel(
        root,
        text="indigo-nx.com  //  no warranties expressed or implied",
        font=ctk.CTkFont(_FONT, 9),
        text_color=_DIM,
    ).pack(side="bottom", pady=8)

    root.mainloop()
    return accepted[0]


def _accept(root, accepted, app_name=None, suppress_var=None):
    accepted[0] = True
    if app_name and suppress_var and suppress_var.get():
        _save_suppress(app_name, True)
    root.destroy()


def _reject(root, accepted):
    accepted[0] = False
    root.destroy()


if __name__ == "__main__":
    # Preview
    result = show_warning("DevScan")
    print("Accepted:", result)
    if not result:
        sys.exit(0)
