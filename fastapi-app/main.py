import contextlib
import csv
import hashlib
import hmac
import io
import logging
import os
import secrets
import sqlite3
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, StreamingResponse
from markdown_it import MarkdownIt
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, Field, ValidationError, field_validator
from starlette.middleware.sessions import SessionMiddleware

BASE_DIR = Path(__file__).resolve().parent       # main.py 가 있는 폴더
DATA_DIR = Path(os.environ.get("DATA_DIR", BASE_DIR))   # DB·세션 키 저장 위치 (Docker에서는 볼륨 경로)
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_FILE = DATA_DIR / "todo.db"
SESSION_SECRET_FILE = DATA_DIR / ".session_secret"
INDEX_FILE = BASE_DIR / "templates" / "index.html"
LOGIN_FILE = BASE_DIR / "templates" / "login.html"
VERSION_FILE = BASE_DIR / "VERSION"
CHANGELOG_FILE = BASE_DIR / "CHANGELOG.md"
RELEASE_NOTES_TEMPLATE = BASE_DIR / "templates" / "release_notes.html"

PBKDF2_ITERATIONS = 200_000
TRASH_RETENTION_DAYS = 7                         # 휴지통 보관 기간 — 이 기간이 지나면 완전히 삭제
REACTION_EMOJI = ("👍", "❤️", "🔥", "😂", "😮", "👏")

# 온보딩용 BOT 친구 — 가입하면 자동으로 친구가 되어, 친구 목록·반응·친구 할 일 보기를 빈 화면이 아니라
# 바로 써볼 수 있게 한다. 아이디가 숫자가 아니라서 회원가입·로그인·학번 검색 어디로도 들어올 수 없다.
BOT_ENABLED = os.environ.get("TODO_BOT", "1") != "0"   # TODO_BOT=0 이면 BOT 기능 전체를 끈다
BOT_USERNAME = "BOT"
BOT_CHEER_EMOJI = "👏"                           # 내가 할 일을 끝내면 BOT이 남기는 반응
BOT_TODOS = (
    {"title": "물 2L 마시기", "description": "", "priority": "normal", "completed": 1},
    {"title": "커밋 1개 하기", "description": "작은 것도 OK", "priority": "high", "completed": 0},
    {"title": "10분 산책", "description": "", "priority": "normal", "completed": 1},
    {"title": "친구 할 일에 반응 남기기", "description": "👍 ❤️ 🔥 😂 😮 👏", "priority": "normal", "completed": 0},
)


