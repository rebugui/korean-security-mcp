<p align="center">
  <img src="assets/logo.svg" width="120" height="120" alt="법전과 방패를 결합한 Korean Security MCP 로고">
</p>

<h1 align="center">Korean Security MCP</h1>

<p align="center">한국 정보보안 실무 질문에서 법률·시행령·고시 원문까지</p>

국내 정보보안 법령을 검색하고 관련 조문을 확인하는 MCP 서버입니다. Python 3.12 이상과 uv로 실행하며, 로컬 stdio와 HTTP 연결을 지원합니다.

## 키 없이 본문 읽기

공식 사이트를 열 수 있는 환경에서 Chrome과 Playwright로 지정된 8개 조문을 개인용 SQLite 파일에 저장합니다. 의존성은 최초에 미리 설치하세요.

```sh
uv run --with playwright python server.py --snapshot articles.sqlite
uv run --locked --offline python server.py --offline articles.sqlite
```

앞의 `--offline`은 uv의 패키지 다운로드를 막고 뒤의 옵션은 서버에서 법제처 요청을 차단합니다. 다른 기기에서는 설치한 명령 `korean-security-mcp --offline articles.sqlite`로도 실행할 수 있습니다. 날짜가 다르면 등록 당시 원문과 적용 시점의 차이를 확인하세요. 저장 시각은 UTC `synced_at`, 문서 시행일은 `law_effective`입니다. 조문 시행일이 별도로 확인되지 않으면 `effective`는 null입니다.

| 데이터 준비 방법 | 본문 | 개정 연혁 |
|---|---|---|
| 기본 실행, 인증값 없음 | 링크 | 조회 불가 안내 |
| `--snapshot articles.sqlite` 후 `--offline articles.sqlite` | 법률·시행령·고시 8개 조문 | 미저장 안내 |
| 서버의 LAW_OC 설정 | 대상 법률의 조문 조회 시도 | 첫 100건에서 확인한 날짜 |
| `--sync api.sqlite` 후 `--offline api.sqlite` | 등록 법률 조문 3개 | 동기화한 연혁 |

두 갱신 명령은 성공 시 파일 전체를 교체하므로 서로 다른 파일명을 사용하세요. 갱신이 실패하면 이전 파일을 유지합니다. `--sync`는 승인받은 LAW_OC가 필요하고, 실제 인증 응답은 아직 검증하지 않았습니다.

## HTTP 연결

```sh
uv run --locked python server.py --http --port 18761 --offline articles.sqlite
```

MCP 클라이언트에서 Streamable HTTP 주소 `http://127.0.0.1:18761/mcp`를 사용합니다. 다른 기기에서 접속할 수 없습니다. 오프라인 옵션을 생략하면 서버 환경의 LAW_OC가 적용됩니다. 사용자 질문은 서버로 전송되며 클라이언트는 법제처 인증값을 입력하지 않습니다. URL 쿼리는 거부합니다.

