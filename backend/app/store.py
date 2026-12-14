"""Papan dan hasil akun disimpan dalam PostgreSQL milik Minesweeper."""

from time import time
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .engine import DIFFICULTIES, Game

SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    id uuid PRIMARY KEY,
    user_id bigint NOT NULL,
    username text NOT NULL,
    difficulty text NOT NULL CHECK (difficulty IN ('beginner', 'intermediate', 'expert')),
    status text NOT NULL CHECK (status IN ('ready', 'playing', 'won', 'lost', 'abandoned')),
    elapsed integer NOT NULL DEFAULT 0 CHECK (elapsed >= 0),
    state jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);
CREATE INDEX IF NOT EXISTS games_history ON games (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS games_ranking ON games (difficulty, elapsed, finished_at)
WHERE status = 'won';
CREATE UNIQUE INDEX IF NOT EXISTS games_one_active ON games (user_id)
WHERE status IN ('ready', 'playing');
"""


class GameStore:
    def __init__(self, dsn):
        self.dsn = dsn

    def connect(self):
        return psycopg.connect(self.dsn, connect_timeout=5, row_factory=dict_row)

    def initialize(self):
        with self.connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(721905183491634011)")
            conn.execute(SCHEMA)

    def create(self, user_id, username, difficulty):
        game, game_id = Game(DIFFICULTIES[difficulty], clock=time), uuid4()
        with self.connect() as conn:
            # Serialisasi dua request "game baru" milik akun yang sama.
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (user_id,))
            active = conn.execute(
                "SELECT id, difficulty, state FROM games WHERE user_id = %s AND status IN ('ready', 'playing') FOR UPDATE",
                (user_id,),
            ).fetchone()
            if active:
                elapsed = restore(active).elapsed()
                conn.execute(
                    "UPDATE games SET status = 'abandoned', elapsed = %s, finished_at = now() WHERE id = %s",
                    (elapsed, active["id"]),
                )
            conn.execute(
                "INSERT INTO games (id, user_id, username, difficulty, status, state) VALUES (%s, %s, %s, %s, 'ready', %s)",
                (game_id, user_id, username, difficulty, Jsonb(game.dump())),
            )
        return game_id, game, difficulty

    def current(self, user_id):
        with self.connect() as conn:
            record = conn.execute(
                "SELECT id, difficulty, state FROM games WHERE user_id = %s AND status IN ('ready', 'playing')",
                (user_id,),
            ).fetchone()
        return (record["id"], restore(record), record["difficulty"]) if record else None

    def move(self, user_id, username, game_id, action, position):
        with self.connect() as conn:
            record = conn.execute(
                "SELECT * FROM games WHERE id = %s AND user_id = %s FOR UPDATE", (game_id, user_id)
            ).fetchone()
            if not record or record["status"] == "abandoned":
                return None
            game = restore(record)
            if record["status"] not in ("won", "lost"):
                if action == "flag":
                    game.toggle_flag(position)
                else:
                    game.reveal(position)
                finished = game.status in ("won", "lost")
                conn.execute(
                    """UPDATE games SET username = %s, status = %s, elapsed = %s, state = %s,
                       finished_at = CASE WHEN %s THEN now() ELSE NULL END WHERE id = %s""",
                    (username, game.status, game.elapsed(), Jsonb(game.dump()), finished, game_id),
                )
        return game_id, game, record["difficulty"]

    def dashboard(self, user_id, difficulty):
        with self.connect() as conn:
            statistics = conn.execute(
                """SELECT count(*) AS total, count(*) FILTER (WHERE status = 'won') AS wins,
                          count(*) FILTER (WHERE status = 'lost') AS losses,
                          count(*) FILTER (WHERE status = 'abandoned') AS abandoned
                   FROM games WHERE user_id = %s AND finished_at IS NOT NULL""", (user_id,)
            ).fetchone()
            history = conn.execute(
                """SELECT difficulty, status, elapsed FROM games
                   WHERE user_id = %s AND finished_at IS NOT NULL
                   ORDER BY finished_at DESC, id DESC LIMIT 10""", (user_id,)
            ).fetchall()
            # Satu hasil terbaik per akun. Hanya kemenangan yang masuk ranking waktu.
            ranking = conn.execute(
                """SELECT username, elapsed FROM (
                       SELECT DISTINCT ON (user_id) username, elapsed, finished_at, user_id
                       FROM games WHERE difficulty = %s AND status = 'won'
                       ORDER BY user_id, elapsed, finished_at, id
                   ) best ORDER BY elapsed, finished_at, user_id LIMIT 10""", (difficulty,)
            ).fetchall()
        return {"statistics": statistics, "history": history, "ranking": ranking}


def restore(record):
    return Game.load(DIFFICULTIES[record["difficulty"]], record["state"], clock=time)
