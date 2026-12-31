import { z } from "zod"
import type { McpTool } from "../lib/types.js"
import { readArticle } from "../lib/security-store.js"
import { references as law, safeguardsEdition } from "./security-catalog.js"

type Key = keyof typeof law
const norm = (s: string) => s.toLowerCase().replace(/\s+/g, "")
const keys = Object.keys(law) as Key[]
const aliases = new Map([
  ["개보법", law.privacy.title], ["pipa", law.privacy.title],
  ["망법", law.permission.title], ["통신망법", law.permission.title],
  ["정보통신망법", law.permission.title], ["위치정보법", law.location.title],
  ["안전성확보조치기준", law.logs.title],
])

function byTitle(name: string): Key[] {
  const base = name.replace(/시행령$/, "")
  const title = norm(aliases.get(base) ?? base) + name.slice(base.length)
  return keys.filter(k => norm(law[k].title) === title)
}

// Preserve word boundaries: "가상통신망법" is not the alias "통신망법".
function citation(topic: string): Key[] | undefined {
  const refs = [...topic.matchAll(/(?:제\s*)?(\d+\s*조(?!원(?!문))(?:\s*의\s*\d+)?)/g)]
  if (!refs.length) {
    const exact = byTitle(norm(topic).replace(/[「」『』]/g, ""))
    return exact.length ? exact : undefined
  }
  if (refs.length !== 1) return []
  const prefix = topic.slice(0, refs[0].index).replace(/[「『]/g, " ").trim().replace(/[」』]$/, "")
  const article = "제" + norm(refs[0][1])
  for (const boundary of prefix.matchAll(/^|\s+/g)) {
    const matches = byTitle(norm(prefix.slice(boundary.index! + boundary[0].length)))
    if (matches.length) return matches.filter(k => law[k].article === article)
  }
  return []
}

function ownActivity(q: string) {
  // 직함이나 사후 점검자보다 실제 처리 대상을 먼저 본다.
  // "본인 계정으로 고객 정보를 조회"에서 계정은 처리 대상이 아니다.
  const ownRecord = /(?:본인|자기|자신)의?(?:개인정보|회원정보|정보|프로필|주소|배송지|연락처|전화번호|급여(?:명세서|내역)?|주문내역|구매내역|진료(?:기록|내역)|의무기록)(?:을|를)?(?:직접)?(?:조회|열람|수정|변경|확인|다운로드|내려받)/
  const activity = q.split(/(?:접속기록|조회이력|열람이력|로그)[을를은는](?=.{0,12}(?:점검|보관|관리|검사))/, 1)[0]
  const staff = /(?:직원|상담원|관리자|담당자|취급자|운영자)(?!에게|한테)/.test(activity)
  // "상담원이 고객 본인의 정보를 조회"에서 본인은 고객을 가리킨다.
  const namedOwner = /(?:회원|이용자|사용자|고객|환자|가입자|정보주체|직원|동료)의?본인/.test(activity)
  if (ownRecord.test(activity) && !namedOwner) return true
  if (staff) return false
  return /(?:회원|이용자|사용자|고객|환자|가입자|정보주체|제가|내가|본인)[이가은는의]?(?:직접)?(?:로그인|(?:본인(?!인증|확인|의?요청)|자기|자신).{0,18}(?:접속|열람|로그인|조회))|본인이(?:직접)?(?:접속|조회|열람)/.test(q)
}

// 이용자·이용약관은 이용 행위를 가리키지 않는다. 이미 수집한 자료의 이용과
// 수집 동의 자체를 함께 묻는 경우에도 단계별 근거를 구분한다.
function locationStages(q: string, permissionOnly: boolean): Key[] {
  // 행위 자체의 부정만 가린다. "제공 동의를 받지 않고"나 다른 절의 이용은 남긴다.
  const excluded = /(?:제3자(?:에게|한테|에|로)?(?:는|도)?(?:별도로|따로|이를|직접)?)?(?:수집|이용|활용|제공|공유|전송|전달)(?:은|을|도|이)?(?:하지(?:는|도)?않|없(?:이|고|는))/g
  const stages = q.replace(excluded, " ")
  const action = stages.replace(/이용자|이용약관|서비스제공자|제공업체/g, "")
  const use = /위치정보(?:의|를)?이용|서비스에이용|이용동의|이용하려|이용만|활용/.test(action) ||
    (action.includes("위치기반서비스사업자") && /추천|이용|제공/.test(action))
  const share = /제3자|제공사실|제공동의|제공통보|공유|에게(?:도)?(?:전송|전달|제공|보내)|위치정보(?:를|의)?제공/.test(action)
  const collection = /수집(?!한|된|해둔|하여둔|이후|후)|직접모으/.test(stages)
  if (use || share) return collection ? ["location", "locationUse"] : ["locationUse"]
  // 부정한 행위만 남은 질문에 기본값인 수집 조문을 붙이지 않는다.
  if (stages !== q && !collection && !stages.includes("수집")) return []
  if (permissionOnly && !/수집|저장|전송|서버/.test(stages)) return []
  return ["location"]
}

