"""Languages whose grammar and highlight query ship with Textual."""

from __future__ import annotations

from .registry import LanguageSpec

PYTHON = LanguageSpec(
    name="python",
    display_name="Python",
    extensions=(".py", ".pyw", ".pyi"),
    builtin=True,
)

JSON = LanguageSpec(
    name="json",
    display_name="JSON",
    extensions=(".json", ".jsonc", ".geojson"),
    filenames=(".prettierrc", ".eslintrc"),
    builtin=True,
)

YAML = LanguageSpec(
    name="yaml",
    display_name="YAML",
    extensions=(".yaml", ".yml"),
    filenames=(".clang-format",),
    builtin=True,
)

BUILTIN_SPECS = (PYTHON, JSON, YAML)
