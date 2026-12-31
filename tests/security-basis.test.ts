import { readFileSync } from "node:fs"
import { expect, test } from "vitest"
import { matchBasis } from "../src/tools/security-basis.js"

const principal = ["permission", "location", "privacy", "logs"]
const labels: Record<string, string[]> = {
  A: ["permission"], G: ["location"], P: ["privacy"], PR: ["privacy", "logs"], X: [],
}
const oldCases = ["acceptance", "cases", "holdout", "release_eval"].flatMap(file =>
  readFileSync("tests/data/" + file + ".tsv", "utf8").trim().split("\n").map(line => line.split("\t")))
test("the original question bank is intact", () => expect(oldCases).toHaveLength(102))
test.each(oldCases)("%s · %s", (label, question) => {
  expect(matchBasis(question).filter(key => principal.includes(key))).toEqual(labels[label])
})

test.each([
  ["개보법 시행령 제30조", ["privacyDecree"]],
  ["위치정보법 제19조의 GPS 수집은?", []],
  ["망법 제22조의2제1항", ["permission"]],
  ["개인정보 보호법 제29조와 제30조", []],
  ["직원이 본인 계정으로 회원 정보를 조회한 기록", ["privacy", "privacyDecree", "logs"]],
  ["환자가 본인 진료 내역을 직접 열람한 접속기록", []],
  ["태블릿 필기 앱이 일정표를 읽을 때 동의가 필요한가요?", ["permission", "permissionDecree"]],
  ["공개 행사 일정만 담긴 외장 SSD를 다른 행사장에 반출해도 되나요?", []],
] as const)("범위 · %s", (query, expected) => expect(matchBasis(query)).toEqual(expected))

// Explicit citations from the previous server take priority over subject keywords.
test.each([
  ["개인정보 보호법 제29조의 내용은?", ["privacy"]],
  ["안전성 확보조치 기준 제9조를 보여줘", ["malware"]],
  ["정보통신망법 제22조의2 내용은?", ["permission"]],
  ["개인정보 보호법 시행령 제30조 내용은?", ["privacyDecree"]],
  ["접속기록 관련 개보법 제29조를 보여 주세요.", ["privacy"]],
  ["정보통신망법 시행령 제9조의2의 원문은?", ["permissionDecree"]],
  ["안전성 확보조치 기준 10조에 어떤 내용이 있나요?", ["physical"]],
  ["위치정보법 제18조의 주요 내용은 무엇인가요?", ["location"]],
  ["망법 제 22 조의 2 를 설명해 주세요.", ["permission"]],
  ["「정보통신망법」 제22조의2 제1항을 알려주세요.", ["permission"]],
  ["개인정보 보호법 제15조의 내용은?", []],
  ["위치정보법 제19조를 보여줘", []],
  ["위치정보법 제19조 원칙은?", []],
  ["위치정보법 제180조가 GPS 수집 근거인가요?", []],
  ["개인정보 보호법 제29조의2에 안전조치가 있나요?", []],
  ["정보통신망법 제22조의20도 앱 권한을 다루나요?", []],
  ["개인정보 보호법 시행령 제29조의 안전조치 내용은?", []],
  ["신용정보법 제29조에서 접속기록을 규정하나요?", []],
  ["가상통신망법 제22조의2", []],
  ["개보법 제29조와 제30조의 안전조치를 비교해줘", []],
  ["위치정보법 제18조와 정보통신망법 제22조의2의 차이는?", []],
  ["상담원이 고객 정보를 열람한 접속기록은 2년간 보관하나요?", ["privacy", "privacyDecree", "logs"]],
  ["매출 2조원인 회사의 접속기록 보관 기간은?", ["privacy", "privacyDecree", "logs"]],
  ["개보법", ["privacy"]],
  ["통신망법 시행령", ["permissionDecree"]],
  ["안전성 확보조치 기준", ["logs", "malware", "physical"]],
  ["위치정보법 시행령", []],
] as const)("문서와 조문 · %s", (query, expected) => expect(matchBasis(query)).toEqual(expected))