@contextlib.contextmanager
def get_db():
    # sqlite3.Connection을 `with`로만 쓰면 커밋/롤백만 하고 커넥션은 닫히지 않는다 (ResourceWarning).
    # 여기서 직접 열고 닫아서, 호출부의 `with get_db() as conn:` 모양은 그대로 유지한다.
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")      # 여러 프로세스가 동시에 읽고 써도 sqlite가 알아서 직렬화한다
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                completed INTEGER NOT NULL DEFAULT 0,
                priority TEXT NOT NULL DEFAULT 'normal',
                due_date TEXT,
                deleted_at TEXT
            )
            """
        )
        # 기존 DB(볼륨)에 이미 todos 테이블이 있던 경우를 위한 마이그레이션
        existing_columns = {row["name"] for row in conn.execute("PRAGMA table_info(todos)")}
        if "priority" not in existing_columns:
            conn.execute("ALTER TABLE todos ADD COLUMN priority TEXT NOT NULL DEFAULT 'normal'")
        if "due_date" not in existing_columns:
            conn.execute("ALTER TABLE todos ADD COLUMN due_date TEXT")
        if "deleted_at" not in existing_columns:
            conn.execute("ALTER TABLE todos ADD COLUMN deleted_at TEXT")
        # 휴지통 보관 기간이 지난 소프트 삭제 항목은 완전히 정리한다
        cutoff = (datetime.now(timezone.utc) - timedelta(days=TRASH_RETENTION_DAYS)).isoformat()
        conn.execute("DELETE FROM todos WHERE deleted_at IS NOT NULL AND deleted_at < ?", (cutoff,))
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_stats (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                last_completed_date TEXT,
                streak INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS friendships (
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                friend_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL,
                PRIMARY KEY (user_id, friend_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS todo_reactions (
                todo_id INTEGER NOT NULL REFERENCES todos(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                emoji TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (todo_id, user_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS completion_history (
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                day TEXT NOT NULL,
                completed_count INTEGER NOT NULL,
                total_count INTEGER NOT NULL,
                PRIMARY KEY (user_id, day)
            )
            """
        )
        # BOT과 한 번이라도 연결된 사용자 — 서버를 다시 켤 때마다 BOT을 지운 사람에게 다시 붙이지 않게 기록해 둔다
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bot_links (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        if not BOT_ENABLED:
            return
        bot_id = _ensure_bot(conn)
        # 이 기능 이전에 가입한 사용자도 BOT과 한 번 연결해 준다
        for row in conn.execute(
            "SELECT id FROM users WHERE id != ? AND id NOT IN (SELECT user_id FROM bot_links)", (bot_id,)
        ).fetchall():
            _link_bot(conn, row["id"], bot_id)


def _ensure_bot(conn: sqlite3.Connection) -> int:
    bot = conn.execute("SELECT id FROM users WHERE username = ?", (BOT_USERNAME,)).fetchone()
    if bot is not None:
        return bot["id"]
    # 해시 자리에 실제 해시가 아닌 값을 넣어 어떤 비밀번호로도 일치하지 않게 한다 (로그인 불가 계정)
    # 워커 여러 개가 동시에 기동해도 BOT이 하나만 생기게 OR IGNORE — 진 쪽은 이긴 쪽이 만든 BOT을 쓴다
    cur = conn.execute(
        "INSERT OR IGNORE INTO users (username, password_hash, password_salt) VALUES (?, '!', '00')", (BOT_USERNAME,)
    )
    if cur.rowcount == 0:
        return conn.execute("SELECT id FROM users WHERE username = ?", (BOT_USERNAME,)).fetchone()["id"]
    bot_id = cur.lastrowid
    for todo in BOT_TODOS:
        conn.execute(
            "INSERT INTO todos (user_id, title, description, completed, priority) VALUES (?, ?, ?, ?, ?)",
            (bot_id, todo["title"], todo["description"], todo["completed"], todo["priority"]),
        )
    return bot_id


def _bot_id(conn: sqlite3.Connection) -> int | None:
    if not BOT_ENABLED:
        return None
    row = conn.execute("SELECT id FROM users WHERE username = ?", (BOT_USERNAME,)).fetchone()
    return row["id"] if row else None


def _link_bot(conn: sqlite3.Connection, user_id: int, bot_id: int) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn.execute("INSERT OR IGNORE INTO friendships (user_id, friend_id, created_at) VALUES (?, ?, ?)", (user_id, bot_id, now))
    conn.execute("INSERT OR IGNORE INTO friendships (user_id, friend_id, created_at) VALUES (?, ?, ?)", (bot_id, user_id, now))
    conn.execute("INSERT OR IGNORE INTO bot_links (user_id) VALUES (?)", (user_id,))


init_db()


def hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return digest.hex(), salt.hex()


def verify_password(password: str, salt_hex: str, hash_hex: str) -> bool:
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), PBKDF2_ITERATIONS)
    return hmac.compare_digest(digest.hex(), hash_hex)


def _get_or_create_session_secret() -> str:
    env_secret = os.environ.get("SESSION_SECRET")
    if env_secret:
        return env_secret
    if SESSION_SECRET_FILE.exists():
        return SESSION_SECRET_FILE.read_text(encoding="utf-8").strip()
    secret = secrets.token_hex(32)
    SESSION_SECRET_FILE.write_text(secret, encoding="utf-8")
    return secret


def _detect_git_commit() -> str:
    commit = os.environ.get("GIT_COMMIT")        # Jenkins가 자동으로 채워주는 환경변수
    if commit:
        return commit[:7]
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=BASE_DIR, capture_output=True, text=True, timeout=2, check=True,
        )
        return result.stdout.strip()
    except Exception:
        return "unknown"


APP_VERSION = VERSION_FILE.read_text(encoding="utf-8").strip() if VERSION_FILE.exists() else "0.0.0"
GIT_COMMIT = _detect_git_commit()
BUILD_NUMBER = os.environ.get("BUILD_NUMBER", "local")   # Jenkins가 자동으로 채워주는 환경변수

