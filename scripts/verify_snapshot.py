"""Verify a local web snapshot via the installed stdio command and optionally HTTP."""
import argparse
import asyncio
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

from korean_security_mcp.server import DETAILS, TOPICS, PRIVACY


async def inspect_session(reader, writer):
    async with ClientSession(reader, writer) as client:
        await client.initialize()
        assert len((await client.list_tools()).tools) == 5
        rows = []
        for title, number, subject in TOPICS + DETAILS:
            result = await client.call_tool("get_article", {"law": title, "article": number})
            assert not result.isError
            row = result.structuredContent
            assert row["offline"] and row["law_effective"]
            assert row["text"].startswith(f"제{number}({subject})")
            assert row["source"] == "법제처 국가법령정보센터"
            rows.append(row)
        assert len({row["synced_at"] for row in rows}) == 1
        result = await client.call_tool("check_amendments", {"law": PRIVACY})
        assert result.isError and "저장된 연혁" in result.content[0].text
        return rows


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command")
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--port", type=int)
    args = parser.parse_args()
    params = StdioServerParameters(command=args.command, args=["--offline", str(args.snapshot.resolve())])
    async with stdio_client(params) as streams:
        data = await inspect_session(*streams)
        print("stdio OK", len(data), data[0]["synced_at"])
    if args.port:
        async with streamable_http_client(f"http://127.0.0.1:{args.port}/mcp") as (r, w, _):
            assert data == await inspect_session(r, w)
            print("HTTP matches stdio", len(data))


if __name__ == "__main__":
    asyncio.run(main())
