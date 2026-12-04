"""Local leaderboard storage, shared by runs on this computer."""

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import NamedTuple


LIMIT = 10
RANK_ORDER = "points DESC, level DESC, rowid"


class HighScore(NamedTuple):
    run_id: str
    points: int
    level: int
    initials: str


class HighScores:
    def __init__(self, path=None):
        self.path = Path.home() / ".zolyx-poke" / "highscores.sqlite3" if path is None else Path(path)

    def read(self):
        if not self.path.exists():
            return []
        with closing(sqlite3.connect(self.path)) as db:
            columns = self.columns(db)
            return self.ranked(db, "initials" in columns) if columns else []

    def record(self, run_id, points, level, initials=""):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""
                CREATE TABLE IF NOT EXISTS scores (
                    run_id TEXT PRIMARY KEY, points INTEGER NOT NULL, level INTEGER NOT NULL,
                    initials TEXT NOT NULL DEFAULT ''
                )
            """)
            if "initials" not in self.columns(db):
                db.execute("ALTER TABLE scores ADD COLUMN initials TEXT NOT NULL DEFAULT ''")
            db.execute("""
                INSERT INTO scores (run_id, points, level, initials) VALUES (?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    points = MAX(scores.points, excluded.points),
                    level = MAX(scores.level, excluded.level),
                    initials = COALESCE(NULLIF(excluded.initials, ''), scores.initials)
            """, (run_id, points, level, initials))
            db.execute(f"""
                DELETE FROM scores WHERE rowid IN (
                    SELECT rowid FROM scores ORDER BY {RANK_ORDER} LIMIT -1 OFFSET ?
                )
            """, (LIMIT,))
            return self.ranked(db)

    @staticmethod
    def columns(db):
        return {row[1] for row in db.execute("PRAGMA table_info(scores)")}

    @staticmethod
    def ranked(db, has_initials=True):
        initials = "initials" if has_initials else "''"
        rows = db.execute(
            f"SELECT run_id, points, level, {initials} FROM scores ORDER BY {RANK_ORDER} LIMIT ?",
            (LIMIT,),
        )
        return [HighScore(*row) for row in rows]
