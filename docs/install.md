# 설치

[README](../README.md) · [문서 맵](README.md)

실행 환경 준비, DB별 Driver 선택, 저장소를 옮긴 뒤의 재설치.

## 기본 설치

실행 환경: Git, Python 3.13.15, uv. 의존성 버전: `uv.lock` 기준.

```powershell
git clone https://github.com/seo-gali/sql-plan-visualizer.git
cd sql-plan-visualizer
uv --cache-dir .uv-cache sync --locked --no-dev
```

설치 확인: 예제 분석과 입력 화면 실행.

```powershell
uv --cache-dir .uv-cache run --no-sync sqlpvi analyze fixtures/sql/join.sql --output artifacts/join.html
uv --cache-dir .uv-cache run --no-sync sqlpvi serve
```

에이전트 사용: 추가 설치 없음. 받은 폴더에서 Claude Code나 Codex를 열면 저장소의 `sqlpvi` Skill 사용 가능.
Skill 위치: `.claude/skills/sqlpvi`, `.agents/skills/sqlpvi`. 요청 방법: [README](../README.md#ai-에이전트로-사용).

글꼴: 저장소에 포함. 별도 설치와 인터넷 연결 불필요.
기본 실행 의존성: SQLGlot·Jinja2. DB Driver·pytest·Ruff의 필수 설치 제외.

기본 HTML 경로: 입력 파일 옆의 `.sqlpvi.html`. 출력 경로 지정: `--output`.
별도 출력 경로의 부모 폴더: 분석 성공 후 자동 생성. 입력 SQL 덮어쓰기 거부.

신규 설치 검증의 남은 제약: 기존 setuptools 캐시 접근 오류 이력과 새 캐시의 다운로드 차단.
2026-12-23 현재, 새 PC에서의 전체 설치 성공은 미확인. 기존 환경의 실행 성공과 별도 항목.
기존 editable 설치 환경의 실제 검증 방식: `uv run --no-sync`. 필요한 패키지·버전 확인 후 사용.

- PyMySQL 캐시 복구 이력: [Phase 8 기록](phase8-mariadb.md#환경-제약과-한계).
- pymssql 설치·Lock 갱신 이력: [Phase 9 기록](phase9-sqlserver.md#실패와-수정).
- `--no-sync` 적용 조건: 필요한 패키지와 버전이 확인된 기존 환경.

저장소 폴더를 옮긴 환경: `.venv`의 옛 경로 참조로 `sqlpvi`·`pytest` 명령이 메시지 없이 종료 코드 1로 끝나는 문제.
해결: `.venv` 재설치. 실행한 명령과 해시 대조 절차: [인수인계 기록](handover-codex-2026-12-23.md#2-실행-방법).

## DB별 선택 설치

사용할 DB 하나에 맞는 Extra 선택. 다음 명령의 예: PostgreSQL.

```powershell
uv --cache-dir .uv-cache sync --locked --no-dev --extra postgres
```

| 목적 | 선택 값 |
| --- | --- |
| PostgreSQL | `--extra postgres` |
| MariaDB | `--extra mariadb` |
| SQL Server | `--extra sqlserver` |
| 세 DB 모두 | `--all-extras` |

선택한 Extra 유지: [DB 분석 실행](database.md#db-분석-실행) 예제의 `uv run --no-sync` 사용.
Extra 없는 동기화의 영향: 기존 환경에서 불필요한 DB Driver 제거 가능.
패키지별 라이선스: [라이선스](licenses.md). PostgreSQL·SQL Server Driver는 LGPL.
