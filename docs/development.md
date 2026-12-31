# 개발과 검증

| 경로 | 내용 |
|---|---|
| [src/korean_security_mcp](../src/korean_security_mcp/) | MCP 도구, 법령 목록과 검색 규칙, 응답 해석, HTTP 및 SQLite |
| [tests](../tests/) | 단위 테스트와 통합 테스트 |
| [tests/data](../tests/data/) | 한국어 실무 질문과 기대 결과 |
| [scripts](../scripts/) | 브라우저, 설치 패키지, 실시간 API 검증 |
| [docs](./) | [기획](PRODUCT.md) · [팀 운영](TEAM.md) · [작업 기록](STATUS.md) |

루트의 `server.py`는 기존 MCP 클라이언트 설정을 위한 진입점입니다. 구현은 `src/korean_security_mcp/`에서 수정하세요.

```sh
uv sync --locked
uv run --locked pytest -q
sh scripts/verify_install.sh
```

## 공식 페이지 표시 확인

Chrome이 설치된 환경에서 `uv run --with playwright python scripts/verify_links.py`를 실행하면 등록 조문 8개의 국가법령정보센터 링크를 엽니다. 별도 클릭이나 스크롤 없이 문서명과 조문 제목이 화면에 표시되는지 검사합니다. 네트워크가 필요한 별도 검사이며 서버 실행 시 Playwright는 필요하지 않습니다.

`find_legal_basis`의 `review_hint`는 조문별로 다음에 확인할 사항을 안내합니다. 예를 들어 안전조치 일반 조문만으로 개별 보안 수단의 세부 요건까지 판단할 수는 없습니다.

## 설치 패키지와 검증

- `uv build`로 배포 파일을 만들고 `uv tool install dist/korean_security_mcp-0.2.0-py3-none-any.whl`로 설치하면 MCP 클라이언트 명령에 `korean-security-mcp`를 지정할 수 있습니다. 인자가 없으면 stdio로 실행합니다.
- `sh scripts/verify_install.sh`는 임시 Python 3.12 환경에 wheel을 설치하고 실제 stdio 연결에서 다섯 도구와 키 누락 후 세션 복구를 시험합니다.
- `uv run --locked python scripts/verify_live.py`는 LAW_OC가 있는 환경에서 법률 3개의 본문과 연혁을 확인합니다. 미설정·미확인 시 실패 상태로 끝납니다. 키를 파일에 적거나 커밋하지 마세요.
- 조문 제목은 `subject`, 검토 범위는 `scope`, 함께 확인할 근거는 `related`로 제공합니다. 예를 들어 단말의 마이크 접근을 물으면 정보통신망법 제22조의2와 시행령 제9조의2를 함께 확인할 수 있습니다. [조문별 출처와 적용 범위](SOURCES.md)를 참고하세요.

연혁 응답의 `current`는 공포일 기준 목록입니다. `history_source=lsHistory`이면 확인한 HTML 표의 날짜가 `history`에 들어갑니다. `history_source=law`와 빈 목록은 연혁을 확인하지 못한 상태입니다. 개정이 없다는 뜻으로 쓰지 마세요. 조문 조회의 `effective`와 `law_effective`는 각각 조문과 법령의 시행일입니다. 날짜가 없거나 유효하지 않으면 null을 반환합니다.
