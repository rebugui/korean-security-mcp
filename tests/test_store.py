"""Snapshots use synthetic records only."""

from datetime import UTC, datetime
from unittest.mock import patch

import pytest

from korean_security_mcp.store import read_article, read_history, write_snapshot

TITLE = "정보통신망 이용촉진 및 정보보호 등에 관한 법률"
ARTICLE = "제22조의2"
LINK = {"title": TITLE, "url": "https://www.law.go.kr/law?oc=demo-secret", "key": "demo-secret"}
ITEM = dict(LINK, article=ARTICLE, text="모의 본문", effective="20261201",
            law_effective="20260701", related=[dict(LINK, title=TITLE + " 시행령")])
DATES = [{"공포일자": "20250101", "시행일자": None, "ignored": "demo-secret"}]
HISTORY = dict(LINK, current=DATES, history=DATES, history_source="lsHistory")


def test_roundtrip_and_allowlist(tmp_path):
    path = tmp_path / "한글 공백" / "법령 #?.sqlite"
    stamp = write_snapshot(path, [ITEM], [HISTORY])
    assert datetime.fromisoformat(stamp).tzinfo == UTC
    article = read_article(path, TITLE, ARTICLE)
    assert article["text"] == ITEM["text"]
    assert article["effective"] != article["law_effective"]
    assert article["url"] == article["related"][0]["url"] == "https://www.law.go.kr/law"
    history = read_history(path, TITLE)
    assert history["history"] == [{"공포일자": "20250101", "시행일자": None}]
    for row in (article, history):
        assert row["synced_at"] == stamp and row["offline"] is True
        assert "오프라인" in row["status"]
    assert b"demo-secret" not in path.read_bytes()
    assert read_article(path, TITLE, "제22조") is None
    assert read_article(path, TITLE, "") is None
    assert read_history(path, "다른 법률") is None


def test_limited_history_and_refresh(tmp_path):
    path = tmp_path / "law.db"
    write_snapshot(path, [ITEM], [HISTORY])
    partial = dict(HISTORY, history=[], history_source="law")
    write_snapshot(path, [dict(ITEM, text="변경")], [partial])
    assert read_article(path, TITLE, ARTICLE)["text"] == "변경"
    assert "연혁 미확인" in read_history(path, TITLE)["status"]


def test_missing_does_not_create_files(tmp_path):
    for location in (tmp_path / "absent", None, ""):
        assert read_article(location, TITLE, ARTICLE) is None
        assert read_history(location, TITLE) is None
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(("articles", "histories"), [
    ([], []),
    ([ITEM, ITEM], []),
    ([dict(ITEM, text=" ")], [HISTORY]),
    ([ITEM], [dict(HISTORY, current=[])]),
    ([ITEM], [dict(HISTORY, history=[])]),
    ([dict(ITEM, effective="20250229")], []),
])
def test_bad_refresh_preserves_snapshot(tmp_path, articles, histories):
    path = tmp_path / "law.sqlite"
    write_snapshot(path, [ITEM], [HISTORY])
    before = path.read_bytes()
    with pytest.raises(ValueError):
        write_snapshot(path, articles, histories)
    assert path.read_bytes() == before
    assert list(tmp_path.iterdir()) == [path]


def test_failed_replace_preserves_previous(tmp_path):
    path = tmp_path / "law.sqlite"
    write_snapshot(path, [ITEM], [HISTORY])
    with patch("korean_security_mcp.store.os.replace", side_effect=PermissionError), pytest.raises(PermissionError):
        write_snapshot(path, [dict(ITEM, text="변경")], [])
    assert read_article(path, TITLE, ARTICLE)["text"] == ITEM["text"]
    assert list(tmp_path.iterdir()) == [path]


def test_unrelated_file_is_preserved(tmp_path):
    path = tmp_path / "other"
    path.write_bytes(b"original")
    with pytest.raises(ValueError):
        write_snapshot(path, [ITEM], [HISTORY])
    with pytest.raises(ValueError):
        read_history(path, TITLE)
    assert path.read_bytes() == b"original"
