<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img src="assets/logo-light.svg" width="880" alt="Korean Security MCP">
  </picture>
</p>

<h1 align="center">Korean Security MCP</h1>

<p align="center">한국 정보보안 실무 질문에서 법률·시행령·고시 원문까지</p>

<p align="center">
  <a href="#빠른-시작">설치와 연결</a> ·
  <a href="docs/QUESTIONS.md">실무 질문 36개</a> ·
  <a href="docs/SOURCES.md">법령 출처</a> ·
  <a href="#검증과-출처">개발과 검증</a>
</p>

## 어떤 질문에 쓸 수 있나요?

| 질문 | 먼저 확인할 근거 |
|---|---|
| 앱에서 마이크 권한을 요청할 때 무엇을 알려야 하나요? | 정보통신망법 제22조의2와 시행령 제9조의2 |
| 회원의 GPS 정보를 수집하려면 어떤 동의가 필요한가요? | 위치정보법 제18조 |
| 위치기반서비스에서 회원의 현재 위치를 회원이 지정한 가족에게 전달하면 언제 알려야 하나요? | 위치정보법 제19조 |
| 상담원이 고객 정보를 열람한 기록은 얼마나 보관해야 하나요? | 개인정보 보호법 제29조와 안전성 확보조치 기준 제8조 |

## 빠른 시작

Node.js 22.13 이상이 필요합니다. **실무 질문 검색과 저장본 조회는 키 없이** 사용할 수 있습니다. 실시간 법제처 조회에는 개인 인증키가 필요합니다.

```sh
git clone https://github.com/rebugui/korean-security-mcp.git
cd korean-security-mcp
npm ci --ignore-scripts
npm run build
```

MCP 클라이언트 설정에서 경로를 실제 설치 경로로 바꾸세요. 기본 연결은 stdio입니다.

```json
{
  "mcpServers": {
    "korean-security": {
      "command": "node",
      "args": ["/absolute/path/korean-security-mcp/build/index.js"]
    }
  }
}
```

이전 Python 클라이언트 설정에서는 실행 명령과 도구 이름을 변경해야 합니다. [버전 전환 안내](docs/STATUS.md)를 참고하세요.

### 인증키 없이 근거 찾기

`security_basis`에 질문, 법령 약칭(예: 개보법) 또는 조문을 입력하면 관련 법률, 시행령, 고시와 해설 자료를 구분해 보여줍니다.

```json
{"topic":"개인정보가 담긴 외장 SSD를 협력사에 가져갈 때 반출 절차가 필요한가요?"}
```

이 질문은 개인정보 보호법 제29조, 시행령 제30조, 안전성 확보조치 기준 제10조로 연결됩니다. 반출입 통제는 고시 제10조제3항의 단서를 확인하고, 잠금 보관은 제2항을 따로 확인하세요. 빈 결과는 등록 범위에서 근거를 찾지 못했다는 뜻입니다.

각 결과의 `url`은 국가법령정보센터 조문으로 연결됩니다. `next`가 있으면 그 안의 `name`과 `arguments`로 해당 본문을 조회할 수 있습니다.

| 연결 방식 | 같은 질문에서 고시 제10조를 읽는 방법 |
|---|---|
| 기본 | `url`을 열어 원문 확인 |
| 오프라인 | `next`로 `security_basis`를 다시 호출해 저장본과 저장 시각 확인 |
| 실시간 | `next`로 `get_admin_rule`을 호출해 검토한 고시 판본 조회 |

