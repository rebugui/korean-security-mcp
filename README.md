<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img src="assets/logo-light.svg" width="880" alt="Korean Security MCP">
  </picture>
</p>

<h1 align="center">Korean Security MCP</h1>

<p align="center">한국 정보보안 실무 질문에서 법률·시행령·고시 원문까지</p>

<p align="center">
  <a href="docs/usage.md">설치와 연결</a> ·
  <a href="docs/QUESTIONS.md">실무 질문 32개</a> ·
  <a href="docs/SOURCES.md">법령 출처</a> ·
  <a href="docs/development.md">개발과 검증</a>
</p>

## 어떤 질문에 쓸 수 있나요?

| 질문 | 먼저 확인할 근거 |
|---|---|
| 앱에서 마이크 권한을 요청할 때 무엇을 알려야 하나요? | 정보통신망법 제22조의2와 시행령 제9조의2 |
| 회원의 GPS 정보를 수집하려면 어떤 동의가 필요한가요? | 위치정보법 제18조 |
| 상담원이 고객 정보를 열람한 기록은 얼마나 보관해야 하나요? | 개인정보 보호법 제29조와 안전성 확보조치 기준 제8조 |

검색 결과에서 공식 조문과 참고 안내서를 구분해 볼 수 있습니다. [도구별 입력 예시와 지원 범위](docs/usage.md#도구)를 확인하세요.

## 빠른 시작

Python 3.12 이상과 [uv](https://docs.astral.sh/uv/)가 필요합니다. 저장소 루트에서 실행하세요.

```sh
uv run --locked --no-dev server.py
```

기본 서버는 표준 입력에서 MCP 요청을 기다립니다. [클라이언트 연결 설정](docs/usage.md#기본-stdio-실행)을 복사해 사용할 수 있습니다.

- **키 없이 검색** — 법률·시행령·고시에서 관련 조문과 공식 링크를 찾습니다.
- **오프라인 본문** — [조문 8개를 SQLite에 저장](docs/usage.md#키-없이-본문-읽기)하면 네트워크 없이 읽을 수 있습니다.
- **로컬 HTTP** — [같은 컴퓨터에서 여러 클라이언트 연결](docs/usage.md#http-연결)을 지원합니다.

실시간 법률 본문과 개정 연혁 조회에는 법제처에서 승인한 `LAW_OC`가 필요합니다. [도구별 지원 범위](docs/usage.md#도구)를 확인하세요.

## TypeScript 시험판

[Korean Law MCP 기반 브랜치](https://github.com/rebugui/korean-security-mcp/tree/info-security)는 같은 질문 32개로 검증한 Node.js 버전입니다. 연결 방식은 stdio이며 도구 이름과 설정은 이 버전과 다릅니다.
