# 사용 방법

[README](../README.md) · [문서 맵](README.md)

SQL 파일 준비부터 리포트 확인까지의 순서. 그림 중심의 안내: [usage.html](usage.html).

현재 연결 방식: **Claude Code·Codex → 로컬 SQLPVI Skill → SQLPVI CLI**.
MCP 서버·MCP 등록 설정의 현재 구현 없음.
입력: `.sql` 파일. 출력: SQL 구조·참조·실행 계획의 HTML 또는 JSON 리포트.

```mermaid
flowchart LR
    File["1. SQL 파일 준비"] --> Request["2. 에이전트에 요청"]
    Request --> Skill["로컬 Skill의 CLI 호출"]
    Skill --> Analyze["SQL 구조·참조 분석"]
    Analyze --> HTML["3. HTML 생성 경로 확인"]
    HTML --> Browser["4. 브라우저에서 리포트 열기"]
```

## Step 1. 프로젝트와 SQL 파일 준비

작업 위치: 이 저장소의 프로젝트 폴더.
처음 설치: [기본 설치](install.md#기본-설치).
첫 분석 입력: 저장소의 `fixtures/sql/join.sql`.

## Step 2. 에이전트 대화에서 요청

아래 내용의 입력 위치: **Codex 대화창**. Claude Code에서는 `$sqlpvi` 대신 `/sqlpvi`.
PowerShell 명령과의 구분.

```text
$sqlpvi
입력: fixtures/sql/join.sql
HTML 출력: artifacts/sqlpvi-join.html
```

짧은 요청: `$sqlpvi join`처럼 파일 이름 일부만 입력하거나 쿼리를 그대로 붙여 넣기. 출력 경로 생략 시 `artifacts/`에 저장.

Skill의 역할: SQLPVI CLI 실행과 실제 출력 확인.
성공 응답에서 확인할 항목: 종료 결과·생성한 HTML 경로.

직접 실행을 선택한 경우의 **PowerShell 명령**:

```powershell
uv --cache-dir .uv-cache run --no-sync sqlpvi analyze fixtures/sql/join.sql --output artifacts/sqlpvi-join.html
```

`--no-sync`의 전제: [설치](install.md) 절차로 필요한 패키지를 준비한 기존 환경.

설명 추가: `--notes 설명.json` 지정 시 개요에 요약·계산 순서·확인할 점 표시. HTML 전용. 에이전트 사용 시 자동 작성.
파일 형식의 예: [delivery-bottleneck.notes.json](examples/delivery-bottleneck.notes.json). 백틱으로 감싼 부분은 코드로 표시.

## Step 3. HTML 리포트 열기

PowerShell의 열기 명령:

```powershell
Invoke-Item artifacts/sqlpvi-join.html
```

읽는 순서: 개요 → 테이블 관계도 → SQL Flow. SQL 원문·참조·AST는 제목을 눌러 펼침.
AST: SQL을 문법 조각으로 나눈 구조. 분석기가 쿼리를 의도대로 읽었는지 확인하는 용도.
`PARSED`: Parser 처리 성공. 실제 DB의 실행 가능성·객체 존재 보증 제외.
`AMBIGUOUS`·`UNRESOLVED`: 확정 근거가 부족한 참조.

## Step 4. DB 실행 계획이 필요한 경우

기본 파일 분석의 DB 접속 없음.
추가 조건: DB별 Extra·조회 전용 계정·접속 URL 준비 후 `--database` 명시.
DB 분석 명령은 [DB 분석 실행](database.md#db-분석-실행)에서 선택.

```mermaid
flowchart TD
    SQL["SQL 파일"] --> Mode{"분석 선택"}
    Mode -->|"기본"|Static["DB 접속 없이 구조 분석"]
    Mode -->|"--database"|Estimated["선택 DB의 예상 실행 계획 조회"]
    Mode -->|"PostgreSQL --database --runtime"|Runtime["조회 Query 실제 실행·측정"]
    Static --> Report["HTML / JSON 리포트"]
    Estimated --> Report
    Runtime --> Report
```

Runtime 선택의 의미: 실제 조회 Query 실행. 명시적 요청이 필요한 별도 모드.
기본 Skill의 범위: 정적 파일 분석. DB 실행 요청의 자동 확대 금지.

## 반복 수정: 한 번 실행과 저장 감지

`--watch`: 같은 SQL 파일의 저장 후 정적 HTML 자동 재생성.
아래 명령의 최초 실행 후 PowerShell 유지.

```powershell
.\.venv\Scripts\sqlpvi.exe analyze artifacts/my-query.sql --output artifacts/my-query.html --watch
```

사용 순서: 메모장의 SQL 수정·Ctrl+S → 자동 분석 → 열린 HTML에서 F5.
종료: PowerShell의 Ctrl+C.

```mermaid
flowchart LR
    Save["SQL 수정·저장"] --> Watch["--watch의 변경 감지·자동 분석"]
    Watch --> HTML["같은 HTML 파일 갱신"]
    HTML --> Refresh["브라우저 F5로 확인"]
```

전제: 기존 설치와 분석할 SQL 파일 준비.
감지 기준: 0.5초 간격의 파일 내용 비교. 변경 없는 파일의 반복 분석 없음.
문법 오류·파일 부재: 터미널 오류 표시와 이전 HTML 유지. 수정 저장 후 재분석.
지원 범위: 정적 HTML. `--database`·JSON 출력과의 결합 거부.

## 쿼리 입력 화면

```powershell
uv --cache-dir .uv-cache run --no-sync sqlpvi serve
```

1. 열린 화면에 조회 쿼리 붙여 넣기.
2. DB 종류 선택 후 `분석하기` 또는 Ctrl + Enter.
3. 아래에 표시된 개요·테이블 관계도·SQL Flow 확인. 관계도의 테이블을 누르면 연결 조건 표시.

주소: `http://127.0.0.1:8765/`. 다른 포트: `--port 9000`. 브라우저 자동 열기 해제: `--no-open`.
접속 범위: 이 PC. 다른 사이트에서 보낸 요청 거부. 쿼리의 파일 저장·로그 기록·DB 실행 없음.

## JSON 출력

자동화용 출력 지정: `--format json`.

```powershell
uv --cache-dir .uv-cache run --no-sync sqlpvi analyze fixtures/sql/join.sql --format json --output artifacts/join.json
```

JSON의 `static_references`: 최초 정적 참조의 보존본. 기존 `references`: 현재 근거를 반영한 참조.
`scopes`: 쿼리별 참조 대상과 다음 탐색 범위. `source.column`: 토큰이 시작하는 열(1부터).
`table_map`: 관계도에 쓰는 테이블·JOIN·조건.
새 필드의 추가에 따른 엄격한 JSON 소비 코드의 확인 필요.

JSON의 파이프·리다이렉트 출력: 한글 등 ASCII 밖 문자의 `\u` 표기. `--output` 파일: UTF-8 원문자.
