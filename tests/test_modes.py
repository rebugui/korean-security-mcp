
import pytest
from korean_security_mcp import server as s
from korean_security_mcp.snapshot import version
from korean_security_mcp.store import write_snapshot


def test_dates():
    assert version("[시행 2026. 7. 1.] [개인정보보호위원회고시 제2026-9호, 2026. 7. 1., 일부개정]") == ("20260701", "20260701")
    with pytest.raises(ValueError):
        version("시행일 불명")


def test_offline_never_connects(monkeypatch, tmp_path):
    db = tmp_path / "law.sqlite"
    data = [dict(s.article_ref(t, a), text=f"제{a}({subject}) 모의") for t, a, subject in s.TOPICS+s.DETAILS]
    stamp = write_snapshot(db, data, [])
    monkeypatch.setattr(s, "OFFLINE_DB", db)
    monkeypatch.setenv("LAW_OC", "ignored")
    monkeypatch.setattr(s.httpx, "get", lambda *a, **kw: pytest.fail("network"))
    for t, a, label in s.TOPICS+s.DETAILS:
        row = s.get_article(t, a)
        assert row["offline"] and row["synced_at"] == stamp and label in row["text"]
        assert "법제처" in row["source"]
    assert "text" not in s.get_article("개보법", "제1조")
    with pytest.raises(ValueError, match="저장된 연혁"):
        s.check_amendments("개보법")


def test_sync_cycle(monkeypatch, tmp_path):
    path = tmp_path / "demo.sqlite"
    monkeypatch.setenv("LAW_OC", "operator-only")
    def history(t):
        return dict(s.ref(t), current=[{"공포일자":"20250101"}],
                    history=[{"공포일자":"20240101"}], history_source="lsHistory")
    with monkeypatch.context() as ctx:
        ctx.setattr(s, "get_article", lambda t,a: dict(s.article_ref(t,a), text=s.article_ref(t,a)["subject"]))
        ctx.setattr(s, "check_amendments", history)
        s.sync_snapshot(path)
        before = path.read_bytes()
        ctx.setattr(s, "check_amendments", lambda t: {"history":[]})
        with pytest.raises(ValueError, match="연혁 미확인"):
            s.sync_snapshot(path)
        assert before == path.read_bytes() and b"operator-only" not in before
    monkeypatch.setattr(s, "OFFLINE_DB", path)
    assert s.check_amendments("망법")["history"][0]["공포일자"] == "20240101"
    assert s.get_article("개보법", "29조")["offline"]
    assert "본문 없음" in s.get_article(s.RULE, "8조")["status"]
