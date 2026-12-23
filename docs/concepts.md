# 동작 원리와 분석 범위

[README](../README.md) · [문서 맵](README.md)

SQLPVI가 답하는 질문, 분석 흐름, 정적 분석의 판정 기준.

## SQLPVI가 답하는 질문

> 이 JOIN이 어떤 테이블을 연결하고, 실제로 어떤 인덱스를 사용하는지 보여줘.

### SQL의 연결 관계 확인

DB 접속 없이 JOIN의 Table·Alias·연결 조건과 Column 참조 분석.
테이블 관계도에서 테이블·연결 조건·필터 확인. 테이블 선택 시 옆 패널에 연결 조건 표시, 관련 연결과 SQL 원문 위치 강조.
쿼리 전체를 그림 하나로 표시. CTE·서브쿼리는 별도 묶음으로 표시. 바깥 쿼리를 참조하는 테이블은 점선 상자로 표시.
관계도의 대상: 쿼리에 적힌 테이블과 컬럼. 외래 키와 쿼리 밖 테이블 제외.
확정 근거가 부족한 참조의 `AMBIGUOUS`·`UNRESOLVED` 유지.

### DB의 인덱스 선택 근거 확인

`--database` 지정 시 실제 DBMS가 생성한 예상 실행 계획 조회.
Execution Plan에서 JOIN 연산·테이블 접근 방식·응답에 포함된 인덱스 정보 확인.
인덱스 사용 판단의 근거: DB 실행 계획.
존재하는 인덱스 목록과 계획에서 선택된 인덱스의 구분.

예상 실행 계획: DB가 선택한 실행 예정 경로. 실제 실행 이력과의 구분.
실제 실행과 측정이 필요한 경우: PostgreSQL의 `--database --runtime` 명시.
Runtime 선택 시 조회 Query의 실제 실행과 Actual Rows·Loops·Time 등 확인.

```mermaid
flowchart TD
    SQL["분석할 SELECT SQL"] --> Static["정적 분석: JOIN 관계·참조·SQL Flow"]
    SQL -->|"--database 명시"|DB["DBMS의 예상 실행 계획 조회"]
    DB --> Plan["JOIN 연산·접근 방식·인덱스 정보"]
    Static --> Report["HTML에서 SQL 구조와 DB 판단의 근거 확인"]
    Plan --> Report
```

## 분석 흐름

문서 그림: Mermaid 다이어그램. 표시 조건: Mermaid 지원 Markdown 뷰어.

```mermaid
flowchart TD
    SQL["SQL 파일 또는 입력 화면의 쿼리"] --> Static["정적 구조·참조 분석"]
    Static --> Mode{"DB 모드 지정"}
    Mode -->|"기본 모드"|Report["공통 Report 모델"]
    Mode -->|"--database"|Safety["허용 SQL·최소 권한·Timeout 검증"]
    Safety --> Plan["Estimated 계획 또는 PostgreSQL Runtime 수집"]
    Plan --> Evidence["실측 근거 충족 시 개선 후보 추가"]
    Evidence --> Report
    Report --> Output["Standalone HTML / JSON"]
```

- 기본 동작: DB 접속 없는 정적 분석.
- `PARSED`: Parser 처리 성공 표시. 실제 DB 실행 가능성 보증 제외.
- SQL Flow: SQL 구조 표현. DBMS 실행 순서와의 구분.
- HTML의 순서: 개요·테이블 관계도·SQL Flow·SQL 원문·참조·AST. DB 모드에서는 실행 계획 추가.
- SQL Flow의 표시: 결과가 만들어지는 단계를 문장으로 설명. 연산 그래프의 세부 내용은 JSON에 유지.
- 개요의 계산 순서·확인할 점: 에이전트나 사용자가 작성한 설명(`--notes`). 분석 엔진의 판정과 구분.
- 입력 화면(`sqlpvi serve`): 같은 정적 분석 사용. DB 모드와 설명 표시 제외.
- 화면 조작: 한/영 전환, 구역 접기, 작은 화면 지원. 참조·AST를 펼친 상태에서 SQL 원문의 토큰 선택 시 연결된 항목 강조.
- 분석 대상: SQL 구조와 실행 근거. 일반 조회 결과 행 수집·반환 제외.

## 정적 분석·참조 보강

2026-11-15 점검에서 발견한 문제의 [수정·검증 기록](audit-fixes-2026-11-16.md).

- 관계도의 한계: `LATERAL` 서브쿼리에서 온 일부 Column은 `UNRESOLVED`로 표시.
- 윈도 함수: `Window` 노드 표시. 일반 `Aggregate`와의 구분.
- 집합 연산: `UNION`·`INTERSECT`·`EXCEPT` 뒤 `Sort → Offset → Limit` 연결.
- FROM·JOIN: SQL에 적힌 순서와 괄호 구조대로 연결. 서브쿼리·`LATERAL`·`APPLY`·`unnest` 포함.
- 서브쿼리: 해당 서브쿼리를 사용하는 JOIN 조건·`WHERE`·SELECT 목록 등의 노드에 연결.
- 데이터 변경 CTE: `Insert`·`Update`·`Delete`·`Merge` 노드와 경고 표시. 대상 Table·Column의 참조 목록 제외.
- 반복 연산: `a AND b AND c`처럼 이어진 같은 연산자의 항을 AST 노드 하나에 나열.
- SQL Server 식별자: 원문의 대소문자 유지. 이름 대조만 대소문자 구분 없이 수행.
- Catalog 재적용: 매번 원래 정적 후보에서 재판정. 이전 Metadata·경고의 갱신.
- Catalog 판정 범위: 바깥 쿼리의 Column, `USING`·`NATURAL`로 합쳐진 Column, `GROUP BY`에 쓴 SELECT 별칭.
  SELECT 별칭의 후보 표기: `SELECT list`.

## Database Architect와의 차이

Database Architect의 중심: **DB를 어떻게 설계하고 변경할지에 대한 판단**.
SQLPVI의 중심: **작성한 SQL의 연결 관계와 DB 실행 계획의 근거 확인**.

| 구분 | Claude Code Database Architect | SQLPVI |
| --- | --- | --- |
| 대표 질문 | 테이블·PK/FK·인덱스·데이터 격리의 설계 방법 | JOIN의 연결 대상과 실행 계획의 인덱스 사용 정보 |
| 동작 방식 | Claude가 역할 지침을 읽고 도구 사용 | Python 분석 엔진 실행, Skill의 CLI 호출 |
| 결과물 | 설계안·DDL·마이그레이션 코드·검토 의견 | AST·참조·SQL Flow·실행 계획의 HTML·JSON |
| DB 검증 | 공개 지침의 실제 DB 테스트 요구 | 명시적 DB 모드의 계획 수집, PostgreSQL Runtime의 실제 측정 |
| 변경 범위 | 요청·권한 범위의 파일 작성·수정과 명령 실행 | 입력 SQL·인덱스·스키마의 자동 변경 금지 |

비교 근거: [Database Architect 공개 지침](https://github.com/davila7/claude-code-templates/blob/main/cli-tool/components/agents/database/database-architect.md).
지침에 명시된 역할의 비교이며, 해당 에이전트의 설치·실행 검증은 미수행.

함께 쓰는 흐름: 설계 에이전트의 SELECT 제안 → SQLPVI 구조·실행 계획 확인 → 사용자 판단.
SQLPVI의 검증 범위 밖: CREATE TABLE·RLS 정책·마이그레이션·롤백의 안전성.
실행 계획의 인덱스 선택 확인과 최적 인덱스 설계 보증의 구분.
