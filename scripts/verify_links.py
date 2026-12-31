"""Manual online check. Run with uv run --with playwright python scripts/verify_links.py."""
from playwright.sync_api import sync_playwright

from korean_security_mcp.server import DETAILS, TOPICS, ref


def main():
    failures = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        for title, number, subject in TOPICS + DETAILS:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            label = f"제{number}({subject})"
            try:
                page.goto(ref(title, number)["url"], wait_until="domcontentloaded", timeout=25000)
                heading = page.get_by_text(label).first
                heading.wait_for(state="visible", timeout=12000)
                # Do not click or scroll. Wait for the site's own anchor navigation.
                page.wait_for_timeout(2500)
                if title not in page.title() or not heading.evaluate("""el => {
                    const r = el.getBoundingClientRect();
                    const hit = document.elementFromPoint(r.left + 3, r.top + r.height / 2);
                    return hit && (el.contains(hit) || hit.contains(el));
                }"""):
                    raise RuntimeError("문서 제목 또는 조문 표시 위치 확인 실패")
                print(title, label, "OK", flush=True)
            except Exception as error:
                failures.append((label, str(error)[:140]))
            finally:
                page.close()
        browser.close()
    if failures:
        raise SystemExit(str(failures))


if __name__ == "__main__":
    main()
