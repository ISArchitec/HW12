import hashlib
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from account import User
from account.sqlite_user_storage import SQLiteUserStorage
from application import ScenarioFactory

root = Path(__file__).resolve().parents[2]
ui_port = "19871"
origin = f"http://127.0.0.1:{ui_port}"


class RegistrationTest(unittest.TestCase):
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

    def post(self, payload, content_type="application/json"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        return self.request("POST", "/register", body, **{"Content-Type": content_type})

    def register(self, name, password="book secret"):
        return self.post({"name": name, "password": password})

    def users(self):
        with closing(sqlite3.connect(self.database)) as db:
            return db.execute("SELECT name, password_hash FROM users ORDER BY id").fetchall()

    def test_registration_returns_json_and_stores_distinct_salted_hashes(self):
        for name in ("  Лея  ", "О'Брайен"):
            status, headers, body = self.register(name)
            self.assertEqual(status, 201)
            self.assertEqual(headers.get_content_type(), "application/json")
            self.assertEqual(headers["Access-Control-Allow-Origin"], origin)
            self.assertTrue(body["message"])
            self.assertNotIn("book secret", str(body))
        users = self.users()
        self.assertEqual([name for name, _ in users], ["Лея", "О'Брайен"])
        self.assertNotEqual(users[0][1], users[1][1])
        for _, stored in users:
            self.assertTrue(stored)
            self.assertNotIn("book secret", stored)

    def test_duplicate_after_restart_keeps_original_account(self):
        self.assertEqual(self.register("Люк")[0], 201)
        original = self.users()
        self.stop_api(self.api)
        self.start_api()
        status, _, body = self.register(" Люк ", "another password")
        self.assertEqual(status, 409)
        self.assertTrue(body["error"])
        self.assertEqual(self.users(), original)

    def test_concurrent_registrations_create_one_account(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = [result[0] for result in pool.map(self.register, ["Хан", "Хан"])]
        self.assertEqual(sorted(statuses), [201, 409])
        self.assertEqual(len(self.users()), 1)

    def test_bad_json_missing_fields_and_invalid_values_create_no_account(self):
        for payload in (b"{", b"\xff", [], None, {}, {"name": "a"}, {"password": "b"}):
            with self.subTest(payload=payload):
                status, _, body = self.post(payload)
                self.assertEqual(status, 400)
                self.assertTrue(body["error"])
        for field in ("name", "password"):
            for value in ("", " \t ", None, 1, True, [], {}, "\ud800"):
                with self.subTest(field=field, value=value):
                    payload = {"name": "a", "password": "b"}
                    payload[field] = value
                    self.assertEqual(self.post(payload)[0], 400)
        self.assertEqual(self.users(), [])

    def test_request_size_limit_in_bytes(self):
        payload = b'{"name":"a","password":"b"}'.ljust(16 * 1024)
        self.assertEqual(self.post(payload)[0], 201)
        self.assertEqual(self.post(payload + b" ")[0], 413)

    def test_non_json_content_type_is_rejected(self):
        status, _, body = self.post({"name": "a", "password": "b"}, "text/plain")
        self.assertEqual(status, 415)
        self.assertTrue(body["error"])

    def test_ui_can_preflight_json_post(self):
        status, headers, _ = self.request("OPTIONS", "/register", **{
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
        self.assertIn(status, (200, 204))
        self.assertEqual(headers["Access-Control-Allow-Origin"], origin)
        self.assertIn("POST", headers["Access-Control-Allow-Methods"])
        self.assertIn("content-type", headers["Access-Control-Allow-Headers"].lower())

    def test_unavailable_database_returns_json_error(self):
        self.database.rename(self.database.with_suffix(".offline"))
        self.database.mkdir()
        status, _, body = self.register("Рей")
        self.assertEqual(status, 503)
        self.assertTrue(body["error"])

    def test_password_spaces_are_preserved_by_scrypt(self):
        password = "  Йода  "
        self.assertEqual(self.register("Рей", password)[0], 201)
        algorithm, n, r, p, salt, digest = self.users()[0][1].split("$")
        self.assertEqual(algorithm, "scrypt")
        expected = hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p),
            maxmem=64 * 1024**2,
        )
        self.assertEqual(digest, expected.hex())

    def test_scrypt_failure_raises_runtime_error_without_creating_user(self):
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            scenario = ScenarioFactory(SQLiteUserStorage()).create("register", ["Финн", "book secret"])
            with patch("hashlib.scrypt", side_effect=ValueError), self.assertRaises(RuntimeError):
                scenario.run()
        self.assertEqual(self.users(), [])

    def test_public_scenario_registers_without_returning_user(self):
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            scenario = ScenarioFactory(SQLiteUserStorage()).create("register", ["Финн", "book secret"])
            self.assertIsNone(scenario.run())
        self.assertEqual([name for name, _ in self.users()], ["Финн"])


class SQLiteUserStorageTest(unittest.TestCase):
    def test_create_and_lookup_require_unique_name_and_matching_hash(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, DB_PATH=str(Path(directory) / "users.sqlite3")
        ):
            storage = SQLiteUserStorage()
            user = storage.create_user("Лея", "hash-1")
            self.assertEqual(user, User(name="Лея", id=1))
            self.assertIsNone(storage.create_user("Лея", "hash-2"))
            self.assertEqual(storage.get_user("Лея", "hash-1"), user)
            self.assertIsNone(storage.get_user("Лея", "hash-2"))
            self.assertIsNone(storage.get_user("Хан", "hash-1"))
