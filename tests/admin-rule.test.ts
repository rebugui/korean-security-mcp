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
