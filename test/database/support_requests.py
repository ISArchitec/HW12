import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
from database import support_requests
from database.support_request_record import SupportRequestRecord


class SupportRequestsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        environment = patch.dict(os.environ, DB_PATH=str(Path(directory.name) / "support_requests.sqlite3"))
        environment.start()
        self.addCleanup(environment.stop)
        support_requests.initialize()
        self.user_id = database.insert_user(database.UserCredentials("Лея", "hash")).id

    def test_new_database_has_no_requests(self):
        self.assertEqual((support_requests.get_support_requests(), support_requests.for_user(self.user_id)), ([], []))

    def test_new_request_gets_positive_id_and_round_trips(self):
        request_id = support_requests.save(SupportRequestRecord(0, "Нужна помощь", self.user_id, None))
        self.assertGreater(request_id, 0)
        self.assertEqual(
            support_requests.get_support_request(request_id),
            SupportRequestRecord(request_id, "Нужна помощь", self.user_id, None),
        )

    def test_unicode_text_and_pending_answer_survive_read(self):
        text = "Как найти «Войну и мир»? ✨\nСпасибо!"
        request_id = support_requests.save(SupportRequestRecord(0, text, self.user_id, None))
        self.assertEqual((support_requests.get_support_request(request_id).text,
                          support_requests.get_support_request(request_id).answer), (text, None))

    def test_get_all_returns_requests_in_id_order(self):
        first = support_requests.save(SupportRequestRecord(0, "Первый", self.user_id, None))
        second = support_requests.save(SupportRequestRecord(0, "Второй", self.user_id, None))
        self.assertEqual([request.id for request in support_requests.get_support_requests()], [first, second])

    def test_get_all_includes_requests_from_other_users(self):
        other_id = database.insert_user(database.UserCredentials("Хан", "hash")).id
        first = support_requests.save(SupportRequestRecord(0, "Первый", self.user_id, None))
        second = support_requests.save(SupportRequestRecord(0, "Чужой", other_id, None))
        self.assertEqual([request.id for request in support_requests.get_support_requests()], [first, second])

    def test_for_user_returns_only_own_ids_in_order(self):
        other_id = database.insert_user(database.UserCredentials("Хан", "hash")).id
        first = support_requests.save(SupportRequestRecord(0, "Первый", self.user_id, None))
        foreign = support_requests.save(SupportRequestRecord(0, "Чужой", other_id, None))
        second = support_requests.save(SupportRequestRecord(0, "Второй", self.user_id, None))
        self.assertEqual((support_requests.for_user(self.user_id), support_requests.for_user(other_id)),
                         ([first, second], [foreign]))

    def test_existing_request_updates_answer_without_changing_identity(self):
        request_id = support_requests.save(SupportRequestRecord(0, "Вопрос", self.user_id, None))
        support_requests.save(SupportRequestRecord(request_id, "Вопрос", self.user_id, "Ответ"))
        self.assertEqual(support_requests.get_support_request(request_id),
                         SupportRequestRecord(request_id, "Вопрос", self.user_id, "Ответ"))

    def test_repeated_save_with_same_answer_succeeds(self):
        request_id = support_requests.save(SupportRequestRecord(0, "Вопрос", self.user_id, None))
        record = support_requests.get_support_request(request_id)
        self.assertEqual(support_requests.save(record), request_id)
        self.assertEqual(support_requests.get_support_request(request_id), record)

    def test_update_rejects_changed_text_and_keeps_original(self):
        request_id = support_requests.save(SupportRequestRecord(0, "Вопрос", self.user_id, None))
        with self.assertRaises(ValueError):
            support_requests.save(SupportRequestRecord(request_id, "Подмена", self.user_id, "Ответ"))
        self.assertEqual(support_requests.get_support_request(request_id),
                         SupportRequestRecord(request_id, "Вопрос", self.user_id, None))

    def test_update_rejects_changed_author_and_keeps_original(self):
        request_id = support_requests.save(SupportRequestRecord(0, "Вопрос", self.user_id, None))
        other_id = database.insert_user(database.UserCredentials("Хан", "hash")).id
        with self.assertRaises(ValueError):
            support_requests.save(SupportRequestRecord(request_id, "Вопрос", other_id, "Ответ"))
        self.assertEqual(support_requests.get_support_request(request_id),
                         SupportRequestRecord(request_id, "Вопрос", self.user_id, None))

    def test_get_missing_request_raises_key_error(self):
        with self.assertRaises(KeyError):
            support_requests.get_support_request(999999)

    def test_update_missing_request_raises_key_error(self):
        with self.assertRaises(KeyError):
            support_requests.save(SupportRequestRecord(999999, "Вопрос", self.user_id, "Ответ"))

    def test_insert_rejects_missing_author_without_creating_request(self):
        with self.assertRaises(KeyError):
            support_requests.save(SupportRequestRecord(0, "Вопрос", 999999, None))
        self.assertEqual(support_requests.get_support_requests(), [])

    def test_insert_rejects_empty_text_without_creating_request(self):
        with self.assertRaises(ValueError):
            support_requests.save(SupportRequestRecord(0, "", self.user_id, None))
        self.assertEqual(support_requests.get_support_requests(), [])

    def test_insert_rejects_ascii_whitespace_text_without_creating_request(self):
        with self.assertRaises(ValueError):
            support_requests.save(SupportRequestRecord(0, " ", self.user_id, None))
        self.assertEqual(support_requests.get_support_requests(), [])

    def test_insert_rejects_unicode_whitespace_text_without_creating_request(self):
        with self.assertRaises(ValueError):
            support_requests.save(SupportRequestRecord(0, "\u2003", self.user_id, None))
        self.assertEqual(support_requests.get_support_requests(), [])

    def test_save_rejects_negative_request_id_without_creating_request(self):
        with self.assertRaises(ValueError):
            support_requests.save(SupportRequestRecord(-1, "Вопрос", self.user_id, None))
        self.assertEqual(support_requests.get_support_requests(), [])

    def test_save_rejects_overflow_request_id_without_creating_request(self):
        with self.assertRaises(ValueError):
            support_requests.save(SupportRequestRecord(2**63, "Вопрос", self.user_id, None))
        self.assertEqual(support_requests.get_support_requests(), [])

    def test_insert_rejects_missing_author_id_without_creating_request(self):
        with self.assertRaises(ValueError):
            support_requests.save(SupportRequestRecord(0, "Вопрос", None, None))
        self.assertEqual(support_requests.get_support_requests(), [])

    def test_insert_rejects_zero_author_id_without_creating_request(self):
        with self.assertRaises(ValueError):
            support_requests.save(SupportRequestRecord(0, "Вопрос", 0, None))
        self.assertEqual(support_requests.get_support_requests(), [])

    def test_insert_rejects_negative_author_id_without_creating_request(self):
        with self.assertRaises(ValueError):
            support_requests.save(SupportRequestRecord(0, "Вопрос", -1, None))
        self.assertEqual(support_requests.get_support_requests(), [])

    def test_insert_rejects_overflow_author_id_without_creating_request(self):
        with self.assertRaises(ValueError):
            support_requests.save(SupportRequestRecord(0, "Вопрос", 2**63, None))
        self.assertEqual(support_requests.get_support_requests(), [])

    def test_repeated_initialize_preserves_requests(self):
        request_id = support_requests.save(SupportRequestRecord(0, "Вопрос", self.user_id, None))
        support_requests.initialize()
        self.assertEqual(support_requests.get_support_request(request_id).text, "Вопрос")

    def test_external_transaction_rolls_back_insert(self):
        with self.assertRaisesRegex(RuntimeError, "cancel"):
            with database.transaction(write=True):
                support_requests.save(SupportRequestRecord(0, "Вопрос", self.user_id, None))
                raise RuntimeError("cancel")
        self.assertEqual(support_requests.get_support_requests(), [])

    def test_external_transaction_rolls_back_answer_update(self):
        request_id = support_requests.save(SupportRequestRecord(0, "Вопрос", self.user_id, None))
        with self.assertRaisesRegex(RuntimeError, "cancel"):
            with database.transaction(write=True):
                support_requests.save(SupportRequestRecord(request_id, "Вопрос", self.user_id, "Ответ"))
                raise RuntimeError("cancel")
        self.assertIsNone(support_requests.get_support_request(request_id).answer)
