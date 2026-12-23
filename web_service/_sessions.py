import secrets
from collections.abc import Callable
from http.cookies import CookieError, SimpleCookie
from threading import Lock
from time import monotonic


lifetime = 3600
expired_cookie = "session=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"
_sessions: dict[str, tuple[int, float]] = {}
_lock = Lock()


def _token(header: str) -> str:
    try:
        cookie = SimpleCookie(header).get("session")
    except CookieError:
        return ""
    return cookie.value if cookie else ""


def start_session(
    user_id: int, previous_cookie: str, commit: Callable[[], None], *, revoke_others: bool = False
) -> str:
    token = secrets.token_urlsafe(32)
    previous = _token(previous_cookie)
    with _lock:
        if revoke_others and _active_user_id(previous) != user_id:
            raise PermissionError("Session expired")
        commit()
        now = monotonic()
        _sessions.pop(previous, None)
        if revoke_others:
            _revoke_sessions(user_id)
        while _sessions:
            oldest = next(iter(_sessions))
            if _sessions[oldest][1] > now:
                break
            del _sessions[oldest]
        _sessions[token] = (user_id, now + lifetime)
    return f"session={token}; Path=/; Max-Age={lifetime}; HttpOnly; SameSite=Lax"


def _revoke_sessions(user_id: int) -> None:
    for key, (owner, _) in list(_sessions.items()):
        if owner == user_id:
            del _sessions[key]


def end_session(cookie: str) -> str:
    token = _token(cookie)
    with _lock:
        _sessions.pop(token, None)
    return expired_cookie


def end_sessions(user_id: int, commit: Callable[[], None]) -> str:
    with _lock:
        commit()
        _revoke_sessions(user_id)
    return expired_cookie


def _active_user_id(token: str) -> int | None:
    entry = _sessions.get(token)
    if entry is None:
        return None
    user_id, expires = entry
    if expires <= monotonic():
        del _sessions[token]
        return None
    return user_id


def session_user_id(cookie: str) -> int | None:
    token = _token(cookie)
    with _lock:
        return _active_user_id(token)
