"""
claude-term launcher
Indigo-Nx workbench launcher for Claude Code CLI
"""

import customtkinter as ctk
import json
import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from datetime import datetime
from tkinter import filedialog

try:
    from PIL import Image as PILImage, ImageTk, ImageEnhance
except ImportError:
    PILImage = ImageTk = ImageEnhance = None

SCRIPT_DIR = Path(__file__).parent
BG_IMAGE_PATH = SCRIPT_DIR / "launcher_bg.png"

# ── Config ──────────────────────────────────────────────────────────────────

CONFIG_FILE = Path.home() / ".claude-term" / "launcher.json"
DEFAULT_WORKSPACE = Path.home()

MODELS = [
    ("Sonnet 4.6  (default)", "claude-sonnet-4-6"),
    ("Opus 4.6    (powerful)", "claude-opus-4-6"),
    ("Haiku 4.5   (fast)",     "claude-haiku-4-5-20251001"),
]

# Dirs to hide from project list
SKIP_DIRS = {
    "blog-notes", "generated-images", ".git", "__pycache__",
    "node_modules", ".next", "build", "dist",
}

# ── Colours ──────────────────────────────────────────────────────────────────

BG       = "#0a0e1a"
PANEL    = "#0f1422"
BORDER   = "#1e2540"
CYAN     = "#00eeff"
MUTED    = "#3a4060"
TEXT     = "#c8d4e8"
DIM      = "#5a6480"
GREEN    = "#00ff88"
AMBER    = "#ffaa00"
ACTIVE   = "#0a1a2a"

# ── Project detection ────────────────────────────────────────────────────────

STACK_MARKERS = [
    (["package.json"],                   "Next.js", CYAN),
    (["requirements.txt", "*.py"],       "Python",  "#8888ff"),
    (["*.ino"],                          "Arduino", GREEN),
    (["Cargo.toml"],                     "Rust",    AMBER),
    (["*.csproj", "*.cs"],               "C#",      "#cc88ff"),
    (["go.mod"],                         "Go",      "#44ddff"),
]

def detect_stack(path: Path) -> tuple[str, str]:
    import glob as _glob
    for markers, label, colour in STACK_MARKERS:
        for marker in markers:
            if "*" in marker:
                if list(path.glob(marker)):
                    return label, colour
            elif (path / marker).exists():
                return label, colour
    return "Dir", MUTED

def get_projects(workspace: Path) -> list[dict]:
    projects = []
    if not workspace.exists():
        return projects
    for p in sorted(workspace.iterdir()):
        if not p.is_dir():
            continue
        if p.name in SKIP_DIRS or p.name.startswith("."):
            continue
        stack, colour = detect_stack(p)
        projects.append({"name": p.name, "path": str(p), "stack": stack, "colour": colour})
    return projects

# ── Config persistence ───────────────────────────────────────────────────────

def load_config() -> dict:
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text())
        except Exception:
            pass
    return {"recent": [], "last_model": "claude-sonnet-4-6", "last_project": "", "workspace": str(DEFAULT_WORKSPACE)}

def save_config(cfg: dict):
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2))

def push_recent(cfg: dict, project_name: str):
    recent = cfg.get("recent", [])
    if project_name in recent:
        recent.remove(project_name)
    recent.insert(0, project_name)
    cfg["recent"] = recent[:6]

# ── Launch logic ─────────────────────────────────────────────────────────────

def build_claude_cmd(model: str, continue_: bool, verbose: bool, auto: bool, extra: str) -> str:
    parts = ["claude"]
    if model != "claude-sonnet-4-6":
        parts += ["--model", model]
    if continue_:
        parts.append("--continue")
    if verbose:
        parts.append("--verbose")
    if auto:
        parts.append("--dangerously-skip-permissions")
    if extra.strip():
        parts += extra.strip().split()
    return " ".join(parts)

