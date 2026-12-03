"""Folder tree for the left sidebar. Files open on double-click (or Enter)."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from textual import events
from textual.binding import Binding
from textual.message import Message
from textual.widgets import DirectoryTree

HIDDEN_NAMES = frozenset({".git", "__pycache__", ".mypy_cache", ".pytest_cache", ".ruff_cache"})


class FileTree(DirectoryTree):
    BINDINGS = [Binding("enter", "open_cursor", "Open", show=False)]

    class OpenFile(Message):
        """Request to open ``path`` in the editor."""

        def __init__(self, path: Path) -> None:
            super().__init__()
            self.path = path

    def filter_paths(self, paths: Iterable[Path]) -> Iterable[Path]:
        return [p for p in paths if p.name not in HIDDEN_NAMES]

    def _request_open(self, path: Path) -> None:
        if path.is_file():
            self.post_message(self.OpenFile(path))

    def on_click(self, event: events.Click) -> None:
        # The base Tree handles single clicks (select / expand). We only add
        # double-click-to-open for files.
        if event.chain != 2:
            return
        line = event.style.meta.get("line")
        if line is None:
            return
        node = self.get_node_at_line(line)
        if node is not None and node.data is not None:
            self._request_open(node.data.path)

    def action_open_cursor(self) -> None:
        node = self.cursor_node
        if node is None or node.data is None:
            return
        if node.data.path.is_dir():
            node.toggle()
        else:
            self._request_open(node.data.path)
