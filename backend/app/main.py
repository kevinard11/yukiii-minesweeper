"""Adaptor HTTP. Klien hanya menerima petak yang boleh dilihat."""

from collections import OrderedDict
from contextlib import asynccontextmanager
from hmac import compare_digest
import os
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg import Error as DatabaseError
from psycopg.conninfo import make_conninfo
from pydantic import BaseModel, Field

from .engine import DIFFICULTIES, Game
from .store import GameStore

dsn = os.environ.get("MINESWEEPER_DATABASE_URL")
store = GameStore(dsn or make_conninfo()) if dsn or os.environ.get("PGHOST") else None
proxy_key = os.environ.get("MINESWEEPER_PROXY_KEY", "")


@asynccontextmanager
async def lifespan(app):
    if store:
        store.initialize()
    yield


app = FastAPI(title="Minesweeper API", lifespan=lifespan)

# Permainan tamu memakai memori yang dibatasi, terpisah dari permainan akun.
games: OrderedDict[UUID, Game] = OrderedDict()
lock = Lock()
MAX_GAMES = 128


@app.exception_handler(DatabaseError)
async def database_unavailable(request, error):
    return JSONResponse({"detail": "Database Minesweeper tidak tersedia."}, status_code=503)


def account(request: Request):
    # KevInside memvalidasi sesi, CSRF dan role sebelum mengisi header internal.
    provided = request.headers.get("X-Minesweeper-Proxy-Key", "")
    if len(proxy_key) < 32 or not compare_digest(proxy_key.encode(), provided.encode()):
        raise HTTPException(401, "Sesi KevInside diperlukan.")
    try:
        user_id = int(request.headers["X-Minesweeper-User"])
        if not 0 < user_id < 2**63:
            raise ValueError()
        username = bytes.fromhex(request.headers["X-Minesweeper-Username"]).decode("utf-8")
    except (KeyError, ValueError):
        raise HTTPException(401, "Identitas KevInside tidak valid.")
    if store is None:
        raise HTTPException(503, "Database Minesweeper belum dikonfigurasi.")
    return user_id, username

class NewGame(BaseModel):
    difficulty: Literal["beginner", "intermediate", "expert"] = "beginner"


class Move(BaseModel):
    action: Literal["reveal", "flag"]
    row: int = Field(ge=0)
    column: int = Field(ge=0)


def snapshot(game_id: UUID, game: Game, difficulty=None) -> dict:
    cells = []
    for row in range(game.size.rows):
        for column in range(game.size.columns):
            position = (row, column)
            if position in game.revealed:
                state, number = "revealed", game.adjacent_mines(position)
            elif position == game.exploded:
                state, number = "exploded", None
            elif game.status == "lost" and position in game.flags and position not in game.mines:
                state, number = "wrong-flag", None
            elif position in game.flags or (game.status == "won" and position in game.mines):
                state, number = "flagged", None
            elif game.status == "lost" and position in game.mines:
                state, number = "mine", None
            else:
                state, number = "hidden", None
            cells.append({"state": state, "number": number})
    return {
        "id": game_id, "difficulty": difficulty, "rows": game.size.rows, "columns": game.size.columns,
        "remaining": 0 if game.status == "won" else game.size.mines - len(game.flags),
        "status": game.status, "elapsed": game.elapsed(), "cells": cells,
    }


@app.post("/api/games", status_code=201)
def create_game(request: NewGame):
    game_id = uuid4()
    game = Game(DIFFICULTIES[request.difficulty])
    with lock:
        if len(games) >= MAX_GAMES:
            games.popitem(last=False)
        games[game_id] = game
        return snapshot(game_id, game)


@app.post("/api/games/{game_id}/moves")
def play_move(game_id: UUID, request: Move):
    with lock:
        game = games.get(game_id)
        if game is None:
            raise HTTPException(404, "Permainan tidak tersedia. Mulai permainan baru.")
        position = (request.row, request.column)
        if not game.contains(position):
            raise HTTPException(422, "Koordinat berada di luar papan")
        games.move_to_end(game_id)
        if request.action == "flag":
            game.toggle_flag(position)
        else:
            game.reveal(position)
        return snapshot(game_id, game)


@app.get("/api/health")
def health():
    if store is not None:
        with store.connect() as conn:
            conn.execute("SELECT 1")
    return {"status": "ok"}


@app.post("/api/account/games", status_code=201)
def create_saved_game(request: NewGame, identity=Depends(account)):
    user_id, username = identity
    return snapshot(*store.create(user_id, username, request.difficulty))


@app.get("/api/account/current")
def current_saved_game(identity=Depends(account)):
    current = store.current(identity[0])
    return snapshot(*current) if current else None


@app.post("/api/account/games/{game_id}/moves")
def play_saved_move(game_id: UUID, request: Move, identity=Depends(account)):
    user_id, username = identity
    try:
        current = store.move(user_id, username, game_id, request.action, (request.row, request.column))
    except ValueError:
        raise HTTPException(422, "Koordinat berada di luar papan.")
    if not current:
        raise HTTPException(404, "Permainan tidak tersedia.")
    return snapshot(*current)


@app.get("/api/account/dashboard")
def dashboard(difficulty: Literal["beginner", "intermediate", "expert"] = "beginner", identity=Depends(account)):
    return store.dashboard(identity[0], difficulty)


# Build Vue berjalan mandiri dan dapat dilayani lewat iframe pada prefix KevInside.
dist = Path(os.environ.get("MINESWEEPER_FRONTEND_DIST", str(Path(__file__).resolve().parents[2] / "frontend/dist")))
if (dist / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def frontend():
        return FileResponse(dist / "index.html")
