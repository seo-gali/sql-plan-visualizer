# 라이선스

[README](../README.md) · [문서 맵](README.md)

이 저장소의 라이선스 상태와 함께 쓰는 외부 구성 요소의 라이선스.
확인 기준: 2026-12-23, 설치된 패키지의 라이선스 파일과 배포 정보.

## 이 저장소

현재 상태: 라이선스 미지정. `LICENSE` 파일과 `pyproject.toml`의 라이선스 항목 없음.
저장소 공개와 사용 허락의 구분. GitHub 약관이 허용하는 열람·Fork 외에 복제·수정·재배포에 대한 별도 허락 없음.

## 리포트에 포함되는 구성 요소

| 구성 요소 | 버전 | 라이선스 | 위치 |
| --- | --- | --- | --- |
| [Pretendard](https://github.com/orioncactus/pretendard) | 1.3.9 | SIL Open Font License 1.1 | `src/sqlpvi/assets/pretendard.css` |

글꼴 파일과 함께 저작권 표시·라이선스 전문을 CSS 주석으로 포함. 생성된 모든 HTML 리포트에도 같은 내용 포함.
리포트를 공유할 때 이 주석의 유지 필요. 글꼴의 출처와 해시: [font-integrity.json](font-integrity.json).

## 설치되는 패키지

저장소에 패키지 파일 미포함. `uv sync` 실행 시 PyPI에서 설치.

| 패키지 | 버전 | 라이선스 | 설치 조건 |
| --- | --- | --- | --- |
| SQLGlot | 30.18.0 | MIT | 기본 |
| Jinja2 | 3.1.6 | BSD-3-Clause | 기본 |
| MarkupSafe | 3.0.4 | BSD-3-Clause | 기본 (Jinja2의 의존성) |
| psycopg, psycopg-binary | 3.3.7 | LGPL-3.0-only | `--extra postgres` |
| tzdata | 2026.6 | Apache-2.0 | `--extra postgres` (psycopg의 의존성, Windows) |
| PyMySQL | 1.2.3 | MIT | `--extra mariadb` |
| pymssql | 2.4.6 | LGPL 2.1 | `--extra sqlserver` |
| pytest | 9.1.1 | MIT | 개발용 |
| Ruff | 0.16.8 | MIT | 개발용 |

pytest의 하위 의존성은 표에서 제외. 바이너리 패키지에 포함된 외부 라이브러리의 라이선스는 미확인.
psycopg·pymssql을 프로그램에 묶어 배포하는 경우 LGPL의 조건 확인 필요.

## 시험용 DB 이미지

`compose.yaml`의 DB 이미지는 저장소에 미포함. 각 배포처의 라이선스 적용. 이 문서의 확인 범위에서 제외.
