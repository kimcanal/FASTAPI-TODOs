# To-Do List (FastAPI)

계정별로 할 일을 관리하는 간단한 To-Do List 웹앱입니다. FastAPI + SQLite로 만들었고, Docker 컨테이너로 패키징해서 Jenkins로 배포합니다.

![할 일 목록 화면 (데스크톱)](docs/screenshots/todos.png)

| 로그인 | 모바일 | 릴리스 노트 |
| --- | --- | --- |
| ![로그인 화면](docs/screenshots/login.png) | ![모바일 화면](docs/screenshots/todos-mobile.png) | ![릴리스 노트 화면](docs/screenshots/release-notes.png) |

> 스크린샷은 데모 계정(`scripts/seed_demo_data.py`, `scripts/seed_demo_history.py`)으로 찍은 v11.5.0 화면입니다.

## 주요 기능

- 회원가입(학번) / 로그인 / 로그아웃 — 세션 쿠키 기반, 계정별로 할 일이 완전히 분리됩니다. 초기 비밀번호는 0000이며, 로그인 후 계정 패널에서 변경할 수 있습니다
- 할 일 추가 / 목록 조회(전체·진행중·완료 필터) / 인라인 수정 / 삭제
- 우선순위(중요/보통)·마감일 지정, 지난 마감일은 목록에서 강조 표시
- 제목·설명 검색. 목록은 "중요" 구역이 항상 위, "보통" 구역이 항상 아래로 고정되고 각 구역 안에서는 마감일이 빠른 순으로 자동 정렬됩니다
- 할 일을 모두 끝내면 축하 배너 표시 + 매일 전부 완료 시 연속 달성 스트릭 집계(`GET /stats`)
- 학번으로 친구 추가(승인 절차 없이 바로 양방향 연결), 친구의 할 일을 읽기 전용으로 보고 이모지로 반응 남기기 — 받은 반응은 본인 목록에도 읽기 전용 배지로 표시됩니다
- 캘린더 뷰 — 월별 그리드에서 내 할 일 마감일과 서강대학교 학사일정(개강/중간·기말고사/방학 등, 수동 입력된 정적 데이터)을 함께 확인
- 3D 책상 패널(three.js) — 남은 할 일은 떠 있는 메모, 끝낸 일은 쌓인 메모, 완료율은 고리로 표시. 메모를 누르면 목록의 그 항목으로 이동 (WebGL이 없으면 자동으로 숨김)
- 온보딩 BOT 친구 — 가입하면 `🤖 BOT`이 자동으로 친구가 되고, 할 일을 완료하면 BOT이 👏 반응을 남김 (`TODO_BOT=0`으로 끌 수 있음)
- 반응형 레이아웃 — 넓은 화면은 왼쪽 사이드바 + 전체 폭 본문(3D 패널 위, 목록과 열린 패널 나란히), 모바일은 한 단. 고딕체(Pretendard) 기반의 깔끔한 테마
- 모바일 화면 대응 (iOS 자동 확대 방지, 좁은 화면 레이아웃)
- 현재 버전 및 릴리스 노트 확인 (`GET /api/version`, `GET /release-notes`)
- 배포/모니터링용 헬스체크 (`GET /health`), Docker `HEALTHCHECK`로 `docker ps`에 `healthy` 표시
- 재배포해도 계정·할 일이 유지되도록 데이터를 Docker 볼륨(`/app/data`)에 저장
- 단위 테스트(라인 커버리지 99%+) + 배포 환경 API 통합 테스트 + Playwright UI 테스트까지 자동화
- SonarQube 정적분석을 Jenkins 파이프라인에 통합 (버그·취약점·코드 스멜·Security Hotspot 스캔, Quality Gate로 배포 전 자동 검증)

## 기술 스택

