# Changelog

이 프로젝트의 주요 변경 사항을 기록합니다.
형식은 [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/)를 따릅니다.

## [11.5.0] - 2026-12-07

### Changed

- 화면 디자인을 깔끔한 테마로 정리 — 공책 줄 배경·기울어진 메모·명조체(Gowun Batang)를 걷어내고 고딕체(Pretendard) 하나로 통일. 연회색 바탕에 흰 카드와 얇은 테두리, 강조색은 파랑 하나(추가 버튼·선택된 메뉴·체크박스·완료율 고리), 빨강은 중요·삭제·마감 경고에만 사용. 로그인·릴리스 노트 화면도 같은 톤으로 맞추고, 외부 폰트(Google Fonts) 요청을 없앰
- 가로폭 고정(720px) 레이아웃을 반응형으로 변경
  - 1024px 이상: 왼쪽 사이드바(학번·연속 달성·캘린더/친구/휴지통/통계/계정 메뉴, 맨 아래 로그아웃) + 화면 폭을 다 쓰는 본문. 열려 있는 패널의 메뉴는 선택된 상태로 표시
  - 1280px 이상: 3D 패널이 본문 맨 위 전체 폭, 그 아래 할 일 목록(왼쪽)과 열린 패널(오른쪽). 오른쪽 단은 스크롤해도 따라오고, 열린 패널이 없으면 목록이 전체 폭을 씀. 추가 폼은 한 줄
  - 그보다 좁은 화면(모바일): 기존처럼 상단 버튼 줄 + 3D → 목록 → 패널 순서의 한 단
- 마감 알림을 기울어진 메모 대신 연한 빨간 알림 박스로 표시
- 3D 패널 메모지·조명 색을 새 테마에 맞추고, 좁은 폭에서도 완료율 고리가 잘리지 않게 카메라 거리 조정
- 패널을 열 때 이미 화면에 보이면 스크롤하지 않음 (`block: "nearest"`)

## [11.4.0] - 2026-12-06

### Added

- 3D 책상 패널(three.js) — 목록 위에 남은 할 일은 떠 있는 메모(중요는 압정 표시), 끝낸 일은 오른쪽에 쌓인 메모, 왼쪽 고리는 완료율로 보여줌. 체크하면 메모가 더미로 날아가고 고리가 차오름. 메모를 누르면 목록의 그 항목으로 스크롤하고 잠깐 강조. 마우스 위치에 따라 시점이 살짝 움직임
- 온보딩 BOT 친구 — 가입하면 `🤖 BOT`이 자동으로 친구가 되어 친구 목록·친구 할 일 보기·이모지 반응을 바로 써볼 수 있음. 내 할 일을 완료하면 BOT이 👏 반응을 남기고, 완료를 취소하면 거둬들임. BOT 아이디는 숫자가 아니라 회원가입·로그인·학번 검색으로 접근 불가. 이 기능 이전 가입자도 서버 시작 시 한 번 연결하고(`bot_links` 테이블에 기록), BOT을 친구에서 지우면 재시작해도 다시 붙지 않음. `TODO_BOT=0` 환경변수로 끌 수 있음
- `scripts/seed_demo_history.py` — 데모 계정에 지난 13일치 완료 기록·스트릭을 채우는 발표·캡처용 스크립트 (오늘 기록과 이미 있는 날은 건드리지 않음, 실제 사용자 계정에는 쓰지 않음)
- WebGL이 없거나 three.js(CDN)를 못 불러오면 패널을 숨기고 목록만 표시, `prefers-reduced-motion`이면 애니메이션 없이 바로 이동

### Changed

- 카드 그림자·둥근 모서리, 상단 버튼 알약 모양, 항목 hover 강조, 체크박스 색 등 UI 다듬기
- 입력칸 안내 문구를 학번 예시에서 할 일 예시로 변경

### Fixed

