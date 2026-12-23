import json
import unittest
from contextlib import closing
from functools import partial
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest.mock import DEFAULT, Mock

from application import IScenario, ScenarioFactory
from web_service.request_handler import RequestHandler


class ServerErrorTest(unittest.TestCase):
    def setUp(self):
        self.factory = Mock(spec=ScenarioFactory)
        self.scenario = Mock(spec=IScenario)
        self.factory.create.return_value = self.scenario
        handler = partial(RequestHandler, factory=self.factory)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05})
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def register(self):
        with closing(HTTPConnection(*self.server.server_address, timeout=5)) as client:
            client.request("POST", "/register", b'{"name":"Leia","password":"example"}',
                           {"Content-Type": "application/json"})
            response = client.getresponse()
            return response.status, response.headers.get_content_type(), json.loads(response.read())

    def test_factory_failure_returns_generic_json_and_allows_retry(self):
        self.factory.create.side_effect = [TypeError("internal detail"), DEFAULT]
        self.assertEqual(self.register(), (500, "application/json", {"error": "Внутренняя ошибка сервера."}))
        self.assertEqual(self.register()[0], 201)

    def test_scenario_failure_returns_generic_json_and_allows_retry(self):
        self.scenario.run.side_effect = [KeyError("internal detail"), None]
        self.assertEqual(self.register(), (500, "application/json", {"error": "Внутренняя ошибка сервера."}))
        self.assertEqual(self.register()[0], 201)