고시의 `edition`에는 [확인한 판본](https://www.law.go.kr/LSW/admRulLsInfoP.do?admRulSeq=2100000281400)의 일련번호, 시행일, 링크가 있습니다. 현재 시행 중인 판본이나 사건 당시의 판본과 다를 수 있습니다.

### 저장한 조문 읽기

Chrome이 설치돼 있으면 공식 사이트에서 개인용 조문 9개를 저장할 수 있습니다. 처음 저장할 때 네트워크를 사용하며 로그인과 인증키는 필요하지 않습니다. 이미 파일이 있으면 다른 파일명을 지정하세요.

```sh
npm run snapshot -- articles.sqlite
node tests/stdio.mjs articles.sqlite
```

클라이언트의 `args` 배열에 `"--offline", "/absolute/path/articles.sqlite"`를 추가하고 다시 연결하세요. `security_basis`에 `{"topic":"접속기록","include_text":true}`를 보내면 본문과 저장 시각을 함께 읽습니다. 기존 8개짜리 저장본에서는 위치정보법 제19조의 공식 링크만 표시됩니다. 해당 조문 본문까지 읽으려면 새 파일에 다시 저장하세요.

- 오프라인 모드에서는 실시간 API를 호출하지 않습니다. 저장 이후 개정 사항과 연혁은 확인할 수 없습니다.
- `law_effective`는 법령의 시행일입니다. 개별 조문 시행일인 `effective`가 비어 있으면 원문에서 확인하세요.
- 링크와 안내서는 검토를 돕는 자료입니다. 구체적인 적용 여부는 해당 시점의 조문, 부칙과 예외 조건을 확인하세요.

### 로컬 HTTP 연결

같은 컴퓨터에서 여러 클라이언트로 연결할 때 사용합니다. 저장본을 사용하지 않으면 `--offline articles.sqlite`를 생략하세요.

```sh
node build/index.js --http --port 8000 --offline articles.sqlite
```

클라이언트에 Streamable HTTP 주소 `http://127.0.0.1:8000/mcp`를 등록합니다. 기본 한도는 서버 전체에서 1분 60회, 24시간 1,000회이며 `KSEC_HTTP_RPM`과 `KSEC_HTTP_DAILY`로 조정합니다. HTTP로 실시간 API를 이용하려면 `LAW_OC`와 별도로 `KSEC_HTTP_TOKEN`을 설정하고 클라이언트에서 이 토큰을 Bearer 방식으로 전달하세요.

### 실시간 도구

개인이 승인받은 [법제처 공동활용](https://open.law.go.kr/) 인증키를 서버 환경변수 `LAW_OC`로 설정하고 오프라인 옵션을 제거하세요. 대화나 도구 인자에 키를 입력하지 마세요. 실시간 인증 API는 아직 모의 응답으로만 시험했습니다.

| 도구 | 입력 예시 |
|---|---|
| `get_law_text` | `{"lawName":"개인정보 보호법","jo":"제29조"}` |
| `get_admin_rule` | `{"id":"2100000281400","jo":"제8조"}` · 해당 판본의 일련번호를 확인하세요. |
| `compare_old_new` | `{"lawName":"개인정보 보호법","jo":"제29조"}` |
| `verify_citations` | `{"text":"개인정보 보호법 제29조"}` |

## 검증과 출처

`npm test`는 인증키 없이 실행합니다. 실무 질문 102개와 SQLite 처리를 검사하고, 실제 stdio 연결에서 [안내서 질문 36개](docs/QUESTIONS.md)와 USB 반출 질문 4개의 법령명과 조문을 대조합니다. 실시간 도구 4개는 모의 응답을 사용합니다. 저장본이 있으면 `node tests/stdio.mjs articles.sqlite`로 같은 40건의 stdio와 로컬 HTTP 응답, 저장된 본문과 날짜를 대조합니다.

승인된 `LAW_OC`가 서버 환경에 있으면 `npm run verify:live`로 법제처 실시간 조회 4개를 따로 확인할 수 있습니다. 법제처 API 사용량이 차감될 수 있습니다. 키가 없으면 요청을 보내기 전에 종료합니다.

법령 조회, 행정규칙, 신구조문 비교, 인용 검증 코드는 Chris의 [Korean Law MCP 4.15.75](https://github.com/chrisryugj/korean-law-mcp/tree/a6a47a0f6bd2fc2643f14108dc7f94f2978a598d)에서 가져왔습니다. 도구 등록과 요청 처리를 단순화하고 국내 정보보호 검색과 오프라인 저장 기능을 추가했습니다. [MIT 라이선스](LICENSE) · [원본 및 제3자 고지](NOTICE) · [공식 근거](docs/SOURCES.md)
