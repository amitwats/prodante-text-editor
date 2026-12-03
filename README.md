# ProDante-Text Editor

A terminal code editor built with [Textual](https://textual.textualize.io/). It has
a menu bar, a folder tree you can show or hide, tabs, syntax highlighting, and
find / replace / find in files.

## Features

- **Menu bar** with **File** (Save, Save As, Open Folder, Exit), **Edit** (Cut,
  Copy, Paste, Wrap text) and **Search** (Find, Replace, Find in Files).
- **Explorer sidebar**: shows the open folder as a tree. Hide or show it with
  `Ctrl+B` or the `☰` button. **Double-click** a file to open it, or select it
  and press `Enter`.
- **Tabs**: each open file gets a tab. Tabs with unsaved changes show `●`.
- **Syntax highlighting** for **Python**, **JSON**, **YAML** and **Terraform/HCL**.
  You can add more languages (see [developer.md](developer.md)).
- **Status bar**: file path, language, cursor line and column, unsaved state and
  wrap state.
- **Unsaved-changes prompts** when you close a tab or exit.

## Requirements

- Python **3.12+**
- [uv](https://docs.astral.sh/uv/) (package and project manager)
- A modern terminal with true colour. For mouse support, use a terminal such as
  Windows Terminal, iTerm2, kitty, WezTerm, GNOME Terminal or Alacritty.

Install uv if you don't have it:

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

## Install

From the project folder:

```bash
uv sync
```

This creates `.venv/` and installs the exact versions pinned in `uv.lock`
(Textual, the tree-sitter grammars and the dev tools).

## Run

```bash
uv run prodante-editor                 # open the current folder
uv run prodante-editor path/to/project # open a folder
uv run prodante-editor path/to/main.tf # open a file (its folder becomes the workspace)
uv run python -m prodante_editor .     # same thing, run as a module
```

To install it as a command you can run from anywhere:

```bash
uv tool install .
prodante-editor ~/code/my-project
```

## Keyboard shortcuts

| Action             | Shortcut          | Menu            |
|--------------------|-------------------|-----------------|
| Open menu bar      | `F10` (then `←`/`→`, `↑`/`↓`, `Enter`, `Esc`) | — |
| Save               | `Ctrl+S`          | File            |
| Save As            | `F12`             | File            |
| Open Folder        | `Ctrl+O`          | File            |
| Exit               | `Ctrl+Q`          | File            |
| Close tab          | `Ctrl+W`          | —               |
| Toggle Explorer    | `Ctrl+B`          | `☰` button      |
| Cut / Copy / Paste | `Ctrl+X` / `Ctrl+C` / `Ctrl+V` | Edit |
| Wrap text (toggle) | `Alt+Z`           | Edit            |
| Find               | `Ctrl+F`          | Search          |
| Replace            | `Ctrl+R`          | Search          |
| Find in Files      | `Ctrl+G`          | Search          |
| Command palette    | `Ctrl+P`          | —               |

Notes:

- Replace uses `Ctrl+R`, not `Ctrl+H`, because most terminals send `Ctrl+H` as Backspace.
- `Ctrl+W` closes the tab. To delete the previous word, use `Ctrl+Backspace` or
  `Alt+Backspace`.
- In the find bar: `Enter` goes to the next match, `↑`/`↓` move between matches,
  `Aa` turns on match case, `.*` turns on regular expressions, and `Esc` closes the bar.
- Paste (`Ctrl+V`) pastes what you last cut or copied inside the editor. To paste
  from your system clipboard, use your terminal's paste shortcut (often
  `Ctrl+Shift+V` or `Cmd+V`).

## Development

```bash
uv sync                   # install, including dev dependencies
uv run pytest             # run the test suite (unit + headless UI tests)
```

More documentation:

- [design.md](design.md): architecture and how the components work together.
- [developer.md](developer.md): how to extend the editor, for example to add
  syntax highlighting for a new language or a new menu item.
- [progress.md](progress.md): development progress log.
