"""Embedded local terminal pane — PTY + pyte VT100, color rendering."""
import fcntl
import os
import pty
import re
import shlex
import signal
import struct
import tempfile
import termios
import urllib.parse
from pathlib import Path

# OSC 7: shell emits this on every cd → we use it to sync the file browser
_OSC7_RE = re.compile(rb"\x1b\]7;file://[^/\x07]*(/[^\x07]*)\x07")

try:
    import pyte
    _PYTE = True
except ImportError:
    _PYTE = False

from PyQt6.QtCore import Qt, QSocketNotifier, QTimer, pyqtSignal, QEvent
from PyQt6.QtGui import (
    QColor, QFont, QKeyEvent, QTextCharFormat, QTextCursor, QTextOption,
)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPlainTextEdit,
    QLabel, QPushButton, QSizePolicy,
)


# ── colour tables ─────────────────────────────────────────────────────────────

_DEFAULT_FG = "#dddddd"
_DEFAULT_BG = "#111111"
_CURSOR_BG  = "#dddddd"

_NAMED: dict[str, str] = {
    "black":         "#1e1e1e",
    "red":           "#e74c3c",
    "green":         "#2ecc71",
    "yellow":        "#f1c40f",
    "blue":          "#3498db",
    "magenta":       "#9b59b6",
    "cyan":          "#1abc9c",
    "white":         "#bdc3c7",
    "brightblack":   "#555555",
    "brightred":     "#ff6b6b",
    "brightgreen":   "#55efc4",
    "brightyellow":  "#fdcb6e",
    "brightblue":    "#74b9ff",
    "brightmagenta": "#a29bfe",
    "brightcyan":    "#81ecec",
    "brightwhite":   "#ffffff",
}


def _xterm256(n: int) -> str:
    if n < 16:
        return list(_NAMED.values())[n]
    if n < 232:
        n -= 16
        b = n % 6; n //= 6
        g = n % 6; r = n // 6
        def v(x: int) -> int:
            return 0 if x == 0 else 55 + x * 40
        return f"#{v(r):02x}{v(g):02x}{v(b):02x}"
    grey = 8 + (n - 232) * 10
    return f"#{grey:02x}{grey:02x}{grey:02x}"


def _pyte_color(value: object, is_fg: bool) -> str:
    default = _DEFAULT_FG if is_fg else _DEFAULT_BG
    if not value or value == "default":
        return default
    if isinstance(value, int):
        return _xterm256(value)
    if isinstance(value, (tuple, list)) and len(value) == 3:
        return "#{:02x}{:02x}{:02x}".format(int(value[0]), int(value[1]), int(value[2]))
    if isinstance(value, str):
        if len(value) == 6 and all(c in "0123456789abcdefABCDEF" for c in value):
            return f"#{value}"
        return _NAMED.get(value, default)
    return default


# ── terminal view ─────────────────────────────────────────────────────────────

