"""문서명, 약칭, 실무 용어와 조문 연결 규칙."""
import re
from urllib.parse import quote

PRIVACY = "개인정보 보호법"
NETWORK = "정보통신망 이용촉진 및 정보보호 등에 관한 법률"
LOCATION = "위치정보의 보호 및 이용 등에 관한 법률"
RULE = "개인정보의 안전성 확보조치 기준"
ACCESS_KEYS = ["앱 권한", "앱 접근", "접근권한", "카메라 권한"]
LOCATION_KEYS = ["위치정보", "위치 수집", "GPS"]
LAWS = {
    PRIVACY: ["개보법", "개인정보보호법", "PIPA", "안전조치", "접속기록"],
    NETWORK: ["정보통신망법", "통신망법", "망법", *ACCESS_KEYS],
    LOCATION: ["위치정보법", "개인위치정보", *LOCATION_KEYS],
}
RULES = {RULE: ["안전조치", "접속기록", "로그 보관", "안전성 확보조치"]}
TOPICS = [
    (NETWORK, "22조의2", "접근권한에 대한 동의"),
    (LOCATION, "18조", "개인위치정보의 수집"),
    (PRIVACY, "29조", "안전조치의무"),
    (RULE, "8조", "접속기록의 보관 및 점검"),
]


DETAILS = [
    (NETWORK + " 시행령", "9조의2", "접근권한의 범위 등"),
    (PRIVACY + " 시행령", "30조", "개인정보의 안전성 확보 조치"),
    (RULE, "9조", "악성프로그램 등 방지"),
    (RULE, "10조", "물리적 안전조치"),
]


SCOPES = {
    (NETWORK, "22조의2"): "앱의 단말 정보·기능 접근 동의와 필수·선택 구분",
    (NETWORK + " 시행령", "9조의2"): "단말 접근권한의 범위, 예외 및 동의 방법",
    (LOCATION, "18조"): "위치정보사업자의 개인위치정보 수집. 이용·제공은 별도 검토",
    (PRIVACY, "29조"): "개인정보처리자의 일반 안전조치 의무. 세부 수단은 별도 검토",
    (PRIVACY + " 시행령", "30조"): "개인정보 보호를 위한 관리적·기술적·물리적 조치",
    (RULE, "8조"): "개인정보처리시스템의 접속기록. 정보주체 본인 제외",
    (RULE, "9조"): "악성프로그램 방지 및 보안 업데이트",
    (RULE, "10조"): "물리적 접근통제, 서류·저장매체 보관 및 반출입",
}


# 해설 자료는 법적 근거와 구분해 표시한다.
SAFETY_GUIDE = "https://pipc.go.kr/np/cop/bbs/selectBoardArticle.do?bbsId=BS217&mCode=G010030040&nttId=12611"
GUIDES = {
    (NETWORK, "22조의2"): ("앱 접근권한 고지 및 동의 안내서 · 16~28쪽",
                         "https://www.kmcc.go.kr/download.do?fileSeq=62420#page=16"),
    (LOCATION, "18조"): ("위치정보법 해설서(2022.6) · 제18조",
                        "https://www.kmcc.go.kr/download.do?fileSeq=62544#page=106"),
    (RULE, "8조"): ("개인정보위 안전성 확보조치 기준 안내서(2026.11) · 91~95쪽", SAFETY_GUIDE),
    (RULE, "9조"): ("개인정보위 안전성 확보조치 기준 안내서(2026.11) · 96~99쪽", SAFETY_GUIDE),
    (RULE, "10조"): ("개인정보위 안전성 확보조치 기준 안내서(2026.11) · 100~102쪽", SAFETY_GUIDE),
}


def norm(s):
    return "".join(s.casefold().split())


def ref(title, article=""):
    kind = "행정규칙" if title in RULES else ("시행령" if title.endswith(" 시행령") else "법령")
    path = ("/행정규칙/" if kind == "행정규칙" else "/법령/") + norm(title) + (f"/제{article}" if article else "")
    scope = SCOPES.get((title, article), "사전 검토 범위 밖 · 조문 존재 및 적용 여부 확인 필요" if article else "문서 단위 탐색")
    row = dict(source="법제처 국가법령정보센터", title=title, kind=kind, scope=scope, article=f"제{article}" if article else "",
               url="https://www.law.go.kr" + quote(path), status="참고 링크 · 시행일 및 적용 여부 원문 확인")
    if guide := GUIDES.get((title, article)):
        row["guide"] = {"title": guide[0], "url": guide[1]}
    return row


