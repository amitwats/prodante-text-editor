"""Headless UI tests driving the real app with Textual's Pilot."""

from pathlib import Path

import pytest
from textual.widgets import Input, OptionList

from prodante_editor.app import ProDanteApp
from prodante_editor.screens.dialogs import ConfirmScreen, OpenFolderScreen, SaveAsScreen
from prodante_editor.screens.find_in_files import FindInFilesScreen
from prodante_editor.screens.menu_screen import MenuScreen
from prodante_editor.widgets.code_editor import CodeEditor
from prodante_editor.widgets.file_tree import FileTree
from prodante_editor.widgets.find_bar import FindBar

SIZE = (120, 40)


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    (tmp_path / "main.py").write_text("def hello():\n    return 'hello'\n")
    (tmp_path / "main.tf").write_text('resource "aws_s3_bucket" "b" {\n  count = 1\n}\n')
    (tmp_path / "config.yaml").write_text("name: demo\nhello: world\n")
    (tmp_path / "data.json").write_text('{"hello": 1}\n')
    sub = tmp_path / "pkg"
    sub.mkdir()
    (sub / "util.py").write_text("x = 1\ny = 'hello'\n")
    return tmp_path


async def open_file(pilot, app, path: Path) -> CodeEditor:
    editor = await app.open_file(path)
    await pilot.pause()
    return editor


async def wait_for_tree(pilot, app) -> FileTree:
    tree = app.query_one(FileTree)
    for _ in range(50):
        await pilot.pause()
        if tree.root.children:
            return tree
    raise AssertionError("tree did not load")


