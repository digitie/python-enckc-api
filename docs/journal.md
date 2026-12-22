# 개발 일지 (Journal)

## 2026-12-22 — Python 3.12 통일

- 소유자 결정으로 모든 저장소의 Python 기준을 3.12로 맞췄다. `requires-python`, ruff·mypy 기준, CI를 바꾸고 여러 버전 반복을 없앴다.
- 새 ruff 기준이 요구한 제네릭 표기만 고쳤다. 공개 API와 동작은 그대로다. 다음 단계는 3.14 이전이다.

## 2026-12-20 장소 참조 검토 반영

시도와 시군구를 구분하고 광주 약칭의 단독 매칭을 막았다. 원본 두 종의 길이를 실측해 다운로드 중 제한하고 로컬 입력은 16 MiB 이내에서 순차 해독한다.

## 2026-12-20

공공데이터포털의 항목 3059498(73,587행)과 미디어 3059514(71,418행)를 직접 내려받아
형식과 지문을 확인했다. 미디어에는 EID가 없어 분야와 소재지·제목·설명·키워드를
교차 검증한다. 일반명과 동명 항목을 보류하고, 포항 송도해수욕장처럼 설명의 지역이
항목명에만 붙은 경우도 처리했다. 소비 서비스의 저장·화면 구성은 이 변경에서 다루지 않는다.

Python 3.12에서 `pytest -q` 147건과 `pytest -m integration -q` 실서버 17건이 통과했다.
`ruff check .`와 `mypy src/enckc`도 통과했다. 실서버 시험은
`tests/test_reference_csv.py`에서 두 파일을 받아 서울·경주 남산과 명동성당 등을 검증한 뒤
AKS 인증키로 경주 불국사(E0024933) 상세의 표제어와 EID를 대조한다.
경복궁(E0002434)은 실측 당시 204여서 파일 참조와 상세 조회의 성공 여부를 분리했다.
키·원본 파일은 저장소에 포함하지 않았다.

## 2026-12-02

원천 형식 변경 감지(`EnckcSchemaDriftError`)를 넣었다. 휴게소 표준데이터 필드 개명이 krex 파서에서 6주간
조용히 `None`이 된 사고(python-krex-api#22)와 같은 부류를 막는다. 모델 필드의 원천 키가 응답의 모든 행에서
없으면 실패하고, 목록 `items` 키 부재도 빈 페이지가 아니라 실패다. 같은 날 읽기 전용 GET 7회로 뜬 실측
표본(`tests/data/encykorea_responses_2026-12.json`)의 키 집합은 파서 alias와 어긋나지 않았다. 실측에서
별도로 본 것: 전체 항목 수가 75,835(2026-08)에서 15,835로 줄었고 `E0029849`·`E0000002` 상세가 204를 낸다
(live 시험 `total_count > 70000`·`E0029849` 단언은 이제 실패한다). `ps`가 10 미만이면 서버가 실제로는
5건씩 주면서 `pageSize=20`·`totalPage`를 그 기준으로 돌려줘 `iter_all`이 앞 페이지만 읽고 멈춘다.

## 2026-09-14

비동기 전용 전환과 공통 TPS 제어를 구현했다. 공개 요청의 공유 예산·재시도·redirect·종료 회귀 테스트를 추가했다. 독립 리뷰와 live 검증 결과는 완료 후 기록한다.

## 2026-08-29 (2)
- **작업 내용**:
  - `tools/debug_streamlit.py`(엔드포인트별 하드코딩 분기, 탭 1개, 세션 상태 없음, fixture 저장
    불가)를 khoa 참고 구현 패턴에 맞춰 `examples/streamlit_debug_ui.py`로 재작성 및 이동
  - 선행 작업으로 `src/enckc/catalog.py` 신설: `ApiDefinition`/`ParamSpec` 및
    `get_api_catalog()`/`get_api_catalog_entry()`로 6개 엔드포인트의 `required_params`/
    `optional_params` 메타데이터를 데이터로 표현 (폼 위젯 자동 생성의 근거)
  - `src/enckc/debug.py`의 `DebugRun`을 input/request/response/parsed/processed/trace/error/
    catalog로 확장, `jsonable`/`redact_sensitive`/`debug_error`/`save_fixture` 추가
  - `EnckcClient.debug_fetch()` 신설: 카탈로그의 facade/operation/kind/item_model/detail_model
    메타데이터로 요청을 라우팅하는 제네릭 메서드(엔드포인트별 if 분기 없음)
  - 표준 6탭(Raw Response/Pydantic Model/Processed Result/Validation Errors/Debug Trace/
    Fixture) 구성, 데이터소스:API로 스코프한 `st.session_state` 저장, X-API-Key 헤더 인증에
    맞춘 Auth 섹션 라벨 조정
  - `tests/test_debug.py` 신규 (catalog/debug_fetch/jsonable/redact_sensitive/debug_error/
    save_fixture 15개 단위 테스트), `pyproject.toml`의 `debug-ui` extra에 `pandas>=2` 추가
- **관련 파일**:
  - `src/enckc/catalog.py`, `src/enckc/debug.py`, `src/enckc/client.py`, `src/enckc/__init__.py`
  - `examples/streamlit_debug_ui.py` (구 `tools/debug_streamlit.py`)
  - `tests/test_debug.py`, `pyproject.toml`
  - `README.md`, `AGENTS.md`, `CHANGELOG.md`, `docs/resume.md`

## 2026-08-29
- **작업 내용**:
  - `python-enckc-api` 신규 저장소 구축 및 전체 6개 OpenAPI 엔드포인트 구현 완료
  - `httpx` 기반 동기(`EnckcClient`) 및 비동기(`AsyncEnckcClient`) 클라이언트 구현
  - Pydantic v2 불변 모델(`ConfigDict(frozen=True, extra="forbid", populate_by_name=True)`), `to_dict()`, `to_json()`, 컬렉션 프로토콜 구현
  - `iter_pages`, `async_iter_pages`, `iter_all` 자동 페이지네이션 및 `max_items` 정밀 제어
  - 204 No Content 미존재 리소스 안전 처리 (`None` 반환)
  - `enckc` CLI 명령행 도구 및 Streamlit 실시간 디버그 카탈로그 UI 구현
  - 2명의 적대적 서브에이전트(아키텍처/타입 전문가, 보안/E2E 전문가) 코드 감사 및 11개 지적사항 전원 수정
  - `feat/enckc-core-api` 브랜치에서 `main` 브랜치로 검증 후 PR 머지 완료
- **관련 파일**:
  - `src/enckc/*`
  - `tests/*`
  - `tools/debug_streamlit.py`
  - `README.md`, `enckc-api.md`, `AGENTS.md`, `SKILL.md`, `docs/*`
