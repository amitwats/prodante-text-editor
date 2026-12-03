"""Language registry: maps files to syntax-highlighting languages.

The registry is the single extension point for syntax highlighting. Each
supported language is described by a :class:`LanguageSpec`. To support a new
file type, build a spec and call :meth:`LanguageRegistry.register` (see
``developer.md``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from textual.widgets import TextArea
    from tree_sitter import Language


@dataclass(frozen=True)
class LanguageSpec:
    """Describes one language the editor can highlight.

    Attributes:
        name: Identifier used by Textual's ``TextArea`` (e.g. ``"python"``).
            For a built-in language it must match Textual's own name.
        display_name: Human friendly name shown in the status bar.
        extensions: File suffixes, lower-case and including the dot (``".py"``).
        filenames: Exact file names that map to this language (``"Dockerfile"``).
        builtin: ``True`` if Textual already ships the grammar *and* the highlight
            query, so nothing needs to be registered on the editor.
        grammar_loader: For non built-in languages, a zero-argument callable
            returning the tree-sitter ``Language``. It is called lazily, once.
        highlight_query_path: For non built-in languages, the ``.scm`` file with
            the tree-sitter highlight query.
    """

    name: str
    display_name: str
    extensions: tuple[str, ...] = ()
    filenames: tuple[str, ...] = ()
    builtin: bool = False
    grammar_loader: Callable[[], "Language"] | None = None
    highlight_query_path: Path | None = None
    # Cache for lazily loaded artefacts; excluded from equality / repr.
    _cache: dict = field(default_factory=dict, compare=False, repr=False)

    def __post_init__(self) -> None:
        if not self.builtin and (
            self.grammar_loader is None or self.highlight_query_path is None
        ):
            raise ValueError(
                f"Language {self.name!r} is not built in, so it needs both "
                "'grammar_loader' and 'highlight_query_path'."
            )

    def grammar(self) -> "Language":
        """Return the tree-sitter grammar (loaded once, then cached)."""
        if "grammar" not in self._cache:
            assert self.grammar_loader is not None
            self._cache["grammar"] = self.grammar_loader()
        return self._cache["grammar"]

    def highlight_query(self) -> str:
        """Return the highlight query text (read once, then cached)."""
        if "query" not in self._cache:
            assert self.highlight_query_path is not None
            self._cache["query"] = self.highlight_query_path.read_text(encoding="utf-8")
        return self._cache["query"]


class LanguageRegistry:
    """Holds every :class:`LanguageSpec` and resolves files to languages."""

    def __init__(self) -> None:
        self._specs: dict[str, LanguageSpec] = {}
        self._by_extension: dict[str, LanguageSpec] = {}
        self._by_filename: dict[str, LanguageSpec] = {}

    def register(self, spec: LanguageSpec) -> None:
        """Add (or replace) a language.

        Registering a spec whose extensions overlap an existing spec makes the
        newest registration win for those extensions.
        """
        self._specs[spec.name] = spec
        for ext in spec.extensions:
            self._by_extension[ext.lower()] = spec
        for filename in spec.filenames:
            self._by_filename[filename] = spec
        # Invalidate cached listing.
        self.__dict__.pop("names", None)

    def get(self, name: str) -> LanguageSpec | None:
        return self._specs.get(name)

    @cached_property
    def names(self) -> list[str]:
        return sorted(self._specs)

    def detect(self, path: str | Path) -> LanguageSpec | None:
        """Return the language for ``path`` or ``None`` for plain text.

        Exact file-name matches win over extension matches. For multi-part
        suffixes (``"x.tfvars.json"``) the longest matching suffix wins.
        """
        path = Path(path)
        if path.name in self._by_filename:
            return self._by_filename[path.name]
        suffixes = [s.lower() for s in path.suffixes]
        # Try ".tfvars.json" before ".json".
        for i in range(len(suffixes)):
            candidate = "".join(suffixes[i:])
            if candidate in self._by_extension:
                return self._by_extension[candidate]
        return None

    def apply(self, text_area: "TextArea", spec: LanguageSpec | None) -> None:
        """Enable highlighting for ``spec`` on ``text_area`` (``None`` = plain text)."""
        if spec is None:
            text_area.language = None
            return
        if not spec.builtin and spec.name not in text_area.available_languages:
            text_area.register_language(
                spec.name, spec.grammar(), spec.highlight_query()
            )
        text_area.language = spec.name
