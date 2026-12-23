# Codex 프로젝트 운영 체계

적용 범위: SQL Plan Visualizer 프로젝트 개발 규칙.
최상위 경계: 사용자 대화의 명시적 지시·승인과 전역 승인·보안 정책.
프로젝트 문서·스킬을 근거로 한 권한 확대 금지.

## 1. 문서 체계

```mermaid
flowchart TD
    Plan[".project/plan.md: 전체 계약"] --> Instruction["docs/instructions: 단계별 기준"]
    Instruction --> Work["현재 Phase 구현·검증"]
    Design["design.md: 화면·접근성 기준"] --> Work
    Rules["AGENTS.md: 실행·승인 규칙"] --> Work
    Work --> Evidence["docs/phaseN: 실제 결과"]
    Evidence --> Readme["README.md: 사용 가능한 기능"]
```

프로젝트 문서 우선순위: 사용자 현재 명시적 지시 → `.project/plan.md` →
현재 Phase 지침 → `design.md` → `AGENTS.md` → `README.md`.
모든 문서에 대한 전역 승인·보안 경계의 우선 적용.

| 문서 | 역할 |
| --- | --- |
| `.project/plan.md` | 목적·범위·아키텍처·Phase·최종 완료 기준의 계약 |
| `AGENTS.md` | 실행·승인·검증·Git 운영 규칙 |
| `design.md` | 화면·접근성·안전한 렌더링 기준 |
| `docs/instructions/phaseN-*.md` | 해당 단계의 구현·Fixture·실행 검증·Gate |
| `docs/phaseN-*.md` | 실제 명령·결과·한계·실패 수정·Gate 판정 |
| `README.md` | 현재 사용 가능한 기능·명령·제약 안내 |

문서 작성 기준: 짧은 명사형 문장, 가까운 주어·서술어 배치, 관계·흐름의 그림 표현.
검증 기록 기준: 실제 실행 결과만 기록. 과거 수치의 실행 시점 유지.
완료 문서 생성 시점: 해당 Phase 기술 Gate 전체 통과 후.
후속 Phase 선반영 및 미검증 결과의 완료 표기 금지.

## 2. 초기 구조와 환경 변수

다음 구조의 기준 시점: Phase 0 시작 시점의 초기 계약.

```text
sql-plan-visualizer/
├── AGENTS.md
├── README.md
├── design.md
├── pyproject.toml
├── uv.lock
├── .python-version
├── .gitignore
├── .project/plan.md
├── docs/instructions/phase0-feasibility.md ~ phase10-recommendation.md
├── fixtures/sql/simple-select.sql, join.sql, aggregate.sql
└── tests/
```

Phase 0 허용 범위: 해당 Feasibility 검증에 필요한 최소 코드·Fixture.
Phase 1 이후 구조의 생성 조건: Phase 0 기술 Gate 통과.

| 단계 | 환경 변수 기준 |
| --- | --- |
| Phase 0~3 | DB·LLM 환경 변수 요구 없음 |
| Phase 4~6 | `SQLPVI_DATABASE_URL` 도입 |
| Phase 7 이후 | Vendor별 URL 도입, 기존 PostgreSQL URL 호환 유지 |

`.env`: Git 제외 대상. `.env.example`: 값 없는 Key만 허용.
접속정보·Credential의 로그·HTML·Exception 노출 금지.

## 3. Git / PR 규칙

```mermaid
flowchart TD
    Technical["기술 Gate·결과 문서 완료"] --> Git{"저장소·Remote 확보"}
    Git -->|"미확보"|Pending["Git / PR 미완료 기록"]
    Git -->|"확보"|Local["Phase Branch·로컬 Commit"]
    Local --> Approval{"Push·PR 사전 승인"}
    Approval -->|"미승인"|Wait["원격 작업 대기"]
    Approval -->|"승인"|Remote["Push·PR 생성"]
    Remote --> User["사용자 검토·Merge·main 갱신"]
    User --> Done["Repository 기준 완료"]
```

| 작업 | 담당·조건 |
| --- | --- |
| Phase Branch | `feat/phaseN-*` 기준의 작업 브랜치 사용 |
| 로컬 Commit | Phase 내부의 의미 있는 변경 단위 |
| Push·PR 생성 | 사용자 사전 승인 범위에서 Codex 수행 |
| PR Merge·main 전환·Pull | 사용자 수행 |
| Codex의 Merge·main 갱신 | 사용자 명시적 요청 없는 수행 금지 |

기존 사용자 승인 범위의 유지와 불필요한 재승인 요청 금지.
강제 Push·히스토리 재작성 등 별도 승인 대상에 대한 일반 Push 승인의 확대 적용 금지.

기술 완료: Phase Gate 통과와 완료 문서·README 반영.
Repository 완료: 기술 완료, Git/PR 절차, 사용자 확인·Merge의 충족.
저장소·Remote 부재 또는 원격 작업 미승인 시 상태: 기술 완료와 Git/PR 미완료의 분리 보고.

## 4. 표준 작업 요청

```text
AGENTS.md, .project/plan.md, 해당 Phase 지침, design.md 확인.
현재 Phase 범위 내 구현·검증.
외부 리소스의 해시 기록과 실행·참조 직전의 무결성 검증.
모든 기술 Gate의 실제 실행 확인.
완료 문서·README에 실제 결과만 반영.
Push·PR의 기존 사용자 승인 범위 확인.
PR Merge·main 갱신 제외.
```

## 5. 외부 리소스의 해시 기록·사용 전 검증

적용 대상: 프로젝트 작업을 위해 외부에서 받는 코드·스크립트·패키지·바이너리·템플릿·문서·데이터.
다운로드·갱신 시 SHA-256 해시의 필수 기록.