class _TermView(QPlainTextEdit):
    """Read-only view — forwards key events to the PTY, renders with colors."""

    key_input = pyqtSignal(bytes)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)
        self.setWordWrapMode(QTextOption.WrapMode.NoWrap)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        font = QFont("Menlo", 12)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.setFont(font)
        self.setObjectName("termView")

    # Intercept Tab and ShortcutOverride so Qt doesn't steal them
    def event(self, e: QEvent) -> bool:
        if e.type() == QEvent.Type.KeyPress:
            if e.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
                self.keyPressEvent(e)
                return True
        if e.type() == QEvent.Type.ShortcutOverride:
            mods = e.modifiers()
            if mods & Qt.KeyboardModifier.ControlModifier:
                e.accept()
                return True
        return super().event(e)

    def keyPressEvent(self, e: QKeyEvent):
        data = self._encode(e)
        if data:
            self.key_input.emit(data)

    def _encode(self, e: QKeyEvent) -> bytes:
        key  = e.key()
        mods = e.modifiers()
        ctrl  = bool(mods & Qt.KeyboardModifier.ControlModifier)
        shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)

        # Ctrl+Shift+C → copy selection; Ctrl+Shift+V → paste
        if ctrl and shift:
            if key == Qt.Key.Key_C:
                sel = self.textCursor().selectedText()
                if sel:
                    from PyQt6.QtWidgets import QApplication
                    QApplication.clipboard().setText(sel)
                return b""
            if key == Qt.Key.Key_V:
                from PyQt6.QtWidgets import QApplication
                return QApplication.clipboard().text().encode("utf-8")

        if ctrl and not shift:
            ctrl_map = {
                Qt.Key.Key_At: b"\x00",
                Qt.Key.Key_A:  b"\x01", Qt.Key.Key_B: b"\x02",
                Qt.Key.Key_C:  b"\x03", Qt.Key.Key_D: b"\x04",
                Qt.Key.Key_E:  b"\x05", Qt.Key.Key_F: b"\x06",
                Qt.Key.Key_G:  b"\x07", Qt.Key.Key_H: b"\x08",
                Qt.Key.Key_I:  b"\x09", Qt.Key.Key_J: b"\x0a",
                Qt.Key.Key_K:  b"\x0b", Qt.Key.Key_L: b"\x0c",
                Qt.Key.Key_M:  b"\x0d", Qt.Key.Key_N: b"\x0e",
                Qt.Key.Key_O:  b"\x0f", Qt.Key.Key_P: b"\x10",
                Qt.Key.Key_Q:  b"\x11", Qt.Key.Key_R: b"\x12",
                Qt.Key.Key_S:  b"\x13", Qt.Key.Key_T: b"\x14",
                Qt.Key.Key_U:  b"\x15", Qt.Key.Key_V: b"\x16",
                Qt.Key.Key_W:  b"\x17", Qt.Key.Key_X: b"\x18",
                Qt.Key.Key_Y:  b"\x19", Qt.Key.Key_Z: b"\x1a",
                Qt.Key.Key_BracketLeft:  b"\x1b",
                Qt.Key.Key_Backslash:    b"\x1c",
                Qt.Key.Key_BracketRight: b"\x1d",
            }
            if key in ctrl_map:
                return ctrl_map[key]

        special = {
            Qt.Key.Key_Return:    b"\r",
            Qt.Key.Key_Enter:     b"\r",
            Qt.Key.Key_Backspace: b"\x7f",
            Qt.Key.Key_Tab:       b"\x09",
            Qt.Key.Key_Escape:    b"\x1b",
            Qt.Key.Key_Up:        b"\x1b[A",
            Qt.Key.Key_Down:      b"\x1b[B",
            Qt.Key.Key_Right:     b"\x1b[C",
            Qt.Key.Key_Left:      b"\x1b[D",
            Qt.Key.Key_Home:      b"\x1b[H",
            Qt.Key.Key_End:       b"\x1b[F",
            Qt.Key.Key_PageUp:    b"\x1b[5~",
            Qt.Key.Key_PageDown:  b"\x1b[6~",
            Qt.Key.Key_Delete:    b"\x1b[3~",
            Qt.Key.Key_Insert:    b"\x1b[2~",
            Qt.Key.Key_F1:        b"\x1bOP",
            Qt.Key.Key_F2:        b"\x1bOQ",
            Qt.Key.Key_F3:        b"\x1bOR",
            Qt.Key.Key_F5:        b"\x1b[15~",
            Qt.Key.Key_F6:        b"\x1b[17~",
            Qt.Key.Key_F7:        b"\x1b[18~",
            Qt.Key.Key_F8:        b"\x1b[19~",
        }
        if key in special:
            return special[key]

        text = e.text()
        return text.encode("utf-8") if text else b""


# ── terminal pane ─────────────────────────────────────────────────────────────

