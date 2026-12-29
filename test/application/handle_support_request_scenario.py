import unittest
from unittest.mock import Mock

from application.handle_support_request_scenario import HandleSupportRequestScenario
from support.i_support_request_storage import ISupportRequestStorage
from support.support_request import SupportRequest


class HandleSupportRequestScenarioTest(unittest.TestCase):
    def setUp(self):
        self.requests = Mock(spec=ISupportRequestStorage)
        self.request = SupportRequest(11, "Нужна помощь", 42)

    def scenario(self, *parameters: str) -> HandleSupportRequestScenario:
        return HandleSupportRequestScenario(self.requests, list(parameters))

    def test_requires_exactly_three_parameters(self):
        for parameters in ((), ["42"], ["42", "11"], ["42", "11", "ответ", "extra"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_malformed_and_out_of_range_ids(self):
        for index in range(2):
            for value in ("", "-1", "0", "abc", str(2**63)):
                parameters = ["42", "11", "ответ"]
                parameters[index] = value
                with self.subTest(index=index, value=value[:20]), self.assertRaises(ValueError):
                    self.scenario(*parameters)

    def test_rejects_blank_answer(self):
        with self.assertRaises(ValueError):
            self.scenario(["42", "11", " "]).run()

    def test_unknown_request_raises(self):
        self.requests.get_support_request.return_value = None
        with self.assertRaises(KeyError):
            self.scenario("42", "11", "ответ").run()

    def test_saves_answer(self):
        self.requests.get_support_request.return_value = self.request
        self.scenario("42", "11", "Письмо получено.").run()
        self.assertEqual(self.request.get_answer(), "Письмо получено.")
        self.requests.save.assert_called_once_with(self.request)
