# macfm

A lightweight, keyboard-friendly file manager for macOS — inspired by Linux file managers like Thunar and PCManFM.

Built with Python + PyQt6.

![macfm screenshot](docs/screenshot.png)

---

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

### File Operations
| Action | Shortcut |
|---|---|
| Copy | `Ctrl+C` |
| Cut | `Ctrl+X` |
| Paste | `Ctrl+V` |
| Rename | `F2` |
| Move to Trash | `Delete` |
| New Folder | `Ctrl+Shift+N` |
| New File | `Ctrl+N` |
| Open in Terminal | `Ctrl+T` |
| Get Info | `Ctrl+I` |

### Right-click Context Menu
**On a file or folder:**
- Open / Open With (auto-detected apps by extension + "Other…" picker)
- Copy, Cut, Paste
- Rename, Move to Trash
- Compress → creates `.zip` archive
- Extract Here (for `.zip` files)
- Reveal in Finder
- Get Info (size, permissions, modified date)

**On empty space:**
- New Folder, New File
- Paste
- Open in Terminal
- Sort By (Name, Size, Type, Date Modified)

### Themes
Switch via **View > Theme**:
- **Dark** — default dark theme
- **Dracula** — purple accents on dark background
- **Nord** — cool blue arctic palette
- **Gruvbox** — warm retro brown/yellow
- **Light** — clean light theme

---

## Install & Run

```bash
git clone <repo>
cd macfm

# Create virtualenv and install dependencies
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Run
.venv/bin/python3 main.py
```

**Requirements:** Python 3.10+ · PyQt6 ≥ 6.4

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
    ├── sidebar.py        # Left sidebar (places + volumes)
    ├── toolbar.py        # Top toolbar (nav buttons, address bar, view toggles)
    ├── statusbar.py      # Bottom status bar (item count, messages)
    └── themes.py         # Theme definitions + QSS stylesheet generator
```

### Architecture

```
main.py
  └── MainWindow
        ├── QToolBar  →  Toolbar        (navigation, address bar)
        ├── QSplitter
        │     ├── Sidebar               (places, volumes)
        │     └── FileBrowser           (icon/detail view + context menu)
        │           └── QFileSystemModel  (Qt built-in, handles icons/sorting)
        └── StatusBar
```

**IPC between widgets:** PyQt6 signals/slots. `FileBrowser` emits signals (`request_copy`, `request_delete`, etc.) that `MainWindow` connects to the actual operations in `core/fs.py`. This keeps UI and business logic decoupled.

---

## Roadmap

- [ ] Dual-pane mode (split view like Krusader/MC)
- [ ] Tabs
- [ ] Quick Look preview (Space bar)
- [ ] Search (Ctrl+F)
- [ ] Bookmarks management (drag to sidebar)
- [ ] Network mounts (SMB/FTP/SFTP)
- [ ] Persist theme preference to disk
- [ ] Batch rename
