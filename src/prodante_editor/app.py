"""ProDante-Text Editor: the Textual application."""

from __future__ import annotations

from pathlib import Path

from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.reactive import reactive
from textual.widgets import Footer, Input, Label, Static, TabbedContent, TabPane, TextArea

from . import search
from .menus import MENUS, Menu
from .screens.dialogs import ConfirmScreen, OpenFolderScreen, SaveAsScreen
from .screens.find_in_files import FindInFilesScreen
from .screens.menu_screen import MenuResult, MenuScreen
from .widgets.code_editor import CodeEditor
from .widgets.file_tree import FileTree
from .widgets.find_bar import FindBar
from .widgets.menu_bar import MenuBar

APP_NAME = "ProDante-Text Editor"
MAX_OPEN_SIZE = 10 * 1024 * 1024  # bytes

WELCOME = (
    f"[b]{APP_NAME}[/b]\n\n"
    "Double-click a file in the explorer to open it.\n\n"
    "[dim]Ctrl+O[/dim] Open Folder    [dim]Ctrl+B[/dim] Toggle Explorer    "
    "[dim]F10[/dim] Menu    [dim]Ctrl+Q[/dim] Exit"
)

# Actions that only make sense on the main screen (not while a dialog is open).
MAIN_SCREEN_ACTIONS = frozenset(
    {
        "save", "save_as", "open_folder", "exit_app", "close_tab", "toggle_sidebar",
        "toggle_wrap", "find", "replace", "find_in_files", "open_menu",
        "cut", "copy", "paste",
    }
)