- **FastAPI** + **Uvicorn**
- **SQLite** — 계정(`users`)과 할 일(`todos`) 저장, WAL 모드로 다중 프로세스 동시 접근 처리
- **세션 인증** — `itsdangerous` 서명 쿠키, 비밀번호는 PBKDF2(+salt)로 해시 저장
- **pytest** + **pytest-cov** + **pytest-html** — 인증 플로우·계정 간 데이터 격리·BOT 포함 61개 단위 테스트, 라인 커버리지 99%+
- **Playwright** (`@playwright/test`) — 배포된 앱을 실제 브라우저로 조작하는 UI 테스트
- **Docker** / **Docker Compose** — `python:3.13-slim` 기반, root가 아닌 `appuser`로 실행
- **Docker Hub** — 배포 이미지 저장소 (`lucatonikroos/fastapi-app`)
- **Jenkins** — CI/CD 파이프라인, 테스트 실패 시 배포 차단, 커버리지/테스트 리포트 아티팩트 보관, 빌드 실패 시 이메일 알림
- **SonarQube** (Community Edition) — 정적분석/Quality Gate, pytest의 `coverage.xml`을 그대로 스캔
- **Grafana Loki + Alloy** — 컨테이너 stdout 액세스 로그를 수집·저장(`application="fastapi"` 라벨), LogQL로 Path별 요청 횟수 집계

## 프로젝트 구조

```
fastapi-app/
├── main.py                  # FastAPI 앱 — 인증 API, 할 일 API
├── Dockerfile               # 컨테이너 이미지 정의
├── .dockerignore            # 이미지에 넣지 않을 파일 (가상환경, DB, 비밀값 등)
├── requirements.txt         # 운영 의존성 (버전 하한 고정, 보안 패치 버전)
├── requirements-dev.txt     # 테스트 의존성 (pytest, pytest-cov, pytest-html, httpx2)
├── pyproject.toml           # pytest/coverage 설정
├── VERSION                  # 현재 버전
├── CHANGELOG.md             # 버전별 변경 이력 (Keep a Changelog 형식)
├── templates/
│   ├── index.html           # 할 일 목록 화면
│   ├── login.html           # 로그인 / 회원가입 화면
│   └── release_notes.html   # 릴리스 노트 화면
├── tests/
│   ├── test_main.py                   # 단위 테스트 (TestClient, 100% 커버리지)
│   └── test_integration_deployed.py   # 배포 환경 API 통합 테스트 (실제 HTTP, `-m integration`)
└── scripts/
    ├── seed_demo_data.py        # 발표/데모용 샘플 데이터(계정·할 일·친구·반응) 채우기
    └── seed_demo_history.py     # 데모 계정에 지난 13일치 완료 기록·스트릭 채우기 (실제 계정에는 쓰지 않음)
ui-tests/                     # Playwright UI 테스트 (배포된 앱을 브라우저로 조작)
alloy/
└── config.alloy             # Alloy가 fastapi-app 컨테이너 로그를 찾아 Loki로 push하는 설정
docker-compose.yml           # compose 배포 설정 (포트·컨테이너 이름·볼륨, SonarQube/DB/Loki/Alloy 포함)
sonar-project.properties     # SonarQube 스캔 설정 (소스·테스트 경로, 커버리지 리포트 경로)
jenkins/                     # Jenkins 배포 파이프라인 (아래 '배포' 참고)
Jenkinsfile                  # CI 파이프라인 (Install → Test → Deploy, uvicorn 직접 실행)
Report/                      # 주차별 과제 보고서 캡처
```

## 로컬에서 실행하기

```bash
cd fastapi-app
python3 -m venv myenv
source myenv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn main:app --reload
```

`http://localhost:8000` 접속 → 로그인 화면으로 이동합니다. 회원가입 후 바로 이용할 수 있습니다.

## Docker로 실행하기

```bash
docker compose up -d --build        # http://localhost:5001
docker compose ps                   # STATUS가 (healthy)면 정상
docker compose down                 # 중지 (데이터 볼륨은 유지, 지우려면 -v)
```

| 환경변수 | 기본값 | 설명 |
| --- | --- | --- |
| `HOST_PORT` | `5001` | 외부 포트 (compose) |
| `CONTAINER_NAME` | `FastApi-app` | 컨테이너 이름 — 공용 서버에서는 겹치지 않게 지정 |
| `DATA_DIR` | 앱 폴더 (Docker: `/app/data`) | `todo.db`, `.session_secret` 저장 위치 |
| `BUILD_NUMBER` | `local` | 화면 하단/`/api/version`에 표시되는 빌드 번호 (Jenkins가 전달) |
| `GIT_COMMIT` | `unknown` | 화면 하단/`/api/version`에 표시되는 커밋 (Jenkins가 전달) |
| `TODO_BOT` | `1` | `0`이면 온보딩 BOT 친구 기능을 끔 |
| `SESSION_SECRET` | 자동 생성 | 세션 쿠키 서명 키 (지정하지 않으면 `DATA_DIR/.session_secret`에 생성) |

