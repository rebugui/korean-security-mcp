"""Offline checks for questions written after the initial acceptance set."""
from collections import Counter
from pathlib import Path

import pytest

from korean_security_mcp import server as s
from test_cases import ARTICLES, CASES

HOLDOUT = [
    line.split("\t")
    for line in Path(__file__).parent.joinpath("data", "holdout.tsv").read_text(encoding="utf-8").splitlines()
]


def test_holdout_composition():
    assert Counter(code for code, _ in HOLDOUT) == {"A": 2, "G": 2, "P": 2, "PR": 2, "X": 4}
    questions = {s.norm(q) for _, q in HOLDOUT}
    assert len(questions) == 12 and "" not in questions
    assert questions.isdisjoint(s.norm(q) for _, q in CASES)


@pytest.mark.parametrize(
    "code, question", HOLDOUT, ids=[f"{n:02d}-{code}" for n, (code, _) in enumerate(HOLDOUT, 1)]
)
def test_holdout_handoff(code, question, monkeypatch):
    monkeypatch.delenv("LAW_OC", raising=False)
    rows = s.find_legal_basis(question)
    if code == "X":
        assert rows == [], question
        return
    expected = {ARTICLES[c] for c in code}
    assert {(r["title"], r["article"]) for r in rows} == expected, question
    assert len(rows) == len(expected)
    for row in rows:
        detail = s.get_article(row["title"], row["article"])
        assert (detail["title"], detail["article"]) == (row["title"], row["article"])
        assert detail["url"] == row["url"]
        assert detail["url"].startswith("https://www.law.go.kr/")


def test_review_hints():
    for title, article in ARTICLES.values():
        rows = s.find_legal_basis("모바일") + s.find_legal_basis("접속기록")
        row = next(r for r in rows if (r["title"], r["article"]) == (title, article))
        assert row["review_hint"].strip()
