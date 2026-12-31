from pathlib import Path
import pytest
from test_cases import ARTICLES, CASES
from test_holdout import HOLDOUT
from korean_security_mcp.server import find_legal_basis, get_article, norm

QUESTIONS = [line.split("\t") for line in Path(__file__).parent.joinpath("data", "acceptance.tsv").read_text().splitlines()]


def test_distinct():
    fresh = {norm(q) for _, q in QUESTIONS}
    assert len(fresh) == len(QUESTIONS) == 30
    assert fresh.isdisjoint(norm(q) for _, q in CASES + HOLDOUT)


@pytest.mark.parametrize("code,query", QUESTIONS, ids=[str(i+1) for i in range(len(QUESTIONS))])
def test_path(code, query, monkeypatch):
    monkeypatch.delenv("LAW_OC", raising=False)
    result = find_legal_basis(query)
    assert {(item["title"], item["article"]) for item in result} == {ARTICLES[c] for c in code}
    for row in result:
        for item in [row, *row["related"]]:
            detail = get_article(item["title"], item["article"])
            for field in ("url", "scope", "subject"):
                assert detail[field] == item[field]
            if item is row:
                assert all(link in detail["related"] for link in item["related"])


def test_all_scopes(monkeypatch):
    from korean_security_mcp import server

    monkeypatch.delenv("LAW_OC", raising=False)
    for title, number, _ in server.TOPICS + server.DETAILS:
        row = get_article(title, number)
        assert row["scope"] == server.SCOPES[(title, number)]
        assert row["scope"] == server.ref(title, number)["scope"]


RELEASE = [line.split("\t") for line in Path(__file__).parent.joinpath("data", "release_eval.tsv").read_text().splitlines()]


def test_release_set():
    questions = {norm(q) for _, q in RELEASE}
    assert len(questions) == len(RELEASE) == 30
    assert questions.isdisjoint(norm(q) for _, q in CASES + HOLDOUT + QUESTIONS)


@pytest.mark.parametrize("code,query", RELEASE, ids=[str(i+1) for i in range(len(RELEASE))])
def test_release_path(code, query, monkeypatch):
    test_path(code, query, monkeypatch)
