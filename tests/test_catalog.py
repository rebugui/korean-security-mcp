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


@pytest.mark.parametrize("query,title,article", [
    ("개인정보 보호법 제29조의 내용은?", s.PRIVACY, "제29조"),
    ("안전성 확보조치 기준 제9조를 보여줘", s.RULE, "제9조"),
    ("정보통신망법 제22조의2 내용은?", s.NETWORK, "제22조의2"),
    ("개인정보 보호법 시행령 제30조 내용은?", s.PRIVACY + " 시행령", "제30조"),
    ("접속기록 관련 개보법 제29조를 보여 주세요.", s.PRIVACY, "제29조"),
    ("정보통신망법 시행령 제9조의2의 원문은?", s.NETWORK + " 시행령", "제9조의2"),
    ("안전성 확보조치 기준 10조에 어떤 내용이 있나요?", s.RULE, "제10조"),
    ("위치정보법 제18조의 주요 내용은 무엇인가요?", s.LOCATION, "제18조"),
    ("망법 제 22 조의 2 를 설명해 주세요.", s.NETWORK, "제22조의2"),
    ("「정보통신망법」 제22조의2 제1항을 알려주세요.", s.NETWORK, "제22조의2"),
])
def test_citation_in_question(query, title, article):
    rows = s.find_legal_basis(query)
    detail = s.get_article(title, article)
    assert [(r["title"], r["article"], r["url"]) for r in rows] == [
        (title, article, detail["url"])
    ]


@pytest.mark.parametrize("query", [
    "개인정보 보호법 제15조의 내용은?",
    "위치정보법 제19조를 보여줘",
    "위치정보법 제19조 원칙은?",
    "위치정보법 제180조가 GPS 수집 근거인가요?",
    "개인정보 보호법 제29조의2에 안전조치가 있나요?",
    "정보통신망법 제22조의20도 앱 권한을 다루나요?",
    "개인정보 보호법 시행령 제29조의 안전조치 내용은?",
    "신용정보법 제29조에서 접속기록을 규정하나요?",
    "가상통신망법 제22조의2",
    "개보법 제29조와 제30조의 안전조치를 비교해줘",
    "위치정보법 제18조와 정보통신망법 제22조의2의 차이는?",
])
def test_no_topic_fallback_for_unknown_or_ambiguous_citation(query):
    assert s.find_legal_basis(query) == []


@pytest.mark.parametrize("query", [
    "상담원이 고객 정보를 열람한 접속기록은 2년간 보관하나요?",
    "매출 2조원인 회사의 접속기록 보관 기간은?",
])
def test_topic_with_number_without_citation(query):
    rows = s.find_legal_basis(query)
    assert {(r["title"], r["article"]) for r in rows} == {
        (s.PRIVACY, "제29조"), (s.RULE, "제8조")
    }
