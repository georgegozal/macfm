"""Embedded local terminal pane using PTY + pyte VT100."""
import fcntl
import os
import pty
import shlex
import signal
import struct
import termios
from pathlib import Path

try:
    import pyte
    _PYTE = True
except ImportError:
    _PYTE = False

from PyQt6.QtCore import Qt, QSocketNotifier, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QKeyEvent, QTextCursor, QTextOption
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPlainTextEdit,
    QLabel, QPushButton, QSizePolicy,
)


class _TermView(QPlainTextEdit):
    """Read-only view that forwards all key presses to the terminal."""

    key_input = pyqtSignal(bytes)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)
        self.setWordWrapMode(QTextOption.WrapMode.NoWrap)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        font = QFont("Menlo", 12)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.setFont(font)
        self.setObjectName("termView")
        # Prevent Qt from stealing these keys
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)

    def keyPressEvent(self, e: QKeyEvent):
        data = self._encode(e)
        if data:
            self.key_input.emit(data)

    def _encode(self, e: QKeyEvent) -> bytes:
        key  = e.key()
        mods = e.modifiers()
        ctrl  = bool(mods & Qt.KeyboardModifier.ControlModifier)
        shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)

        # Ctrl+Shift+C/V — copy/paste within terminal
        if ctrl and shift:
            if key == Qt.Key.Key_C:
                text = self.textCursor().selectedText()
                if text:
                    from PyQt6.QtWidgets import QApplication
                    QApplication.clipboard().setText(text)
                return b""
            if key == Qt.Key.Key_V:
                from PyQt6.QtWidgets import QApplication
                text = QApplication.clipboard().text()
                return text.encode("utf-8")

        # Standard Ctrl shortcuts
        if ctrl and not shift:
            ctrl_map = {
                Qt.Key.Key_A: b"\x01", Qt.Key.Key_B: b"\x02",
                Qt.Key.Key_C: b"\x03", Qt.Key.Key_D: b"\x04",
                Qt.Key.Key_E: b"\x05", Qt.Key.Key_F: b"\x06",
                Qt.Key.Key_G: b"\x07", Qt.Key.Key_H: b"\x08",
                Qt.Key.Key_I: b"\x09", Qt.Key.Key_J: b"\x0a",
                Qt.Key.Key_K: b"\x0b", Qt.Key.Key_L: b"\x0c",
                Qt.Key.Key_M: b"\x0d", Qt.Key.Key_N: b"\x0e",
                Qt.Key.Key_O: b"\x0f", Qt.Key.Key_P: b"\x10",
                Qt.Key.Key_Q: b"\x11", Qt.Key.Key_R: b"\x12",
                Qt.Key.Key_S: b"\x13", Qt.Key.Key_T: b"\x14",
                Qt.Key.Key_U: b"\x15", Qt.Key.Key_V: b"\x16",
                Qt.Key.Key_W: b"\x17", Qt.Key.Key_X: b"\x18",
                Qt.Key.Key_Y: b"\x19", Qt.Key.Key_Z: b"\x1a",
            }
            if key in ctrl_map:
                return ctrl_map[key]

        # Special keys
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
            Qt.Key.Key_F4:        b"\x1bOS",
        }
        if key in special:
            return special[key]

        text = e.text()
        return text.encode("utf-8") if text else b""


