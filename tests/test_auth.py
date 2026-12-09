"""Basic tests for flume Auth. This module contains unittest classes for testing different functionalities of flume."""

# Standard library imports
from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch

# Third-party imports
from requests import Session
import requests_mock

# Local application/library-specific imports
import pyflume
from pyflume.utils import FlumeResponseError

from .constants import (
    CONST_CLIENT_ID,
    CONST_CLIENT_SECRET,
    CONST_FLUME_TOKEN,
    CONST_HTTP_METHOD_POST,
    CONST_PASSWORD,
    CONST_TOKEN_FILE,
    CONST_USER_ID,
    CONST_USERNAME,
)
from .utils import load_fixture, make_token, token_response

FOUR_HOURS = timedelta(hours=4)
ONE_MINUTE = timedelta(minutes=1)


def make_auth(token):
    """Create FlumeAuth with a stored token.

    Args:
        token: Stored token.

    Returns:
        FlumeAuth instance.

    """
    return pyflume.FlumeAuth(
        CONST_USERNAME,
        CONST_PASSWORD,
        CONST_CLIENT_ID,
        CONST_CLIENT_SECRET,
        token,
        http_session=Session(),
    )


class TestFlumeAuth(unittest.TestCase):
    """Flume Auth Test Case."""

    @requests_mock.Mocker()
    def test_auth(self, mock):
        """

        Test initialization for Flume Auth.

        Args:
            mock: Requests mock.

        """
        mock.register_uri(
            CONST_HTTP_METHOD_POST,
            pyflume.constants.URL_OAUTH_TOKEN,
            text=load_fixture(CONST_TOKEN_FILE),
        )
        auth = pyflume.FlumeAuth(
            CONST_USERNAME,
            CONST_PASSWORD,
            CONST_CLIENT_ID,
            CONST_CLIENT_SECRET,
            CONST_FLUME_TOKEN,
            http_session=Session(),
        )
        assert auth.user_id == CONST_USER_ID  # noqa: S101

    @requests_mock.Mocker()
    def test_fresh_token_not_refreshed(self, mock):
        """

        Test a token with hours left is not refreshed.

        Args:
            mock: Requests mock.

        """
        mock.register_uri(CONST_HTTP_METHOD_POST, pyflume.constants.URL_OAUTH_TOKEN)
        auth = make_auth(make_token("old", FOUR_HOURS))
        assert auth.authorization_header  # noqa: S101
        assert not mock.called  # noqa: S101

    @requests_mock.Mocker()
    def test_authorization_header_refreshes(self, mock):
        """

        Test reading the header refreshes a token that has aged.

        Args:
            mock: Requests mock.

        """
        new_token = make_token("new", FOUR_HOURS)
        mock.register_uri(
            CONST_HTTP_METHOD_POST,
            pyflume.constants.URL_OAUTH_TOKEN,
            text=token_response(new_token),
        )
        auth = make_auth(make_token("old", FOUR_HOURS))
        with patch("pyflume.auth.datetime") as mock_datetime:
            mock_datetime.now.return_value = datetime.now(timezone.utc) + FOUR_HOURS
            mock_datetime.fromtimestamp = datetime.fromtimestamp
            assert auth.authorization_header  # noqa: S101
        assert mock.call_count == 1  # noqa: S101
        assert auth.token == new_token  # noqa: S101

    @requests_mock.Mocker()
    def test_rejected_refresh_token_logs_in(self, mock):
        """

        Test a rejected refresh token falls back to a password login.

        Args:
            mock: Requests mock.

        """
        new_token = make_token("new", FOUR_HOURS)
        mock.register_uri(
            CONST_HTTP_METHOD_POST,
            pyflume.constants.URL_OAUTH_TOKEN,
            [
                {
                    "status_code": 400,
                    "text": json.dumps({"detailed": ["Refresh token is invalid"]}),
                },
                {"text": token_response(new_token)},
            ],
        )
        auth = make_auth(make_token("old", ONE_MINUTE))
        assert mock.last_request.json()["grant_type"] == "password"  # noqa: S101
        assert auth.token == new_token  # noqa: S101

    @requests_mock.Mocker()
    def test_failed_refresh_raises(self, mock):
        """

        Test other refresh errors raise without a password login.

        Args:
            mock: Requests mock.

        """
        mock.register_uri(
            CONST_HTTP_METHOD_POST,
            pyflume.constants.URL_OAUTH_TOKEN,
            status_code=429,  # noqa: WPS432
            text=json.dumps({"message": "Too many requests"}),
        )
        with self.assertRaises(FlumeResponseError):
            make_auth(make_token("old", ONE_MINUTE))
        assert mock.call_count == 1  # noqa: S101
