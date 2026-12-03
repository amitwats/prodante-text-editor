"""UI-independent search helpers used by Find, Replace and Find in Files."""

from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

# Directories that are almost never interesting to search.
DEFAULT_EXCLUDED_DIRS = frozenset(
    {".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__",
     ".mypy_cache", ".pytest_cache", ".ruff_cache", ".terraform", ".tox", "dist", "build"}
)
MAX_FILE_SIZE = 2 * 1024 * 1024  # bytes; larger files are skipped by Find in Files


def compile_pattern(query: str, *, case_sensitive: bool = False, regex: bool = False) -> re.Pattern[str]:
    """Build a regex for ``query``. Raises ``re.error`` for an invalid regex."""
    flags = 0 if case_sensitive else re.IGNORECASE
    return re.compile(query if regex else re.escape(query), flags)


def find_spans(text: str, pattern: re.Pattern[str]) -> list[tuple[int, int]]:
    """Return ``(start, end)`` character offsets of every non-empty match."""
    return [m.span() for m in pattern.finditer(text) if m.end() > m.start()]


def next_span(
    spans: list[tuple[int, int]], offset: int, *, backwards: bool = False
) -> tuple[int, int] | None:
    """Pick the match after (or before) ``offset``, wrapping around the document."""
    if not spans:
        return None
    if backwards:
        for span in reversed(spans):
            if span[0] < offset:
                return span
        return spans[-1]
    for span in spans:
        if span[0] >= offset:
            return span
    return spans[0]


def replace_all(text: str, pattern: re.Pattern[str], replacement: str, *, regex: bool = False) -> tuple[str, int]:
    """Replace every match. Returns ``(new_text, count)``.

    When ``regex`` is false the replacement is literal (no ``\\1`` expansion).
    """
    repl = replacement if regex else (lambda _m: replacement)
    return pattern.subn(repl, text)


@dataclass(frozen=True)
class FileMatch:
    path: Path
    line_number: int  # 1-based
    column: int  # 0-based
    line_text: str


def iter_files(root: Path, *, include: str = "", excluded_dirs=DEFAULT_EXCLUDED_DIRS) -> Iterator[Path]:
    """Yield files under ``root``, skipping excluded directories.

    ``include`` is a comma separated list of glob patterns matched against the
    file name (``"*.py, *.tf"``); empty means every file.
    """
    globs = [g.strip() for g in include.split(",") if g.strip()]
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in excluded_dirs)
        for name in sorted(filenames):
            if globs and not any(fnmatch.fnmatch(name, g) for g in globs):
                continue
            yield Path(dirpath) / name


def read_text_file(path: Path, max_size: int = MAX_FILE_SIZE) -> str | None:
    """Return file contents, or ``None`` if the file is too big, binary or unreadable."""
    try:
        if path.stat().st_size > max_size:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:8192]:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def search_files(
    root: Path,
    pattern: re.Pattern[str],
    *,
    include: str = "",
    max_results: int = 1000,
) -> Iterator[FileMatch]:
    """Yield matches for ``pattern`` in text files under ``root`` (line by line)."""
    found = 0
    for path in iter_files(root, include=include):
        text = read_text_file(path)
        if text is None:
            continue
        for line_number, line in enumerate(text.splitlines(), start=1):
            match = pattern.search(line)
            if match:
                yield FileMatch(path, line_number, match.start(), line)
                found += 1
                if found >= max_results:
                    return
