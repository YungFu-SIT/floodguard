import hmac
import secrets
import time
from http.cookies import SimpleCookie, CookieError


class AdminAccessService:
    """Local prototype authentication; sessions expire and are kept in memory."""

    def __init__(self, admin_password, admin_username='operator', session_seconds=3600):
        self.admin_password = admin_password
        self.admin_username = admin_username
        self.session_seconds = session_seconds
        self.sessions = {}

    def login(self, username, password):
        if not self.admin_password or not isinstance(username, str) or not isinstance(password, str):
            return None
        if not hmac.compare_digest(username.encode(), self.admin_username.encode()) or not hmac.compare_digest(password.encode(), self.admin_password.encode()):
            return None
        current_time = time.monotonic()
        self.sessions = {token: expiry for token, expiry in self.sessions.items() if expiry > current_time}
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
