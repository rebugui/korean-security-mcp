"""한국 정보보안 법령 탐색용 로컬 MCP."""
import argparse
from pathlib import Path
import logging
import os
import re
from typing import Any
from urllib.parse import quote
from xml.etree import ElementTree as ET

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("korean-security-mcp")
OFFLINE_DB: Path | None = None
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


def norm(s):
    return "".join(s.casefold().split())


def ref(title, article=""):
    kind = "행정규칙" if title in RULES else ("시행령" if title.endswith(" 시행령") else "법령")
    path = ("/행정규칙/" if kind == "행정규칙" else "/법령/") + norm(title) + (f"/제{article}" if article else "")
    scope = SCOPES.get((title, article), "사전 검토 범위 밖 · 조문 존재 및 적용 여부 확인 필요" if article else "문서 단위 탐색")
    return dict(source="법제처 국가법령정보센터", title=title, kind=kind, scope=scope, article=f"제{article}" if article else "",
                url="https://www.law.go.kr" + quote(path), status="참고 링크 · 시행일 및 적용 여부 원문 확인")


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
    access |= device and has("음성입력", "녹음장치", "녹음기능", "음성인식", "음성녹음")
    access |= device and has("전화번호", "파일", "캘린더") and has("불러", "읽", "가져오", "쓰기")
    location = has("위치정보", "위치수집", "현재위치", "실시간위치", "위치를", "좌표",
                   "이동경로", "이동동선", "뛴경로", "gps") or (has("위도", "경도") and has("수집", "저장", "좌표"))
    # A tracking device plus a person's whereabouts, not a location word alone.
    location |= (has("태그", "비콘", "단말", "센서") and has("소지자", "착용자", "사람", "이용자")
                 and has("어디", "어느", "동선", "소재") and has("추적", "파악", "수집", "확인"))
    if has("폴더위치", "파일위치", "수신감도", "gps수신불량") and not has("개인위치", "수집", "권한"):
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
    audit = has("접속기록", "로그보관", "접속이력", "조회기록", "조회이력", "조회한이력",
                "열어봤", "열람내역", "열람기록", "열람이력", "작업을기록", "다운로드사유", "누가언제")
    audit |= bool(re.search(r"(조회|열람|열어[본보봐]|접속|수정|검색|변경).{0,6}(기록|이력|흔적|내역|로그)", q))
    if audit and (personal or has("접속기록", "로그보관")) and not is_self_access(q):
        result.update((PRIVACY, RULE))
    if has("안전조치", "안전성확보", "내부관리계획") or (personal and has(
            "보호", "암호화", "잠금", "보안대책", "원격", "볼수없게", "접근통제")):
        result.add(PRIVACY)
    if personal and (has("출입통제", "출입을통제", "출입관리") or
                     (has("재해", "재난", "장애", "백업") and has("복구", "대비"))):
        result.add(PRIVACY)
    if personal and (has("악성코드", "백신프로그램", "방화벽", "보안패치") or
                     (has("외장하드", "저장매체", "usb", "백업", "이동식디스크", "보조기억장치") and
                      has("반출", "통제", "밖으로", "도난", "보안", "분실", "잠금"))):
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
    subjects = {t for t, _, subject in TOPICS + DETAILS if norm(subject) in q}
    return [ref(t) for t, aliases in catalog.items()
            if t in selected or t in subjects or any(q in norm(a) for a in [t, *aliases])]


def resolve(name):
    title = DOCUMENTS.get(norm(name))
    if title in LAWS:
        return title
    raise ValueError("법률 이름을 확인하세요. 시행령과 고시의 실시간 조회는 지원하지 않습니다.")


@mcp.tool()
def search_security_law(query: str) -> list[dict]:
    """국내 정보보안 법률과 등록 시행령을 이름·약칭·주제어로 로컬 검색한다."""
    return search(query, LAWS)


@mcp.tool()
def search_regulation(query: str) -> list[dict]:
    """개인정보 안전성 관련 고시의 공식 링크를 찾는다."""
    return search(query, RULES)


