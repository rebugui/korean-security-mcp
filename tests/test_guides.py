"""The user-facing table is the test set. Compare law names AND numbers, including related links."""
import re
from pathlib import Path
from urllib.parse import unquote

import pytest

from korean_security_mcp import server as s

GUIDE = Path(__file__).parents[1] / "docs" / "QUESTIONS.md"
CASES = re.findall(r"^\| ([ALRMPX]\d+) \| ([^|\n]+) \| ([^|\n]+) \| [^|\n]+ \|$", GUIDE.read_text(encoding="utf-8"), re.M)
PRIVACY = {(s.PRIVACY, "제29조"), (s.PRIVACY + " 시행령", "제30조")}
EXPECTED = {
    "앱": {(s.NETWORK, "제22조의2"), (s.NETWORK + " 시행령", "제9조의2")},
    "위치": {(s.LOCATION, "제18조")},
    "기록": PRIVACY | {(s.RULE, "제8조")},
    "방지": PRIVACY | {(s.RULE, "제9조")},
    "물리": PRIVACY | {(s.RULE, "제10조")},
    "보류": set(),
}


def test_complete_table():
    assert len(CASES) == len({key for key, _, _ in CASES}) == len({s.norm(q) for _, q, _ in CASES}) == 32


@pytest.mark.parametrize("key,question,labels", CASES, ids=[key for key, _, _ in CASES])
def test_guide_question(key, question, labels, monkeypatch):
    monkeypatch.delenv("LAW_OC", raising=False)
    monkeypatch.setattr(s, "OFFLINE_DB", None)
    expected = set().union(*(EXPECTED[label] for label in labels.split("+")))
    rows = s.find_legal_basis(question)
    hits = [hit for row in rows for hit in (row, *row["related"])]
    assert {(h["title"], h["article"]) for h in hits} == expected
    assert len(hits) == len(expected)
    for hit in hits:
        title, article = hit["title"], hit["article"]
        assert unquote(hit["url"]).endswith(f'/{s.norm(title)}/{article}')
        detail = s.get_article(title, article)
        if title in (s.NETWORK, s.LOCATION, s.RULE):
            assert hit["guide"] == detail["guide"]
            assert hit["guide"]["url"].startswith(("https://www.kmcc.go.kr/", "https://pipc.go.kr/"))
        for field in ("title", "article", "url", "subject", "scope"):
            assert hit[field] == detail[field]
