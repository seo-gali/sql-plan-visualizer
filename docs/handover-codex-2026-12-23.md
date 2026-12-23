# Codex 인수인계 (2026-12-23)

분석 엔진의 결함 14건을 수정하고, 리포트 화면을 개편하고, 쿼리 입력 화면과 설명 기능을 추가해 `master`에 커밋했다.
이 문서는 이어서 작업할 Codex가 알아야 할 현재 상태, 환경 변수, 검증 결과, 남은 문제를 적는다.
작업 규칙은 [AGENTS.md](../AGENTS.md), 기능 계약은 [작업 계약](../.project/plan.md)을 따른다.

## 1. 먼저 알아야 할 것

1. **변경은 `99fae67` 다음의 커밋에 있다.** 전체 목록은 `git log --oneline 99fae67..`로 확인한다.
   - 검증 절차(`e4dc1a1`): `AGENTS.md`의 6절, `scripts/` 추가, `CLAUDE.md` 삭제. 사용자가 작업하던 변경이다.
   - 결함 수정과 문서(`9dd448b`): `src/sqlpvi/` 아래 9개 파일, `README.md`, `SECURITY.md`, `.project/plan.md`, `docs/README.md`, 이 문서
   - PostgreSQL 권한 검사와 통계 표시(`27386ba`, `cc790fa`): 5절
   - 테이블 관계도, 입력 화면, 화면 개편, 설명 기능(`6476048`, `503d0ab`, `d78655c`, `13a1649`, `878366b`): 4절
   - 커밋하지 않은 파일: `sqlpvi-with-comparison/`. 사용자가 넣어 둔 예제 SQL이다. 삭제하거나 커밋하지 않는다.
     이 중 물류 쿼리 하나만 사용자 확인을 받아 `fixtures/sql/delivery-bottleneck.sql`로 공개했다.
2. **`.venv`는 현재 저장소 경로로 재설치했다.** `uv run --no-sync sqlpvi`가 바로 동작한다. 절차는 2절에 있다.
3. **PostgreSQL 기본 서버 거부와 `verify.py Database` 실패는 해결했다.** 내용은 5절의 1번과 2번에 있다.
4. **문서를 주제별로 나눴다.** README는 소개와 빠른 시작만 담고, 상세 내용은 [문서 맵](README.md)의 각 문서에 있다.
   이전 `docs/index.html`의 작업 기록은 `docs/work-history-2026-11.html`로 옮겼다.
5. 이후의 커밋, 푸시, PR은 AGENTS.md의 승인 규칙을 따른다.

## 2. 실행 방법

저장소 루트의 PowerShell에서 실행한다.

```powershell
uv --cache-dir .uv-cache run --no-sync sqlpvi analyze fixtures/sql/join.sql --output artifacts/join.html
uv --cache-dir .uv-cache run --no-sync sqlpvi serve
uv --cache-dir .uv-cache run --no-sync python -m pytest tests -m 'not integration' -q --basetemp artifacts/pytest-core -p no:cacheprovider --tb=short
```

에이전트에서는 `$sqlpvi delivery-bottleneck`(Codex) 또는 `/sqlpvi delivery-bottleneck`(Claude Code)처럼 요청한다.

테스트는 `python -m pytest`로 실행한다. `pytest` 실행 파일은 저장소 루트를 불러올 경로에 넣지 않아 `tests/test_security.py`가 `tools`를 찾지 못한다.

저장소를 다시 옮기면 `.venv`도 재설치한다. 2026-12-23에 실행한 순서는 다음과 같다.

```powershell
uv --cache-dir .uv-cache venv --allow-existing --python 3.13.15
uv --cache-dir .uv-cache sync --locked --all-extras --reinstall --inexact --no-install-project
uv --cache-dir .uv-cache pip install --python .venv --no-deps --no-index --find-links <setuptools Wheel 폴더> --reinstall -e .
```

- `--inexact`는 잠금 파일에 없는 `pip`를 남긴다. `verify.py Integrity`가 `pip` 파일도 대조하므로 필요하다.
  `pip` 자체는 무결성 기록의 해시로 `--require-hashes`를 걸어 따로 재설치했다.
- 빌드에 쓰는 setuptools는 잠금 파일에 없어서 PyPI가 공개한 해시와 대조한 Wheel만 사용했다.

