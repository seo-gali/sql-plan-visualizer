# SQL Plan Visualizer (SQLPVI)

SQL 파일의 JOIN 관계와 DB 실행 계획을 HTML 한 장으로 보여 주는 분석 도구.

[프로젝트 소개](https://seo-gali.github.io/sql-plan-visualizer/) · [그림 사용 안내](https://seo-gali.github.io/sql-plan-visualizer/usage.html) · [문서 맵](docs/README.md)

![SQLPVI 리포트 화면. 예제 JOIN의 SQL 원문, 연결 상태가 표시된 참조 8건, AST, Scan 2개와 Join·Filter·Project로 이어지는 SQL Flow](docs/images/report-join.png)

예제 `fixtures/sql/join.sql`의 실제 분석 화면.

## 확인할 수 있는 내용

- **SQL 구조:** Table·Alias·JOIN 조건의 연결과 처리 흐름.
- **참조:** Column이 가리키는 Table. 근거가 부족한 참조는 `AMBIGUOUS`·`UNRESOLVED`로 표시.
- **실행 계획:** DB가 선택한 JOIN 연산·접근 방식·인덱스. `--database` 지정 시에만 조회.
- **개선 후보:** PostgreSQL 실측에서 근거가 확인된 디스크 정렬·해시 임시 파일.

기본 분석의 DB 접속 없음. 입력 SQL·인덱스·스키마의 자동 변경 없음.

## 빠른 시작

준비: Python 3.13.15, [uv](https://docs.astral.sh/uv/). 실행 위치: 저장소 루트의 PowerShell.

```powershell
uv --cache-dir .uv-cache sync --locked --no-dev
uv --cache-dir .uv-cache run --no-sync sqlpvi analyze fixtures/sql/join.sql --output artifacts/join.html
Invoke-Item artifacts/join.html
```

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
| 분석 흐름·판정 기준·다른 도구와의 차이 | [동작 원리와 분석 범위](docs/concepts.md) |
| 테스트·검증 이력·문서 게시 | [개발과 검증](docs/development.md) |
| 보안 경계 | [보안 기준](SECURITY.md) |
| 이어받을 작업과 남은 문제 | [Codex 인수인계](docs/handover-codex-2026-12-23.md) |
| 과거 기록을 포함한 전체 목록 | [문서 맵](docs/README.md) |