- KSEC_HTTP_TOKEN을 설정하면 별도의 Bearer 토큰을 요구합니다. 미설정 시 같은 컴퓨터의 다른 프로세스도 접근할 수 있습니다.
- KSEC_HTTP_RPM과 KSEC_HTTP_DAILY 기본값은 프로세스 전체 최근 60초 60회, 24시간 1,000회입니다. MCP 초기화 등도 포함하며 재시작 시 초기화됩니다. 법제처 호출 할당량과는 별개입니다.
- 외부 공개 전 [법제처 신청 조건](https://open.law.go.kr/LSO/information/guide.do), 운영 승인 범위, 출처 표시와 [이용 정책](https://www.law.go.kr/LSW/legalCopyright.do?menuId=803&subMenuId=79)을 확인하세요. 인터넷 공개용 HTTPS, 접근 제어, 프록시 구성은 포함하지 않습니다.

## 기본 stdio 실행

```sh
uv sync --locked
uv run --locked pytest -q
uv run --locked server.py
```

마지막 명령은 표준 입력에서 MCP 요청을 기다립니다. MCP 클라이언트 설정에서 아래 경로를 실제 저장소 절대경로로 바꾸세요.

```json
{
  "mcpServers": {
    "korean-security": {
      "command": "uv",
      "args": ["--directory", "/path/to/korean-security-mcp", "run", "--locked", "--no-dev", "server.py"]
    }
  }
}
```

## 도구

| 도구 | 예시 입력 | 결과 |
|---|---|---|
| search_security_law | 개보법 | 법률 3종과 등록 시행령 2종에서 문서명 검색 |
| search_regulation | 로그 보관 | 개인정보의 안전성 확보조치 기준 링크 |
| find_legal_basis | 모바일 앱 접근권한 | 정보통신망법 제22조의2 후보 |
| get_article | 정보통신망법, 제22조의2 | 법률 또는 등록된 시행령·고시 링크. LAW_OC 설정 시 법률만 본문 조회 시도 |
| check_amendments | 개인정보 보호법 | LAW_OC 필요. 연혁 검색 첫 100건 중 이름과 공포일을 확인한 행만 반환 |

약칭과 조문을 함께 쓰면 등록한 근거로 바로 연결됩니다. 예를 들어 `정보통신망법 시행령 제9조의2`는 단말 접근권한의 범위를 정한 시행령으로 연결됩니다. 미지원 시행령이나 시행규칙은 모법으로 대체하지 않습니다.

처음에는 “find_legal_basis로 접속기록 보관 관련 법률과 고시를 나눠 보여줘”라고 요청해 보세요. 검색은 로컬 키워드 사전 범위로 한정됩니다. 빈 결과는 의무가 없다는 뜻이 아닙니다. 적용 대상, 예외, 시행일과 최신 원문을 직접 확인하세요.

## 출처와 제한

[앱 접근권한](https://law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1028660793) · [개인위치정보 수집](https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1029559615) · [안전조치의무](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1035328875) · [접속기록 고시](https://www.law.go.kr/LSW/admRulSideInfoP.do?admRulSeq=2100000281400&chrClsCd=010201&dashNo=&docCls=jo&joBrNo=00&joNo=0008&urlMode=admRulScJoRltInfoR)

실시간 기능은 실험 단계입니다. [법제처 조문 조회](https://open.law.go.kr/LSO/openApi/guideResult.do?htmlName=lsNwJoListGuide) 및 [연혁 조회](https://open.law.go.kr/LSO/openApi/guideResult.do?htmlName=lsHstListGuide)의 인증값은 서버 프로세스 환경변수 LAW_OC로만 전달하세요. 이때 법제처로 인증값과 조회 대상 식별 정보가 전송됩니다. 공포일과 시행일은 다를 수 있습니다. 모의 XML·HTML 테스트 결과만으로 현행 조문이라고 판단하지 마세요.

[제품 기획과 인수 기준](PRODUCT.md) · [팀 운영](TEAM.md)

## 공식 페이지 표시 확인

Chrome이 설치된 환경에서 `uv run --with playwright python verify_links.py`를 실행하면 등록 조문 8개의 국가법령정보센터 링크를 엽니다. 별도 클릭이나 스크롤 없이 문서명과 조문 제목이 화면에 표시되는지 검사합니다. 네트워크가 필요한 별도 검사이며 서버 실행 시 Playwright는 필요하지 않습니다.

`find_legal_basis`의 `review_hint`는 조문별로 다음에 확인할 사항을 안내합니다. 예를 들어 안전조치 일반 조문만으로 개별 보안 수단의 세부 요건까지 판단할 수는 없습니다.

## 설치 패키지와 검증

- `uv build`로 배포 파일을 만들고 `uv tool install dist/korean_security_mcp-0.2.0-py3-none-any.whl`로 설치하면 MCP 클라이언트 명령에 `korean-security-mcp`를 지정할 수 있습니다. 인자가 없으면 stdio로 실행합니다.
- `sh verify_install.sh`는 임시 Python 3.12 환경에 wheel을 설치하고 실제 stdio 연결에서 다섯 도구와 키 누락 후 세션 복구를 시험합니다.
- `uv run --locked python verify_live.py`는 LAW_OC가 있는 환경에서 법률 3개의 본문과 연혁을 확인합니다. 미설정·미확인 시 실패 상태로 끝납니다. 키를 파일에 적거나 커밋하지 마세요.
- 조문 제목은 `subject`, 검토 범위는 `scope`, 함께 확인할 근거는 `related`로 제공합니다. 예를 들어 단말의 마이크 접근을 물으면 정보통신망법 제22조의2와 시행령 제9조의2를 함께 확인할 수 있습니다. [조문별 출처와 적용 범위](SOURCES.md)를 참고하세요.

연혁 응답의 `current`는 공포일 기준 목록입니다. `history_source=lsHistory`이면 확인한 HTML 표의 날짜가 `history`에 들어갑니다. `history_source=law`와 빈 목록은 연혁을 확인하지 못한 상태입니다. 개정이 없다는 뜻으로 쓰지 마세요. 조문 조회의 `effective`와 `law_effective`는 각각 조문과 법령의 시행일입니다. 날짜가 없거나 유효하지 않으면 null을 반환합니다.
