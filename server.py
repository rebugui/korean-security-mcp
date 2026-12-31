"""한국 정보보안 법령 탐색용 로컬 MCP."""
import logging
import os
import re
from urllib.parse import quote
from xml.etree import ElementTree as ET

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("korean-security-mcp")
# 법제처 OC가 URL에 들어가므로 요청 로그를 남기지 않는다.
logging.getLogger("httpx").setLevel(logging.WARNING)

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


def norm(s):
    return "".join(s.casefold().split())


def ref(title, article=""):
    kind = "행정규칙" if title in RULES else "법령"
    path = f"/{kind}/{norm(title)}" + (f"/제{article}" if article else "")
    return dict(title=title, kind=kind, article=f"제{article}" if article else "",
                url="https://www.law.go.kr" + quote(path), status="참고 링크 · 시행일 및 적용 여부 원문 확인")


def intents(q):
    """질문에 나온 대상과 동작을 함께 확인해 검토할 법령을 좁힌다."""
    def has(*words):
        return any(word in q for word in words)

    result = set()
    device = has("앱", "휴대폰", "스마트폰", "단말", "모바일", "안드로이드", "ios")
    permission = has("권한", "허용", "허락", "거부", "팝업")
    access = has(*(norm(k) for k in ACCESS_KEYS)) or (
        device and (permission or has("카메라", "사진첩", "마이크", "주소록", "연락처", "통화내역", "문자읽기", "문자메시지", "sms읽기")))
    access |= device and has("문자", "sms") and has("읽", "열람", "가져오")
    location = has("위치정보", "위치수집", "현재위치", "실시간위치", "위치를", "좌표",
                   "이동경로", "뛴경로", "gps") or (has("위도", "경도") and has("수집", "저장", "좌표"))
    # A tracking device plus a person's whereabouts, not a location word alone.
    location |= (has("태그", "비콘", "단말", "센서") and has("소지자", "착용자", "사람", "이용자")
                 and has("어디", "어느", "동선", "소재") and has("추적", "파악", "수집", "확인"))
    if location and permission:
        access = True
        location = has("수집", "저장", "서버", "전송")
    if access:
        result.add(NETWORK)
    if location:
        result.add(LOCATION)
    if q in {"모바일", "모바일관련법", "모바일보안"}:
        result.update((NETWORK, LOCATION))

    personal = has("개인정보", "고객", "회원", "환자", "급여", "주문자", "상담원", "가입자", "계약자", "주민등록번호", "인사시스템")
    audit = has("접속기록", "로그보관", "접속이력", "조회기록", "조회이력", "조회한이력",
                "열어봤", "열람내역", "열람기록", "열람이력", "작업을기록", "다운로드사유", "누가언제")
    audit |= bool(re.search(r"(조회|열람|열어[본보봐]|접속).{0,6}(기록|이력|흔적|내역|로그)", q))
    if audit and (personal or has("접속기록", "로그보관")) and not has("이용자로그인", "회원로그인"):
        result.update((PRIVACY, RULE))
    if has("안전조치", "안전성확보", "내부관리계획") or (personal and has(
            "보호", "암호화", "잠금", "보안대책", "원격", "볼수없게", "접근통제")):
        result.add(PRIVACY)
    if personal and (has("악성코드", "백신프로그램", "방화벽", "보안패치") or
                     (has("외장하드", "저장매체", "usb", "백업") and
                      has("반출", "통제", "밖으로", "이동", "보안"))):
        result.add(PRIVACY)
    return result


def search(query, catalog):
    q = norm(query)
    selected = intents(q)
    return [ref(t) for t, aliases in catalog.items()
            if q and (t in selected or any(q in norm(a) for a in [t, *aliases]) or norm(t) in q or norm(aliases[0]) in q)]


def resolve(name):
    for title, aliases in LAWS.items():
        if norm(name) in map(norm, [title, *aliases[:1]]):
            return title
    if norm(name) in ("망법", "통신망법"):
        return NETWORK
    raise ValueError("search_security_law 결과의 정식 법령명을 사용하세요.")


@mcp.tool()
def search_security_law(query: str) -> list[dict]:
    """국내 정보보안 법률을 이름·약칭·주제어로 로컬 검색한다."""
    return search(query, LAWS)


@mcp.tool()
def search_regulation(query: str) -> list[dict]:
    """개인정보 안전성 관련 고시의 공식 링크를 찾는다."""
    return search(query, RULES)