- 날짜·반응 배지가 `li span` 최소 폭(8rem) 때문에 입력칸처럼 길게 늘어나 보이던 문제
- 친구 할 일의 반응 바에서 마지막 👏 버튼이 삭제 버튼 스타일(빨간 테두리)로 보이던 문제
- 캘린더·친구·휴지통·통계·계정 패널이 목록 아래 화면 밖에서 열려 버튼이 안 눌린 것처럼 보이던 문제 — 열릴 때 그 패널로 스크롤

## [11.3.0] - 2026-11-30

### Fixed

- `tests/test_integration_deployed.py`가 v10.0.0 학번 인증 개편 전 상태로 남아있어서(패턴에 안 맞는 아이디, 더는 없는 `password` 필드, `/auth/me`·`/todos` 응답 모양 변경 미반영) 실제로 실행하면 전부 실패하던 문제 — 기본 CI에서 `-m not integration`으로 늘 제외돼서 지금까지 드러나지 않았음. 로그인(기본 비밀번호 `0000`)까지 검증하는 테스트를 추가하고, 로컬에 띄운 인스턴스를 상대로 7개 전부 통과 확인

## [11.2.0] - 2026-11-30

### Added

- 마감 임박/지난 할 일 알림 — 목록 상단에 책상에 붙여둔 메모 한 장처럼(살짝 기울어진 각도 + 압정 자국) "마감 지난 일이 N개 있어요" 식으로 자연스러운 문장으로 안내 (완료 처리한 항목은 제외)
- 완료율 통계(`통계` 버튼) — 최근 14일간 하루 완료율을 막대그래프 대신 도장 한 줄로 표현. 진하게·크게 찍힐수록 그날 완료율이 높았다는 뜻이고, 그 날 할 일 자체가 없었던 날은 점선 테두리의 빈 동그라미로 구분. `/stats` 응답에 `history` 배열 추가, 새 `completion_history` 테이블에 사용자별 일별 완료 개수를 기록

## [11.1.0] - 2026-11-30

### Fixed

- 연속 달성 스트릭(`GET /stats`) 계산이 휴지통으로 보낸(소프트 삭제) 할 일까지 포함하던 결함 수정 — 미완료 할 일을 완료 대신 삭제만 해도 화면상 남은 할 일은 전부 완료인데 스트릭은 0으로 고정되던 문제. `deleted_at IS NULL` 조건을 빠뜨린 게 원인이었음

## [11.0.0] - 2026-11-25

### Added

- 캘린더 뷰 추가 — 월별 그리드로 내 할 일(마감일 기준)과 서강대학교 학사일정을 함께 확인. 날짜 칸은 모바일 폭에서도 깨지지 않게 점(●)으로만 표시하고(검정=할 일, 적갈색=학사일정), 날짜를 누르면 아래 "일정" 패널에 그날의 할 일/학사일정을 전부 보여줌(구글 캘린더 모바일과 같은 그리드+아젠다 구조)
- 학사일정은 서강대학교 공식 학사일정 페이지 내용을 수동으로 입력(개강/수강변경/중간고사/기말고사/방학 등, 1·2학기) — 외부 로그인·API 연동 없이 정적 데이터로만 구성
- Sogang 계정으로 Cyber Campus/SAINT에 로그인해서 공지·성적을 가져오는 방안도 검토했으나, 실제 학교 계정 비밀번호를 이 앱(숙제 프로젝트)에 입력받아야 하는 구조라 보안/약관 리스크가 커서 보류 — 캘린더+정적 학사일정으로 그 수요를 대체

### Fixed

- `#user-bar` 버튼이 5개로 늘면서 좁은 화면에서 버튼 글자가 단어 중간에서 줄바꿈되던 문제 — `flex-wrap`을 버튼 묶음 전체에 적용하고 버튼 텍스트에 `white-space: nowrap`을 줘서 버튼 단위로 줄바꿈되게 수정

