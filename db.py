
import sqlite3
import os
import secrets
import string

DB_PATH = os.path.join(
    os.path.dirname(__file__),
    "database",
    "code_review.db"
)


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    return conn


def generate_analysis_id(conn):
    """Generate a unique 7-character ID, e.g. CR7K2P9."""

    characters = string.ascii_uppercase + string.digits

    while True:
        random_part = "".join(
            secrets.choice(characters) for _ in range(5)
        )

        analysis_id = "CR" + random_part

        existing = conn.execute("""
            SELECT 1
            FROM analysis_history
            WHERE analysis_id = ?
        """, (analysis_id,)).fetchone()

        if existing is None:
            return analysis_id


def create_table():

    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS analysis_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL,
            quality_score INTEGER,
            quality TEXT,
            total_issues INTEGER,
            time_complexity TEXT,
            space_complexity TEXT,
            issues TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Check existing table columns
    columns = [
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(analysis_history)"
        ).fetchall()
    ]

    # Add issues column to older databases if needed
    if "issues" not in columns:
        conn.execute(
            "ALTER TABLE analysis_history ADD COLUMN issues TEXT"
        )

    # Add analysis_id column to existing databases
    if "analysis_id" not in columns:
        conn.execute(
            "ALTER TABLE analysis_history ADD COLUMN analysis_id TEXT"
        )

    # Give IDs to old records that don't have one
    records = conn.execute("""
        SELECT id
        FROM analysis_history
        WHERE analysis_id IS NULL OR analysis_id = ''
    """).fetchall()

    for record in records:
        new_id = generate_analysis_id(conn)

        conn.execute("""
            UPDATE analysis_history
            SET analysis_id = ?
            WHERE id = ?
        """, (new_id, record["id"]))

    # Ensure every analysis ID is unique
    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_analysis_history_analysis_id
        ON analysis_history(analysis_id)
    """)

    conn.commit()
    conn.close()
