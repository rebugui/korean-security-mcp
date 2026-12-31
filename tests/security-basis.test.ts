import { readFileSync } from "node:fs"
import { expect, test } from "vitest"
import { matchBasis } from "../src/tools/security-basis.js"

const principal = ["permission", "location", "locationUse", "privacy", "logs"]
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
  ["위치정보법 제19조의 GPS 수집은?", ["locationUse"]],
  ["망법 제22조의2제1항", ["permission"]],
  ["개인정보 보호법 제29조와 제30조", []],
  ["직원이 본인 계정으로 회원 정보를 조회한 기록", ["privacy", "privacyDecree", "logs"]],
  ["환자가 본인 진료 내역을 직접 열람한 접속기록", []],
  ["태블릿 필기 앱이 일정표를 읽을 때 동의가 필요한가요?", ["permission", "permissionDecree"]],
  ["공개 행사 일정만 담긴 외장 SSD를 다른 행사장에 반출해도 되나요?", []],
] as const)("범위 · %s", (query, expected) => expect(matchBasis(query)).toEqual(expected))

// 위치정보법 해설서(2022.6) 제18조·제19조. 처리 행위와 동의 취득 여부를 구분한다.
test.each([
  ["위치기반서비스사업자가 직접 수집하지 않고 이미 받은 개인위치정보를 이용해 맛집을 추천하려면?", ["locationUse"]],
  ["위치정보사업자가 개인위치정보를 수집만 하고 제3자에게 제공하지 않는 경우 수집 동의는?", ["location"]],
  ["위치정보사업자가 직접 수집한 개인위치정보를 이용하지 않는 경우에도 수집 동의가 필요한가요?", ["location"]],
  ["위치기반서비스사업자가 개인위치정보를 직접 수집하지 않고 회원이 지정한 가족에게 제공할 때 필요한 동의는?", ["locationUse"]],
  ["개인위치정보를 수집하고 그 개인위치정보를 이용하지만 제3자에게 제공하지 않을 때 어떤 동의가 필요한가요?", ["location", "locationUse"]],
  ["개인위치정보를 수집하고 제3자에게 제공할 때 제공 동의를 받지 않으면 어떻게 되나요?", ["location", "locationUse"]],
  ["위치기반서비스사업자가 개인위치정보를 직접 수집하지 않고 제3자에게 제공하지도 않지만 서비스에 이용하면 어떤 동의가 필요한가요?", ["locationUse"]],
  ["개인위치정보를 수집해서 서비스에 이용하지만 제3자에게는 제공하지 않습니다. 필요한 동의는?", ["location", "locationUse"]],
  ["위치기반서비스사업자가 개인위치정보를 수집은 하지 않고 이용만 할 때 동의는?", ["locationUse"]],
  ["위치정보사업자가 개인위치정보를 수집하되 제3자에게 따로 제공하지 않으면 어떤 동의가 필요한가요?", ["location"]],
  ["개인위치정보를 제3자에게 제공하지 않습니다.", []],
] as const)("개인위치정보 처리 단계 · %s", (query, expected) => expect(matchBasis(query)).toEqual(expected))

// 개인정보위 안전성 확보조치 기준 안내서(2026.11) 91쪽, 고시 제8조
test.each([
  ["직원이 사내 포털에서 자신의 급여명세서를 조회한 접속기록도 보관해야 하나요?", []],
  ["인사팀 직원이 다른 직원의 급여명세서를 조회한 접속기록도 보관해야 하나요?", ["privacy", "privacyDecree", "logs"]],
  ["고객이 직접 자신의 배송지를 변경한 접속기록은 몇 년 보관하나요?", []],
  ["고객센터 상담원이 고객 요청으로 배송지를 변경한 접속기록은 몇 년 보관하나요?", ["privacy", "privacyDecree", "logs"]],
  ["고객이 자신의 주문 내역을 조회한 접속기록을 관리자가 점검해야 하나요?", []],
  ["관리자가 고객의 주문 내역을 조회한 접속기록을 점검해야 하나요?", ["privacy", "privacyDecree", "logs"]],
  ["상담원이 고객 본인의 정보를 조회한 접속기록은 얼마나 보관하나요?", ["privacy", "privacyDecree", "logs"]],
  ["직원이 회원 본인의 연락처를 변경한 접속기록도 점검하나요?", ["privacy", "privacyDecree", "logs"]],
  ["회원이 본인 계정으로 로그인한 접속기록을 관리자가 점검해야 하나요?", []],
  ["고객이 마이페이지에서 자신의 배송지를 수정한 접속기록도 보관해야 하나요?", []],
  ["상담원이 관리자 화면에서 고객의 배송지를 수정한 접속기록도 보관해야 하나요?", ["privacy", "privacyDecree", "logs"]],
  ["인사 담당자가 급여 시스템에서 다른 직원의 급여명세서를 조회한 접속기록도 보관해야 하나요?", ["privacy", "privacyDecree", "logs"]],
] as const)("접속기록의 행위자 · %s", (query, expected) => expect(matchBasis(query)).toEqual(expected))

