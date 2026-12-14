import unittest
from random import Random

from app.engine import DIFFICULTIES, BoardSize, Game


class GameTests(unittest.TestCase):
    def fixture(self):
        game = Game(BoardSize(4, 4, 2))
        game.status = "playing"
        game.mines = {(0, 0), (3, 3)}
        game.revealed = {(1, 1)}
        return game

    def test_first_reveal_is_safe_and_opens_empty_neighbors(self):
        for level, size in DIFFICULTIES.items():
            with self.subTest(level=level):
                game = Game(size, rng=Random(5))
                first = (4, 4)
                game.reveal(first)
                self.assertEqual(len(game.mines), size.mines)
                self.assertFalse({first, *game.neighbors(first)} & game.mines)
                self.assertTrue(all(p in game.revealed for p in game.neighbors(first)))

    def test_chord_waits_for_matching_flag_count(self):
        game = self.fixture()
        game.reveal((1, 1))
        self.assertEqual(game.revealed, {(1, 1)})

    def test_chord_opens_neighbors_and_cascades(self):
        game = self.fixture()
        game.toggle_flag((0, 0))
        game.reveal((1, 1))
        self.assertIn((0, 1), game.revealed)
        self.assertIn((0, 3), game.revealed)
        self.assertNotIn((0, 0), game.revealed)
        self.assertEqual(game.status, "won")

    def test_matching_but_wrong_flag_can_lose(self):
        game = self.fixture()
        game.toggle_flag((0, 1))
        game.reveal((1, 1))
        self.assertEqual(game.exploded, (0, 0))
        self.assertEqual(game.status, "lost")

    def test_timer_starts_on_reveal_and_freezes_after_loss(self):
        tick = [10.0]
        game = Game(DIFFICULTIES["beginner"], rng=Random(2), clock=lambda: tick[0])
        game.toggle_flag((0, 0))
        tick[0] = 15
        self.assertEqual(game.elapsed(), 0)
        game.reveal((3, 3))
        tick[0] = 23.7
        self.assertEqual(game.elapsed(), 8)
        game.reveal(next(iter(game.mines - game.flags)))
        tick[0] = 55
        self.assertEqual(game.status, "lost")
        self.assertEqual(game.elapsed(), 8)
