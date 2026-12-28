import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path

root = Path(__file__).resolve().parents[2]
ui_port = "19871"
origin = f"http://127.0.0.1:{ui_port}"


class ApiTestCase(unittest.TestCase):
    demo_seed_value = "1"

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "users.sqlite3"
        self.start_api()

    def start_api(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        env = dict(os.environ, DB_PATH=str(self.database), API_PORT=str(self.port), UI_PORT=ui_port)
        env.pop("HW12_SEED_DEMO_DATA", None)
        if self.demo_seed_value is not None:
            env["HW12_SEED_DEMO_DATA"] = self.demo_seed_value
        self.api = subprocess.Popen(
            [sys.executable, "-m", "web_service"],
            cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        self.addCleanup(self.stop_api, self.api)
        deadline = time.monotonic() + 5
        while self.api.poll() is None and time.monotonic() < deadline:
            try:
                status, _, body = self.request("GET", "/health")
            except ConnectionRefusedError:
                time.sleep(0.03)
                continue
            self.assertEqual((status, body), (200, {"status": "ok"}))
            return
        self.fail(f"web_service did not start, exit code: {self.api.poll()}")

    def stop_api(self, process):
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)

    def request(self, method, path, body=None, **headers):
        with closing(HTTPConnection("127.0.0.1", self.port, timeout=10)) as client:
            client.request(method, path, body, {"Origin": origin, **headers})
            response = client.getresponse()
            data = response.read()
            return response.status, response.headers, json.loads(data) if data else None

    def post(self, payload, content_type="application/json", *, path="/register"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        return self.request("POST", path, body, **{"Content-Type": content_type})

    def register(self, name, password="book secret"):
        return self.post({"name": name, "password": password})

    def users(self):
        with closing(sqlite3.connect(self.database)) as db:
            return db.execute("SELECT name, password_hash FROM users ORDER BY id").fetchall()
