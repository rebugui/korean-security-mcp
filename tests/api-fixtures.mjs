// Test-only preload. Never delegate unexpected requests to the network.
if (process.env.LAW_OC !== "fixture-only") throw new Error("LAW_OC=fixture-only required")

const law = "개인정보 보호법"
const heading = "제29조(안전조치의무)"
const noticeId = "2100000281400"
const network = "정보통신망 이용촉진 및 정보보호 등에 관한 법률"

// Independent catalog. Return all articles even when JO is supplied, as the upstream can do.
const laws = [
  { name: law, id: "009999", mst: "270000", rows: [["29", "안전조치의무"]] },
  { name: law + " 시행령", id: "009998", mst: "270001", rows: [["30", "개인정보의 안전성 확보 조치"]] },
  { name: "위치정보의 보호 및 이용 등에 관한 법률", id: "009997", mst: "270002",
    rows: [["18", "개인위치정보의 수집"], ["19", "개인위치정보의 이용 또는 제공"]] },
  { name: network, id: "009996", mst: "270003", rows: [["22", "접근권한에 대한 동의", "2"]] },
  { name: network + " 시행령", id: "009995", mst: "270004", rows: [["9", "접근권한의 범위 등", "2"]] },
]

globalThis.fetch = async input => {
  const { origin, pathname, searchParams: p } = new URL(input)
  if (origin !== "https://www.law.go.kr" || p.get("OC") !== "fixture-only") {
    throw new Error("Unexpected fixture endpoint or key")
  }
  const target = p.get("target")
  if (pathname === "/DRF/lawSearch.do" && target === "law") {
    const name = p.get("query")?.replaceAll(" ", "")
    const hit = laws.find(item => item.name.replaceAll(" ", "") === name)
    if (!hit) return new Response("<LawSearch><totalCnt>0</totalCnt></LawSearch>")
    const kind = hit.name.endsWith("시행령") ? "대통령령" : "법률"
    return new Response(`<LawSearch><totalCnt>1</totalCnt><law><법령명한글>${hit.name}</법령명한글>
      <법령ID>${hit.id}</법령ID><법령일련번호>${hit.mst}</법령일련번호><법령구분명>${kind}</법령구분명></law></LawSearch>`)
  }
  if (pathname === "/DRF/lawService.do") {
    if (target === "admrul" && p.get("ID") === noticeId) {
      return new Response(`<AdmRulService><행정규칙기본정보><행정규칙일련번호>${noticeId}</행정규칙일련번호>
        <행정규칙명>개인정보의 안전성 확보조치 기준</행정규칙명><시행일자>20260701</시행일자><조문형식여부>Y</조문형식여부></행정규칙기본정보>
        <조문내용><![CDATA[제8조(접속기록의 보관 및 점검) 모의 고시 본문
제9조(악성프로그램 등 방지) 모의 고시 본문
제10조(물리적 안전조치) 모의 고시 본문]]></조문내용></AdmRulService>`)
    }
    if (target === "oldAndNew" && p.get("ID") === laws[0].id) {
      return new Response(`<OldAndNewService><법령명>${law}</법령명>
        <구조문목록><조문><P>${heading} 모의 개정 전</P></조문></구조문목록>
        <신조문목록><조문><P>${heading} 모의 개정 후</P></조문></신조문목록></OldAndNewService>`)
    }
    const hit = laws.find(item => (target === "law" && p.get("MST") === item.mst) ||
      (target === "eflaw" && p.get("ID") === item.id))
    if (hit) {
      const units = hit.rows.map(([num, subject, branch]) => ({
        조문여부: "조문", 조문번호: num, 조문가지번호: branch ?? "0", 조문제목: subject,
        조문내용: `제${num}조${branch ? "의" + branch : ""}(${subject}) 모의 법률 본문`,
      }))
      return Response.json({ 법령: {
        기본정보: { 법령명_한글: hit.name, 법령ID: hit.id, 시행일자: "20260101", 공포일자: "20250101" },
        조문: { 조문단위: units },
      } })
    }
  }
  throw new Error("Unexpected API fixture request")
}
