# ProDante-Text Editor — Design

This document describes the architecture of ProDante-Text Editor for developers
working on the code. For step-by-step extension recipes, see
[developer.md](developer.md).

## 1. Goals and non-goals

**Goals**

- A terminal code editor with a menu bar, a toggleable folder tree, tabs and
  syntax highlighting.
- One clear place to add support for a new language.
- Menus and shortcuts that are easy to change.
- Logic that can be tested without a terminal: pure helper modules, plus
  headless UI tests using Textual's `App.run_test()`.

**Non-goals (for now)**

- LSP features such as completion, diagnostics or go-to-definition.
- Saving settings between sessions.
- Watching files for changes made outside the editor.
- Creating new or untitled files. Use Save As on an open file to write a new file.

## 2. Technology

| Concern              | Choice                                                    |
|----------------------|-----------------------------------------------------------|
| UI framework         | [Textual](https://textual.textualize.io/) 8.x             |
| Editing widget       | `textual.widgets.TextArea` (undo/redo, selection, clipboard) |
| Syntax highlighting  | tree-sitter, using `textual[syntax]` grammars + `tree-sitter-hcl` |
| Packaging            | `uv` + `uv_build` backend, `src/` layout                  |
| Tests                | `pytest` + `pytest-asyncio` + Textual `Pilot`             |

## 3. Source layout

```
src/prodante_editor/
├── __init__.py            # main(): CLI parsing, creates and runs ProDanteApp
├── __main__.py            # `python -m prodante_editor`
├── app.py                 # ProDanteApp: layout, actions, bindings, coordination
├── app.tcss               # All styling (Textual CSS)
├── menus.py               # Menu bar definition as data (Menu, MenuItem)
├── search.py              # Pure search helpers (find, replace, find-in-files)
├── languages/
│   ├── __init__.py        # build_default_registry() and the shared `registry`
│   ├── registry.py        # LanguageSpec + LanguageRegistry
│   ├── builtin.py         # Python, JSON, YAML (grammars shipped by Textual)
│   ├── terraform.py       # Terraform/HCL spec (grammar from tree-sitter-hcl)
│   └── queries/
│       └── terraform.scm  # tree-sitter highlight query for HCL
├── widgets/
│   ├── menu_bar.py        # MenuBar, MenuTitle, SidebarToggle (☰)
│   ├── file_tree.py       # FileTree (DirectoryTree; double-click/Enter opens)
│   ├── code_editor.py     # CodeEditor (TextArea bound to a file; find/replace)
│   └── find_bar.py        # FindBar (find/replace input; posts messages)
└── screens/
    ├── menu_screen.py     # MenuScreen: dropdown shown as a transparent modal
    ├── dialogs.py         # ConfirmScreen, OpenFolderScreen, SaveAsScreen
    └── find_in_files.py   # FindInFilesScreen (search runs in a background thread)
tests/
├── test_languages.py      # registry, detection, the HCL query
├── test_search.py         # pure search helpers
└── test_app.py            # headless end-to-end UI tests
```

## 4. Screen layout

```
┌──────────────────────────────────────────────────────────────────────────┐
│ ☰  File  Edit  Search                              ProDante-Text Editor  │ MenuBar (dock top)
├──────────────────────┬───────────────────────────────────────────────────┤
│ EXPLORER: project    │ main.py ● │ main.tf │ config.yaml                 │ TabbedContent tabs
│ 📂 project           ├───────────────────────────────────────────────────┤
│ ├── 📁 infra         │  1  import json                                   │
│ ├── 📄 main.py       │  2  ...                                           │ CodeEditor (one per tab)
│ └── 📄 config.yaml   │                                                   │
│  #sidebar (FileTree) ├───────────────────────────────────────────────────┤
│                      │ [find…] Aa .* ↑ ↓  1 of 3  ✕                      │ FindBar (hidden by default)
│                      │ [replace…]  Replace  Replace All                  │
├──────────────────────┴───────────────────────────────────────────────────┤
│ main.py │ Python │ Ln 1, Col 1 │ ● Modified │ Wrap: Off                  │ #status-bar
│ ^s Save  ^o Open Folder  ^w Close Tab  ^b Explorer  ^f Find  F10 Menu    │ Footer
└──────────────────────────────────────────────────────────────────────────┘
```

If no tab is open, a `#welcome` message replaces the `TabbedContent`.

## 5. Components

### 5.1 `ProDanteApp` (app.py): coordinator

The app owns the layout and all **actions** (`action_save`, `action_find`, and so
on). The widgets themselves don't know about each other. They post **messages**,
and the app reacts to them. Main state:

| State           | Type                 | Purpose                                  |
|-----------------|----------------------|------------------------------------------|
| `root`          | `Path`               | Folder shown in the explorer             |
| `_pane_ids`     | `dict[Path, str]`    | Open file → `TabPane` id (`tab-N`)       |
| `wrap_text`     | `reactive[bool]`     | Soft wrap for every editor               |
| `show_sidebar`  | `reactive[bool]`     | Whether the explorer is visible          |

`check_action()` turns off main-screen actions while a modal (menu or dialog) is
open. This stops `Ctrl+G` from opening Find in Files on top of Open Folder, for
example.

Actions that need to wait for a dialog's answer (Save As, Open Folder, Exit,
Close Tab, Find in Files) are `@work` coroutines that
`await self.push_screen_wait(...)`. Each one reads as a straight line of code
with no nested callbacks.