## [10.0.0] - 2026-11-23

### Changed

- 회원가입 방식을 학번 기반으로 전환 — 아이디는 숫자만(학번), 비밀번호도 숫자만 받도록 변경. 회원가입 시 비밀번호 입력란이 사라지고 초기 비밀번호 `0000`이 자동 설정됨(`POST /auth/register`가 username만 받음)
- 비밀번호 변경 기능 추가 — 로그인 후 "계정" 패널에서 현재 비밀번호 확인 후 변경(`POST /auth/password`)
- `index.html`에 "계정" 패널 추가, 친구 패널 토글 버튼이 (열기만 되던 것에서) 열고 닫을 수 있게 수정
- 테스트 5개 추가(학번 아닌 아이디 거부, 비밀번호 변경 성공/실패/비로그인/숫자 아님 거부) — 47개 → 52개
- README의 "👑 중요 / 💌 일반" 등 리디자인 전 이모지 라벨이 남아있던 부분 정리
- 친구 추가 방식을 친구 코드 대신 **학번으로 직접 추가**하는 방식으로 단순화 — 아이디가 이미 학번이라 별도 코드 체계가 불필요해짐. `friend_code` 컬럼/발급 로직 전부 제거, `POST /friends`가 `username`을 받음
- 데모/발표용 샘플 데이터 스크립트 추가(`scripts/seed_demo_data.py`) — 데모 계정 2개를 만들어 할 일과 친구 연결, 반응까지 미리 채워 넣어서 빈 화면이 아니라 실제 데이터가 있는 상태로 보여줄 수 있음
- 할 일 목록(본 목록/휴지통/친구 목록 전부)에서 "우선순위 제목 — 설명"처럼 한 문자열로 이어붙이던 표시 방식을 걷어내고, 제목/설명을 각각 별도 요소로 렌더링(설명은 있을 때만 아래 줄에 작게). 우선순위는 Todoist/TickTick류 할 일 앱에서 흔히 쓰는 "행 왼쪽 색상 띠"로 표시 — 매 줄에 "보통"을 반복해서 적지 않고, 중요 항목만 왼쪽 적갈색 띠로 한눈에 스캔 가능
- 할 일 설명 텍스트의 색을 저대비 회색(`--muted`, 명암비 약 4.7:1로 기준치 턱걸이)에서 본문과 같은 잉크색 + 투명도로 교체(명암비 약 6.6:1) — 읽기 불편하다는 피드백 반영
- 할 일 추가 폼의 마감일 기본값을 오늘 날짜로 미리 채워둠 (추가할 때마다 직접 고를 필요 없이, 다른 날짜가 필요할 때만 바꾸면 됨)
- "정렬" 드롭다운(기본/마감일순/우선순위순)을 없애고, 본 목록과 친구 목록을 **"중요" 구역이 항상 위 / "보통" 구역이 항상 아래**로 고정 — 각 구역 안에서는 마감일이 빠른 순으로 자동 정렬(마감일 없는 항목은 맨 뒤), 해당 우선순위 항목이 하나도 없으면 그 구역 자체를 숨김
- **내 할 일에도 친구가 남긴 반응이 보이게 수정** — 지금까지는 친구가 내 할 일에 반응을 남겨도 정작 나는 확인할 방법이 없었음(`GET /todos`가 반응 정보를 아예 내려주지 않았음). `TodoItemWithReactions`를 추가해 내 목록 조회 시 반응 집계(`reaction_counts`)를 같이 내려주고, 본 목록에 읽기 전용 배지로 표시. 테스트 1개 추가 — 52개 → 53개

### Fixed

- 비밀번호 변경 실패(현재 비밀번호 틀림)를 401로 응답하던 것을 400으로 수정 — 프런트의 공용 `api()` 헬퍼가 401을 전부 "세션 만료"로 간주해 `/login`으로 강제 이동시키는 바람에, 단순히 비밀번호를 잘못 입력한 것뿐인데 로그인 화면으로 튕겨나가던 문제