// 개인정보위 안전성 확보조치 기준 안내서(2026.11) 94~95쪽, 고시 제8조제2항
const downloadBasis = ["privacy", "privacyDecree", "logs"]
test.each([
  ["개인정보취급자가 내려받은 고객 명단의 사후조치 절차는 어떻게 정하나요?", downloadBasis],
  ["직원이 환자 명단을 다운로드한 상황은 내부 관리계획에 어떻게 반영하나요?", downloadBasis],
  ["상담원이 고객센터에서 공개 설명서를 대량 다운로드한 내역을 점검해야 하나요?", []],
  ["개인정보취급자가 공개 양식을 내려받은 사유도 조사하나요?", []],
  ["상담원이 개인정보가 포함되지 않은 양식을 대량 내려받으면 이유를 조사하나요?", []],
  ["상담원이 개인정보가 없던 양식에 고객 명단을 채운 뒤 다운로드한 내역도 점검해야 하나요?", downloadBasis],
  ["회원이 자신의 주문 내역을 다운로드한 이유까지 조사해야 하나요?", []],
  ["상담원이 회원의 주문 내역을 다운로드한 이유까지 조사해야 하나요?", downloadBasis],
  ["관리자가 상담원 명단을 다운로드한 사유를 확인해야 하나요?", downloadBasis],
  ["상담원이 개인정보 처리방침을 다운로드한 사유를 확인해야 하나요?", []],
  ["직원이 회원 이메일 주소를 다운로드한 사유를 점검하나요?", downloadBasis],
  ["개인정보처리시스템에서 개인정보가 없는 빈 양식을 다운로드한 사유도 점검해야 하나요?", []],
  ["직원이 개인정보를 내려받은 경우 후속 조치 절차를 어떻게 정하나요?", downloadBasis],
] as const)("개인정보 다운로드 점검 · %s", (query, expected) => expect(matchBasis(query)).toEqual(expected))

// 개인정보위 안전성 확보조치 기준 안내서(2026.11) 102쪽, 고시 제10조제3항
const mediaBasis = ["privacy", "privacyDecree", "physical"]
test.each([
  ["개인정보가 저장되지 않은 외장 SSD도 반입을 통제해야 하나요?", []],
  ["개인정보가 저장된 외장 SSD도 반입을 통제해야 하나요?", mediaBasis],
  ["개인정보가 없던 USB에 환자 명단을 저장한 뒤 반출할 때 절차가 필요한가요?", mediaBasis],
  ["고객 명단을 모두 지운 빈 USB를 반출할 때도 통제해야 하나요?", []],
  ["고객 명단을 일부만 삭제한 USB를 반출할 때도 통제해야 하나요?", mediaBasis],
  ["개인정보가 없는 USB와 고객 명단이 든 외장하드를 함께 반출해도 되나요?", mediaBasis],
  ["상담원이 개인정보가 없는 USB를 반출해도 되나요?", []],
  ["개인정보가 없는 빈 USB를 고객에게 반출해도 되나요?", []],
  ["고객 명단을 담지 않은 USB도 반출 통제 대상인가요?", []],
  ["개인정보를 저장하지 않은 USB도 반출 통제 대상인가요?", []],
  ["개인정보를 모두 삭제한 줄 알았지만 남아 있는 USB도 반출 통제 대상인가요?", mediaBasis],
] as const)("반출입 시 매체의 내용 · %s", (query, expected) => expect(matchBasis(query)).toEqual(expected))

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
  ["위치정보법 제19조를 보여줘", ["locationUse"]],
  ["위치정보법 제19조 원칙은?", ["locationUse"]],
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

test.each([
  ["위치정보법 제20조의 적용 범위", []],
  ["문서 편집기에서 도형의 위치를 좌표로 지정하면 인쇄할 때도 그 자리에 나오나요?", []],
  ["바다 위에서 선박용 GPS 안테나의 수신 감도가 떨어지는 이유가 뭔가요?", []],
  ["슬라이드에서 텍스트 상자의 위치를 숫자로 지정할 수 있나요?", []],
  ["회원의 GPS 좌표를 수집해 지도 위 도형으로 표시할 때 어떤 동의가 필요하죠?", ["location"]],
  ["위치정보법", ["location", "locationUse"]],
  ["이용자 위치정보를 수집할 때 이용약관에 무엇을 적나요?", ["location"]],
  ["이미 수집한 개인위치정보를 광고에 활용하는 동의는?", ["locationUse"]],
  ["위치정보를 수집하고 제3자에게 제공하려면?", ["location", "locationUse"]],
  ["위치 권한 팝업에서 GPS의 필요성을 어떻게 알려야 하나요?", ["permission", "permissionDecree"]],
  ["수집한 회원 좌표를 가족에게 전송하면 통보해야 하나요?", ["locationUse"]],
] as const)("위치정보 처리 단계 · %s", (query, expected) => expect(matchBasis(query)).toEqual(expected))