function mentionsPersonalData(q: string) {
  return (/개인정보|고객|회원|환자|급여|주문자|상담원|가입자|계약자|주민등록번호|인사시스템|예금주|학생|학번|운전면허번호|인적사항|인사정보/.test(q) ||
    (/(신청인|지원자|임직원)/.test(q) && /서류|명단|신상|이력서|정보/.test(q)))
}

function concernsMalware(q: string) {
  if (q === "악성프로그램방지") return true
  const update = /보안(?:패치|업데이트|갱신)|취약점(?:수정|보완)?패치/.test(q)
  if (!update && !/악성코드|악성프로그램|백신프로그램|보안소프트웨어|백신.{0,10}(?:갱신|업데이트|검사|설치|치료|최신)/.test(q)) return false

  // 처리하지 않는 자료만 지운다. 다른 시스템의 처리나 패치 미적용은 남긴다.
  const data = /(?:(?:고객|회원|환자|학생|가입자|직원)의?)?(?:개인정보|정보)[가를는도]?(?:전혀|하나도|일절)?/g
  const absent = /^(?:없는|없음|들어있지않|포함하지않|미처리|미취급)/
  const notHandled = /^(?:(?:처리|취급)를?(?:하지도?않|안하)|다루지도?않|안(?:처리하|취급하|다루))/
  const remaining = q.replace(data, (item, offset) => {
    const state = q.slice(offset + item.length)
    return absent.test(state) || notHandled.test(state) ? " " : item
  })
  return mentionsPersonalData(remaining)
}

function hasPersonalContents(q: string) {
  // 부정된 자료만 제외한다. 새로 복사한 명단이나 다른 매체의 자료는 남긴다.
  const data = /(?:(?:고객|회원|환자|직원|학생|가입자)의?)?(?:개인정보|명단|연락처|정보)[이가을를은는]?/g
  const absent = /^(?:전혀|하나도)?(?:없는|없음|없던|없고|없이|(?:담|담기|저장하|저장되|포함하|포함되|들어있)지않)/
  const removed = /^(?:모두|전부|완전히)(?:삭제한|삭제하고|지운|지우고)(?!줄|것같)/
  const contents = q.replace(data, (item, offset) => {
    const state = q.slice(offset + item.length)
    return absent.test(state) || removed.test(state) ? " " : item
  })
  // 자료를 주고받는 사람은 자료의 내용과 구분한다.
  const roles = /(?:상담원|고객|회원|환자|가입자|학생)(?:이(?!름|메일|력)|가|은|는|에게|한테)/g
  return mentionsPersonalData(contents.replace(roles, " "))
}

// 직함이나 근무 부서만으로 자료에 개인정보가 있다고 추정하지 않는다.
const dataContext = /개인정보(?:처리시스템|처리방침)|고객센터|(?:개인정보취급자|개인정보처리자|개인정보보호책임자|상담원)(?!의?(?:명단|이름|이메일|연락처|전화번호|인적사항))/g

// 제10조제1항의 출입 대상은 개인정보를 따로 보관하는 장소다.
function storageAccess(q: string): "room" | "general" | undefined {
  const room = /전산실|자료실|문서고|서버실|기록실|서고|보관실|보관장소|별도(?:의)?장소/.test(q)
  const entry = /들어(?!있)|출입(?!대장)|방문|입실|드나들/.test(q)
  const control = /출입통제|출입관리/.test(q)
  if (!(room && entry) && !control && !q.includes("출입을통제")) return

  // 보관하지 않는 자료만 지워 다른 자료를 함께 보관하는 경우를 남긴다.
  const contents = q.replace(dataContext, " ")
    .replace(/(?:고객|회원|학생|환자)용/g, " ")
    .replace(/(?:(?:고객|회원|환자|직원|학생|가입자)의?)?(?:개인정보|정보|명단|연락처|인사기록|진료기록)[이가을를은는]?(?:전혀|따로|별도로)?(?:보관|저장)(?:(?:하|되)지않|안하)/g, " ")
  if (!hasPersonalContents(contents) && !/인사기록|진료기록/.test(contents)) return
  return room || control ? "room" : "general"
}