app = FastAPI(title="To-Do List API")
app.add_middleware(SessionMiddleware, secret_key=_get_or_create_session_secret(), max_age=14 * 24 * 3600)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)

# 액세스 로그를 stdout으로 출력 (#9) — Docker가 컨테이너 로그로 저장하고 Alloy가 Loki로 전송한다
access_logger = logging.getLogger("custom.access")
access_logger.setLevel(logging.INFO)
access_logger.addHandler(logging.StreamHandler(sys.stdout))
access_logger.propagate = False                  # 상위 로거로 전파되어 두 번 찍히는 것을 방지

# uvicorn 기본 액세스 로그는 끈다 — 켜 두면 요청 1번에 로그가 2줄씩 남아 Loki 집계가 2배가 됨
logging.getLogger("uvicorn.access").disabled = True


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - start
    client = request.client.host if request.client else "-"
    # 형식: IP - "METHOD PATH HTTP/1.1" 상태코드 응답시간 → Grafana LogQL pattern이 이 형식을 파싱
    access_logger.info(
        f'{client} - "{request.method} {request.url.path} HTTP/1.1" '
        f'{response.status_code} {duration:.3f}s'
    )
    return response


class TodoIn(BaseModel):                         # 클라이언트가 보내는 데이터 (id 없음)
    title: str = Field(min_length=1, max_length=100)
    description: str = ""
    completed: bool = False
    priority: Literal["high", "normal"] = "normal"
    due_date: date | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        # [수정] "   " 처럼 공백만 있는 제목이 min_length 검사를 통과해 저장되던 결함
        stripped = value.strip()
        if not stripped:
            raise ValueError("제목은 공백만으로 이루어질 수 없습니다")
        return stripped


class TodoItem(TodoIn):                          # 서버가 돌려주는 데이터 (id 있음)
    id: int


class TrashedTodoItem(TodoItem):                 # 휴지통 목록용 — 삭제 시각 포함
    deleted_at: str


class TodoItemWithReactions(TodoItem):           # 내 할 일 목록용 — 친구가 남긴 반응 집계 포함
    reaction_counts: dict[str, int]


STUDENT_ID_PATTERN = r"^[0-9]{4,12}$"        # 아이디 = 학번 (숫자만)
NUMERIC_PASSWORD_PATTERN = r"^[0-9]{4,20}$"  # 비밀번호도 숫자만
DEFAULT_PASSWORD = "0000"                    # 회원가입 시 초기 비밀번호 — 로그인 후 변경 가능


class RegisterIn(BaseModel):                 # 회원가입은 학번만 받음 (비밀번호는 0000으로 고정)
    username: str = Field(pattern=STUDENT_ID_PATTERN)


class LoginIn(BaseModel):
    username: str = Field(pattern=STUDENT_ID_PATTERN)
    password: str = Field(pattern=NUMERIC_PASSWORD_PATTERN)


class PasswordChangeIn(BaseModel):
    old_password: str = Field(pattern=NUMERIC_PASSWORD_PATTERN)
    new_password: str = Field(pattern=NUMERIC_PASSWORD_PATTERN)


class AddFriendIn(BaseModel):                    # 학번으로 친구 추가
    username: str = Field(pattern=STUDENT_ID_PATTERN)


class FriendOut(BaseModel):
    id: int
    username: str


class FriendTodoItem(TodoItem):                  # 친구 할 일 목록용 — 이모지 반응 포함
    reaction_counts: dict[str, int]
    my_reaction: str | None


class ReactionIn(BaseModel):
    emoji: Literal["👍", "❤️", "🔥", "😂", "😮", "👏"]


