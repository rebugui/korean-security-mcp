"""Optional live test. Print no key, request URL, or remote payload."""
import os
import sys

from korean_security_mcp.server import RULE, TOPICS, get_article, check_amendments


def main():
    if not os.getenv("LAW_OC", "").strip():
        sys.exit("LAW_OC 미설정 · 실시간 검증을 수행하지 않았습니다.")
    failed = False
    for law, article, subject in TOPICS:
        if law == RULE:
            continue
        for name, check in [
            ("조문", lambda: "".join(subject.split()) in "".join(get_article(law, article)["text"].split())),
            ("연혁", lambda: check_amendments(law)["history_source"] == "lsHistory"),
        ]:
            try:
                ok = check()
            except (ValueError, KeyError):
                ok = False
            print(law, name, "OK" if ok else "미확인")
            failed |= not ok
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
