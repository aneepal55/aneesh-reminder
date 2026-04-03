import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from reminder_app.models import Reminder, format_channels, parse_channels

DATETIME_FMT = "%Y-%m-%d %H:%M:%S"


def _ensure_parent_directory(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)


def _connect(db_path: Path) -> sqlite3.Connection:
    _ensure_parent_directory(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database(db_path: Path) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                notes TEXT,
                due_at TEXT NOT NULL,
                channels TEXT NOT NULL,
                email_to TEXT,
                phone_to TEXT,
                status TEXT NOT NULL DEFAULT 'queued',
                created_at TEXT NOT NULL,
                updated_at TEXT,
                sent_at TEXT,
                last_error TEXT
            )
            """
        )

        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(reminders)").fetchall()
        }
        if "updated_at" not in columns:
            conn.execute("ALTER TABLE reminders ADD COLUMN updated_at TEXT")

        conn.execute("UPDATE reminders SET status = 'queued' WHERE status = 'pending'")
        conn.execute("UPDATE reminders SET status = 'error' WHERE status = 'failed'")
        conn.execute(
            """
            UPDATE reminders
            SET updated_at = COALESCE(updated_at, sent_at, created_at)
            WHERE updated_at IS NULL OR updated_at = ''
            """
        )
        conn.commit()


def add_reminder(db_path: Path, reminder: Reminder) -> int:
    now = datetime.now().strftime(DATETIME_FMT)
    with _connect(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO reminders (
                title, notes, due_at, channels, email_to, phone_to, status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 'queued', ?, ?)
            """,
            (
                reminder.title,
                reminder.notes,
                reminder.due_at.strftime(DATETIME_FMT),
                format_channels(reminder.channels),
                reminder.email_to,
                reminder.phone_to,
                now,
                now,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def update_reminder(db_path: Path, reminder_id: int, reminder: Reminder) -> bool:
    now = datetime.now().strftime(DATETIME_FMT)
    with _connect(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE reminders
            SET
                title = ?,
                notes = ?,
                due_at = ?,
                channels = ?,
                email_to = ?,
                phone_to = ?,
                status = 'queued',
                sent_at = NULL,
                last_error = NULL,
                updated_at = ?
            WHERE id = ?
            """,
            (
                reminder.title,
                reminder.notes,
                reminder.due_at.strftime(DATETIME_FMT),
                format_channels(reminder.channels),
                reminder.email_to,
                reminder.phone_to,
                now,
                reminder_id,
            ),
        )
        conn.commit()
        return cursor.rowcount > 0


def _row_to_reminder(row: sqlite3.Row) -> Reminder:
    created_at = datetime.strptime(row["created_at"], DATETIME_FMT)
    updated_raw = row["updated_at"] if "updated_at" in row.keys() else None
    return Reminder(
        id=row["id"],
        title=row["title"],
        notes=row["notes"] or "",
        due_at=datetime.strptime(row["due_at"], DATETIME_FMT),
        channels=parse_channels(row["channels"]),
        email_to=row["email_to"],
        phone_to=row["phone_to"],
        status=row["status"],
        created_at=created_at,
        updated_at=datetime.strptime(updated_raw, DATETIME_FMT) if updated_raw else created_at,
        sent_at=datetime.strptime(row["sent_at"], DATETIME_FMT) if row["sent_at"] else None,
        last_error=row["last_error"],
    )


def list_recent_reminders(db_path: Path, limit: int = 200) -> list[Reminder]:
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM reminders
            ORDER BY due_at ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [_row_to_reminder(row) for row in rows]


def get_due_pending_reminders(db_path: Path, now: datetime) -> list[Reminder]:
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM reminders
            WHERE status IN ('queued', 'pending') AND due_at <= ?
            ORDER BY due_at ASC
            """,
            (now.strftime(DATETIME_FMT),),
        ).fetchall()
    return [_row_to_reminder(row) for row in rows]


def get_reminder_by_id(db_path: Path, reminder_id: int) -> Reminder | None:
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT *
            FROM reminders
            WHERE id = ?
            """,
            (reminder_id,),
        ).fetchone()
    if row is None:
        return None
    return _row_to_reminder(row)


def mark_reminder_sent(db_path: Path, reminder_id: int) -> None:
    now = datetime.now().strftime(DATETIME_FMT)
    with _connect(db_path) as conn:
        conn.execute(
            """
            UPDATE reminders
            SET status = 'sent', sent_at = ?, last_error = NULL, updated_at = ?
            WHERE id = ?
            """,
            (now, now, reminder_id),
        )
        conn.commit()


def mark_reminder_failed(db_path: Path, reminder_id: int, error_message: str) -> None:
    now = datetime.now().strftime(DATETIME_FMT)
    with _connect(db_path) as conn:
        conn.execute(
            """
            UPDATE reminders
            SET status = 'error', last_error = ?, updated_at = ?
            WHERE id = ?
            """,
            (error_message[:500], now, reminder_id),
        )
        conn.commit()


def delete_reminder(db_path: Path, reminder_id: int) -> bool:
    with _connect(db_path) as conn:
        cursor = conn.execute(
            """
            DELETE FROM reminders
            WHERE id = ?
            """,
            (reminder_id,),
        )

        if cursor.rowcount > 0:
            remaining = conn.execute("SELECT COUNT(*) AS count FROM reminders").fetchone()
            if remaining and int(remaining["count"]) == 0:
                conn.execute("DELETE FROM sqlite_sequence WHERE name = 'reminders'")

        conn.commit()
        return cursor.rowcount > 0


def snooze_reminder(db_path: Path, reminder_id: int, minutes: int = 10) -> datetime | None:
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT due_at
            FROM reminders
            WHERE id = ?
            """,
            (reminder_id,),
        ).fetchone()

        if row is None:
            return None

        current_due = datetime.strptime(row["due_at"], DATETIME_FMT)
        base_time = max(current_due, datetime.now())
        new_due = base_time + timedelta(minutes=minutes)
        now = datetime.now().strftime(DATETIME_FMT)

        conn.execute(
            """
            UPDATE reminders
            SET due_at = ?, status = 'queued', sent_at = NULL, last_error = NULL, updated_at = ?
            WHERE id = ?
            """,
            (new_due.strftime(DATETIME_FMT), now, reminder_id),
        )
        conn.commit()

    return new_due