## [9.0.0] - 2026-11-23

### Added

- 친구 추가 — 각 계정에 6자리 친구 코드가 발급되고(`GET /auth/me`), 코드를 입력하면 요청/수락 절차 없이 바로 양방향으로 연결(`POST /friends`). 친구 목록 조회(`GET /friends`), 삭제(`DELETE /friends/{id}`)
- 친구의 할 일 읽기 전용 조회(`GET /friends/{id}/todos`, 친구가 아니면 403) + 이모지 반응 토글(`POST /todos/{id}/reactions`, 본인 할 일에는 반응 불가, 같은 이모지를 다시 누르면 취소)
- `index.html`에 친구 패널(내 코드 표시, 코드로 추가, 친구 목록, 친구 할 일 + 반응 UI) 추가
- 테스트 8개 추가(친구 추가/삭제/양방향 연결, 반응 토글, 비친구 접근 차단, 본인 글 반응 차단, 잘못된 이모지 검증) — 39개 → 47개

### Changed

- 전체 UI를 "공주" 콘셉트(핑크·라벤더 그라데이션, Jua 폰트, 커스텀 커서)에서 괘선지/장부(ledger) 콘셉트로 전면 교체 — 세이지톤 괘선 배경, Gowun Batang(제목)+Pretendard(본문), 그림자 없는 각진 버튼. 중요·초과 항목은 적갈색, 완료는 짙은 초록으로 표시
- 커스텀 커서, 왕관·하트·폭죽 등 장식용 이모지 제거 (반응 이모지 6종은 기능이라 유지)
- `#undo-toast`가 `hidden` 속성에도 불구하고 항상 `display: flex`로 렌더링되던 기존 버그 수정 — 핑크 배경에서는 눈에 안 띄었지만 새 배색에서 빈 상자로 드러나 발견
- `docs/screenshots/*.png` 새 디자인으로 갱신
- 레이아웃을 고정폭 breakpoint 방식 대신 `clamp()`/`min()` 기반 유동폭으로 전환 — 화면 너비에 따라 매끄럽게 늘어나고 줄어들며, 가로모드처럼 세로 공간이 좁을 때는 위아래 여백도 별도로 줄어듦(`@media (max-height: 480px)`)

## [8.0.0] - 2026-11-14

### Added

- 로그 저장소 **Loki**(`grafana/loki:3.7.9`)와 로그 수집기 **Grafana Alloy**(`grafana/alloy:v1.21.3`)를 `docker-compose.yml`에 추가 — Alloy가 Docker 소켓으로 `fastapi-app` 컨테이너의 stdout 로그를 tail해 Loki로 push (`alloy/config.alloy`). Promtail은 2026-03-02 EOL이라 대신 Alloy 사용
- `main.py`에 액세스 로그 미들웨어 추가 — 요청마다 `IP - "METHOD PATH HTTP/1.1" 상태코드 응답시간` 형식으로 stdout에 기록하고, 중복 집계를 막기 위해 uvicorn 기본 액세스 로그는 비활성화
- Grafana에 Loki 데이터소스 + Path별 요청 횟수 집계 대시보드(LogQL `pattern`/`count_over_time`) 추가

### Changed

- Loki(3100)·Alloy(12345)도 기존 Prometheus/Grafana와 동일하게 `127.0.0.1`에만 바인딩 (둘 다 인증 기능이 없음)

## [7.0.0] - 2026-11-04

### Added

