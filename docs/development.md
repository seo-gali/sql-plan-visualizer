# 개발과 검증

[README](../README.md) · [문서 맵](README.md)

개발 검사, DB 통합 검사, 검증 이력, 문서 게시 방법.

## 검증 상태

| 구분 | 확인 결과 |
| --- | --- |
| 기술 Gate 기록 | 2026-11-04 Phase 0~10 당시 검증 통과 |
| 최종 전체 회귀 | 2026-11-05 기준 258 passed, Skip 없음, exit 0 |
| 최근 수정 검증 | 2026-12-23 화면 개편 후 DB 제외 270 passed. [인수인계 기록](handover-codex-2026-12-23.md#6-검증-결과) |
| Watch 재확인 | 2026-11-18 관련 검사 5 passed. 설치된 CLI의 저장 감지·오류 후 복구 확인 |
| 실제 DB 검증 이력 | 2026-12-22 통합 테스트 52 passed, Skip 없음. 2026-12-23 권한 검사 수정 후 기본 설정 DB에서 재실행, 52 passed. 2026-12-24 화면 개편 후 재실행, 52 passed |
| Agent 연동 | Claude Code·Codex용 Skill 제공. 두 파일의 내용 동일 |
| Agent 검증 | 2026-12-23 Claude Code에서 파일 이름 요청으로 리포트와 설명 생성 확인. 바뀐 Skill의 Codex 실행은 미확인 |

검증 수치의 기준: 각 완료 문서의 실제 실행 시점. 문서 수정에 따른 재검증 결과로의 대체 금지.

## DB 없는 개발 검사

`dev` 그룹: pytest·Ruff. 기본 `uv sync`에 포함되는 개발 도구.

```powershell
uv --cache-dir .uv-cache sync --locked
uv --cache-dir .uv-cache run --no-sync python -m pytest tests -m 'not integration' -q --basetemp artifacts/pytest-core -p no:cacheprovider --tb=short
uv --cache-dir .uv-cache run --no-sync ruff check src tests
uv --cache-dir .uv-cache run --no-sync ruff format --check src tests
```

정적 CLI·테스트 수집: 세 DB Driver 없이 사용 가능.
검증 기준: Script 개수·SQL 호출의 고정 위치 대신 원문 보존·안전 경계·연결 동작.

브라우저 계약 검사: [준비 코드](../tests/browser/prepare_report.py)와 [Playwright 검사 함수](../tests/browser/report_contract.js).
합성 Plan을 사용한 별도 검사. pytest의 자동 실행 대상과 실제 DB 검증에서 제외.
실행 절차: [수정 기록의 브라우저 검사](audit-fixes-2026-11-16.md#브라우저-검사).

## 전체 DB 검사

전제: 세 DB 준비 완료, 필요한 패키지 설치 완료.
SQL Server 환경 변수 누락 시 해당 통합 테스트의 Skip 가능성.

```powershell
uv --cache-dir .uv-cache sync --locked --all-extras
$env:SQLPVI_TEST_POSTGRES_URL = 'postgresql://sqlpvi_reader@127.0.0.1:55432/sqlpvi'
$env:SQLPVI_TEST_MARIADB_URL = 'mariadb://sqlpvi_reader@127.0.0.1:53306/sqlpvi'
$env:SQLPVI_TEST_SQLSERVER_URL = 'sqlserver://sqlpvi_reader:Sqlpvi-Fixture-2026!@127.0.0.1:14330/sqlpvi'
uv --cache-dir .uv-cache --offline lock --check
uv --cache-dir .uv-cache run --no-sync python -m pytest tests -q --basetemp artifacts/pytest-current -p no:cacheprovider --tb=short
uv --cache-dir .uv-cache run --no-sync ruff check .
uv --cache-dir .uv-cache run --no-sync ruff format --check .
```

Temp 경로 접근 오류 시 대응: 사용 가능한 새 프로젝트 내부 경로를 `--basetemp`로 지정.

## 과거 실행 기록

| 기록 시점 | 당시 결과 | 근거 |
| --- | --- | --- |
| 2026-11-04, Phase 8 완료 | 127 passed, Skip 없음, exit 0 | [MariaDB 완료 기록](phase8-mariadb.md) |
| 2026-11-04, Phase 9 완료 | 185 passed, Skip 없음, exit 0 | [SQL Server 완료 기록](phase9-sqlserver.md) |
| 2026-11-04, Phase 10 완료 | 211 passed, Skip 없음, exit 0 | [추천 완료 기록](phase10-recommendation.md) |
| 2026-11-05, 코드 개선 | 258 passed, Skip 없음, exit 0 | [출력·힌트·해시 개선 기록](code-improvements-2026-11-05.md) |

## 문서 게시

문서 사이트 진입점: `docs/index.html`. 소개·사용법의 주제별 탭과 이전·다음 이동 지원.
흐름도의 HTML/CSS 직접 표시와 인터넷 없는 열람 지원.
HTML 수정 후 `python tools/update_html_csp.py`로 CSP Hash 갱신. 선택 기록·샘플 보고서의 `docs` 내부 상대 경로 연결. 문서 HTML의 그림은 파일 안에 포함. Mermaid 실행 도구 요구 없음.
첫 화면 사진의 원본: `docs/images/report-map.png`, `docs/images/architecture.png`. 사진 교체 시 `docs/index.html`의 포함 데이터도 함께 갱신.
공개 예시: `docs/examples/delivery-bottleneck.html`. 리포트 화면 변경 시 같은 폴더의 `delivery-bottleneck.notes.json`으로 다시 생성.

```powershell
uv --cache-dir .uv-cache run --no-sync sqlpvi analyze fixtures/sql/delivery-bottleneck.sql --notes docs/examples/delivery-bottleneck.notes.json --output docs/examples/delivery-bottleneck.html
```

구조도 `docs/architecture.html`의 모듈·연결·줄 수: 직접 기록한 값. 모듈 구조 변경 시 함께 갱신.

GitHub 웹 게시 방법: 저장소 업로드 후 Settings → Pages → Deploy from a branch → 게시할 브랜치와 `/docs` 선택.
`docs/.nojekyll`: 별도 Jekyll 변환 없는 정적 파일 제공.
설정 근거: [GitHub Pages 게시 경로 안내](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site).

## 글꼴 파일의 출처와 해시

리포트에 포함하는 Pretendard 1.3.9의 기록: `docs/font-integrity.json`. 라이선스: [라이선스](licenses.md).
2026-12-23 확인: GitHub `v1.3.9` 원본과 npm 배포본의 두 글꼴 파일 일치. npm 배포본의 공식 SHA-512 일치.
저장 형식: 두 글꼴과 라이선스 전문을 담은 `src/sqlpvi/assets/pretendard.css`. 원본 글꼴의 해시도 함께 기록.

```powershell
.\.venv\Scripts\python.exe -I -S -B scripts/verify.py Report --manifest docs/font-integrity.json
```
