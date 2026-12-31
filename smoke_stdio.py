"""Exercise the installed command through a real offline MCP client."""
import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def run(command):
    params = StdioServerParameters(command=command, env={"LAW_OC": ""})
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        await client.initialize()
        tools = {tool.name for tool in (await client.list_tools()).tools}
        assert tools == {"search_security_law", "search_regulation", "find_legal_basis",
                         "get_article", "check_amendments"}

        async def call(name, **args):
            result = await client.call_tool(name, args)
            assert not result.isError, result.content
            return result.structuredContent

        law = (await call("search_security_law", query="개보법"))["result"][0]
        rule = (await call("search_regulation", query="접속기록"))["result"][0]
        rows = (await call("find_legal_basis", topic="접속기록 보관 기간"))["result"]
        assert {x["title"] for x in rows} == {law["title"], rule["title"]}
        for row in rows:
            for item in [row, *row["related"]]:
                detail = await call("get_article", law=item["title"], article=item["article"])
                assert detail["url"] == item["url"]
                assert detail["scope"] == item["scope"]
        for alias, article in (("정보통신망법 시행령", "제9조의2"), ("개보법 시행령", "제30조")):
            citation = f"{alias} {article}"
            instruments = (await call("search_security_law", query=citation))["result"]
            assert len(instruments) == 1 and instruments[0]["kind"] == "시행령"
            detail = await call("get_article", law=instruments[0]["title"], article=article)
            basis = (await call("find_legal_basis", topic=citation))["result"]
            assert detail["kind"] == "시행령" and detail["url"] == basis[0]["url"]
        missing = await client.call_tool("check_amendments", {"law": law["title"]})
        assert missing.isError and "LAW_OC" in missing.content[0].text
        assert law["url"] in missing.content[0].text
        assert (await call("search_security_law", query="정보통신망법"))["result"]
        print("stdio OK: five tools, cross-links, missing key guidance, session recovery")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(run(sys.argv[1]), timeout=30))
