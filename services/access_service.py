import hmac
import secrets
import time
from http.cookies import SimpleCookie, CookieError
from collections import deque


class LoginRateLimitError(ValueError):
    pass


class AdminAccessService:
    """Local prototype authentication; sessions expire and are kept in memory."""

    def __init__(self, admin_password, admin_username='operator', session_seconds=3600):
        self.admin_password = admin_password
        self.admin_username = admin_username
        self.session_seconds = session_seconds
        self.sessions = {}
        self.failed_logins = deque(maxlen=5)

    def login(self, username, password):
        current_time = time.monotonic()
        while self.failed_logins and current_time - self.failed_logins[0] >= 60:
            self.failed_logins.popleft()
        if len(self.failed_logins) >= 5:
            raise LoginRateLimitError('Too many failed sign-ins. Try again in one minute.')
        if not self.admin_password or not isinstance(username, str) or not isinstance(password, str):
            self.failed_logins.append(current_time)
            return None
        if not hmac.compare_digest(username.encode(), self.admin_username.encode()) or not hmac.compare_digest(password.encode(), self.admin_password.encode()):
            self.failed_logins.append(current_time)
            return None
        self.failed_logins.clear()
        self.sessions = {token: expiry for token, expiry in self.sessions.items() if expiry > current_time}
        if len(self.sessions) >= 100:
            self.sessions.pop(next(iter(self.sessions)))
        session_token = secrets.token_urlsafe(32)
        self.sessions[session_token] = current_time + self.session_seconds
        return session_token

    @staticmethod
    def session_token(cookie_header):
        try:
            cookies = SimpleCookie(cookie_header or '')
            return cookies['floodwatch_session'].value if 'floodwatch_session' in cookies else None
        except CookieError:
            return None

    def authenticated(self, cookie_header):
        session_token = self.session_token(cookie_header)
        return self.sessions.get(session_token, 0) > time.monotonic()

    def logout(self, cookie_header):
        self.sessions.pop(self.session_token(cookie_header), None)
