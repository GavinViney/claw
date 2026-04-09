# CLAW — Claude Code Launcher

## Overview

A custom GUI launcher for Claude Code CLI sessions. Built with CustomTkinter, featuring a cyberpunk-themed UI with CRT scanline effects, project management sidebar, and configurable session options.

## Stack

Python (CustomTkinter, Pillow, NumPy)

## Status

v0.2 — Active development. Recent changes:
- Collapsible sidebar sections (starred, recent, all projects)
- Inline new project creator with scaffolded files (CLAUDE.md, ProjectLog.md, TODO.md, README.md, .gitignore)
- Background image cover-fit (no skewing on resize) with debounced LANCZOS/NEAREST optimisation
- Status reader switched from .claw/status.md to CLAUDE.md
- Removed AUTO checkbox (replaced by permission mode dropdown)
- Dynamic sidebar positioning at 20% window height

## Conventions

- All UI uses Consolas font, cyberpunk colour palette (CYAN, AMBER, MUTED, etc.)
- Colours defined as module-level constants (BG, PANEL, BORDER, CYAN, etc.)
- Config persisted to ~/.claude-term/launcher.json
- Canvas-based layout with manual positioning (not pack/grid) for the main window
- Right panel widgets positioned by y_frac (fraction of panel height)
- Left panel (sidebar) positioned relative to `left_top = int(ch * 0.2)`

## Key Files

- `launcher.py` — Main application (~1250 lines)
- `warning_screen.py` — Branded warning/disclaimer screen shown on first launch
- `gen_background.py` — Procedural background image generator (chrome claw artwork)
- `launcher_bg.png` — Generated background image
- `launcher.spec` — PyInstaller spec for building Claw.exe
