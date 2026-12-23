"use strict";
const linked = [...document.querySelectorAll("[data-range]")];
function highlight(target) {
  const range = target instanceof Element ? target.closest(".token")?.dataset.range : null;
  const same = range ? linked.filter(node => node.dataset.range === range && node.checkVisibility()) : [];
  const found = same.some(node => !node.matches(".token"));
  // Without a match outside the SQL source, a highlight would tell nothing.
  for (const node of linked) node.classList.toggle("active", found && same.includes(node));
}
document.addEventListener("mouseover", event => highlight(event.target));
document.addEventListener("focusin", event => highlight(event.target));
document.addEventListener("mouseout", event => highlight(event.relatedTarget));
document.addEventListener("focusout", event => highlight(event.relatedTarget));
const map = document.querySelector(".map");
let picked = null;
function pick(target) {
  picked = target === picked ? null : target;
  const near = new Set(picked ? [picked.id] : []);
  const inside = id => [...document.querySelectorAll(".map-card")].filter(card => card.dataset.zone === id).map(card => card.id);
  if (picked) for (const id of inside(picked.id)) near.add(id);
  const own = new Set(near);
  for (const line of map.querySelectorAll("[data-ends]")) {
    const ends = line.dataset.ends.split(" ");
    const on = ends.some(end => own.has(end));
    line.classList.toggle("on", on);
    if (on) for (const end of ends) { near.add(end); for (const id of inside(end)) near.add(id); }
  }
  for (const card of map.querySelectorAll(".map-card")) if (near.has(card.id)) near.add(card.dataset.zone);
  for (const node of map.querySelectorAll(".map-card, .map-zone")) {
    node.classList.toggle("on", near.has(node.id));
    node.setAttribute("aria-pressed", String(node === picked));
  }
  map.classList.toggle("quiet", picked !== null);
  for (const text of document.querySelectorAll("#map-panel > [data-for]")) text.hidden = text.dataset.for !== (picked ? picked.id : "");
  document.getElementById("map-panel").scrollTop = 0;
  const ranges = new Set(picked?.dataset.ranges?.split(" ").filter(Boolean) ?? []);
  for (const token of document.querySelectorAll(".token")) token.classList.toggle("picked", ranges.has(token.dataset.range));
}
function reveal(id) {
  const target = document.getElementById(id);
  for (let fold = target?.closest("details"); fold; fold = fold.parentElement.closest("details")) fold.open = true;
  return target;
}
document.addEventListener("click", event => {
  const link = event.target.closest('a[href^="#"]');
  if (link) {
    const target = reveal(decodeURIComponent(link.hash.slice(1)));
    if (target?.matches(".map-card, .map-zone")) { event.preventDefault(); if (target !== picked) pick(target); target.scrollIntoView({block: "nearest", inline: "center"}); }
    if (link.classList.contains("map-jump")) { event.preventDefault(); (document.querySelector(".token.picked") ?? target).scrollIntoView({block: "center"}); }
    return;
  }
  const node = event.target.closest(".map-card, .map-zone");
  if (node) pick(node);
  else if (picked && event.target.closest(".map")) pick(picked);
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && picked) pick(picked);
  if ((event.key === "Enter" || event.key === " ") && event.target.matches?.(".map-card, .map-zone")) { event.preventDefault(); pick(event.target); }
});
if (location.hash.length > 1) reveal(decodeURIComponent(location.hash.slice(1)));
// The panel is no taller than the map, so a selection moves nothing below.
function fitMap() {
  const layout = document.querySelector(".map-layout");
  // Below 85% of its size the text gets too small: the panel then goes under the map.
  layout.classList.toggle("wide", innerWidth > 1000 && layout.clientWidth - 318 < map.getAttribute("width") * 0.85);
  const beside = innerWidth > 1000 && !layout.classList.contains("wide");
  const height = Math.max(document.querySelector(".map-scroll").offsetHeight, 320);
  document.getElementById("map-panel").style.maxHeight = beside ? `${Math.min(height, innerHeight - 78)}px` : "";
}
if (map) { map.style.minWidth = `${Math.round(map.getAttribute("width") * 0.77)}px`; fitMap(); addEventListener("resize", fitMap); }
const tabs = [...document.querySelectorAll(".tabs a")];
function markTab() {
  const seen = tabs.filter(tab => document.getElementById(tab.hash.slice(1)).getBoundingClientRect().top < 140);
  const end = innerHeight + scrollY >= document.documentElement.scrollHeight - 2 && scrollY > 0;
  const now = end ? tabs.at(-1) : seen.at(-1) ?? tabs[0];
  for (const tab of tabs) { if (tab === now) tab.setAttribute("aria-current", "true"); else tab.removeAttribute("aria-current"); }
}
if (tabs.length) { addEventListener("scroll", markTab, {passive: true}); markTab(); }
const editor = document.getElementById("editor");
if (editor) {
  const box = document.getElementById("editor-sql");
  box.addEventListener("keydown", event => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) { event.preventDefault(); editor.requestSubmit(); }
  });
  document.getElementById("editor-sample").addEventListener("click", () => {
    box.value = "WITH paid AS (\n  SELECT o.customer_id, SUM(o.amount) AS total\n  FROM orders o\n  WHERE o.status = 'paid'\n  GROUP BY o.customer_id\n)\nSELECT c.name, g.name AS grade, p.total\nFROM customers c\nJOIN paid p ON p.customer_id = c.id\nLEFT JOIN grades g ON g.id = c.grade_id\nWHERE p.total > 1000\nORDER BY p.total DESC;";
    box.rows = 16;
    box.focus();
  });
}
const korean = {
  "Table Map": "테이블 관계도",
  "Main query": "메인 쿼리",
  "CTE {0}": "CTE {0}",
  "Subquery {0}": "서브쿼리 {0}",
  "Filters {0}": "필터 {0}개",
  "Columns {0}": "컬럼 {0}개",
  "How to read this": "보는 방법",
  "Select a table to see what it joins and which columns and conditions it uses.": "테이블을 선택하면 연결된 테이블과 사용한 컬럼, 조건이 여기에 나옵니다. 큰 상자를 선택하면 해당 CTE나 서브쿼리만 볼 수 있습니다.",
  "JOIN": "JOIN (연결)",
  "LEFT, RIGHT, or FULL JOIN (rows without a match stay)": "LEFT · RIGHT · FULL JOIN (짝이 없는 행도 유지)",
  "A CTE or subquery used elsewhere": "CTE · 서브쿼리의 결과가 쓰이는 곳",
  "Used in": "쓰이는 곳",
  "How it is calculated": "계산 순서",
  "Points to check": "확인할 점",
  "The summary, calculation steps, and points to check were written by an AI agent or a person, not found by SQLPVI.": "요약, 계산 순서, 확인할 점은 AI 에이전트나 사람이 작성한 내용이며, SQLPVI의 분석 결과와는 별개입니다.",
  "Make a value used below": "아래에서 쓸 값 만들기",
  "Tables inside": "안에 있는 테이블",
  "Reads a value of the outer query": "바깥 쿼리의 값을 참조",
  "{0} steps": "{0}단계",
  "Show subquery": "서브쿼리 보기",
  "Show where it is made": "만드는 곳 보기",
  "Reads its own earlier result (recursive)": "자기 자신의 앞 결과를 다시 읽음 (재귀)",
  "Show in SQL source": "SQL 원문에서 보기",
  "joined to all tables before it, with no single table confirmed": "앞의 테이블 전체와 결합 (특정 테이블과의 연결 확인 불가)",
  "Connections": "연결된 테이블",
  "Filters": "필터",
  "Columns used": "사용한 컬럼",
  "\"?\": the column's table is not confirmed.": "?: 컬럼의 소속 테이블 확인 불가",
  "Tables": "테이블",
  "Subqueries": "서브쿼리",
  "Steps": "처리 단계",
  "What this analysis does not check": "이 분석으로 확인할 수 없는 것",
  "AST": "AST · 구문 트리",
  "The SQL split into grammar units such as SELECT, columns, and conditions. If the map or SQL Flow looks wrong, check here whether SQLPVI misread the SQL.": "SQL을 SELECT, 컬럼, 조건 같은 문법 단위로 나눈 구조입니다. 관계도나 SQL Flow가 이상해 보이면, SQLPVI가 SQL을 잘못 읽었는지 여기에서 확인해 주세요.",
  "Table": "테이블",
  "Function": "함수",
  "Conditions not tied to one table or pair:": "특정 테이블에 연결하지 않은 조건:",
  "Columns whose table is not confirmed:": "소속 테이블을 확인할 수 없는 컬럼:",
  "Review hash spilling": "해시 임시 파일 사용 점검",
  "The measured hash used multiple batches and wrote temporary blocks. Review hash input size and per-session memory settings.": "실측 해시 작업의 여러 배치 및 임시 블록 기록 확인. 해시 입력 행 수와 세션별 메모리 설정 점검.",
  "Hash spilling alone does not prove a problem or justify an index or a global memory increase.": "해시 임시 파일 사용만으로 성능 문제 확정 불가. 인덱스 추가·전역 메모리 증설의 단독 근거로 사용 불가.",
  "Compare hash batches, temporary blocks, output rows, and timings in an isolated read-only test session.": "격리된 조회 전용 테스트 세션에서 해시 배치 수·임시 블록·출력 행 수·실행 시간 비교.",
  "Recommendations": "개선 후보",
  "RECOMMENDATION": "RECOMMENDATION · 개선 후보",
  "Review disk sorting": "디스크 정렬 점검",
  "Observed evidence": "관측 근거",
  "Reason": "제안 이유",
  "Conditions": "적용 조건",
  "Limitations": "한계",
  "Verification": "검증 방법",
  "Suggested SQL (text only)": "검증 SQL (텍스트 전용)",
  "The measured sort used disk storage. Review sort input size and per-session work_mem.": "실제 정렬에서 디스크를 사용했습니다. 정렬 입력량과 세션별 work_mem을 점검하세요.",
  "Use a representative workload, preserve result semantics, and account for concurrent queries.": "대표 부하에서 결과 의미를 보존하고 동시 실행 쿼리를 고려해야 합니다.",
  "A disk sort alone does not prove a problem or justify an index or a global memory increase.": "디스크 정렬만으로 문제를 확정하거나 인덱스 추가·전역 메모리 증가를 권고하지 않습니다.",
  "Compare sort space, output rows, buffers, and timings in an isolated read-only test session.": "격리된 조회 전용 테스트 세션에서 정렬 공간, 출력 행 수, 버퍼와 실행 시간을 비교하세요.",
  "RUNTIME": "RUNTIME · 실제 실행",
  "Actual execution time (ms):": "실제 실행 시간(ms):",
  "Runtime mode executed the read-only query; actual metrics are environment-dependent.": "Runtime 모드에서 조회 전용 쿼리를 실제 실행했습니다. 측정값은 실행 환경에 따라 달라집니다.",
  "Database Metadata": "DB 메타데이터",
  "Column": "컬럼",
  "Data type": "데이터 타입",
  "Nullable": "NULL 허용",
  "Null fraction": "NULL 비율",
  "Distinct estimate": "고유값 수 추정",
  "Indexes": "인덱스",
  "No indexes visible.": "조회 가능한 인덱스가 없습니다.",
  "Catalog statistics are estimates and may be stale.": "Catalog 통계는 추정값이며 최신 데이터 분포와 다를 수 있습니다.",
  "Skip to SQL source": "SQL 원문으로 이동",
  "Overview": "개요",
  "References": "참조",
  "SQL Source": "SQL 원문",
  "Reference": "참조",
  "Kind / Alias": "유형 / 별칭",
  "Scope": "범위",
  "Status": "상태",
  "Basis / Candidates": "출처 / 후보",
  "PARSED": "PARSED · 파싱됨",
  "STATIC": "STATIC · 정적 분석",
  "DATABASE": "DATABASE · DB 근거",
  "ESTIMATED": "ESTIMATED · 예상 계획",
  "RESOLVED": "RESOLVED · 연결됨",
  "AMBIGUOUS": "AMBIGUOUS · 후보가 여러 개",
  "UNRESOLVED": "UNRESOLVED · 확인 불가",
  "PARSED does not establish database executability or object existence.": "파싱 성공은 DB 실행 가능성이나 객체의 존재를 보증하지 않습니다.",
  "SQL Flow describes SQL structure, not the DBMS execution order.": "SQL Flow는 SQL 구조를 나타냅니다. 실제 DBMS 실행 순서는 실행 계획에서 확인합니다.",
  "Source mapping covers parser-provided token ranges only.": "원문 연결은 파서가 제공한 토큰 위치에만 적용됩니다.",
  "The query contains a data-modifying CTE. Running it changes data; its own target table and columns are not listed as references.": "데이터를 변경하는 CTE가 포함된 쿼리입니다. 실행하면 데이터가 바뀝니다. 이 CTE의 대상 테이블과 컬럼은 참조 목록에 없습니다.",
  "Source binding status; database object existence is not checked in static mode.": "SQL 원문에서의 연결 상태입니다. 정적 분석만으로 DB 객체의 존재를 확인하지 않습니다.",
  "No explicit table or column references.": "명시적인 테이블 또는 컬럼 참조가 없습니다.",
  "SQL structure · STATIC · This is not a database execution plan.": "SQL 구조 · STATIC · DB 실행 계획과 구분해 표시합니다.",
  "Scan": "테이블 읽기 (Scan)",
  "Project": "출력할 컬럼 선택 (Project)",
  "Filter": "조건에 맞는 행만 남기기 (Filter)",
  "Join": "테이블 연결 (Join)",
  "Aggregate": "묶어서 계산 (Aggregate)",
  "Window": "행마다 순위·누적 계산 (Window)",
  "Union": "결과 합치기 (Union)",
  "Intersect": "공통 행만 남기기 (Intersect)",
  "Except": "두 번째 결과의 행 제외 (Except)",
  "Sort": "정렬 (Sort)",
  "Distinct": "중복 행 제거 (Distinct)",
  "Limit": "행 수 제한 (Limit)",
  "Offset": "앞의 행 건너뛰기 (Offset)",
  "CTE": "CTE · 공통 테이블 식",
  "Subquery": "Subquery · 서브쿼리",
  "Insert": "행 추가 (Insert)",
  "Update": "행 수정 (Update)",
  "Delete": "행 삭제 (Delete)",
  "Merge": "행 병합 (Merge)",
  "SQL Flow": "SQL Flow · 결과가 만들어지는 과정",
  "How the query builds its result, step by step from top to bottom. The database may run it in a different order.": "이 쿼리가 결과를 만드는 과정을 위에서 아래로 한 단계씩 적었습니다. DB가 실제로 실행하는 순서는 다를 수 있습니다.",
  "Combine results": "결과 합치기",
  "Continues from step": "이어받는 단계:",
  "Final result": "최종 결과",
  "Make the final result": "최종 결과 만들기",
  "Make {0} (CTE)": "{0} 만들기 (CTE)",
  "Make {0} (subquery)": "{0} 만들기 (서브쿼리)",
  "Compared with each row of the outer query.": "바깥 쿼리의 행마다 이 과정으로 비교합니다.",
  "Read the rows of {0}.": "{0}의 행을 읽습니다.",
  "Take the rows of {0}, made above.": "위에서 만든 {0}의 결과를 가져옵니다.",
  "Attach the matching rows of {0}.": "{0}에서 조건이 맞는 행을 찾아 옆에 붙입니다. 짝이 없는 행은 빠집니다.",
  "Attach the matching rows of {0}. Rows without a match in {0} stay too.": "{0}에서 조건이 맞는 행을 찾아 옆에 붙입니다. {0}에 짝이 없는 행도 남습니다.",
  "Attach the rows of {0}. Every row of {0} stays, even without a match.": "{0}의 행을 옆에 붙입니다. {0}의 행은 짝이 없어도 모두 남습니다.",
  "Attach the rows of {0}. Rows without a match stay on both sides.": "{0}의 행을 옆에 붙입니다. 양쪽 모두 짝이 없는 행도 남습니다.",
  "Pair every row so far with every row of {0}.": "지금까지의 모든 행을 {0}의 모든 행과 하나씩 짝짓습니다.",
  "Put matching rows of the two inputs side by side.": "조건이 맞는 두 결과의 행을 옆으로 붙입니다.",
  "A row stays only if {0} has a row that the subquery finds.": "서브쿼리가 {0}에서 찾은 행이 있어야 남습니다.",
  "A row is dropped if the subquery finds any row in {0}.": "서브쿼리가 {0}에서 찾은 행이 하나라도 있으면 버립니다.",
  "Rows that fail the other conditions are dropped too.": "나머지 조건에 맞지 않는 행도 버립니다.",
  "Look in {0} (subquery)": "{0} 확인하기 (서브쿼리)",
  "CTE result": "만든 결과 가져오기 (CTE)",
  "Subquery result": "만든 결과 가져오기 (Subquery)",
  "Keep only the rows that meet the condition.": "조건에 맞지 않는 행은 버립니다.",
  "Keep only the groups that meet the condition.": "묶어서 계산한 값이 조건에 맞는 묶음만 남깁니다.",
  "Treat all rows as one group and calculate a single row.": "모든 행을 한 묶음으로 계산해 한 행으로 만듭니다.",
  "Gather rows with the same value and calculate one row per group.": "값이 같은 행끼리 묶고, 묶음마다 한 행으로 계산합니다.",
  "Calculate a value for each row by looking at related rows.": "행을 줄이지 않고 관련된 행을 참고해 값을 계산합니다.",
  "Keep only the columns to output.": "결과에 보여 줄 컬럼만 남깁니다.",
  "Remove duplicate rows.": "값이 모두 같은 행은 하나만 남깁니다.",
  "Put the rows in order.": "정한 기준으로 행의 순서를 맞춥니다.",
  "Keep only the first rows.": "앞에서부터 정한 개수만 남깁니다.",
  "Skip the first rows.": "앞에서부터 정한 개수를 건너뜁니다.",
  "Stack the two results on top of each other.": "두 결과의 행을 위아래로 이어 붙입니다.",
  "Keep only the rows found in both results.": "두 결과에 모두 있는 행만 남깁니다.",
  "Remove the rows found in the second result.": "첫 번째 결과에서 두 번째 결과에도 있는 행을 뺍니다.",
  "Check near {2} on line {0}, character {1}.": "{0}행 {1}번째 글자 「{2}」 근처를 확인해 주세요.",
  "Error details": "자세한 오류",
  "See how a query works": "쿼리 구조 보기",
  "Your query": "쿼리 입력",
  "Database type": "DB 종류",
  "Fill in an example": "예제 넣기",
  "Analyze (Ctrl + Enter)": "분석하기 (Ctrl + Enter)",
  "This query could not be analyzed. Check the syntax and the database type.": "쿼리를 분석하지 못했습니다. 문법과 DB 종류를 확인해 주세요.",
  "One SELECT query. The query is analyzed on this computer and never run on a database.": "조회 쿼리 하나를 입력해 주세요. 쿼리는 이 PC에서만 분석하며 DB에서 실행하지 않습니다.",
  "Execution Plan": "실행 계획",
  "Estimated rows:": "예상 행 수:",
  "No statistics": "통계 없음",
  "Cost:": "비용:",
  "SQLPVI · Evidence before assumptions · Input SQL is preserved.": "SQLPVI · 근거를 바탕으로 분석합니다 · 입력 SQL은 변경하지 않습니다."
};
const languagePicker = document.getElementById("language");
function setLanguage(language) {
  const selected = language === "ko" ? "ko" : "en";
  document.documentElement.lang = selected;
  languagePicker.value = selected;
  for (const element of document.querySelectorAll("[data-i18n]")) {
    const original = element.dataset.i18n || element.textContent;
    element.dataset.i18n = original;
    const text = selected === "ko" ? korean[original] || original : original;
    const names = element.dataset.args ? JSON.parse(element.dataset.args) : [];
    element.textContent = text.replace(/\{(\d)\}/g, (mark, at) => names[at] ?? mark);
  }
  try { localStorage.setItem("sqlpvi-language", selected); } catch { /* Storage may be unavailable for local files. */ }
}
let initialLanguage = navigator.language.startsWith("ko") ? "ko" : "en";
try { initialLanguage = localStorage.getItem("sqlpvi-language") || initialLanguage; } catch { /* The picker still works without storage. */ }
languagePicker.addEventListener("change", () => setLanguage(languagePicker.value));
setLanguage(initialLanguage);
