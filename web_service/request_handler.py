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
from web_service.add_book_request import AddBookRequest
from web_service.add_seller_catalog_request import AddSellerCatalogRequest
from web_service.book_details_request import BookDetailsRequest
from web_service.book_details_response import BookDetailsResponse
from web_service.book_search_request import BookSearchRequest
from web_service.book_search_response import BookSearchResponse
from web_service.cart_request import CartRequest
from web_service.credentials_request import CredentialsRequest
from web_service.error_response import ErrorResponse
from web_service.health_response import HealthResponse
from web_service.image_response import ImageResponse
from web_service.moderate_review_request import ModerateReviewRequest
from web_service.own_reviews_response import OwnReviewsResponse
from web_service.pay_order_request import PayOrderRequest
from web_service.profile_change_request import ProfileChangeRequest
from web_service.publish_review_request import PublishReviewRequest
from web_service.registration_response import RegistrationResponse
from web_service.return_books_request import ReturnBooksRequest
from web_service.review_request import ReviewRequest
from web_service.session_response import SessionResponse
from web_service.support_answer_request import SupportAnswerRequest
from web_service.support_request_request import SupportRequestRequest
from web_service.support_requests_response import SupportRequestsResponse
from web_service.wish_list_request import WishListRequest
from web_service.wish_lists_response import WishListsResponse


ui_port = int(os.getenv("UI_PORT", "8080"))
ui_origins = {f"http://{host}:{ui_port}" for host in ("127.0.0.1", "localhost")}
max_body = 16 * 1024


def _review_book_id_from_query(query: str | None) -> str | None:
    if query is None:
        return None
    if len(query) > 100:
        raise OverflowError("Query is too long")
    filters = parse_qsl(query, keep_blank_values=True, max_num_fields=1)
    if len(filters) != 1 or filters[0][0] != "book_id":
        raise ValueError("Expected one book ID")
    book_id = filters[0][1]
    if len(book_id) > 19 or not book_id.isascii() or not book_id.isdecimal() or not 0 < int(book_id) < 2**63:
        raise ValueError("Invalid book ID")
    return book_id