def get_current_user(request: Request) -> sqlite3.Row:
    user_id = request.session.get("user_id")
    if user_id is None:
        raise HTTPException(401, "로그인이 필요합니다")
    with get_db() as conn:
        user = conn.execute("SELECT id, username FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        request.session.clear()
        raise HTTPException(401, "로그인이 필요합니다")
    return user


def _row_to_todo(row: sqlite3.Row) -> TodoItem:
    return TodoItem(
        id=row["id"],
        title=row["title"],
        description=row["description"],
        completed=bool(row["completed"]),
        priority=row["priority"],
        due_date=row["due_date"],
    )


def _reaction_counts_by_todo(conn: sqlite3.Connection, todo_ids: list[int]) -> dict[int, dict[str, int]]:
    counts: dict[int, dict[str, int]] = {todo_id: {} for todo_id in todo_ids}
    if not todo_ids:
        return counts
    placeholders = ",".join("?" * len(todo_ids))
    rows = conn.execute(
        f"SELECT todo_id, emoji, COUNT(*) AS cnt FROM todo_reactions "
        f"WHERE todo_id IN ({placeholders}) GROUP BY todo_id, emoji",
        todo_ids,
    ).fetchall()
    for row in rows:
        counts[row["todo_id"]][row["emoji"]] = row["cnt"]
    return counts


def _recompute_streak(conn: sqlite3.Connection, user_id: int) -> int:
    # 오늘 할 일을 전부 끝냈으면 스트릭 +1 (단, 하루 한 번만), 하루 이상 비면 스트릭은 끊긴다
    # 휴지통으로 보낸(소프트 삭제) 할 일은 더 이상 존재하지 않는 것으로 취급 — 포함시키면 완료 대신
    # 삭제한 할 일 때문에 스트릭이 영영 0에 고정되는 결함이 있었다
    todos = conn.execute(
        "SELECT completed FROM todos WHERE user_id = ? AND deleted_at IS NULL", (user_id,)
    ).fetchall()
    total_count = len(todos)
    completed_count = sum(1 for row in todos if row["completed"])
    all_done_today = total_count > 0 and completed_count == total_count

    today_str = date.today().isoformat()
    conn.execute(
        """
        INSERT INTO completion_history (user_id, day, completed_count, total_count) VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id, day) DO UPDATE SET
            completed_count = excluded.completed_count, total_count = excluded.total_count
        """,
        (user_id, today_str, completed_count, total_count),
    )

    stats = conn.execute(
        "SELECT last_completed_date, streak FROM user_stats WHERE user_id = ?", (user_id,)
    ).fetchone()
    today = date.today()
    last_date = date.fromisoformat(stats["last_completed_date"]) if stats and stats["last_completed_date"] else None
    streak = stats["streak"] if stats else 0

    if all_done_today and last_date != today:
        if last_date == today - timedelta(days=1):
            streak += 1
        else:
            streak = 1
        last_date = today
    elif not all_done_today and last_date is not None and last_date < today - timedelta(days=1):
        streak = 0

    conn.execute(
        """
        INSERT INTO user_stats (user_id, last_completed_date, streak) VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET last_completed_date = excluded.last_completed_date, streak = excluded.streak
        """,
        (user_id, last_date.isoformat() if last_date else None, streak),
    )
    return streak


HISTORY_DAYS = 14   # 완료율 그래프에 보여줄 최근 일수


def _completion_history(conn: sqlite3.Connection, user_id: int, days: int = HISTORY_DAYS) -> list[dict]:
    rows = conn.execute(
        "SELECT day, completed_count, total_count FROM completion_history WHERE user_id = ?", (user_id,)
    ).fetchall()
    by_day = {row["day"]: (row["completed_count"], row["total_count"]) for row in rows}
    today = date.today()
    history = []
    for offset in range(days - 1, -1, -1):
        day = (today - timedelta(days=offset)).isoformat()
        completed_count, total_count = by_day.get(day, (0, 0))
        history.append({
            "date": day,
            "completed_count": completed_count,
            "total_count": total_count,
            # 그 날 할 일이 하나도 없었으면(앱을 안 쓴 날) 비율 대신 null — 프런트에서 "데이터 없음"으로 구분
            "rate": (completed_count / total_count) if total_count else None,
        })
    return history


@app.post("/auth/register", status_code=201)     # 회원가입 — 초기 비밀번호 0000, 성공 시 바로 로그인 처리
def register(payload: RegisterIn, request: Request) -> dict:
    password_hash, password_salt = hash_password(DEFAULT_PASSWORD)
    with get_db() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, password_salt) VALUES (?, ?, ?)",
                (payload.username, password_hash, password_salt),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "이미 등록된 학번입니다")
        user_id = cur.lastrowid
        bot_id = _bot_id(conn)
        if bot_id is not None:
            _link_bot(conn, user_id, bot_id)
    request.session["user_id"] = user_id
    return {"username": payload.username}


