export const references = {
  "permission": {
    "title": "정보통신망 이용촉진 및 정보보호 등에 관한 법률",
    "kind": "법령",
    "scope": "앱의 단말 정보·기능 접근 동의와 필수·선택 구분",
    "article": "제22조의2",
    "guide": {
      "title": "앱 접근권한 고지 및 동의 안내서 · 16~28쪽",
      "url": "https://www.kmcc.go.kr/download.do?fileSeq=62420#page=16"
    },
    "subject": "접근권한에 대한 동의"
  },
  "location": {
    "title": "위치정보의 보호 및 이용 등에 관한 법률",
    "kind": "법령",
    "scope": "위치정보사업자의 개인위치정보 수집. 이용·제공은 별도 검토",
    "article": "제18조",
    "guide": {
      "title": "위치정보법 해설서(2022.6) · 제18조",
      "url": "https://www.kmcc.go.kr/download.do?fileSeq=62544#page=106"
    },
    "subject": "개인위치정보의 수집"
  },
  "locationUse": {
    "title": "위치정보의 보호 및 이용 등에 관한 법률",
    "kind": "법령",
    "scope": "위치기반서비스사업자의 이용 또는 지정된 제3자 제공. 동의 범위와 제공사실 통보를 구분해 확인",
    "article": "제19조",
    "guide": {
      "title": "위치정보법 해설서(2022.6) · 제19조",
      "url": "https://www.kmcc.go.kr/download.do?fileSeq=53868#page=110"
    },
    "subject": "개인위치정보의 이용 또는 제공"
  },
  "privacy": {
    "title": "개인정보 보호법",
    "kind": "법령",
    "scope": "개인정보처리자의 일반 안전조치 의무. 세부 수단은 별도 검토",
    "article": "제29조",
    "subject": "안전조치의무"
  },
  "logs": {
    "title": "개인정보의 안전성 확보조치 기준",
    "kind": "행정규칙",
    "scope": "개인정보처리시스템의 접속기록. 정보주체 본인 제외",
    "article": "제8조",
    "guide": {
      "title": "개인정보위 안전성 확보조치 기준 안내서(2026.11) · 91~95쪽",
      "url": "https://pipc.go.kr/np/cop/bbs/selectBoardArticle.do?bbsId=BS217&mCode=G010030040&nttId=12611"
    },
    "subject": "접속기록의 보관 및 점검"
  },
  "permissionDecree": {
    "title": "정보통신망 이용촉진 및 정보보호 등에 관한 법률 시행령",
    "kind": "시행령",
    "scope": "단말 접근권한의 범위, 예외 및 동의 방법",
    "article": "제9조의2",
    "subject": "접근권한의 범위 등"
  },
  "privacyDecree": {
    "title": "개인정보 보호법 시행령",
    "kind": "시행령",
    "scope": "개인정보 보호를 위한 관리적·기술적·물리적 조치",
    "article": "제30조",
    "subject": "개인정보의 안전성 확보 조치"
  },
  "malware": {
    "title": "개인정보의 안전성 확보조치 기준",
    "kind": "행정규칙",
    "scope": "악성프로그램 방지 및 보안 업데이트",
    "article": "제9조",
    "guide": {
      "title": "개인정보위 안전성 확보조치 기준 안내서(2026.11) · 96~99쪽",
      "url": "https://pipc.go.kr/np/cop/bbs/selectBoardArticle.do?bbsId=BS217&mCode=G010030040&nttId=12611"
    },
    "subject": "악성프로그램 등 방지"
  },
  "physical": {
    "title": "개인정보의 안전성 확보조치 기준",
    "kind": "행정규칙",
    "scope": "물리적 접근통제, 서류·저장매체 보관 및 반출입",
    "article": "제10조",
    "guide": {
      "title": "개인정보위 안전성 확보조치 기준 안내서(2026.11) · 100~102쪽",
      "url": "https://pipc.go.kr/np/cop/bbs/selectBoardArticle.do?bbsId=BS217&mCode=G010030040&nttId=12611"
    },
    "subject": "물리적 안전조치"
  }
} as const


// This sequence identifies a reviewed edition, independent of the live article URLs.
const seq = "2100000281400"
export const safeguardsEdition = {
  id: seq,
  effective: "20260701",
  url: "https://www.law.go.kr/LSW/admRulLsInfoP.do?admRulSeq=" + seq,
} as const