scenario_routes = {
    ("POST", "/register"): {
        "command": "register", "request": CredentialsRequest,
        "parameters": ("request.name", "request.password"),
    },
    ("POST", "/login"): {
        "command": "login", "request": CredentialsRequest,
        "parameters": ("request.name", "request.password"),
    },
    ("POST", "/books/search"): {
        "command": "search_books", "request": BookSearchRequest,
        "parameters": ("request.name",),
    },
    ("POST", "/books/details"): {
        "command": "open_book", "request": BookDetailsRequest,
        "parameters": ("request.id",),
    },
    ("POST", "/books/reviews"): {
        "command": "add_review", "request": ReviewRequest,
        "parameters": ("session.user_id", "request.id", "request.text", "request.rating"),
    },
    ("POST", "/profile/wish-lists"): {
        "command": "wish_lists", "request": WishListRequest,
        "parameters": ("session.user_id", "request.action", "request.name", "request.book_id"),
        "optional_parameters": ("request.book_id",),
    },
    ("POST", "/profile/support-requests"): {
        "command": "support_requests", "request": SupportRequestRequest,
        "parameters": ("session.user_id", "literal.create", "request.text"),
    },
    ("POST", "/profile/cart/items"): {
        "command": "add_to_cart", "request": CartRequest,
        "parameters": ("session.user_id", "request.book_id", "request.quantity"),
    },
    ("POST", "/profile/remove"): {
        "command": "remove_user", "request": ProfileChangeRequest,
        "request_args": (None,),
        "parameters": ("session.name", "request.current_password"),
    },
    ("POST", "/profile/name"): {
        "command": "change_name", "request": ProfileChangeRequest,
        "request_args": ("new_name",),
        "parameters": ("session.name", "request.current_password", "request.new_value"),
    },
    ("POST", "/profile/password"): {
        "command": "change_password", "request": ProfileChangeRequest,
        "request_args": ("new_password",),
        "parameters": ("session.name", "request.current_password", "request.new_value"),
    },
    ("GET", "/profile/reviews"): {
        "command": "own_reviews", "query_parser": _review_book_id_from_query,
        "parameters": ("session.user_id", "query.book_id"),
        "optional_parameters": ("query.book_id",),
    },
    ("GET", "/profile/wish-lists"): {
        "command": "wish_lists",
        "parameters": ("session.user_id", "literal.list"),
    },
    ("GET", "/profile/support-requests"): {
        "command": "support_requests",
        "parameters": ("session.user_id", "literal.list"),
    },
    ("POST", "/orders/create"): {
        "command": "create_order",
        "parameters": ("session.user_id",),
    },
    ("POST", "/catalogs/create"): {
        "command": "add_seller_catalog", "request": AddSellerCatalogRequest,
        "parameters": ("session.user_id", "request.name"),
    },
    ("POST", "/reviews/professional"): {
        "command": "publish_professional_review", "request": PublishReviewRequest,
        "parameters": ("session.user_id", "request.book_id", "request.text"),
    },
    ("DELETE", "/profile/reviews/"): {
        "command": "delete_review",
        "parameters": ("session.user_id", "path.review_id"),
    },
}
scenario_path_routes = {
    ("POST", r"^/profile/cart/items/([0-9]+)$"): {
        "command": "remove_from_cart",
        "parameters": ("session.user_id", "path.offer_id"),
    },
    ("POST", r"^/orders/([0-9]+)/cancel$"): {
        "command": "cancel_order",
        "parameters": ("session.user_id", "path.order_id"),
    },
    ("POST", r"^/orders/([0-9]+)/pay$"): {
        "command": "pay_order", "request": PayOrderRequest,
        "parameters": ("session.user_id", "path.order_id", "request.method"),
    },
    ("POST", r"^/orders/([0-9]+)/return$"): {
        "command": "return_books", "request": ReturnBooksRequest,
        "parameters": ("session.user_id", "path.order_id", "request.inventory_numbers"),
    },
    ("POST", r"^/catalogs/([0-9]+)/books$"): {
        "command": "add_book_to_catalog", "request": AddBookRequest,
        "parameters": ("session.user_id", "path.catalog_id", "request.book_id"),
    },
    ("POST", r"^/reviews/moderate$"): {
        "command": "moderate_review", "request": ModerateReviewRequest,
        "parameters": ("session.user_id", "request.review_id", "request.action", "request.reason"),
    },
    ("POST", r"^/support-requests/([0-9]+)/answer$"): {
        "command": "handle_support_request", "request": SupportAnswerRequest,
        "parameters": ("session.user_id", "path.request_id", "request.answer"),
    },
    ("POST", r"^/orders/([0-9]+)/check$"): {
        "command": "check_order",
        "parameters": ("session.user_id", "path.order_id"),
    },
}
parse_errors = {
    "register": "Укажите имя и пароль.", "login": "Укажите имя и пароль.",
    "search_books": "Введите поисковый запрос.", "open_book": "Укажите номер издания.",
    "add_review": "Проверьте текст отзыва и оценку.",
    "wish_lists": "Проверьте название списка и номер книги.",
    "support_requests": "Введите текст обращения.",
    "add_to_cart": "Проверьте номер книги и количество.",
    "remove_from_cart": "Проверьте номер книги и предложение.",
    "create_order": "Укажите номер пользователя.",
    "cancel_order": "Укажите номер заказа и предложение.",
    "pay_order": "Проверьте номер заказа и способ оплаты.",
    "return_books": "Проверьте номер заказа и инвентарные номера.",
    "add_seller_catalog": "Проверьте название каталога.",
    "add_book_to_catalog": "Проверьте номер каталога и издание.",
    "publish_professional_review": "Проверьте номер издания и текст рецензии.",
    "moderate_review": "Проверьте номер отзыва и действие модерации.",
    "handle_support_request": "Проверьте номер обращения и ответ.",
    "check_order": "Укажите номер заказа.",
    "remove_user": "Проверьте заполнение полей.",
    "change_name": "Проверьте заполнение полей.",
    "change_password": "Проверьте заполнение полей.",
    "own_reviews": "Укажите номер книги.",
}
scenario_results = {
    ("POST", "register"): {"status": 201, "response": "message"},
    ("POST", "login"): {"status": 200, "response": "session", "name_field": "name", "cookie": "login"},
    ("POST", "search_books"): {"status": 200, "response": "book_search_response"},
    ("POST", "open_book"): {"status": 200, "response": "book_details_response"},
    ("POST", "add_review"): {"status": 201, "response": "message"},
    ("POST", "wish_lists"): {"status": 200, "status_by_action": {"create": 201}, "response": "message"},
    ("POST", "support_requests"): {"status": 201, "response": "message"},
    ("POST", "add_to_cart"): {"status": 200, "response": "message"},
    ("POST", "remove_user"): {"status": 200, "response": "message", "cookie": "remove_user"},
    ("POST", "change_name"): {"status": 200, "response": "session", "name_field": "new_value"},
    ("POST", "change_password"): {"status": 200, "response": "session", "cookie": "change_password"},
    ("GET", "own_reviews"): {"status": 200, "response": "own_reviews_response"},
    ("GET", "wish_lists"): {"status": 200, "response": "wish_lists_response"},
    ("GET", "support_requests"): {"status": 200, "response": "support_requests_response"},
    ("DELETE", "delete_review"): {"status": 200, "response": "message"},
    ("POST", "create_order"): {"status": 200, "response": "message"},
    ("POST", "remove_from_cart"): {"status": 200, "response": "message"},
    ("POST", "cancel_order"): {"status": 200, "response": "message"},
    ("POST", "pay_order"): {"status": 200, "response": "message"},
    ("POST", "return_books"): {"status": 200, "response": "message"},
    ("POST", "add_seller_catalog"): {"status": 200, "response": "message"},
    ("POST", "add_book_to_catalog"): {"status": 200, "response": "message"},
    ("POST", "publish_professional_review"): {"status": 200, "response": "message"},
    ("POST", "moderate_review"): {"status": 200, "response": "message"},
    ("POST", "handle_support_request"): {"status": 200, "response": "message"},
    ("POST", "check_order"): {"status": 200, "response": "message"},
}
scenario_errors = {
    ("add_review", KeyError, None): (404, "Издание не найдено."),
    ("open_book", KeyError, None): (404, "Издание не найдено."),
    ("add_to_cart", KeyError, None): (404, "Издание не найдено."),
    ("delete_review", KeyError, None): (404, "Отзыв не найден."),
    ("wish_lists", KeyError, None): (404, "Список или издание не найдены."),
    ("wish_lists", FileExistsError, None): (409, "Это имя уже занято."),
    ("register", FileExistsError, None): (409, "Это имя уже занято."),
    ("change_name", FileExistsError, None): (409, "Это имя уже занято."),
    ("login", PermissionError, None): (401, "Неверное имя или пароль."),
    ("own_reviews", PermissionError, None): (401, "Нет активного сеанса."),
    ("wish_lists", PermissionError, None): (401, "Нет активного сеанса."),
    ("support_requests", PermissionError, None): (401, "Нет активного сеанса."),
    ("change_name", PermissionError, "Session expired"): (401, "Нет активного сеанса."),
    ("change_password", PermissionError, "Session expired"): (401, "Нет активного сеанса."),
    ("remove_user", PermissionError, "Session expired"): (401, "Нет активного сеанса."),
    ("change_name", PermissionError, None): (403, "Неверный текущий пароль."),
    ("change_password", PermissionError, None): (403, "Неверный текущий пароль."),
    ("remove_user", PermissionError, None): (403, "Неверный текущий пароль."),
    ("delete_review", PermissionError, None): (403, "Этот отзыв нельзя удалить."),
    ("add_to_cart", PermissionError, None): (401, "Нет активного сеанса."),
    ("add_review", PermissionError, "User not found"): (401, "Нет активного сеанса."),
    ("add_to_cart", ValueError, "Book has no actual offer"): (409, "Книга или указанное количество недоступны."),
    ("add_to_cart", ValueError, "Not enough books available"): (409, "Книга или указанное количество недоступны."),
    ("register", ValueError, "Name already taken"): (409, "Это имя уже занято."),
    ("remove_from_cart", KeyError, None): (404, "Предложение не найдено в корзине."),
    ("cancel_order", KeyError, None): (404, "Заказ не найден."),
    ("pay_order", KeyError, None): (404, "Заказ не найден."),
    ("return_books", KeyError, None): (404, "Заказ не найден."),
    ("add_book_to_catalog", KeyError, None): (404, "Каталог не найден."),
    ("moderate_review", KeyError, None): (404, "Отзыв не найден."),
    ("handle_support_request", KeyError, None): (404, "Обращение не найдено."),
    ("check_order", KeyError, None): (404, "Заказ не найден."),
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
        allowed = {path for _, path in scenario_routes} | {"/logout", "/session", "/health"}
        if self.path not in allowed and not self.path.startswith("/profile/reviews/") \
                and not any(re.fullmatch(pattern, self.path) for (_, pattern) in scenario_path_routes):
            return self._respond(404, ErrorResponse("Адрес не найден."))
        self._respond(204)

    def do_GET(self):
        path, separator, query = self.path.partition("?")
        if path.startswith("/images/"):
            name = unquote(path[len("/images/"):])
            if separator or not name or name in (".", "..") or "/" in name or "\\" in name:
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
        if self.path == "/health":
            return self._respond(200, HealthResponse("ok"))
        if ("GET", path) not in scenario_routes:
            return self._respond(404, ErrorResponse("Адрес не найден."))
        if separator and "query_parser" not in scenario_routes["GET", path]:
            return self._respond(400, ErrorResponse("Некорректный запрос."))
        self._dispatch_scenario(scenario_routes["GET", path], "GET", query=query if separator else None)

    def do_DELETE(self):
        if not self.path.startswith("/profile/reviews/"):
            return self._respond(404, ErrorResponse("Адрес не найден."))
        match = re.fullmatch(r"/profile/reviews/([0-9]+)", self.path)
        if match is None or len(match[1]) > 19 or not 0 < int(match[1]) < 2**63:
            return self._respond(400, ErrorResponse("Укажите номер отзыва."))
        origin = self.headers.get("Origin")
        if origin and origin not in ui_origins:
            return self._respond(403, ErrorResponse("Недопустимый источник запроса."))
        self._dispatch_scenario(
            scenario_routes["DELETE", "/profile/reviews/"], "DELETE",
            path_params={"path.review_id": match[1]},
        )

    def do_POST(self):
        if ("POST", self.path) in scenario_routes:
            route = scenario_routes["POST", self.path]
            path_params = None
        elif self.path == "/logout":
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
                if json.loads(body.decode("utf-8")) != {}:
                    raise ValueError
            except (ValueError, RecursionError):
                return self._respond(400, ErrorResponse("Некорректный запрос."))
            except UnicodeError:
                return self._respond(400, ErrorResponse("Некорректная строка."))
            cookie = end_session(self.headers.get("Cookie", ""))
            return self._respond(200, RegistrationResponse("Вы вышли из системы."), cookie=cookie)
        else:
            matched = None
            for (method, pattern), candidate in scenario_path_routes.items():
                match = re.fullmatch(pattern, self.path)
                if match is not None:
                    matched = (candidate, {f"path.group{i + 1}": value for i, value in enumerate(match.groups())})
                    break
            if matched is None:
                return self._respond(404, ErrorResponse("Адрес не найден."))
            route, path_params = matched
            if path_params:
                path_params["path.offer_id"] = path_params.get("path.group1")
                path_params["path.order_id"] = path_params.get("path.group1")
                path_params["path.catalog_id"] = path_params.get("path.group1")
                path_params["path.request_id"] = path_params.get("path.group1")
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
        except (ValueError, RecursionError):
            return self._respond(400, ErrorResponse("Некорректный запрос."))
        except UnicodeError:
            return self._respond(400, ErrorResponse("Некорректная строка."))
        self._dispatch_scenario(route, "POST", body=body, path_params=path_params)

    def _start_login_session(self, name: str, previous: str, commit: Callable[[], None]) -> str:
        user_id = self._load_user_id(name)
        if user_id is None:
            raise PermissionError("User not found")
        return start_session(user_id, previous, commit)

    def _dispatch_scenario(
        self, route: dict, method: str, *, body: bytes | None = None,
        query: str | None = None, path_params: dict[str, str] | None = None,
    ):
        command = route["command"]
        book_id = None
        if "query_parser" in route:
            try:
                book_id = route["query_parser"](query)
            except OverflowError:
                return self._respond(500, ErrorResponse("Внутренняя ошибка сервера."))
            except ValueError:
                return self._respond(400, ErrorResponse(parse_errors[command]))
        write = method != "GET" and command not in ("search_books", "open_book")
        previous = self.headers.get("Cookie", "")
        try:
            with self._transaction(write=write) as commit:
                user_id = None
                name = None
                if command not in ("register", "login"):
                    user_id = session_user_id(previous)
                    name = self._load_user_name(user_id) if user_id is not None else None
                    if name is None:
                        return self._respond(401, ErrorResponse("Нет активного сеанса."))
                try:
                    request_type = route.get("request")
                    request = request_type.from_json(body, *route.get("request_args", ())) if request_type is not None else None
                    values = {
                        "session.user_id": user_id,
                        "session.name": name,
                        "path.review_id": path_params.get("path.review_id") if path_params else None,
                        "path.offer_id": path_params.get("path.offer_id") if path_params else None,
                        "path.order_id": path_params.get("path.order_id") if path_params else None,
                        "path.catalog_id": path_params.get("path.catalog_id") if path_params else None,
                        "path.request_id": path_params.get("path.request_id") if path_params else None,
                        "query.book_id": book_id,
                        "literal.list": "list",
                        "literal.create": "create",
                    }
                    parameters = []
                    for source in route["parameters"]:
                        value = getattr(request, source.removeprefix("request.")) if source.startswith("request.") else values.get(source)
                        if value is None:
                            if source in route.get("optional_parameters", ()):
                                continue
                            raise AssertionError(f"Missing route parameter: {source}")
                        parameters.append(str(value))
                    scenario = self._factory.create(command, parameters)
                except ValueError:
                    return self._respond(400, ErrorResponse(parse_errors[command]))
                if command in ("change_name", "change_password"):
                    updated_name = request.new_value.strip() if command == "change_name" else name
                    updated_password = request.new_value if command == "change_password" else request.current_password
                    login = json.dumps({"name": updated_name, "password": updated_password}, ensure_ascii=False, separators=(",", ":"))
                    if len(login.encode("utf-8")) > max_body:
                        return self._respond(413, ErrorResponse("Имя и пароль слишком длинные для входа."))
                message = scenario.run()
                result = scenario_results[method, command]
                if result["response"] == "message" and message is None:
                    raise ValueError("Scenario returned no success message")
                if result["response"] != "message" and message is not None:
                    raise ValueError("Scenario returned an unexpected message")
                response_name = getattr(request, result["name_field"]).strip() if "name_field" in result else name
                cookie_actions = {
                    "login": lambda: self._start_login_session(response_name, previous, commit),
                    "remove_user": lambda: end_sessions(user_id, commit),
                    "change_password": lambda: start_session(user_id, previous, commit, revoke_others=True),
                }
                cookie_action = result.get("cookie")
                cookie = cookie_actions[cookie_action]() if cookie_action is not None else None
                if result["response"] == "message":
                    response = RegistrationResponse(message)
                elif result["response"] == "session":
                    response = SessionResponse(response_name)
                else:
                    response = getattr(self._subscriber, result["response"])
                code = result["status_by_action"].get(request.action, result["status"]) if "status_by_action" in result else result["status"]
        except UnicodeError:
            return self._respond(400, ErrorResponse("Некорректная строка."))
        except RuntimeError:
            return self._respond(503, ErrorResponse("Сервис временно недоступен."))
        except OSError as error:
            mapped = scenario_errors.get((command, type(error), str(error)))
            if mapped is None:
                mapped = scenario_errors.get((command, type(error), None))
            if mapped is not None:
                return self._respond(mapped[0], ErrorResponse(mapped[1]))
            return self._respond(503, ErrorResponse("Хранилище недоступно. Попробуйте позже."))
        except Exception as error:
            mapped = scenario_errors.get((command, type(error), str(error)))
            if mapped is None:
                mapped = scenario_errors.get((command, type(error), None))
            if mapped is None:
                raise
            return self._respond(mapped[0], ErrorResponse(mapped[1]))
        self._respond(code, response, cookie=cookie)
