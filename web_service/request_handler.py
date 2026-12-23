import os
from http.server import BaseHTTPRequestHandler
from threading import BoundedSemaphore

from application import ScenarioFactory
from web_service._sessions import session_name, start_session
from web_service.credentials_request import CredentialsRequest
from web_service.error_response import ErrorResponse
from web_service.health_response import HealthResponse
from web_service.registration_response import RegistrationResponse
from web_service.session_response import SessionResponse


ui_port = int(os.getenv("UI_PORT", "8080"))
ui_origins = {f"http://{host}:{ui_port}" for host in ("127.0.0.1", "localhost")}
max_body = 16 * 1024
credential_slots = BoundedSemaphore(4)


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

    def _respond(
        self,
        code: int,
        payload: RegistrationResponse | SessionResponse | ErrorResponse | HealthResponse | None = None,
        *,
        cookie: str | None = None,
    ):
        body = payload.to_json() if payload is not None else b""
        self.send_response(code)
        origin = self.headers.get("Origin")
        if origin in ui_origins:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Credentials", "true")
        if cookie:
            self.send_header("Set-Cookie", cookie)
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
        if self.path not in ("/register", "/login", "/session", "/health"):
            return self._respond(404, ErrorResponse("Адрес не найден."))
        self._respond(204)

    def do_GET(self):
        if self.path == "/session":
            name = session_name(self.headers.get("Cookie", ""))
            if name is None:
                return self._respond(401, ErrorResponse("Нет активного сеанса."))
            return self._respond(200, SessionResponse(name))
        if self.path != "/health":
            return self._respond(404, ErrorResponse("Адрес не найден."))
        self._respond(200, HealthResponse("ok"))

    def do_POST(self):
        if self.path not in ("/register", "/login"):
            return self._respond(404, ErrorResponse("Адрес не найден."))
        origin = self.headers.get("Origin")
        if origin and origin not in ui_origins:
            return self._respond(403, ErrorResponse("Недопустимый источник запроса."))
        if self.headers.get_content_type() != "application/json":
            return self._respond(415, ErrorResponse("Ожидается JSON."))
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size > max_body:
                return self._respond(413, ErrorResponse("Слишком большой запрос."))
            if size <= 0:
                raise ValueError
            request = CredentialsRequest.from_json(self.rfile.read(size))
            scenario = self._factory.create(self.path[1:], [request.name, request.password])
        except ValueError:
            return self._respond(400, ErrorResponse("Укажите имя и пароль."))

        try:
            with credential_slots:
                scenario.run()
        except UnicodeError:
            return self._respond(400, ErrorResponse("Некорректная строка."))
        except PermissionError:
            return self._respond(401, ErrorResponse("Неверное имя или пароль."))
        except ValueError:
            if self.path != "/register":
                raise
            return self._respond(409, ErrorResponse("Это имя уже занято."))
        except RuntimeError:
            return self._respond(503, ErrorResponse("Сервис временно недоступен."))
        except OSError:
            return self._respond(503, ErrorResponse("Хранилище недоступно. Попробуйте позже."))
        if self.path == "/login":
            name = request.name.strip()
            cookie = start_session(name, self.headers.get("Cookie", ""))
            return self._respond(200, SessionResponse(name), cookie=cookie)
        self._respond(201, RegistrationResponse("Учётная запись создана."))
