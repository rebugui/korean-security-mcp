"""Offline acceptance checks for the PM's curated questions."""
from pathlib import Path
from urllib.parse import unquote

import pytest

from korean_security_mcp import server as s


ARTICLES = {
    "A": (s.NETWORK, "제22조의2"),
    "G": (s.LOCATION, "제18조"),
    "P": (s.PRIVACY, "제29조"),
    "R": (s.RULE, "제8조"),
}
CASES = [
    line.split("\t") for line in
    Path(__file__).parent.joinpath("data", "cases.tsv").read_text(encoding="utf-8").splitlines()
]


def test_question_set():
    questions = {"".join(q.casefold().split()) for _, q in CASES}
    assert len(CASES) == len(questions) == 30
    assert "" not in questions
    assert {code for code, _ in CASES} == {"A", "G", "P", "PR"}


@pytest.mark.parametrize("code, question", CASES, ids=[f"{n:02d}-{c}" for n, (c, _) in enumerate(CASES, 1)])
def test_offline_handoff(code, question, monkeypatch):
    monkeypatch.delenv("LAW_OC", raising=False)
    expected = {ARTICLES[c] for c in code}
    rows = s.find_legal_basis(question)
    assert {(r["title"], r["article"]) for r in rows} == expected, question
    assert len(rows) == len(expected)
    for row in rows:
        title, article = row["title"], row["article"]
        detail = s.get_article(title, article)
        assert detail["url"] == row["url"]
        kind = "행정규칙" if title == s.RULE else "법령"
        slug = title.replace(" ", "")
        assert unquote(detail["url"]) == f"https://www.law.go.kr/{kind}/{slug}/{article}"