class ProDanteApp(App):
    TITLE = APP_NAME
    CSS_PATH = "app.tcss"

    BINDINGS = [
        Binding("ctrl+s", "save", "Save"),
        Binding("f12", "save_as", "Save As", show=False),
        Binding("ctrl+o", "open_folder", "Open Folder"),
        Binding("ctrl+q", "exit_app", "Exit", priority=True),
        # TextArea uses ctrl+w for "delete word left"; priority makes it close the tab.
        # (ctrl+backspace / alt+backspace still delete a word.)
        Binding("ctrl+w", "close_tab", "Close Tab", priority=True),
        Binding("ctrl+b", "toggle_sidebar", "Explorer"),
        Binding("alt+z", "toggle_wrap", "Wrap", show=False),
        Binding("ctrl+f", "find", "Find"),
        Binding("ctrl+r", "replace", "Replace", show=False),
        Binding("ctrl+g", "find_in_files", "Find in Files", show=False),
        Binding("f10", "open_menu('file')", "Menu"),
    ]

    wrap_text: reactive[bool] = reactive(False)
    show_sidebar: reactive[bool] = reactive(True)

    def __init__(self, root: Path | None = None, initial_file: Path | None = None) -> None:
        super().__init__()
        self.root = (root or Path.cwd()).resolve()
        self.initial_file = initial_file
        self._pane_ids: dict[Path, str] = {}
        self._pane_counter = 0

    # ================================================================ layout
    def compose(self) -> ComposeResult:
        yield MenuBar(MENUS, APP_NAME, id="menu-bar")
        with Horizontal(id="main"):
            with Vertical(id="sidebar"):
                yield Label(self._sidebar_title(), id="sidebar-title")
                yield FileTree(self.root, id="file-tree")
            with Vertical(id="editor-area"):
                yield TabbedContent(id="tabs")
                yield Static(WELCOME, id="welcome")
                yield FindBar(id="find-bar")
        yield Static("", id="status-bar")
        yield Footer()

    async def on_mount(self) -> None:
        self.sub_title = str(self.root)
        self.query_one(FindBar).display = False
        self._refresh_empty_state()
        if self.initial_file:
            await self.open_file(self.initial_file)
        else:
            self.query_one(FileTree).focus()
        self.update_status()

    def _sidebar_title(self) -> str:
        return f" EXPLORER: {self.root.name or self.root}"

    # ============================================================== helpers
    @property
    def tabs(self) -> TabbedContent:
        return self.query_one("#tabs", TabbedContent)

    @property
    def editors(self) -> list[CodeEditor]:
        return list(self.query(CodeEditor))

    @property
    def active_editor(self) -> CodeEditor | None:
        pane = self.tabs.active_pane
        if pane is None:
            return None
        return pane.query_one(CodeEditor)

    def _pane_id_for(self, editor: CodeEditor) -> str | None:
        return self._pane_ids.get(editor.path)

    def _tab_label(self, editor: CodeEditor) -> str:
        return f"{editor.path.name}{' ●' if editor.is_dirty else ''}"

    def _refresh_tab_label(self, editor: CodeEditor) -> None:
        pane_id = self._pane_id_for(editor)
        if pane_id:
            self.tabs.get_tab(pane_id).label = self._tab_label(editor)

    def _refresh_empty_state(self) -> None:
        has_tabs = bool(self._pane_ids)
        self.tabs.display = has_tabs
        self.query_one("#welcome").display = not has_tabs
        if not has_tabs:
            self.query_one(FindBar).display = False

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        # Keep editor shortcuts from firing underneath a dialog or menu.
        if action in MAIN_SCREEN_ACTIONS and len(self.screen_stack) > 1:
            return False
        return True

    def _require_editor(self) -> CodeEditor | None:
        editor = self.active_editor
        if editor is None:
            self.notify("No file is open.", severity="warning")
        return editor

    def update_status(self) -> None:
        parts: list[str] = []
        editor = self.active_editor
        if editor is not None:
            try:
                shown = editor.path.relative_to(self.root)
            except ValueError:
                shown = editor.path
            row, col = editor.cursor_location
            parts += [str(shown), editor.language_display_name, f"Ln {row + 1}, Col {col + 1}"]
            if editor.is_dirty:
                parts.append("● Modified")
        parts.append(f"Wrap: {'On' if self.wrap_text else 'Off'}")
        self.query_one("#status-bar", Static).update("  │  ".join(parts))

    # ============================================================ open files
    async def open_file(self, path: Path, line: int | None = None, column: int = 0) -> CodeEditor | None:
        """Open ``path`` in a tab (or switch to it) and optionally jump to ``line`` (1-based)."""
        path = path.resolve()
        pane_id = self._pane_ids.get(path)
        if pane_id is None:
            text = search.read_text_file(path, max_size=MAX_OPEN_SIZE)
            if text is None:
                self.notify(
                    f"Cannot open {path.name}: it is binary, not UTF-8, unreadable "
                    f"or larger than {MAX_OPEN_SIZE // (1024 * 1024)} MB.",
                    severity="error",
                )
                return None
            self._pane_counter += 1
            pane_id = f"tab-{self._pane_counter}"
            editor = CodeEditor(path, text, soft_wrap=self.wrap_text)
            self._pane_ids[path] = pane_id
            await self.tabs.add_pane(TabPane(self._tab_label(editor), editor, id=pane_id))
            self._refresh_empty_state()
        self.tabs.active = pane_id
        editor = self.tabs.get_pane(pane_id).query_one(CodeEditor)
        if line is not None:
            row = max(0, min(line - 1, editor.document.line_count - 1))
            editor.cursor_location = (row, column)
            editor.scroll_cursor_visible(center=True)
        # Focus is applied later; focusing *this* editor directly could race with
        # a still-pending focus from an earlier open and re-activate that tab.
        self.call_after_refresh(self._focus_active_editor)
        self.update_status()
        return editor

    def _focus_active_editor(self) -> None:
        if editor := self.active_editor:
            editor.focus()

    @on(FileTree.OpenFile)
    async def _on_open_file(self, event: FileTree.OpenFile) -> None:
        await self.open_file(event.path)

    # ================================================================= menus
    @on(MenuBar.MenuRequested)
    def _on_menu_requested(self, event: MenuBar.MenuRequested) -> None:
        self.open_menu(event.menu)

    @on(MenuBar.SidebarToggleRequested)
    def _on_sidebar_toggle_requested(self) -> None:
        self.action_toggle_sidebar()

    def action_open_menu(self, menu_id: str) -> None:
        for menu in MENUS:
            if menu.id == menu_id:
                self.open_menu(menu)

    def open_menu(self, menu: Menu) -> None:
        bar = self.query_one(MenuBar)
        bar.set_active(menu)
        x = bar.title_widget(menu).region.x

        def on_result(result: MenuResult | None) -> None:
            bar.set_active(None)
            if result is None:
                return
            if result.action:
                self.call_later(self.run_action, result.action)
            elif result.move:
                index = (MENUS.index(menu) + result.move) % len(MENUS)
                self.open_menu(MENUS[index])
            elif result.click_x is not None:
                other = bar.menu_at_x(result.click_x)
                if other is not None and other is not menu:
                    self.open_menu(other)

        self.push_screen(MenuScreen(menu, x, {"wrap_text": self.wrap_text}), on_result)

    # ========================================================== File actions
    def _save_editor(self, editor: CodeEditor, path: Path | None = None) -> bool:
        old_path = editor.path
        try:
            editor.save(path)
        except OSError as exc:
            self.notify(f"Could not save {editor.path.name}: {exc}", severity="error")
            return False
        if editor.path != old_path:
            self._pane_ids[editor.path] = self._pane_ids.pop(old_path)
            self.query_one(FileTree).reload()
        self._refresh_tab_label(editor)
        self.update_status()
        self.notify(f"Saved {editor.path.name}", timeout=2)
        return True

    def action_save(self) -> None:
        if editor := self._require_editor():
            self._save_editor(editor)

    @work(exclusive=True, group="dialog")
    async def action_save_as(self) -> None:
        editor = self._require_editor()
        if editor is None:
            return
        path = await self.push_screen_wait(SaveAsScreen(editor.path))
        if path is None or path == editor.path:
            if path is not None:
                self._save_editor(editor)
            return
        if path in self._pane_ids:
            self.notify(f"{path.name} is already open in another tab.", severity="error")
            return
        if path.exists():
            choice = await self.push_screen_wait(
                ConfirmScreen(
                    "Overwrite file?",
                    f"{path} already exists. Replace it?",
                    [("overwrite", "Overwrite", "error"), ("cancel", "Cancel", "default")],
                )
            )
            if choice != "overwrite":
                return
        self._save_editor(editor, path)

    @work(exclusive=True, group="dialog")
    async def action_open_folder(self) -> None:
        path = await self.push_screen_wait(OpenFolderScreen(self.root))
        if path is not None:
            self.set_root(path)

    def set_root(self, path: Path) -> None:
        self.root = path.resolve()
        self.query_one(FileTree).path = self.root
        self.query_one("#sidebar-title", Label).update(self._sidebar_title())
        self.sub_title = str(self.root)
        self.show_sidebar = True
        self.update_status()

    async def _confirm_unsaved(self, editors: list[CodeEditor]) -> bool:
        """Ask what to do with unsaved editors. Returns ``True`` to proceed."""
        dirty = [e for e in editors if e.is_dirty]
        if not dirty:
            return True
        names = ", ".join(e.path.name for e in dirty[:5]) + (" …" if len(dirty) > 5 else "")
        choice = await self.push_screen_wait(
            ConfirmScreen(
                "Unsaved changes",
                f"Save changes to {names}?",
                [("save", "Save", "primary"), ("discard", "Don't Save", "error"), ("cancel", "Cancel", "default")],
            )
        )
        if choice == "save":
            return all(self._save_editor(e) for e in dirty)
        return choice == "discard"

    @work(exclusive=True, group="dialog")
    async def action_exit_app(self) -> None:
        if await self._confirm_unsaved(self.editors):
            self.exit()

    @work(exclusive=True, group="dialog")
    async def action_close_tab(self) -> None:
        editor = self.active_editor
        if editor is None or not await self._confirm_unsaved([editor]):
            return
        pane_id = self._pane_ids.pop(editor.path)
        await self.tabs.remove_pane(pane_id)
        self._refresh_empty_state()
        if (next_editor := self.active_editor) is not None:
            next_editor.focus()
        else:
            self.query_one(FileTree).focus()
        self.update_status()

    # ========================================================== Edit actions
    def _edit_target(self) -> TextArea | Input | None:
        focused = self.focused
        if isinstance(focused, (TextArea, Input)):
            return focused
        return self.active_editor

    def action_cut(self) -> None:
        if target := self._edit_target():
            target.action_cut()

    def action_copy(self) -> None:
        if target := self._edit_target():
            target.action_copy()

    def action_paste(self) -> None:
        if target := self._edit_target():
            target.action_paste()

    def action_toggle_wrap(self) -> None:
        self.wrap_text = not self.wrap_text

    def watch_wrap_text(self, wrap: bool) -> None:
        for editor in self.editors:
            editor.soft_wrap = wrap
        if self.is_mounted:
            self.update_status()

    def action_toggle_sidebar(self) -> None:
        self.show_sidebar = not self.show_sidebar

    def watch_show_sidebar(self, show: bool) -> None:
        sidebar = self.query_one("#sidebar")
        sidebar.display = show
        if not show and self.focused is not None and sidebar in self.focused.ancestors:
            if editor := self.active_editor:
                editor.focus()

    # ======================================================== Search actions
    def _open_find_bar(self, replace: bool) -> None:
        if editor := self._require_editor():
            self.query_one(FindBar).open(replace=replace, initial=editor.selected_text)

    def action_find(self) -> None:
        self._open_find_bar(replace=False)

    def action_replace(self) -> None:
        self._open_find_bar(replace=True)

    @on(FindBar.Find)
    def _on_find(self, event: FindBar.Find) -> None:
        if editor := self._require_editor():
            self._report_find(editor.find_next(event.pattern, backwards=event.backwards))

    @on(FindBar.Replace)
    def _on_replace(self, event: FindBar.Replace) -> None:
        editor = self._require_editor()
        if editor is None:
            return
        if event.all:
            count = editor.replace_all_matches(event.pattern, event.replacement, regex=event.regex)
            self.query_one(FindBar).set_status(f"Replaced {count}")
        else:
            self._report_find(
                editor.replace_current(event.pattern, event.replacement, regex=event.regex)
            )

    def _report_find(self, result: tuple[int, int] | None) -> None:
        self.query_one(FindBar).set_status(f"{result[0]} of {result[1]}" if result else "No results")

    @on(FindBar.Closed)
    def _on_find_closed(self) -> None:
        if editor := self.active_editor:
            editor.focus()

    @work(exclusive=True, group="dialog")
    async def action_find_in_files(self) -> None:
        editor = self.active_editor
        initial = editor.selected_text if editor and "\n" not in editor.selected_text else ""
        match = await self.push_screen_wait(FindInFilesScreen(self.root, initial))
        if match is not None:
            await self.open_file(match.path, line=match.line_number, column=match.column)

    # ======================================================== editor events
    @on(TextArea.Changed)
    def _on_text_changed(self, event: TextArea.Changed) -> None:
        if isinstance(event.text_area, CodeEditor):
            self._refresh_tab_label(event.text_area)
            self.update_status()

    @on(TextArea.SelectionChanged)
    def _on_selection_changed(self) -> None:
        self.update_status()

    @on(TabbedContent.TabActivated)
    def _on_tab_activated(self) -> None:
        self.update_status()