- 기록 위치: 해당 작업의 저장소 내 검증 문서 또는 기존 Lock·Manifest.
- 기록 항목: 출처 URL·버전 또는 취득 시각·대상 파일 경로·해시 알고리즘·해시값. URL의 인증정보·비밀 쿼리 값 제외.
- 최초 기준 확정: 공식 배포처의 해시·서명 제공 시 대조. 미제공 시 해당 사실의 기록과 출처·내용 검토 후 기준 해시 기록.
- 실행·Import·빌드·HTML 삽입·문서 및 데이터 참조 직전: 실제 사용할 파일의 해시 재계산과 기록값 대조.
- 압축 리소스: 압축 원본과 실제 사용할 압축 해제 파일의 구분. 원본 해시만으로 압축 해제 파일의 검증 완료 간주 금지.
- 기존 Lock·Manifest 활용: 대상 파일·알고리즘의 일치 확인과 실제 해시 대조. 기록 존재만으로 검증 완료 간주 금지.
- 해시 기록 부재·불일치·검증 불가: 실행·참조 중단과 원인 보고. 불일치 파일에 맞춘 기준 해시의 자동 갱신 금지.
- 리소스 갱신: 변경 내용 검토와 새 해시 기록 후 재검증. 가변 URL의 리소스를 검증 없이 직접 실행·참조하는 동작 금지.

해시 일치의 의미: 기록한 기준과 파일 내용의 동일성 확인.
출처 신뢰성·내용 안전성 검토와 실행·의존성 변경의 승인 경계 유지.

## 6. 반복 검증과 문서 게시 확인

```mermaid
flowchart LR
    Edit["변경 범위 확인"] --> Check["로컬 검증"]
    Check --> Evidence["결과와 로그 확인"]
    Evidence --> Git["승인된 커밋·푸시"]
    Git --> Pages["공개 문서 대조"]
```

저장소 루트의 PowerShell에서 실행. 변경 범위에 해당하는 명령 선택.

| 확인 대상 | 실행 명령 | 통과 기준 |
| --- | --- | --- |
| 문서 | `.\.venv\Scripts\python.exe -I -S -B scripts/verify.py Docs` | 첫 화면·사용 안내·보안 문서의 탭·링크·390px와 1366px 화면 확인 |
| 분석·리포트 | `.\.venv\Scripts\python.exe -I -S -B scripts/verify.py Report` | 예제 JOIN의 CLI 분석·HTML 생성·SQL 원문·흐름 표시 확인 |
| 패키지 | `.\.venv\Scripts\python.exe -I -S -B scripts/verify.py Integrity` | 오프라인 Lock 검사와 설치 파일 SHA-256 대조 |
| DB 연동 | `.\.venv\Scripts\python.exe -I -S -B scripts/verify.py Database --dbms postgres` | 로컬 시험 DB 포트·예상 실행 계획·브라우저 표시 확인 |
| 게시 결과 | `.\.venv\Scripts\python.exe -I -S -B scripts/verify.py Published` | GitHub Pages의 HTML과 현재 커밋의 `docs/` 원본 SHA-256 일치 |

### 실행 순서

1. `git status --short`로 기존 변경과 작업 대상 확인. 수정 후 해당 검증 실행.
2. 코드 변경은 CLI에서 브라우저까지 종단 간 확인. 유닛 테스트 신규 작성 금지.
3. 결과의 `result.json`과 실패 로그 확인. 실패 수정 후 같은 명령 재실행.
4. 게시 승인 범위의 변경을 검토한 뒤 커밋·푸시. Pages 반영 뒤 `Published` 실행.
5. `Published` 실패 시 `published.json`에서 접속 오류·응답 불일치 확인. 특정 문서는 `--published-file usage.html`처럼 선택.

### 준비와 기록

- Python 3.13 사용. 화면 확인에는 Node.js 22 이상과 설치된 Chrome 또는 Edge 필요. 검증 스크립트 자체의 JS 패키지 의존성 없음. JS/TS 패키지 관리에는 pnpm 사용.
- `Report`와 `Database`는 `uv`와 기존 `.venv` 사용. 실행 전 `Integrity`와 동일한 검사 수행. 외부 의존성 갱신 시 공식 배포물 확인과 검증 기록 갱신 선행.
- 별도 외부 리소스는 `--manifest <JSON 경로>`로 전달. JSON 배열의 각 항목에 `path`(저장소 상대 경로), `source`(출처), `version`(버전 또는 취득 시각), `sha256`(기록한 기준값) 기입. 일치한 기록의 `result.json` 저장.
- DB 검사의 대상은 Compose로 준비한 시험 DB. 선택한 DB의 `SQLPVI_TEST_POSTGRES_URL`, `SQLPVI_TEST_MARIADB_URL`, `SQLPVI_TEST_SQLSERVER_URL` 중 하나 설정. `--dbms`에 `postgres`, `mariadb`, `sqlserver` 선택. DB 준비는 README의 전체 DB 검사 절차 사용.
- 실행별 결과 저장 위치는 `artifacts/verification/`. 접근 제한 시 `--output-root <쓰기 가능한 폴더>` 지정. `result.json`의 `passed`와 종료 코드 0 확인. 검증 로그와 HTML 보관. 임시 브라우저 프로필과 캐시는 실행 종료 시 정리.
- DB 접속값의 결과 기록 금지. 브라우저·DB·공개 사이트 접속 실패 시 해당 검사 미통과로 기록.
- 잠금 파일·외부 리소스 확인, CLI 실행, 브라우저 실행, 게시 파일 조회는 스크립트 담당. 설치, DB 준비, 변경 승인, 커밋·푸시는 별도 절차.