@mcp.tool()
def find_legal_basis(topic: str) -> list[dict]:
    """실무 용어에 연결된 검토 후보 조문을 반환한다. 적용 여부를 판정하지 않는다."""
    q = norm(topic)
    citation = re.fullmatch(r"(.+?)제?([1-9][0-9]{0,3}조(?:의[1-9][0-9]?)?)(?:알려줘|조회|원문)?[?]?", q)
    if citation:
        instrument, number = citation.groups()
        title = DOCUMENTS.get(instrument)
        if (title, number) not in SCOPES:
            return []
        row = article_ref(title, number)
        row["review_hint"] = "등록 조문과 일치합니다. 시행일과 적용 조건을 원문에서 확인하세요."
        return [row]
    if "시행령" in q or "시행규칙" in q:
        return []
    selected = intents(q)
    checks = {
        NETWORK: "단말의 어떤 정보·기능에 접근하는지, 서비스에 필수인지 확인하세요.",
        LOCATION: "개인위치정보를 수집하는 주체와 목적을 확인하세요. 단말 권한과 별개입니다.",
        PRIVACY: "일반 안전조치 근거입니다. 세부 요건은 시행령과 고시를 별도로 확인하세요.",
        RULE: "제1항의 보관 대상에서 정보주체 본인은 제외됩니다. 개인정보처리시스템 접속 주체와 보관 기간 예외를 원문에서 확인하세요.",
    }
    rows = []
    for title, article, subject in TOPICS:
        if title not in selected:
            continue
        details = []
        if title == NETWORK:
            details.append(DETAILS[0])
        if title == PRIVACY:
            details.append(DETAILS[1])
            if any(k in q for k in ("악성코드", "악성프로그램", "백신프로그램")):
                details.append(DETAILS[2])
            if any(k in q for k in ("저장매체", "이동식디스크", "외장하드", "usb", "잠금", "반출", "출입", "보조기억장치")):
                details.append(DETAILS[3])
        rows.append(dict(ref(title, article), subject=subject, review_hint=checks[title],
                         related=[dict(ref(t, a), subject=s) for t, a, s in details]))
    return rows


def request(endpoint, target, **params):
    """법제처 연혁 목록은 HTML, 공포일 목록·조문은 XML을 요청한다."""
    if OFFLINE_DB is not None:
        raise ValueError("오프라인 모드에서는 외부 요청을 사용할 수 없습니다.")
    key = os.getenv("LAW_OC", "").strip()
    if not key:
        raise ValueError("법제처 실시간 조회에는 LAW_OC가 필요합니다.")
    fmt = "HTML" if target == "lsHistory" else "XML"
    try:
        res = httpx.get(
            "https://www.law.go.kr/DRF/" + endpoint + ".do",
            params=dict(OC=key, target=target, type=fmt, **params),
            timeout=10,
        )
        res.raise_for_status()
    except httpx.TimeoutException:
        raise ValueError("법제처 응답 시간 초과. 잠시 후 다시 시도하세요.") from None
    except (httpx.HTTPError, ValueError):
        raise ValueError("법제처 요청 실패. 인증 및 서비스 상태를 확인하세요.") from None
    if fmt == "HTML":
        return res.text
    try:
        root = ET.fromstring(res.content)
    except (ET.ParseError, LookupError, ValueError):
        raise ValueError("법제처 XML 해석 실패. LAW_OC와 API 사용 승인을 확인하세요.") from None
    code = root.findtext(".//resultCode")
    if root.tag.lower() in ("html", "error") or code not in (None, "00"):
        raise ValueError("법제처 응답 오류. LAW_OC와 API 사용 승인을 확인하세요.")
    return root


def _title(node):
    return norm(node.findtext("법령명한글") or node.findtext("법령명_한글") or "")


def matches(title):
    root = request("lawSearch", "law", query=title, display=100, sort="ddes")
    return [node for node in root if _title(node) == norm(title)]


def _date(value):
    """연혁 표와 XML의 완전한 날짜만 YYYYMMDD로 정규화한다."""
    from datetime import datetime

    value = norm(value or "").replace("-", "").replace(".", "")
    if re.fullmatch(r"[0-9]{8}", value):
        try:
            datetime.strptime(value, "%Y%m%d")
            return value
        except ValueError:
            pass
    return None


def _article_number(unit):
    number = (unit.findtext("조문번호") or "").strip()
    branch = (unit.findtext("조문가지번호") or "").strip()
    # 가지번호가 별도 필드에 없는 경우 조문키 또는 조문내용의 제N조의M을 확인한다.
    key = unit.get("조문키", "")
    if not branch and re.fullmatch(r"[0-9]{7}", key) and key[:4].lstrip("0") == number.lstrip("0"):
        branch = key[4:6]
    heading = re.match(r"제([0-9]+)조(?:의([0-9]+))?", norm(unit.findtext("조문내용") or ""))
    if heading:
        base, suffix = heading.groups("0")
        if number.lstrip("0") != base or (branch and branch.lstrip("0") != suffix.lstrip("0")):
            return None
        branch = suffix
    if re.fullmatch(r"[0-9]{1,4}", number) and re.fullmatch(r"[0-9]{0,2}", branch):
        return int(number), int(branch or 0)
    return None