def article_ref(title, article):
    row = ref(title, article)
    row["subject"] = next((s for t, a, s in TOPICS + DETAILS if (t, a) == (title, article)), None)
    # One hop only. Article lookup has no original question to narrow the links.
    links = {
        (NETWORK, "22조의2"): [DETAILS[0]],
        (PRIVACY, "29조"): DETAILS[1:],
    }
    row["related"] = [dict(ref(t, a), subject=s) for t, a, s in links.get((title, article), [])]
    return row


def is_self_access(q):
    """직원이 본인 계정으로 업무를 보거나 회원 로그인 이력을 조회하는 경우는 남긴다."""
    if re.search(r"(?:직원|상담원|관리자|담당자|취급자|운영자)(?!에게|한테)", q):
        return False
    subject = r"(?:회원|이용자|사용자|고객|환자|가입자|정보주체)[이가은는의]?"
    actor = rf"(?:{subject}|제가|내가|본인이)"
    own = r"(?:본인(?!인증|확인|의?요청)|자신|자기)"
    return bool(re.search(rf"{actor}(?:직접)?로그인", q) or
                re.search(r"본인이(?:직접)?(?:접속|조회|열람)", q) or
                re.search(rf"{actor}(?:직접)?{own}.{{0,18}}(?:접속|로그인|조회|열람)", q))


def safeguards(q):
    """주제별 세부 고시만 연결한다. 물리적 보관과 시스템 접근제어를 구분한다."""
    details = []
    if re.search(r"악성코드|악성프로그램|백신프로그램|보안패치|보안업데이트|보안소프트웨어|"
                 r"백신.{0,10}(?:갱신|업데이트|검사|설치|치료|최신)", q):
        details.append(DETAILS[2])
    media = re.search(r"외장(?:형)?(?:하드|ssd)|저장매체|usb|이동식디스크|보조기억장치", q)
    paper = re.search(r"서류|신청서|출력물|문서|계약서|인쇄물", q)
    room = re.search(r"전산실|자료보관실|문서고|서버실", q)
    if ("물리적안전조치" in q or "출입통제" in q or "출입관리" in q
            or (media and re.search(r"반출|반입|통제|밖으로|도난|보안|분실|잠금|보관|가져가", q))
            or (paper and re.search(r"금고|캐비닛|책상|선반|서랍|잠금|시건|열쇠", q))
            or (room and re.search(r"들어|출입|방문|입실", q))):
        details.append(DETAILS[3])
    return details


