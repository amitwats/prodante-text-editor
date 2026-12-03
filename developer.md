# ProDante-Text Editor — Developer Guide

This guide shows how to extend the editor. Read [design.md](design.md) first for
the architecture.

## Contents

1. [Development setup](#1-development-setup)
2. [Add syntax highlighting for a new file type](#2-add-syntax-highlighting-for-a-new-file-type)
   - [2a. Languages Textual already ships (one-liner)](#2a-languages-textual-already-ships)
   - [2b. Languages that need an extra grammar](#2b-languages-that-need-an-extra-grammar)
   - [2c. Writing and debugging a highlight query](#2c-writing-and-debugging-a-highlight-query)
   - [2d. Changing colours / adding capture names to the theme](#2d-changing-colours--adding-capture-names-to-the-theme)
   - [2e. Overriding a built-in language's query](#2e-overriding-a-built-in-languages-query)
3. [Add a menu item or a whole menu](#3-add-a-menu-item-or-a-whole-menu)
4. [Add or change keyboard shortcuts](#4-add-or-change-keyboard-shortcuts)
5. [Add a dialog that returns a value](#5-add-a-dialog-that-returns-a-value)
6. [Other common changes](#6-other-common-changes)
7. [Testing](#7-testing)
8. [Conventions and checklist](#8-conventions-and-checklist)

---

## 1. Development setup

```bash
uv sync                 # create .venv with runtime + dev dependencies
uv run prodante-editor  # run from source (the package is installed in editable mode)
uv run pytest           # run all tests (about 20 s)
uv add <package>        # add a runtime dependency (updates pyproject.toml + uv.lock)
uv add --dev <package>  # add a dev-only dependency
```

Always add dependencies with `uv add`, and commit `pyproject.toml` and `uv.lock`
together.

Debugging tip: Textual swallows `print()` while the app is running. Use
`self.log(...)` or `self.notify(...)`. If you install
[`textual-dev`](https://textual.textualize.io/guide/devtools/), you can also run
`textual console` in a second terminal.

---

## 2. Add syntax highlighting for a new file type

All language support goes through **`LanguageRegistry`**
(`src/prodante_editor/languages/registry.py`). Each language is described by a
`LanguageSpec`:

```python
@dataclass(frozen=True)
class LanguageSpec:
    name: str                          # id used by TextArea, e.g. "python"
    display_name: str                  # shown in the status bar
    extensions: tuple[str, ...] = ()   # lower-case, with dot: (".py", ".pyi")
    filenames: tuple[str, ...] = ()    # exact names: ("Dockerfile",)
    builtin: bool = False              # True if Textual ships grammar + query
    grammar_loader: Callable[[], Language] | None = None   # for non-builtin
    highlight_query_path: Path | None = None               # for non-builtin
```

Detection rules (`LanguageRegistry.detect`):

1. An exact **filename** match wins (for example `Dockerfile`).
2. Otherwise the **longest matching suffix** wins, so `x.tftest.hcl` matches
   `.tftest.hcl` before `.hcl`. Suffix matching ignores case.
3. If several specs claim the same suffix, the one **registered last** wins.
4. No match means plain text.

Specs are registered in `build_default_registry()` in
`src/prodante_editor/languages/__init__.py`.

### 2a. Languages Textual already ships

Textual 8 includes grammars **and** highlight queries for: `bash`, `css`, `go`,
`html`, `java`, `javascript`, `json`, `markdown`, `python`, `regex`, `rust`,
`sql`, `toml`, `xml`, `yaml`. To check the list for your installed version:

```bash
uv run python -c "from textual.widgets import TextArea; print(sorted(TextArea().available_languages))"
```

For these, adding support only means mapping file names to the language.
Example for **TOML** and **Markdown**:

```python
# src/prodante_editor/languages/builtin.py
TOML = LanguageSpec(
    name="toml",                 # must equal Textual's language name
    display_name="TOML",
    extensions=(".toml",),
    filenames=("Pipfile", "poetry.lock", "Cargo.lock"),
    builtin=True,
)

MARKDOWN = LanguageSpec(
    name="markdown",
    display_name="Markdown",
    extensions=(".md", ".markdown"),
    builtin=True,
)

BUILTIN_SPECS = (PYTHON, JSON, YAML, TOML, MARKDOWN)
```

That's all. `build_default_registry()` already registers everything in
`BUILTIN_SPECS`. Add the new file names to the `test_detect` table in
`tests/test_languages.py`. The existing test `test_builtin_names_exist_in_textual`
then checks that the `name` is one Textual knows.

### 2b. Languages that need an extra grammar

Terraform is the reference example (`languages/terraform.py`). Below are the steps
for **TypeScript**. This recipe has been checked against the current code.

**Step 1: install the grammar.** Most grammars are published on PyPI as
`tree-sitter-<language>`:

```bash
uv add tree-sitter-typescript
```

**Step 2: find the function that returns the grammar.** Packages differ.
Most have `language()`, while some have one function per dialect:

```bash
uv run python -c "import tree_sitter_typescript as m; print([n for n in dir(m) if n.startswith('language')])"
# ['language_tsx', 'language_typescript']
```

**Step 3: write the highlight query** in
`src/prodante_editor/languages/queries/typescript.scm`. A good starting point is
the `queries/highlights.scm` file in the grammar's GitHub repository. Then rename
the capture names to ones the editor theme knows (see 2c and 2d).

```scheme
(comment) @comment
(string) @string
(template_string) @string
(number) @number
[(true) (false)] @boolean
["const" "let" "var" "function" "return" "if" "else" "for" "while"
 "class" "interface" "type" "import" "export" "from" "new"] @keyword
(type_identifier) @type
(predefined_type) @type.builtin
(call_expression function: (identifier) @function.call)
(property_identifier) @variable
["(" ")" "[" "]" "{" "}"] @punctuation.bracket
```

**Step 4: create the spec** in `src/prodante_editor/languages/typescript.py`:

```python
from pathlib import Path
from .registry import LanguageSpec

QUERIES_DIR = Path(__file__).parent / "queries"


def _load_typescript():
    # Import inside the function so start-up stays fast and the grammar is
    # only loaded when a .ts file is opened.
    import tree_sitter_typescript
    from tree_sitter import Language

    return Language(tree_sitter_typescript.language_typescript())


TYPESCRIPT = LanguageSpec(
    name="typescript",                 # any unique name; not a Textual built-in
    display_name="TypeScript",
    extensions=(".ts", ".mts", ".cts"),
    grammar_loader=_load_typescript,
    highlight_query_path=QUERIES_DIR / "typescript.scm",
)
```

**Step 5: register it** in `languages/__init__.py`:

```python
from .typescript import TYPESCRIPT

def build_default_registry() -> LanguageRegistry:
    reg = LanguageRegistry()
    for spec in (*BUILTIN_SPECS, TERRAFORM, TYPESCRIPT):
        reg.register(spec)
    return reg
```

**Step 6: test it.** Add rows to the `test_detect` table, and add a test that
the query compiles. You can copy `test_terraform_query_compiles_and_highlights`.

You don't need to change packaging. The `uv_build` backend includes every file
under `src/prodante_editor/`, including the `.scm` files.

### 2c. Writing and debugging a highlight query

A highlight query is a tree-sitter
[query](https://tree-sitter.github.io/tree-sitter/using-parsers/queries/index.html):
a pattern that matches syntax nodes, followed by an `@capture` name. To write one,
you first need to see the node names in the grammar. This helper prints the
parse tree of a file:

```bash
uv run python - <<'EOF'
from prodante_editor.languages import registry
from tree_sitter import Parser

spec = registry.get("terraform")            # your language name
source = open("example.tf", "rb").read()      # a sample file
tree = Parser(spec.grammar()).parse(source)

def walk(node, depth=0):
    label = node.type if node.is_named else repr(node.type)   # anonymous tokens quoted
    text = f"  {node.text[:30]!r}" if node.child_count == 0 else ""
    print("  " * depth + label + text)
    for child in node.children:
        walk(child, depth + 1)

walk(tree.root_node)
EOF
```

This helper compiles the query and shows what each capture matches:

```bash
uv run python - <<'EOF'
from prodante_editor.languages import registry
from tree_sitter import Parser, Query, QueryCursor

spec = registry.get("terraform")
query = Query(spec.grammar(), spec.highlight_query())   # raises QueryError on mistakes
tree = Parser(spec.grammar()).parse(open("example.tf", "rb").read())
for name, nodes in sorted(QueryCursor(query).captures(tree.root_node).items()):
    print(f"{name:24}", [n.text.decode() for n in nodes][:8])
EOF
```

Tips:

- `QueryError: Invalid node type at row R` means the query uses a node or token
  that doesn't exist in this grammar version. Check the parse tree, or run
  `Language.id_for_node_kind("token", named)`, which returns `None` if it
  doesn't exist.
- Named nodes are written `(name)` and anonymous tokens are written `"="`.
  Fields are written `key: (expression)`.
- Predicates work: `(#any-of? @cap "a" "b")`, `(#eq? @cap "x")`, `(#match? @cap "^re$")`.
- Put general patterns first and specific ones later. See
  `queries/terraform.scm`, where `(string_lit) @string` comes before the more
  specific block-label pattern.
- Only capture names that exist in the editor theme get coloured (see 2d). Any
  others are ignored without an error.

### 2d. Changing colours / adding capture names to the theme

The editor uses Textual's built-in `monokai` theme (`EDITOR_THEME` in
`widgets/code_editor.py`). Other built-in themes are `dracula`, `vscode_dark` and
`github_light`. To change the theme everywhere, change that constant.

To list the capture names that a theme colours:

```bash
uv run python -c "from textual.widgets.text_area import TextAreaTheme as T; print(sorted(T.get_builtin_theme('monokai').syntax_styles))"
```

To colour a capture name the theme doesn't have, such as `@property`, create a
custom theme based on a built-in one and register it on each editor:

```python
# src/prodante_editor/widgets/code_editor.py
from dataclasses import replace
from rich.style import Style
from textual.widgets.text_area import TextAreaTheme

_base = TextAreaTheme.get_builtin_theme("monokai")
PRODANTE_THEME = replace(
    _base,
    name="prodante",
    syntax_styles={**_base.syntax_styles, "property": Style(color="#FD971F")},
)

class CodeEditor(TextArea):
    def __init__(self, ...):
        super().__init__(...)
        self.register_theme(PRODANTE_THEME)   # themes are registered per instance
        self.theme = PRODANTE_THEME.name
        ...
```

### 2e. Overriding a built-in language's query

To change how a built-in language is highlighted (for example Python), make its
spec non-builtin with your own query. Textual's grammar can be reused:

```python
def _load_python():
    import tree_sitter_python
    from tree_sitter import Language
    return Language(tree_sitter_python.language())

PYTHON = LanguageSpec(
    name="python-custom",        # use a new name so Textual's query isn't used
    display_name="Python",
    extensions=(".py", ".pyw", ".pyi"),
    grammar_loader=_load_python,
    highlight_query_path=QUERIES_DIR / "python.scm",
)
```

Textual's own queries are in
`.venv/lib/python3.12/site-packages/textual/tree-sitter/highlights/`, and they
make a good starting point.

---

## 3. Add a menu item or a whole menu

Menus are data in `src/prodante_editor/menus.py`. Each `MenuItem` names an app
action. For example, `action="close_tab"` calls `ProDanteApp.action_close_tab`.

**Example: add "File ▸ Close Tab".**

1. Add the item:

   ```python
   Menu("file", "File", (
       MenuItem("Save", "save", "Ctrl+S"),
       MenuItem("Save As", "save_as", "F12"),
       MenuItem("Open Folder", "open_folder", "Ctrl+O"),
       MenuItem("Close Tab", "close_tab", "Ctrl+W"),   # new
       MenuItem("Exit", "exit_app", "Ctrl+Q"),
   )),
   ```

2. Make sure the action exists on `ProDanteApp`. `close_tab` already does. For a
   new action, add `def action_<name>(self) -> None:` to `app.py`.
3. If the action shouldn't run while a dialog is open, add its name to
   `MAIN_SCREEN_ACTIONS` in `app.py`.
4. Update the `test_menu_items_match_spec` test in `tests/test_app.py`. It checks
   the menu labels, and that every item points to an existing action.

**Toggle items with a check mark.** Pass `toggle="<bool app attribute>"`. *Wrap
text* uses `toggle="wrap_text"`, and `ProDanteApp.open_menu()` passes the current
values to `MenuScreen`. If you add a new toggle attribute, add it to that
`checked` dict in `open_menu()`.

**A whole new menu.** Append `Menu("view", "View", (...))` to `MENUS`. The menu
bar, `←`/`→` navigation and click-to-switch all work automatically. The menu
`id` is used for the title widget's CSS id (`#menu-title-view`) and for
`action_open_menu('view')`.

**Actions with arguments.** `action` is parsed like any Textual action string,
so `MenuItem("Python", "set_language('python')")` calls
`action_set_language("python")`.

---

## 4. Add or change keyboard shortcuts

Bindings are in `ProDanteApp.BINDINGS` (`app.py`):

```python
Binding("ctrl+s", "save", "Save"),                     # shown in the footer
Binding("f12", "save_as", "Save As", show=False),      # hidden from the footer
Binding("ctrl+w", "close_tab", "Close Tab", priority=True),
```

- Also update the `shortcut=` text in `menus.py` and the table in `README.md`.
  Bindings and menu labels are not linked automatically.
- Use `priority=True` only when a focused widget would otherwise take the key.
  For example, `TextArea` uses `ctrl+w`, `ctrl+a`, `ctrl+e`, `ctrl+k`, `ctrl+u`,
  `ctrl+d`, `ctrl+x`, `ctrl+c`, `ctrl+v`, `ctrl+z`, `ctrl+y`, `f6` and `f7`.
- Avoid keys that terminals can't send reliably: `ctrl+h` (sent as Backspace),
  `ctrl+i` (Tab), `ctrl+m` (Enter), `ctrl+[` (Esc), and most `ctrl+shift+…`
  combinations, which only work in terminals with the kitty keyboard protocol.
- To see the key names your terminal sends, run `uv run textual keys` (needs
  `textual-dev`).

---

## 5. Add a dialog that returns a value

Follow the pattern in `screens/dialogs.py`: subclass `ModalScreen` (or the
`_Dialog` helper, which handles Esc), build the UI in `compose()`, and call
`self.dismiss(value)`. From the app, wait for the result inside a worker:

```python
from textual import work

@work(exclusive=True, group="dialog")
async def action_goto_line(self) -> None:
    editor = self._require_editor()
    if editor is None:
        return
    line = await self.push_screen_wait(GotoLineScreen())   # returns int | None
    if line is not None:
        editor.cursor_location = (line - 1, 0)
        editor.scroll_cursor_visible(center=True)
```

Add CSS for the new screen to `app.tcss`. Add the screen's class name to the
`ConfirmScreen, OpenFolderScreen, … { align: center middle; }` rule and reuse the
`.dialog`, `.dialog-title` and `.dialog-buttons` classes.

Long-running work, such as walking a big folder, should run in a
`@work(thread=True)` worker and send results back with `app.call_from_thread`.
`FindInFilesScreen` is an example.

---

## 6. Other common changes

| Change                                   | Where                                               |
|------------------------------------------|-----------------------------------------------------|
| Hide more files/folders in the explorer  | `HIDDEN_NAMES` in `widgets/file_tree.py`            |
| Skip more folders in Find in Files       | `DEFAULT_EXCLUDED_DIRS` in `search.py`              |
| Max file size for Find in Files / opening| `MAX_FILE_SIZE` in `search.py` / `MAX_OPEN_SIZE` in `app.py` |
| Max Find in Files results                | `MAX_RESULTS` in `screens/find_in_files.py`         |
| Explorer width, colours, layout          | `app.tcss` (`#sidebar { width: 32; }` etc.)         |
| Editor options (line numbers, tab key)   | `CodeEditor.__init__` in `widgets/code_editor.py`   |
| Status bar contents                      | `ProDanteApp.update_status()`                       |
| App-wide colour scheme                   | Set `self.theme = "nord"` (or another Textual theme) in `ProDanteApp.on_mount` |
| CLI arguments                            | `main()` in `src/prodante_editor/__init__.py`       |

**Settings that persist** aren't implemented yet. A simple approach is a small
`settings.py` that reads and writes JSON under
`platformdirs.user_config_dir("prodante-editor")`, loaded in
`ProDanteApp.__init__` and saved in the watchers (`watch_wrap_text`, …).

---

## 7. Testing

```bash
uv run pytest                      # everything
uv run pytest tests/test_search.py # one file
uv run pytest -k find_in_files     # by name
```

UI tests use Textual's `Pilot`. Here is the basic pattern:

```python
async def test_something(workspace):            # `workspace` fixture = temp folder with sample files
    app = ProDanteApp(workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        editor = await open_file(pilot, app, workspace / "main.py")   # helper in test_app.py
        await pilot.press("ctrl+f", *"hello", "enter")
        await pilot.pause()
        assert editor.selected_text == "hello"
```

Things to watch out for:

- Call `await pilot.pause()` after actions that post messages or move focus,
  before you assert.
- Don't call `app.workers.wait_for_complete()` with no arguments. It also waits
  for the explorer's loader worker, which never finishes, and for any `@work`
  action that is waiting on a dialog. Poll for a visible change instead (see
  `test_find_in_files_opens_result_at_line`).
- `App.run_action()` is a coroutine. Inside the app, use
  `self.call_later(self.run_action, name)` or call the `action_*` method directly.
  A bare `self.run_action(...)` does nothing.
- To take a screenshot while debugging, call `app.save_screenshot("shot.svg")`
  inside `run_test`.

---

## 8. Conventions and checklist

- Keep UI-independent logic (searching, parsing, file handling) in plain modules
  like `search.py` and unit-test it there.
- Widgets post **messages** and the app coordinates. Widgets shouldn't reach into
  each other with `app.query_one(...)`.
- Put all styling in `app.tcss`, not in inline `styles.*` (positioning the
  drop-down menu is the one exception).
- Type-hint public functions, and use `from __future__ import annotations`.

**Checklist for a new feature**

- [ ] Code + tests (`uv run pytest` passes)
- [ ] Menu entry in `menus.py` and/or binding in `BINDINGS`, if the feature has one
- [ ] `README.md` shortcut table / feature list updated
- [ ] `design.md` updated if the architecture changed
- [ ] Entry added to `progress.md`