// 제10조제2항은 서류에 실제로 적힌 정보를 기준으로 한다.
function paperStorage(q: string) {
  if (!/서류|신청서|출력물|문서|계약서|인쇄물|명단|대장|명부|이력서/.test(q)) return undefined
  if (!/금고|캐비닛|책상|선반|서랍|잠금|잠가|잠그|시건|열쇠/.test(q)) return undefined
  if (/전자문서|파일|엑셀|pdf/.test(q) && !/종이|인쇄|출력/.test(q)) return undefined

  // 빈 양식 뒤에 새로 기재한 정보는 남긴다.
  const empty = /개인정보[가는를]?(?:전혀|하나도)?(?:없는|없던|(?:포함되|포함하|들어있|기재되)지않은)/g
  const contents = q.replace(dataContext, " ")
    .replace(/(?:고객|회원|학생|환자)(?:신청서|명단|서류|명부)에[는도]?(?=개인정보[가는]?(?:전혀|하나도)?없)/g, " ")
    .replace(empty, "빈")
    .replace(/(?:고객|회원|학생|환자)용|(?:빈|미작성|작성하지않은)(?:고객|회원|환자|학생)?(?:신청서|서류|명단|대장|명부|양식)/g, " ")
  return hasPersonalContents(contents) ||
    /(?:성명|이름)(?:과|및|,)?(?:전화번호|연락처|휴대전화번호)[이가]?(?:적힌|기재된|인쇄된|담긴)/.test(contents) ||
    /(?:이름|성명|연락처|전화번호)[을를](?:적어|기재해|작성해|적은|기재한)/.test(contents)
}

function concernsDownload(q: string) {
  if (!/다운로드|내려받/.test(q) || !/사유|점검|조사|대량|이유|내역|(?:사후|후속)조치|사후처리절차|내부관리계획/.test(q)) return false
  return hasPersonalContents(q.replace(dataContext, " "))
}

export function matchBasis(topic: string): Key[] {
  const q = norm(topic)
  const direct = citation(topic)
  if (direct) return direct
  if (/시행령|시행규칙/.test(q)) return []
  const result: Key[] = []
  const device = /앱|스마트폰|휴대폰|단말|태블릿|스마트워치|모바일|안드로이드|ios/.test(q)
  const general = /^모바일(관련법|보안)?$/.test(q)
  const access = general || /앱권한|앱접근|카메라권한|접근권한/.test(q) ||
    (device && (/권한|허용|허락|거부|팝업|카메라|사진첩|마이크|주소록|연락처|통화내역|문자메시지|음성입력|녹음장치|녹음기능|음성인식|음성녹음/.test(q) ||
      (/문자|sms|파일|전화번호|캘린더|일정표/.test(q) && /읽|열람|가져오|불러|쓰기/.test(q))))
  let location = general || /위치정보|위치수집|현재위치|실시간위치|위치를|좌표|이동경로|이동동선|뛴경로|gps/.test(q) ||
    (/위도|경도/.test(q) && /수집|저장/.test(q)) ||
    (/태그|비콘|단말|센서/.test(q) && /소지자|착용자|사람|이용자/.test(q) && /어디|어느|동선|소재/.test(q) && /추적|파악|수집|확인/.test(q))
  if (/폴더위치|파일위치|수신감도|gps수신|gps안테나/.test(q) && !/개인위치|수집|권한/.test(q)) location = false
  // Object placement and pointer coordinates are not a person's whereabouts.
  const layout = /도형|문서편집기|픽셀|마우스커서|슬라이드|텍스트상자|캔버스/.test(q)
  if (layout && !/개인위치|위치정보사업|위치기반서비스|gps|위도|경도|실시간위치|이동경로/.test(q)) location = false
  const asksPermission = /권한|팝업/.test(q) || (device && /허용|허락|거부/.test(q) && !/수집에?동의/.test(q))
  if (access || (location && asksPermission)) result.push("permission", "permissionDecree")
  if (location) result.push(...locationStages(q, asksPermission))

  const personal = mentionsPersonalData(q) &&
    !/개인정보[가를는]?(?:전혀|하나도)?(?:없는|없음|포함하지않|들어있지않)/.test(q)
  const logs = !ownActivity(q) && (/접속기록|로그보관/.test(q) || concernsDownload(q) ||
    (personal && /열어봤|작업을기록|누가언제|(?:조회|열람|열어[본보봐]|접속|수정|검색|변경).{0,6}(?:기록|이력|흔적|내역|로그)/.test(q)))
  const malware = concernsMalware(q)
  const media = /외장(?:형)?(?:하드|ssd)|저장매체|usb|이동식디스크|보조기억장치/.test(q)
  const transfer = media && /반출|반입|밖으로|가져가|가져갈/.test(q)
  const paper = paperStorage(q)
  const entry = storageAccess(q)
  const physical = paper || /물리적안전조치/.test(q) || (transfer && hasPersonalContents(q)) ||
    entry === "room" || (personal && media && !transfer && /통제|도난|보안|분실|잠금|보관/.test(q))
  const privacy = entry === "general" || /안전조치|안전성확보|내부관리계획/.test(q) || (personal &&
    ((paper === undefined && /잠금/.test(q)) || /보호|암호화|보안대책|원격|볼수없게|접근통제|방화벽/.test(q) ||
    (/재해|재난|장애|백업/.test(q) && /복구|대비/.test(q))))
  if (privacy || logs || malware || physical) result.push("privacy", "privacyDecree")
  if (logs) result.push("logs")
  if (malware) result.push("malware")
  if (physical) result.push("physical")
  return result
}