- JMeter 부하 테스트를 `docker-compose.yml`에 추가 (`jmeter` 서비스) — 회원가입으로 세션을 만든 뒤 `/health`, `/todos`(조회·생성)를 호출하는 테스트 플랜(`jmeter/fastapi_test_plan.jmx`), 사용자 10명·10초 램프업. 이미지는 Jenkins가 미리 빌드해 Docker Hub(`lucatonikroos/jmeter-fastapi-todos`)로 올려두고, 각 서버는 pull만 한다 (archive.apache.org 다운로드가 느리거나 막히는 네트워크 대응)
- InfluxDB(1.8)를 추가해 JMeter 백엔드 리스너(`InfluxdbBackendListenerClient`)가 테스트 중 실시간으로 메트릭을 적재하도록 구성, Grafana에 InfluxDB 데이터소스 + JMeter 전용 대시보드(grafana.com ID 5496) 연결
- 할 일 CSV 내보내기/가져오기 추가 — `GET /todos/export`로 본인 할 일을 CSV로 내려받고, `POST /todos/import`로 CSV 파일을 업로드해 일괄 추가 (기존 항목은 그대로 둠, 유효하지 않은 행은 건너뛰고 개수 안내)

### Changed

- 이미지 버전 고정/갱신: `prom/prometheus:v3.15.1`, `grafana/grafana:13.3.0`
- SonarQube/Prometheus/Grafana 포트를 `127.0.0.1`에만 바인딩 (기존엔 전체 공개) — 접속은 SSH 터널 또는 Tailscale로. node-exporter/cadvisor는 원래부터 외부 미공개
- Grafana 관리자 비밀번호를 `.env`(git 미포함) 참조로 전환, 회원가입/익명 접근 비활성화(`GF_USERS_ALLOW_SIGN_UP`, `GF_AUTH_ANONYMOUS_ENABLED`)
- 모든 서비스를 전용 네트워크(`loadtest-net`)로 묶음 — JMeter가 내부 네트워크로 앱/InfluxDB에 접근
- Jenkins 파이프라인에 JMeter 결과 대기/수집 단계 추가, SonarQube 분석 단계는 (아래 Fixed 참고) 맨 뒤로 옮기고 실패해도 빌드를 막지 않게 변경

### Fixed

- SonarQube 버전을 `26.10.0-community`로 고정하려다 배포가 깨짐 — 실제 저장된 데이터는 v9.9.8이었는데 SonarQube는 LTS를 건너뛰고 업그레이드할 수 없어("upgrade to the 24.12 version first" 등) 기동 자체가 실패했다. `lts-community`(9.9.x, 기존과 동일 버전)로 되돌려 복구. **9.9 → 최신 LTS까지 단계별 업그레이드는 다음 주차 이후 과제로 남김**
- Jenkins가 발행하는 JMeter HTML 리포트가 빈 화면으로 보이던 문제 수정 — 기본 `DirectoryBrowserSupport.CSP`가 리포트의 스크립트 실행 자체를 막고 있었음. `sandbox allow-scripts allow-same-origin` + `connect-src 'self'`를 포함한 CSP로 교체

## [6.0.0] - 2026-10-28

### Added

- Prometheus/Grafana/Node Exporter/cAdvisor 모니터링 스택을 `docker-compose.yml`에 추가 — 애플리케이션 메트릭(`/metrics`, `prometheus-fastapi-instrumentator`)과 시스템/컨테이너 메트릭(CPU·메모리·디스크·네트워크)을 수집해 Grafana 대시보드로 시각화
- Prometheus는 서버 자신에게만 공개(`127.0.0.1:7070`), node-exporter/cadvisor는 외부 포트 없이 내부 네트워크로만 수집하도록 구성, Grafana는 비밀번호 정책(`GF_AUTH_BASIC_PASSWORD_POLICY`) 적용
- 할 일 삭제를 **휴지통** 방식으로 변경 — 삭제는 소프트 삭제(`deleted_at`)로 처리되어 7일간 보관되며, `GET /todos/trash`로 목록 확인 후 `POST /todos/{id}/restore`로 복원 가능 (7일이 지나면 서버 기동 시 자동으로 완전히 삭제됨)
- 화면에 "🗑 휴지통" 패널 추가 — 삭제 직후 5초간 뜨는 "실행취소" 토스트와, 언제든 열어서 보관 중인 항목을 확인·복원할 수 있는 휴지통 버튼 모두 제공
- 복원된 할 일은 완료 여부와 관계없이 항상 **미완료 상태**로 돌아옴