// 개인정보위 안전성 확보조치 기준 안내서 99쪽 · 고시 제9조제2항
test.each([
  ["개인정보처리시스템에 대해 제조사가 긴급 보안 갱신을 공지하면 즉시 적용해야 하나요?", true],
  ["고객정보를 처리하는 서버의 OS 제작사가 보안 취약점 패치를 공지했습니다. 다음 정기 점검까지 기다려도 될까요?", true],
  ["회원 정보를 처리하는 PC에서 보안 패치를 적용하지 않아도 되나요?", true],
  ["개인정보를 처리하지 않는 PC와 회원 정보를 처리하는 서버의 보안 업데이트 시점은?", true],
  ["개인정보 처리를 하지 않는 PC의 보안 패치 시점은?", false],
  ["개인정보 미처리 서버도 보안 업데이트를 해야 하나요?", false],
  ["개인정보를 처리하지도 않는 PC의 보안 업데이트 시점은?", false],
  ["회원 정보를 안 다루는 전시용 PC의 취약점 패치 시점은?", false],
] as const)("보안 업데이트 · %s", (query, relevant) => {
  expect(matchBasis(query)).toEqual(relevant ? ["privacy", "privacyDecree", "malware"] : [])
})

// 개인정보위 안전성 확보조치 기준 안내서 101쪽 · 고시 제10조제2항
const lockedStorage = ["privacy", "privacyDecree", "physical"]
test.each([
  ["방문자의 이름과 연락처가 적힌 출입대장을 잠금장치가 있는 곳에 보관해야 하나요?", lockedStorage],
  ["아직 아무도 작성하지 않은 빈 출입대장을 잠금장치가 있는 곳에 보관해야 하나요?", []],
  ["회원의 전화번호가 인쇄된 명단을 잠그지 않은 서랍에 넣어도 될까요?", lockedStorage],
  ["직원이 공개 상품 목록을 출력해 잠그지 않은 서랍에 넣어도 될까요?", []],
  ["고객 신청서에 개인정보가 전혀 없는데도 잠금 보관해야 하나요?", []],
  ["개인정보가 없는 고객 신청서도 잠금 보관해야 하나요?", []],
  ["개인정보가 포함되지 않은 고객 신청서를 잠금 보관해야 하나요?", []],
  ["고객용 빈 신청서도 잠금 보관해야 하나요?", []],
  ["빈 신청서에 고객 이름과 연락처를 작성한 뒤 잠금 보관해야 하나요?", lockedStorage],
  ["개인정보가 든 종이 문서를 잠금장치 없는 캐비닛에 보관해도 되나요?", lockedStorage],
  ["상담원이 고객에게 나눠 줄 빈 신청서를 열린 선반에 두어도 될까요?", []],
  ["고객이 이름을 적어 제출한 신청서를 열린 선반에 두어도 될까요?", lockedStorage],
  ["회원에게 배포할 빈 신청서도 잠금장치가 있는 곳에 보관해야 하나요?", []],
  ["상담원이 보관하는 미작성 고객 신청서도 잠금 보관해야 하나요?", []],
  ["회원 정보가 든 전자문서 파일에 암호로 잠금 설정을 해야 하나요?", ["privacy", "privacyDecree"]],
] as const)("서류 잠금 보관 · %s", (query, expected) => expect(matchBasis(query)).toEqual(expected))

// 개인정보위 안전성 확보조치 기준 안내서 100~101쪽 · 고시 제10조제1항
test.each([
  ["환자 진료기록을 따로 보관하는 의무기록실에 수리기사가 들어와도 되나요?", true],
  ["환자용 안내문만 보관하는 자료보관실에 수리기사가 들어와도 되나요?", false],
  ["개인정보가 저장되지 않은 서버실에도 출입통제 절차가 필요한가요?", false],
  ["개인정보를 저장하는 서버실에도 출입통제 절차가 필요한가요?", true],
  ["개인정보를 보관하는 서고에는 방문객이 자유롭게 드나들어도 되나요?", true],
  ["직원 인사기록을 보관하는 자료보관실에 외부인이 들어가도 되나요?", true],
  ["개인정보를 보관하는 별도 장소에 외부인이 출입하려면 어떻게 하나요?", true],
  ["개인정보를 보관하지 않는 전산실도 출입을 통제해야 하나요?", false],
  ["개인정보가 들어 있는 자료보관실은 어떤 소화기를 쓰나요?", false],
  ["고객이 매장에 들어올 때 출입통제 절차를 마련해야 하나요?", false],
] as const)("개인정보 보관 장소 출입 · %s", (query, relevant) => {
  expect(matchBasis(query)).toEqual(relevant ? ["privacy", "privacyDecree", "physical"] : [])
})
