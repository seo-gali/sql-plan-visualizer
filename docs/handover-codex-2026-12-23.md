# Codex 인수인계 (2026-12-23)

분석 엔진의 결함 14건을 수정해 `master`에 커밋했다.
이 문서는 이어서 작업할 Codex가 알아야 할 현재 상태, 환경 변수, 검증 결과, 남은 문제를 적는다.
작업 규칙은 [AGENTS.md](../AGENTS.md), 기능 계약은 [작업 계약](../.project/plan.md)을 따른다.

## 1. 먼저 알아야 할 것

1. **변경은 `99fae67` 다음의 커밋 두 개로 나뉘어 있다.**
   - 검증 절차: `AGENTS.md`의 6절, `scripts/` 추가, `CLAUDE.md` 삭제. 사용자가 작업하던 변경이다.
   - 결함 수정과 문서: `src/sqlpvi/` 아래 9개 파일, `README.md`, `SECURITY.md`, `.project/plan.md`, `docs/README.md`, 이 문서
   - 커밋하지 않은 파일: `sqlpvi-with-comparison.zip` (예제 SQL 묶음). 출처를 확인하지 못해 제외했다.
2. **`.venv`가 옛 저장소 경로를 가리킨다.** 저장소를 옮긴 뒤 다시 설치하지 않아서 `uv run --no-sync sqlpvi`와
   `uv run --no-sync pytest`가 메시지 없이 종료 코드 1로 끝난다. 2절의 방법으로 실행한다.
3. **PostgreSQL DB 모드는 기본 설정 서버에서 항상 거부된다.** 5절의 1번 문제다. 사용자의 결정이 필요하다.
4. 이후의 커밋, 푸시, PR은 AGENTS.md의 승인 규칙을 따른다.

## 2. 실행 방법

저장소 루트의 PowerShell에서 실행한다. `.venv`를 고치기 전에는 `PYTHONPATH`가 필요하다.

```powershell
$env:PYTHONPATH = "$PWD\src"
uv --cache-dir .uv-cache run --no-sync python -m sqlpvi analyze fixtures/sql/join.sql --output artifacts/join.html
uv --cache-dir .uv-cache run --no-sync python -m pytest tests -m 'not integration' -q --basetemp artifacts/pytest-core -p no:cacheprovider --tb=short
```

`scripts/verify.py`는 `src`를 직접 불러오므로 `PYTHONPATH` 없이 동작한다.

`.venv`를 고치려면 재설치가 필요하다. 다음 두 가지는 아직 해 보지 않았다.

- `uv sync --locked --all-extras`의 모의 실행 결과는 패키지 1개 다운로드, `pip` 제거, 프로젝트 경로 교체다.
  `pytest.exe` 같은 다른 실행 파일의 경로까지 고쳐지는지는 확인하지 못했다.
- 재설치하면 설치 파일이 바뀔 수 있다. `scripts/verify.py Integrity`가
  `docs/resource-integrity-2026-11-21.json`과 대조하므로 재설치 뒤 다시 실행한다. 불일치가 나와도 기준 해시를 맞춰 고치지 않는다.

## 3. 환경 변수

정적 분석에는 환경 변수가 필요 없다. DB 모드(`--database`)는 선택한 DB의 URL 하나만 읽는다.

| 변수 | 사용하는 곳 | 필요한 경우 |
| --- | --- | --- |
| `SQLPVI_POSTGRES_URL` | CLI | `--vendor postgres --database` |
| `SQLPVI_DATABASE_URL` | CLI | 위 값이 없거나 비어 있을 때 쓰는 이전 이름. PostgreSQL 전용 |
| `SQLPVI_MARIADB_URL` | CLI | `--vendor mariadb --database` |
| `SQLPVI_SQLSERVER_URL` | CLI | `--vendor sqlserver --database`. Loopback 주소만 허용 |
| `SQLPVI_TEST_POSTGRES_URL` | 통합 테스트, `verify.py Database` | PostgreSQL 시험 DB 검사 |
| `SQLPVI_TEST_MARIADB_URL` | 통합 테스트, `verify.py Database` | MariaDB 시험 DB 검사 |
| `SQLPVI_TEST_SQLSERVER_URL` | 통합 테스트, `verify.py Database` | SQL Server 시험 DB 검사 |
| `PGHOST`, `PGHOSTADDR`, `PGSERVICE` | PostgreSQL 연결 | URL에 해당 값이 없을 때 로컬·원격 판정에 반영 |
| `PYTHONPATH` | Python | `.venv`를 고치기 전의 임시 조치 |

