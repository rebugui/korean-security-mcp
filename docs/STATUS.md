# 0.3.0 전환 안내

2026년 12월 31일, 정보보호 전용 TypeScript 서버를 `master`로 통합했다. 새 설치와 예약 개발 검증은 이 브랜치를 사용한다. 설치 방법은 [README](../README.md)에 있다.

## 기존 연결 변경

기존 환경을 유지한 상태에서 다른 포트나 별도 stdio 설정으로 먼저 확인할 수 있다. Python 버전에서 Chrome으로 저장한 SQLite는 `--offline`으로 그대로 읽는다. 실행 중인 이전 서비스는 소스 변경만으로 업데이트되지 않는다.

| 기존 Python 도구 | 0.3.0에서 사용하는 방법 |
|---|---|
| search_security_law, search_regulation | security_basis에 법령명이나 약칭을 넣어 등록 조문을 찾는다. |
| find_legal_basis | security_basis에 같은 질문을 입력한다. 연결된 조문을 하나의 배열로 받는다. |
| get_article | security_basis에 조문명을 넣고 include_text를 켜면 웹 저장본을 읽는다. 실시간 원문은 get_law_text와 get_admin_rule로 나누어 조회한다. |
| check_amendments | compare_old_new로 신구조문을 대조한다. 전체 연혁 목록은 국가법령정보센터에서 확인한다. |

verify_citations는 인용 검증용이다. 실시간 조회 4개는 서버의 개인 LAW_OC가 필요하다. 본문 저장은 `npm run snapshot -- 새파일명.sqlite`를 이용한다. 기존 Python의 인증 기반 연혁 동기화 명령은 이 버전에서 지원하지 않는다.

## 검증 범위

- [공식 안내서 기반 질문](QUESTIONS.md) 32건, 기획 질문 102건, 독립 QA 질문 15건으로 근거 조문 연결을 확인했다. 사용자의 개별 사건에 대한 법률 판단을 자동 검증한 결과는 아니다.
- 명시한 조문을 다른 법령으로 잘못 연결하지 않는지, 미등록·복수 조문을 보류하는지, 개보법과 시행령을 구별하는지 확인했다.
- 실시간 인증 API는 모의 응답으로 시험했다. 승인된 개인 키를 이용한 실측은 남아 있다.
- [Python 버전과 검증 기록](https://github.com/rebugui/korean-security-mcp/tree/d051d7501c5d73ddfc621ef5c45fad0bfe6518ad/docs)은 이전 커밋에 보존했다.

[기획 기준](PRODUCT.md) · [개발팀 운영](TEAM.md) · [조문과 적용 범위](SOURCES.md)

## 위치 수집과 이용·제공 구분

위치정보법 제19조를 추가했다. 위치기반서비스사업자의 이용·제공 질문이 제18조 수집으로 연결되거나 단말 권한만 추천되는 문제를 수정했다. [안내서 질문](QUESTIONS.md)에 U1~U4를 추가했다. 저장본에 제19조가 없으면 공식 링크를 표시한다.

동일한 실무 질문 6건의 정확한 조문 연결이 3건에서 6건으로 개선됐다. 별도 대조 2건에서 도형의 좌표를 개인의 위치로 잘못 해석한 문제를 고치고, 실제 stdio에서 8건을 재확인했다. Chrome으로 수집한 새 저장본 9건과 기존 저장본 8건의 호환성을 확인했다.