class TerminalPane(QWidget):
    """Embedded PTY terminal that starts a shell in a given directory."""

    close_requested = pyqtSignal()

    _COLS = 220
    _ROWS = 24

    def __init__(self, cwd: str = None, parent=None):
        super().__init__(parent)
        self._cwd  = cwd or str(Path.home())
        self._master_fd  = None
        self._process    = None
        self._notifier   = None
        self._render_pending = False

        if _PYTE:
            self._screen = pyte.Screen(self._COLS, self._ROWS)
            self._stream = pyte.ByteStream(self._screen)

        self._build_ui()
        # Shell starts lazily on first open()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header bar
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
        layout.addWidget(self._view)

        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    # ── PTY lifecycle ─────────────────────────────────────────────────────────

    def _start_shell(self):
        shell = os.environ.get("SHELL", "/bin/zsh")
        self._master_fd, slave_fd = pty.openpty()

        # Set initial terminal size
        self._set_winsize(self._COLS, self._ROWS)

        env = os.environ.copy()
        env["TERM"] = "xterm-256color"
        env["COLUMNS"] = str(self._COLS)
        env["LINES"] = str(self._ROWS)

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
        self._notifier.activated.connect(self._read_output)

    def _set_winsize(self, cols: int, rows: int):
        if self._master_fd is None:
            return
        winsize = struct.pack("HHHH", rows, cols, 0, 0)
        try:
            fcntl.ioctl(self._master_fd, termios.TIOCSWINSZ, winsize)
        except OSError:
            pass

    def _read_output(self):
        try:
            data = os.read(self._master_fd, 4096)
        except OSError:
            self._notifier.setEnabled(False)
            return
        if _PYTE:
            self._stream.feed(data)
            if not self._render_pending:
                self._render_pending = True
                QTimer.singleShot(16, self._render)
        else:
            # Fallback: strip ANSI, append raw
            import re
            text = re.sub(r"\x1b\[[0-9;]*[mGKHFJA-Z]|\x1b[()][AB012]", "",
                          data.decode("utf-8", errors="replace"))
            cursor = self._view.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            cursor.insertText(text)
            self._view.setTextCursor(cursor)
            self._view.ensureCursorVisible()

    def _render(self):
        self._render_pending = False
        if not _PYTE:
            return
        lines = self._screen.display
        text = "\n".join(lines)
        if text == self._view.toPlainText():
            return
        # Preserve scroll position unless cursor is near bottom
        scrollbar = self._view.verticalScrollBar()
        at_bottom = scrollbar.value() >= scrollbar.maximum() - 4

        self._view.setPlainText(text)

        # Position text cursor
        cur = self._screen.cursor
        doc = self._view.document()
        block = doc.findBlockByLineNumber(cur.y)
        if block.isValid():
            tc = QTextCursor(block)
            tc.movePosition(
                QTextCursor.MoveOperation.Right,
                QTextCursor.MoveMode.MoveAnchor,
                min(cur.x, block.length() - 1),
            )
            self._view.setTextCursor(tc)

        if at_bottom:
            self._view.ensureCursorVisible()

    def _write(self, data: bytes):
        if self._master_fd is not None and data:
            try:
                os.write(self._master_fd, data)
            except OSError:
                pass

    # ── public API ────────────────────────────────────────────────────────────

    def open(self, cwd: str = None):
        """Start (or restart) the shell, optionally in cwd."""
        if self._process and self._process.poll() is None:
            # Already running — just cd
            if cwd:
                self.change_dir(cwd)
            return
        self._shutdown()
        if _PYTE:
            self._screen = pyte.Screen(self._COLS, self._ROWS)
            self._stream = pyte.ByteStream(self._screen)
        self._view.clear()
        if cwd:
            self._cwd = cwd
        self._start_shell()

    def change_dir(self, path: str):
        if self._master_fd is not None:
            self._write(f"cd {shlex.quote(path)}\n".encode())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._master_fd is None:
            return
        # Estimate cols/rows from font metrics
        fm = self._view.fontMetrics()
        char_w = max(fm.averageCharWidth(), 1)
        char_h = max(fm.height(), 1)
        w = max(self._view.width() - 20, 40)
        h = max(self._view.height() - 4,  4)
        cols = w // char_w
        rows = h // char_h
        self._set_winsize(cols, rows)
        if _PYTE:
            self._screen.resize(rows, cols)
        if self._process and self._process.poll() is None:
            try:
                os.kill(self._process.pid, signal.SIGWINCH)
            except (ProcessLookupError, OSError):
                pass

    def closeEvent(self, event):
        self._shutdown()
        super().closeEvent(event)

    def _shutdown(self):
        if self._notifier:
            self._notifier.setEnabled(False)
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
