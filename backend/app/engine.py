"""Aturan Minesweeper tanpa dependensi HTTP atau UI."""

from collections import deque
from dataclasses import dataclass
from random import Random
from time import monotonic
from typing import Optional

Position = tuple[int, int]


@dataclass(frozen=True)
class BoardSize:
    rows: int
    columns: int
    mines: int


DIFFICULTIES = {
    "beginner": BoardSize(9, 9, 10),
    "intermediate": BoardSize(16, 16, 40),
    "expert": BoardSize(16, 30, 99),
}


class Game:
    def __init__(self, size: BoardSize, rng=None, clock=monotonic):
        self.size = size
        self._rng = rng if rng is not None else Random()
        self._clock = clock
        self._started: Optional[float] = None
        self._finished: Optional[float] = None
        self.status = "ready"
        self.mines: set[Position] = set()
        self.revealed: set[Position] = set()
        self.flags: set[Position] = set()
        self.exploded: Optional[Position] = None

    def contains(self, position: Position) -> bool:
        row, column = position
        return 0 <= row < self.size.rows and 0 <= column < self.size.columns

    def neighbors(self, position: Position):
        row, column = position
        for y in range(row - 1, row + 2):
            for x in range(column - 1, column + 2):
                candidate = (y, x)
                if candidate != position and self.contains(candidate):
                    yield candidate

    def adjacent_mines(self, position: Position) -> int:
        return sum(neighbor in self.mines for neighbor in self.neighbors(position))

    def toggle_flag(self, position: Position) -> None:
        self._require_position(position)
        if self.status not in ("ready", "playing") or position in self.revealed:
            return
        if position in self.flags:
            self.flags.remove(position)
        elif len(self.flags) < self.size.mines:
            self.flags.add(position)

    def reveal(self, position: Position) -> None:
        self._require_position(position)
        if self.status not in ("ready", "playing") or position in self.flags:
            return
        if self.status == "ready":
            self._start(position)

        if position in self.revealed:
            number = self.adjacent_mines(position)
            neighbors = list(self.neighbors(position))
            if number == 0 or sum(p in self.flags for p in neighbors) != number:
                return
            targets = [p for p in neighbors if p not in self.flags and p not in self.revealed]
        else:
            targets = [position]

        for target in targets:
            if target in self.mines:
                self.exploded = target
                self._finish("lost")
                return
            self._flood_fill(target)
        if len(self.revealed) == self.size.rows * self.size.columns - self.size.mines:
            self._finish("won")

    def elapsed(self) -> int:
        if self._started is None:
            return 0
        end = self._finished if self._finished is not None else self._clock()
        return max(0, int(end - self._started))

    def dump(self) -> dict:
        """Representasi internal untuk penyimpanan, termasuk ranjau tersembunyi."""
        return {
            "status": self.status, "started": self._started, "finished": self._finished,
            "mines": sorted(self.mines), "revealed": sorted(self.revealed),
            "flags": sorted(self.flags), "exploded": self.exploded,
        }

    @classmethod
    def load(cls, size, state, clock=monotonic):
        game = cls(size, clock=clock)
        game.status = state["status"]
        game._started = state["started"]
        game._finished = state["finished"]
        game.mines = {tuple(p) for p in state["mines"]}
        game.revealed = {tuple(p) for p in state["revealed"]}
        game.flags = {tuple(p) for p in state["flags"]}
        game.exploded = tuple(state["exploded"]) if state["exploded"] is not None else None
        return game

    def _start(self, first: Position) -> None:
        safe = {first, *self.neighbors(first)}
        candidates = [(y, x) for y in range(self.size.rows) for x in range(self.size.columns)]
        if len(candidates) - len(safe) < self.size.mines:
            safe = {first}
        self.mines = set(self._rng.sample([p for p in candidates if p not in safe], self.size.mines))
        self._started = self._clock()
        self.status = "playing"

    def _flood_fill(self, start: Position) -> None:
        queue = deque([start])
        while queue:
            position = queue.popleft()
            if position in self.flags or position in self.revealed or position in self.mines:
                continue
            self.revealed.add(position)
            if self.adjacent_mines(position) == 0:
                queue.extend(self.neighbors(position))

    def _finish(self, status: str) -> None:
        self.status = status
        self._finished = self._clock()

    def _require_position(self, position: Position) -> None:
        if not self.contains(position):
            raise ValueError("Koordinat berada di luar papan")
