import json
import os
import re
from collections.abc import Callable
from contextlib import AbstractContextManager
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qsl, unquote

from application import IApplicationSubscriber, ScenarioFactory
from web_service.application_subscriber import ApplicationSubscriber
from web_service._sessions import end_session, end_sessions, session_user_id, start_session
from web_service.book_details_request import BookDetailsRequest
from web_service.book_details_response import BookDetailsResponse
from web_service.book_search_request import BookSearchRequest
from web_service.book_search_response import BookSearchResponse
from web_service.cart_request import CartRequest
from web_service.credentials_request import CredentialsRequest
from web_service.error_response import ErrorResponse
from web_service.health_response import HealthResponse
from web_service.image_response import ImageResponse
from web_service.own_reviews_response import OwnReviewsResponse
from web_service.profile_change_request import ProfileChangeRequest
from web_service.registration_response import RegistrationResponse
from web_service.review_request import ReviewRequest
from web_service.session_response import SessionResponse
from web_service.support_request_request import SupportRequestRequest
from web_service.support_requests_response import SupportRequestsResponse
from web_service.wish_list_request import WishListRequest
from web_service.wish_lists_response import WishListsResponse


ui_port = int(os.getenv("UI_PORT", "8080"))
ui_origins = {f"http://{host}:{ui_port}" for host in ("127.0.0.1", "localhost")}
max_body = 16 * 1024
book_paths = ("/books/search", "/books/details", "/books/reviews")
profile_commands = {
    "/profile/remove": ("remove_user", None),
    "/profile/name": ("change_name", "new_name"),
    "/profile/password": ("change_password", "new_password"),
}


