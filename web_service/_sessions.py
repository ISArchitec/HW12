import secrets
from http.cookies import CookieError, SimpleCookie
from threading import Lock
from time import monotonic


lifetime = 3600
_sessions: dict[str, tuple[str, float]] = {}
_lock = Lock()


def _token(header: str) -> str:
    try:
        cookie = SimpleCookie(header).get("session")
    except CookieError:
        return ""
    return cookie.value if cookie else ""


def start_session(name: str, previous_cookie: str) -> str:
    token = secrets.token_urlsafe(32)
    previous = _token(previous_cookie)
    with _lock:
        now = monotonic()
        _sessions.pop(previous, None)
        while _sessions:
            oldest = next(iter(_sessions))
            if _sessions[oldest][1] > now:
                break
            del _sessions[oldest]
        _sessions[token] = (name, now + lifetime)
    return f"session={token}; Path=/; Max-Age={lifetime}; HttpOnly; SameSite=Lax"


def session_name(cookie: str) -> str | None:
    token = _token(cookie)
    with _lock:
        entry = _sessions.get(token)
        if entry is None:
            return None
        name, expires = entry
        if expires <= monotonic():
            del _sessions[token]
            return None
        return name
