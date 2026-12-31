from app.api.session import _sign, _verify


def test_signed_cookie_is_accepted_and_changed_ones_are_not():
    cookie = _sign("guest:123")
    assert _verify(cookie) == "guest:123"
    assert _verify(cookie.replace("123", "124")) is None
    assert _verify(cookie[:-1]) is None
    assert _verify("guest:123") is None
    assert _verify(None) is None
