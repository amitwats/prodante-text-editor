# ProDante-Text Editor: Development Progress

This log tracks development progress. Newest entries are at the bottom of the log.

## Status legend
- [x] done
- [~] in progress
- [ ] not started

## Milestones

### 1. Project setup
- [x] Set up the project with `uv init --package` (Python 3.12, `uv_build` backend)
- [x] Added dependencies: `textual[syntax]` (TextArea and tree-sitter grammars) and `tree-sitter-hcl` (Terraform)
- [x] Added dev dependencies: `pytest`, `pytest-asyncio`
- [x] Checked the APIs against the installed Textual 8.2.8 (`TextArea.register_language`, `Click.chain`, `DirectoryTree`)

### 2. Language and syntax-highlighting layer
- [x] `LanguageSpec` + `LanguageRegistry`: detects the language by exact filename, then by the longest matching suffix, and applies it to an editor
- [x] Built-in languages: Python, JSON, YAML
- [x] Terraform/HCL: our own tree-sitter highlight query (`languages/queries/terraform.scm`)
- [x] Grammars and queries load lazily and are cached

### 3. UI
- [x] Menu bar (☰, File, Edit, Search) with drop-down menus defined as data; mouse and keyboard (F10, ←/→, Esc) both work
- [x] Explorer sidebar with the folder tree; show/hide with Ctrl+B or ☰; double-click (or Enter) opens a file
- [x] Tabbed editor area; tabs show ● for unsaved changes; Ctrl+W closes a tab
- [x] Status bar: file, language, cursor line/column, unsaved state, wrap state
- [x] Welcome message when no file is open

### 4. Features
- [x] File: Save, Save As (asks before overwriting), Open Folder (type a path or browse), Exit (asks about unsaved changes)
- [x] Edit: Cut, Copy, Paste, Wrap text (check mark shows when on)
- [x] Search: Find (match case, regex, next/previous, "n of m"), Replace (one or all, can be undone), Find in Files (runs in a background thread, file-type filter, opens the result at its line)
- [x] Original line endings are kept when saving (LF or CRLF)

### 5. Quality
- [x] 50 automated tests: unit tests for search and languages, plus headless UI tests driven by `Pilot`
- [x] Checked the layout with rendered screenshots
- [x] Checked start-up and Ctrl+Q exit in a real pseudo-terminal

### 6. Documentation
- [x] README.md: install and run
- [x] design.md: architecture for developers
- [x] developer.md: how to extend the editor (new languages, highlight queries, themes, menus, shortcuts, dialogs, tests)

## Log
- 2026-12-03: Set up the project, installed dependencies and explored the Textual APIs.
- 2026-12-03: Chose keyboard shortcuts. Replace uses `ctrl+r`, not `ctrl+h`, because most
  terminals send `ctrl+h` as Backspace.
- 2026-12-03: Built the language registry. Wrote the Terraform highlight query and checked it
  against the `tree-sitter-hcl` parse trees. The grammar has no `"..."` token; it uses `(ellipsis)`.
- 2026-12-03: Built the search module, the menu system (a transparent modal screen holds the
  drop-down), the explorer (double-click detected with `Click.chain == 2`), the tabbed editors,
  the find bar, and the dialogs (Open Folder, Save As, Confirm, Find in Files).
- 2026-12-03: Fixed a bug where tabs switched back on their own. `editor.focus()` is queued, so a
  queued focus from an earlier open could reactivate that file's tab. Focus now goes to the
  active editor after the next refresh.
- 2026-12-03: Fixed menu selections doing nothing. `App.run_action()` is a coroutine and was called
  without being awaited. It now runs through `call_later(self.run_action, ...)`.
- 2026-12-03: Added the ☰ explorer toggle to the menu bar. Hid Replace and Find in Files from the
  footer, which was crowded on narrow terminals; both are still in the Search menu.
- 2026-12-03: Wrote README.md, design.md and developer.md. Checked the developer.md "add a
  language" recipe (TypeScript grammar, query and custom theme) end to end in a throwaway script.
- 2026-12-03: All 50 tests pass.

## Possible next steps
- Save settings between sessions (wrap, sidebar width, last folder)
- File > New File / New Folder, and rename/delete from the explorer
- Notice when a file changes on disk
- More languages (TOML and Markdown are one-line additions; see developer.md §2a)
- Resizable sidebar
