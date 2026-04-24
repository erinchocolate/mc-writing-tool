import os
import psycopg2
import psycopg2.extras
from contextlib import contextmanager

# Railway sometimes uses postgres:// — psycopg2 needs postgresql://
_DATABASE_URL = os.getenv("DATABASE_URL", "")
DATABASE_URL = _DATABASE_URL.replace("postgres://", "postgresql://", 1)


@contextmanager
def get_conn():
    conn = psycopg2.connect(DATABASE_URL)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id         SERIAL PRIMARY KEY,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    context    TEXT,
                    status     TEXT DEFAULT 'in_progress'
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS versions (
                    id              SERIAL PRIMARY KEY,
                    session_id      INTEGER NOT NULL REFERENCES sessions(id),
                    version_type    TEXT NOT NULL,
                    content         TEXT NOT NULL,
                    created_at      TIMESTAMPTZ DEFAULT NOW(),
                    model_used      TEXT,
                    prompt_snapshot TEXT
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS style_profile (
                    id             SERIAL PRIMARY KEY,
                    profile_text   TEXT NOT NULL,
                    generated_at   TIMESTAMPTZ DEFAULT NOW(),
                    sessions_count INTEGER,
                    is_active      BOOLEAN DEFAULT TRUE
                )
            """)


def create_session(context: str = None) -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO sessions (context) VALUES (%s) RETURNING id",
                (context,)
            )
            return cur.fetchone()[0]


def save_version(session_id: int, version_type: str, content: str,
                 model_used: str = None, prompt_snapshot: str = None) -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO versions (session_id, version_type, content, model_used, prompt_snapshot)
                   VALUES (%s, %s, %s, %s, %s) RETURNING id""",
                (session_id, version_type, content, model_used, prompt_snapshot)
            )
            return cur.fetchone()[0]


def complete_session(session_id: int):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE sessions SET status = 'completed' WHERE id = %s",
                (session_id,)
            )


def count_completed_sessions() -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM sessions WHERE status = 'completed'")
            return cur.fetchone()[0]


def get_completed_pairs(limit: int = 5) -> list[dict]:
    """Most recent N (draft, final) pairs from completed sessions, oldest first."""
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
            cur.execute("""
                SELECT d.content AS draft, f.content AS final
                FROM sessions s
                JOIN versions d ON d.session_id = s.id AND d.version_type = 'draft'
                JOIN versions f ON f.session_id = s.id AND f.version_type = 'final'
                WHERE s.status = 'completed'
                ORDER BY s.created_at DESC
                LIMIT %s
            """, (limit,))
            rows = cur.fetchall()
            # Reverse so oldest example comes first in the prompt
            return [dict(r) for r in reversed(rows)]


def get_all_completed_pairs() -> list[dict]:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
            cur.execute("""
                SELECT d.content AS draft, f.content AS final
                FROM sessions s
                JOIN versions d ON d.session_id = s.id AND d.version_type = 'draft'
                JOIN versions f ON f.session_id = s.id AND f.version_type = 'final'
                WHERE s.status = 'completed'
                ORDER BY s.created_at ASC
            """)
            return [dict(r) for r in cur.fetchall()]


def get_active_style_profile() -> dict | None:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
            cur.execute(
                "SELECT profile_text, sessions_count FROM style_profile "
                "WHERE is_active = TRUE ORDER BY generated_at DESC LIMIT 1"
            )
            row = cur.fetchone()
            return dict(row) if row else None


def upsert_style_profile(profile_text: str, sessions_count: int):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE style_profile SET is_active = FALSE WHERE is_active = TRUE")
            cur.execute(
                "INSERT INTO style_profile (profile_text, sessions_count) VALUES (%s, %s)",
                (profile_text, sessions_count)
            )


def get_sessions_history(limit: int = 20) -> list[dict]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    s.id,
                    s.created_at,
                    s.context,
                    s.status,
                    d.content AS draft,
                    f.content AS final
                FROM sessions s
                LEFT JOIN versions d ON d.session_id = s.id AND d.version_type = 'draft'
                LEFT JOIN versions f ON f.session_id = s.id AND f.version_type = 'final'
                WHERE s.status = 'completed'
                ORDER BY s.created_at DESC
                LIMIT %s
            """, (limit,))
            return [
                {
                    "id": row[0],
                    "created_at": row[1].isoformat() if row[1] else None,
                    "context": row[2],
                    "status": row[3],
                    "draft": row[4],
                    "final": row[5],
                }
                for row in cur.fetchall()
            ]