def offline_article(result):
    from ksec_store import read_article
    stored = read_article(OFFLINE_DB, result["title"], result["article"])
    if not stored:
        return dict(result, offline=True, status="오프라인 DB에 본문 없음 · 링크만 제공")
    for key in ("text", "effective", "law_effective", "promulgated", "offline", "synced_at", "status"):
        result[key] = stored.get(key)
    return result


@mcp.tool()
def get_article(law: str, article: str) -> dict[str, Any]:
    """법률·시행령·고시 링크와 검토 범위. 오프라인은 저장 시점 본문, LAW_OC 서버는 법률 본문 조회."""
    law = DOCUMENTS.get(norm(law), law)
    for name, label, _ in [*DETAILS, *TOPICS]:
        if name in LAWS or norm(law) != norm(name):
            continue
        if norm(article) in (label, "제" + label):
            if OFFLINE_DB is not None:
                return offline_article(article_ref(name, label))
            return dict(article_ref(name, label), status="링크 전용 · 본문과 시행일은 국가법령정보센터에서 확인")
    if norm(law) in {norm(name) for name, _, _ in DETAILS}:
        raise ValueError("등록된 시행령·고시 조문만 지원합니다.")
    title = resolve(law)
    m = re.fullmatch(r"제?([1-9][0-9]{0,3})조(?:의([1-9][0-9]?))?", norm(article))
    if not m:
        raise ValueError("제29조 또는 제22조의2 형식으로 입력하세요.")
    number, sub = map(int, m.groups("0"))
    result = article_ref(title, f"{number}조" + (f"의{sub}" if sub else ""))
    if OFFLINE_DB is not None:
        return offline_article(result)
    if not os.getenv("LAW_OC", "").strip():
        return result
    ids = {(row.findtext("법령ID") or "").strip() for row in matches(title)}
    if len(ids) != 1 or not all(i.isascii() and i.isdigit() for i in ids):
        raise ValueError("단일 법령 ID를 확인할 수 없습니다.")
    law_id = ids.pop()
    root = request("lawService", "lawjosub", ID=law_id, JO=f"{number:04}{sub:02}")
    info = root.find(".//기본정보")
    if info is None:
        info = root
    if _title(info) != norm(title) or info.findtext("법령ID", law_id).strip() != law_id:
        raise ValueError("요청한 법령명과 ID를 확인할 수 없습니다.")
    units = [u for u in root.iter("조문단위")
             if u.findtext("조문여부") != "전문" and _article_number(u) == (number, sub)]
    if len(units) != 1:
        raise ValueError("요청한 조문을 한 건으로 특정하지 못했습니다. 원문을 확인하세요.")
    unit = units[0]
    lines = [e.text.strip() for e in unit.iter()
             if e.tag in ("조문내용", "항내용", "호내용", "목내용") and e.text and e.text.strip()]
    if not lines:
        raise ValueError("요청한 조문 본문 확인 실패")
    result.update(
        text="\n".join(lines),
        effective=_date(unit.findtext("조문시행일자")),
        law_effective=_date(info.findtext("시행일자")),
        promulgated=_date(info.findtext("공포일자")),
        status="공포일 기준 조회 · 조문 시행일과 법령 시행일을 구분해 원문 확인",
    )
    return result


def _history_rows(html, title):
    """인증값이 포함될 수 있는 HTML·링크는 버리고 명시적 표 머리글 아래 날짜만 읽는다."""
    from html.parser import HTMLParser

    class Rows(HTMLParser):
        def __init__(self):
            super().__init__()
            self.rows = []
            self.cell = None

        def handle_starttag(self, tag, attrs):
            if tag == "tr":
                self.rows.append([])
            if tag in ("th", "td") and self.rows:
                self.cell = []

        def handle_data(self, data):
            if self.cell is not None:
                self.cell.append(data)

        def handle_endtag(self, tag):
            if tag in ("th", "td") and self.cell is not None:
                self.rows[-1].append(norm("".join(self.cell)))
                self.cell = None

    parser = Rows()
    parser.feed(html)
    headers = []
    records = []
    for cells in parser.rows:
        if "법령명" in cells and "공포일자" in cells:
            headers = cells
            continue
        row = dict(zip(headers, cells))
        date = _date(row.get("공포일자"))
        if date and row.get("법령명") == norm(title):
            records.append({"공포일자": date, "시행일자": _date(row.get("시행일자"))})
    return records