@app.post("/auth/login")                         # 로그인
def login(payload: LoginIn, request: Request) -> dict:
    with get_db() as conn:
        user = conn.execute(
            "SELECT id, username, password_hash, password_salt FROM users WHERE username = ?",
            (payload.username,),
        ).fetchone()
    if user is None or not verify_password(payload.password, user["password_salt"], user["password_hash"]):
        raise HTTPException(401, "학번 또는 비밀번호가 올바르지 않습니다")
    request.session["user_id"] = user["id"]
    return {"username": user["username"]}


@app.post("/auth/logout")                        # 로그아웃
def logout(request: Request) -> dict:
    request.session.clear()
    return {"ok": True}


@app.post("/auth/password")                      # 비밀번호 변경 — 현재 비밀번호 확인 후 변경
def change_password(payload: PasswordChangeIn, user: sqlite3.Row = Depends(get_current_user)) -> dict:
    with get_db() as conn:
        row = conn.execute(
            "SELECT password_hash, password_salt FROM users WHERE id = ?", (user["id"],)
        ).fetchone()
        if not verify_password(payload.old_password, row["password_salt"], row["password_hash"]):
            # 401이 아니라 400 — 이미 로그인된 상태라 "재인증 필요"가 아니라 "입력값이 틀림".
            # 프런트의 공용 api() 헬퍼는 401을 전부 세션 만료로 간주해 /login으로 보내버린다.
            raise HTTPException(400, "현재 비밀번호가 올바르지 않습니다")
        new_hash, new_salt = hash_password(payload.new_password)
        conn.execute(
            "UPDATE users SET password_hash = ?, password_salt = ? WHERE id = ?",
            (new_hash, new_salt, user["id"]),
        )
    return {"ok": True}


@app.get("/auth/me")                             # 현재 로그인한 사용자 확인
def me(user: sqlite3.Row = Depends(get_current_user)) -> dict:
    return {"id": user["id"], "username": user["username"]}


@app.get("/todos")                               # 목록 조회 (completed/검색/정렬 가능, 본인 것만)
def get_todos(
    completed: bool | None = None,
    q: str | None = None,
    sort: Literal["due_date", "priority"] | None = None,
    user: sqlite3.Row = Depends(get_current_user),
) -> list[TodoItemWithReactions]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, title, description, completed, priority, due_date FROM todos "
            "WHERE user_id = ? AND deleted_at IS NULL ORDER BY id",
            (user["id"],),
        ).fetchall()
        reaction_counts = _reaction_counts_by_todo(conn, [row["id"] for row in rows])
    todos = [
        TodoItemWithReactions(**_row_to_todo(row).model_dump(), reaction_counts=reaction_counts[row["id"]])
        for row in rows
    ]
    if completed is not None:
        todos = [t for t in todos if t.completed == completed]
    needle = q.strip().lower() if q else ""
    if needle:
        todos = [t for t in todos if needle in t.title.lower() or needle in t.description.lower()]
    if sort == "due_date":
        todos.sort(key=lambda t: (t.due_date is None, t.due_date))
    elif sort == "priority":
        order = {"high": 0, "normal": 1}
        todos.sort(key=lambda t: order[t.priority])
    return todos


@app.get("/todos/trash")                         # 휴지통 조회 (본인 것만, 삭제 최신순)
def get_trash(user: sqlite3.Row = Depends(get_current_user)) -> list[TrashedTodoItem]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, title, description, completed, priority, due_date, deleted_at FROM todos "
            "WHERE user_id = ? AND deleted_at IS NOT NULL ORDER BY deleted_at DESC",
            (user["id"],),
        ).fetchall()
    return [
        TrashedTodoItem(**_row_to_todo(row).model_dump(), deleted_at=row["deleted_at"])
        for row in rows
    ]


CSV_FIELDS = ["title", "description", "completed", "priority", "due_date"]


