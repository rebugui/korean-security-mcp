"""법제처 응답의 날짜·조문 번호·연혁 표 해석."""
import re
from .catalog import norm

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
