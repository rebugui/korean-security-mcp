"""Offline checks for legal aliases, instrument types, and article handoff."""
from urllib.parse import unquote

import pytest

from korean_security_mcp import server as s


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LAW_OC", raising=False)


@pytest.mark.parametrize(("query", "title", "kind"), [
    ("개보법 시행령", s.PRIVACY + " 시행령", "시행령"),
    ("정보통신망법 시행령", s.NETWORK + " 시행령", "시행령"),
    ("개보법 시행령 제30조", s.PRIVACY + " 시행령", "시행령"),
    ("정보통신망법 시행령 제9조의2", s.NETWORK + " 시행령", "시행령"),
    ("PIPA 제29조", s.PRIVACY, "법령"),
    ("개보법 제29조", s.PRIVACY, "법령"),
    ("통신망법 제22조의2", s.NETWORK, "법령"),
    ("위치정보법 제18조", s.LOCATION, "법령"),
])
def test_named_search(query, title, kind):
    assert [(row["title"], row["kind"]) for row in s.search_security_law(query)] == [(title, kind)]


@pytest.mark.parametrize(("alias", "article", "title"), [
    ("개보법 시행령", "제30조", s.PRIVACY + " 시행령"),
    ("정보통신망법 시행령", "제9조의2", s.NETWORK + " 시행령"),
    ("PIPA", "29조", s.PRIVACY),
])
def test_alias_article(alias, article, title):
    row = s.get_article(alias, article)
    assert row == s.get_article(title, article)
    assert row["title"] == title
    assert unquote(row["url"]) == f"https://www.law.go.kr/법령/{title.replace(' ', '')}/제{article.removeprefix('제')}"


@pytest.mark.parametrize(("subject", "article"), [
    ("악성프로그램 등 방지", "제9조"),
    ("물리적 안전조치", "제10조"),
])
def test_regulation_subject(subject, article):
    results = s.search_regulation(subject)
    assert [(r["title"], r["kind"]) for r in results] == [(s.RULE, "행정규칙")]
    assert s.get_article(results[0]["title"], article)["subject"] == subject


@pytest.mark.parametrize("query", ["위치정보법 시행령", "개보법 시행규칙 제30조"])
def test_unsupported_instrument(query):
    assert not s.search_security_law(query)
    assert not s.find_legal_basis(query)


@pytest.mark.parametrize("title,article", [
    ("정보통신망법 시행령", "제9조의2"),
    ("개보법 시행령", "제30조"),
    ("개보법", "제29조"),
    ("개인정보의 안전성 확보조치 기준", "제10조"),
])
def test_direct_citation(title, article):
    rows = s.find_legal_basis(title + " " + article)
    assert len(rows) == 1
    assert rows[0]["url"] == s.get_article(title, article)["url"]
