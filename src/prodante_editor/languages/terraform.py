"""Terraform / HCL support (grammar from the ``tree-sitter-hcl`` package)."""

from __future__ import annotations

from pathlib import Path

from .registry import LanguageSpec

QUERIES_DIR = Path(__file__).parent / "queries"


def _load_hcl():
    # Imported lazily so start-up stays fast and a missing optional grammar
    # only fails when a Terraform file is actually opened.
    import tree_sitter_hcl
    from tree_sitter import Language

    return Language(tree_sitter_hcl.language())


TERRAFORM = LanguageSpec(
    name="terraform",
    display_name="Terraform",
    extensions=(".tf", ".tfvars", ".hcl", ".tftest.hcl"),
    filenames=(".terraformrc", "terraform.rc"),
    grammar_loader=_load_hcl,
    highlight_query_path=QUERIES_DIR / "terraform.scm",
)
