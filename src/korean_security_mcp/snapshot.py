"""Personal snapshot of eight public provisions. No API credentials or browser profile."""
from datetime import datetime
import re


def version(header):
    ef = re.search(r"\[시행\s*(\d{4}\.\s*\d+\.\s*\d+\.)\s*\]", header)
    if not ef:
        raise ValueError("문서 시행일을 확인할 수 없습니다.")
    def parse(value):
        return datetime.strptime("".join(value.split()), "%Y.%m.%d.").strftime("%Y%m%d")
    pub = re.search(r"제[\d-]+호,\s*(\d{4}\.\s*\d+\.\s*\d+\.)", header[ef.end():])
    return parse(ef[1]), parse(pub[1]) if pub else None


def capture(path, catalog, article_ref):
    from korean_security_mcp.store import write_snapshot
    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError:
        raise ValueError("Chrome과 Playwright가 필요합니다. README의 --snapshot 실행법을 확인하세요.") from None
    rows = []
    pages = {}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            for title, number, subject in catalog:
                row = article_ref(title, number)
                if title not in pages:
                    page = browser.new_page(locale="ko-KR")
                    pages[title] = page
                    page.goto(row["url"], wait_until="domcontentloaded", timeout=35000)
                page = pages[title]
                label = f"제{number}({subject})"
                target = page.get_by_text(label).first
                target.wait_for(state="attached", timeout=18000)
                if not page.url.startswith("https://www.law.go.kr/") or title not in page.title():
                    raise ValueError(f"{title} 출처 불일치")
                text = target.evaluate("el => el.closest('.lawcon')?.innerText || ''").strip()
                if not text.startswith(label) or len(text) <= len(label):
                    raise ValueError(f"{label} 본문을 확인할 수 없습니다.")
                effective, promulgated = version(page.locator("body").inner_text()[:500])
                rows.append(dict(row, text=text, law_effective=effective, promulgated=promulgated))
            browser.close()
    except Error as exc:
        raise ValueError(f"Chrome에서 {title if pages else '원문'} 확인 실패 ({type(exc).__name__}). 기존 DB 유지") from None
    if len(rows) != len(catalog) or not rows:
        raise ValueError("전체 조문 확인 실패")
    return write_snapshot(path, rows, [])
