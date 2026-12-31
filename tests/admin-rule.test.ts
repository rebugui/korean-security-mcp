import { expect, test } from "vitest"
import { getAdminRule } from "../src/tools/admin-rule.js"
import type { LawApiClient } from "../src/lib/api-client.js"

test("select only the requested article from a synthetic notice", async () => {
  const id = "2100000000000"
  const client = {
    getAdminRule: async () => `<AdmRulService><행정규칙기본정보>
      <행정규칙일련번호>${id}</행정규칙일련번호><행정규칙명>모의 고시</행정규칙명>
      <조문형식여부>Y</조문형식여부></행정규칙기본정보>
      <조문내용><![CDATA[제8조(시험용 기록) 앞 조문
제9조(시험용 방지) 요청한 내용
제10조(시험용 보호) 다음 조문]]></조문내용></AdmRulService>`,
  } as unknown as LawApiClient
  const result = await getAdminRule(client, { id, jo: "제9조" })
  const text = result.content[0].text
  expect(text).toContain("요청한 내용")
  expect(text).not.toMatch(/앞 조문|다음 조문/)
})

test("검토한 고시 판본과 응답의 일련번호·시행일·제목이 다르면 보류하고 재조회한다", async () => {
  const id = "2100000281400"
  const title = "개인정보의 안전성 확보조치 기준"
  const doc = (seq: string, date: string, name: string) => `<AdmRulService>
    <행정규칙일련번호>${seq}</행정규칙일련번호><시행일자>${date}</시행일자>
    <행정규칙명>${name}</행정규칙명><조문형식여부>Y</조문형식여부>
    <조문내용>제8조(접속기록의 보관 및 점검) 시험용 내용</조문내용></AdmRulService>`
  const queue = [
    doc("2100000000001", "20260701", title), doc(id, "20240101", title),
    doc(id, "20260701", "다른 고시"), doc("", "", title), doc(id, "20260701", title),
  ]
  const client = { getAdminRule: async () => queue.shift() } as unknown as LawApiClient
  for (let i = 0; i < 4; i++) {
    const r = await getAdminRule(client, { id, jo: "제8조" })
    expect(r.isError).toBe(true)
    expect(r.content[0].text).toContain("[NOT_FOUND]")
    expect(r.content[0].text).not.toContain("시험용 내용")
  }
  expect((await getAdminRule(client, { id, jo: "제8조" })).content[0].text).toContain("시험용 내용")
})
