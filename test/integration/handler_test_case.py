import json
import unittest
from contextlib import closing, nullcontext
from functools import partial
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest.mock import Mock

from application import IScenario, ScenarioFactory
from web_service.request_handler import RequestHandler


class HandlerTestCase(unittest.TestCase):
    def setUp(self):
        self.factory = Mock(spec=ScenarioFactory)
        self.scenario = Mock(spec=IScenario)
        self.scenario.run.return_value = None
        self.factory.create.return_value = self.scenario
        self.load_user_id = Mock(return_value=17)
        self.load_user_name = Mock(return_value="Leia")
        self.load_image = Mock()
        self.commit = Mock(return_value=None)
        handler = partial(
            RequestHandler, factory_builder=lambda subscriber: self.factory,
            transaction=getattr(self, "transaction", lambda *, write: nullcontext(self.commit)),
            load_user_id=self.load_user_id, load_user_name=self.load_user_name, load_image=self.load_image,
        )
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05})
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, **headers):
        with closing(HTTPConnection(*self.server.server_address, timeout=5)) as client:
            client.request(method, path, body, {"Content-Type": "application/json", **headers})
            response = client.getresponse()
            return response.status, response.headers, json.loads(response.read())