### 5.2 Menu system (menus.py, widgets/menu_bar.py, screens/menu_screen.py)

- `menus.py` holds the menu tree as **data**: `Menu(id, title, items)` and
  `MenuItem(label, action, shortcut, toggle)`. `action` is the name of an app
  action. `toggle` names a boolean app attribute, and the menu shows `✓` next
  to the item when it is true (this is how *Wrap text* shows its state).
- `MenuBar` draws one `MenuTitle` per menu. When you click a title, it posts
  `MenuBar.MenuRequested(menu)`.
- `ProDanteApp.open_menu()` pushes a `MenuScreen` at the title's x-position.
  `MenuScreen` is a **transparent `ModalScreen`** that contains an `OptionList`.
  Because it is a modal screen, focus is trapped, `Esc` closes it, and clicking
  outside dismisses it without extra code.
- `MenuScreen` returns a `MenuResult`:
  - `action`: run this app action.
  - `move=±1`: `←`/`→` was pressed, so open the neighbouring menu.
  - `click_x`: the menu bar was clicked, so open the menu under that column.
- The app runs the chosen action with `call_later(run_action, …)`. By then the
  menu screen has already been popped, so `check_action()` allows the action.

### 5.3 Explorer (widgets/file_tree.py)

`FileTree` subclasses Textual's `DirectoryTree`, which loads folder contents
lazily in a worker.

- **Single click** keeps the default behaviour: it moves the cursor and
  expands or collapses folders.
- **Double click** is detected with `events.Click.chain == 2`. The clicked row
  comes from `event.style.meta["line"]`, so this doesn't depend on the order
  in which click handlers run.
- **Enter** is rebound to `open_cursor`. On a folder it toggles the folder. On
  a file it opens the file.
- Opening posts `FileTree.OpenFile(path)`, which the app handles with
  `open_file()`.
- `filter_paths()` hides noise such as `.git` and `__pycache__`.

Changing folders sets `FileTree.path`, and the tree reloads itself.

### 5.4 Tabs and editors (widgets/code_editor.py)

Each open file is a `TabPane(id="tab-N")` that contains one `CodeEditor`.

`CodeEditor(TextArea)` adds:

- `path`, `saved_text` and `is_dirty` (`text != saved_text`).
- `save(path=None)`: writes UTF-8 with `newline=""`, so the original line
  endings (LF or CRLF, which `TextArea` detects) are kept. When saving to a new
  path, the editor picks the language again from the new file name.
- Language set-up through the `LanguageRegistry` (see §6).
- Find/replace helpers: `find_next`, `replace_current` and
  `replace_all_matches`. They convert between string offsets and
  `(row, col)` locations with `Document.get_index_from_location` /
  `get_location_from_index`, which handle CRLF documents correctly.
  *Replace All* uses `TextArea.replace()`, not `load_text()`, so it can be undone.

`open_file()` reuses the existing tab if the file is already open. It refuses
files that are binary, not UTF-8, or larger than 10 MB. Focus is moved with
`call_after_refresh(self._focus_active_editor)`, not `editor.focus()`, because
focus requests are queued. If two files are opened quickly, a queued focus for
the earlier editor would make `TabbedContent` switch back to that tab.

Tab labels show `name ●` when the file has unsaved changes. They are updated on
`TextArea.Changed`.

### 5.5 Find / Replace (widgets/find_bar.py)

`FindBar` sits at the bottom of the editor area. It only collects input. It
compiles the pattern with `search.compile_pattern` (literal or regex, match case
or not) and posts `FindBar.Find` or `FindBar.Replace`. The app applies these to
the **active** editor and writes "n of m" back with `set_status()`. Because of
this split, the bar never holds a reference to an editor.

### 5.6 Find in Files (screens/find_in_files.py, search.py)

`FindInFilesScreen` runs `search.search_files()` in a **thread worker**
(`@work(thread=True, exclusive=True)`) so the UI stays responsive. A new search
cancels the one still running. Results are posted back with
`app.call_from_thread`. When you pick a result, the screen is dismissed with a
`FileMatch`, and the app opens that file at the matching line and column.

`search.py` contains no UI code:

- `iter_files()` skips folders such as `.git`, `.venv`, `node_modules` and
  `.terraform`, and supports include globs (`*.py, *.tf`).
- `read_text_file()` skips files over 2 MB, binary files (files with a NUL byte)
  and files that aren't valid UTF-8.
- Results are capped (default 1000).

### 5.7 Dialogs (screens/dialogs.py)

