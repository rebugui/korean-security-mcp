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
  ["가상통신망법 제22조의2", []],
  ["개인정보 보호법 제29조와 제30조", []],
  ["직원이 본인 계정으로 회원 정보를 조회한 기록", ["privacy", "privacyDecree", "logs"]],
  ["환자가 본인 진료 내역을 직접 열람한 접속기록", []],
  ["태블릿 필기 앱이 일정표를 읽을 때 동의가 필요한가요?", ["permission", "permissionDecree"]],
  ["공개 행사 일정만 담긴 외장 SSD를 다른 행사장에 반출해도 되나요?", []],
] as const)("범위 · %s", (query, expected) => expect(matchBasis(query)).toEqual(expected))
