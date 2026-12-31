import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { randomUUID } from "node:crypto"
import { pathToFileURL } from "node:url"
import { DatabaseSync } from "node:sqlite"
import { Server } from "@modelcontextprotocol/sdk/server/index.js"
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js"
import { Client } from "@modelcontextprotocol/sdk/client/index.js"
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js"

const network = "정보통신망 이용촉진 및 정보보호 등에 관한 법률"
const location = "위치정보의 보호 및 이용 등에 관한 법률"
const notice = "개인정보의 안전성 확보조치 기준"
const titles = {
  제22조의2: network, 제9조의2: network + " 시행령",
  제18조: location, 제19조: location,
  제29조: "개인정보 보호법", 제30조: "개인정보 보호법 시행령",
  제8조: notice, 제9조: notice, 제10조: notice,
}
const expected = {
  앱: ["제22조의2", "제9조의2"],
  위치: ["제18조"],
  이용: ["제19조"],
  기록: ["제29조", "제30조", "제8조"],
  방지: ["제29조", "제30조", "제9조"],
  물리: ["제29조", "제30조", "제10조"],
  보류: [],
}
const table = readFileSync("docs/QUESTIONS.md", "utf8")
const cases = [...table.matchAll(/^\| ([ALRMPXU]\d+) \| ([^|\n]+) \| ([^|\n]+) \| [^|\n]+ \|$/gm)]
assert.equal(cases.length, 36)
assert.equal(new Set(cases.map(row => row[1])).size, cases.length)
// 개인정보위 안전성 확보조치 기준 안내서 102쪽, 고시 제10조제3항
const transfers = [
  ["고객 개인정보가 담긴 USB를 사무실 밖으로 가져가면 어떤 절차가 필요한가요?", "물리"],
  ["고객 개인정보가 담기지 않은 USB를 사무실 밖으로 가져가면 어떤 절차가 필요한가요?", "보류"],
  ["개인정보가 없는 USB로 고객 명단을 복사해 반출하면 어떤 절차가 필요한가요?", "물리"],
  ["개인정보를 모두 삭제한 빈 USB도 반출 통제 대상인가요?", "보류"],
]
// 개인정보위 안전성 확보조치 기준 안내서 99쪽, 고시 제9조제2항
const updates = [
  ["회원 정보를 처리하는 서버에 제조사가 취약점 패치를 공지하면 다음 정기 점검까지 미뤄도 되나요?", "방지"],
  ["회원 정보를 처리하는 서버에 제조사가 기능 개선 패치를 공지하면 다음 정기 점검까지 미뤄도 되나요?", "보류"],
  ["개인정보를 처리하지 않는 전시용 PC의 보안 업데이트를 미뤄도 되나요?", "보류"],
  ["개인정보를 처리하는 업무용 PC의 보안 업데이트를 미뤄도 되나요?", "방지"],
]
// 개인정보위 안전성 확보조치 기준 안내서 94~95쪽, 고시 제8조제2항
const downloads = [
  ["상담원이 고객 정보를 다운로드한 경우 사후조치 절차를 정해야 하나요?", "기록"],
  ["상담원이 공개 상품 목록을 다운로드한 경우 사후조치 절차를 정해야 하나요?", "보류"],
  ["상담원이 고객 정보를 다운로드한 경우 사유를 확인해야 하나요?", "기록"],
  ["상담원이 공개 상품 목록을 다운로드한 경우 사유를 확인해야 하나요?", "보류"],
]
// 개인정보위 안전성 확보조치 기준 안내서 101쪽, 고시 제10조제2항
const papers = [
  ["고객 이름과 전화번호가 적힌 신청서를 잠금장치가 있는 곳에 보관해야 하나요?", "물리"],
  ["개인정보가 없는 빈 신청서를 잠금장치가 있는 곳에 보관해야 하나요?", "보류"],
  ["고객 연락처가 적힌 종이 명단은 퇴근할 때 서랍에 넣고 잠가야 하나요?", "물리"],
  ["공개 상품 가격만 적힌 종이 명단은 퇴근할 때 서랍에 넣고 잠가야 하나요?", "보류"],
]
// 개인정보위 안전성 확보조치 기준 안내서 100~101쪽, 고시 제10조제1항
const storageAccess = [
  ["고객 신청서를 따로 보관하는 문서고에 외부인이 출입할 때 절차가 필요한가요?", "물리"],
  ["공개 홍보물만 보관하는 문서고에 외부인이 출입할 때 절차가 필요한가요?", "보류"],
  ["회원 연락처가 적힌 명단을 따로 보관하는 기록실에 청소 직원이 들어가도 되나요?", "물리"],
  ["개인정보를 보관하지 않는 전산실도 출입통제 절차를 마련해야 하나요?", "보류"],
]
const db = process.argv[2]
const entry = process.argv[3] ?? "build/index.js"
const httpClient = new Client({ name: "ksec-http-compare", version: "1" })
let http, snapshot
const client = new Client({ name: "ksec-integration", version: "1" })
try {
  if (db) {
    // Bind only for this test. Use the same build as the stdio child, including installed packages.
    const base = pathToFileURL(entry)
    const { listenHttp } = await import(new URL("./http.js", base))
    const { registerTools } = await import(new URL("./tool-registry.js", base))
    snapshot = new DatabaseSync(db, { readOnly: true })
    const token = randomUUID()
    process.env.KSEC_DB = db
    delete process.env.LAW_OC
    process.env.KSEC_HTTP_TOKEN = token
    http = await listenHttp(() => {
      const server = new Server({ name: "ksec-test", version: "1" }, { capabilities: { tools: {} } })
      registerTools(server, "")
      return server
    }, 0)
    const url = new URL("http://127.0.0.1:" + http.address().port + "/mcp")
    await httpClient.connect(new StreamableHTTPClientTransport(url, {
      requestInit: { headers: { Authorization: "Bearer " + token } },
    }))
  }
  await client.connect(new StdioClientTransport({
    command: process.execPath, args: [entry, ...(db ? ["--offline", db] : [])],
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
  const saved = new Set()
  const questions = cases.map(([, id, topic, labels]) => [id, topic, labels])
  for (const [topic, label] of [...transfers, ...updates, ...downloads, ...papers, ...storageAccess]) questions.push([topic, topic, label])
  for (const [id, topic, labels] of questions) {
    const request = { name: "security_basis", arguments: { topic, include_text: true } }
    const result = await client.callTool(request)
    if (db) {
      const response = await httpClient.callTool(request)
      assert(!response.isError, id)
      assert.deepEqual(response.content, result.content, id + " HTTP/stdio")
    }
    assert(!result.isError, id + result.content[0].text)
    const rows = JSON.parse(result.content[0].text)
    assert.deepEqual(rows.map(r => r.article), labels.split("+").flatMap(x => expected[x]), id)
    for (const r of rows) {
      assert.equal(r.title, titles[r.article], id)
      assert(!r.next, id)
      if (r.kind === "행정규칙") {
        assert.equal(r.edition.id, "2100000281400")
        assert.equal(r.edition.effective, "20260701")
        assert.equal(r.edition.url, "https://www.law.go.kr/LSW/admRulLsInfoP.do?admRulSeq=" + r.edition.id)
      } else assert(!r.edition)
      if (db && !documents.has(r.url)) {
        const stored = snapshot.prepare("SELECT payload, synced_at FROM snapshot WHERE title = ? AND article = ?").get(r.title, r.article)
        const original = stored && JSON.parse(stored.payload)
        assert.equal(r.synced_at, stored?.synced_at, id)
        assert.equal(r.text, original?.text, id)
        for (const field of ["law_effective", "promulgated", "effective"]) {
          assert.equal(r[field] ?? null, original?.[field] ?? null, id + " " + field)
        }
        const selected = await client.callTool({ name: "security_basis", arguments: { topic: r.title + " " + r.article } })
        const [row] = JSON.parse(selected.content[0].text)
        assert.equal(row.next.name, "security_basis")
        const opened = await client.callTool(row.next)
        assert.deepEqual(JSON.parse(opened.content[0].text), [r], id + " offline next")
      }
      const url = new URL(r.url)
      assert.equal(url.origin,"https://www.law.go.kr")
      assert.equal(decodeURI(url.pathname), "/" + (r.kind === "행정규칙" ? r.kind : "법령") + "/" + r.title.replaceAll(" ","") + "/" + r.article)
      assert(r.scope && r.subject)
      if (r.guide) assert(["www.kmcc.go.kr", "pipc.go.kr"].includes(new URL(r.guide.url).hostname))
      if (db && r.article === "제19조" && !r.text) {
        assert.match(r.status, /저장된 본문 없음/)
        assert(!r.synced_at)
      } else if (db) {
        saved.add(r.url)
        assert(r.text.startsWith(r.article+"("+r.subject+")"))
        assert(r.synced_at && r.law_effective)
      } else {
        assert(!r.text && !r.synced_at)
      }
      documents.add(r.url)
    }
  }
  assert.equal(documents.size, 9)
  if (db) {
    assert(saved.size === 8 || saved.size === 9)
    console.log(`HTTP = stdio · ${questions.length} questions, ${saved.size} stored texts and dates`)
  }
  console.log(`stdio OK · 5 tools, ${questions.length} questions, ${documents.size} links, ${saved.size} saved articles`)
} finally {
  await Promise.all([client.close(), httpClient.close()])
  http?.close()
  snapshot?.close()
}
