# HTML 리포트 설계

범위·Gate 기준: [기획서](.project/plan.md)와 해당 Phase 지침.

## 화면 구성

```mermaid
flowchart TD
    Header["파일명·Dialect·상태·언어"] --> Overview["개요"]
    Overview --> Map["테이블 관계도"]
    Map --> Flow["SQL Flow"]
    Flow --> Source["SQL 원문 (접힘)"]
    Source --> References["참조 (접힘)"]
    References --> AST["AST (접힘)"]
    AST --> Plan["DB 모드: Execution Plan"]
    Plan --> Metadata["근거 확보 시: Database Metadata"]
    Metadata --> Recommendation["후보 확보 시: Recommendations"]
```

그림의 Plan·Metadata·Recommendation: 표시 조건을 가진 선택 영역.

| 영역 | 표시 기준 |
| --- | --- |
| 테이블 관계도 | 쿼리에 FROM 항목 존재 |
| 헤더·Overview·SQL Flow | 기본 표시 |
| 개요의 계산 순서·확인할 점 | `--notes` 파일 지정. 제목만 표시, 눌러서 펼침. 작성 주체가 SQLPVI가 아님을 함께 표시 |
| Source·References·AST | 제목만 표시. 눌러서 펼침 |
| Execution Plan | DB 실행 계획 확보 |
| Database Metadata | Catalog 근거 확보 |
| Recommendations | 확인된 개선 후보 확보 |

헤더 내용: 입력 파일명·Dialect·PARSED 또는 오류 상태.
출처 구분: STATIC·DATABASE·RECOMMENDATION.
참조 상태 구분: RESOLVED·AMBIGUOUS·UNRESOLVED.
SQL Flow의 의미: SQL 구조. 실제 DBMS 실행 순서와의 구분.
SQL Flow의 표현: 단계 번호·쉬운 설명·해당 SQL 조각. 테이블 읽기와 연결은 한 단계로 묶음.
윈도 계산의 표시: `행마다 순위·누적 계산 (Window)`. 일반 집계의 `Aggregate`와 별도 노드.
집합 연산의 후속 절: 실제 존재하는 정렬·Offset·Limit의 연결 표시.

개선 후보 내용: 관측 근거·이유·조건·한계·검증 방법·텍스트 전용 검증 SQL.
실행·적용 버튼 제공 금지.

## 상호작용

| 조작 | 동작 |
| --- | --- |
| 쿼리 입력 (`sqlpvi serve`) | Ctrl + Enter 또는 버튼으로 분석. 결과가 있으면 개요로 이동 |
| Language 선택 | 한국어·English 전환과 문서 lang 갱신 |
| SQL 원문의 Hover·키보드 Focus | 펼쳐진 참조·AST에서 같은 부분을 함께 강조. 모두 접혀 있으면 강조 없음. 참조·AST·SQL Flow의 Hover는 강조 없음 |
| 테이블 선택 (Click·Enter) | 연결된 테이블 강조, 옆 칸에 JOIN 조건·필터·컬럼 표시. 다시 선택하거나 Esc로 해제 |
| 관계도의 큰 상자 선택 | 해당 CTE·서브쿼리의 테이블과 쓰이는 곳 표시 |
| 상단 탭 | 해당 영역으로 이동. 접힌 영역은 펼침 |
| SQL Flow·원문·참조·AST 제목 | 영역 펼침·접힘 |
| 개선 후보 근거 링크 | 해당 실행 계획 노드로 이동 |

언어 선택 보존: 브라우저 Storage 사용 가능 시 유지.
번역 제외 대상: SQL 원문·식별자·분석 코드·Vendor 필드.
상태 코드: 원래 코드와 한국어 설명의 병기.
Source Metadata 없는 노드: 임의 연결 생성 금지.
SVG 연결선: 장식 요소. 텍스트 관계의 병행 제공.
테이블 관계도의 대상: 쿼리에 적힌 테이블·컬럼·조건. 연결 대상을 확정할 수 없는 JOIN은 선 없이 상자에 표시, 소속 미확인 컬럼은 `?` 표시.
관계도의 배치: 쿼리 전체를 그림 한 장에 표시. 메인 쿼리는 오른쪽, 재료가 되는 CTE·서브쿼리는 왼쪽.

화면 검증: 표시 문자열·원문 보존·키보드 강조·근거 링크의 실제 동작 확인.
검사 고정 제외: Script 개수·HTML 속성 순서·특정 Plan 노드 ID.

## 색·모양

- 바탕: 옅은 회녹색 위의 둥근 흰 카드. 강조색은 민트.
- 메인 쿼리는 민트, CTE는 보라, 서브쿼리는 주황. 이름을 함께 표기.
- 탭·상태·테이블 이름·단계 이름: 알약 모양.

## 접근성·반응형

- 기본 정보: lang·UTF-8·viewport·순차적 제목·skip link.
- 조작 조건: 키보드 접근과 가시적인 Focus 표시.
- 상태 표현: 색상만을 사용한 구분 금지.
- 작은 화면: 한 열 배치와 긴 SQL·표의 컨테이너 내부 스크롤.
- 본문 대비 기준: WCAG AA.
- 움직이는 Animation: 미사용.

## 안전성

| 대상 | 기준 |
| --- | --- |
| SQL·식별자·파일명·오류·DB Metadata | HTML Escape |
| 동적 문자열 | textContent 사용, innerHTML 직접 삽입 금지 |
| script 내부 JSON | 꺾쇠·앰퍼샌드의 Unicode Escape |
| CSS·JS | 문서 내부 포함 |
| 실행 정책 | 검토된 JS·CSS Hash 기반 CSP. 임의 Script·Style 허용 금지 |
| Referrer | `no-referrer` 적용 |
| Font | Pretendard를 문서 내부에 포함. SQL 코드만 고정폭 |
| 쿼리 입력 화면 | 127.0.0.1 전용. Host·Origin 확인, 정적 분석만 수행 |
| CDN·네트워크 | 외부 필수 의존 없음 |
| 접속 URL·Credential | Report 모델 포함 금지 |
| 출력 경로 | 입력 SQL의 덮어쓰기 방지 |

공개 HTML의 JS·CSS 수정 시 절차: 코드 검토 → `tools/update_html_csp.py` → 회귀·브라우저 검사.
HTML Meta 정책을 HTTPS 강제·HSTS 등 호스팅 응답 설정의 대체로 표현하는 방식의 금지.