def launch_terminal(project_path: str, claude_cmd: str):
    """Open Claude Code in Windows Terminal (cmd tab)."""
    path = Path(project_path)
    try:
        subprocess.Popen(
            ["wt", "-d", str(path), "cmd", "/k", claude_cmd],
            creationflags=subprocess.DETACHED_PROCESS,
        )
    except FileNotFoundError:
        subprocess.Popen(
            f'start cmd /k "cd /d {path} && {claude_cmd}"',
            shell=True,
        )

def _find_pwsh() -> str:
    """Return full path to pwsh.exe, falling back to powershell.exe."""
    candidates = [
        r"C:\Program Files\PowerShell\7\pwsh.exe",
        r"C:\Program Files\PowerShell\pwsh.exe",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    # Try PATH
    import shutil
    found = shutil.which("pwsh")
    if found:
        return found
    return "powershell"  # built-in fallback


def launch_powershell(project_path: str, claude_cmd: str):
    """Open Claude Code in PowerShell (via Windows Terminal if available)."""
    path = Path(project_path)
    pwsh = _find_pwsh()
    try:
        subprocess.Popen(
            ["wt", "-d", str(path), pwsh, "-NoExit", "-Command", claude_cmd],
            creationflags=subprocess.DETACHED_PROCESS,
        )
    except FileNotFoundError:
        # Fall back: launch shell directly without wt
        try:
            subprocess.Popen(
                [pwsh, "-NoExit", "-Command", claude_cmd],
                cwd=str(path),
                creationflags=subprocess.CREATE_NEW_CONSOLE,
            )
        except FileNotFoundError:
            subprocess.Popen(
                ["powershell", "-NoExit", "-Command", claude_cmd],
                cwd=str(path),
                creationflags=subprocess.CREATE_NEW_CONSOLE,
            )

# ── App ──────────────────────────────────────────────────────────────────────

class LauncherApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self.title("CLAW // Claude Code Launcher — Indigo-Nx")
        self.geometry("820x560")
        self.minsize(720, 480)
        self.configure(fg_color=BG)
        self.resizable(True, True)

        self.cfg = load_config()
        self.workspace = Path(self.cfg.get("workspace", str(DEFAULT_WORKSPACE)))
        self.projects = get_projects(self.workspace)
        self.selected_project: dict | None = None
        self.project_buttons: list[ctk.CTkButton] = []

        self._build_ui()
        self._restore_selection()

    # ── UI construction ──────────────────────────────────────────────────────

    def _build_ui(self):
        import random

        # ── Full-window background canvas (base layer) ──────────────────────
        self._bg_canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        self._bg_canvas.place(x=0, y=0, relwidth=1, relheight=1)

        self._bg_img_tk = None
        self._bg_img_pil = None
        self._bg_resized = None
        self._win_w = 0
        self._win_h = 0

        # Load background image at ~25% opacity (very faded)
        if PILImage and BG_IMAGE_PATH.exists():
            raw = PILImage.open(BG_IMAGE_PATH).convert("RGBA")
            bg_hex = BG.lstrip("#")
            bg_rgb = tuple(int(bg_hex[i:i+2], 16) for i in (0, 2, 4))
            bg_solid = PILImage.new("RGBA", raw.size, (*bg_rgb, 255))
            self._bg_img_pil = PILImage.blend(bg_solid, raw, alpha=0.25)

        # Multiple random scanlines at different speeds
        self._scanlines = []
        for _ in range(5):
            self._scanlines.append({
                "y": random.randint(0, 600),
                "speed": random.uniform(1.0, 4.0),
                "width": random.randint(40, 120),
                "intensity": random.uniform(0.08, 0.22),
            })

        # Blended panel colour for embedded tk widgets (approximates 50% overlay)
        _bg = tuple(int(BG.lstrip("#")[i:i+2], 16) for i in (0,2,4))
        _pn = tuple(int(PANEL.lstrip("#")[i:i+2], 16) for i in (0,2,4))
        self._panel_blend = "#{:02x}{:02x}{:02x}".format(*[(_bg[j]+_pn[j])//2 for j in range(3)])

        self._bg_canvas.bind("<Configure>", self._on_bg_resize)

        self._build_header()
        self._build_project_panel()
        self._build_config_panel()

        # Start animation
        self._animate_scanlines()

    def _build_header(self):
        # Header is canvas text — semi-transparent overlay rendered in PIL
        c = self._bg_canvas
        self._txt_header_title = c.create_text(
            12, 16, text="CLAW // CLAUDE CODE LAUNCHER", anchor="nw",
            font=("Consolas", 13, "bold"), fill=CYAN, tags="ui_header",
        )
        self._txt_header_ver = c.create_text(
            0, 16, text="indigo-nx workbench  v0.1", anchor="ne",
            font=("Consolas", 11), fill=DIM, tags="ui_header",
        )

    def _build_project_panel(self):
        # ── Left panel — all on the full-window canvas, overlay in PIL ──────
        c = self._bg_canvas

        # Workspace label (truncated to fit) + browse button
        ws_display = str(self.workspace)
        if len(ws_display) > 22:
            ws_display = ws_display[:3] + "..." + ws_display[-(22-6):]
        self._txt_workspace = c.create_text(
            10, 57, text=ws_display, anchor="nw",
            font=("Consolas", 9), fill=DIM, tags="ui_left",
        )
        self._browse_btn = ctk.CTkButton(
            c, text="...", width=32, height=18,
            font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            fg_color=MUTED, hover_color=BORDER, text_color=CYAN,
            corner_radius=4, command=self._browse_workspace,
        )
        c.create_window(224, 54, anchor="nw", window=self._browse_btn, tags="ui_left_w")

        # "PROJECTS" label
        self._txt_projects_hdr = c.create_text(
            12, 78, text="PROJECTS", anchor="nw",
            font=("Consolas", 10, "bold"), fill=DIM, tags="ui_left",
        )

        # Scrollable project list — tk.Canvas embedded on main canvas
        self._proj_canvas = tk.Canvas(c, bg=self._panel_blend, highlightthickness=0, width=240)
        self._proj_canvas_win = c.create_window(
            0, 96, anchor="nw", window=self._proj_canvas,
            width=258, height=400, tags="ui_left_w",
        )
        self._proj_scroll_y = 0
        self._proj_items = []  # (text_id, proj_dict)

        # Bind mouse wheel for scrolling
        self._proj_canvas.bind("<MouseWheel>", self._on_proj_scroll)
        self._proj_canvas.bind("<Enter>", lambda e: self._proj_canvas.focus_set())

        self._populate_project_list()

    def _build_config_panel(self):
        # ── Right panel config widgets — directly on the full-window bg canvas

        c = self._bg_canvas
        # Left panel width offset — widgets go in the right portion
        self._left_w = 260
        self._header_h = 48
        PAD = 24

        # Canvas text items (fully transparent)
        self._txt_project = c.create_text(
            0, 0, text="— select a project —", anchor="nw",
            font=("Consolas", 14, "bold"), fill=CYAN, tags="ui",
        )
        self._txt_path = c.create_text(
            0, 0, text="", anchor="nw",
            font=("Consolas", 10), fill=DIM, tags="ui",
        )
        self._txt_model = c.create_text(
            0, 0, text="MODEL", anchor="nw",
            font=("Consolas", 10, "bold"), fill=DIM, tags="ui",
        )
        self._txt_flags = c.create_text(
            0, 0, text="FLAGS", anchor="nw",
            font=("Consolas", 10, "bold"), fill=DIM, tags="ui",
        )
        self._txt_extra = c.create_text(
            0, 0, text="EXTRA FLAGS", anchor="nw",
            font=("Consolas", 10, "bold"), fill=DIM, tags="ui",
        )
        self._txt_preview = c.create_text(
            0, 0, text="", anchor="nw",
            font=("Consolas", 10), fill=DIM, tags="ui",
        )

        # Text layout — (y_frac of right panel area, text_id)
        self._text_layout = [
            (0.02,  self._txt_project),
            (0.08,  self._txt_path),
            (0.17,  self._txt_model),
            (0.33,  self._txt_flags),
            (0.49,  self._txt_extra),
            (0.65,  self._txt_preview),
        ]

        # Interactive widgets on the canvas
        model_labels = [m[0] for m in MODELS]
        last_model_label = next(
            (m[0] for m in MODELS if m[1] == self.cfg.get("last_model", "claude-sonnet-4-6")),
            model_labels[0]
        )
        self.model_var = ctk.StringVar(value=last_model_label)
        self.model_menu = ctk.CTkOptionMenu(
            c, variable=self.model_var, values=model_labels,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=PANEL, button_color=MUTED, button_hover_color=CYAN,
            text_color=TEXT, dropdown_fg_color=PANEL,
            dropdown_text_color=TEXT, dropdown_hover_color=ACTIVE,
            height=30,
        )

        flags_container = tk.Frame(c, bg=self._panel_blend)
        self.continue_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            flags_container, text="--continue", variable=self.continue_var,
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=TEXT, fg_color=CYAN, hover_color=MUTED,
            checkmark_color=BG, height=20, width=20,
        ).pack(side="left", padx=(0, 20))
        self.verbose_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            flags_container, text="--verbose", variable=self.verbose_var,
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=TEXT, fg_color=CYAN, hover_color=MUTED,
            checkmark_color=BG, height=20, width=20,
        ).pack(side="left", padx=(0, 20))
        self.auto_var = ctk.BooleanVar(value=False)
        self._auto_cb = ctk.CTkCheckBox(
            flags_container, text="AUTO", variable=self.auto_var,
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            text_color=AMBER, fg_color=AMBER, hover_color=MUTED,
            checkmark_color=BG, height=20, width=20,
            command=self._on_auto_toggle,
        )
        self._auto_cb.pack(side="left")

        self.extra_entry = ctk.CTkEntry(
            c, placeholder_text="e.g. --no-cache --debug",
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color=PANEL, border_color=MUTED, text_color=TEXT,
            placeholder_text_color=DIM, height=28,
        )

        btn_container = tk.Frame(c, bg=self._panel_blend)
        self.launch_btn = ctk.CTkButton(
            btn_container, text="TERMINAL",
            font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
            fg_color=CYAN, hover_color="#00ccdd", text_color=BG,
            height=42, corner_radius=6,
            command=lambda: self._launch("terminal"),
        )
        self.launch_btn.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.launch_ps_btn = ctk.CTkButton(
            btn_container, text="POWERSHELL",
            font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
            fg_color=MUTED, hover_color="#4a5070", text_color=TEXT,
            height=42, corner_radius=6,
            command=lambda: self._launch("powershell"),
        )
        self.launch_ps_btn.pack(side="left", fill="x", expand=True, padx=(6, 0))

        # Widget layout — (y_frac of right panel area, widget, stretch)
        self._canvas_widgets = [
            (0.22,  self.model_menu,    True),
            (0.38,  flags_container,    False),
            (0.54,  self.extra_entry,   True),
            (0.86,  btn_container,      True),
        ]
        for _, widget, _ in self._canvas_widgets:
            c.create_window(0, 0, anchor="nw", window=widget, tags="widget")

        # Semi-transparent panel areas (rendered in PIL)
        self._panel_rects = [
            (0.21, 0.08, 0.5),
            (0.37, 0.07, 0.4),
            (0.53, 0.07, 0.5),
            (0.85, 0.12, 0.5),
        ]

        # Bindings
        self.model_var.trace_add("write", lambda *_: self._update_preview())
        self.continue_var.trace_add("write", lambda *_: self._update_preview())
        self.verbose_var.trace_add("write", lambda *_: self._update_preview())
        self.auto_var.trace_add("write", lambda *_: self._update_preview())
        self.extra_entry.bind("<KeyRelease>", lambda *_: self._update_preview())

    # ── Full-window background + CRT scanlines ───────────────────────────────

    def _on_bg_resize(self, event):
        """Resize background image to fill entire window."""
        cw, ch = event.width, event.height
        if cw < 10 or ch < 10:
            return
        self._win_w, self._win_h = cw, ch
        if self._bg_img_pil:
            self._bg_resized = self._bg_img_pil.resize((cw, ch), PILImage.LANCZOS).convert("RGB")
        else:
            self._bg_resized = None
        self._reposition_config_widgets()
        self._render_frame()

    def _reposition_config_widgets(self):
        """Reposition all canvas items on resize."""
        cw, ch = self._win_w, self._win_h
        if cw < 10 or ch < 10:
            return

        # Header text
        self._bg_canvas.coords(self._txt_header_title, 12, 16)
        self._bg_canvas.coords(self._txt_header_ver, cw - 12, 16)

        # Left panel items
        self._bg_canvas.coords(self._txt_workspace, 10, 57)
        # Browse button window
        for wid in self._bg_canvas.find_withtag("ui_left_w"):
            item_type = self._bg_canvas.type(wid)
            if item_type == "window":
                x, y = self._bg_canvas.coords(wid)
                if y < 80:  # browse button
                    self._bg_canvas.coords(wid, 224, 54)
                else:  # project list canvas
                    self._bg_canvas.coords(wid, 0, 96)
                    self._bg_canvas.itemconfigure(wid, height=ch - 100)
        self._bg_canvas.coords(self._txt_projects_hdr, 12, 78)

        # Right panel area starts after left panel, below header
        rx = self._left_w + 24
        ry = self._header_h
        rh = ch - ry
        rw = cw - rx - 24

        # Reposition text
        for y_frac, tid in self._text_layout:
            self._bg_canvas.coords(tid, rx, ry + int(rh * y_frac))

        # Reposition interactive widgets
        items = self._bg_canvas.find_withtag("widget")
        for i, (y_frac, widget, stretch) in enumerate(self._canvas_widgets):
            if i < len(items):
                self._bg_canvas.coords(items[i], rx, ry + int(rh * y_frac))
                if stretch:
                    self._bg_canvas.itemconfigure(items[i], width=rw)

    def _render_frame(self):
        """Composite full-window background + panels + multi-scanlines."""
        import numpy as np
        cw, ch = self._win_w, self._win_h
        if cw < 10 or ch < 10:
            return

        if self._bg_resized is not None:
            frame_arr = np.array(self._bg_resized, dtype=np.float32)
        else:
            bg_hex = BG.lstrip("#")
            bg_rgb = tuple(int(bg_hex[i:i+2], 16) for i in (0, 2, 4))
            frame_arr = np.full((ch, cw, 3), bg_rgb, dtype=np.float32)

        # Semi-transparent dark panels
        panel_hex = PANEL.lstrip("#")
        panel_rgb = np.array([int(panel_hex[i:i+2], 16) for i in (0, 2, 4)], dtype=np.float32)

        # Header bar overlay (full width, top 48px) — 50% opacity
        hh = min(self._header_h, ch)
        if hh > 0:
            frame_arr[0:hh, :] = frame_arr[0:hh, :] * 0.5 + panel_rgb * 0.5

        # Left panel overlay (260px wide, below header) — 50% opacity
        lw = min(self._left_w, cw)
        if lw > 0 and ch > hh:
            frame_arr[hh:ch, 0:lw] = frame_arr[hh:ch, 0:lw] * 0.5 + panel_rgb * 0.5

        # Right panel widget backing rects
        rx = self._left_w + 20
        ry = self._header_h
        rh = ch - ry
        rw = cw - rx - 20
        for y_frac, h_frac, alpha in self._panel_rects:
            y1 = max(0, ry + int(rh * y_frac))
            y2 = min(ch, ry + int(rh * (y_frac + h_frac)))
            x1, x2 = rx, min(cw, rx + rw)
            if y2 > y1 and x2 > x1:
                region = frame_arr[y1:y2, x1:x2]
                frame_arr[y1:y2, x1:x2] = region * (1 - alpha) + panel_rgb * alpha

        # Static scanlines: dim every even row across full window
        frame_arr[::2] *= 0.90

        # Multiple moving scanline bands at different speeds
        ys = np.arange(ch, dtype=np.float32)
        for sl in self._scanlines:
            band_y = sl["y"] % ch
            band_h = sl["width"]
            intensity = sl["intensity"]
            dist = np.minimum(np.abs(ys - band_y), ch - np.abs(ys - band_y))
            mask = dist < band_h
            if np.any(mask):
                boost = intensity * (1.0 - dist[mask] / band_h)
                frame_arr[mask] += boost[:, None, None] * 255

        frame_arr = np.clip(frame_arr, 0, 255).astype(np.uint8)
        pil_frame = PILImage.fromarray(frame_arr, "RGB")
        self._bg_img_tk = ImageTk.PhotoImage(pil_frame)

        self._bg_canvas.delete("crt_bg")
        self._bg_canvas.create_image(0, 0, anchor="nw", image=self._bg_img_tk, tags="crt_bg")
        self._bg_canvas.tag_lower("crt_bg")

    def _animate_scanlines(self):
        """Advance multiple scanlines at different speeds."""
        for sl in self._scanlines:
            sl["y"] += sl["speed"]
        if self._win_w > 10 and self._win_h > 10:
            self._render_frame()
        self.after(50, self._animate_scanlines)

    # ── Project list ─────────────────────────────────────────────────────────

    def _populate_project_list(self):
        pc = self._proj_canvas
        pc.delete("all")
        self._proj_items = []
        self.project_buttons = []
        ROW_H = 22
        for i, proj in enumerate(self.projects):
            y = i * ROW_H
            # Truncate long names so they don't overlap the badge
            name = proj["name"]
            if len(name) > 20:
                name = name[:19] + ".."
            # Project name
            tid = pc.create_text(
                10, y + 2, text=name, anchor="nw",
                font=("Consolas", 11), fill=TEXT, tags=("proj", f"p{i}"),
            )
            # Stack badge
            pc.create_text(
                245, y + 3, text=proj["stack"], anchor="ne",
                font=("Consolas", 8), fill=proj["colour"], tags=("proj", f"p{i}"),
            )
            # Hover + click bindings
            tag = f"p{i}"
            pc.tag_bind(tag, "<Enter>", lambda e, t=tag: pc.itemconfigure(t, fill=CYAN))
            pc.tag_bind(tag, "<Leave>", lambda e, t=tag, p=proj: self._proj_reset_color(t, p))
            pc.tag_bind(tag, "<Button-1>", lambda e, p=proj: self._select_project(p))
            self._proj_items.append((tid, proj))
            self.project_buttons.append((tid, proj))
        # Set scroll region
        total_h = len(self.projects) * ROW_H
        pc.configure(scrollregion=(0, 0, 258, total_h))

    def _proj_reset_color(self, tag, proj):
        """Reset project item colors after hover."""
        pc = self._proj_canvas
        items = pc.find_withtag(tag)
        for item in items:
            # Check if this is the selected project
            if self.selected_project and proj["name"] == self.selected_project["name"]:
                pc.itemconfigure(item, fill=CYAN)
            else:
                # First item is name (TEXT color), second is badge (proj colour)
                item_tags = pc.gettags(item)
                if pc.type(item) == "text":
                    text = pc.itemcget(item, "text")
                    if text == proj["name"]:
                        pc.itemconfigure(item, fill=TEXT)
                    else:
                        pc.itemconfigure(item, fill=proj["colour"])

    def _on_proj_scroll(self, event):
        """Scroll the project list."""
        self._proj_canvas.yview_scroll(-1 * (event.delta // 120), "units")

    # ── Interaction ──────────────────────────────────────────────────────────

    def _browse_workspace(self):
        path = filedialog.askdirectory(
            title="Select workspace folder",
            initialdir=str(self.workspace),
        )
        if not path:
            return
        self.workspace = Path(path)
        self.cfg["workspace"] = str(self.workspace)
        save_config(self.cfg)
        ws_display = str(self.workspace)
        if len(ws_display) > 22:
            ws_display = ws_display[:3] + "..." + ws_display[-(22-6):]
        self._bg_canvas.itemconfigure(self._txt_workspace, text=ws_display)
        self.projects = get_projects(self.workspace)
        self.selected_project = None
        self._bg_canvas.itemconfigure(self._txt_project, text="— select a project —")
        self._bg_canvas.itemconfigure(self._txt_path, text="")
        self._populate_project_list()

    def _select_project(self, proj: dict):
        self.selected_project = proj
        self._bg_canvas.itemconfigure(self._txt_project, text=proj["name"])
        self._bg_canvas.itemconfigure(self._txt_path, text=proj["path"])
        self.launch_btn.configure(state="normal")
        self.launch_ps_btn.configure(state="normal")
        self._update_preview()
        self._highlight_selected(proj["name"])

    def _select_by_name(self, name: str):
        for proj in self.projects:
            if proj["name"] == name:
                self._select_project(proj)
                return

    def _highlight_selected(self, name: str):
        pc = self._proj_canvas
        for tid, proj in self.project_buttons:
            if proj["name"] == name:
                pc.itemconfigure(tid, fill=CYAN)
            else:
                pc.itemconfigure(tid, fill=TEXT)

    def _get_model_id(self) -> str:
        label = self.model_var.get()
        return next((m[1] for m in MODELS if m[0] == label), "claude-sonnet-4-6")

    def _on_auto_toggle(self):
        if self.auto_var.get():
            self._auto_cb.configure(text_color=AMBER, fg_color=AMBER)
            self._bg_canvas.itemconfigure(self._txt_preview, fill=AMBER)
        else:
            self._auto_cb.configure(text_color=AMBER, fg_color=AMBER)
            self._bg_canvas.itemconfigure(self._txt_preview, fill=DIM)
        self._update_preview()

    def _update_preview(self):
        cmd = build_claude_cmd(
            model=self._get_model_id(),
            continue_=self.continue_var.get(),
            verbose=self.verbose_var.get(),
            auto=self.auto_var.get(),
            extra=self.extra_entry.get(),
        )
        self._bg_canvas.itemconfigure(self._txt_preview, text=f"> {cmd}")

    def _launch(self, mode: str = "terminal"):
        launch_path = self.selected_project["path"] if self.selected_project else str(self.workspace)

        model_id = self._get_model_id()
        cmd = build_claude_cmd(
            model=model_id,
            continue_=self.continue_var.get(),
            verbose=self.verbose_var.get(),
            auto=self.auto_var.get(),
            extra=self.extra_entry.get(),
        )

        if mode == "powershell":
            launch_powershell(launch_path, cmd)
            btn = self.launch_ps_btn
            reset = lambda: btn.configure(text="POWERSHELL", fg_color=MUTED, text_color=TEXT)
        else:
            launch_terminal(launch_path, cmd)
            btn = self.launch_btn
            reset = lambda: btn.configure(text="TERMINAL", fg_color=CYAN, text_color=BG)

        self.cfg["last_model"] = model_id
        if self.selected_project:
            push_recent(self.cfg, self.selected_project["name"])
            self.cfg["last_project"] = self.selected_project["name"]
        save_config(self.cfg)

        btn.configure(text="LAUNCHED", fg_color=GREEN, text_color=BG)
        self.after(1800, reset)

    def _restore_selection(self):
        pass  # intentionally blank — user selects manually each session


# ── Entry ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Bootstrap missing deps
    try:
        import customtkinter
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "customtkinter"])
        import customtkinter as ctk  # noqa

    from warning_screen import show_warning
    if not show_warning("CLAW"):
        sys.exit(0)

    app = LauncherApp()
    app.mainloop()
