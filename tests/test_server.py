import asyncio
import sys
from urllib.parse import unquote

import httpx
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from korean_security_mcp import server as s


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LAW_OC", raising=False)


def test_search():
    assert s.search_security_law("개보법")[0]["title"] == s.PRIVACY
    assert s.search_regulation("로그 보관")[0]["title"] == s.RULE
    assert not s.search_security_law(" ")
    assert not s.find_legal_basis("미등록 주제")
    assert len(s.find_legal_basis("접속 기록")) == 2
    assert "제22조의2" in unquote(s.get_article("통신망법", "22조의2")["url"])
    with pytest.raises(ValueError):
        s.check_amendments("개보법")


@pytest.mark.parametrize("bad", ["제0조", "제1조의123", "제5조 제1항", "22조/"])
def test_invalid(bad):
    with pytest.raises(ValueError):
        s.get_article("망법", bad)


def test_live_mock(monkeypatch):
    monkeypatch.setenv("LAW_OC", "fake")
    def mock(url, params, timeout):
        if params["target"] == "lawjosub":
            assert params["JO"] == "002202"
            data = f"<법령><법령명_한글>{s.NETWORK}</법령명_한글><조문단위><조문번호>22</조문번호><조문가지번호>2</조문가지번호><조문내용>예시</조문내용><항><항내용>본문</항내용></항></조문단위></법령>"
        else:
            data = f"<LawSearch><law><법령명한글>{s.NETWORK}</법령명한글><법령ID>123</법령ID><공포일자>20260101</공포일자></law></LawSearch>"
        return httpx.Response(200, content=data.encode(), request=httpx.Request("GET", url))
    monkeypatch.setattr(s.httpx, "get", mock)
    assert s.get_article("망법", "제22조의2")["text"] == "예시\n본문"
    result = s.check_amendments("망법")
    assert result["current"][0]["공포일자"] == "20260101"
    assert result["history"] == []
    with pytest.raises(ValueError):
        s.get_article("개보법", "제29조")


def test_stdio():
    async def run():
        params = StdioServerParameters(command=sys.executable, args=["server.py"])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            assert len((await client.list_tools()).tools) == 5
            res = await client.call_tool("find_legal_basis", {"topic": "모바일"})
            assert not res.isError and "제22조의2" in str(res.content)
    asyncio.run(run())


@pytest.mark.parametrize(("query", "expected"), [
    ("모바일 앱 카메라 권한", {(s.NETWORK, "제22조의2")}),
    ("GPS", {(s.LOCATION, "제18조")}),
    ("모바일", {(s.NETWORK, "제22조의2"), (s.LOCATION, "제18조")}),
])
def test_mobile_intent(query, expected):
    assert {(r["title"], r["article"]) for r in s.find_legal_basis(query)} == expected
    assert {r["title"] for r in s.search_security_law(query)} == {title for title, _ in expected}


def test_regulation_handoff(monkeypatch):
    monkeypatch.setenv("LAW_OC", "unused")
    rule = next(r for r in s.find_legal_basis("접속기록 보관 기간과 점검 주기는?") if r["kind"] == "행정규칙")
    result = s.get_article(rule["title"], rule["article"])
    assert result["url"] == rule["url"]
    assert "링크 전용" in result["status"] and "text" not in result
    with pytest.raises(ValueError):
        s.get_article(rule["title"], "제999조")


@pytest.mark.parametrize(("query", "expected"), [
    ("모바일 GPS 권한 허용", {s.NETWORK}),
    ("앱 GPS 권한과 개인위치정보 수집", {s.NETWORK, s.LOCATION}),
    ("회원 로그인 접속기록", set()),
    ("모바일 요금제", set()),
])
def test_scope(query, expected):
    assert {r["title"] for r in s.find_legal_basis(query)} == expected


@pytest.mark.parametrize(("query", "expected"), [
    ("앱 문자 읽기 동의", {s.NETWORK}),
    ("회원별 위도·경도 수집", {s.LOCATION}),
    ("주문자 주소 열람 내역 보존", {s.PRIVACY, s.RULE}),
])
def test_pm_followup(query, expected):
    assert {r["title"] for r in s.find_legal_basis(query)} == expected


@pytest.mark.parametrize(("query", "expected"), [
    ("회원이 자신의 계정에 로그인한 접속기록을 보관해야 하나요?", set()),
    ("이용자가 로그인할 때 남는 접속 기록", set()),
    ("고객 본인이 자신의 개인정보를 조회한 이력", set()),
    ("환자가 본인 진료 내역을 열람한 기록", set()),
    ("직원이 회원 로그인 이력을 열람한 기록", {s.PRIVACY, s.RULE}),
    ("상담원이 이용자 로그인 내역을 조회한 기록", {s.PRIVACY, s.RULE}),
    ("직원이 본인 계정으로 로그인해 고객 정보를 조회한 이력", {s.PRIVACY, s.RULE}),
    ("회원이 제출한 서류 조회 기록", {s.PRIVACY, s.RULE}),
    ("고객 내역 조회 기록", {s.PRIVACY, s.RULE}),
    ("회원이 로그인한 접속기록을 관리자에게 요청할 수 있나요?", set()),
    ("본인이 조회한 접속기록", set()),
    ("회원 본인의 요청으로 주소를 조회한 기록", {s.PRIVACY, s.RULE}),
])
def test_access_record_actor(query, expected):
    assert {r["title"] for r in s.find_legal_basis(query)} == expected
    assert {r["title"] for r in s.search_security_law(query)} == expected & {s.PRIVACY}
    assert {r["title"] for r in s.search_regulation(query)} == expected & {s.RULE}
