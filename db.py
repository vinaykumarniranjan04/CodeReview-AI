
import sqlite3
import os
import secrets
import string


DB_PATH = os.path.join(
    os.path.dirname(__file__),
    "database",
    "code_review.db"
)


# ==================================
# DATABASE CONNECTION
# ==================================

def get_connection():

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    conn = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    conn.row_factory = sqlite3.Row

    # Wait up to 10 seconds if the database is temporarily locked
    conn.execute("PRAGMA busy_timeout = 10000")

    # Enable foreign-key checks
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


# ==================================
# GENERATE UNIQUE ANALYSIS ID
# ==================================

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


# ==================================
# CREATE TABLE AND MIGRATIONS
# ==================================

def create_table():

    conn = get_connection()

    try:

        # Keep database changes inside a transaction
        with conn:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS analysis_history (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    analysis_id TEXT,

                    code TEXT NOT NULL,

                    quality_score INTEGER,
                    quality TEXT,

                    static_quality_score REAL,
                    ai_quality_score REAL,
                    overall_quality_score REAL,
                    overall_quality TEXT,
                    score_mode TEXT,

                    total_issues INTEGER,
                    time_complexity TEXT,
                    space_complexity TEXT,

                    issues TEXT,
                    ai_review TEXT,
                    ai_status TEXT,

                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Get existing table columns
            columns = [
                row["name"]
                for row in conn.execute(
                    "PRAGMA table_info(analysis_history)"
                ).fetchall()
            ]

            # Safely migrate older databases
            migrations = {
                "issues": "TEXT",
                "analysis_id": "TEXT",
                "ai_review": "TEXT",
                "ai_status": "TEXT",

                "static_quality_score": "REAL",
                "ai_quality_score": "REAL",
                "overall_quality_score": "REAL",
                "overall_quality": "TEXT",
                "score_mode": "TEXT"
            }

            for column, data_type in migrations.items():

                if column not in columns:

                    conn.execute(
                        f"""
                        ALTER TABLE analysis_history
                        ADD COLUMN {column} {data_type}
                        """
                    )

            # Preserve old static scores
            conn.execute("""
                UPDATE analysis_history
                SET static_quality_score = quality_score
                WHERE static_quality_score IS NULL
            """)

            # Generate IDs for older records without an ID
            records = conn.execute("""
                SELECT id
                FROM analysis_history
                WHERE analysis_id IS NULL
                   OR analysis_id = ''
            """).fetchall()

            for record in records:

                new_id = generate_analysis_id(conn)

                conn.execute("""
                    UPDATE analysis_history
                    SET analysis_id = ?
                    WHERE id = ?
                """, (new_id, record["id"]))

            # Find existing duplicate analysis IDs
            duplicate_records = conn.execute("""
                SELECT id
                FROM analysis_history
                WHERE analysis_id IN (
                    SELECT analysis_id
                    FROM analysis_history
                    WHERE analysis_id IS NOT NULL
                      AND analysis_id != ''
                    GROUP BY analysis_id
                    HAVING COUNT(*) > 1
                )
                ORDER BY id
            """).fetchall()

            seen_ids = set()

            for record in duplicate_records:

                row = conn.execute("""
                    SELECT analysis_id
                    FROM analysis_history
                    WHERE id = ?
                """, (record["id"],)).fetchone()

                current_id = row["analysis_id"]

                if current_id in seen_ids:

                    new_id = generate_analysis_id(conn)

                    conn.execute("""
                        UPDATE analysis_history
                        SET analysis_id = ?
                        WHERE id = ?
                    """, (new_id, record["id"]))

                else:
                    seen_ids.add(current_id)

            # Ensure analysis IDs remain unique
            conn.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                idx_analysis_history_analysis_id
                ON analysis_history(analysis_id)
            """)

    finally:
        # Always close the connection
        conn.close()