def intents(q):
    """질문에 나온 대상과 동작을 함께 확인해 검토할 법령을 좁힌다."""
    def has(*words):
        return any(word in q for word in words)

    result = set()
    device = has("앱", "휴대폰", "스마트폰", "스마트워치", "태블릿", "단말", "모바일", "안드로이드", "ios")
    permission = has("권한", "허용", "허락", "거부", "팝업")
    access = has(*(norm(k) for k in ACCESS_KEYS)) or (
        device and (permission or has("카메라", "사진첩", "마이크", "주소록", "연락처", "통화내역", "문자읽기", "문자메시지", "sms읽기")))
    access |= device and has("문자", "sms") and has("읽", "열람", "가져오")
    access |= device and has("음성입력", "녹음장치", "녹음기능", "음성인식", "음성녹음")
    access |= device and has("전화번호", "파일", "캘린더", "일정표") and has("불러", "읽", "가져오", "쓰기")
    location = has("위치정보", "위치수집", "현재위치", "실시간위치", "위치를", "좌표",
                   "이동경로", "이동동선", "뛴경로", "gps") or (has("위도", "경도") and has("수집", "저장", "좌표"))
    # A tracking device plus a person's whereabouts, not a location word alone.
    location |= (has("태그", "비콘", "단말", "센서") and has("소지자", "착용자", "사람", "이용자")
                 and has("어디", "어느", "동선", "소재") and has("추적", "파악", "수집", "확인"))
    if has("폴더위치", "파일위치", "수신감도", "gps수신", "gps안테나") and not has("개인위치", "수집", "권한"):
        location = False
    if location and (has("권한", "팝업") or (device and permission and not has("수집동의", "수집에동의"))):
        access = True
        location = has("수집", "저장", "서버", "전송")
    if access:
        result.add(NETWORK)
    if location:
        result.add(LOCATION)
    if q in {"모바일", "모바일관련법", "모바일보안"}:
        result.update((NETWORK, LOCATION))

    personal = has("개인정보", "고객", "회원", "환자", "급여", "주문자", "상담원", "가입자", "계약자", "주민등록번호", "인사시스템")
    personal |= has("예금주", "학생", "학번", "운전면허번호", "인적사항", "인사정보")
    personal |= has("신청인", "지원자", "임직원") and has("서류", "명단", "신상", "이력서", "정보")
    if re.search(r"개인정보(?:가|를|는)?(?:전혀|하나도)?(?:없는|없음|포함하지않|들어있지않)", q):
        personal = False
    audit = has("접속기록", "로그보관", "접속이력", "조회기록", "조회이력", "조회한이력",
                "열어봤", "열람내역", "열람기록", "열람이력", "작업을기록", "다운로드사유", "누가언제")
    audit |= bool(re.search(r"(조회|열람|열어[본보봐]|접속|수정|검색|변경).{0,6}(기록|이력|흔적|내역|로그)", q))
    audit |= has("다운로드", "내려받") and has("사유", "점검", "조사", "대량", "이유", "내역")
    if audit and (personal or has("접속기록", "로그보관")) and not is_self_access(q):
        result.update((PRIVACY, RULE))
    if has("안전조치", "안전성확보", "내부관리계획") or (personal and has(
            "보호", "암호화", "잠금", "보안대책", "원격", "볼수없게", "접근통제")):
        result.add(PRIVACY)
    if personal and (has("출입을통제", "방화벽") or safeguards(q) or
                     (has("재해", "재난", "장애", "백업") and has("복구", "대비"))):
        result.add(PRIVACY)
    return result


# 문서명과 실무 키워드는 구분한다. "안전조치"만으로 법령명을 확정하지 않는다.
NAMES = {
    PRIVACY: ("개보법", "PIPA"),
    NETWORK: ("정보통신망법", "통신망법", "망법"),
    LOCATION: ("위치정보법",),
    RULE: ("안전성 확보조치 기준",),
}
for parent in (NETWORK, PRIVACY):
    NAMES[parent + " 시행령"] = tuple(a + " 시행령" for a in NAMES[parent])
DOCUMENTS = {norm(name): title for title, aliases in NAMES.items() for name in (title, *aliases)}


def search(query, catalog):
    q = norm(query)
    if not q:
        return []
    # 등록되지 않은 하위 규정에 모법의 같은 조 번호를 붙이지 않는다.
    if "시행규칙" in q:
        return []
    if "시행령" in q:
        if catalog is not LAWS:
            return []
        if q == "시행령":
            return [ref(t) for t in NAMES if t.endswith(" 시행령")]
        matches = {title for name, title in DOCUMENTS.items() if name.endswith("시행령") and name in q}
        return [ref(t) for t in NAMES if t in matches]
    named = {title for name, title in DOCUMENTS.items() if name in q}
    if named:
        return [ref(t) for t in catalog if t in named]
    selected = intents(q)
    if catalog is RULES and PRIVACY in selected and safeguards(q):
        selected.add(RULE)
    subjects = {t for t, _, subject in TOPICS + DETAILS if norm(subject) in q}
    return [ref(t) for t, aliases in catalog.items()
            if t in selected or t in subjects or any(q in norm(a) for a in [t, *aliases])]


def resolve(name):
    title = DOCUMENTS.get(norm(name))
    if title in LAWS:
        return title
    raise ValueError("법률 이름을 확인하세요. 시행령과 고시의 실시간 조회는 지원하지 않습니다.")
