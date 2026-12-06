"""Unit-Tests für Fehlerzuordnung der CLI-Helfer."""

from __future__ import annotations

import pytest

from onleihe.api import AuthError, Response, SourceError
from onleihe.cli import _guest_token, _login_request


class FakeApi:
    def __init__(self, status: int):
        self.status = status

    def request(self, *args, **kwargs):
        return Response(self.status, "application/json", b"{}", "https://x")


def test_guest_token_rejection_is_source_error():
    with pytest.raises(SourceError) as exc:
        _guest_token(FakeApi(401), "oid", "lid")
    assert exc.value.exit_code == 3


def test_user_login_rejection_is_auth_error():
    with pytest.raises(AuthError) as exc:
        _login_request(FakeApi(401), "oid", "lid", "user", "secret")
    assert exc.value.exit_code == 4
