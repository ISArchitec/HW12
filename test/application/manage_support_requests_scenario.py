import unittest
from unittest.mock import Mock

from account import IUserStorage, User
from application.i_application_subscriber import IApplicationSubscriber
from application.manage_support_requests_scenario import ManageSupportRequestsScenario
from support.i_support_request_storage import ISupportRequestStorage
from support.support_request import SupportRequest


class ManageSupportRequestsScenarioTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.requests = Mock(spec=ISupportRequestStorage)
        self.subscriber = Mock(spec=IApplicationSubscriber)
        self.user = User("Лея", 42, "hash")
        self.users.get_user_by_id.return_value = self.user

    def scenario(self, *parameters: str) -> ManageSupportRequestsScenario:
        return ManageSupportRequestsScenario(self.users, self.requests, list(parameters), self.subscriber)

    def test_create_adds_trimmed_request_owned_by_current_user_and_saves_it(self):
        self.scenario("42", "create", "  Нужна помощь ✨  ").run()
        request, = self.user.get_support_requests()
        self.assertEqual((request.id, request.text, request.user_id), (0, "Нужна помощь ✨", 42))
        self.requests.save.assert_called_once_with(request)

    def test_create_keeps_existing_reference_unloaded(self):
        previous = SupportRequest(7, storage=self.requests)
        self.users.get_user_by_id.return_value = User("Лея", 42, support_requests=(previous,))
        self.scenario("42", "create", "Новый вопрос").run()
        self.assertEqual([request.id for request in self.users.get_user_by_id.return_value.get_support_requests()], [7, 0])
        self.requests.get_support_request.assert_not_called()

    def test_create_leaves_user_storage_save_to_other_operations(self):
        self.scenario("42", "create", "Вопрос").run()
        self.requests.save.assert_called_once()
        self.users.save.assert_not_called()

    def test_list_sends_own_references_without_loading_their_fields(self):
        reference = SupportRequest(7, storage=self.requests)
        self.users.get_user_by_id.return_value = User("Лея", 42, support_requests=(reference,))
        self.scenario("42", "list").run()
        self.subscriber.on_support_requests_found.assert_called_once_with((reference,))
        self.requests.get_support_request.assert_not_called()

    def test_list_uses_user_history_instead_of_global_request_list(self):
        self.scenario("42", "list").run()
        self.users.get_user_by_id.assert_called_once_with(42)
        self.requests.get_support_requests.assert_not_called()

    def test_list_empty_history_notifies_subscriber_with_empty_collection(self):
        self.scenario("42", "list").run()
        self.subscriber.on_support_requests_found.assert_called_once_with(())

    def test_list_rejects_missing_user_without_notifying_subscriber(self):
        self.users.get_user_by_id.return_value = None
        with self.assertRaises(PermissionError):
            self.scenario("42", "list").run()
        self.subscriber.on_support_requests_found.assert_not_called()

    def test_create_rejects_missing_user_without_saving_request(self):
        self.users.get_user_by_id.return_value = None
        with self.assertRaises(PermissionError):
            self.scenario("42", "create", "Вопрос").run()
        self.requests.save.assert_not_called()

    def test_rejects_zero_user_id_before_loading_user(self):
        with self.assertRaises(ValueError):
            self.scenario("0", "list")
        self.users.get_user_by_id.assert_not_called()

    def test_rejects_negative_user_id(self):
        with self.assertRaises(ValueError):
            self.scenario("-1", "list")

    def test_rejects_non_ascii_decimal_user_id(self):
        with self.assertRaises(ValueError):
            self.scenario("٤٢", "list")

    def test_rejects_overflow_user_id(self):
        with self.assertRaises(ValueError):
            self.scenario(str(2**63), "list")

    def test_rejects_overlong_user_id_before_integer_conversion(self):
        with self.assertRaises(ValueError):
            self.scenario("9" * 4301, "list")

    def test_rejects_malformed_user_id(self):
        with self.assertRaises(ValueError):
            self.scenario("forty-two", "list")

    def test_rejects_missing_parameters(self):
        with self.assertRaises(ValueError):
            self.scenario()

    def test_rejects_unknown_action(self):
        with self.assertRaises(ValueError):
            self.scenario("42", "delete")

    def test_list_rejects_extra_parameter(self):
        with self.assertRaises(ValueError):
            self.scenario("42", "list", "Вопрос")

    def test_create_requires_text_parameter(self):
        with self.assertRaises(ValueError):
            self.scenario("42", "create")

    def test_create_rejects_extra_parameter(self):
        with self.assertRaises(ValueError):
            self.scenario("42", "create", "Вопрос", "лишнее")

    def test_create_rejects_empty_text(self):
        with self.assertRaises(ValueError):
            self.scenario("42", "create", "")

    def test_create_rejects_ascii_whitespace_text(self):
        with self.assertRaises(ValueError):
            self.scenario("42", "create", " \t ")

    def test_create_rejects_unicode_whitespace_text(self):
        with self.assertRaises(ValueError):
            self.scenario("42", "create", "\u2003")

    def test_storage_failure_is_propagated(self):
        self.requests.save.side_effect = OSError("offline")
        with self.assertRaises(OSError):
            self.scenario("42", "create", "Вопрос").run()
        self.assertEqual(self.user.get_support_requests()[0].id, 0)

    def test_rejected_add_does_not_save_request(self):
        user = Mock(spec=User)
        user.add_support_request.return_value = False
        self.users.get_user_by_id.return_value = user
        with self.assertRaises(ValueError):
            self.scenario("42", "create", "Вопрос").run()
        self.requests.save.assert_not_called()
