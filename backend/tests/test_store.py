"""Tes integrasi opsional. Jalankan dengan MINESWEEPER_TEST_DSN untuk database tes."""

import os
from secrets import randbelow
import unittest

DSN = os.environ.get("MINESWEEPER_TEST_DSN")


@unittest.skipUnless(DSN, "Siapkan PostgreSQL khusus tes untuk memeriksa penyimpanan.")
class StoreTests(unittest.TestCase):
    def test_resume_ownership_and_rank_only_wins(self):
        from app.store import GameStore

        store = GameStore(DSN)
        store.initialize()
        user_id = (1 << 60) + randbelow(1 << 60)
        username = f"fixture-{user_id}"

        def clean():
            with store.connect() as conn:
                conn.execute("DELETE FROM games WHERE user_id = %s", (user_id,))

        self.addCleanup(clean)
        game_id, _, difficulty = store.create(user_id, username, "beginner")
        self.assertEqual(store.current(user_id)[0], game_id)
        self.assertIsNone(store.move(user_id + 1, "other", game_id, "reveal", (4, 4)))

        _, board, _ = store.move(user_id, username, game_id, "reveal", (4, 4))
        self.assertEqual(store.current(user_id)[1].revealed, board.revealed)
        self.assertNotIn(username, [entry["username"] for entry in store.dashboard(user_id, difficulty)["ranking"]])

        for row in range(board.size.rows):
            for column in range(board.size.columns):
                position = (row, column)
                if position not in board.mines and position not in board.revealed:
                    _, board, _ = store.move(user_id, username, game_id, "reveal", position)

        self.assertEqual(board.status, "won")
        self.assertIsNone(store.current(user_id))
        overview = store.dashboard(user_id, difficulty)
        self.assertEqual(overview["statistics"]["wins"], 1)
        self.assertEqual(overview["history"][0]["status"], "won")
        self.assertIn(username, [entry["username"] for entry in overview["ranking"]])
