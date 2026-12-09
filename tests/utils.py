"""Utils to support Flume tests."""

from datetime import datetime
import json
import os

import jwt


def load_fixture(filename):
    """Load a fixture.

    Args:
        filename: File to load fixture.

    Returns:
        File fixture contents.

    """
    path = os.path.join(os.path.dirname(__file__), "fixtures", filename)
    with open(path) as fptr:
        return fptr.read()


def make_token(refresh_token, expires_in):
    """Make a token like the Flume API returns.

    Args:
        refresh_token: Refresh token value.
        expires_in: Time until the access token expires, as a timedelta.

    Returns:
        Token dict.

    """
    exp = datetime.now() + expires_in
    access_token = jwt.encode(
        {"user_id": "user_id", "exp": int(exp.timestamp())},
        "test-signing-key-that-is-long-enough",
        algorithm="HS256",
    )
    return {
        "token_type": "bearer",  # noqa: S105
        "expires_in": int(expires_in.total_seconds()),
        "refresh_token": refresh_token,
        "access_token": access_token,
    }


def token_response(token):
    """Wrap a token in a Flume API token response.

    Args:
        token: Token dict.

    Returns:
        Response text.

    """
    return json.dumps({"data": [token]})
