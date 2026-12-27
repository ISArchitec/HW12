from unittest.mock import DEFAULT

from test.integration.handler_test_case import HandlerTestCase


class ServerErrorTest(HandlerTestCase):
    def register(self):
        status, headers, body = self.request("POST", "/register", b'{"name":"Leia","password":"example"}')
        return status, headers.get_content_type(), body

    def test_factory_failure_returns_generic_json_and_allows_retry(self):
        self.factory.create.side_effect = [TypeError("internal detail"), DEFAULT]
        self.scenario.run.return_value = "Учётная запись создана."
        self.assertEqual(self.register(), (500, "application/json", {"error": "Внутренняя ошибка сервера."}))
        self.assertEqual(self.register()[0], 201)

    def test_scenario_failure_returns_generic_json_and_allows_retry(self):
        self.scenario.run.side_effect = [KeyError("internal detail"), "Учётная запись создана."]
        self.assertEqual(self.register(), (500, "application/json", {"error": "Внутренняя ошибка сервера."}))
        self.assertEqual(self.register()[0], 201)
