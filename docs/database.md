# DB 실행 계획 분석

[README](../README.md) · [문서 맵](README.md)

DB별 지원 범위, 환경 변수, 시험 DB 준비, 실행 명령, 개선 후보의 기준.

## DB별 지원 범위

| Vendor | 기본 Dialect | 접속 환경 변수 | Estimated | Runtime | Catalog / 참조 보강 | 개선 후보 |
| --- | --- | --- | --- | --- | --- | --- |
| `postgres` | `postgres` | `SQLPVI_POSTGRES_URL` | 지원 | 지원 | 지원 | 실측 디스크 정렬·해시 임시 파일 점검 |
| `mariadb` | `mysql` | `SQLPVI_MARIADB_URL` | 지원 | 미지원 | 미지원 | 미지원 |
| `sqlserver` | `tsql` | `SQLPVI_SQLSERVER_URL` | Loopback에서 지원 | 미지원 | 미지원 | 미지원 |

접속 URL의 형식·설정 방법: [환경 변수](#환경-변수).
MariaDB의 `mysql` 표기: Parser Dialect 이름. 별도 MySQL 서버 검증 완료 의미 제외.

## 보안 경계

- SQL 파일 상한: 1MiB. 일반 분석·Watch의 동일 기준.
- HTML: SQL·Metadata·설명(`--notes`) Escape, 검토된 JS·CSS Hash만 허용하는 CSP, Referrer 미전송.
- DB 모드의 함수: DB별 내장 함수 Allowlist. 거부 시 오류에 함수 이름 표시.
  Schema를 붙인 함수와 `pg_catalog` 밖의 `OPERATOR()` 거부. 목록: [safety.py](../src/sqlpvi/db/safety.py).
- 원격 PostgreSQL: 인증서·호스트 이름 검증, TLS 1.2 이상 요구. Service·간접 대상에도 보수적 TLS 적용.
- 원격 MariaDB: 시스템 신뢰 저장소의 인증서·호스트 검증과 TLS 요구. PyMySQL 최소 1.2.3.
- SQL Server: 인증서 검증을 보장하지 못하는 원격 연결의 현재 차단. Loopback만 지원.
- PostgreSQL 계정: 관리 Role·DB/Schema 생성·테이블/Column 쓰기·Sequence 변경·권한 위임의 추가 검사.

리포트의 포함 정보: SQL 원문·DB 객체·실행 계획·확보된 Metadata.
기본 출력 `*.sqlpvi.html`의 Git 제외. 사용자 지정 HTML·JSON의 공개 전 개별 검토 필요.
Compose의 Trust·무비밀번호·공개 암호는 합성 Fixture 전용. 운영 배포의 사용 금지.

보안 검증의 범위·미확인 항목: [점검 보고서](security.html).

## 환경 변수

정적 분석·입력 화면(`sqlpvi serve`): 환경 변수 불필요. 입력 화면의 DB 종류 선택은 SQL 문법에만 적용, DB 접속 없음.
DB 모드(`--database`): `--vendor`로 선택한 DB의 URL만 사용.

| 변수 | 용도 | URL 형식 |
| --- | --- | --- |
| `SQLPVI_POSTGRES_URL` | PostgreSQL 분석 | `postgresql://사용자:암호@호스트:5432/DB` |
| `SQLPVI_DATABASE_URL` | PostgreSQL의 이전 이름. 위 값이 없거나 빈 경우에만 사용 | 위와 동일 |
| `SQLPVI_MARIADB_URL` | MariaDB 분석 | `mariadb://사용자:암호@호스트:3306/DB` |
| `SQLPVI_SQLSERVER_URL` | SQL Server 분석. Loopback 주소만 허용 | `sqlserver://사용자:암호@127.0.0.1:1433/DB` |
| `SQLPVI_TEST_POSTGRES_URL`<br>`SQLPVI_TEST_MARIADB_URL`<br>`SQLPVI_TEST_SQLSERVER_URL` | 개발용 통합 테스트·`scripts/verify.py Database`. 일반 분석에는 미사용 | [전체 DB 검사](development.md#전체-db-검사)의 시험 DB 값 |

- 필요한 변수의 누락: `DATABASE_CONFIG_ERROR`와 설정할 변수 이름 표시.
- MariaDB·SQL Server 암호의 `@`·`:`·`/` 등 특수문자: URL 인코딩 필요. 예: `@`는 `%40`.
- MariaDB·SQL Server URL의 `?` 뒤 옵션: 거부.
- PostgreSQL URL에 호스트·서비스가 없는 경우: `PGHOST`·`PGHOSTADDR`·`PGSERVICE` 값도 로컬·원격 판정에 반영.

현재 PowerShell 창에만 적용하는 설정과 해제:

```powershell
$env:SQLPVI_POSTGRES_URL = 'postgresql://sqlpvi_reader@127.0.0.1:55432/sqlpvi'
Remove-Item Env:SQLPVI_POSTGRES_URL
```

`.env` 파일의 자동 로드 없음. 파일 사용 시 `.env.example`을 `.env`로 복사해 값을 채우고 `--env-file`로 전달.

```powershell
uv --cache-dir .uv-cache run --no-sync --env-file .env sqlpvi analyze fixtures/sql/join.sql --database
```

`.env`: Git 제외 대상. `.env.example`: 값 없는 이름만 유지. 실제 접속값의 문서·로그·커밋 기록 금지.

## 격리 DB 준비

공개 암호·무비밀번호 계정의 용도: loopback 전용 합성 데이터 Fixture.
운영 DB 및 실제 비밀값의 사용 제외.

```mermaid
flowchart LR
    Images["Compose 서비스 기동"] --> Ready["DB 상태 확인"]
    Ready --> Init["SQL Server 생성·권한 스크립트"]
    Init --> Reader["조회 전용 계정 연결"]
    Reader --> Verify["분석·통합 테스트"]
```

```powershell
docker compose up -d --wait postgres mariadb mssql
docker compose run --rm sqlserver-init
```

| 서비스 | Windows 접속 주소 | 준비 방식 |
| --- | --- | --- |
| PostgreSQL | `127.0.0.1:55432` | 새 인스턴스의 초기 Fixture 실행 |
| MariaDB | `127.0.0.1:53306` | 새 인스턴스의 초기 Fixture 실행 |
| SQL Server | `127.0.0.1:14330` | `sqlserver-init` 실행 |

SQL Server init 동작: 없는 DB·Table·Login·User 생성과 테스트 계정의 `GRANT` 재실행.
기존 데이터 삭제·초기화 미수행. 기존 계정에 대한 권한 부여의 재적용 가능성.

PostgreSQL·MariaDB의 기존 인스턴스: 초기 Fixture 파일 변경의 자동 재적용 없음.
과거 SQL Server 컨테이너 `sqlpvi-test-sqlserver-1`: 삭제 없이 DB 보존. 현재 분석 대상: 14330의 `mssql` 서비스.
보존 대상이 있는 환경의 `--remove-orphans` 사용 금지.
초기 51433 포트의 Windows 예약 구간 충돌 및 14330 전환 이력: [Phase 9 기록](phase9-sqlserver.md#실패와-수정).

## DB 분석 실행

다음 예제의 전제: 필요한 패키지 설치 완료, 위 격리 Fixture 준비 완료.

### PostgreSQL

```powershell
$env:SQLPVI_POSTGRES_URL = 'postgresql://sqlpvi_reader@127.0.0.1:55432/sqlpvi'
uv --cache-dir .uv-cache run --no-sync sqlpvi analyze fixtures/sql/join.sql --database
```

`--database`: Estimated Plan 조회. Catalog의 Schema·Column·Index·통계 근거 표시.
충분한 Catalog 근거가 있는 참조만 `DATABASE` 출처로 보강.
통계가 없는 Table의 행 수: 화면은 "통계 없음", JSON은 `null`.
`--notes`와 함께 사용 가능. `--watch`와의 결합 거부.

권한 검사의 예외: PostgreSQL이 모든 계정에 기본 부여하는 `pg_catalog.pg_settings`의 `UPDATE`.
이 뷰의 다른 쓰기 권한·권한 위임과 일반 Table의 쓰기 권한은 `DATABASE_PERMISSION_ERROR`로 거부.

```powershell
uv --cache-dir .uv-cache run --no-sync sqlpvi analyze fixtures/sql/sort-spill.sql --database --runtime --output artifacts/recommendation.html
```

`--database --runtime`: 조회 Query의 실제 실행과 Actual Rows·Loops·Time·Buffers 수집.
`--runtime` 단독 사용 및 다른 Vendor의 Runtime 요청 거부.

### MariaDB

```powershell
$env:SQLPVI_MARIADB_URL = 'mariadb://sqlpvi_reader@127.0.0.1:53306/sqlpvi'
uv --cache-dir .uv-cache run --no-sync sqlpvi analyze fixtures/sql/join.sql --vendor mariadb --database --output artifacts/mariadb-join.html
```

수집 방식: `EXPLAIN FORMAT=JSON`.
보존 필드: `access_type`, `key`, `rows`, `filtered`, `attached_condition`.
접속 조건: 계정에 직접 부여한 조회 권한. 세션 Role 해제와 쓰기·권한 위임 검사 적용.

### SQL Server

```powershell
$env:SQLPVI_SQLSERVER_URL = 'sqlserver://sqlpvi_reader:Sqlpvi-Fixture-2026!@127.0.0.1:14330/sqlpvi'
uv --cache-dir .uv-cache run --no-sync sqlpvi analyze fixtures/sql/join.sql --vendor sqlserver --database --output artifacts/sqlserver-estimated.html
```

수집 방식: `SET SHOWPLAN_XML ON`. 입력 Query 실행 없이 Estimated Plan 수집.
예외 처리: SHOWPLAN OFF·Rollback 시도와 연결 종료.
XML 안전성: Namespace 확인과 DTD·Entity 거부.
`SELECT 1`: DB의 `SELECT WITHOUT QUERY` 상태와 추정치 없음 상태 보존.

허용 Table Hint: 인자 없는 `NOLOCK`, `READUNCOMMITTED`, `FORCESEEK`, `FORCESCAN`.
잠금 강제·알 수 없는 Hint·인자 있는 Hint의 거부. 입력 Hint의 자동 추가 없음.
`NOLOCK`·`READUNCOMMITTED`의 일관된 결과·무잠금 보장 없음. 계획 수집의 Query 미실행 유지.

## 근거 기반 개선 후보

현재 규칙: PostgreSQL 실측 정렬·해시의 입력량·세션 메모리 점검 2종.
공통 조건: `DATABASE`·`RUNTIME`, 유효한 양수 Actual Rows·Loops, 확정된 Column 참조.

| 후보 | 추가 근거 |
| --- | --- |
| 디스크 정렬 | `Sort Space Type=Disk`, 유효한 양수 `Sort Space Used` |
| 해시 임시 파일 | `Hash` 노드, `Hash Batches>1`, 유효한 양수 `Temp Written Blocks` |

후보 내용: 근거 ID·실행 계획 링크·관측값·이유·조건·한계·검증 SQL.

- 근거 출처: `DATABASE`.
- 후보 출처: `RECOMMENDATION`.
- 근거 부족 시 결과: 빈 후보 목록.
- Seq Scan 또는 높은 Cost·시간만으로 인덱스 권고 금지.
- 검증 SQL의 자동 실행, 입력 수정, Index·Schema 변경 금지.
- 추천 로직의 DB·LLM 접속 및 추천 목적의 Runtime 자동 실행 없음.
