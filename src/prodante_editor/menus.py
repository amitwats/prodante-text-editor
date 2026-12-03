"""Menu bar definition.

Menus are plain data: each :class:`MenuItem` names an *app action* (a method
``action_<name>`` on :class:`~prodante_editor.app.ProDanteApp`). To add a menu
entry, append a ``MenuItem`` here and implement the action on the app.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MenuItem:
    label: str
    action: str  # App action name, e.g. "save" -> ProDanteApp.action_save
    shortcut: str = ""  # Display text only; real bindings live in ProDanteApp.BINDINGS
    toggle: str | None = None  # Name of a bool app attribute to show a check mark for


@dataclass(frozen=True)
class Menu:
    id: str
    title: str
    items: tuple[MenuItem, ...]


MENUS: tuple[Menu, ...] = (
    Menu(
        "file",
        "File",
        (
            MenuItem("Save", "save", "Ctrl+S"),
            MenuItem("Save As", "save_as", "F12"),
            MenuItem("Open Folder", "open_folder", "Ctrl+O"),
            MenuItem("Exit", "exit_app", "Ctrl+Q"),
        ),
    ),
    Menu(
        "edit",
        "Edit",
        (
            MenuItem("Cut", "cut", "Ctrl+X"),
            MenuItem("Copy", "copy", "Ctrl+C"),
            MenuItem("Paste", "paste", "Ctrl+V"),
            MenuItem("Wrap text", "toggle_wrap", "Alt+Z", toggle="wrap_text"),
        ),
    ),
    Menu(
        "search",
        "Search",
        (
            MenuItem("Find", "find", "Ctrl+F"),
            MenuItem("Replace", "replace", "Ctrl+R"),
            MenuItem("Find in Files", "find_in_files", "Ctrl+G"),
        ),
    ),
)