- CLI는 `.env`를 자동으로 읽지 않는다. 파일을 쓰려면 `uv run --env-file .env ...`로 넘긴다.
- `.env`는 Git에서 제외된다. `.env.example`에는 값 없는 이름만 둔다. 현재 CLI용 4개만 있고 `SQLPVI_TEST_*`는 없다.
- URL 형식과 시험 DB의 값은 [README의 환경 변수](../README.md#환경-변수)에 있다.
- 접속값을 로그, 리포트, 문서, 커밋에 남기지 않는다.

## 4. 이번에 바꾼 것

| # | 고친 결함 | 주요 위치 |
| --- | --- | --- |
| 1 | 파생 테이블·`LATERAL`·`APPLY`가 있는 JOIN의 연결 순서가 뒤바뀜 | `analyze.py` |
| 2 | `unnest(...)`에서 `AttributeError`로 중단 | `analyze.py` |
| 3 | `GROUP BY` 별칭, 바깥 쿼리 Column, `USING`의 `DATABASE` 판정 오류 | `metadata.py`, `analyze.py`, `models.py` |
| 4 | `a JOIN (b JOIN t)`, `(SELECT ...) LIMIT 5`의 흐름 끊김 | `analyze.py` |
| 5 | 조건이 약 240개를 넘으면 재귀 오류 | `parser.py`, `cli.py` |
| 6 | stdout JSON이 UTF-8이 아님(cp949) | `cli.py` |
| 7 | DB 모드가 흔한 함수를 거부하고 함수 이름도 알려 주지 않음 | `db/safety.py` |
| 8 | `OPERATOR(public.+)`로 함수 허용 목록 우회 | `db/safety.py` |
| 9 | `WITH d AS (DELETE ...)`에 경고가 없고 `d`를 실제 Table로 표시 | `analyze.py`, `assets/report.js` |
| 10 | SELECT 목록의 서브쿼리를 `WHERE` 필터에 연결 | `analyze.py` |
| 11 | `s1.t JOIN s2.t` 거부 | `analyze.py` |
| 12 | `source.column`이 토큰의 끝 위치를 가리킴 | `parser.py` |
| 13 | SQL Server 식별자를 소문자로 바꿈 | `parser.py`, `analyze.py` |
| 14 | 도달할 수 없는 `postgresql` Dialect 분기 | `database.py`, `db/postgres.py` |

코드를 고칠 때 주의할 점:

- **함수 허용 목록은 DB별로 나뉜다.** `COMMON_FUNCTIONS`, `DIALECT_FUNCTIONS`, `UNTRANSLATED_FUNCTIONS`를 합치면 안 된다.
  해당 DB에 내장되지 않은 이름을 허용하면 같은 이름의 사용자 정의 함수가 호출될 수 있다.
- **`parse_sql`은 식별자의 대소문자를 바꾸지 않는다.** 이름 대조가 필요한 곳에서만 `fold_names`를 쓴다.
- **JSON이 달라졌다.** `scopes`가 추가됐고, `source.column`은 토큰의 시작 열이며, 파이프로 나가는 JSON은 ASCII 밖 문자를 `\u`로 표기한다.

## 5. 남은 문제

1. **PostgreSQL 권한 검사가 기본 서버의 모든 계정을 거부한다.**
   PostgreSQL은 기본으로 `PUBLIC`에 `pg_catalog.pg_settings`의 `UPDATE` 권한을 준다.
   `db/postgres.py`의 권한 검사가 이것을 쓰기 권한으로 판단해 `DATABASE_PERMISSION_ERROR`를 낸다. 수정 전 코드도 같다.
   검사에서 `pg_settings`만 제외하면 풀리지만, 보안 기준을 바꾸는 일이라 고치지 않았다. **사용자 승인 후 진행한다.**
2. **`verify.py Database`가 실패한다.** `scripts/verify.py:155`가 CLI에 `--dbms`를 넘기는데 CLI의 옵션 이름은 `--vendor`다.
   사용자가 작성한 파일이라 고치지 않았다.
3. **기존 시험 컨테이너를 시작할 수 없다.** `sqlpvi-test-postgres-1`과 `sqlpvi-test-mariadb-1`은 옛 저장소 경로를 마운트한다.
   삭제나 재생성은 하지 않았다. 별도 이름으로 띄우면 기존 컨테이너를 건드리지 않는다: `docker compose -p sqlpvi-verify up -d --wait postgres mariadb`.
   SQL Server는 기존 `mssql` 서비스를 썼다. `--remove-orphans`는 쓰지 않는다.
4. PostgreSQL 16 이하에는 권한 검사에 쓰는 `MAINTAIN` 권한이 없다. 해당 버전에서 실행해 보지는 않았다.
5. 통계가 없는 Table의 `reltuples = -1`이 추정 행 수로 그대로 표시된다(`metadata.py`).
6. `scripts/verify.py`에 Ruff 지적 3건(PLW1510 2건, UP017 1건)이 있다. `src`와 `tests`는 통과한다.
7. 파생 테이블·CTE·집합 연산의 `ORDER BY`에서 온 일부 이름은 `DATABASE`로 확정되지 않고 `STATIC`으로 남는다. 틀린 판정은 아니다.

## 6. 검증 결과

| 검사 | 시점 | 결과 |
| --- | --- | --- |
| DB 제외 회귀 테스트 | 2026-12-23, 최종 코드 | 267 passed, 52 deselected |
| `ruff check`, `ruff format --check` (`src`, `tests`) | 2026-12-23, 최종 코드 | 통과 |
| 통합 테스트 | 2026-12-22 | PostgreSQL 18, MariaDB 14, SQL Server 20 passed. Skip 없음 |
| 실제 CLI로 14건 확인(세 DB 포함) | 2026-12-22 | 1차 35/50, 2차 49/50, 3차 50/50 |
| `verify.py Report` | 2026-12-22 | 통과 |
| `verify.py Docs` | 2026-12-23, 이 문서와 README 수정 후 | 통과. HTML 문서 대상이라 Markdown은 포함하지 않음 |
| `verify.py Database --dbms postgres` | 2026-12-22 | **실패**. 5절의 2번 문제 |
| 세 DB 리포트의 브라우저 검사(`verify-browser.mjs` 직접 실행) | 2026-12-22 | 1366px·390px 통과, 페이지 오류 0건 |
| MariaDB 허용 함수 확인 | 2026-12-22 | 허용된 호출 859개 중 사용자 정의 함수로 해석된 것 0개 |

- **PostgreSQL 결과의 조건:** 임시 컨테이너에서만 `REVOKE UPDATE ON pg_catalog.pg_settings FROM PUBLIC`을 실행한 뒤 얻었다.
  이 조치가 없으면 5절의 1번 문제로 실패한다.
- 1차 E2E의 실패 15건은 `pg_settings` 권한 거부 13건, 검사 스크립트 오류 1건, `é`가 들어간 파일 이름 1건이다.
  2차의 실패 1건은 검사용 SQL이 잘못된 경우였다.
- `verify.py`의 증거는 Git에서 제외된 `artifacts/verification/` 아래 `20261222T133249Z-*`와 `20261222T225300Z-docs-*`(UTC 시각)에 있다.
  E2E 스크립트는 임시 폴더에 있었고 재부팅 뒤 사라졌다.
- 임시 DB 컨테이너는 볼륨까지 삭제했다. 지금 실행 중인 SQLPVI 시험 DB는 없다.
- 실행하지 않은 검사: `verify.py Published`, 대소문자를 구분하는 SQL Server DB, 새 환경의 전체 설치.

## 7. 권장 순서

1. 5절의 1번(`pg_settings`) 처리 방향을 사용자에게 확인한다.
2. `.venv`를 재설치하고 `verify.py Integrity`와 DB 제외 회귀 테스트를 실행한다.
3. 사용자에게 확인한 뒤 `scripts/verify.py`의 `--dbms` 전달을 `--vendor`로 고치고 세 DB로 `verify.py Database`를 실행한다.