class TerminalPane(QWidget):
    """Embedded PTY terminal pane with pyte VT100 + color rendering."""

    close_requested = pyqtSignal()
    cwd_changed     = pyqtSignal(str)   # emitted when shell cd's

    _COLS = 200
    _ROWS = 24
    _HISTORY = 500

    def __init__(self, cwd: str = None, parent=None):
        super().__init__(parent)
        self._cwd = cwd or str(Path.home())
        self._master_fd   = None
        self._process     = None
        self._notifier    = None
        self._tmpdir      = None
        self._render_pending = False
        self._rendered_history = 0
        self._screen = None
        self._stream = None

        self._build_ui()
        # Shell starts lazily via open()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        bar = QWidget()
        bar.setObjectName("termBar")
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(6, 2, 6, 2)
        lbl = QLabel("Terminal")
        lbl.setObjectName("termLabel")
        bar_layout.addWidget(lbl)
        bar_layout.addStretch()
        btn_close = QPushButton("✕")
        btn_close.setObjectName("termCloseBtn")
        btn_close.setFixedSize(18, 18)
        btn_close.setFlat(True)
        btn_close.clicked.connect(self.close_requested)
        bar_layout.addWidget(btn_close)
        layout.addWidget(bar)

        self._view = _TermView()
        self._view.key_input.connect(self._write)
        # Dark background to match terminal colors
        self._view.setStyleSheet(
            f"QPlainTextEdit {{ background: {_DEFAULT_BG}; color: {_DEFAULT_FG}; }}"
        )
        layout.addWidget(self._view)

        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    # ── public API ────────────────────────────────────────────────────────────

    def open(self, cwd: str = None):
        """Start (or restart) the shell, optionally in cwd."""
        if self._process and self._process.poll() is None:
            if cwd:
                self.change_dir(cwd)
            return
        self._shutdown()
        if cwd:
            self._cwd = cwd
        if _PYTE:
            self._screen = pyte.HistoryScreen(self._COLS, self._ROWS,
                                              history=self._HISTORY)
            self._stream = pyte.ByteStream(self._screen)
        self._rendered_history = 0
        self._view.clear()
        self._start_shell()

    def change_dir(self, path: str):
        if self._master_fd is not None:
            self._write(f"cd {shlex.quote(path)}\n".encode())

    # ── PTY lifecycle ─────────────────────────────────────────────────────────

    def _make_env(self, shell: str) -> tuple[dict, str | None]:
        """Build env with silent OSC 7 hooks. Returns (env, tmpdir_to_cleanup)."""
        env = os.environ.copy()
        env["TERM"]    = "xterm-256color"
        env["COLUMNS"] = str(self._COLS)
        env["LINES"]   = str(self._ROWS)

        shell_name = Path(shell).name
        tmpdir = None

        if "zsh" in shell_name:
            tmpdir = tempfile.mkdtemp(prefix="macfm_zdotdir_")
            real_zdotdir = os.environ.get("ZDOTDIR", str(Path.home()))

            osc7_fn = (
                'function __macfm_osc7(){\n'
                '  printf "\\033]7;file://${HOST:-$(hostname -s)}$PWD\\007"\n'
                '}\n'
                'autoload -Uz add-zsh-hook\n'
                'add-zsh-hook chpwd __macfm_osc7\n'
                '__macfm_osc7\n'
            )

            # Forward all the usual dot-files so user's config still loads
            for name in (".zshenv", ".zprofile", ".zshrc", ".zlogin"):
                real = Path(real_zdotdir) / name
                wrapper = Path(tmpdir) / name
                lines = []
                if real.exists():
                    lines.append(f'source {shlex.quote(str(real))}')
                if name == ".zshrc":
                    lines.append(osc7_fn)
                if lines:
                    wrapper.write_text("\n".join(lines) + "\n")

            env["ZDOTDIR"] = tmpdir

        elif "fish" in shell_name:
            # fish: inject via XDG_CONFIG_HOME override with a conf.d snippet
            tmpdir = tempfile.mkdtemp(prefix="macfm_fish_")
            confd = Path(tmpdir) / "fish" / "conf.d"
            confd.mkdir(parents=True)
            (confd / "macfm_osc7.fish").write_text(
                'function __macfm_osc7 --on-variable PWD\n'
                '  printf "\\033]7;file://(hostname -s)$PWD\\007"\n'
                'end\n'
                '__macfm_osc7\n'
            )
            # Point fish at our config dir AND the real one via fish_user_paths hack
            # Simpler: just set XDG_CONFIG_HOME so fish picks up conf.d
            real_cfg = os.environ.get(
                "XDG_CONFIG_HOME", str(Path.home() / ".config")
            )
            # Symlink real fish config so user settings still load
            real_fish = Path(real_cfg) / "fish"
            if real_fish.is_dir():
                for child in real_fish.iterdir():
                    if child.name != "conf.d":
                        target = Path(tmpdir) / "fish" / child.name
                        if not target.exists():
                            os.symlink(child, target)
                real_confd = real_fish / "conf.d"
                if real_confd.is_dir():
                    for child in real_confd.iterdir():
                        target = confd / child.name
                        if not target.exists():
                            os.symlink(child, target)
            env["XDG_CONFIG_HOME"] = tmpdir

        else:  # bash / sh
            osc7_cmd = 'printf "\\033]7;file://${HOSTNAME:-$(hostname -s)}$PWD\\007"'
            existing = os.environ.get("PROMPT_COMMAND", "")
            env["PROMPT_COMMAND"] = (
                f"{osc7_cmd}; {existing}" if existing else osc7_cmd
            )

        return env, tmpdir

    def _start_shell(self):
        shell = os.environ.get("SHELL", "/bin/zsh")
        self._master_fd, slave_fd = pty.openpty()
        self._set_winsize(self._COLS, self._ROWS)

        env, self._tmpdir = self._make_env(shell)

        import subprocess
        self._process = subprocess.Popen(
            [shell],
            stdin=slave_fd, stdout=slave_fd, stderr=slave_fd,
            cwd=self._cwd,
            preexec_fn=os.setsid,
            env=env,
        )
        os.close(slave_fd)

        self._notifier = QSocketNotifier(
            self._master_fd, QSocketNotifier.Type.Read, self
        )
        self._notifier.activated.connect(self._on_data)

    def _set_winsize(self, cols: int, rows: int):
        if self._master_fd is None:
            return
        winsize = struct.pack("HHHH", rows, cols, 0, 0)
        try:
            fcntl.ioctl(self._master_fd, termios.TIOCSWINSZ, winsize)
        except OSError:
            pass

    def _on_data(self):
        try:
            data = os.read(self._master_fd, 4096)
        except OSError:
            if self._notifier:
                self._notifier.setEnabled(False)
            return

        # Parse OSC 7 CWD notifications before pyte sees them
        for m in _OSC7_RE.finditer(data):
            try:
                path = urllib.parse.unquote(
                    m.group(1).decode("utf-8", errors="replace")
                )
                if Path(path).is_dir():
                    self.cwd_changed.emit(path)
            except Exception:
                pass

        if _PYTE and self._stream:
            self._stream.feed(data)
        else:
            # Fallback: strip ANSI, append raw text
            import re
            text = re.sub(r"\x1b\[[0-9;]*[mGKHFJA-Za-z]|\x1b[()][AB012]",
                          "", data.decode("utf-8", errors="replace"))
            cur = self._view.textCursor()
            cur.movePosition(QTextCursor.MoveOperation.End)
            cur.insertText(text)
            self._view.setTextCursor(cur)
            self._view.ensureCursorVisible()
            return
        if not self._render_pending:
            self._render_pending = True
            QTimer.singleShot(16, self._render)

    def _write(self, data: bytes):
        if self._master_fd is not None and data:
            try:
                os.write(self._master_fd, data)
            except OSError:
                pass

    # ── rendering ─────────────────────────────────────────────────────────────

    def _render(self):
        self._render_pending = False
        if not (_PYTE and self._screen):
            return

        doc = self._view.document()
        screen = self._screen
        cx, cy = screen.cursor.x, screen.cursor.y
        vbar = self._view.verticalScrollBar()
        # Remember whether user scrolled up; if so, don't force-scroll to cursor
        at_bottom = vbar.value() >= vbar.maximum() - 4

        # Append new history rows (don't re-render old ones)
        if hasattr(screen, 'history'):
            history_rows = list(screen.history.top)
            new_count = len(history_rows)
            if new_count > self._rendered_history:
                hist_block = doc.findBlockByNumber(self._rendered_history)
                ins = QTextCursor(hist_block if hist_block.isValid()
                                  else doc.lastBlock())
                ins.movePosition(QTextCursor.MoveOperation.EndOfBlock)
                for row in history_rows[self._rendered_history:]:
                    if self._rendered_history > 0:
                        ins.insertText("\n")
                    self._render_row(ins, row, -1, screen.columns)
                self._rendered_history = new_count

        # Re-render live screen rows
        screen_block = doc.findBlockByNumber(self._rendered_history)
        cur = QTextCursor(screen_block if screen_block.isValid()
                          else doc.lastBlock())
        cur.movePosition(QTextCursor.MoveOperation.EndOfBlock)

        for y in range(screen.lines):
            if y > 0 or self._rendered_history > 0 or doc.blockCount() > 1:
                cur.insertText("\n")
            self._render_row(cur, screen.buffer[y], cx if y == cy else -1,
                             screen.columns)

        # Remove leftover blocks below the live screen
        target_blocks = self._rendered_history + screen.lines
        while doc.blockCount() > target_blocks:
            last = QTextCursor(doc.lastBlock())
            last.select(QTextCursor.SelectionType.BlockUnderCursor)
            last.removeSelectedText()
            last.deletePreviousChar()

        # Always scroll to show the cursor line; respect manual scroll-up
        if at_bottom or vbar.maximum() == 0:
            # Move Qt cursor to the cursor line so ensureCursorVisible works
            cursor_block = doc.findBlockByNumber(self._rendered_history + cy)
            if cursor_block.isValid():
                tc = QTextCursor(cursor_block)
                tc.movePosition(QTextCursor.MoveOperation.EndOfBlock)
                self._view.setTextCursor(tc)
                self._view.ensureCursorVisible()
            else:
                vbar.setValue(vbar.maximum())

    def _render_row(self, cursor: QTextCursor, row: object,
                    cursor_x: int, cols: int):
        x = 0
        while x < cols:
            # Cursor block
            if x == cursor_x:
                cfmt = QTextCharFormat()
                cfmt.setBackground(QColor(_CURSOR_BG))
                cfmt.setForeground(QColor(_DEFAULT_BG))
                cfmt.setFontWeight(700)
                ch = row[x].data if row[x].data else " "
                cursor.insertText(ch, cfmt)
                x += 1
                continue

            first = row[x]
            fg = _pyte_color(first.fg, True)
            bg = _pyte_color(first.bg, False)
            bold      = first.bold
            italic    = first.italics
            underline = first.underscore
            if first.reverse:
                fg, bg = bg, fg

            run: list[str] = []
            while x < cols and x != cursor_x:
                c = row[x]
                cfg = _pyte_color(c.fg, True)
                cbg = _pyte_color(c.bg, False)
                if c.reverse:
                    cfg, cbg = cbg, cfg
                if (cfg, cbg, c.bold, c.italics, c.underscore) != \
                   (fg,  bg,  bold,  italic,    underline):
                    break
                run.append(c.data if c.data else " ")
                x += 1

            fmt = QTextCharFormat()
            fmt.setForeground(QColor(fg))
            fmt.setBackground(QColor(bg))
            if bold:      fmt.setFontWeight(700)
            if italic:    fmt.setFontItalic(True)
            if underline: fmt.setFontUnderline(True)
            cursor.insertText("".join(run), fmt)

    # ── resize ────────────────────────────────────────────────────────────────

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._master_fd is None or not self._screen:
            return
        fm = self._view.fontMetrics()
        char_w = max(fm.averageCharWidth(), 1)
        char_h = max(fm.height(), 1)
        cols = max((self._view.width()  - 20) // char_w, 20)
        rows = max((self._view.height() -  4) // char_h, 4)
        if cols == self._screen.columns and rows == self._screen.lines:
            return
        self._set_winsize(cols, rows)
        self._screen.resize(rows, cols)
        if self._process and self._process.poll() is None:
            try:
                os.kill(self._process.pid, signal.SIGWINCH)
            except (ProcessLookupError, OSError):
                pass

    # ── shutdown ──────────────────────────────────────────────────────────────

    def _shutdown(self):
        if self._notifier:
            self._notifier.setEnabled(False)
            self._notifier = None
        if self._process:
            try:
                os.killpg(os.getpgid(self._process.pid), signal.SIGTERM)
            except (ProcessLookupError, OSError):
                pass
            self._process = None
        if self._master_fd is not None:
            try:
                os.close(self._master_fd)
            except OSError:
                pass
            self._master_fd = None
        if self._tmpdir:
            import shutil
            try:
                shutil.rmtree(self._tmpdir, ignore_errors=True)
            except Exception:
                pass
            self._tmpdir = None

    def closeEvent(self, event):
        self._shutdown()
        super().closeEvent(event)
