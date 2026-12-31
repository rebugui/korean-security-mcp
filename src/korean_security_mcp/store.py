"""Single-file offline snapshot. Writers replace complete files, readers never write."""

import json
import os
import sqlite3
import tempfile
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit


_FIELDS = ("title", "article", "kind", "scope", "subject")
_DATES = ("promulgated", "effective", "law_effective")
_SCHEMA = """
CREATE TABLE snapshot (
    title TEXT NOT NULL,
    article TEXT NOT NULL,
    payload TEXT NOT NULL,
    synced_at TEXT NOT NULL,
    PRIMARY KEY(title, article)
) WITHOUT ROWID
"""


def _reference(item):
    if not isinstance(item, dict) or not isinstance(item.get("title"), str) or not item["title"].strip():
        raise ValueError("저장할 법령명을 확인하세요.")
    fields = {key: item[key] for key in _FIELDS if key in item}
    if any(value is not None and not isinstance(value, str) for value in fields.values()):
        raise ValueError("조문 설명 형식이 올바르지 않습니다.")
    if "url" in item:
        link = urlsplit(item["url"])
        if link.scheme == "https" and link.netloc in ("www.law.go.kr", "law.go.kr"):
            fields["url"] = link._replace(query="", fragment="").geturl()
    return fields


def _date(value):
    if value is None:
        return None
    if not isinstance(value, str) or len(value) != 8 or not value.isascii() or not value.isdigit():
        raise ValueError("날짜는 YYYYMMDD 형식이어야 합니다.")
    datetime.strptime(value, "%Y%m%d")
    return value


def _article(item):
    row = _reference(item)
    if not row.get("article") or not isinstance(item.get("text"), str) or not item["text"].strip():
        raise ValueError("본문이 있는 조문만 저장할 수 있습니다.")
    row["text"] = item["text"]
    row.update({name: _date(item[name]) for name in _DATES if name in item})
    row["related"] = [_reference(link) for link in item.get("related", [])]
    return row


def _history(item):
    row = _reference(item)
    row["article"] = ""  # Reserved key for a law's history.
    for name in ("current", "history"):
        row[name] = []
        for entry in item[name]:
            if not isinstance(entry, dict) or not entry.get("공포일자"):
                raise ValueError("공포일자 없는 연혁은 저장할 수 없습니다.")
            row[name].append({k: _date(entry.get(k)) for k in ("공포일자", "시행일자")})
    expected = "lsHistory" if row["history"] else "law"
    if not row["current"] or item.get("history_source") != expected:
        raise ValueError("연혁 출처와 목록을 확인하세요.")
    row["history_source"] = expected
    return row


def _open(path):
    # Read through a new connection on each call so a refresh requires no restart.
    return closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True))


def write_snapshot(path, articles, histories) -> str:
    """Atomically replace one snapshot, returning its UTC creation timestamp."""
    target = Path(path).expanduser()
    if target.exists():
        try:
            with _open(target) as previous:
                previous.execute("SELECT title, article, payload, synced_at FROM snapshot LIMIT 0")
        except sqlite3.Error as exc:
            raise ValueError("기존 파일이 법령 스냅샷이 아니므로 덮어쓰지 않습니다.") from exc
    target.parent.mkdir(parents=True, exist_ok=True)
    synced_at = datetime.now(UTC).isoformat()
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
        staging = Path(temp.name)
    try:
        with closing(sqlite3.connect(staging)) as db, db:
            db.execute(_SCHEMA)
            for records, clean in ((articles, _article), (histories, _history)):
                for item in records:
                    row = clean(item)
                    db.execute(
                        "INSERT INTO snapshot VALUES (?, ?, ?, ?)",
                        (row["title"], row["article"], json.dumps(row, ensure_ascii=False), synced_at),
                    )
            if not db.total_changes:
                raise ValueError("빈 스냅샷으로 교체할 수 없습니다.")
        os.replace(staging, target)
    except sqlite3.IntegrityError as exc:
        raise ValueError("중복된 법령 또는 조문입니다.") from exc
    finally:
        staging.unlink(missing_ok=True)
    return synced_at


def _read(path, title, article):
    if not path:
        return None
    target = Path(path).expanduser()
    if not target.is_file():
        return None
    try:
        with _open(target) as db:
            record = db.execute(
                "SELECT payload, synced_at FROM snapshot WHERE title=? AND article=?",
                (title, article),
            ).fetchone()
        if not record:
            return None
        payload, stamp = record
        data = json.loads(payload)
        row = _article(data) if article else _history(data)
        if (title, article) != (row["title"], row["article"]) or datetime.fromisoformat(stamp).tzinfo != UTC:
            raise ValueError("스냅샷 식별 정보 오류")
    except (sqlite3.Error, KeyError, TypeError, ValueError) as exc:
        raise ValueError("법령 스냅샷을 확인할 수 없습니다. 다시 동기화하세요.") from exc
    status = "오프라인 저장본 · 동기화 이후 개정 여부와 적용 시점은 공식 원문에서 확인"
    if not article:
        status += " · 연혁 미확인, 공포일 기준 목록만 제공" if not row["history"] else " · 수집한 연혁만 표시"
    return dict(row, offline=True, synced_at=stamp, status=status)


def read_article(path, title, article) -> dict | None:
    return _read(path, title, article) if article else None


def read_history(path, title) -> dict | None:
    return _read(path, title, "")
