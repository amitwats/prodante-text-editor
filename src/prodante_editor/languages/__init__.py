"""Syntax highlighting languages.

``registry`` is the application-wide :class:`LanguageRegistry`. New languages
are added by registering a :class:`LanguageSpec` in :func:`build_default_registry`.
"""

from __future__ import annotations

from .builtin import BUILTIN_SPECS
from .registry import LanguageRegistry, LanguageSpec
from .terraform import TERRAFORM


def build_default_registry() -> LanguageRegistry:
    reg = LanguageRegistry()
    for spec in (*BUILTIN_SPECS, TERRAFORM):
        reg.register(spec)
    return reg


registry = build_default_registry()

__all__ = ["LanguageRegistry", "LanguageSpec", "build_default_registry", "registry"]
