/** compare_old_new. 조 라벨은 조 머리에서만, 항·호 줄은 앞 조에 딸린다 (법제처 law-mcp 대조 실측: 도로교통법 호 줄이 "제43조"·"조문 2" 로 찍힘) */
import { describe, expect, it } from "vitest"
import { compareOldNew } from "../src/tools/comparison.js"
import type { LawApiClient } from "../src/lib/api-client.js"

const pair = (o: string, n: string) => [o, n]
const rows = [
  pair("<P>제2조(정의) 이 법에서 사용하는 용어의 뜻은 다음과 같다.</P>", "<P>제2조(정의) 이 법에서 사용하는 용어의 뜻은 다음과 같다.</P>"),
  pair("<P>  23. 운전이란 제43조에 따른 …</P>", "<P>  23. 운전이란 제43조·제44조에 따른 …</P>"),
  pair("", "<P>제137조의2(신설 조) 새 조문</P>"),
]
const xml = `<OldAndNewService><법령명>도로교통법</법령명><구조문_기본정보><공포일자>20250101</공포일자></구조문_기본정보><신조문_기본정보><공포일자>20260101</공포일자></신조문_기본정보>`
  + `<구조문목록>${rows.map(r => `<조문>${r[0]}</조문>`).join("")}</구조문목록><신조문목록>${rows.map(r => `<조문>${r[1]}</조문>`).join("")}</신조문목록></OldAndNewService>`
const client = { compareOldNew: async () => xml } as unknown as LawApiClient

describe("compare_old_new 조 라벨", () => {
  it("호 줄은 앞 조(제2조)에 붙고, 본문 속 인용 조(제43조)를 라벨로 쓰지 않으며 <P> 를 걷는다", async () => {
    const t = (await compareOldNew(client, { mst: "1" })).content[0].text
    expect(t).toMatch(/---\n제2조\n---/)
    expect(t).not.toMatch(/---\n제43조\n---/)
    expect(t).not.toContain("조문 2")
    expect(t).not.toContain("<P>")
    expect(t).toMatch(/---\n제137조의2\n---\n\n\[개정 전\] \(신설\)/)
  })
  it("jo 로 한 조만, 없는 조면 바뀐 조 목록", async () => {
    const t = (await compareOldNew(client, { mst: "1", jo: "137의2" })).content[0].text
    expect(t).toContain("제137조의2")
    expect(t).not.toContain("제2조")
    const none = (await compareOldNew(client, { mst: "1", jo: "제5조" })).content[0].text
    expect(none).toContain("바뀐 조: 제2조, 제137조의2")
  })
  it("jo 에 항 꼬리가 붙어도 그 조만 거르고, 조로 못 읽는 jo 는 조회 전에 오류로 낸다", async () => {
    const t = (await compareOldNew(client, { mst: "1", jo: "제137조의2 제1항" })).content[0].text
    expect(t).toContain("제137조의2")
    expect(t).not.toMatch(/---\n제2조\n---/)
    let calls = 0
    const counting = { compareOldNew: async () => { calls++; return xml } } as unknown as LawApiClient
    const bad = await compareOldNew(counting, { mst: "1", jo: "정의" })
    expect(bad.isError).toBe(true)
    expect(bad.content[0].text).toContain("[INVALID_INPUT] jo '정의'")
    expect(calls).toBe(0)
  })
})

describe("신구조문 대조 대상 확인", () => {
  it("법률을 요청했는데 시행령만 검색되면 비교를 보류한다", async () => {
    let calls = 0
    const other = {
      searchLaw: async () => "<LawSearch><law><법령명한글>개인정보 보호법 시행령</법령명한글><법령ID>123</법령ID></law></LawSearch>",
      compareOldNew: async () => { calls++; return xml },
    } as unknown as LawApiClient
    const r = await compareOldNew(other, { lawName: "개인정보 보호법" })
    expect(calls).toBe(0)
    expect(r.isError).toBe(true)
    expect(r.content[0].text).toContain("[NOT_FOUND]")
  })
  it("양쪽에 공백뿐인 조문을 신설과 삭제로 표시하지 않는다", async () => {
    const blank = {
      compareOldNew: async () => xml.replace(/<조문>.*?<\/조문>/g, "<조문><P>  </P></조문>"),
    } as unknown as LawApiClient
    const r = await compareOldNew(blank, { mst: "1" })
    expect(r.isError).toBe(true)
    expect(r.content[0].text).toContain("[NOT_FOUND]")
    expect(r.content[0].text).not.toMatch(/신설|삭제/)
  })
})

it("검색이 맞아도 실제 대조표 법령명이 다르면 보류한다", async () => {
  const wrong = {
    searchLaw: async () => "<LawSearch><law><법령명한글>도로교통법</법령명한글><법령ID>456</법령ID></law></LawSearch>",
    compareOldNew: async () => xml.replace("도로교통법", "도로교통법 시행령"),
  } as unknown as LawApiClient
  const r = await compareOldNew(wrong, { lawName: "도로교통법" })
  expect(r.isError).toBe(true)
  expect(r.content[0].text).toContain("[NOT_FOUND]")
  expect(r.content[0].text).not.toContain("새 조문")
})