- `ConfirmScreen(title, message, buttons)` returns the id of the button pressed.
  The app uses it for unsaved changes (Save / Don't Save / Cancel) and for
  confirming an overwrite.
- `OpenFolderScreen` has a path input and a tree that shows only folders, with
  a *Parent* button to go up. It checks the path and returns a `Path`.
- `SaveAsScreen` checks that the parent folder exists and that the target isn't
  a folder. The app then confirms before overwriting an existing file, and
  refuses a path that is already open in another tab.

## 6. Syntax highlighting architecture

```
             ┌───────────────────────── LanguageRegistry ──────────────────────────┐
path ──────► │ detect(path): exact filename → longest matching suffix → None      │
             │   e.g. "x.tftest.hcl" matches ".tftest.hcl" before ".hcl"           │
             └──────────────┬──────────────────────────────────────────────────────┘
                            │ LanguageSpec | None
                            ▼
             apply(text_area, spec)
               ├─ spec is None   → text_area.language = None   (plain text)
               ├─ spec.builtin   → text_area.language = spec.name
               └─ otherwise      → text_area.register_language(name,
                                        spec.grammar(), spec.highlight_query())
                                   text_area.language = spec.name
```

- **`LanguageSpec`** (frozen dataclass): `name`, `display_name`, `extensions`,
  `filenames`, `builtin`, `grammar_loader`, `highlight_query_path`. A spec that
  isn't built in must provide both a grammar loader and a query, and this is
  checked when the spec is created. The grammar and query are loaded **lazily**
  and **cached** on the spec, so start-up doesn't pay for grammars you never use.
- **Built-in vs custom.** Textual ships grammars *and* highlight queries for
  `python`, `json`, `yaml`, `toml`, `markdown`, `bash`, `go`, `rust` and others.
  For those, a spec only maps file names to the name Textual already knows.
  Terraform is not built in. Its grammar comes from the `tree-sitter-hcl` wheel,
  and its highlight query is our own `queries/terraform.scm`.
- **Registration is per `TextArea`.** `TextArea.register_language` only affects
  the instance it is called on, so `apply()` registers the language on every new
  editor (the grammar object itself is shared through the spec's cache).
- **Capture names → colours.** A highlight query tags syntax nodes with capture
  names (`@keyword`, `@string`, …). The editor theme (`monokai`, set in
  `code_editor.EDITOR_THEME`) maps those names to styles. Only names that exist in
  Textual's `TextAreaTheme.syntax_styles` get coloured. Useful ones include
  `comment, string, number, boolean, keyword, function, function.call, type,
  type.builtin, variable, variable.builtin, operator, punctuation.bracket,
  punctuation.delimiter, punctuation.special, constant.builtin, yaml.field,
  json.label`.

## 7. Key bindings

Bindings are declared in `ProDanteApp.BINDINGS`. The shortcut text shown in the
menus comes from `menus.py`, so keep the two in sync. Points worth knowing:

- `ctrl+w` (close tab) is a **priority** binding, because `TextArea` normally
  uses it to delete the previous word.
- `ctrl+q` is a priority binding, so the exit flow (with its unsaved-changes
  prompt) always runs.
- `ctrl+h` is not used, because terminals send it as Backspace. Replace is
  `ctrl+r`.
- Cut, copy and paste go to whichever `TextArea` or `Input` has focus, or to the
  active editor otherwise. Paste uses Textual's in-app clipboard. Copy also
  sends the text to the system clipboard where the terminal supports OSC 52.

## 8. Message flow examples

**Double-click a file**

```
FileTree.on_click(chain=2) ─► FileTree.OpenFile(path) ─► ProDanteApp.open_file()
  └─ new CodeEditor(path, text) ─► registry.detect + apply ─► TabbedContent.add_pane
```

**Edit ▸ Wrap text**

```
MenuTitle click ─► MenuBar.MenuRequested ─► push MenuScreen ─► OptionSelected
  ─► dismiss(MenuResult(action="toggle_wrap")) ─► app.run_action
  ─► wrap_text = True ─► watch_wrap_text sets soft_wrap on every CodeEditor
```

**Exit with unsaved changes**

```
ctrl+q ─► action_exit_app (@work) ─► await ConfirmScreen
  ├─ "save"    → save every unsaved editor (stop if any save fails) → exit()
  ├─ "discard" → exit()
  └─ "cancel"/Esc → stay
```

## 9. Error handling

- I/O errors on save are shown with `notify(severity="error")`, and the buffer
  stays marked as unsaved.
- Files that can't be opened (binary, not UTF-8, too large, unreadable) show a
  notification. No tab is created.
- An invalid regular expression shows `Bad regex: …` in the find bar or the Find
  in Files status line. Nothing is searched.

## 10. Testing strategy

- **Unit tests**: `search.py` (matching, wrap-around, literal vs regex replace,
  file walking and skipping) and `languages` (detection table, the HCL query
  compiles and produces the expected captures, validation).
- **Headless UI tests** (`tests/test_app.py`) drive the real app with `Pilot`:
  double-click to open, highlighting per file type, tabs and closing tabs,
  unsaved marker and save, menu mouse and keyboard navigation, wrap and sidebar
  toggles, the clipboard, find/replace with undo, Find in Files, Save As,
  Open Folder, the exit prompt, and shortcuts being blocked under dialogs.

Run everything with `uv run pytest`.
