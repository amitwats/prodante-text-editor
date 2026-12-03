"""Find in Files: search every text file under the open folder."""

from __future__ import annotations

import re
from pathlib import Path

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Input, Label, OptionList
from textual.widgets.option_list import Option
from textual.worker import get_current_worker

from .. import search

MAX_RESULTS = 1000


class FindInFilesScreen(ModalScreen[search.FileMatch | None]):
    """Returns the chosen :class:`~prodante_editor.search.FileMatch` or ``None``."""

    BINDINGS = [Binding("escape", "cancel", "Close", show=False)]

    def __init__(self, root: Path, initial: str = "") -> None:
        super().__init__()
        self.root = root
        self.initial = initial
        self.matches: list[search.FileMatch] = []

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog dialog-large", id="fif-dialog"):
            yield Label(f"Find in Files — {self.root}", classes="dialog-title")
            with Horizontal(classes="dialog-toolbar"):
                yield Input(self.initial, placeholder="Search text", id="fif-query")
                yield Checkbox("Aa", id="fif-case", tooltip="Match case")
                yield Checkbox(".*", id="fif-regex", tooltip="Regular expression")
            yield Input(placeholder="Files to include, e.g. *.py, *.tf (optional)", id="fif-include")
            yield Label("Type a search and press Enter.", id="fif-status")
            yield OptionList(id="fif-results")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Search", id="fif-search", variant="primary")
                yield Button("Close", id="fif-close")

    def on_mount(self) -> None:
        self.query_one("#fif-query", Input).focus()

    def action_cancel(self) -> None:
        self.dismiss(None)

    @on(Button.Pressed, "#fif-close")
    def _on_close(self) -> None:
        self.dismiss(None)

    @on(Input.Submitted)
    @on(Button.Pressed, "#fif-search")
    def _on_search(self) -> None:
        query = self.query_one("#fif-query", Input).value
        status = self.query_one("#fif-status", Label)
        if not query:
            status.update("Type a search and press Enter.")
            return
        try:
            pattern = search.compile_pattern(
                query,
                case_sensitive=self.query_one("#fif-case", Checkbox).value,
                regex=self.query_one("#fif-regex", Checkbox).value,
            )
        except re.error as exc:
            status.update(f"Bad regex: {exc.msg}")
            return
        status.update("Searching…")
        self.query_one("#fif-results", OptionList).clear_options()
        self.run_search(pattern, self.query_one("#fif-include", Input).value)

    @work(thread=True, exclusive=True, group="find-in-files")
    def run_search(self, pattern: re.Pattern[str], include: str) -> None:
        worker = get_current_worker()
        matches = []
        for match in search.search_files(self.root, pattern, include=include, max_results=MAX_RESULTS):
            if worker.is_cancelled:
                return
            matches.append(match)
        if not worker.is_cancelled:
            self.app.call_from_thread(self._show_results, matches)

    def _show_results(self, matches: list[search.FileMatch]) -> None:
        self.matches = matches
        results = self.query_one("#fif-results", OptionList)
        options = []
        for index, match in enumerate(matches):
            try:
                rel = match.path.relative_to(self.root)
            except ValueError:
                rel = match.path
            prompt = Text()
            prompt.append(f"{rel}", style="bold")
            prompt.append(f":{match.line_number}  ", style="dim")
            prompt.append(match.line_text.strip()[:200])
            options.append(Option(prompt, id=str(index)))
        results.add_options(options)
        files = len({m.path for m in matches})
        capped = " (limit reached)" if len(matches) >= MAX_RESULTS else ""
        self.query_one("#fif-status", Label).update(
            f"{len(matches)} matches in {files} files{capped}. Select a result to open it."
            if matches else "No matches."
        )
        if matches:
            results.highlighted = 0

    @on(OptionList.OptionSelected, "#fif-results")
    def _on_result(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(self.matches[int(event.option.id)])