@mcp.tool()
def find_legal_basis(topic: str) -> list[dict]:
    """실무 용어에 연결된 검토 후보 조문을 반환한다. 적용 여부를 판정하지 않는다."""
    selected = intents(norm(topic))
    checks = {
        NETWORK: "단말의 어떤 정보·기능에 접근하는지, 서비스에 필수인지 확인하세요.",
        LOCATION: "개인위치정보를 수집하는 주체와 목적을 확인하세요. 단말 권한과 별개입니다.",
        PRIVACY: "일반 안전조치 근거입니다. 세부 요건은 시행령과 고시를 별도로 확인하세요.",
        RULE: "개인정보처리시스템 접속 주체와 보관 기간 예외를 원문에서 확인하세요.",
    }
    return [dict(ref(t, a), subject=s, review_hint=checks[t])
            for t, a, s in TOPICS if t in selected]


def request(endpoint, target, **params):
    key = os.environ.get("LAW_OC")
    if not key:
        raise ValueError("법제처 실시간 조회에는 LAW_OC가 필요합니다.")
    try:
        res = httpx.get("https://www.law.go.kr/DRF/" + endpoint + ".do",
                        params=dict(OC=key, target=target, type="XML", **params), timeout=10)
        res.raise_for_status()
        root = ET.fromstring(res.content)
        if root.tag.lower() in ("html", "error") or root.find(".//resultMsg") is not None and root.findtext(".//resultCode") != "00":
            raise ValueError
        return root
    except (httpx.HTTPError, ET.ParseError, ValueError):
        raise ValueError("법제처 응답 확인 실패. 인증 및 서비스 상태를 확인하세요.") from None


def matches(title, target):
    root = request("lawSearch", target, query=title, display=100, sort="ddes")
    return [node for node in root if norm(node.findtext("법령명한글") or node.findtext("법령명_한글") or "") == norm(title)]


@mcp.tool()
def get_article(law: str, article: str) -> dict:
    """법률과 안전성 확보조치 기준 제8조 링크 제공. LAW_OC 설정 시 법률만 공포일 기준 본문 조회. 예: 정보통신망법, 제22조의2."""
    if norm(law) == norm(RULE):
        if norm(article) not in ("제8조", "8조"):
            raise ValueError("이 고시는 제8조 링크만 지원합니다.")
        return dict(ref(RULE, "8조"), status="고시 링크 전용 · 본문과 시행일은 국가법령정보센터에서 확인")
    title = resolve(law)
    m = re.fullmatch(r"제?([1-9][0-9]{0,3})조(?:의([1-9][0-9]?))?", norm(article))
    if not m:
        raise ValueError("제29조 또는 제22조의2 형식으로 입력하세요.")
    number, sub = map(int, m.groups("0"))
    result = ref(title, f"{number}조" + (f"의{sub}" if sub else ""))
    if not os.environ.get("LAW_OC"):
        return result
    ids = {row.findtext("법령ID") for row in matches(title, "law")}
    if len(ids) != 1 or not all(ids):
        raise ValueError("단일 법령 ID를 확인할 수 없습니다.")
    root = request("lawService", "lawjosub", ID=ids.pop(), JO=f"{number:04}{sub:02}")
    if norm(root.findtext(".//법령명_한글", "")) != norm(title):
        raise ValueError("법령명 확인 실패")
    for unit in root.iter("조문단위"):
        if (int(unit.findtext("조문번호") or 0), int(unit.findtext("조문가지번호") or 0)) != (number, sub):
            continue
        lines = [e.text.strip() for e in unit.iter() if e.tag in ("조문내용","항내용","호내용","목내용") and e.text]
        if lines:
            result.update(text="\n".join(lines), effective=unit.findtext("조문시행일자") or root.findtext(".//시행일자"),
                          status="공포일 기준 조회 · 시행일과 적용 여부 원문 확인")
            return result
    raise ValueError("요청한 조문 본문 확인 실패")


@mcp.tool()
def check_amendments(law: str) -> dict:
    """LAW_OC로 공포일 내림차순 검색 첫 100건에서 명칭이 일치하는 법령 연혁을 추린다."""
    title = resolve(law)
    rows = matches(title, "lsHistory")
    if not rows:
        raise ValueError("연혁 미확인. 개정 없음으로 해석하지 마세요.")
    return dict(ref(title), history=[{k: row.findtext(k) for k in
                ("공포일자", "시행일자", "제개정구분명", "법령일련번호")} for row in rows])


if __name__ == "__main__":
    mcp.run(transport="stdio")
