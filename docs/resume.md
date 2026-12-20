# 작업 현황 및 진척도 (Resume)

## 현재 진척도 (100% 완료)

- [x] 동명 광주 구별, 배포본 길이·해시 검사와 로컬 CSV 크기 제한
- [x] 백과사전 CSV 다운로드·통합 장소 조회 및 실제 매칭 EID의 OpenAPI 상세 검증
- [x] 프로젝트 패키징 설정 (`pyproject.toml`, `.env.example`, `.env.local`)
- [x] 공통 전송 계층 및 예외 처리 (`_http.py`, `exceptions.py`, `metadata.py`)
- [x] Pydantic v2 불변 모델 정의 (`models.py`)
- [x] 비동기 전용 클라이언트와 공통 TPS 구현 (`client.py`)
- [x] 자동 페이지네이션 순회자 (`pagination.py`)
- [x] CLI 명령행 도구 (`cli.py`)
- [x] 디버그 카탈로그 UI (`examples/streamlit_debug_ui.py`, `src/enckc/catalog.py`, `src/enckc/debug.py`)
- [x] 전체 단위 테스트 및 E2E 실서버 검증 (`tests/*`)
- [x] 문서화 (`README.md`, `enckc-api.md`, `docs/*`)
- [x] 원천 형식 변경 감지 (`_drift.py`, `EnckcSchemaDriftError`, `schema_drift="raise"|"warn"`)

## 열린 문제
- 실측(2026-12-02) 전체 항목 수 15,835로 감소, `E0029849` 상세 204 — live 시험 단언 갱신 필요.
- `ps` < 10이면 서버 `pageSize`/`totalPage` 응답이 실제 페이지 크기(5)와 달라 `iter_all`이 일찍 멈춘다.

## 다음 작업
- PyPI 패키지 배포 및 버전 태깅