@mcp.tool()
def check_amendments(law: str) -> dict[str, Any]:
    """공포일과 시행일을 구분한다. 연혁 포함 DB 또는 LAW_OC 서버가 필요하며 미확인은 개정 없음이 아니다."""
    title = resolve(law)
    result = ref(title)
    if OFFLINE_DB is not None:
        from ksec_store import read_history
        stored = read_history(OFFLINE_DB, title)
        if not stored:
            raise ValueError("저장된 연혁이 없습니다. 개정 없음으로 해석하지 마세요.")
        return {**result, **stored, "url": result["url"]}
    if not os.getenv("LAW_OC", "").strip():
        raise ValueError(f"실시간 조회에는 LAW_OC가 필요합니다. 국가법령정보센터 연혁 메뉴를 확인하세요. {result['url']}")
    rows = matches(title)
    current = []
    for row in rows:
        date = _date(row.findtext("공포일자"))
        if date:
            current.append({"공포일자": date, "시행일자": _date(row.findtext("시행일자"))})
    if not current:
        raise ValueError("공포일 확인 실패. 개정 없음으로 해석하지 마세요.")
    result["current"] = current
    try:
        html = request("lawSearch", "lsHistory", query=title, display=100, sort="ddes")
        history = _history_rows(html, title)
    except ValueError:
        history = []
    if history:
        result.update(history=history, history_source="lsHistory",
                      status="공포일 내림차순 검색 첫 100건에서 명칭과 공포일이 확인된 연혁 행만 표시")
    else:
        result.update(history=[], history_source="law",
                      status="연혁 미확인 · 공포일 기준 목록만 제공. 전체 개정 내역은 원문 연혁 메뉴에서 확인")
    return result


def sync_snapshot(path):
    """등록 법률의 조문 3개와 연혁을 모두 검증한 뒤 교체한다."""
    from ksec_store import write_snapshot

    if not os.getenv("LAW_OC", "").strip():
        raise ValueError("동기화에는 운영자의 LAW_OC가 필요합니다.")
    articles, histories = [], []
    for title, article, subject in TOPICS:
        if title not in LAWS:
            continue
        row = get_article(title, article)
        if norm(subject) not in norm(row.get("text", "")):
            raise ValueError(f"{title} 조문 제목을 확인할 수 없어 갱신을 중단합니다.")
        history = check_amendments(title)
        if not history.get("history"):
            raise ValueError(f"{title} 연혁 미확인. 기존 DB를 유지합니다.")
        articles.append(row)
        histories.append(history)
    return write_snapshot(path, articles, histories)


def main():
    global OFFLINE_DB
    parser = argparse.ArgumentParser(description="한국 정보보안 법령 MCP · 기본 stdio")
    parser.add_argument("--http", action="store_true", help="127.0.0.1에서 Streamable HTTP 제공")
    parser.add_argument("--port", type=int, default=8000)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", type=Path, metavar="DB", help="SQLite 사본만 읽고 외부 요청 금지")
    mode.add_argument("--sync", type=Path, metavar="DB", help="법제처 데이터 갱신 후 종료")
    mode.add_argument("--snapshot", type=Path, metavar="DB", help="공식 웹사이트에서 개인용 조문 8개 저장 (Chrome 필요)")
    args = parser.parse_args()
    if args.snapshot:
        if args.http:
            parser.error("스냅샷 생성과 서버는 따로 실행하세요.")
        from ksec_snapshot import capture
        try:
            print("UTC", capture(args.snapshot.expanduser(), TOPICS + DETAILS, article_ref))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        return
    if args.sync:
        if args.http:
            parser.error("동기화와 서버는 따로 실행하세요.")
        try:
            print("UTC", sync_snapshot(args.sync.expanduser()))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        return
    if args.offline:
        OFFLINE_DB = args.offline.expanduser()
        if not OFFLINE_DB.is_file():
            parser.error("오프라인 DB가 없습니다. --sync로 준비한 사본을 지정하세요.")
    if args.http:
        from ksec_http import run_http
        if not 1 <= args.port <= 65535:
            parser.error("포트는 1~65535 범위여야 합니다.")
        run_http(mcp, args.port)
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