@app.get("/todos/export")                        # CSV로 내보내기 — 본인 것만, 휴지통 제외
def export_todos(user: sqlite3.Row = Depends(get_current_user)) -> StreamingResponse:
    todos = get_todos(user=user)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDS)
    writer.writeheader()
    for todo in todos:
        writer.writerow({
            "title": todo.title,
            "description": todo.description,
            "completed": "true" if todo.completed else "false",
            "priority": todo.priority,
            "due_date": todo.due_date.isoformat() if todo.due_date else "",
        })
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=todos.csv"},
    )


@app.post("/todos/import", status_code=201)      # CSV 가져오기 — 유효한 행만 추가, 기존 항목은 그대로 둠
async def import_todos(file: UploadFile = File(...), user: sqlite3.Row = Depends(get_current_user)) -> dict:
    content = (await file.read()).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))
    added = 0
    skipped = 0
    with get_db() as conn:
        for row in reader:
            completed_raw = str(row.get("completed") or "").strip().lower()
            due_date_raw = (row.get("due_date") or "").strip()
            try:
                payload = TodoIn(
                    title=row.get("title") or "",
                    description=row.get("description") or "",
                    completed=completed_raw in ("1", "true", "yes"),
                    priority=(row.get("priority") or "normal").strip().lower(),
                    due_date=due_date_raw or None,
                )
            except ValidationError:
                skipped += 1
                continue
            conn.execute(
                "INSERT INTO todos (user_id, title, description, completed, priority, due_date) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    user["id"], payload.title, payload.description, int(payload.completed),
                    payload.priority, payload.due_date.isoformat() if payload.due_date else None,
                ),
            )
            added += 1
    return {"added": added, "skipped": skipped}


@app.get("/stats")                               # 연속 완료 스트릭 + 최근 완료율 추이 조회 (본인 것만)
def get_stats(user: sqlite3.Row = Depends(get_current_user)) -> dict:
    with get_db() as conn:
        streak = _recompute_streak(conn, user["id"])
        history = _completion_history(conn, user["id"])
    return {"streak": streak, "history": history}


@app.get("/friends")                             # 친구 목록 조회
def list_friends(user: sqlite3.Row = Depends(get_current_user)) -> list[FriendOut]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT u.id, u.username FROM friendships f JOIN users u ON u.id = f.friend_id "
            "WHERE f.user_id = ? ORDER BY u.username",
            (user["id"],),
        ).fetchall()
    return [FriendOut(id=row["id"], username=row["username"]) for row in rows]


@app.post("/friends", status_code=201)           # 학번으로 추가 — 요청/수락 없이 바로 양방향 연결
def add_friend(payload: AddFriendIn, user: sqlite3.Row = Depends(get_current_user)) -> FriendOut:
    with get_db() as conn:
        friend = conn.execute("SELECT id, username FROM users WHERE username = ?", (payload.username,)).fetchone()
        if friend is None:
            raise HTTPException(404, "해당 학번을 찾을 수 없습니다")
        if friend["id"] == user["id"]:
            raise HTTPException(400, "본인을 친구로 추가할 수 없습니다")
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT OR IGNORE INTO friendships (user_id, friend_id, created_at) VALUES (?, ?, ?)",
            (user["id"], friend["id"], now),
        )
        conn.execute(
            "INSERT OR IGNORE INTO friendships (user_id, friend_id, created_at) VALUES (?, ?, ?)",
            (friend["id"], user["id"], now),
        )
    return FriendOut(id=friend["id"], username=friend["username"])


@app.delete("/friends/{friend_id}", status_code=204)   # 친구 삭제 — 양방향 모두 해제
def remove_friend(friend_id: int, user: sqlite3.Row = Depends(get_current_user)) -> None:
    with get_db() as conn:
        conn.execute("DELETE FROM friendships WHERE user_id = ? AND friend_id = ?", (user["id"], friend_id))
        conn.execute("DELETE FROM friendships WHERE user_id = ? AND friend_id = ?", (friend_id, user["id"]))


