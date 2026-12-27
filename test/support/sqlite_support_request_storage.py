import unittest
from unittest.mock import patch

from database.support_request_record import SupportRequestRecord
from support.sqlite_support_request_storage import SQLiteSupportRequestStorage
from support.support_request import SupportRequest


class SQLiteSupportRequestStorageTest(unittest.TestCase):
    def setUp(self):
        with patch("database.support_requests.initialize"):
            self.storage = SQLiteSupportRequestStorage()

    @patch("database.support_requests.initialize")
    def test_constructor_initializes_support_table(self, initialize):
        SQLiteSupportRequestStorage()
        initialize.assert_called_once_with()

    @patch("database.support_requests.get_support_request")
    def test_get_maps_answered_record_to_domain_object(self, get):
        get.return_value = SupportRequestRecord(7, "Вопрос", 42, "Ответ")
        request = self.storage.get_support_request(7)
        self.assertEqual((request.id, request.text, request.user_id, request.get_answer()),
                         (7, "Вопрос", 42, "Ответ"))
        get.assert_called_once_with(7)

    @patch("database.support_requests.get_support_request")
    def test_get_preserves_missing_author_and_answer(self, get):
        get.return_value = SupportRequestRecord(7, "Вопрос", None, None)
        request = self.storage.get_support_request(7)
        self.assertEqual((request.text, request.user_id, request.get_answer()), ("Вопрос", None, None))

    @patch("database.support_requests.get_support_requests")
    def test_get_all_maps_ordered_records_without_filtering_owners(self, get_all):
        get_all.return_value = [
            SupportRequestRecord(3, "Первый", 42, None),
            SupportRequestRecord(5, "Второй", None, "Ответ"),
        ]
        requests = self.storage.get_support_requests()
        self.assertEqual([(item.id, item.user_id, item.get_answer()) for item in requests],
                         [(3, 42, None), (5, None, "Ответ")])
        get_all.assert_called_once_with()

    @patch("database.support_requests.save", return_value=11)
    def test_save_new_request_maps_record_and_assigns_id(self, save):
        request = SupportRequest(0, "Нужна помощь", 42)
        self.storage.save(request)
        save.assert_called_once_with(SupportRequestRecord(0, "Нужна помощь", 42, None))
        self.assertEqual(request.id, 11)

    @patch("database.support_requests.save", side_effect=OSError)
    def test_failed_insert_leaves_new_request_unsaved(self, save):
        request = SupportRequest(0, "Нужна помощь", 42)
        with self.assertRaises(OSError):
            self.storage.save(request)
        self.assertEqual(request.id, 0)

    @patch("database.support_requests.save", return_value=7)
    def test_save_existing_request_updates_answer(self, save):
        request = SupportRequest(7, "Вопрос", 42)
        request.set_answer("Ответ")
        self.storage.save(request)
        save.assert_called_once_with(SupportRequestRecord(7, "Вопрос", 42, "Ответ"))
        self.assertEqual(request.id, 7)

    @patch("database.support_requests.save", return_value=7)
    def test_save_answered_request_with_missing_author(self, save):
        request = SupportRequest(7, "Вопрос", None, "Ответ")
        self.storage.save(request)
        save.assert_called_once_with(SupportRequestRecord(7, "Вопрос", None, "Ответ"))

    @patch("database.support_requests.save", return_value=7)
    @patch("database.support_requests.get_support_request")
    def test_save_id_reference_loads_fields_before_update(self, get, save):
        get.return_value = SupportRequestRecord(7, "Вопрос", 42, None)
        self.storage.save(SupportRequest(7, storage=self.storage))
        get.assert_called_once_with(7)
        save.assert_called_once_with(SupportRequestRecord(7, "Вопрос", 42, None))

    @patch("database.support_requests.save")
    def test_save_rejects_missing_text_before_database_write(self, save):
        with self.assertRaises(ValueError):
            self.storage.save(SupportRequest(7, user_id=42))
        save.assert_not_called()

    @patch("database.support_requests.get_support_request", side_effect=KeyError(7))
    def test_missing_request_error_is_propagated(self, get):
        with self.assertRaises(KeyError):
            self.storage.get_support_request(7)
        get.assert_called_once_with(7)

    @patch("database.support_requests.get_support_requests", side_effect=OSError)
    def test_get_all_storage_error_is_propagated(self, get_all):
        with self.assertRaises(OSError):
            self.storage.get_support_requests()
        get_all.assert_called_once_with()
