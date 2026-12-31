import { Client } from "@modelcontextprotocol/sdk/client/index.js"
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js"

const live = process.argv[2] === "--live"
const entry = process.argv[live ? 3 : 2] ?? "build/index.js"
const key = live ? process.env.LAW_OC?.trim() : "fixture-only"
if (!key || (live && key === "fixture-only")) {
  console.error("실측 미실행 · 서버 환경변수 LAW_OC에 승인된 인증키가 필요합니다.")
  process.exit(2)
}

const lawName = "개인정보 보호법"
const article = { lawName, jo: "제29조" }
const checks = [
  ["security_basis", { topic: "위치정보법 제19조" }, ["제19조", "www.law.go.kr"]],
  ["get_law_text", article, ["제29조", "안전조치의무"], ["모의 법률 본문"]],
  ["get_admin_rule", { id: "2100000281400", jo: "제8조" },
    ["개인정보의 안전성 확보조치 기준", "제8조", "접속기록의 보관 및 점검"], ["모의 고시 본문"]],
  // The most recent amendment need not change article 29.
  ["compare_old_new", live ? { lawName } : article, ["[개정 전]", "[개정 후]"], ["모의 개정 전", "모의 개정 후"]],
  ["verify_citations", { text: "「개인정보 보호법」 제29조(안전조치의무)" },
    ["[VERIFIED]", "✓ 1 실존", "실존 · 제목 일치"]],
]

const client = new Client({ name: "ksec-api-check", version: "1" })
const preload = live ? [] : ["--import", new URL("./api-fixtures.mjs", import.meta.url).href]
let step = "연결"
try {
  await client.connect(new StdioClientTransport({
    command: process.execPath, args: [...preload, entry], env: { LAW_OC: key }, stderr: "ignore",
  }))
  for (const [name, args, markers, fixtureMarkers = []] of checks) {
    step = name
    const result = await client.callTool({ name, arguments: args })
    const text = result.content.map(item => item.text).join("\n")
    const expected = live ? markers : markers.concat(fixtureMarkers)
    if (name === "get_law_text" || name === "compare_old_new") {
      const title = text.match(/^법령명: (.+)$/m)?.[1]
      if (title?.replace(/\s/g, "") !== lawName.replace(/\s/g, "")) throw new Error()
    }
    if (name === "compare_old_new" && !/\[개정 (전|후)\]\n\S/.test(text)) throw new Error()
    if (result.isError || text.includes("[NOT_FOUND]") || !expected.every(marker => text.includes(marker)) ||
        (!live && text.includes(key))) {
      throw new Error()
    }
    console.log("stdio OK · " + name)
  }
  if (!live) {
    const topics = [
      "앱에서 마이크 권한을 요청할 때 무엇을 알려야 하나요?",
      "상담원이 고객 정보를 열람한 기록은 얼마나 보관해야 하나요?",
      "개인정보가 담긴 외장 SSD를 협력사에 가져갈 때 반출 절차가 필요한가요?",
      "위치정보법 제18조", "위치정보법 제19조", "개인정보의 안전성 확보조치 기준 제9조",
    ]
    const urls = new Set()
    for (const topic of topics) {
      step = "security_basis"
      const result = await client.callTool({ name: step, arguments: { topic } })
      const rows = JSON.parse(result.content[0].text)
      if (!rows.length) throw new Error()
      for (const row of rows) {
        const notice = row.kind === "행정규칙"
        step = notice ? "get_admin_rule" : "get_law_text"
        if (row.next.name !== step || row.next.arguments.jo !== row.article) throw new Error()
        if (notice ? row.next.arguments.id !== "2100000281400" : row.next.arguments.lawName !== row.title) throw new Error()
        const body = await client.callTool(row.next)
        const text = body.content[0].text
        if (body.isError || ![row.title, row.article, row.subject].every(s => text.includes(s)) ||
            text.match(/모의 (법률|고시) 본문/g)?.length !== 1 || /search_law|search_all/.test(text)) throw new Error()
        urls.add(row.url)
      }
    }
    if (urls.size !== 9) throw new Error()
    const missing = await client.callTool({ name: "get_law_text", arguments: { lawName, jo: "제999조" } })
    if (!missing.isError || /search_law|search_all|모의 법률 본문/.test(missing.content[0].text)) throw new Error()
    console.log("stdio OK · 9 linked articles, 1 missing article")
  }
  console.log(live ? "인증 API 실측 4건 통과" : "인증 API 모의 응답 4건 통과")
} catch {
  // The transport or upstream error may contain the authenticated request URL.
  console.error(`stdio 실패 · ${step} · ${live ? "실시간" : "모의"} 응답을 확인할 수 없습니다.`)
  process.exitCode = 1
} finally {
  await client.close()
}