export function sourceURL({ title, kind, article }: typeof law[Key]): string {
  const section = kind === "행정규칙" ? kind : "법령"
  return "https://www.law.go.kr" + encodeURI("/" + section + "/" + norm(title) + "/" + article)
}

export const createSecurityBasis = (online: boolean): McpTool => ({
  name: "security_basis",
  description: "질문이나 조문을 입력해 정보보호 근거 후보와 해설 자료를 찾습니다. next가 있으면 해당 도구와 인자로 본문을 조회할 수 있습니다. 고시의 edition은 확인한 판본입니다. 빈 결과는 근거 미확인입니다. 적용 시점과 예외는 공식 원문에서 확인하세요.",
  schema: z.strictObject({
    topic: z.string().trim().min(1).max(500).describe("예: 고객 정보가 담긴 외장 SSD를 반출해도 되나요?"),
    include_text: z.boolean().optional().describe("지정한 오프라인 SQLite에서 저장 시점의 본문도 표시"),
  }),
  handler: async (_, { topic, include_text }: { topic: string, include_text?: boolean }) => {
    const path = process.env.KSEC_DB || ""
    const rows = []
    for (const key of matchBasis(topic)) {
      const entry = law[key]
      const { title, article, subject } = entry
      const url = sourceURL(entry)
      const stored = include_text && path ? await readArticle(path, title, article, subject) : null
      const edition = entry.kind === "행정규칙" && title === law.logs.title ? safeguardsEdition : undefined
      let next
      if (path && !include_text) {
        next = { name: "security_basis", arguments: { topic: title + " " + article, include_text: true } }
      } else if (!path && online) {
        if (entry.kind !== "행정규칙") next = { name: "get_law_text", arguments: { lawName: title, jo: article } }
        else if (edition) next = { name: "get_admin_rule", arguments: { id: edition.id, jo: article } }
      }
      const status = stored ? "오프라인 저장본 · 갱신 이후 개정 여부는 원문 확인"
        : path && include_text ? "저장된 본문 없음 · 공식 링크에서 원문 확인"
        : path ? "next로 저장본 조회 · 미저장 조문은 공식 링크에서 확인"
        : next ? (edition ? "next는 확인한 고시 판본 조회 · 적용 시점은 원문 확인" : "next로 법령 본문 조회")
        : "공식 링크에서 본문과 적용 시점 확인"
      rows.push({ ...entry, url, source: "법제처 국가법령정보센터", ...stored, edition, next, status })
    }
    return { content: [{ type: "text", text: JSON.stringify(rows) }] }
  },
})
