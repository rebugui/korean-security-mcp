import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { Client } from "@modelcontextprotocol/sdk/client/index.js"
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js"

const expected = {
  앱: ["제22조의2", "제9조의2"],
  위치: ["제18조"],
  기록: ["제29조", "제30조", "제8조"],
  방지: ["제29조", "제30조", "제9조"],
  물리: ["제29조", "제30조", "제10조"],
  보류: [],
}
const table = readFileSync("docs/QUESTIONS.md", "utf8")
const cases = [...table.matchAll(/^\| ([ALRMPX]\d+) \| ([^|\n]+) \| ([^|\n]+) \| [^|\n]+ \|$/gm)]
assert.equal(cases.length, 32)
const db = process.argv[2]
const client = new Client({ name: "ksec-integration", version: "1" })
try {
  await client.connect(new StdioClientTransport({
    command: process.execPath, args: [process.argv[3] ?? "build/index.js", ...(db ? ["--offline", db] : [])],
    env: { LAW_OC: db ? "unused-test-key" : "" },
  }))
  const tools = (await client.listTools()).tools
  assert.deepEqual(tools.map(t => t.name).sort(), ["compare_old_new","get_admin_rule","get_law_text","security_basis","verify_citations"])
  for (const t of tools) assert(!("apiKey" in t.inputSchema.properties))
  for (const name of ["execute_tool", "get_law_text", "get_admin_rule", "compare_old_new", "verify_citations"]) {
    const result = await client.callTool({ name, arguments: {} })
    assert(result.isError)
    if (name !== "execute_tool") assert.match(result.content[0].text, db ? /오프라인/ : /LAW_OC/)
  }
  for (const args of [{ topic: " " }, { topic: "접속기록", apiKey: "unused-test-key" }]) {
    const result = await client.callTool({ name: "security_basis", arguments: args })
    assert(result.isError)
    assert(!result.content[0].text.includes("unused-test-key"))
  }
  const documents = new Set()
  for (const [, id, topic, labels] of cases) {
    const result = await client.callTool({ name: "security_basis", arguments: { topic, include_text: true } })
    assert(!result.isError, id + result.content[0].text)
    const rows = JSON.parse(result.content[0].text)
    assert.deepEqual(rows.map(r => r.article), labels.split("+").flatMap(x => expected[x]), id)
    for (const r of rows) {
      const url = new URL(r.url)
      assert.equal(url.origin,"https://www.law.go.kr")
      assert.equal(decodeURI(url.pathname), "/" + (r.kind === "행정규칙" ? r.kind : "법령") + "/" + r.title.replaceAll(" ","") + "/" + r.article)
      assert(r.scope && r.subject)
      if (r.guide) assert(["www.kmcc.go.kr", "pipc.go.kr"].includes(new URL(r.guide.url).hostname))
      if (db) {
        assert(r.text.startsWith(r.article+"("+r.subject+")"))
        assert(r.synced_at && r.law_effective)
      } else {
        assert(!r.text && !r.synced_at)
      }
      documents.add(r.url)
    }
  }
  assert.equal(documents.size,8)
  console.log("stdio OK · 5 tools, 32 questions, 8 " + (db ? "saved articles" : "official links"))
} finally {
  await client.close()
}