async def test_starts_with_welcome_and_tree(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        tree = await wait_for_tree(pilot, app)
        names = {child.data.path.name for child in tree.root.children}
        assert {"main.py", "main.tf", "pkg"} <= names
        assert app.query_one("#welcome").display
        assert app.active_editor is None
        assert app.title == "ProDante-Text Editor"


async def test_double_click_opens_file_single_click_does_not(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        tree = await wait_for_tree(pilot, app)
        line = next(n for n in tree.root.children if n.data.path.name == "main.py").line
        offset = (6, line - tree.scroll_offset.y)
        await pilot.click(FileTree, offset=offset)
        await pilot.pause()
        assert app.active_editor is None
        await pilot.click(FileTree, offset=offset, times=2)
        await pilot.pause()
        editor = app.active_editor
        assert editor is not None and editor.path.name == "main.py"
        assert editor.language == "python"


@pytest.mark.parametrize(
    ("name", "language"),
    [("main.py", "python"), ("main.tf", "terraform"), ("config.yaml", "yaml"), ("data.json", "json")],
)
async def test_language_per_file_type(workspace, name, language):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        editor = await open_file(pilot, app, workspace / name)
        await pilot.pause()
        assert editor.language == language
        assert editor._highlight_query is not None  # tree-sitter highlighting active


async def test_tabs_and_close_tab(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        await open_file(pilot, app, workspace / "main.py")
        await open_file(pilot, app, workspace / "main.tf")
        await open_file(pilot, app, workspace / "main.py")  # re-opening switches, no new tab
        await pilot.pause()
        assert len(app.editors) == 2
        assert app.active_editor.path.name == "main.py"
        await pilot.press("ctrl+w")
        await pilot.pause()
        assert len(app.editors) == 1
        await pilot.press("ctrl+w")
        await pilot.pause()
        assert app.editors == [] and app.query_one("#welcome").display


async def test_edit_marks_dirty_and_save(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        editor = await open_file(pilot, app, workspace / "main.py")
        await pilot.press("X")
        await pilot.pause()
        assert editor.is_dirty
        assert "●" in str(app.tabs.get_tab(app._pane_ids[editor.path]).label)
        await pilot.press("ctrl+s")
        await pilot.pause()
        assert not editor.is_dirty
        assert (workspace / "main.py").read_text().startswith("Xdef hello")
        assert "●" not in str(app.tabs.get_tab(app._pane_ids[editor.path]).label)


async def test_menu_click_and_keyboard_navigation(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        editor = await open_file(pilot, app, workspace / "main.py")
        await pilot.press("Y")
        await pilot.click("#menu-title-file")
        await pilot.pause()
        assert isinstance(app.screen, MenuScreen) and app.screen.menu.id == "file"
        # Right arrow moves to the Edit menu; Escape closes it.
        await pilot.press("right")
        await pilot.pause()
        assert isinstance(app.screen, MenuScreen) and app.screen.menu.id == "edit"
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, MenuScreen)
        # F10 opens File; Enter picks the first item (Save).
        await pilot.press("f10")
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        assert not editor.is_dirty
        assert (workspace / "main.py").read_text().startswith("Ydef")


async def test_menu_items_match_spec():
    from prodante_editor.menus import MENUS

    assert [(m.title, [i.label for i in m.items]) for m in MENUS] == [
        ("File", ["Save", "Save As", "Open Folder", "Exit"]),
        ("Edit", ["Cut", "Copy", "Paste", "Wrap text"]),
        ("Search", ["Find", "Replace", "Find in Files"]),
    ]
    for menu in MENUS:
        for item in menu.items:
            name = item.action.split("(", 1)[0]  # allow "action(args)"
            assert hasattr(ProDanteApp, f"action_{name}"), item.action


async def test_wrap_text_and_sidebar_toggle(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        editor = await open_file(pilot, app, workspace / "main.py")
        assert not editor.soft_wrap
        await app.run_action("toggle_wrap")
        await pilot.pause()
        assert editor.soft_wrap and "Wrap: On" in str(app.query_one("#status-bar").render())
        assert app.query_one("#sidebar").display
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert not app.query_one("#sidebar").display
        await pilot.press("ctrl+b")
        assert app.query_one("#sidebar").display


async def test_cut_copy_paste_via_menu_actions(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        editor = await open_file(pilot, app, workspace / "main.py")
        editor.select_line(0)
        await app.run_action("copy")
        assert app.clipboard == "def hello():"
        await app.run_action("cut")
        assert editor.text == "\n    return 'hello'\n"
        await app.run_action("paste")
        assert editor.text == "def hello():\n    return 'hello'\n"


async def test_find_and_replace(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        editor = await open_file(pilot, app, workspace / "main.py")
        await pilot.press("ctrl+f")
        await pilot.pause()
        bar = app.query_one(FindBar)
        assert bar.display and not bar.replace_mode
        await pilot.press(*"hello", "enter")
        await pilot.pause()
        assert editor.selected_text == "hello"
        assert editor.selection.start == (0, 4)
        await pilot.press("enter")
        await pilot.pause()
        assert editor.selection.start == (1, 12)
        assert "2 of 2" in str(app.query_one("#find-status").render())

        await pilot.press("ctrl+r")
        await pilot.pause()
        assert bar.replace_mode
        app.query_one("#replace-input", Input).value = "bye"
        await pilot.click("#replace-all")
        await pilot.pause()
        assert editor.text == "def bye():\n    return 'bye'\n"
        assert editor.is_dirty
        editor.undo()
        assert editor.text == "def hello():\n    return 'hello'\n"

        await pilot.press("escape")
        await pilot.pause()
        assert not bar.display


async def test_find_in_files_opens_result_at_line(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.press("ctrl+g")
        await pilot.pause()
        assert isinstance(app.screen, FindInFilesScreen)
        app.screen.query_one("#fif-include", Input).value = "*.py"
        app.screen.query_one("#fif-query", Input).focus()
        await pilot.press(*"'hello'", "enter")
        for _ in range(100):  # wait for the background search thread
            await pilot.pause(0.02)
            if "matches in" in str(app.screen.query_one("#fif-status").render()):
                break
        results = app.screen.query_one("#fif-results", OptionList)
        assert results.option_count == 2
        matches = [(m.path.name, m.line_number) for m in app.screen.matches]
        assert matches == [("main.py", 2), ("util.py", 2)]
        results.focus()
        results.highlighted = 1
        await pilot.press("enter")
        await pilot.pause()
        editor = app.active_editor
        assert editor.path.name == "util.py"
        assert editor.cursor_location == (1, 4)


async def test_save_as(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        editor = await open_file(pilot, app, workspace / "main.py")
        await pilot.press("f12")
        await pilot.pause()
        assert isinstance(app.screen, SaveAsScreen)
        app.screen.query_one(Input).value = str(workspace / "copy.tf")
        await pilot.press("enter")
        await pilot.pause()
        assert (workspace / "copy.tf").read_text() == (workspace / "main.py").read_text()
        assert editor.path == workspace / "copy.tf"
        assert editor.language == "terraform"
        assert "copy.tf" in str(app.tabs.get_tab(app._pane_ids[editor.path]).label)


async def test_open_folder(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.press("ctrl+o")
        await pilot.pause()
        assert isinstance(app.screen, OpenFolderScreen)
        app.screen.query_one("#folder-input", Input).value = str(workspace / "nope")
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, OpenFolderScreen)  # invalid path keeps dialog open
        app.screen.query_one("#folder-input", Input).value = str(workspace / "pkg")
        await pilot.press("enter")
        await pilot.pause()
        assert app.root == workspace / "pkg"
        tree = await wait_for_tree(pilot, app)
        assert [c.data.path.name for c in tree.root.children] == ["util.py"]


async def test_exit_prompts_for_unsaved_changes(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        await open_file(pilot, app, workspace / "main.py")
        await pilot.press("Z", "ctrl+q")
        await pilot.pause()
        assert isinstance(app.screen, ConfirmScreen)
        await pilot.click("#cancel")
        await pilot.pause()
        assert app.is_running and not isinstance(app.screen, ConfirmScreen)
        await pilot.press("ctrl+q")
        await pilot.pause()
        await pilot.click("#save")
        await pilot.pause()
    assert (workspace / "main.py").read_text().startswith("Zdef")
    assert app.return_code == 0


async def test_shortcuts_blocked_while_dialog_open(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        await open_file(pilot, app, workspace / "main.py")
        await pilot.press("ctrl+o")
        await pilot.pause()
        await pilot.press("ctrl+g")
        await pilot.pause()
        assert isinstance(app.screen, OpenFolderScreen)
        assert len(app.screen_stack) == 2


async def test_cli_opens_file(workspace):
    app = ProDanteApp(workspace, initial_file=workspace / "main.tf")
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        assert isinstance(app.focused, CodeEditor)
        assert app.active_editor.path.name == "main.tf"


async def test_sidebar_toggle_button(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.click("#sidebar-toggle")
        await pilot.pause()
        assert not app.query_one("#sidebar").display
        await pilot.click("#sidebar-toggle")
        await pilot.pause()
        assert app.query_one("#sidebar").display


async def test_clicking_other_menu_title_switches_menu(workspace):
    app = ProDanteApp(workspace)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.click("#menu-title-file")
        await pilot.pause()
        search_title = app.query_one("#menu-title-search")
        await pilot.click(offset=(search_title.region.x + 1, 0))
        await pilot.pause()
        assert isinstance(app.screen, MenuScreen) and app.screen.menu.id == "search"
        await pilot.click(offset=(60, 20))  # click outside closes
        await pilot.pause()
        assert not isinstance(app.screen, MenuScreen)
