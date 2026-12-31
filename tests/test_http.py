"""Exercise MCP over a real loopback HTTP socket without a law API key."""
import asyncio
from contextlib import asynccontextmanager
import socket

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.server.fastmcp import FastMCP
import pytest
import uvicorn

from korean_security_mcp import http as ksec_http
from korean_security_mcp import server


@asynccontextmanager
async def listening():
    mcp = FastMCP("test-law")
    for tool in (server.search_security_law, server.search_regulation, server.get_article,
                 server.find_legal_basis, server.check_amendments):
        mcp.add_tool(tool)
    config = uvicorn.Config(ksec_http.make_app(mcp), access_log=False, log_config=None,
                            ws="none", proxy_headers=False)
    runner = uvicorn.Server(config)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        task = asyncio.create_task(runner.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(5):
                while not runner.started:
                    if task.done():
                        await task
                        raise RuntimeError("HTTP startup failed")
                    await asyncio.sleep(0.01)
            yield f"http://127.0.0.1:{sock.getsockname()[1]}/mcp"
        finally:
            runner.should_exit = True
            await asyncio.wait_for(task, 5)


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for key in ("LAW_OC", "KSEC_HTTP_TOKEN", "KSEC_HTTP_RPM", "KSEC_HTTP_DAILY"):
        monkeypatch.delenv(key, raising=False)


@pytest.mark.parametrize("token", [None, "example-internal"])
def test_streamable_http(monkeypatch, token):
    if token:
        monkeypatch.setenv("KSEC_HTTP_TOKEN", token)

    async def run():
        async with listening() as url, httpx.AsyncClient(trust_env=False) as client:
            denied = await client.post(url, params={"oc": "never-echo"})
            assert denied.status_code == 400 and "never-echo" not in denied.text
            if token:
                assert (await client.post(url)).status_code == 401
                client.headers["Authorization"] = f"Bearer {token}"
            async with streamable_http_client(url, http_client=client) as (read, write, session_id):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    assert session_id() is None
                    assert len((await session.list_tools()).tools) == 5
                    result = await session.call_tool("find_legal_basis", {"topic": "GPS"})
                    assert not result.isError
                    row = result.structuredContent["result"][0]
                    assert row["title"] == server.LOCATION
                    result = await session.call_tool("get_article", {"law": row["title"], "article": row["article"]})
                    assert result.structuredContent["url"] == row["url"]
                    missing = await session.call_tool("check_amendments", {"law": row["title"]})
                    assert missing.isError and "LAW_OC" in missing.content[0].text

    asyncio.run(asyncio.wait_for(run(), 15))


def test_all_clients_share_request_limit(monkeypatch):
    monkeypatch.setenv("KSEC_HTTP_RPM", "1")

    async def run():
        async with listening() as url, httpx.AsyncClient(trust_env=False) as client:
            assert (await client.post(url)).status_code != 429
            response = await client.post(url, headers={"X-Forwarded-For": "192.0.2.42"})
            assert response.status_code == 429
            assert 0 < int(response.headers["Retry-After"]) <= 60

    asyncio.run(run())


def test_rolling_windows():
    budget = ksec_http.RequestBudget(1, 2)
    assert budget.admit(0) == 0
    assert budget.admit(59.7) == 1
    assert budget.admit(60) == 0
    assert budget.admit(120) == 86280
    assert budget.admit(86400) == 0


@pytest.mark.parametrize(("key", "value"), [
    ("KSEC_HTTP_DAILY", "0"), ("KSEC_HTTP_RPM", "many"),
    ("KSEC_HTTP_TOKEN", ""), ("KSEC_HTTP_TOKEN", "same-as-oc"),
])
def test_configuration_errors(monkeypatch, key, value):
    monkeypatch.setenv("LAW_OC", "same-as-oc")
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError, match=key):
        ksec_http.make_app(FastMCP("bad-config"))


def test_operator_credential_stays_server_side(monkeypatch):
    monkeypatch.setenv("LAW_OC", "operator-example")
    targets = []

    def sample(url, params, timeout):
        assert params["OC"] == "operator-example"
        target = params["target"]
        targets.append(target)
        body = {
            "law": "<LawSearch><law><법령명한글>개인정보 보호법</법령명한글>"
                   "<법령ID>002</법령ID></law></LawSearch>",
            "lawjosub": "<법령><법령명_한글>개인정보 보호법</법령명_한글>"
                        "<조문단위><조문번호>29</조문번호><조문내용>제29조(모의)</조문내용>"
                        "</조문단위></법령>",
        }[target]
        return httpx.Response(200, text=body, request=httpx.Request("GET", url, params=params))

    monkeypatch.setattr(server.httpx, "get", sample)

    async def run():
        async with listening() as url, httpx.AsyncClient(trust_env=False) as client:
            async with streamable_http_client(url, http_client=client) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool("get_article", {"law": "개보법", "article": "29조"})
                    assert not result.isError
                    assert result.structuredContent["text"] == "제29조(모의)"
                    assert "operator-example" not in str(result)

    asyncio.run(asyncio.wait_for(run(), 15))
    assert targets == ["law", "lawjosub"]