@app.get("/friends/{friend_id}/todos")            # 친구의 할 일 조회 (읽기 전용, 친구가 아니면 403)
def get_friend_todos(friend_id: int, user: sqlite3.Row = Depends(get_current_user)) -> list[FriendTodoItem]:
    with get_db() as conn:
        is_friend = conn.execute(
            "SELECT 1 FROM friendships WHERE user_id = ? AND friend_id = ?", (user["id"], friend_id)
        ).fetchone()
        if is_friend is None:
            raise HTTPException(403, "친구가 아닙니다")
        todo_rows = conn.execute(
            "SELECT id, title, description, completed, priority, due_date FROM todos "
            "WHERE user_id = ? AND deleted_at IS NULL ORDER BY id",
            (friend_id,),
        ).fetchall()
        items = []
        for row in todo_rows:
            reaction_rows = conn.execute(
                "SELECT emoji, user_id FROM todo_reactions WHERE todo_id = ?", (row["id"],)
            ).fetchall()
            counts: dict[str, int] = {}
            my_reaction = None
            for reaction in reaction_rows:
                counts[reaction["emoji"]] = counts.get(reaction["emoji"], 0) + 1
                if reaction["user_id"] == user["id"]:
                    my_reaction = reaction["emoji"]
            items.append(FriendTodoItem(
                **_row_to_todo(row).model_dump(), reaction_counts=counts, my_reaction=my_reaction,
            ))
    return items


@app.post("/todos/{todo_id}/reactions")          # 친구 할 일에 이모지 반응 토글 (같은 이모지 다시 누르면 취소)
def react_to_todo(todo_id: int, payload: ReactionIn, user: sqlite3.Row = Depends(get_current_user)) -> dict:
    with get_db() as conn:
        todo = conn.execute(
            "SELECT user_id FROM todos WHERE id = ? AND deleted_at IS NULL", (todo_id,)
        ).fetchone()
        if todo is None:
            raise HTTPException(404, "할 일을 찾을 수 없습니다")
        owner_id = todo["user_id"]
        if owner_id == user["id"]:
            raise HTTPException(400, "본인 할 일에는 반응을 남길 수 없습니다")
        is_friend = conn.execute(
            "SELECT 1 FROM friendships WHERE user_id = ? AND friend_id = ?", (user["id"], owner_id)
        ).fetchone()
        if is_friend is None:
            raise HTTPException(403, "친구가 아닙니다")
        existing = conn.execute(
            "SELECT emoji FROM todo_reactions WHERE todo_id = ? AND user_id = ?", (todo_id, user["id"])
        ).fetchone()
        if existing is not None and existing["emoji"] == payload.emoji:
            conn.execute(
                "DELETE FROM todo_reactions WHERE todo_id = ? AND user_id = ?", (todo_id, user["id"])
            )
            reacted = None
        else:
            conn.execute(
                "INSERT INTO todo_reactions (todo_id, user_id, emoji, created_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(todo_id, user_id) DO UPDATE SET emoji = excluded.emoji, created_at = excluded.created_at",
                (todo_id, user["id"], payload.emoji, datetime.now(timezone.utc).isoformat()),
            )
            reacted = payload.emoji
    return {"reaction": reacted}


@app.post("/todos", status_code=201)             # 추가 — id 는 DB가 매긴다
def create_todo(payload: TodoIn, user: sqlite3.Row = Depends(get_current_user)) -> TodoItem:
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO todos (user_id, title, description, completed, priority, due_date) VALUES (?, ?, ?, ?, ?, ?)",
            (
                user["id"], payload.title, payload.description, int(payload.completed),
                payload.priority, payload.due_date.isoformat() if payload.due_date else None,
            ),
        )
        todo_id = cur.lastrowid
    return TodoItem(id=todo_id, **payload.model_dump())


