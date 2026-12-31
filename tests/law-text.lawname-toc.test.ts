/** get_law_text. lawName 으로 바로 조회, 목차에 편·장·절 머리 (법제처 law-mcp 대조: get_article_list·get_structure) */
import { beforeEach, describe, expect, it } from "vitest"
import { getLawText } from "../src/tools/law-text.js"
import { lawCache } from "../src/lib/cache.js"
import type { LawApiClient } from "../src/lib/api-client.js"

const units = [
  { 조문여부: "전문", 조문번호: "0", 조문내용: "제1장 총칙" },
  ...Array.from({ length: 12 }, (_, i) => ({ 조문여부: "조문", 조문번호: String(i + 1), 조문제목: `조${i + 1}`, 조문내용: `제${i + 1}조(조${i + 1}) 내용` })),
  { 조문여부: "전문", 조문번호: "0", 조문내용: "제2장 근로계약 <개정 2020.1.1>" },
  ...Array.from({ length: 12 }, (_, i) => ({ 조문여부: "조문", 조문번호: String(i + 13), 조문제목: `조${i + 13}`, 조문내용: `제${i + 13}조(조${i + 13}) 내용` })),
]
const lawJson = JSON.stringify({ 법령: { 기본정보: { 법령명_한글: "근로기준법", 법령ID: "001872", 시행일자: "20260101", 공포일자: "20250101" }, 조문: { 조문단위: units } } })
const searchXml = `<LawSearch><totalCnt>1</totalCnt><law><법령명한글>근로기준법</법령명한글><법령ID>001872</법령ID><법령일련번호>270000</법령일련번호></law></LawSearch>`

describe("get_law_text lawName·목차", () => {
  beforeEach(() => lawCache.clear())
  it("lawName 이면 찾아서 법령ID 로 받고, 목차에 장 머리를 낸다", async () => {
    const asked: Array<Record<string, unknown>> = []
    const client = {
      searchLaw: async () => searchXml,
      getLawText: async (p: Record<string, unknown>) => { asked.push(p); return lawJson },
      fetchApi: async () => "<LawSearch><totalCnt>0</totalCnt></LawSearch>",
    } as unknown as LawApiClient
    const r = await getLawText(client, { lawName: "근로기준법" })
    const t = r.content[0].text
    expect(asked[0].lawId).toBe("001872")
    expect(t).toContain("목차 (총 24개 조문)")
    expect(t).toMatch(/제1장 총칙\n  제1조 조1/)
    expect(t).toMatch(/제2장 근로계약\n  제13조 조13/)
    const part = (await getLawText(client, { lawName: "근로기준법", offset: 12, limit: 2 })).content[0].text
    expect(part).toContain("12번째부터 2개")
    expect(part).toMatch(/제2장 근로계약\n  제13조 조13\n  제14조 조14/)
    expect(part).not.toContain("제1조 조1\n")
  })
})

describe("본문 조회 시 법령명 구분", () => {
  beforeEach(() => lawCache.clear())
  it.each([
    ["개보법 시행령", "개인정보 보호법"],
    ["개인정보 보호법", "개인정보 보호법 시행규칙"],
    ["위치정보법", "근로기준법"],
  ])("%s 요청에 %s만 검색되면 본문까지 조회하지 않는다", async (lawName, other) => {
    let calls = 0
    const client = {
      searchLaw: async () => searchXml.replace("근로기준법", other),
      getLawText: async () => { calls++; return lawJson },
    } as unknown as LawApiClient
    const r = await getLawText(client, { lawName })
    expect(calls).toBe(0)
    expect(r.isError).toBe(true)
    expect(r.content[0].text).toContain("[NOT_FOUND]")
  })
  it.each([
    ["개보법 시행령", "개인정보 보호법 시행령"],
    ["위치정보법", "위치정보의 보호 및 이용 등에 관한 법률"],
    ["정보통신망법", "정보통신망 이용촉진 및 정보보호 등에 관한 법률"],
  ])("%s 약칭은 %s 정식 명칭으로 조회한다", async (lawName, official) => {
    const queries: string[] = []
    const client = {
      searchLaw: async (q: string) => { queries.push(q); return searchXml.replace("근로기준법", official) },
      getLawText: async () => lawJson.replace("근로기준법", official),
      fetchApi: async () => "<LawSearch/>",
    } as unknown as LawApiClient
    const r = await getLawText(client, { lawName })
    expect(queries[0]).toBe(official)
    expect(r.content[0].text).toContain("법령명: " + official)
  })
})

it("법령ID로 저장된 응답이 있어도 현재 법률명으로 조회하면 본문 제명을 확인한다", async () => {
  lawCache.clear()
  const client = {
    searchLaw: async () => searchXml,
    getLawText: async () => lawJson.replace("근로기준법", "근로기준법 시행령"),
    fetchApi: async () => "<LawSearch/>",
  } as unknown as LawApiClient
  const direct = await getLawText(client, { lawId: "001872" })
  expect(direct.content[0].text).toContain("근로기준법 시행령")
  const r = await getLawText(client, { lawName: "근로기준법" })
  expect(r.isError).toBe(true)
  expect(r.content[0].text).toContain("[NOT_FOUND]")
  expect(r.content[0].text).not.toContain("목차")
})
