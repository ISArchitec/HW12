import os
from http.server import BaseHTTPRequestHandler
from threading import BoundedSemaphore

from application import ScenarioFactory
from web_service.error_response import ErrorResponse
from web_service.health_response import HealthResponse
from web_service.registration_request import RegistrationRequest
from web_service.registration_response import RegistrationResponse


ui_port = int(os.getenv("UI_PORT", "8080"))
ui_origins = {f"http://{host}:{ui_port}" for host in ("127.0.0.1", "localhost")}
max_body = 16 * 1024
registration_slots = BoundedSemaphore(4)


class RequestHandler(BaseHTTPRequestHandler):
    timeout = 10

    def __init__(self, *args, factory: ScenarioFactory):
        self._factory = factory
        super().__init__(*args)

    def handle_one_request(self):
        self._response_started = False
        try:
            super().handle_one_request()
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except Exception as error:
            self.close_connection = True
            self.log_error("Unhandled request error: %s", type(error).__name__)
            if not self._response_started:
                self._respond(500, ErrorResponse("Внутренняя ошибка сервера."))

    def _respond(self, code: int, payload: RegistrationResponse | ErrorResponse | HealthResponse | None = None):
        body = payload.to_json() if payload is not None else b""
        self.send_response(code)
        origin = self.headers.get("Origin")
        if origin in ui_origins:
            self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Vary", "Origin")
        self.send_header("Cache-Control", "no-store")
        if code == 204:
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        else:
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
        self._response_started = True
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_OPTIONS(self):
        if self.path not in ("/register", "/health"):
            return self._respond(404, ErrorResponse("Адрес не найден."))
        self._respond(204)

    def do_GET(self):
        if self.path != "/health":
            return self._respond(404, ErrorResponse("Адрес не найден."))
        self._respond(200, HealthResponse("ok"))

    def do_POST(self):
        if self.path != "/register":
            return self._respond(404, ErrorResponse("Адрес не найден."))
        if self.headers.get_content_type() != "application/json":
            return self._respond(415, ErrorResponse("Ожидается JSON."))
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size > max_body:
                return self._respond(413, ErrorResponse("Слишком большой запрос."))
            if size <= 0:
                raise ValueError
            request = RegistrationRequest.from_json(self.rfile.read(size))
            scenario = self._factory.create("register", [request.name, request.password])
        except ValueError:
            return self._respond(400, ErrorResponse("Укажите имя и пароль."))

        try:
            with registration_slots:
                scenario.run()
        except UnicodeError:
            return self._respond(400, ErrorResponse("Некорректная строка."))
        except ValueError:
            return self._respond(409, ErrorResponse("Это имя уже занято."))
        except RuntimeError:
            return self._respond(503, ErrorResponse("Регистрация временно недоступна."))
        except OSError:
            return self._respond(503, ErrorResponse("Хранилище недоступно. Попробуйте позже."))
        self._respond(201, RegistrationResponse("Учётная запись создана."))
