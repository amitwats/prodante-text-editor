"""Find / Replace bar shown at the bottom of the editor area.

The bar only collects input and posts messages; the app applies them to the
active :class:`~prodante_editor.widgets.code_editor.CodeEditor`.
"""

from __future__ import annotations

import re

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.reactive import reactive
from textual.widgets import Button, Checkbox, Input, Label

from .. import search


class FindBar(Vertical):
    BINDINGS = [Binding("escape", "close", "Close find", show=False)]

    replace_mode: reactive[bool] = reactive(False)

    class Find(Message):
        def __init__(self, pattern: re.Pattern[str], backwards: bool = False) -> None:
            super().__init__()
            self.pattern = pattern
            self.backwards = backwards

    class Replace(Message):
        def __init__(self, pattern: re.Pattern[str], replacement: str, regex: bool, all: bool) -> None:
            super().__init__()
            self.pattern = pattern
            self.replacement = replacement
            self.regex = regex
            self.all = all

    class Closed(Message):
        pass

    def compose(self) -> ComposeResult:
        with Horizontal(id="find-row"):
            yield Input(placeholder="Find", compact=True, id="find-input")
            yield Checkbox("Aa", compact=True, id="find-case", tooltip="Match case")
            yield Checkbox(".*", compact=True, id="find-regex", tooltip="Regular expression")
            yield Button("↑", compact=True, id="find-prev", tooltip="Previous match")
            yield Button("↓", compact=True, id="find-next", tooltip="Next match (Enter)")
            yield Label("", id="find-status")
            yield Button("✕", compact=True, id="find-close", tooltip="Close (Esc)")
        with Horizontal(id="replace-row"):
            yield Input(placeholder="Replace", compact=True, id="replace-input")
            yield Button("Replace", compact=True, id="replace-one")
            yield Button("Replace All", compact=True, id="replace-all")

    def watch_replace_mode(self, replace_mode: bool) -> None:
        self.query_one("#replace-row").display = replace_mode

    # ----------------------------------------------------------------- API
    def open(self, *, replace: bool, initial: str = "") -> None:
        self.replace_mode = replace
        self.display = True
        find_input = self.query_one("#find-input", Input)
        if initial and "\n" not in initial:
            find_input.value = initial
        if replace and find_input.value:
            self.query_one("#replace-input", Input).focus()
        else:
            find_input.focus()

    def set_status(self, text: str) -> None:
        self.query_one("#find-status", Label).update(text)

    def compiled_pattern(self) -> re.Pattern[str] | None:
        query = self.query_one("#find-input", Input).value
        if not query:
            self.set_status("")
            return None
        try:
            return search.compile_pattern(
                query,
                case_sensitive=self.query_one("#find-case", Checkbox).value,
                regex=self.is_regex,
            )
        except re.error as exc:
            self.set_status(f"Bad regex: {exc.msg}")
            return None

    @property
    def is_regex(self) -> bool:
        return self.query_one("#find-regex", Checkbox).value

    # ------------------------------------------------------------- events
    def _find(self, backwards: bool = False) -> None:
        if (pattern := self.compiled_pattern()) is not None:
            self.post_message(self.Find(pattern, backwards))

    def _replace(self, all: bool) -> None:
        if (pattern := self.compiled_pattern()) is not None:
            replacement = self.query_one("#replace-input", Input).value
            self.post_message(self.Replace(pattern, replacement, self.is_regex, all))

    @on(Input.Submitted, "#find-input")
    def _on_find_submitted(self) -> None:
        self._find()

    @on(Input.Submitted, "#replace-input")
    def _on_replace_submitted(self) -> None:
        self._replace(all=False)

    @on(Button.Pressed, "#find-next")
    def _on_next(self) -> None:
        self._find()

    @on(Button.Pressed, "#find-prev")
    def _on_prev(self) -> None:
        self._find(backwards=True)

    @on(Button.Pressed, "#replace-one")
    def _on_replace_one(self) -> None:
        self._replace(all=False)

    @on(Button.Pressed, "#replace-all")
    def _on_replace_all(self) -> None:
        self._replace(all=True)

    @on(Button.Pressed, "#find-close")
    def action_close(self) -> None:
        self.display = False
        self.post_message(self.Closed())
