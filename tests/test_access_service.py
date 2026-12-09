from services.access_service import AdminAccessService


def test_admin_authentication_and_logout():
    access_service = AdminAccessService('test-password')
    assert not access_service.authenticated(None)
    assert access_service.login('operator', 'wrong') is None
    session_token = access_service.login('operator', 'test-password')
    cookie = 'floodwatch_session=' + session_token
    assert access_service.authenticated(cookie)
    access_service.logout(cookie)
    assert not access_service.authenticated(cookie)


def test_expired_session_and_disabled_access():
    disabled_service = AdminAccessService('')
    assert disabled_service.login('operator', '') is None
    access_service = AdminAccessService('password', session_seconds=0)
    session_token = access_service.login('operator', 'password')
    assert not access_service.authenticated('floodwatch_session=' + session_token)