### Changed

- 이미지 버전 고정: `prom/prometheus:v3.15.0`, `grafana/grafana:13.2.4`(2026-10-13 보안 패치), `prom/node-exporter:v1.12.1`, `ghcr.io/google/cadvisor:v0.60.6`

## [5.0.0] - 2026-10-08

### Added

- SonarQube 정적분석을 CI에 통합 (`docker-compose.yml`에 `sonarqube`/`sonar-db` 서비스, `sonar-project.properties`, Jenkins 파이프라인에 `SonarQube Analysis`/`Quality Gate` 스테이지) — pytest 커버리지(`coverage.xml`)를 그대로 재사용해 스캔
- 할 일에 우선순위(`priority`: 👑 중요 / 💌 일반)와 마감일(`due_date`) 필드 추가, 지난 마감일은 목록에서 빨간 뱃지로 강조
- 할 일 목록 검색(제목·설명)과 정렬(마감일순/우선순위순) 추가
- 할 일을 모두 끝내면 축하 배너가 뜨고, 매일 전부 완료하면 연속 달성 스트릭을 집계해 보여주는 `GET /stats` API 추가
- 핑크·골드 톤의 "투두 프린세스" 테마로 전체 화면(로그인/목록/릴리스노트) 리디자인 — 커스텀 커서, 구글 폰트(Jua) 적용

### Changed

- `todos` 테이블에 `priority`/`due_date` 컬럼 추가, 기존 DB(볼륨)도 자동 마이그레이션되도록 처리

## [4.0.0] - 2026-10-02

### Added

- `pyproject.toml`에 pytest/coverage 설정 추가 (`pythonpath`로 `conftest.py`의 `sys.path` 조작 대체)
- 테스트를 13개 → **23개**로 확장, `main.py` 라인 커버리지 **100%** 달성 (`pytest-cov`)
- `pytest-html`/`pytest-cov` HTML 리포트를 Jenkins Docker 배포 파이프라인 4종(`jenkins/*.groovy`) 모두에 연결 — **테스트를 통과해야만 Docker 빌드/배포 단계로 진행**, JUnit 결과와 커버리지 리포트를 빌드 아티팩트로 보관
- 배포된 실제 환경(팀 서버)에 직접 HTTP로 붙어 검증하는 통합 테스트 추가 (`tests/test_integration_deployed.py`, `pytest -m integration`)
- Playwright 기반 UI 테스트 추가 (`ui-tests/`) — 배포된 앱을 헤드리스 브라우저로 조작해 로그인/가입/CRUD/인라인수정/삭제/로그아웃/릴리스노트 8개 시나리오 검증, HTML 리포트 생성

### Fixed

- `sqlite3.Connection`을 `with get_db() as conn:`으로만 써서 커넥션이 닫히지 않던 리소스 누수(ResourceWarning) 수정

### Changed

- 의존성 버전을 보안 패치가 적용된 하한선으로 고정: `fastapi>=0.142.0`, `starlette>=1.7.0`(CVE-2026-48710), `uvicorn[standard]>=0.54.0`, `pytest>=9.0.3`(CVE-2025-71176)
- 테스트 클라이언트를 `httpx`에서 `httpx2`로 교체 (Starlette TestClient 권장 사항)
- 사용하지 않는 `jinja2` 의존성 제거

## [3.0.0] - 2026-09-25

### Added

