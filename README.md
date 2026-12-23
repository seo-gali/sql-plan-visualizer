# SQL Plan Visualizer (SQLPVI)

SQL 파일의 JOIN 관계와 DB 실행 계획을 HTML 한 장으로 보여 주는 분석 도구.

[프로젝트 소개](https://seo-gali.github.io/sql-plan-visualizer/) · [그림 사용 안내](https://seo-gali.github.io/sql-plan-visualizer/usage.html) · [문서 맵](docs/README.md)

[![물류 쿼리 리포트의 첫 화면. 위에 개요, 아래에 테이블 관계도와 보는 방법 패널. CTE delivered에서 lane과 dwell로, dwell에서 bottleneck으로 이어지고, lane과 bottleneck이 메인 쿼리로 이어짐](docs/images/report-map.png)](https://seo-gali.github.io/sql-plan-visualizer/examples/delivery-bottleneck.html)

**[예시 리포트 직접 열어 보기](https://seo-gali.github.io/sql-plan-visualizer/examples/delivery-bottleneck.html)**: 설치 없이 브라우저에서 확인. 테이블을 누르면 연결 조건 표시.
입력 쿼리: `fixtures/sql/delivery-bottleneck.sql` (구간·운송사별 배송 지연과 병목 거점).

## 확인할 수 있는 내용

- **테이블 관계도:** 쿼리 전체의 테이블 연결을 그림 한 장으로 표시. 테이블 선택 시 연결된 테이블과 JOIN 조건·필터·컬럼 표시.
- **계산 순서·확인할 점:** 에이전트로 분석할 때 쿼리의 계산 과정과 주의할 점을 개요에 표시.
- **SQL Flow:** 결과가 만들어지는 과정을 번호와 쉬운 말로 설명.
- **참조:** Column이 가리키는 Table. 근거가 부족한 참조는 `AMBIGUOUS`·`UNRESOLVED`로 표시.
- **실행 계획:** DB가 선택한 JOIN 연산·접근 방식·인덱스. `--database` 지정 시에만 조회.
- **개선 후보:** PostgreSQL 실측에서 근거가 확인된 디스크 정렬·해시 임시 파일.

기본 분석의 DB 접속 없음. 입력 SQL·인덱스·스키마의 자동 변경 없음.

## 설치

준비: Git, Python 3.13.15, [uv](https://docs.astral.sh/uv/), Claude Code 또는 Codex. PowerShell에서 한 번만 실행.

```powershell
git clone https://github.com/seo-gali/sql-plan-visualizer.git
cd sql-plan-visualizer
uv --cache-dir .uv-cache sync --locked --no-dev
claude
```

마지막 줄은 Claude Code 실행. 열린 대화창에 `/sqlpvi delivery-bottleneck` 입력 시 위 예시와 같은 리포트 생성.
Codex 사용 시 마지막 줄은 `codex`, 요청은 `$sqlpvi delivery-bottleneck`. 에이전트 없이 사용할 때는 마지막 줄 생략.

## 빠른 시작

에이전트 없이 명령으로 분석하는 방법. 실행 위치: 저장소 루트의 PowerShell.

```powershell
uv --cache-dir .uv-cache run --no-sync sqlpvi analyze fixtures/sql/shop-sales.sql --output artifacts/shop-sales.html
Invoke-Item artifacts/shop-sales.html
```

### 상황별 방법

| 상황 | 방법 |
| --- | --- |
| 쿼리 하나를 바로 보고 싶을 때 | 입력 화면 (`sqlpvi serve`) |
| 설명, 비교, 여러 파일 처리가 필요할 때 | 에이전트 |
| 결과를 남에게 보낼 때 | 에이전트나 `sqlpvi analyze`로 만든 HTML 파일 |

### 입력 화면

브라우저에서 쿼리를 직접 붙여 넣는 화면:

```powershell
uv --cache-dir .uv-cache run --no-sync sqlpvi serve
```

주소: `http://127.0.0.1:8765/`. 이 PC에서만 접속 가능. DB 접속과 쿼리 실행 없음. 종료: Ctrl+C.

### AI 에이전트로 사용

쿼리를 주면 HTML 리포트를 만들어 브라우저로 열어 주는 방식. 스킬은 저장소에 포함되어 별도 등록 없음.
사용 위치: 이 저장소 폴더에서 연 Claude Code나 Codex. 파일 이름 일부 또는 쿼리만으로 충분하며, 결과 위치는 `artifacts/`.
파일을 열기 전에 에이전트가 실행 허락을 물을 수 있음.

| 에이전트 | 파일 이름으로 요청 | 쿼리를 붙여 넣어 요청 |
| --- | --- | --- |
| Claude Code | `/sqlpvi delivery-bottleneck` | `/sqlpvi SELECT ...` |
| Codex | `$sqlpvi delivery-bottleneck` | `$sqlpvi SELECT ...` |

입력 파일과 저장 위치를 직접 정하는 요청:

```text
/sqlpvi fixtures/sql/shop-sales.sql 분석해서 artifacts/shop-sales.html로 만들어 줘
```

평소 말로 하는 요청:

- "이 SQL 파일 구조를 리포트로 만들어 줘"
- "이 쿼리가 무엇을 구하는지 단계별로 설명해 줘"
- "두 SQL 파일을 각각 분석해서 차이를 비교해 줘"
- "폴더 안의 SQL을 전부 리포트로 만들어 줘"

생성된 HTML은 서버 없이 열리는 파일 하나. 다시 볼 때는 더블클릭. 에이전트에 입력한 쿼리는 해당 AI 서비스로 전송되므로, 민감한 쿼리는 위의 입력 화면 사용. 자세한 순서: [사용 방법](docs/usage.md).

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
| 저장소(MIT)·글꼴·패키지의 라이선스 | [라이선스](docs/licenses.md) |
| 이어받을 작업과 남은 문제 | [Codex 인수인계](docs/handover-codex-2026-12-23.md) |
| 과거 기록을 포함한 전체 목록 | [문서 맵](docs/README.md) |