| 외부 리소스 | 출처 | SHA-256 |
| --- | --- | --- |
| `setuptools-84.2.1-py3-none-any.whl` | [PyPI](https://files.pythonhosted.org/packages/ef/55/6dc6d6bb953bdfc52519a0059592c52b6e3b8ad51cf8256dffceb55b0610/setuptools-84.2.1-py3-none-any.whl), 2026-12-23 | `ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2` |
| `postgres:16-alpine` (16.16, 검사 전용) | Docker Hub 공식 이미지, 2026-12-23 | `e7642ac3e515e24afb33f63eb6a21f3326e4c0ae6110129f5ef206ee48502c93` (이미지 digest) |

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

- CLI는 `.env`를 자동으로 읽지 않는다. 파일을 쓰려면 `uv run --env-file .env ...`로 넘긴다.
- `.env`는 Git에서 제외된다. `.env.example`에는 값 없는 이름만 둔다. 현재 CLI용 4개만 있고 `SQLPVI_TEST_*`는 없다.
- URL 형식과 시험 DB의 값은 [DB 분석의 환경 변수](database.md#환경-변수)에 있다.
- 접속값을 로그, 리포트, 문서, 커밋에 남기지 않는다.

## 4. 이번에 바꾼 것

### 분석 엔진의 결함 14건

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

### 화면과 기능

| 추가하거나 바꾼 것 | 주요 위치 |
| --- | --- |
| 쿼리 전체를 그림 하나로 보여 주는 테이블 관계도와 연결 조건 패널 | `table_map.py`, `diagram.py` |
| 결과가 만들어지는 단계를 문장으로 설명하는 SQL Flow | `flow_steps.py` |
| 쿼리를 붙여 넣는 입력 화면 `sqlpvi serve` | `server.py`, `cli.py` |
| 개요에 계산 순서와 확인할 점을 넣는 `analyze --notes` | `render.py`, `cli.py` |
| 개요를 맨 위에 두고 원문·참조·AST를 접는 구성, Pretendard 글꼴 | `templates/report.html`, `assets/` |
| 파일 이름 일부나 붙여 넣은 쿼리로 요청하는 Skill | `.claude/skills/sqlpvi`, `.agents/skills/sqlpvi` |

- **두 Skill 파일의 내용은 같아야 한다.** 하나를 고치면 다른 하나도 고친다.
- **`--notes`는 HTML 전용이다.** `--watch`와 `--format json`에는 쓸 수 없다. 형식 예는 `docs/examples/delivery-bottleneck.notes.json`에 있다.
- **리포트의 CSP는 인라인 `style` 속성을 막는다.** 그림의 크기는 `report.js`에서 지정한다.
- **화면을 바꾸면 공개 예시도 다시 만든다.** 명령은 [문서 게시](development.md#문서-게시)에 있다.

## 5. 해결한 문제와 남은 문제

1. **해결: PostgreSQL 권한 검사가 기본 서버의 모든 계정을 거부하던 문제.**
   PostgreSQL은 기본으로 `PUBLIC`에 `pg_catalog.pg_settings`의 `UPDATE` 권한을 준다. 이 권한은 `SET`과 같은 세션 설정 변경이다.
   `db/postgres.py`의 검사에서 이 뷰의 `UPDATE`만 예외로 뒀다. 같은 뷰의 `INSERT`·`DELETE`·권한 위임은 계속 거부한다.
2. **해결: `verify.py Database` 실패.** `scripts/verify.py`가 CLI에 `--dbms` 대신 `--vendor`를 넘기도록 고쳤다.
   `verify.py` 자체의 옵션 이름은 `--dbms` 그대로다.
3. **해결: 기존 시험 컨테이너가 시작되지 않던 문제.** 옛 저장소 경로를 마운트하던 `sqlpvi-test-postgres-1`과 `sqlpvi-test-mariadb-1`을
   `docker compose up -d --no-deps postgres mariadb`로 다시 만들었다. 기존 볼륨과 데이터는 그대로 이어받았다. `--remove-orphans`는 쓰지 않는다.
4. **해결: PostgreSQL 16 이하 호환성.** `MAINTAIN` 권한은 17 이상에서만 검사한다. 16.16에서 확인했고 15 이하는 실행하지 않았다.
5. **해결: 통계가 없는 Table의 행 수.** `-1` 대신 JSON은 `null`, 화면은 "통계 없음"으로 표시한다.
6. **해결: `scripts/verify.py`의 Ruff 지적 3건.** 동작은 바뀌지 않는다.
7. **남음(현재 동작 유지):** 파생 테이블·CTE·집합 연산의 `ORDER BY`에서 온 일부 이름은 `DATABASE`로 확정되지 않고 `STATIC`으로 남는다. 확인하지 못한 것을 확정하지 않는 동작이며 틀린 판정은 아니다.
8. **남음:** `LATERAL` 서브쿼리에서 온 일부 Column이 `UNRESOLVED`로 표시된다.
9. **해결: 저장소의 라이선스.** 사용자가 MIT로 정해 `LICENSE`를 추가했다. 외부 구성 요소는 [라이선스](licenses.md)에 정리했다.
   `pyproject.toml`은 해시 기준값이 기록된 파일이라 라이선스 항목을 넣지 않았다.
10. **남음:** Skill이 리포트를 브라우저로 열 때 실행 허락이 필요할 수 있다. 허락을 받을 수 없는 비대화형 실행에서는 열리지 않았다.

## 6. 검증 결과

### 화면 개편 이후

| 검사 | 시점 | 결과 |
| --- | --- | --- |
| 회귀 테스트(DB 제외) | 2026-12-23, `878366b`의 코드 | 270 passed |
| `ruff check src` | 2026-12-23, `878366b`의 코드 | 통과 |
| `verify.py Report --manifest docs/font-integrity.json` | 2026-12-23, `878366b`의 코드 | 통과 |
| `verify.py Docs`, `verify.py Published` | 2026-12-23, 커밋 `029759a` | 통과 |
| `verify.py Database` (`postgres`, `mariadb`, `sqlserver`) | 2026-12-24, 커밋 `2bdfaa0` | 세 DB 모두 통과. 실행 계획이 있는 새 화면의 브라우저 검사 포함 |
| 통합 테스트(세 DB) | 2026-12-24, 커밋 `2bdfaa0` | 52 passed. Skip 없음 |
| 회귀 테스트(DB 제외), `verify.py Integrity` | 2026-12-24, 커밋 `2bdfaa0` | 270 passed, 통과 |
| Claude Code의 `/sqlpvi` 요청 | 2026-12-23 | 파일 이름 요청 2건에서 리포트와 설명 생성. 브라우저 열기는 5절 10번 |

실행하지 않은 검사: 새 PC에서의 전체 설치, 바뀐 Skill의 Codex 실행, 쿼리를 붙여 넣는 에이전트 요청.

### 화면 개편 이전

이 표의 "최종 코드"는 결함 14건과 5절 1~6번을 고친 시점의 코드다.

| 검사 | 시점 | 결과 |
| --- | --- | --- |
| 회귀 테스트(DB 제외) | 2026-12-23, 최종 코드 | 267 passed, 52 deselected |
| `ruff check .`, `ruff format --check src tests` | 2026-12-23, 최종 코드 | 통과 |
| `verify.py Integrity` | 2026-12-23, `.venv` 재설치 후 | 통과 |
| PostgreSQL 16.16 통합 테스트 | 2026-12-23, 최종 코드 | 17 passed, 1 failed. 실패한 잠금 테스트는 포트 55432를 고정해 다른 DB를 잠근 것이며, 16에서 직접 잠가 `LockNotAvailable`을 확인 |
| 통합 테스트(세 DB) | 2026-12-23, 최종 코드 | 52 passed. Skip 없음 |
| 실제 CLI로 14건 확인(세 DB 포함) | 2026-12-22 | 1차 35/50, 2차 49/50, 3차 50/50 |
| `verify.py Report` | 2026-12-23, 최종 코드 | 통과 |
| `verify.py Docs` | 2026-12-23, 이 문서와 README 수정 후 | 통과. HTML 문서 대상이라 Markdown은 포함하지 않음 |
| `verify.py Database` (`postgres`, `mariadb`, `sqlserver`) | 2026-12-23, 최종 코드 | 세 DB 모두 통과 |
| PostgreSQL 권한 거부 확인 | 2026-12-23, 최종 코드 | `pg_settings` 4가지, 일반 Table 2가지 쓰기 권한과 두 대상의 `MAINTAIN` 모두 거부. 기본 계정은 허용 |
| `verify.py Published` | 2026-12-23, 커밋 `9dd448b` | 통과 |
| 세 DB 리포트의 브라우저 검사(`verify-browser.mjs` 직접 실행) | 2026-12-22 | 1366px·390px 통과, 페이지 오류 0건 |
| MariaDB 허용 함수 확인 | 2026-12-22 | 허용된 호출 859개 중 사용자 정의 함수로 해석된 것 0개 |

- 2026-12-23의 PostgreSQL 결과는 권한을 회수하지 않은 기본 설정 컨테이너에서 얻었다. 12-22의 E2E는 `pg_settings` 권한을 회수한 뒤 실행했다.
- 1차 E2E의 실패 15건은 `pg_settings` 권한 거부 13건, 검사 스크립트 오류 1건, `é`가 들어간 파일 이름 1건이다.
  2차의 실패 1건은 검사용 SQL이 잘못된 경우였다.
- `verify.py`의 증거는 Git에서 제외된 `artifacts/verification/` 아래 `20261222T*`, `20261223T*` 폴더(UTC 시각)에 있다.
  E2E 스크립트는 임시 폴더에 있었고 재부팅 뒤 사라졌다.
- 임시 DB 컨테이너는 볼륨까지 삭제했다. 기존 시험 DB는 멈춰 두었으며 `docker compose up -d --wait postgres mariadb mssql`로 시작한다.
- 실행하지 않은 검사: 대소문자를 구분하는 SQL Server DB, 빈 폴더에서의 새 환경 설치.

## 7. 권장 순서

1. 새 작업 전에 2절의 회귀 테스트로 환경을 확인한다.
2. 5절의 7번과 8번을 개선할지는 사용자에게 확인한다.
