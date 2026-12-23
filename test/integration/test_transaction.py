import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database


class TransactionTest(unittest.TestCase):
    def test_insert_visible_within_transaction_is_rolled_back_on_exception(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, DB_PATH=str(Path(directory) / "users.sqlite3")
        ):
            database.initialize()
            credentials = database.UserCredentials("Лея", "encoded")
            with self.assertRaisesRegex(RuntimeError, "cancel write"):
                with database.transaction(write=True):
                    user = database.insert_user(credentials)
                    self.assertIsNotNone(user)
                    self.assertEqual(database.find_user(credentials), user)
                    raise RuntimeError("cancel write")
            with database.transaction(write=False) as commit:
                self.assertIsNone(database.find_user(credentials))
                commit()
