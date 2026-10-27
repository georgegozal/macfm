# macfm

[![Stars](https://img.shields.io/github/stars/georgegozal/macfm?style=flat-square)](https://github.com/georgegozal/macfm/stargazers)
[![Forks](https://img.shields.io/github/forks/georgegozal/macfm?style=flat-square)](https://github.com/georgegozal/macfm/network/members)
[![License: AGPL-3.0](https://img.shields.io/github/license/georgegozal/macfm?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Platforms](https://img.shields.io/badge/platforms-macOS%20%7C%20Linux-lightgrey?style=flat-square)](https://github.com/georgegozal/macfm)
[![Contributing](https://img.shields.io/badge/contributing-guide-7c3aed?style=flat-square)](CONTRIBUTING.md)

A lightweight, keyboard-friendly file manager for macOS and Linux — inspired by Linux file managers like Thunar and PCManFM.

Built with Python + PyQt6.

**Contents:** [Features](#features) · [Install](#install) · [Structure](#project-structure) · [Roadmap](#roadmap) · [Contributing](#contributing) · [Support](#support) · [License](#license)

![macfm screenshot](assets/screenshot.png)

## Features

### Navigation
- Sidebar with **Places** (Home, Desktop, Downloads, Documents, Music, Pictures, Movies) and **Devices** (mounted volumes)
- Back / Forward / Up buttons with full history
- Address bar — type any path and press Enter
- Keyboard shortcuts: `Alt+←` back, `Alt+→` forward, `Alt+↑` up

### File Views
- **Icon view** — large icons in a grid
- **Detail view** — table with name, size, type, date modified
- Toggle between views with `Ctrl+1` / `Ctrl+2` or the toolbar buttons
- Toggle hidden files with `Ctrl+H`
- Refresh with `F5`
- Filter files inline with `Ctrl+F`

### Tabs & Dual Pane
- Full tab support — open folders in new tabs, drag to reorder
- Dual-pane mode (split view) — toggle with `F3`

| Action | Shortcut |
|---|---|
| New Tab | `Ctrl+T` |
| Close Tab | `Ctrl+W` |
| Next Tab | `Ctrl+Tab` |
| Previous Tab | `Ctrl+Shift+Tab` |
| Toggle Dual Pane | `F3` |

### Embedded Terminal
- Integrated PTY terminal pane — toggle with `F4`
- Full VT100 color rendering via pyte
- OSC 7 sync — navigating in the terminal (via `cd`) automatically updates the file browser

### File Operations
| Action | Shortcut |
|---|---|
| Copy | `Ctrl+C` |
| Cut | `Ctrl+X` |
| Paste | `Ctrl+V` |
| Rename | `F2` |
| Bulk Rename | Edit menu |
| Move to Trash | `Delete` |
| New Folder | `Ctrl+Shift+N` |
| New File | `Ctrl+N` |
| Open in Terminal | context menu |
| Get Info | `Ctrl+I` |

### Right-click Context Menu
**On a file or folder:**
- Open / Open With (auto-detected apps by extension + "Other…" picker)
- Copy, Cut, Paste
- Rename, Bulk Rename, Move to Trash
- Compress → creates `.zip` archive
- Extract Here (for `.zip` files)
- Reveal in Finder
- Get Info (size, permissions, modified date)
- Open in Terminal

**On empty space:**
- New Folder, New File
- Paste
- Open in Terminal
- Sort By (Name, Size, Type, Date Modified)

### File Conflict Resolution
When copying or moving files over existing ones, a dialog lets you choose to overwrite, skip, or keep both — with "apply to all" for bulk operations.

### Network Shares
Connect to SMB network shares via **Go > Connect to Server…**

### Themes
Switch via **View > Theme**:
- **Dark** — default dark theme
- **Dracula** — purple accents on dark background
- **Nord** — cool blue arctic palette
- **Gruvbox** — warm retro brown/yellow
- **Light** — clean light theme

---

## Install

### One-line install (macOS & Linux)

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/georgegozal/macfm/main/install.sh)
```

Or from a cloned repo:

```bash
git clone https://github.com/georgegozal/macfm.git
cd macfm
bash install.sh
```

The installer:
- Installs to `~/.local/share/macfm` with its own virtualenv
- Creates a `macfm` launcher at `~/.local/bin/macfm`
- **macOS:** creates `/Applications/macfm.app` (launchable from Finder/Spotlight/Dock)
- **Linux:** creates a `.desktop` entry for your application launcher

**Requirements:** Python 3.10+ · PyQt6 ≥ 6.4 · pyte ≥ 0.8

### Run without installing

```bash
git clone https://github.com/georgegozal/macfm.git
cd macfm
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python3 main.py
```

### Build macOS app (like LinBar)

From the repo root:

```bash
cd macfm
npm run dist:dir          # → dist/mac/macfm.app
cp -R dist/mac/macfm.app /Applications/
```

Or build a `.dmg` installer:

```bash
npm run dist              # → dist/macfm-1.0.0.dmg + dist/mac/macfm.app
```

For local dev without packaging:

```bash
bash create_app.sh        # → macfm.app in repo root (uses local .venv)
```

Icon: `build/icon.png` → `npm run build:icon` → `build/icon.icns`

---

## Project Structure

```
macfm/
├── main.py               # Entry point — creates QApplication, applies theme
├── requirements.txt
│
├── core/
│   └── fs.py             # Filesystem operations (copy, move, trash, zip, open…)
│
└── ui/
    ├── main_window.py    # Main window — wires all widgets, menus, shortcuts
    ├── browser.py        # File browser pane (icon + detail views, context menu)
    ├── tab_manager.py    # Tab container — wraps QTabWidget, proxies FileBrowser API
    ├── sidebar.py        # Left sidebar (places + volumes)
    ├── toolbar.py        # Top toolbar (nav buttons, address bar, view toggles)
    ├── statusbar.py      # Bottom status bar (item count, messages)
    ├── terminal_pane.py  # Embedded PTY terminal (pyte VT100, OSC 7 sync)
    ├── conflict_dialog.py # Overwrite / skip / keep-both conflict resolution
    ├── rename_dialog.py  # Bulk rename with regex find/replace
    ├── network_dialog.py # SMB network share connection dialog
    ├── themes.py         # Theme definitions + QSS stylesheet generator
    └── theme.py          # Base macOS system stylesheet
```

### Architecture

```
main.py
  └── MainWindow
        ├── QToolBar  →  Toolbar        (navigation, address bar)
        ├── QSplitter
        │     ├── Sidebar               (places, volumes)
        │     └── QSplitter             (dual-pane, optional)
        │           ├── TabManager      (left pane — tabs of FileBrowser)
        │           └── TabManager      (right pane — F3 to show/hide)
        │                 └── FileBrowser → QFileSystemModel
        ├── TerminalPane                (F4 to show/hide, PTY + pyte)
        └── StatusBar
```

**IPC between widgets:** PyQt6 signals/slots. `FileBrowser` emits signals (`request_copy`, `request_delete`, etc.) that `MainWindow` connects to the actual operations in `core/fs.py`. `TabManager` proxies these signals so `MainWindow` always receives events from the active tab without knowing about tab internals.

## Contributing

Fork the repo, work on a branch, and open a pull request against [georgegozal/macfm](https://github.com/georgegozal/macfm). See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and commit conventions.

## Support

macfm is **free software** ([AGPL-3.0](LICENSE)). You can use, study, modify, and share it under that license — no payment required.

If the app saves you time, optional tips help fund maintenance and new features. Tips do not unlock extra features or a “pro” edition.

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-support-FFDD00?style=flat-square&logo=buy-me-a-coffee&logoColor=black)](https://buymeacoffee.com/georgegozal)

## Roadmap

- [x] Dual-pane mode (split view)
- [x] Tabs
- [x] Embedded terminal (F4)
- [x] Filter (Ctrl+F)
- [x] Network mounts (SMB)
- [x] Batch rename
- [ ] Quick Look preview (Space bar)
- [ ] Bookmarks management (drag to sidebar)
- [ ] Persist theme preference to disk

## License

macfm is free software released under the **GNU Affero General Public License v3.0 (AGPL-3.0)**. See [LICENSE](LICENSE) for the full text.
