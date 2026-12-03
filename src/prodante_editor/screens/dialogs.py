"""Small modal dialogs: confirmation, Open Folder and Save As."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, DirectoryTree, Input, Label


class _Dialog(ModalScreen):
    BINDINGS = [Binding("escape", "cancel", "Cancel", show=False)]

    def action_cancel(self) -> None:
        self.dismiss(None)


class ConfirmScreen(_Dialog):
    """Ask a question; returns the id of the pressed button (or ``None``)."""

    def __init__(self, title: str, message: str, buttons: list[tuple[str, str, str]]) -> None:
        """``buttons`` is a list of ``(id, label, variant)``."""
        super().__init__()
        self.title_text = title
        self.message = message
        self.buttons = buttons

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog"):
            yield Label(self.title_text, classes="dialog-title")
            yield Label(self.message, classes="dialog-message")
            with Horizontal(classes="dialog-buttons"):
                for button_id, label, variant in self.buttons:
                    yield Button(label, id=button_id, variant=variant)

    def on_mount(self) -> None:
        self.query(Button).first().focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        self.dismiss(event.button.id)


class _DirectoriesOnly(DirectoryTree):
    def filter_paths(self, paths: Iterable[Path]) -> Iterable[Path]:
        return [p for p in paths if p.is_dir() and not p.name.startswith(".")]


class OpenFolderScreen(_Dialog):
    """Pick a folder by typing a path or browsing. Returns a ``Path`` or ``None``."""

    def __init__(self, start: Path) -> None:
        super().__init__()
        self.start = start.resolve()

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog dialog-large"):
            yield Label("Open Folder", classes="dialog-title")
            yield Input(str(self.start), id="folder-input", placeholder="Folder path")
            with Horizontal(classes="dialog-toolbar"):
                yield Button("⬆ Parent", id="folder-up")
                yield Label("", id="folder-error", classes="dialog-error")
            yield _DirectoriesOnly(self.start, id="folder-tree")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Open", id="folder-open", variant="primary")
                yield Button("Cancel", id="folder-cancel")

    def on_mount(self) -> None:
        self.query_one("#folder-input", Input).focus()

    @on(DirectoryTree.DirectorySelected)
    def _on_dir_selected(self, event: DirectoryTree.DirectorySelected) -> None:
        self.query_one("#folder-input", Input).value = str(event.path)

    @on(Button.Pressed, "#folder-up")
    def _on_up(self) -> None:
        tree = self.query_one("#folder-tree", DirectoryTree)
        parent = Path(tree.path).resolve().parent
        tree.path = parent
        self.query_one("#folder-input", Input).value = str(parent)

    @on(Input.Submitted, "#folder-input")
    @on(Button.Pressed, "#folder-open")
    def _on_open(self) -> None:
        raw = self.query_one("#folder-input", Input).value.strip()
        path = Path(raw).expanduser()
        if not path.is_dir():
            self.query_one("#folder-error", Label).update(f"Not a folder: {raw}")
            return
        self.dismiss(path.resolve())

    @on(Button.Pressed, "#folder-cancel")
    def _on_cancel(self) -> None:
        self.dismiss(None)


class SaveAsScreen(_Dialog):
    """Ask for a target file path. Returns a ``Path`` or ``None``."""

    def __init__(self, initial: Path) -> None:
        super().__init__()
        self.initial = initial

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog"):
            yield Label("Save As", classes="dialog-title")
            yield Input(str(self.initial), id="save-input", placeholder="File path")
            yield Label("", id="save-error", classes="dialog-error")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Save", id="save-ok", variant="primary")
                yield Button("Cancel", id="save-cancel")

    def on_mount(self) -> None:
        self.query_one("#save-input", Input).focus()

    @on(Input.Submitted, "#save-input")
    @on(Button.Pressed, "#save-ok")
    def _on_save(self) -> None:
        raw = self.query_one("#save-input", Input).value.strip()
        error = self.query_one("#save-error", Label)
        if not raw:
            error.update("Please enter a file path.")
            return
        path = Path(raw).expanduser()
        if path.is_dir():
            error.update("That path is a folder.")
            return
        if not path.parent.is_dir():
            error.update(f"Folder does not exist: {path.parent}")
            return
        self.dismiss(path.resolve())

    @on(Button.Pressed, "#save-cancel")
    def _on_cancel(self) -> None:
        self.dismiss(None)
