import re

import pytest

from prodante_editor import search


def test_find_spans_case_insensitive_by_default():
    pattern = search.compile_pattern("foo")
    assert search.find_spans("Foo foo FOO", pattern) == [(0, 3), (4, 7), (8, 11)]


def test_literal_queries_are_escaped():
    pattern = search.compile_pattern("a.b")
    assert search.find_spans("axb a.b", pattern) == [(4, 7)]


def test_regex_and_case_sensitive():
    pattern = search.compile_pattern(r"\d+", regex=True)
    assert search.find_spans("a1 b22", pattern) == [(1, 2), (4, 6)]
    assert search.find_spans("Foo foo", search.compile_pattern("foo", case_sensitive=True)) == [(4, 7)]


def test_invalid_regex_raises():
    with pytest.raises(re.error):
        search.compile_pattern("(", regex=True)


def test_empty_matches_are_ignored():
    assert search.find_spans("abc", search.compile_pattern("x*", regex=True)) == []


@pytest.mark.parametrize(
    ("offset", "backwards", "expected"),
    [(0, False, (2, 3)), (3, False, (6, 7)), (7, False, (2, 3)), (6, True, (2, 3)), (2, True, (6, 7))],
)
def test_next_span_wraps(offset, backwards, expected):
    assert search.next_span([(2, 3), (6, 7)], offset, backwards=backwards) == expected


def test_next_span_none_when_no_matches():
    assert search.next_span([], 0) is None


def test_replace_all_literal_vs_regex():
    pattern = search.compile_pattern(r"(\w+)@x", regex=True)
    assert search.replace_all("a@x b@x", pattern, r"\1!", regex=True) == ("a! b!", 2)
    literal = search.compile_pattern("a")
    assert search.replace_all("aa", literal, r"\1") == (r"\1\1", 2)


def test_search_files(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\nneedle here\n")
    (tmp_path / "b.tf").write_text("# Needle\n")
    (tmp_path / "bin.dat").write_bytes(b"needle\x00\x01")
    git = tmp_path / ".git"
    git.mkdir()
    (git / "config").write_text("needle")

    pattern = search.compile_pattern("needle")
    results = list(search.search_files(tmp_path, pattern))
    assert [(r.path.name, r.line_number, r.column) for r in results] == [("a.py", 2, 0), ("b.tf", 1, 2)]

    only_tf = list(search.search_files(tmp_path, pattern, include="*.tf"))
    assert [r.path.name for r in only_tf] == ["b.tf"]

    assert len(list(search.search_files(tmp_path, pattern, max_results=1))) == 1
