"""Synthetic Open API fixtures. No live account or network required."""
import httpx
import pytest

from korean_security_mcp import server as s


LIST = """<LawSearch>
<law><법령명한글>개인정보 보호법 시행령</법령명한글><법령ID>001</법령ID></law>
<law><법령명한글>개인정보 보호법</법령명한글><법령ID>002</법령ID>
<공포일자>20250201</공포일자><시행일자>20260101</시행일자></law></LawSearch>"""
BODY = """<법령><기본정보><법령ID>002</법령ID><법령명_한글>개인정보 보호법</법령명_한글>
<시행일자>20260101</시행일자><공포일자>20250201</공포일자></기본정보>
<조문><조문단위 조문키="0029011"><조문번호>29</조문번호><조문내용>제29조의1</조문내용></조문단위>
<조문단위 조문키="0029001"><조문번호>29</조문번호><조문시행일자>20260601</조문시행일자>
<조문내용>제29조(모의)</조문내용><항><항내용>항</항내용><호><호내용>호</호내용>
<목><목내용>목</목내용></목></호></항></조문단위></조문></법령>"""
HISTORY = """<table><tr><th>법령명</th><th>공포 일자</th><th>시행일자</th></tr>
<tr><td><a href="?OC=fake-key">개인정보 보호법</a></td><td>2025.02.01</td><td>2026-01-01</td></tr>
<tr><td>개인정보 보호법 시행령</td><td>20241010</td><td>20250101</td></tr>
<tr><td>개인정보 보호법</td><td>20240909</td><td>20250230</td></tr></table>"""


@pytest.fixture
def responses(monkeypatch):
    monkeypatch.setenv("LAW_OC", "fake-key")
    data = {"law": LIST, "lawjosub": BODY, "lsHistory": HISTORY}

    def get(url, params, timeout):
        target = params["target"]
        assert params["type"] == ("HTML" if target == "lsHistory" else "XML")
        if target == "lawjosub":
            assert (params["ID"], params["JO"]) == ("002", "002900")
        value = data[target]
        if isinstance(value, Exception):
            raise value
        return httpx.Response(200, text=value, request=httpx.Request("GET", url, params=params))

    monkeypatch.setattr(s.httpx, "get", get)
    return data


def test_article_metadata_and_structure(responses):
    row = s.get_article("개보법", "제29조")
    assert row["text"] == "제29조(모의)\n항\n호\n목"
    assert row["effective"] == "20260601"
    assert row["law_effective"] == "20260101"
    assert row["promulgated"] == "20250201"


def test_no_invented_article_effective_date(responses):
    responses["lawjosub"] = BODY.replace("20260601", "20260229")
    assert s.get_article("개보법", "29조")["effective"] is None


@pytest.mark.parametrize(("old", "new"), [
    ("0029001", "0029021"), ("제29조(모의)", "제29조의2(모의)"),
    ("개인정보 보호법", "개인정보 보호법 시행령"), ("<법령ID>002", "<법령ID>003"),
    ("<조문번호>29", "<조문번호>fake-key"),
])
def test_article_mismatch(responses, old, new):
    responses["lawjosub"] = BODY.replace(old, new)
    with pytest.raises(ValueError) as err:
        s.get_article("개보법", "29조")
    assert "fake-key" not in str(err.value)


@pytest.mark.parametrize("bad", [
    "<html>fake-key</html>", "fake-key", "<error>fake-key</error>",
    "<r><resultCode>01</resultCode><resultMsg>fake-key</resultMsg></r>",
    httpx.TimeoutException("https://example.org?OC=fake-key"),
    httpx.ConnectError("https://example.org?OC=fake-key"),
])
def test_no_credentials_in_failure(responses, bad, caplog):
    responses["law"] = bad
    with pytest.raises(ValueError) as err:
        s.get_article("개보법", "29조")
    assert "fake-key" not in str(err.value) + caplog.text


def test_history_dates_and_title(responses):
    data = s.check_amendments("개보법")
    assert data["history_source"] == "lsHistory"
    assert data["history"] == [
        {"공포일자": "20250201", "시행일자": "20260101"},
        {"공포일자": "20240909", "시행일자": None},
    ]
    assert "fake-key" not in str(data)


@pytest.mark.parametrize("bad", ["<html>fake-key</html>", httpx.TimeoutException("fake-key")])
def test_partial_history_is_explicit(responses, bad):
    responses["lsHistory"] = bad
    row = s.check_amendments("개보법")
    assert row["history_source"] == "law"
    assert "연혁 미확인" in row["status"]
    assert "fake-key" not in str(row)


def test_no_key_guidance(monkeypatch):
    monkeypatch.delenv("LAW_OC", raising=False)
    with pytest.raises(ValueError, match="연혁 메뉴.*https://www.law.go.kr"):
        s.check_amendments("개보법")


@pytest.mark.parametrize("name, article, subject", s.DETAILS)
def test_detail_links_do_not_require_api(responses, name, article, subject):
    responses.clear()
    row = s.get_article(name.replace(" ", ""), "제 " + article)
    assert row["url"] == s.ref(name, article)["url"]
    assert "링크 전용" in row["status"]
