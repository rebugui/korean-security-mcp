"""한국 정보보안 법령 탐색용 로컬 MCP."""
import argparse
from pathlib import Path
import logging
import os
import re
from typing import Any
from xml.etree import ElementTree as ET

import httpx
from mcp.server.fastmcp import FastMCP

from .catalog import (
    DETAILS, DOCUMENTS, LAWS, LOCATION, NETWORK, PRIVACY, RULE, RULES, SCOPES, TOPICS,
    article_ref, intents, norm, ref, resolve, search,
)
from .parsing import _article_number, _date, _history_rows

mcp = FastMCP("korean-security-mcp")
OFFLINE_DB: Path | None = None
# 법제처 OC가 URL에 들어가므로 요청 로그를 남기지 않는다.
logging.getLogger("httpx").setLevel(logging.WARNING)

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
    # 명시된 조문이 미등록이거나 여럿이면 주제어로 다른 조문을 추천하지 않는다.
    # '매출 2조 원'은 제외하되 '제19조 원칙'이나 '29조 원문'은 유지한다.
    citations = [
        m for m in re.finditer(r"(?<!\d)(제\s*)?(\d+\s*조(?:\s*의\s*\d+)?)", topic)
        if m.group(1) or not re.match(r"\s*원(?!문|칙)", topic[m.end():])
    ]
    if citations:
        if len(citations) != 1:
            return []
        citation = citations[0]
        prefix = topic[:citation.start()].rstrip().rstrip("」』").rstrip().casefold()
        # '가상통신망법'의 끝을 '통신망법'으로 읽지 않도록 문서명 앞 경계를 확인한다.
        title = next((t for name, t in DOCUMENTS.items()
                      if re.search(r"(?<!\w)" + r"\s*".join(name) + r"$", prefix)), None)
        number = norm(citation.group(2))
        if (title, number) not in SCOPES:
            return []
        row = article_ref(title, number)
        row["review_hint"] = "조 단위로 연결합니다. 세부 항·호와 시행일, 적용 조건은 원문에서 확인하세요."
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


def offline_article(result):
    from korean_security_mcp.store import read_article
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


@mcp.tool()
def check_amendments(law: str) -> dict[str, Any]:
    """공포일과 시행일을 구분한다. 연혁 포함 DB 또는 LAW_OC 서버가 필요하며 미확인은 개정 없음이 아니다."""
    title = resolve(law)
    result = ref(title)
    if OFFLINE_DB is not None:
        from korean_security_mcp.store import read_history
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
    from korean_security_mcp.store import write_snapshot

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
        from korean_security_mcp.snapshot import capture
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
        from korean_security_mcp.http import run_http
        if not 1 <= args.port <= 65535:
            parser.error("포트는 1~65535 범위여야 합니다.")
        run_http(mcp, args.port)
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
