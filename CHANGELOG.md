# CHANGELOG.md

## 2026-12-22 — Python 3.12 통일

- Python 기준을 3.12로 올렸다(`requires-python >=3.12`). 쓰는 앱이 모두 3.12다. CI도 3.12 하나로 돌린다. 공개 API와 해석 결과는 그대로다.

## 미배포 — 백과사전 장소 참조

시도와 시군구를 구별한다. 단독 광주·광주시는 모호하므로 경기 광주시 또는 광주광역시로 지정한다.
공개 원본은 길이와 SHA-256을 함께 검증하고 로컬 입력은 파일당 16 MiB로 제한한다.


공공데이터포털 파일 3059498·3059514를 받는 `download_reference_csvs`, 로컬 통합 인덱스
`ReferenceIndex.from_csv`와 장소 조회 결과 `PlaceMatch`를 추가했다. 지역·분류 단서로
동명 장소를 구분하며 기존 `articles.get`으로 본문을 보강할 수 있다.

## 미배포 — 형식 변경 감지

원천 응답의 형식 변경을 조용히 `None`으로 넘기지 않는다. 모델 필드의 원천 키가 응답의 모든 행에서
없으면(키 부재, 값이 빈 것과 구분) `EnckcSchemaDriftError`(`EnckcParseError` 하위)를 낸다. 목록
`items` 키 부재도 빈 페이지가 아니라 같은 예외다. 메시지·속성에는 엔드포인트, 사라진 필드와 alias,
처음 보는 키만 담는다. `EnckcClient(schema_drift="warn")`로 경고만 낼 수 있다(기본 `raise`).
2026-12-02 실측 표본(`tests/data/encykorea_responses_2026-12.json`)은 현재 파서 alias와 어긋나지 않는다.

**동작 변경 — 모르는 키 무시**: 공개 응답 모델(`EnckcModel` 하위)이 `extra="forbid"`에서
`extra="ignore"`로 바뀌었다. 지금까지는 원천이 새 키를 하나만 추가해도 모든 호출이 `EnckcParseError`로
실패했다. 이제 새 키는 무시하고(상세 모델은 `raw`에 원문 보존), 아는 키가 사라지면 형식 변경 감지가
실패시키며 그 메시지에 처음 보는 키를 싣는다. 직접 `ArticleListItem(..., unknown=...)`처럼 모르는 키로
모델을 만들어 `ValidationError`를 기대하던 코드는 더 이상 실패하지 않는다.

**수정 — 작은 페이지 크기에서 순회가 잘리던 문제**: `ps`가 10 미만이면 서버가 실제로는 5건씩 주면서
`pageSize=20`과 그 기준의 `totalPage`를 돌려줘, `iter_all(page_size=5)`가 160건 중 40건만 읽고 멈췄다.
`has_next_page`는 이제 응답 `pageSize` 대신 실제로 받은 행 수와 `totalCount`로 판단한다. 요청한 페이지
크기(새 `page_size` 키워드 인자, 없으면 응답 metadata의 `ps`)를 알고 받은 행이 그보다 적으면 그 페이지가
`totalCount`에 닿았는지로 마지막을 정해, 덜 찬 마지막 페이지 뒤에 빈 페이지를 요청하지 않는다. 요청 크기를
모르는 매핑 입력에서는 덜 찬 마지막 페이지에 `True`를 돌려줄 수 있다(다음 요청이 빈 페이지). `iter_pages`는
첫 페이지부터 읽을 때 빈 페이지 또는 받은 행 누계가 `totalCount`에 닿을 때만 멈추고(덜 찬 중간 페이지에서
멈추지 않음), 중간부터 읽을 때는 요청 크기를 준 `has_next_page`로 판단한다. 범위 밖 페이지에 마지막 페이지를
다시 주는 서버에서도 같은 페이지를 두 번 내보내지 않는다.

## 미배포 — 비동기/TPS 전환

조회·디버그·페이지 순회·종료를 비동기 전용으로 통합했다. `max_rps`와 공유 `AsyncTokenBucket`을 추가하고 CLI/UI를 전환했다.

모든 주목할 만한 변경 사항은 이 파일에 기록됩니다.

형식은 [Keep a Changelog](https://keepachangelog.com/ko/1.0.0/)을 따르며,
이 프로젝트는 [Semantic Versioning](https://semver.org/lang/ko/)을 준수합니다.

## [0.1.0] - 2026-08-29

### 추가
- 한국학중앙연구원 한국민족문화대백과사전(Encykorea) OpenAPI 클라이언트 초기 릴리스
- 전체 6개 엔드포인트 구현:
  - `articles.list()`: 전체 항목 목록 조회
  - `articles.search()`: 항목 키워드 검색
  - `articles.get()`: 항목 상세 본문/각주/속성 조회 (EID)
  - `medias.list()`: 미디어 전체 목록 조회
  - `medias.search()`: 미디어 키워드 검색
  - `medias.get()`: 미디어 상세 정보 조회 (MID)
- `httpx` 기반 동기(`EnckcClient`) 및 비동기(`AsyncEnckcClient`) 클라이언트
- Pydantic v2 불변 응답 모델 (`ConfigDict(frozen=True, extra="forbid")`)
- `iter_pages`, `async_iter_pages`, `iter_all` 자동 페이지네이션 순회자
- 204 No Content 안전 처리 (`get()` 호출 시 `None` 반환)
- `enckc` CLI 명령행 도구 지원
- `examples/streamlit_debug_ui.py` 실시간 디버그 카탈로그 UI (카탈로그 파라미터 메타데이터로
  폼 자동 생성, `EnckcClient.debug_fetch()` 제네릭 라우팅, 6개 탭, fixture 저장)
- 계층적 예외(`EnckcError`, `EnckcAuthError`, `EnckcNotFoundError` 등)
- 인증키 자동 정규화 및 보안 마스킹

### 수정
- 4인 전문 리뷰어 서브에이전트의 적대적 코드 리뷰(첫 리뷰 패스)로 발견·검증된 버그 수정:
  `iter_pages()`/`async_iter_pages()`가 서버가 echo하는 `pageNo`를 신뢰해 다음 페이지를 계산하다가
  틀린 값이 오면 같은 페이지를 최대 `max_pages`번 반복 요청하며(전체 7만여 건 중 극히 일부만
  처리) 서로 다른 페이지인 것처럼 반환하던 문제(로컬에서 추적한 페이지 번호를 우선하도록 수정),
  응답 스키마 검증 실패(`pydantic.ValidationError`, 예: API가 필드를 추가하거나 HTTP 200 오류
  envelope가 온 경우)가 문서화된 `EnckcError` 계층을 우회해 처리되지 않은 예외로 새던 문제(공용
  `_validate_or_raise()` 헬퍼로 `EnckcParseError`로 통일). GitHub Actions CI(`lint`/`typecheck`/
  `test`) 추가.
