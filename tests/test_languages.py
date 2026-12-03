from pathlib import Path

import pytest
from textual.widgets import TextArea
from tree_sitter import Parser, Query, QueryCursor

from prodante_editor.languages import LanguageRegistry, LanguageSpec, build_default_registry


@pytest.fixture
def registry() -> LanguageRegistry:
    return build_default_registry()


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("app.py", "python"),
        ("types.pyi", "python"),
        ("package.json", "json"),
        ("ci.yml", "yaml"),
        ("compose.YAML", "yaml"),
        ("main.tf", "terraform"),
        ("prod.tfvars", "terraform"),
        ("terragrunt.hcl", "terraform"),
        ("unit.tftest.hcl", "terraform"),
        ("notes.txt", None),
        ("Makefile", None),
    ],
)
def test_detect(registry, filename, expected):
    spec = registry.detect(Path("/some/dir") / filename)
    assert (spec.name if spec else None) == expected


def test_builtin_names_exist_in_textual(registry):
    available = TextArea().available_languages
    for name in registry.names:
        spec = registry.get(name)
        if spec.builtin:
            assert name in available, f"Textual has no built-in language {name!r}"


def test_terraform_query_compiles_and_highlights(registry):
    spec = registry.get("terraform")
    grammar = spec.grammar()
    query = Query(grammar, spec.highlight_query())
    tree = Parser(grammar).parse(b'resource "aws_s3_bucket" "b" {\n  count = 2\n  # hi\n}\n')
    captures = QueryCursor(query).captures(tree.root_node)
    assert {"keyword", "number", "comment", "string"} <= set(captures)
    assert [n.text for n in captures["keyword"]] == [b"resource"]


def test_apply_registers_custom_language(registry):
    area = TextArea()
    registry.apply(area, registry.get("terraform"))
    assert area.language == "terraform"
    registry.apply(area, None)
    assert area.language is None


def test_non_builtin_spec_requires_grammar_and_query():
    with pytest.raises(ValueError):
        LanguageSpec(name="x", display_name="X", extensions=(".x",))


def test_later_registration_wins_and_filenames_beat_extensions(registry):
    registry.register(LanguageSpec(name="toml", display_name="TOML", extensions=(".toml", ".json"), filenames=("Pipfile",), builtin=True))
    assert registry.detect("a.json").name == "toml"
    assert registry.detect("Pipfile").name == "toml"
    assert "toml" in registry.names
