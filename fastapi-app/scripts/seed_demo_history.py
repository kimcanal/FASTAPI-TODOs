"""데모 계정에 지난 13일치 완료 기록을 채워 넣는다 (통계 도장·연속 달성 스트릭 시연용).

seed_demo_data.py 로 만든 데모 계정(20260001, 20260002)처럼 **발표·캡처용 계정에만** 쓴다.
실제 사용자의 계정에 쓰면 실제로 하지 않은 기록이 생기므로 쓰지 않는다.

- 오늘 기록은 건드리지 않는다 (오늘 것은 앱이 실제 할 일 상태로 계산한다)
- 이미 기록이 있는 날은 덮어쓰지 않는다 → 여러 번 실행해도 안전
- 마지막 며칠을 "전부 완료"로 채우고 스트릭(어제까지 연속 일수)을 맞춰 둔다

사용법 (서버와 같은 DB 파일을 가리키도록 DATA_DIR 를 맞춘다):
    DATA_DIR=/app/data python scripts/seed_demo_history.py [학번 ...]   # 기본값: 20260001 20260002
"""

import os
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parent.parent))
DB_FILE = DATA_DIR / "todo.db"
DEMO_USERNAMES = sys.argv[1:] or ["20260001", "20260002"]

# 13일 전 → 어제 순서의 (완료 개수, 전체 개수). None 은 앱을 안 쓴 날.
PATTERN = [
    (1, 4), (2, 4), None, (3, 5), (2, 3), (4, 5), (1, 2),
    None, (3, 4), (2, 3), (4, 4), (3, 3), (5, 5),
]
STREAK_DAYS = 3   # PATTERN 의 마지막 3일이 전부 완료


def main() -> None:
    if not DB_FILE.exists():
        sys.exit(f"DB 파일이 없습니다: {DB_FILE} (DATA_DIR 를 확인하세요)")
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    today = date.today()
    with conn:
        for username in DEMO_USERNAMES:
            user = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
            if user is None:
                print(f"- {username}: 계정이 없어 건너뜀 (먼저 seed_demo_data.py 실행)")
                continue
            filled = 0
            for offset, counts in zip(range(len(PATTERN), 0, -1), PATTERN):
                if counts is None:
                    continue
                cur = conn.execute(
                    "INSERT OR IGNORE INTO completion_history (user_id, day, completed_count, total_count) "
                    "VALUES (?, ?, ?, ?)",
                    (user["id"], (today - timedelta(days=offset)).isoformat(), *counts),
                )
                filled += cur.rowcount
            conn.execute(
                "INSERT INTO user_stats (user_id, last_completed_date, streak) VALUES (?, ?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET last_completed_date = excluded.last_completed_date, "
                "streak = MAX(user_stats.streak, excluded.streak)",
                (user["id"], (today - timedelta(days=1)).isoformat(), STREAK_DAYS),
            )
            print(f"- {username}: 지난 기록 {filled}일 추가, 어제까지 {STREAK_DAYS}일 연속 달성")
    conn.close()


if __name__ == "__main__":
    main()