class RequestHandler(BaseHTTPRequestHandler):
    timeout = 10

    def __init__(
        self, *args, factory_builder: Callable[[IApplicationSubscriber], ScenarioFactory],
        load_user_id: Callable[[str], int | None],
        load_user_name: Callable[[int], str | None],
        transaction: Callable[..., AbstractContextManager[Callable[[], None]]],
        load_image: Callable[[str], tuple[str, bytes]],
    ):
        self._load_user_id = load_user_id
        self._load_user_name = load_user_name
        self._transaction = transaction
        self._load_image = load_image
        self._subscriber = ApplicationSubscriber()
        self._factory = factory_builder(self._subscriber)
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
        payload: BookDetailsResponse | BookSearchResponse | ImageResponse | OwnReviewsResponse | SupportRequestsResponse | WishListsResponse | RegistrationResponse | SessionResponse | ErrorResponse | HealthResponse | None = None,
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
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        else:
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
        self._response_started = True
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_OPTIONS(self):
        if self.path not in ("/register", "/login", "/logout", *book_paths, "/session", "/health", "/profile/reviews", "/profile/wish-lists", "/profile/support-requests", "/profile/cart/items", *profile_commands) and not self.path.startswith("/profile/reviews/"):
            return self._respond(404, ErrorResponse("Адрес не найден."))
        self._respond(204)

    def do_GET(self):
        path, separator, query = self.path.partition("?")
        if path == "/profile/support-requests":
            if separator:
                return self._respond(400, ErrorResponse("Некорректный запрос."))
            try:
                with self._transaction(write=False):
                    user_id = session_user_id(self.headers.get("Cookie", ""))
                    if user_id is None or self._load_user_name(user_id) is None:
                        return self._respond(401, ErrorResponse("Нет активного сеанса."))
                    self._factory.create("support_requests", [str(user_id), "list"]).run()
            except PermissionError:
                return self._respond(401, ErrorResponse("Нет активного сеанса."))
            except OSError:
                return self._respond(503, ErrorResponse("Хранилище недоступно. Попробуйте позже."))
            return self._respond(200, self._subscriber.support_requests_response)
        if path == "/profile/wish-lists":
            if separator:
                return self._respond(400, ErrorResponse("Некорректный запрос."))
            try:
                with self._transaction(write=False):
                    user_id = session_user_id(self.headers.get("Cookie", ""))
                    if user_id is None or self._load_user_name(user_id) is None:
                        return self._respond(401, ErrorResponse("Нет активного сеанса."))
                    self._factory.create("wish_lists", [str(user_id), "list"]).run()
            except PermissionError:
                return self._respond(401, ErrorResponse("Нет активного сеанса."))
            except OSError:
                return self._respond(503, ErrorResponse("Хранилище недоступно. Попробуйте позже."))
            return self._respond(200, self._subscriber.wish_lists_response)
        if path == "/profile/reviews":
            book_id = None
            if separator:
                try:
                    if len(query) > 100:
                        raise ValueError("Query is too long")
                    filters = parse_qsl(query, keep_blank_values=True, max_num_fields=1)
                    if len(filters) != 1 or filters[0][0] != "book_id":
                        raise ValueError("Expected one book ID")
                    book_id = filters[0][1]
                    if len(book_id) > 19 or not book_id.isascii() or not book_id.isdecimal() or not 0 < int(book_id) < 2**63:
                        raise ValueError("Invalid book ID")
                except ValueError:
                    return self._respond(400, ErrorResponse("Укажите номер книги."))
            try:
                with self._transaction(write=False):
                    user_id = session_user_id(self.headers.get("Cookie", ""))
                    if user_id is None or self._load_user_name(user_id) is None:
                        return self._respond(401, ErrorResponse("Нет активного сеанса."))
                    parameters = [str(user_id), book_id] if book_id is not None else [str(user_id)]
                    self._factory.create("own_reviews", parameters).run()
            except PermissionError:
                return self._respond(401, ErrorResponse("Нет активного сеанса."))
            except OSError:
                return self._respond(503, ErrorResponse("Хранилище недоступно. Попробуйте позже."))
            return self._respond(200, self._subscriber.own_reviews_response)
        if self.path.startswith("/images/"):
            name = unquote(self.path[len("/images/"):])
            if not name or name in (".", "..") or "/" in name or "\\" in name:
                return self._respond(404, ErrorResponse("Изображение не найдено."))
            try:
                with self._transaction(write=False):
                    user_id = session_user_id(self.headers.get("Cookie", ""))
                    if user_id is None or self._load_user_name(user_id) is None:
                        return self._respond(401, ErrorResponse("Нет активного сеанса."))
                    media_type, content = self._load_image(name)
            except KeyError:
                return self._respond(404, ErrorResponse("Изображение не найдено."))
            except OSError:
                return self._respond(503, ErrorResponse("Хранилище недоступно. Попробуйте позже."))
            return self._respond(200, ImageResponse(media_type, content))
        if self.path == "/session":
            cookie = self.headers.get("Cookie", "")
            try:
                with self._transaction(write=False):
                    user_id = session_user_id(cookie)
                    name = self._load_user_name(user_id) if user_id is not None else None
            except OSError:
                return self._respond(503, ErrorResponse("Хранилище недоступно. Попробуйте позже."))
            if name is None or session_user_id(cookie) != user_id:
                return self._respond(401, ErrorResponse("Нет активного сеанса."))
            return self._respond(200, SessionResponse(name))
        if self.path != "/health":
            return self._respond(404, ErrorResponse("Адрес не найден."))
        self._respond(200, HealthResponse("ok"))

    def do_DELETE(self):
        if not self.path.startswith("/profile/reviews/"):
            return self._respond(404, ErrorResponse("Адрес не найден."))
        match = re.fullmatch(r"/profile/reviews/([0-9]+)", self.path)
        if match is None or len(match[1]) > 19 or not 0 < int(match[1]) < 2**63:
            return self._respond(400, ErrorResponse("Укажите номер отзыва."))
        origin = self.headers.get("Origin")
        if origin and origin not in ui_origins:
            return self._respond(403, ErrorResponse("Недопустимый источник запроса."))
        try:
            with self._transaction(write=True):
                user_id = session_user_id(self.headers.get("Cookie", ""))
                if user_id is None or self._load_user_name(user_id) is None:
                    return self._respond(401, ErrorResponse("Нет активного сеанса."))
                self._factory.create("delete_review", [str(user_id), match[1]]).run()
        except KeyError:
            return self._respond(404, ErrorResponse("Отзыв не найден."))
        except PermissionError:
            return self._respond(403, ErrorResponse("Этот отзыв нельзя удалить."))
        except OSError:
            return self._respond(503, ErrorResponse("Хранилище недоступно. Попробуйте позже."))
        return self._respond(200, RegistrationResponse("Отзыв удалён."))

    def do_POST(self):
        if self.path not in ("/register", "/login", "/logout", *book_paths, "/profile/wish-lists", "/profile/support-requests", "/profile/cart/items", *profile_commands):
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
            body = self.rfile.read(size)
            if self.path == "/logout":
                if json.loads(body.decode("utf-8")) != {}:
                    raise ValueError
                cookie = end_session(self.headers.get("Cookie", ""))
                return self._respond(200, RegistrationResponse("Вы вышли из системы."), cookie=cookie)
        except (ValueError, RecursionError):
            return self._respond(400, ErrorResponse("Некорректный запрос."))

        try:
            with self._transaction(write=self.path not in ("/books/search", "/books/details")) as commit:
                if self.path in book_paths:
                    code, response, cookie = self._handle_books(body)
                elif self.path == "/profile/wish-lists":
                    code, response, cookie = self._manage_wish_lists(body)
                elif self.path == "/profile/support-requests":
                    code, response, cookie = self._manage_support_requests(body)
                elif self.path == "/profile/cart/items":
                    code, response, cookie = self._add_to_cart(body)
                elif self.path in profile_commands:
                    code, response, cookie = self._change_profile(body, commit)
                else:
                    code, response, cookie = self._authenticate(body, commit)
        except UnicodeError:
            return self._respond(400, ErrorResponse("Некорректная строка."))
        except KeyError:
            if self.path == "/profile/wish-lists":
                return self._respond(404, ErrorResponse("Список или издание не найдены."))
            raise
        except FileExistsError:
            return self._respond(409, ErrorResponse("Это имя уже занято."))
        except PermissionError:
            if self.path in ("/profile/wish-lists", "/profile/support-requests"):
                return self._respond(401, ErrorResponse("Нет активного сеанса."))
            if self.path in profile_commands:
                if session_user_id(self.headers.get("Cookie", "")) is None:
                    return self._respond(401, ErrorResponse("Нет активного сеанса."))
                return self._respond(403, ErrorResponse("Неверный текущий пароль."))
            return self._respond(401, ErrorResponse("Неверное имя или пароль."))
        except RuntimeError:
            return self._respond(503, ErrorResponse("Сервис временно недоступен."))
        except OSError:
            return self._respond(503, ErrorResponse("Хранилище недоступно. Попробуйте позже."))
        self._respond(code, response, cookie=cookie)

    def _add_to_cart(self, body: bytes):
        user_id = session_user_id(self.headers.get("Cookie", ""))
        if user_id is None or self._load_user_name(user_id) is None:
            return 401, ErrorResponse("Нет активного сеанса."), None
        try:
            request = CartRequest.from_json(body)
            scenario = self._factory.create(
                "add_to_cart", [str(user_id), str(request.book_id), str(request.quantity)]
            )
        except ValueError:
            return 400, ErrorResponse("Проверьте номер книги и количество."), None
        try:
            scenario.run()
        except KeyError:
            return 404, ErrorResponse("Издание не найдено."), None
        except PermissionError:
            return 401, ErrorResponse("Нет активного сеанса."), None
        except ValueError as error:
            if str(error) not in ("Book has no actual offer", "Not enough books available"):
                raise
            return 409, ErrorResponse("Книга или указанное количество недоступны."), None
        return 200, RegistrationResponse("Книга добавлена в корзину."), None

    def _manage_support_requests(self, body: bytes):
        user_id = session_user_id(self.headers.get("Cookie", ""))
        if user_id is None or self._load_user_name(user_id) is None:
            return 401, ErrorResponse("Нет активного сеанса."), None
        try:
            request = SupportRequestRequest.from_json(body)
            scenario = self._factory.create("support_requests", [str(user_id), "create", request.text])
        except ValueError:
            return 400, ErrorResponse("Введите текст обращения."), None
        scenario.run()
        return 201, RegistrationResponse("Обращение отправлено."), None

    def _manage_wish_lists(self, body: bytes):
        user_id = session_user_id(self.headers.get("Cookie", ""))
        if user_id is None or self._load_user_name(user_id) is None:
            return 401, ErrorResponse("Нет активного сеанса."), None
        try:
            request = WishListRequest.from_json(body)
            parameters = [str(user_id), request.action, request.name]
            if request.book_id is not None:
                parameters.append(str(request.book_id))
            scenario = self._factory.create("wish_lists", parameters)
        except ValueError:
            return 400, ErrorResponse("Проверьте название списка и номер книги."), None
        scenario.run()
        message = {
            "create": "Список создан.",
            "add": "Книга добавлена в список.",
            "remove_book": "Книга удалена из списка.",
            "delete": "Список удалён.",
        }[request.action]
        return (201 if request.action == "create" else 200), RegistrationResponse(message), None

    def _handle_books(self, body: bytes):
        user_id = session_user_id(self.headers.get("Cookie", ""))
        if user_id is None or self._load_user_name(user_id) is None:
            return 401, ErrorResponse("Нет активного сеанса."), None
        if self.path == "/books/reviews":
            try:
                request = ReviewRequest.from_json(body)
                scenario = self._factory.create("add_review", [str(user_id), str(request.id), request.text, str(request.rating)])
            except ValueError:
                return 400, ErrorResponse("Проверьте текст отзыва и оценку."), None
            try:
                scenario.run()
            except KeyError:
                return 404, ErrorResponse("Издание не найдено."), None
            return 201, RegistrationResponse("Отзыв отправлен на проверку."), None
        if self.path == "/books/details":
            try:
                details = BookDetailsRequest.from_json(body)
                scenario = self._factory.create("open_book", [str(details.id)])
            except ValueError:
                return 400, ErrorResponse("Укажите номер издания."), None
            try:
                scenario.run()
            except KeyError:
                return 404, ErrorResponse("Издание не найдено."), None
            return 200, self._subscriber.book_details_response, None

        try:
            request = BookSearchRequest.from_json(body)
            scenario = self._factory.create("search_books", [request.name])
        except ValueError:
            return 400, ErrorResponse("Введите поисковый запрос."), None

        scenario.run()
        return 200, self._subscriber.book_search_response, None

    def _authenticate(self, body: bytes, commit: Callable[[], None]):
        try:
            request = CredentialsRequest.from_json(body)
            scenario = self._factory.create(self.path[1:], [request.name, request.password])
        except ValueError:
            return 400, ErrorResponse("Укажите имя и пароль."), None

        try:
            scenario.run()
        except UnicodeError:
            raise
        except ValueError:
            if self.path != "/register":
                raise
            raise FileExistsError("Name already taken")
        if self.path == "/register":
            return 201, RegistrationResponse("Учётная запись создана."), None

        name = request.name.strip()
        user_id = self._load_user_id(name)
        if user_id is None:
            raise PermissionError("User not found")
        cookie = start_session(user_id, self.headers.get("Cookie", ""), commit)
        return 200, SessionResponse(name), cookie

    def _change_profile(self, body: bytes, commit: Callable[[], None]):
        previous = self.headers.get("Cookie", "")
        user_id = session_user_id(previous)
        if user_id is None:
            return 401, ErrorResponse("Нет активного сеанса."), None
        name = self._load_user_name(user_id)
        if name is None:
            return 401, ErrorResponse("Нет активного сеанса."), None
        command, field_name = profile_commands[self.path]
        try:
            request = ProfileChangeRequest.from_json(body, field_name)
            parameters = [name, request.current_password]
            if field_name is not None:
                parameters.append(request.new_value)
            scenario = self._factory.create(command, parameters)
        except ValueError:
            return 400, ErrorResponse("Проверьте заполнение полей."), None

        if command == "remove_user":
            scenario.run()
            return 200, RegistrationResponse("Учётная запись удалена."), end_sessions(user_id, commit)

        updated_name = request.new_value.strip() if command == "change_name" else name
        updated_password = request.new_value if command == "change_password" else request.current_password
        login = json.dumps({"name": updated_name, "password": updated_password}, ensure_ascii=False, separators=(",", ":"))
        if len(login.encode("utf-8")) > max_body:
            return 413, ErrorResponse("Имя и пароль слишком длинные для входа."), None

        scenario.run()
        cookie = None
        if command == "change_password":
            cookie = start_session(user_id, previous, commit, revoke_others=True)
        return 200, SessionResponse(updated_name), cookie
