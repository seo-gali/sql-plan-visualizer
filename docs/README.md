# 문서 맵

현재 사용법·작업 계약·과거 실행 기록의 구분.
정리 기준일: 2026-12-23.

```mermaid
flowchart TD
    Start["사용 목적 선택"] --> Use["소개·빠른 시작: 루트 README"]
    Use --> Guide["사용: usage.md · usage.html"]
    Use --> Example["리포트 예시: examples/delivery-bottleneck.html"]
    Use --> Db["DB 분석: database.md"]
    Start --> Build["개발: .project/plan.md"]
    Start --> Fix["품질 수정·검증 결과"]
    Start --> Security["보안 기준·점검 보고서"]
    Start --> Review["수정 전 점검·확장 설계"]
    Build --> Screen["화면: design.md"]
    Build --> Rules["운영: AGENTS.md"]
    Review --> History["과거 기록: archive/README.md"]
```

## 현재 기준

| 목적 | 시작 문서 | 관리 범위 |
| --- | --- | --- |
| 소개·설치·빠른 시작 | [README](../README.md) · [첫 화면](index.html) | 주요 기능과 문서 안내 |
| 리포트 예시 | [물류 쿼리 리포트](examples/delivery-bottleneck.html) | 현재 화면. 계산 순서와 확인할 점 포함 |
| 설치 | [설치](install.md) | 실행 환경·DB별 Driver·재설치 |
| 명령과 출력 | [사용 방법](usage.md) | 에이전트 요청·CLI·입력 화면·설명 추가·저장 감지·JSON |
| DB 분석 | [DB 실행 계획 분석](database.md) | 지원 범위·환경 변수·시험 DB·개선 후보 |
| 구조 검토 | [구조도](architecture.html) | 모듈의 의존 관계·실행 순서·검토할 점 |
| 분석 원리 | [동작 원리와 분석 범위](concepts.md) | 분석 흐름·판정 기준·도구 비교 |
| 개발 | [개발과 검증](development.md) | 테스트·검증 이력·문서 게시 |
| 처음 사용·대화 요청·결과 열기 | [그림 사용 안내](usage.html) | Claude Code·Codex 요청, 입력 화면, DB 모드 구분 |
| 라이선스 | [라이선스](licenses.md) | 저장소의 라이선스 상태·글꼴·패키지 |
| 보안 경계·공개 범위 | [보안 기준](../SECURITY.md) | 입력·입력 화면·에이전트 사용·CSP·DB 연결·Secret·Fixture 기준 |
| 보안 점검·출시 전 확인 | [2026-11-18~19 보안 보고서](security.html) | 수정·검사·비대상·미확인 항목 |
| 외부 리소스의 실제 해시 대조 | [2026-11-21 무결성 대조](resource-integrity-2026-11-21.md) | 패키지 원본·이미지 digest·Config 검증, 로컬 Layer의 미검증 기록 |
| 기능 범위·아키텍처·안전 계약 | [작업 계약](../.project/plan.md) | 구현 판단의 원본 |
| HTML 보고서·접근성 | [화면 설계](../design.md) | 제품 화면 기준 |
| 실행·승인·Git 운영 | [AGENTS](../AGENTS.md) | 작업 규칙 |
| 이어받을 작업·남은 문제 | [2026-12-23 Codex 인수인계](handover-codex-2026-12-23.md) | 변경·환경 변수·검증 결과·결정 필요 항목 |
| 품질 수정·검증 범위 | [2026-11-16 수정 기록](audit-fixes-2026-11-16.md) | SQL Flow·참조·설치 구분·테스트 개선 |
| 수정 전 문제·확장 순서 | [2026-11-15 전체 점검](architecture-review-2026-11-15.md) | 당시 재현 결과와 후속 설계 제안 |

문서 충돌 시 작업 규칙의 우선순위 적용. 점검 제안을 구현 완료나 승인으로 간주하지 않는 기준.

## 과거 근거

| 자료 | 역할 |
| --- | --- |
| [과거 기록 목록](archive/README.md) | Phase별 지침·실행 결과·기획 정리본의 연결 |
| [작업 경위 HTML](work-history-2026-11.html) | 2026-11-04~07의 요청·변경·검증·설치 실패 기록 |
| [샘플 보고서](examples/hash-spill.html) | 이전 화면 기준. 당시 합성 데이터의 실제 DB 결과 예시 |

과거 기록의 날짜·수치·한계 보존. 옛 실행 환경을 현재 상태로 사용하는 방식의 제외.
기존 파일·URL 유지. 새 사용법의 복제와 과거 결과의 덮어쓰기 제외.

## 갱신 위치

1. 기능·안전 계약 변경: `.project/plan.md`에 기준 반영.
2. 사용 가능한 기능 변경: 해당 주제의 문서에 명령·제약 반영. README에는 주요 기능과 링크만 유지.
3. 화면 계약 변경: `design.md`에 반영.
4. 실제 실행·실패 기록: 날짜가 있는 결과 문서에 추가.
5. 보관 기획서·옛 Phase 결과: 현재 사용법을 복제하는 추가 갱신 제외.
