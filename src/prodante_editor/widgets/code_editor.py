"""A TextArea bound to a file on disk, with find/replace helpers."""

from __future__ import annotations

import re
from pathlib import Path

from textual.widgets import TextArea
from textual.widgets.text_area import Selection

from .. import search
from ..languages import LanguageRegistry, LanguageSpec, registry as default_registry

EDITOR_THEME = "monokai"


class CodeEditor(TextArea):
    """Editor for a single file. One instance lives in each tab."""

    def __init__(
        self,
        path: Path,
        text: str,
        *,
        soft_wrap: bool = False,
        languages: LanguageRegistry | None = None,
        **kwargs,
    ) -> None:
        super().__init__(
            text,
            language=None,
            theme=EDITOR_THEME,
            soft_wrap=soft_wrap,
            tab_behavior="indent",
            show_line_numbers=True,
            **kwargs,
        )
        self.path = path
        self.saved_text = text
        self.languages = languages or default_registry
        self.language_spec: LanguageSpec | None = None
        self.set_language_for_path(path)

    # ------------------------------------------------------------------ files
    def set_language_for_path(self, path: Path) -> None:
        self.language_spec = self.languages.detect(path)
        self.languages.apply(self, self.language_spec)

    @property
    def language_display_name(self) -> str:
        return self.language_spec.display_name if self.language_spec else "Plain Text"

    @property
    def is_dirty(self) -> bool:
        return self.text != self.saved_text

    def save(self, path: Path | None = None) -> None:
        """Write the buffer to ``path`` (default: the current path)."""
        target = path or self.path
        # newline="" keeps the document's own line endings untouched.
        target.write_text(self.text, encoding="utf-8", newline="")
        self.saved_text = self.text
        if target != self.path:
            self.path = target
            self.set_language_for_path(target)

    # ------------------------------------------------------- find / replace
    def _offset(self, location: tuple[int, int]) -> int:
        return self.document.get_index_from_location(location)

    def _select_span(self, span: tuple[int, int]) -> None:
        start = self.document.get_location_from_index(span[0])
        end = self.document.get_location_from_index(span[1])
        self.selection = Selection(start, end)
        self.scroll_cursor_visible(center=True)

    def count_matches(self, pattern: re.Pattern[str]) -> int:
        return len(search.find_spans(self.text, pattern))

    def find_next(
        self, pattern: re.Pattern[str], *, backwards: bool = False
    ) -> tuple[int, int] | None:
        """Select the next match. Returns ``(match_number, total)`` or ``None``."""
        spans = search.find_spans(self.text, pattern)
        start, end = sorted((self.selection.start, self.selection.end))
        offset = self._offset(start) if backwards else self._offset(end)
        span = search.next_span(spans, offset, backwards=backwards)
        if span is None:
            return None
        self._select_span(span)
        return spans.index(span) + 1, len(spans)

    def replace_current(
        self, pattern: re.Pattern[str], replacement: str, *, regex: bool = False
    ) -> tuple[int, int] | None:
        """Replace the selected match (if any) then select the next one."""
        start, end = sorted((self.selection.start, self.selection.end))
        match = pattern.fullmatch(self.selected_text) if start != end else None
        if match:
            new = match.expand(replacement) if regex else replacement
            result = self.replace(new, start, end)
            self.selection = Selection.cursor(result.end_location)
        return self.find_next(pattern)

    def replace_all_matches(
        self, pattern: re.Pattern[str], replacement: str, *, regex: bool = False
    ) -> int:
        new_text, count = search.replace_all(self.text, pattern, replacement, regex=regex)
        if count:
            cursor = self.cursor_location
            # replace() (rather than load_text()) keeps the change undoable.
            self.replace(new_text, (0, 0), self.document.end)
            row = min(cursor[0], self.document.line_count - 1)
            col = min(cursor[1], len(self.document.get_line(row)))
            self.selection = Selection.cursor((row, col))
        return count