## 테스트

```bash
cd fastapi-app
pytest -v
```

커버리지 리포트까지 생성하려면:

```bash
cd fastapi-app
pytest --cov=main --cov-report=term --cov-report=html:htmlcov \
       --html=report.html --self-contained-html --junitxml=junit.xml
```

`htmlcov/index.html`(커버리지), `report.html`(테스트 결과)이 생성됩니다. 생성 파일이라 git에는 커밋하지 않고, Jenkins가 빌드 아티팩트로 보관합니다.

### 배포 환경 통합 테스트

실제로 떠 있는 배포(팀 서버 등)에 HTTP로 직접 붙어 확인합니다:

```bash
cd fastapi-app
API_BASE_URL=http://163.239.77.76:8022 pytest -m integration \
    tests/test_integration_deployed.py -v --html=integration-report.html --self-contained-html
```

### UI 테스트 (Playwright)

```bash
cd ui-tests
npm install && npx playwright install chromium
BASE_URL=http://163.239.77.80:5001 npx playwright test
npx playwright show-report
```

자세한 시나리오는 [`ui-tests/README.md`](ui-tests/README.md) 참고.

## 버전 관리 & 릴리스

- 현재 버전은 `fastapi-app/VERSION`, 변경 이력은 `fastapi-app/CHANGELOG.md`에서 관리합니다.
- 배포마다 `vX.Y.Z` 형태의 git tag를 남기고, 제출/배포 버전은 GitHub Release로 등록합니다.
- 앱이 떠 있는 동안에는 `/api/version`(현재 버전·커밋·빌드 번호)과 `/release-notes`(변경 이력)에서 바로 확인할 수 있습니다.

## 배포 (Jenkins)

Docker 기반 배포 파이프라인 4개를 Jenkins Pipeline job으로 등록해 사용합니다. 스크립트는 `jenkins/` 폴더에 있습니다.

| 파이프라인 | 방식 | 대상 | 주소 |
| --- | --- | --- | --- |
| [`deploy-compose.groovy`](jenkins/deploy-compose.groovy) | 배포 서버에서 GitHub clone → `docker compose up --build` | 본인 서버 | http://163.239.77.80:5001 |
| [`deploy-dockerhub.groovy`](jenkins/deploy-dockerhub.groovy) | Jenkins에서 이미지 빌드 → Docker Hub push → 배포 서버에서 pull → `docker run` | 본인 서버 | http://163.239.77.80:5002 |
| [`deploy-compose-team.groovy`](jenkins/deploy-compose-team.groovy) | compose 방식 | 팀 서버 | http://163.239.77.76:8022 |
| [`deploy-dockerhub-team.groovy`](jenkins/deploy-dockerhub-team.groovy) | Docker Hub pull 방식 | 팀 서버 | http://163.239.77.76:8023 |

- 필요한 Jenkins 자격증명: `deploy-key`(배포 서버 SSH 키), `dockerhub-credentials`(Docker Hub 사용자명 + Personal Access Token)
- 필요한 플러그인: Docker Pipeline, SSH Agent, Email Extension
- 배포 서버 호스트 키는 Jenkins의 `known_hosts`에 미리 등록합니다 (`StrictHostKeyChecking=no` 사용 안 함).
- 팀 서버는 여러 명이 함께 쓰므로 컨테이너 이름·배포 폴더에 `-yunha`를 붙이고, 배정된 포트(8022/8023)만 사용합니다.
- Docker Hub 이미지 태그는 Jenkins 빌드 번호(`:N`, 팀 서버 작업은 `:team-N`)와 `:latest` — 번호 태그로 롤백할 수 있습니다.
- `deploy-compose.groovy`는 빌드 실패 시 담당자 이메일로 실패 알림(로그 첨부)을, 이후 다시 성공하면 복구 알림을 보냅니다. (Jenkins 관리 → System에서 SMTP 설정 필요)
- 4개 파이프라인 모두 Checkout 직후 Install → Test(pytest + 커버리지/HTML 리포트)를 거치고, **테스트가 통과해야만 Docker 빌드/배포로 진행**합니다. 테스트 결과(JUnit)와 리포트는 빌드 아티팩트로 보관됩니다.

저장소 루트의 `Jenkinsfile`은 이전 주차의 uvicorn 직접 배포 파이프라인(Install → Test → Deploy)입니다.