- Docker 배포 지원: `Dockerfile`(root가 아닌 `appuser`로 실행), `.dockerignore`, `docker-compose.yml`
- Jenkins 배포 파이프라인 2종 — GitHub clone 후 `docker compose` 배포 / DockerHub push 후 `docker pull` 배포 (본인 서버·팀 서버)
- 컨테이너 헬스체크(`HEALTHCHECK`, `/health`) — `docker ps`에 `healthy` 표시
- Jenkins 빌드 실패 시 이메일 알림, 복구 시 복구 알림

### Changed

- **[BREAKING]** DB(`todo.db`)와 세션 키(`.session_secret`)를 `DATA_DIR` 환경변수 경로에 저장 (기본값은 기존과 같은 앱 폴더, Docker에서는 `/app/data` 볼륨). 기존 컨테이너의 데이터는 새 볼륨으로 옮겨지지 않음
- 의존성 버전 고정 (`requirements.txt`, `requirements-dev.txt`)
- compose 배포에서도 화면 하단에 Jenkins 빌드 번호·커밋이 표시되도록 `BUILD_NUMBER`/`GIT_COMMIT` 전달
- `docker-compose.yml`의 컨테이너 이름·포트를 `CONTAINER_NAME`/`HOST_PORT`로 바꿀 수 있게 함 (공용 팀 서버에서 충돌 방지)

### Fixed

- 재배포(컨테이너 재생성)할 때마다 계정과 할 일이 모두 지워지던 문제 — Docker 볼륨으로 데이터 유지

## [2.0.0] - 2026-09-18

### Added

- 회원가입/로그인/로그아웃 (`/auth/register`, `/auth/login`, `/auth/logout`, `/auth/me`), 세션 쿠키 기반
- 할 일 데이터를 SQLite(`todo.db`)로 이전, 계정별로 완전히 분리해서 저장
- 로그인하지 않으면 `/`가 `/login` 화면으로 리다이렉트됨

### Changed

- **[BREAKING]** `/todos` API 전체가 로그인을 요구하도록 변경됨 (비로그인 요청은 401)
- 기존 `todo.json`의 데이터는 더 이상 자동으로 불러오지 않음 (파일은 참고용으로 남겨둠). 동시성 문제도 SQLite가 직접 처리하므로 수동 파일 락(`flock`) 코드를 제거함

## [1.3.0] - 2026-09-18

### Added

- `GET /health` 헬스체크 엔드포인트 추가 (배포 스크립트/모니터링용)
- 파비콘 추가로 `/favicon.ico` 404 로그 제거

### Changed

- 할 일 수정을 브라우저 `prompt()` 대신 목록에서 바로 편집하는 인라인 편집 방식으로 변경
- 모바일 화면에서 입력창이 자동 확대되던 문제 수정 (입력 폰트 16px 이상으로 조정), 좁은 화면 여백/줄바꿈 개선

### Fixed

- 여러 요청(및 여러 uvicorn 프로세스)이 동시에 `todo.json`을 읽고 덮어써서 변경 사항이 유실될 수 있던 경쟁 조건을 스레드 락 + 파일 락(`flock`)으로 방지

## [1.2.0] - 2026-09-18

### Added

- 현재 버전과 빌드 정보를 확인할 수 있는 `/api/version` API 추가
- 릴리스 노트를 볼 수 있는 `/release-notes` 페이지 추가 (이 문서를 렌더링해서 보여줍니다)
- 화면 하단 푸터에 현재 버전 및 릴리스 노트 링크 표시
- `pytest` 기반 자동 테스트와 Jenkins 파이프라인(`Jenkinsfile`) 추가

## [1.1.0] - 2026-09-17

### Added

- `GET /todos?completed=true|false` 로 진행중/완료 항목 필터링 지원

### Fixed

- 공백만 입력한 제목이 `min_length` 검사를 통과해 저장되던 결함 수정

## [1.0.0] - 2026-09-10

### Added

- 할 일 목록 CRUD API (`GET/POST/PUT/DELETE /todos`)
- 기본 웹 UI 화면
