# CLAW — Claude Code Launcher

A cyberpunk-themed GUI launcher for Claude Code CLI sessions.

## Setup

```bash
pip install -r requirements.txt
python launcher.py
```

## Build

```bash
pyinstaller launcher.spec
```

Produces `Claw.exe` in `dist/`.

## Usage

1. Set your workspace directory (top-left `...` button)
2. Select a project from the sidebar
3. Configure model, effort, flags, and permissions
4. Press **Enter** for Terminal or **Shift+Enter** for PowerShell

### Sidebar

- **Right-click** a project to star/unstar it
- **Click section headers** to collapse/expand (starred, recent, all)
- **`+` button** to create a new project with scaffolded files
- **`/` or Ctrl+F** to search/filter projects

### New Project Scaffolding

Creates: CLAUDE.md, ProjectLog.md, TODO.md, README.md, .gitignore, and runs `git init`.
