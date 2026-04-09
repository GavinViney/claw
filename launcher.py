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

class Tooltip:
    """Hover tooltip for any tkinter/CTk widget."""
    def __init__(self, widget, text: str, bg=None, fg=None):
        self.widget = widget
        self.text = text
        self.bg = bg or "#1a1e2e"
        self.fg = fg or "#c8d4e8"
        self.tw = None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")

    def _show(self, event=None):
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tw = tk.Toplevel(self.widget)
        self.tw.wm_overrideredirect(True)
        self.tw.wm_geometry(f"+{x}+{y}")
        label = tk.Label(
            self.tw, text=self.text, background=self.bg, foreground=self.fg,
            relief="solid", borderwidth=1, font=("Consolas", 9),
            justify="left", padx=6, pady=4, wraplength=320,
        )
        label.pack()

    def _hide(self, event=None):
        if self.tw:
            self.tw.destroy()
            self.tw = None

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
    return {"recent": [], "starred": [], "last_model": "claude-sonnet-4-6", "last_project": "", "workspace": str(DEFAULT_WORKSPACE)}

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

def build_claude_cmd(model: str, continue_: bool, verbose: bool,
                     effort: str, session_name: str, permission_mode: str,
                     worktree: bool, fork_session: bool, add_dirs: str,
                     resume: bool, extra: str) -> str:
    parts = ["claude"]
    if model != "claude-sonnet-4-6":
        parts += ["--model", model]
    if continue_ and not resume:
        parts.append("--continue")
    if resume:
        parts.append("--resume")
    if fork_session and (continue_ or resume):
        parts.append("--fork-session")
    if verbose:
        parts.append("--verbose")
    if effort and effort != "default":
        parts += ["--effort", effort]
    if session_name.strip():
        parts += ["--name", f'"{session_name.strip()}"']
    if permission_mode and permission_mode != "default":
        parts += ["--permission-mode", permission_mode]
    if worktree:
        parts.append("--worktree")
    if add_dirs.strip():
        for d in add_dirs.strip().split(","):
            d = d.strip()
            if d:
                parts += ["--add-dir", f'"{d}"']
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
        self.geometry("860x680")
        self.minsize(780, 580)
        self.configure(fg_color=BG)
        self.resizable(True, True)

        self.cfg = load_config()
        self.workspace = Path(self.cfg.get("workspace", str(DEFAULT_WORKSPACE)))
        self.projects = get_projects(self.workspace)
        self.selected_project: dict | None = None
        self.project_buttons: list[ctk.CTkButton] = []
        self._nav_index = -1  # keyboard navigation index

        self._build_ui()
        self._bind_shortcuts()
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
        for _ in range(3):
            self._scanlines.append({
                "y": random.randint(0, 600),
                "speed": random.uniform(0.8, 2.5),
                "width": random.randint(50, 100),
                "intensity": random.uniform(0.04, 0.12),
            })

        # Blended panel colour for embedded tk widgets (approximates 50% overlay)
        _bg = tuple(int(BG.lstrip("#")[i:i+2], 16) for i in (0,2,4))
        _pn = tuple(int(PANEL.lstrip("#")[i:i+2], 16) for i in (0,2,4))
        self._panel_blend = "#{:02x}{:02x}{:02x}".format(*[(_bg[j]+_pn[j])//2 for j in range(3)])

        self._bg_canvas.bind("<Configure>", self._on_bg_resize)

        self._build_header()
        self._build_project_panel()
        self._build_config_panel()

        # Force initial layout after window is mapped
        self.update_idletasks()
        w = self._bg_canvas.winfo_width()
        h = self._bg_canvas.winfo_height()
        if w > 10 and h > 10:
            self._win_w, self._win_h = w, h
            if self._bg_img_pil:
                self._bg_resized = self._cover_fit_bg(w, h, PILImage.LANCZOS)
            self._reposition_config_widgets()

        # Start animation
        self._animate_scanlines()

    def _bind_shortcuts(self):
        """Global keyboard shortcuts."""
        self.bind("<Return>", lambda e: self._launch("terminal"))
        self.bind("<Shift-Return>", lambda e: self._launch("powershell"))
        self.bind("<Up>", lambda e: self._nav_project(-1))
        self.bind("<Down>", lambda e: self._nav_project(1))
        self.bind("<Escape>", self._on_escape)
        self.bind("<Control-f>", lambda e: self._focus_search())
        # '/' to focus search — only if not already typing in an entry
        self.bind("/", self._on_slash_key)

    def _nav_project(self, delta: int):
        """Navigate project list with arrow keys."""
        if not hasattr(self, '_proj_row_order') or not self._proj_row_order:
            return
        if self._nav_index < 0 and self.selected_project:
            # Find current selection in row order
            for i, p in enumerate(self._proj_row_order):
                if p["name"] == self.selected_project["name"]:
                    self._nav_index = i
                    break
        self._nav_index = max(0, min(len(self._proj_row_order) - 1, self._nav_index + delta))
        proj = self._proj_row_order[self._nav_index]
        self._select_project(proj)
        # Scroll to show selected
        ROW_H = 26
        total = len(self._proj_row_order) * ROW_H
        if total > 0:
            self._proj_canvas.yview_moveto(max(0, (self._nav_index * ROW_H - 52)) / max(1, total))

    def _focus_search(self):
        self._filter_entry.focus_set()

    def _on_slash_key(self, event):
        """Focus search on '/' unless already in a text entry."""
        if isinstance(event.widget, (tk.Entry, ctk.CTkEntry)):
            return  # let the character through
        # Check if focus is on an entry's internal widget
        focused = str(self.focus_get())
        if "entry" in focused.lower():
            return
        self._focus_search()
        return "break"

    def _on_escape(self, event):
        """Clear search and return focus to main window."""
        if self._filter_entry.get():
            self._filter_entry.delete(0, "end")
            self._on_filter_change()
        self.focus_set()

    def _build_header(self):
        # Header is canvas text — semi-transparent overlay rendered in PIL
        c = self._bg_canvas
        self._txt_header_title = c.create_text(
            12, 16, text="CLAW // CLAUDE CODE LAUNCHER", anchor="nw",
            font=("Consolas", 13, "bold"), fill=CYAN, tags="ui_header",
        )
        self._txt_header_ver = c.create_text(
            0, 16, text="indigo-nx workbench  v0.2", anchor="ne",
            font=("Consolas", 11), fill=DIM, tags="ui_header",
        )

    def _build_project_panel(self):
        # ── Left panel — all on the full-window canvas, overlay in PIL ──────
        c = self._bg_canvas

        # Workspace label (truncated to fit) + browse button
        ws_display = str(self.workspace)
        if len(ws_display) > 22:
            ws_display = ws_display[:3] + "..." + ws_display[-(22-6):]
        # Initial left_top based on default 680 height * 0.2
        _init_top = 136
        self._txt_workspace = c.create_text(
            10, _init_top, text=ws_display, anchor="nw",
            font=("Consolas", 10, "bold"), fill=CYAN, tags="ui_left",
        )
        self._browse_btn = ctk.CTkButton(
            c, text="...", width=32, height=18,
            font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            fg_color=MUTED, hover_color=BORDER, text_color=CYAN,
            corner_radius=4, command=self._browse_workspace,
        )
        c.create_window(224, _init_top - 3, anchor="nw", window=self._browse_btn, tags="ui_left_w")

        # New project button
        self._new_proj_btn = ctk.CTkButton(
            c, text="+", width=24, height=18,
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            fg_color=MUTED, hover_color=BORDER, text_color=GREEN,
            corner_radius=4, command=self._new_project_dialog,
        )
        c.create_window(196, _init_top - 3, anchor="nw", window=self._new_proj_btn, tags="ui_left_w")

        # Search / filter entry
        self._filter_text = ""
        self._filter_frame = tk.Frame(c, bg=self._panel_blend)
        self._filter_entry = ctk.CTkEntry(
            self._filter_frame, placeholder_text="/ search projects...",
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color=PANEL, border_color=MUTED, text_color=TEXT,
            placeholder_text_color=DIM, height=22,
        )
        self._filter_entry.pack(fill="x")
        self._filter_entry.bind("<KeyRelease>", self._on_filter_change)

        # New project inline entry (hidden by default)
        self._new_proj_frame = tk.Frame(c, bg=self._panel_blend)
        self._new_proj_entry = ctk.CTkEntry(
            self._new_proj_frame, placeholder_text="project name...",
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color=PANEL, border_color=GREEN, text_color=TEXT,
            placeholder_text_color=DIM, height=22,
        )
        self._new_proj_entry.pack(side="left", fill="x", expand=True, padx=(0, 2))
        self._new_proj_ok = ctk.CTkButton(
            self._new_proj_frame, text="\u2713", width=22, height=22,
            font=ctk.CTkFont(family="Consolas", size=10, weight="bold"),
            fg_color=MUTED, hover_color=BORDER, text_color=GREEN,
            corner_radius=4, command=self._create_new_project,
        )
        self._new_proj_ok.pack(side="left", padx=(0, 2))
        self._new_proj_cancel = ctk.CTkButton(
            self._new_proj_frame, text="\u2717", width=22, height=22,
            font=ctk.CTkFont(family="Consolas", size=10, weight="bold"),
            fg_color=MUTED, hover_color=BORDER, text_color="#ff4444",
            corner_radius=4, command=self._cancel_new_project,
        )
        self._new_proj_cancel.pack(side="left")
        self._new_proj_entry.bind("<Return>", lambda e: self._create_new_project())
        self._new_proj_entry.bind("<Escape>", lambda e: self._cancel_new_project())

        self._new_proj_mode = False
        self._filter_win = c.create_window(4, _init_top + 30, anchor="nw", window=self._filter_frame, width=252, tags="ui_left_w")
        self._new_proj_win = c.create_window(4, _init_top + 30, anchor="nw", window=self._new_proj_frame, width=252, tags="ui_left_w")
        c.itemconfigure(self._new_proj_win, state="hidden")

        # Scrollable project list — tk.Canvas embedded on main canvas
        self._proj_canvas = tk.Canvas(c, bg=self._panel_blend, highlightthickness=0, width=240)
        self._proj_canvas_win = c.create_window(
            0, _init_top + 58, anchor="nw", window=self._proj_canvas,
            width=258, height=680 - (_init_top + 58) - 4, tags="ui_left_w",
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

        # Canvas text items
        # Project status from .claw/status.md
        self._txt_status_hdr = c.create_text(
            0, 0, text="", anchor="nw",
            font=("Consolas", 10, "bold"), fill=DIM, tags="ui",
        )
        self._txt_status = c.create_text(
            0, 0, text="", anchor="nw", width=400,
            font=("Consolas", 9), fill=TEXT, tags="ui",
        )
        self._txt_model_lbl = c.create_text(
            0, 0, text="MODEL / EFFORT", anchor="nw",
            font=("Consolas", 9, "bold"), fill=DIM, tags="ui",
        )
        self._txt_flags_lbl = c.create_text(
            0, 0, text="SESSION FLAGS", anchor="nw",
            font=("Consolas", 9, "bold"), fill=DIM, tags="ui",
        )
        self._txt_options_lbl = c.create_text(
            0, 0, text="OPTIONS", anchor="nw",
            font=("Consolas", 9, "bold"), fill=DIM, tags="ui",
        )
        self._txt_extra_lbl = c.create_text(
            0, 0, text="EXTRA / ADD-DIR", anchor="nw",
            font=("Consolas", 9, "bold"), fill=DIM, tags="ui",
        )
        self._txt_preview = c.create_text(
            0, 0, text="", anchor="nw", width=500,
            font=("Consolas", 9), fill=DIM, tags="ui",
        )

        # Text layout — (y_frac of right panel area, text_id)
        self._text_layout = [
            (0.01,  self._txt_status_hdr),
            (0.05,  self._txt_status),
            (0.36,  self._txt_model_lbl),
            (0.45,  self._txt_flags_lbl),
            (0.54,  self._txt_options_lbl),
            (0.63,  self._txt_extra_lbl),
            (0.78,  self._txt_preview),
        ]

        # ── Row 1: Model + Effort dropdowns ─────────────────────────────────
        model_effort_container = tk.Frame(c, bg=self._panel_blend)

        model_labels = [m[0] for m in MODELS]
        last_model_label = next(
            (m[0] for m in MODELS if m[1] == self.cfg.get("last_model", "claude-sonnet-4-6")),
            model_labels[0]
        )
        self.model_var = ctk.StringVar(value=last_model_label)
        model_menu = ctk.CTkOptionMenu(
            model_effort_container, variable=self.model_var, values=model_labels,
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color=PANEL, button_color=MUTED, button_hover_color=CYAN,
            text_color=TEXT, dropdown_fg_color=PANEL,
            dropdown_text_color=TEXT, dropdown_hover_color=ACTIVE,
            height=28, width=260,
        )
        model_menu.pack(side="left", padx=(0, 8))
        Tooltip(model_menu, "Claude model to use for this session")

        effort_values = ["default", "low", "medium", "high", "max"]
        self.effort_var = ctk.StringVar(value="default")
        effort_menu = ctk.CTkOptionMenu(
            model_effort_container, variable=self.effort_var, values=effort_values,
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color=PANEL, button_color=MUTED, button_hover_color=CYAN,
            text_color=TEXT, dropdown_fg_color=PANEL,
            dropdown_text_color=TEXT, dropdown_hover_color=ACTIVE,
            height=28, width=120,
        )
        effort_menu.pack(side="left")
        Tooltip(effort_menu, "Reasoning effort level:\nlow = fast, shallow\nmedium = balanced\nhigh = thorough\nmax = maximum depth")

        # ── Row 2: Session flags (checkboxes) ───────────────────────────────
        flags_container = tk.Frame(c, bg=self._panel_blend)
        CB_FONT = ctk.CTkFont(family="Consolas", size=10)
        CB_OPTS = dict(font=CB_FONT, text_color=TEXT, fg_color=CYAN,
                       hover_color=MUTED, checkmark_color=BG, height=20, width=20)

        self.continue_var = ctk.BooleanVar(value=False)
        cb_cont = ctk.CTkCheckBox(flags_container, text="--continue", variable=self.continue_var, **CB_OPTS)
        cb_cont.pack(side="left", padx=(0, 12))
        Tooltip(cb_cont, "Resume the most recent conversation\nin this project directory")

        self.resume_var = ctk.BooleanVar(value=False)
        cb_resume = ctk.CTkCheckBox(flags_container, text="--resume", variable=self.resume_var, **CB_OPTS)
        cb_resume.pack(side="left", padx=(0, 12))
        Tooltip(cb_resume, "Pick a specific past session to resume\n(interactive session picker)")

        self.verbose_var = ctk.BooleanVar(value=False)
        cb_verb = ctk.CTkCheckBox(flags_container, text="--verbose", variable=self.verbose_var, **CB_OPTS)
        cb_verb.pack(side="left", padx=(0, 12))
        Tooltip(cb_verb, "Show extra debug output from Claude")


        # ── Row 3: Options (worktree, fork, permission mode, session name) ──
        options_container = tk.Frame(c, bg=self._panel_blend)

        self.worktree_var = ctk.BooleanVar(value=False)
        cb_wt = ctk.CTkCheckBox(options_container, text="worktree", variable=self.worktree_var, **CB_OPTS)
        cb_wt.pack(side="left", padx=(0, 12))
        Tooltip(cb_wt, "Create a new git worktree for this session.\nIsolates changes from your main branch.")

        self.fork_var = ctk.BooleanVar(value=False)
        cb_fork = ctk.CTkCheckBox(options_container, text="fork", variable=self.fork_var, **CB_OPTS)
        cb_fork.pack(side="left", padx=(0, 12))
        Tooltip(cb_fork, "When resuming, create a new session ID\ninstead of reusing the original.\nUse with --continue or --resume.")

        perm_values = ["default", "acceptEdits", "plan", "auto", "dontAsk", "bypassPermissions"]
        self.perm_var = ctk.StringVar(value="default")
        perm_menu = ctk.CTkOptionMenu(
            options_container, variable=self.perm_var, values=perm_values,
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color=PANEL, button_color=MUTED, button_hover_color=CYAN,
            text_color=TEXT, dropdown_fg_color=PANEL,
            dropdown_text_color=TEXT, dropdown_hover_color=ACTIVE,
            height=24, width=140,
        )
        perm_menu.pack(side="left", padx=(0, 8))
        Tooltip(perm_menu, "Permission mode:\ndefault = normal prompts\nacceptEdits = auto-accept file edits\nplan = plan mode only\nauto = auto-accept most actions\ndontAsk = accept everything\nbypassPermissions = skip all checks")

        self.name_entry = ctk.CTkEntry(
            options_container, placeholder_text="session name",
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color=PANEL, border_color=MUTED, text_color=TEXT,
            placeholder_text_color=DIM, height=24, width=120,
        )
        self.name_entry.pack(side="left")
        Tooltip(self.name_entry, "Label this session with a name.\nShown in /resume and terminal title.")

        # ── Row 4: Extra flags + add-dir ────────────────────────────────────
        extra_container = tk.Frame(c, bg=self._panel_blend)

        self.extra_entry = ctk.CTkEntry(
            extra_container, placeholder_text="extra flags...",
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color=PANEL, border_color=MUTED, text_color=TEXT,
            placeholder_text_color=DIM, height=24,
        )
        self.extra_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        Tooltip(self.extra_entry, "Any additional CLI flags.\ne.g. --debug, --bare, --print")

        self.adddir_entry = ctk.CTkEntry(
            extra_container, placeholder_text="add dirs (comma sep)...",
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color=PANEL, border_color=MUTED, text_color=TEXT,
            placeholder_text_color=DIM, height=24,
        )
        self.adddir_entry.pack(side="left", fill="x", expand=True)
        Tooltip(self.adddir_entry, "Additional directories to allow\ntool access to (comma-separated).\ne.g. D:/shared, D:/data")

        # ── Row 5: Launch buttons ───────────────────────────────────────────
        btn_container = tk.Frame(c, bg=self._panel_blend)
        self.launch_btn = ctk.CTkButton(
            btn_container, text="TERMINAL  [Enter]",
            font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
            fg_color=CYAN, hover_color="#00ccdd", text_color=BG,
            height=42, corner_radius=6,
            command=lambda: self._launch("terminal"),
        )
        self.launch_btn.pack(side="left", fill="x", expand=True, padx=(0, 6))
        Tooltip(self.launch_btn, "Launch in Windows Terminal (cmd)\nShortcut: Enter")
        self.launch_ps_btn = ctk.CTkButton(
            btn_container, text="POWERSHELL  [Shift+Enter]",
            font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
            fg_color=MUTED, hover_color="#4a5070", text_color=TEXT,
            height=42, corner_radius=6,
            command=lambda: self._launch("powershell"),
        )
        self.launch_ps_btn.pack(side="left", fill="x", expand=True, padx=(6, 0))
        Tooltip(self.launch_ps_btn, "Launch in PowerShell 7\nShortcut: Shift+Enter")

        # Widget layout — (y_frac of right panel area, widget, stretch)
        self._canvas_widgets = [
            (0.39,  model_effort_container,  True),
            (0.48,  flags_container,         False),
            (0.57,  options_container,        True),
            (0.67,  extra_container,          True),
            (0.87,  btn_container,            True),
        ]
        self._widget_win_ids = []
        for _, widget, _ in self._canvas_widgets:
            wid = c.create_window(0, 0, anchor="nw", window=widget, tags="widget")
            self._widget_win_ids.append(wid)

        # Semi-transparent panel areas (rendered in PIL)
        self._panel_rects = [
            (0.09, 0.25, 0.55),   # status area
            (0.38, 0.08, 0.60),   # model + effort
            (0.47, 0.07, 0.55),   # session flags
            (0.56, 0.08, 0.60),   # options
            (0.66, 0.08, 0.60),   # extra + add-dir
            (0.86, 0.12, 0.55),   # launch buttons
        ]

        # Bindings — all trace to update preview
        for var in [self.model_var, self.effort_var, self.perm_var,
                    self.continue_var, self.resume_var, self.verbose_var,
                    self.worktree_var, self.fork_var]:
            var.trace_add("write", lambda *_: self._update_preview())
        for entry in [self.extra_entry, self.name_entry, self.adddir_entry]:
            entry.bind("<KeyRelease>", lambda *_: self._update_preview())

    # ── Full-window background + CRT scanlines ───────────────────────────────

    def _cover_fit_bg(self, cw, ch, quality=PILImage.NEAREST if PILImage else None):
        """Scale background image to cover window, preserving aspect ratio."""
        iw, ih = self._bg_img_pil.size
        scale = max(cw / iw, ch / ih)
        sw, sh = int(iw * scale), int(ih * scale)
        scaled = self._bg_img_pil.resize((sw, sh), quality)
        left = (sw - cw) // 2
        top = (sh - ch) // 2
        return scaled.crop((left, top, left + cw, top + ch)).convert("RGB")

    def _on_bg_resize(self, event):
        """Resize background image to fill entire window (debounced)."""
        cw, ch = event.width, event.height
        if cw < 10 or ch < 10:
            return
        self._win_w, self._win_h = cw, ch

        # Fast resize with nearest-neighbour during drag
        if self._bg_img_pil:
            self._bg_resized = self._cover_fit_bg(cw, ch, PILImage.NEAREST)
        else:
            self._bg_resized = None

        self._reposition_config_widgets()
        self._render_frame()

        # Debounce: schedule high-quality re-render after resize settles
        if hasattr(self, '_resize_after_id'):
            self.after_cancel(self._resize_after_id)
        self._resize_after_id = self.after(150, self._hq_resize)

    def _hq_resize(self):
        """Re-render background at high quality after resize settles."""
        cw, ch = self._win_w, self._win_h
        if cw < 10 or ch < 10 or not self._bg_img_pil:
            return
        self._bg_resized = self._cover_fit_bg(cw, ch, PILImage.LANCZOS)
        self._render_frame()

    def _reposition_config_widgets(self):
        """Reposition all canvas items on resize."""
        cw, ch = self._win_w, self._win_h
        if cw < 10 or ch < 10:
            return

        # Header text
        self._bg_canvas.coords(self._txt_header_title, 12, 16)
        self._bg_canvas.coords(self._txt_header_ver, cw - 12, 16)

        # Left panel items — position at 20% down the window
        left_top = int(ch * 0.2)
        self._bg_canvas.coords(self._txt_workspace, 10, left_top)
        # Reposition left panel windows relative to left_top
        for wid in self._bg_canvas.find_withtag("ui_left_w"):
            item_type = self._bg_canvas.type(wid)
            if item_type == "window":
                x, y = self._bg_canvas.coords(wid)
                # Identify widgets by their window object
                win = self._bg_canvas.itemcget(wid, "window")
                if win == str(self._browse_btn):
                    self._bg_canvas.coords(wid, 224, left_top - 3)
                elif win == str(self._new_proj_btn):
                    self._bg_canvas.coords(wid, 196, left_top - 3)
                elif win == str(self._filter_frame) or win == str(self._new_proj_frame):
                    self._bg_canvas.coords(wid, 4, left_top + 30)
                else:  # project list canvas
                    proj_y = left_top + 58
                    self._bg_canvas.coords(wid, 0, proj_y)
                    self._bg_canvas.itemconfigure(wid, height=ch - proj_y - 4)

        # Right panel area starts after left panel, below header
        rx = self._left_w + 24
        ry = self._header_h
        rh = ch - ry
        rw = cw - rx - 24

        # Reposition text
        for y_frac, tid in self._text_layout:
            self._bg_canvas.coords(tid, rx, ry + int(rh * y_frac))
        # Update text wrap widths to fit right panel
        self._bg_canvas.itemconfigure(self._txt_status, width=max(100, rw - 10))
        self._bg_canvas.itemconfigure(self._txt_preview, width=max(100, rw - 10))

        # Reposition interactive widgets
        for i, (y_frac, widget, stretch) in enumerate(self._canvas_widgets):
            wid = self._widget_win_ids[i]
            self._bg_canvas.coords(wid, rx, ry + int(rh * y_frac))
            if stretch:
                self._bg_canvas.itemconfigure(wid, width=rw)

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

        # Header bar overlay (full width, top 48px) — 70% opacity
        hh = min(self._header_h, ch)
        if hh > 0:
            frame_arr[0:hh, :] = frame_arr[0:hh, :] * 0.3 + panel_rgb * 0.7

        # Left panel overlay (260px wide, below header) — 70% opacity
        lw = min(self._left_w, cw)
        if lw > 0 and ch > hh:
            frame_arr[hh:ch, 0:lw] = frame_arr[hh:ch, 0:lw] * 0.3 + panel_rgb * 0.7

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

        # Static scanlines: subtle dim on every even row
        frame_arr[::2] *= 0.94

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

    def _toggle_section(self, section_key: str):
        """Toggle collapsed state for a sidebar section."""
        collapsed = self.cfg.get("collapsed_sections", [])
        if section_key in collapsed:
            collapsed.remove(section_key)
        else:
            collapsed.append(section_key)
        self.cfg["collapsed_sections"] = collapsed
        save_config(self.cfg)
        self._populate_project_list(self._filter_text if hasattr(self, '_filter_text') else "")
        if self.selected_project:
            self._highlight_selected(self.selected_project["name"])

    def _populate_project_list(self, filter_text: str = ""):
        pc = self._proj_canvas
        pc.delete("all")
        self._proj_items = []
        self.project_buttons = []
        self._proj_row_order = []  # ordered list of proj dicts for keyboard nav
        ROW_H = 26
        SECTION_H = 28
        y = 0

        starred = set(self.cfg.get("starred", []))
        recent = self.cfg.get("recent", [])
        collapsed = set(self.cfg.get("collapsed_sections", []))
        ft = filter_text.lower().strip()

        # Build filtered project list
        all_projects = self.projects
        if ft:
            all_projects = [p for p in all_projects if ft in p["name"].lower()]

        # Partition into sections
        starred_projs = [p for p in all_projects if p["name"] in starred]
        recent_projs = [p for p in all_projects if p["name"] in recent and p["name"] not in starred]
        # Sort recent by recency order
        recent_projs.sort(key=lambda p: recent.index(p["name"]) if p["name"] in recent else 999)
        other_projs = [p for p in all_projects if p["name"] not in starred and p["name"] not in recent]

        idx = 0
        sections = []
        if starred_projs:
            sections.append(("starred", "\u2605 STARRED", starred_projs))
        if recent_projs:
            sections.append(("recent", "RECENT", recent_projs))
        if other_projs:
            sections.append(("all", "ALL PROJECTS", other_projs))
        # If no sections (all filtered out), just show all
        if not sections and not ft:
            sections = [("all", "ALL PROJECTS", all_projects)]

        # When searching, expand all sections so results are visible
        force_expand = bool(ft)

        first_section = True
        for section_key, section_label, projs in sections:
            is_collapsed = section_key in collapsed and not force_expand
            arrow = "\u25b8" if is_collapsed else "\u25be"
            count = len(projs)

            # Section header
            if len(sections) > 1 or section_key == "starred":
                if not first_section:
                    y += 10  # gap between sections
                htag = f"sec_{section_key}"
                header_color = CYAN if section_key == "starred" else MUTED
                pc.create_text(
                    8, y + 4, text=f"{arrow} {section_label}  ({count})", anchor="nw",
                    font=("Consolas", 9, "bold"), fill=header_color, tags=(htag,),
                )
                pc.tag_bind(htag, "<Button-1>", lambda e, k=section_key: self._toggle_section(k))
                pc.tag_bind(htag, "<Enter>", lambda e, t=htag: pc.itemconfigure(t, fill=TEXT))
                pc.tag_bind(htag, "<Leave>", lambda e, t=htag, c=header_color: pc.itemconfigure(t, fill=c))
                y += SECTION_H
            else:
                is_collapsed = False  # single section is never collapsed
            first_section = False

            if is_collapsed:
                continue

            for proj in projs:
                tag = f"p{idx}"
                is_starred = proj["name"] in starred
                name = proj["name"]
                if len(name) > 18:
                    name = name[:17] + ".."
                prefix = "\u2605 " if is_starred else "  "
                # Project name
                tid = pc.create_text(
                    10, y + 4, text=f"{prefix}{name}", anchor="nw",
                    font=("Consolas", 11), fill=AMBER if is_starred else TEXT,
                    tags=("proj", tag),
                )
                # Stack badge
                pc.create_text(
                    245, y + 6, text=proj["stack"], anchor="ne",
                    font=("Consolas", 8), fill=proj["colour"], tags=("proj", tag),
                )
                # Left click = select, right click = toggle star
                pc.tag_bind(tag, "<Enter>", lambda e, t=tag: pc.itemconfigure(t, fill=CYAN))
                pc.tag_bind(tag, "<Leave>", lambda e, t=tag, p=proj: self._proj_reset_color(t, p))
                pc.tag_bind(tag, "<Button-1>", lambda e, p=proj: self._select_project(p))
                pc.tag_bind(tag, "<Button-3>", lambda e, p=proj: self._toggle_star(p["name"]))
                self._proj_items.append((tid, proj))
                self.project_buttons.append((tid, proj))
                self._proj_row_order.append(proj)
                y += ROW_H
                idx += 1

        pc.configure(scrollregion=(0, 0, 258, y))

    def _toggle_star(self, name: str):
        """Toggle starred status for a project (right-click)."""
        starred = self.cfg.get("starred", [])
        if name in starred:
            starred.remove(name)
        else:
            starred.append(name)
        self.cfg["starred"] = starred
        save_config(self.cfg)
        self._populate_project_list(self._filter_text if hasattr(self, '_filter_text') else "")
        # Re-highlight selection if any
        if self.selected_project:
            self._highlight_selected(self.selected_project["name"])

    def _proj_reset_color(self, tag, proj):
        """Reset project item colors after hover."""
        pc = self._proj_canvas
        starred = set(self.cfg.get("starred", []))
        items = pc.find_withtag(tag)
        for item in items:
            if self.selected_project and proj["name"] == self.selected_project["name"]:
                pc.itemconfigure(item, fill=CYAN)
            else:
                if pc.type(item) == "text":
                    text = pc.itemcget(item, "text")
                    if text == proj["stack"]:
                        pc.itemconfigure(item, fill=proj["colour"])
                    elif proj["name"] in starred:
                        pc.itemconfigure(item, fill=AMBER)
                    else:
                        pc.itemconfigure(item, fill=TEXT)

    def _on_filter_change(self, event=None):
        """Re-filter project list as user types."""
        self._filter_text = self._filter_entry.get()
        self._populate_project_list(self._filter_text)
        if self.selected_project:
            self._highlight_selected(self.selected_project["name"])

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
        self._populate_project_list()

    def _select_project(self, proj: dict):
        self.selected_project = proj
        self._load_project_status(proj["path"])
        self.launch_btn.configure(state="normal")
        self.launch_ps_btn.configure(state="normal")
        self._update_preview()
        self._highlight_selected(proj["name"])

    def _load_project_status(self, project_path: str):
        """Read CLAUDE.md from project root and display in status area."""
        claude_file = Path(project_path) / "CLAUDE.md"
        if claude_file.exists():
            try:
                raw = claude_file.read_text(encoding="utf-8")
                lines = raw.strip().splitlines()
                # Strip leading heading (# Project Name)
                while lines and (not lines[0].strip() or lines[0].strip().startswith("#")):
                    lines.pop(0)
                # Show up to 8 lines
                display = "\n".join(lines[:8]).strip()
                if len(lines) > 8:
                    display += "\n..."
                self._bg_canvas.itemconfigure(self._txt_status_hdr, text="CLAUDE.md")
                self._bg_canvas.itemconfigure(self._txt_status, text=display)
            except Exception:
                self._bg_canvas.itemconfigure(self._txt_status_hdr, text="")
                self._bg_canvas.itemconfigure(self._txt_status, text="")
        else:
            self._bg_canvas.itemconfigure(self._txt_status_hdr, text="CLAUDE.md")
            self._bg_canvas.itemconfigure(self._txt_status, text="No CLAUDE.md found")

    def _select_by_name(self, name: str):
        for proj in self.projects:
            if proj["name"] == name:
                self._select_project(proj)
                return

    def _highlight_selected(self, name: str):
        pc = self._proj_canvas
        starred = set(self.cfg.get("starred", []))
        for tid, proj in self.project_buttons:
            if proj["name"] == name:
                pc.itemconfigure(tid, fill=CYAN)
            elif proj["name"] in starred:
                pc.itemconfigure(tid, fill=AMBER)
            else:
                pc.itemconfigure(tid, fill=TEXT)

    def _get_model_id(self) -> str:
        label = self.model_var.get()
        return next((m[1] for m in MODELS if m[0] == label), "claude-sonnet-4-6")

    def _get_cmd_kwargs(self) -> dict:
        return dict(
            model=self._get_model_id(),
            continue_=self.continue_var.get(),
            verbose=self.verbose_var.get(),
            effort=self.effort_var.get(),
            session_name=self.name_entry.get(),
            permission_mode=self.perm_var.get(),
            worktree=self.worktree_var.get(),
            fork_session=self.fork_var.get(),
            add_dirs=self.adddir_entry.get(),
            resume=self.resume_var.get(),
            extra=self.extra_entry.get(),
        )

    def _update_preview(self):
        cmd = build_claude_cmd(**self._get_cmd_kwargs())
        self._bg_canvas.itemconfigure(self._txt_preview, text=f"> {cmd}")

    def _launch(self, mode: str = "terminal"):
        launch_path = self.selected_project["path"] if self.selected_project else str(self.workspace)

        cmd = build_claude_cmd(**self._get_cmd_kwargs())

        if mode == "powershell":
            launch_powershell(launch_path, cmd)
            btn = self.launch_ps_btn
            reset = lambda: btn.configure(text="POWERSHELL  [Shift+Enter]", fg_color=MUTED, text_color=TEXT)
        else:
            launch_terminal(launch_path, cmd)
            btn = self.launch_btn
            reset = lambda: btn.configure(text="TERMINAL  [Enter]", fg_color=CYAN, text_color=BG)

        # Persist all settings
        self.cfg["last_model"] = self._get_model_id()
        self.cfg["last_continue"] = self.continue_var.get()
        self.cfg["last_verbose"] = self.verbose_var.get()
        self.cfg["last_effort"] = self.effort_var.get()
        self.cfg["last_perm_mode"] = self.perm_var.get()
        self.cfg["last_extra"] = self.extra_entry.get().strip()
        if self.selected_project:
            push_recent(self.cfg, self.selected_project["name"])
            self.cfg["last_project"] = self.selected_project["name"]
        save_config(self.cfg)

        btn.configure(text="LAUNCHED", fg_color=GREEN, text_color=BG)
        self.after(1800, reset)

    # ── New Project Creator ────────────────────────────────────────────────

    GITIGNORE_TEMPLATES = {
        "Python": "__pycache__/\n*.pyc\n.venv/\nvenv/\n*.egg-info/\ndist/\nbuild/\n.env\n",
        "Next.js": "node_modules/\n.next/\nbuild/\ndist/\n.env\n.env.local\n",
        "Rust": "target/\nCargo.lock\n",
        "C#": "bin/\nobj/\n*.user\n*.suo\n.vs/\n",
        "Go": "vendor/\n*.exe\n",
        "Arduino": "build/\n*.hex\n",
        "Dir": "__pycache__/\n.env\nnode_modules/\nbuild/\ndist/\n",
    }

    def _new_project_dialog(self):
        """Toggle inline new project entry in the sidebar."""
        if self._new_proj_mode:
            self._cancel_new_project()
            return
        self._new_proj_mode = True
        self._bg_canvas.itemconfigure(self._filter_win, state="hidden")
        self._bg_canvas.itemconfigure(self._new_proj_win, state="normal")
        self._new_proj_entry.delete(0, "end")
        self._new_proj_entry.configure(border_color=GREEN)
        self._new_proj_entry.focus_set()

    def _cancel_new_project(self):
        """Cancel inline new project entry."""
        self._new_proj_mode = False
        self._bg_canvas.itemconfigure(self._new_proj_win, state="hidden")
        self._bg_canvas.itemconfigure(self._filter_win, state="normal")

    def _create_new_project(self):
        """Create the new project from inline entry."""
        name = self._new_proj_entry.get().strip()
        if not name:
            return
        proj_dir = self.workspace / name
        if proj_dir.exists():
            self._new_proj_entry.configure(border_color="#ff4444")
            return
        self._scaffold_project(proj_dir, name, "Dir")
        self._cancel_new_project()
        # Refresh and select
        self.projects = get_projects(self.workspace)
        self._populate_project_list()
        for proj in self.projects:
            if proj["name"] == name:
                self._select_project(proj)
                self._highlight_selected(name)
                break

    def _scaffold_project(self, proj_dir: Path, name: str, stack: str):
        """Create project directory with scaffolded files."""
        proj_dir.mkdir(parents=True)
        today = datetime.now().strftime("%Y-%m-%d")

        # CLAUDE.md
        (proj_dir / "CLAUDE.md").write_text(
            f"# {name}\n\n"
            f"## Overview\n\n"
            f"<!-- Brief description of what this project does -->\n\n"
            f"## Stack\n\n{stack}\n\n"
            f"## Status\n\nProject created {today}. Work not yet started.\n\n"
            f"## Conventions\n\n"
            f"<!-- Add coding conventions, patterns, and instructions for Claude here -->\n",
            encoding="utf-8",
        )

        # ProjectLog.md
        (proj_dir / "ProjectLog.md").write_text(
            f"# {name} — Project Log\n\n"
            f"## {today}\n\n- Project created with {stack} stack\n",
            encoding="utf-8",
        )

        # TODO.md
        (proj_dir / "TODO.md").write_text(
            f"# {name} — TODO\n\n"
            f"## Priority\n\n- [ ] Define project scope\n- [ ] Initial implementation\n\n"
            f"## Backlog\n\n",
            encoding="utf-8",
        )

        # README.md
        (proj_dir / "README.md").write_text(
            f"# {name}\n\n"
            f"## Setup\n\n"
            f"<!-- How to install and run this project -->\n\n"
            f"## Usage\n\n"
            f"<!-- How to use this project -->\n",
            encoding="utf-8",
        )

        # .gitignore
        gitignore = self.GITIGNORE_TEMPLATES.get(stack, self.GITIGNORE_TEMPLATES["Dir"])
        (proj_dir / ".gitignore").write_text(gitignore, encoding="utf-8")

        # git init
        try:
            subprocess.run(["git", "init"], cwd=str(proj_dir),
                           capture_output=True, creationflags=0x08000000)
        except Exception:
            pass

    def _restore_selection(self):
        """Restore last project, model, and flags from config."""
        # Restore last project
        last = self.cfg.get("last_project", "")
        if last:
            for proj in self.projects:
                if proj["name"] == last:
                    self._select_project(proj)
                    # Scroll project list to show selected
                    idx = self.projects.index(proj)
                    self._proj_canvas.yview_moveto(max(0, (idx * 22 - 44)) / max(1, len(self.projects) * 22))
                    break

        # Restore flags
        self.continue_var.set(self.cfg.get("last_continue", False))
        self.verbose_var.set(self.cfg.get("last_verbose", False))
        self.effort_var.set(self.cfg.get("last_effort", "default"))
        self.perm_var.set(self.cfg.get("last_perm_mode", "default"))
        extra = self.cfg.get("last_extra", "")
        if extra:
            self.extra_entry.insert(0, extra)

        self._update_preview()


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
