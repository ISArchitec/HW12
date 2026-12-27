import unittest
from unittest.mock import Mock

from support.i_support_request_storage import ISupportRequestStorage
from support.support_request import SupportRequest


class SupportRequestTest(unittest.TestCase):
    def setUp(self):
        self.storage = Mock(spec=ISupportRequestStorage)

    def test_new_request_has_required_fields_and_pending_answer(self):
        request = SupportRequest(0, "Нужна помощь", 42)
        self.assertEqual((request.id, request.text, request.user_id), (0, "Нужна помощь", 42))
        self.assertIsNone(request.get_answer())

    def test_new_request_does_not_load_before_save(self):
        request = SupportRequest(0, "Нужна помощь", 42, storage=self.storage)
        self.assertIsNone(request.get_answer())
        self.storage.get_support_request.assert_not_called()

    def test_saved_request_allows_optional_fields(self):
        request = SupportRequest(7)
        self.assertEqual((request.text, request.user_id, request.get_answer()), (None, None, None))

    def test_id_is_read_only(self):
        request = SupportRequest(7, "Вопрос", 42)
        self.assertEqual(request.id, 7)
        with self.assertRaises(AttributeError):
            request.id = 8

    def test_text_is_read_only(self):
        request = SupportRequest(7, "Вопрос", 42)
        self.assertEqual(request.text, "Вопрос")
        with self.assertRaises(AttributeError):
            request.text = "Другой"

    def test_user_id_is_read_only(self):
        request = SupportRequest(7, "Вопрос", 42)
        self.assertEqual(request.user_id, 42)
        with self.assertRaises(AttributeError):
            request.user_id = 43

    def test_set_answer_replaces_previous_answer(self):
        request = SupportRequest(7, "Вопрос", 42, "Старый ответ")
        request.set_answer("Новый ответ")
        self.assertEqual(request.get_answer(), "Новый ответ")

    def test_rejects_blank_text_immediately(self):
        for text in ("", " ", "\u2003"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                SupportRequest(0, text, 42)

    def test_rejects_negative_request_id_immediately(self):
        with self.assertRaises(ValueError):
            SupportRequest(-1, "Вопрос", 42)

    def test_rejects_nonpositive_author_id_immediately(self):
        for user_id in (0, -1):
            with self.subTest(user_id=user_id), self.assertRaises(ValueError):
                SupportRequest(0, "Вопрос", user_id)

    def test_new_request_requires_text_and_author(self):
        for text, user_id in ((None, 42), ("Вопрос", None), (None, None)):
            with self.subTest(text=text, user_id=user_id), self.assertRaises(ValueError):
                SupportRequest(0, text, user_id)

    def test_id_reference_loads_all_fields_only_once(self):
        self.storage.get_support_request.return_value = SupportRequest(7, "Вопрос", 42, "Ответ")
        request = SupportRequest(7, storage=self.storage)
        self.assertEqual((request.text, request.user_id, request.get_answer(), request.text),
                         ("Вопрос", 42, "Ответ", "Вопрос"))
        self.storage.get_support_request.assert_called_once_with(7)

    def test_partial_reference_loads_missing_fields(self):
        self.storage.get_support_request.return_value = SupportRequest(7, "Вопрос", 42, "Ответ")
        request = SupportRequest(7, text="Вопрос", storage=self.storage)
        self.assertEqual((request.user_id, request.get_answer()), (42, "Ответ"))
        self.storage.get_support_request.assert_called_once_with(7)

    def test_pending_answer_does_not_reload_reference(self):
        self.storage.get_support_request.return_value = SupportRequest(7, "Вопрос", 42)
        request = SupportRequest(7, storage=self.storage)
        self.assertEqual((request.get_answer(), request.get_answer()), (None, None))
        self.storage.get_support_request.assert_called_once_with(7)

    def test_reference_rejects_loaded_request_with_other_id(self):
        self.storage.get_support_request.return_value = SupportRequest(8, "Вопрос", 42)
        with self.assertRaises(ValueError):
            SupportRequest(7, storage=self.storage).get_answer()

    def test_reference_rejects_another_unloaded_reference(self):
        self.storage.get_support_request.return_value = SupportRequest(7, storage=self.storage)
        with self.assertRaises(ValueError):
            SupportRequest(7, storage=self.storage).text

    def test_reference_propagates_storage_lookup_error(self):
        self.storage.get_support_request.side_effect = KeyError(7)
        with self.assertRaises(KeyError):
            SupportRequest(7, storage=self.storage).text

    def test_set_answer_on_reference_loads_existing_fields_first(self):
        self.storage.get_support_request.return_value = SupportRequest(7, "Вопрос", 42)
        request = SupportRequest(7, storage=self.storage)
        request.set_answer("Ответ")
        self.assertEqual((request.text, request.user_id, request.get_answer()), ("Вопрос", 42, "Ответ"))
        self.storage.get_support_request.assert_called_once_with(7)