@app.put("/todos/{todo_id}")                     # 수정 — 본인 소유가 아니면 404
def update_todo(todo_id: int, payload: TodoIn, user: sqlite3.Row = Depends(get_current_user)) -> TodoItem:
    with get_db() as conn:
        before = conn.execute(
            "SELECT completed FROM todos WHERE id = ? AND user_id = ? AND deleted_at IS NULL", (todo_id, user["id"])
        ).fetchone()
        cur = conn.execute(
            "UPDATE todos SET title = ?, description = ?, completed = ?, priority = ?, due_date = ? "
            "WHERE id = ? AND user_id = ? AND deleted_at IS NULL",
            (
                payload.title, payload.description, int(payload.completed), payload.priority,
                payload.due_date.isoformat() if payload.due_date else None, todo_id, user["id"],
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(404, "To-Do item not found")
        _bot_cheer(conn, user["id"], todo_id, was_completed=bool(before["completed"]), completed=payload.completed)
    return TodoItem(id=todo_id, **payload.model_dump())


def _bot_cheer(conn: sqlite3.Connection, user_id: int, todo_id: int, was_completed: bool, completed: bool) -> None:
    # BOT과 친구인 사람이 할 일을 끝내면 BOT이 👏를 남기고, 완료를 취소하면 거둬들인다
    if was_completed == completed:
        return
    bot_id = _bot_id(conn)
    if bot_id is None or conn.execute(
        "SELECT 1 FROM friendships WHERE user_id = ? AND friend_id = ?", (user_id, bot_id)
    ).fetchone() is None:
        return
    if completed:
        conn.execute(
            "INSERT OR IGNORE INTO todo_reactions (todo_id, user_id, emoji, created_at) VALUES (?, ?, ?, ?)",
            (todo_id, bot_id, BOT_CHEER_EMOJI, datetime.now(timezone.utc).isoformat()),
        )
    else:
        conn.execute(
            "DELETE FROM todo_reactions WHERE todo_id = ? AND user_id = ? AND emoji = ?",
            (todo_id, bot_id, BOT_CHEER_EMOJI),
        )


@app.delete("/todos/{todo_id}", status_code=204)  # 휴지통으로 이동(소프트 삭제) — 본인 소유가 아니면 404
def delete_todo(todo_id: int, user: sqlite3.Row = Depends(get_current_user)) -> None:
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE todos SET deleted_at = ? WHERE id = ? AND user_id = ? AND deleted_at IS NULL",
            (datetime.now(timezone.utc).isoformat(), todo_id, user["id"]),
        )
        if cur.rowcount == 0:
            raise HTTPException(404, "To-Do item not found")


@app.post("/todos/{todo_id}/restore")         # 휴지통에서 복원 — 완료 여부는 미완료로 초기화됨
def restore_todo(todo_id: int, user: sqlite3.Row = Depends(get_current_user)) -> TodoItem:
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE todos SET deleted_at = NULL, completed = 0 WHERE id = ? AND user_id = ? AND deleted_at IS NOT NULL",
            (todo_id, user["id"]),
        )
        if cur.rowcount == 0:
            raise HTTPException(404, "복원할 수 있는 삭제된 할 일을 찾을 수 없습니다")
        row = conn.execute(
            "SELECT id, title, description, completed, priority, due_date FROM todos WHERE id = ?",
            (todo_id,),
        ).fetchone()
    return _row_to_todo(row)


@app.get("/health", include_in_schema=False)     # 배포/모니터링용 헬스체크 (로그인 불필요)
def health_check() -> dict:
    return {"status": "ok"}


@app.get("/api/version")                         # 현재 버전/빌드 정보 조회 (로그인 불필요)
def get_version() -> dict:
    return {"version": APP_VERSION, "commit": GIT_COMMIT, "build": BUILD_NUMBER}


@app.get("/release-notes", include_in_schema=False)  # 릴리스 노트 화면 (로그인 불필요)
def read_release_notes() -> HTMLResponse:
    changelog_md = (
        CHANGELOG_FILE.read_text(encoding="utf-8")
        if CHANGELOG_FILE.exists()
        else "# Changelog\n\n(작성된 릴리스 노트가 없습니다.)"
    )
    content_html = MarkdownIt().render(changelog_md)
    page = RELEASE_NOTES_TEMPLATE.read_text(encoding="utf-8").replace("<!--CONTENT-->", content_html)
    return HTMLResponse(page)


@app.get("/login", include_in_schema=False)      # 로그인/회원가입 화면
def read_login(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse("/")
    return FileResponse(LOGIN_FILE, media_type="text/html")


@app.get("/", include_in_schema=False)           # 화면 서빙 — 로그인 안 했으면 로그인 화면으로
def read_root(request: Request):
    if not request.session.get("user_id"):
        return RedirectResponse("/login")
    return FileResponse(INDEX_FILE, media_type="text/html")
