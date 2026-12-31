// Test-only preload. Never delegate unexpected requests to the network.
if (process.env.LAW_OC !== "fixture-only") throw new Error("LAW_OC=fixture-only required")

const law = "개인정보 보호법"
const heading = "제29조(안전조치의무)"
const noticeId = "2100000000000"
const lawId = "009999"
const mst = "270000"

globalThis.fetch = async input => {
  const { origin, pathname, searchParams: p } = new URL(input)
  if (origin !== "https://www.law.go.kr" || p.get("OC") !== "fixture-only") {
    throw new Error("Unexpected fixture endpoint or key")
  }
  const target = p.get("target")
  if (pathname === "/DRF/lawSearch.do" && target === "law" && p.get("query")?.replaceAll(" ", "") === "개인정보보호법") {
    return new Response(`<LawSearch><totalCnt>1</totalCnt><law><법령명한글>${law}</법령명한글>
      <법령ID>${lawId}</법령ID><법령일련번호>${mst}</법령일련번호><법령구분명>법률</법령구분명></law></LawSearch>`)
  }
  if (pathname === "/DRF/lawService.do") {
    if (target === "admrul" && p.get("ID") === noticeId) {
      return new Response(`<AdmRulService><행정규칙기본정보><행정규칙일련번호>${noticeId}</행정규칙일련번호>
        <행정규칙명>개인정보의 안전성 확보조치 기준</행정규칙명><조문형식여부>Y</조문형식여부></행정규칙기본정보>
        <조문내용><![CDATA[제8조(접속기록의 보관 및 점검) 모의 고시 본문
제9조(악성프로그램 등 방지) 인접 조문]]></조문내용></AdmRulService>`)
    }
    if (target === "oldAndNew" && p.get("ID") === lawId) {
      return new Response(`<OldAndNewService><법령명>${law}</법령명>
        <구조문목록><조문><P>${heading} 모의 개정 전</P></조문></구조문목록>
        <신조문목록><조문><P>${heading} 모의 개정 후</P></조문></신조문목록></OldAndNewService>`)
    }
    if ((target === "law" && p.get("MST") === mst) || (target === "eflaw" && p.get("ID") === lawId)) {
      return Response.json({ 법령: {
        기본정보: { 법령명_한글: law, 법령ID: lawId, 시행일자: "20260101", 공포일자: "20250101" },
        조문: { 조문단위: [{ 조문여부: "조문", 조문번호: "29", 조문제목: "안전조치의무", 조문내용: heading + " 모의 법률 본문" }] },
      } })
    }
  }
  throw new Error("Unexpected API fixture request")
}
