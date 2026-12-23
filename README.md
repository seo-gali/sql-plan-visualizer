# SQL Plan Visualizer (SQLPVI)

SQL 파일의 JOIN 관계와 DB 실행 계획을 HTML 한 장으로 보여 주는 분석 도구.

[프로젝트 소개](https://seo-gali.github.io/sql-plan-visualizer/) · [그림 사용 안내](https://seo-gali.github.io/sql-plan-visualizer/usage.html) · [문서 맵](docs/README.md)

![SQLPVI 리포트의 첫 화면. 위에 개요, 아래에 테이블 관계도와 보는 방법 패널. CTE recent·sales와 서브쿼리 WHERE NOT EXISTS 상자가 테이블 6개가 있는 메인 쿼리 상자로 이어짐](docs/images/report-map.png)

예제 `fixtures/sql/shop-sales.sql`의 실제 분석 화면.

## 확인할 수 있는 내용

- **테이블 관계도:** 쿼리 전체의 테이블 연결을 그림 한 장으로 표시. 테이블 선택 시 연결된 테이블과 JOIN 조건·필터·컬럼 표시.
- **SQL Flow:** 결과가 만들어지는 과정을 번호와 쉬운 말로 설명.
- **참조:** Column이 가리키는 Table. 근거가 부족한 참조는 `AMBIGUOUS`·`UNRESOLVED`로 표시.
- **실행 계획:** DB가 선택한 JOIN 연산·접근 방식·인덱스. `--database` 지정 시에만 조회.
- **개선 후보:** PostgreSQL 실측에서 근거가 확인된 디스크 정렬·해시 임시 파일.

기본 분석의 DB 접속 없음. 입력 SQL·인덱스·스키마의 자동 변경 없음.

## 빠른 시작

준비: Python 3.13.15, [uv](https://docs.astral.sh/uv/). 실행 위치: 저장소 루트의 PowerShell.

```powershell
uv --cache-dir .uv-cache sync --locked --no-dev
uv --cache-dir .uv-cache run --no-sync sqlpvi analyze fixtures/sql/shop-sales.sql --output artifacts/shop-sales.html
Invoke-Item artifacts/shop-sales.html
```

브라우저에서 쿼리를 직접 붙여 넣는 화면:

```powershell
uv --cache-dir .uv-cache run --no-sync sqlpvi serve
```

주소: `http://127.0.0.1:8765/`. 이 PC에서만 접속 가능. DB 접속과 쿼리 실행 없음. 종료: Ctrl+C.

Codex 사용 시: 대화창에 `$sqlpvi`와 입력·출력 경로 입력. 순서: [사용 방법](docs/usage.md).

## 분석 모드

| 모드 | 추가 옵션 | 동작 | 지원 DB |
| --- | --- | --- | --- |
| 파일 분석 | 없음 | SQL 파일만 읽는 정적 분석 | 접속 없음 |
| 저장 감지 | `--watch` | 저장할 때마다 같은 HTML 갱신 | 접속 없음 |
| 예상 실행 계획 | `--database` | 조회를 실행하지 않고 계획만 수집 | PostgreSQL·MariaDB·SQL Server |
| 실제 측정 | `--database --runtime` | 조회를 실제로 실행하고 시간·행 수 측정 | PostgreSQL |

DB 선택: `--vendor postgres`(기본값)·`mariadb`·`sqlserver`.

## 환경 변수

파일 분석의 환경 변수 불필요. DB 분석 시 선택한 DB의 변수 하나만 설정.

| 변수 | 대상 |
| --- | --- |
| `SQLPVI_POSTGRES_URL` | PostgreSQL |
| `SQLPVI_MARIADB_URL` | MariaDB |
| `SQLPVI_SQLSERVER_URL` | SQL Server. Loopback 주소만 허용 |

`.env` 파일의 자동 로드 없음. URL 형식·설정 방법·시험용 변수: [환경 변수 안내](docs/database.md#환경-변수).

## 구조

[![SQLPVI 구조도. 진입, 정적 분석, DB 수집, 결과 생성 묶음과 연결선](docs/images/architecture.png)](https://seo-gali.github.io/sql-plan-visualizer/architecture.html)

모듈별 연결과 분석 모드별 실행 순서: [구조도 열기](https://seo-gali.github.io/sql-plan-visualizer/architecture.html).

## 사용 전 확인

- 리포트에 SQL 원문과 DB 객체 이름 포함. 공개 전 내용 검토 필요.
- DB 분석에는 조회 전용 계정 사용. 쓰기 권한이 있는 계정은 거부.
- SQL Flow는 SQL의 구조이며 DB의 실제 실행 순서와 구분.
- `PARSED`는 문법 해석 성공. 실제 DB에서의 실행 가능 여부는 별도 확인.

## 문서

| 목적 | 문서 |
| --- | --- |
| 설치와 DB별 Driver | [설치](docs/install.md) |
| 명령·저장 감지·JSON 출력 | [사용 방법](docs/usage.md) |
| 접속·환경 변수·실행 계획·개선 후보 | [DB 실행 계획 분석](docs/database.md) |
| 모듈의 의존 관계와 실행 순서 | [구조도](https://seo-gali.github.io/sql-plan-visualizer/architecture.html) |
| 분석 흐름·판정 기준·다른 도구와의 차이 | [동작 원리와 분석 범위](docs/concepts.md) |
| 테스트·검증 이력·문서 게시 | [개발과 검증](docs/development.md) |
| 보안 경계 | [보안 기준](SECURITY.md) |
| 이어받을 작업과 남은 문제 | [Codex 인수인계](docs/handover-codex-2026-12-23.md) |
| 과거 기록을 포함한 전체 목록 | [문서 맵](docs/README.md) |
