"""Adaptor HTTP. Klien hanya menerima petak yang boleh dilihat."""

from collections import OrderedDict
from threading import Lock
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .engine import DIFFICULTIES, Game

app = FastAPI(title="Minesweeper API")
games: OrderedDict[UUID, Game] = OrderedDict()
lock = Lock()
MAX_GAMES = 128


class NewGame(BaseModel):
    difficulty: Literal["beginner", "intermediate", "expert"] = "beginner"


class Move(BaseModel):
    action: Literal["reveal", "flag"]
    row: int = Field(ge=0)
    column: int = Field(ge=0)


def snapshot(game_id: UUID, game: Game) -> dict:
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
        "id": game_id, "rows": game.size.rows, "columns": game.size.columns,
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
