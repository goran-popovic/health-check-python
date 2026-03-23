# checker/test_checker.py
#
# Tests for the checker module — HTTP checking logic.
#
# Laravel parallel: tests/Unit/CheckerTest.php
# Go parallel:      checker/checker_test.go
#
# Key concept — fake HTTP server:
#   Go uses httptest.NewServer() to spin up a real local HTTP server.
#   Python uses unittest.mock's patch to intercept the requests library.
#
#   Both approaches mean tests NEVER hit real URLs — they run offline,
#   they're fast, and they don't depend on external services being up.
#
# Run all tests:       pytest
# Run just this file:  pytest checker/test_checker.py
# Run with details:    pytest -v

import pytest
from unittest.mock import patch, MagicMock
# unittest is Python's built-in testing toolkit — like PHPUnit's core.
# unittest.mock lets us intercept and fake function calls — like Mockery in Laravel.
# patch() temporarily replaces a real function with a fake one during a test.
# MagicMock is a fake object that records calls and lets you set return values.

from checker.checker import Target, check, check_all, DEFAULT_TIMEOUT


# --- check() tests ---

def test_check_up():
    """A 200 response is treated as 'up'.

    Go parallel: TestCheck_Up in checker/checker_test.go

    Instead of a real HTTP server, we patch (replace) requests.get so it
    returns a fake response object with status_code=200.
    This is like Mockery::mock(Client::class)->shouldReceive('get') in Laravel.
    """

    # patch() replaces "requests.get" inside checker.checker for the duration
    # of the "with" block. After the block, the real requests.get is restored.
    #
    # "checker.checker.requests.get" means:
    #   checker.checker — the module where requests is used
    #   requests.get    — the function to replace
    #
    # IMPORTANT: you patch it WHERE IT IS USED, not where it is defined.
    # That's why it's "checker.checker.requests.get" not just "requests.get".
    with patch("checker.checker.requests.get") as mock_get:

        # Configure the fake response object.
        # MagicMock() creates a fake object — like a stub in PHPUnit.
        # We set status_code=200 so our code thinks the request succeeded.
        mock_response = MagicMock()
        mock_response.status_code = 200

        # mock_get.return_value = what requests.get() will return when called.
        # Like: $mockClient->shouldReceive('get')->andReturn($fakeResponse)
        mock_get.return_value = mock_response

        target = Target(name="Test", url="http://example.com")
        result = check(target)

    assert result.up is True
    assert result.status_code == 200
    assert result.error is None  # no error — field defaults to None, not ""


def test_check_down_bad_status():
    """A 500 response is treated as 'down'.

    Go parallel: TestCheck_Down_BadStatus
    """
    with patch("checker.checker.requests.get") as mock_get:
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_get.return_value = mock_response

        target = Target(name="Test", url="http://example.com")
        result = check(target)

    assert result.up is False
    assert result.status_code == 500


def test_check_down_no_server():
    """A connection error (unreachable host) is treated as 'down'.

    Go parallel: TestCheck_Down_NoServer
    In Go, they use port 1 (nothing listens there). We simulate the same
    error by making requests.get raise a ConnectionError.
    """
    import requests as req_lib

    # side_effect tells the mock to RAISE an exception instead of returning a value.
    # This simulates a failed DNS lookup or refused connection.
    # PHP parallel: $mockClient->shouldReceive('get')->andThrow(new ConnectException(...))
    with patch("checker.checker.requests.get") as mock_get:
        mock_get.side_effect = req_lib.exceptions.ConnectionError("Connection refused")

        target = Target(name="Dead", url="http://127.0.0.1:1")
        result = check(target)

    assert result.up is False
    assert result.error != ""


def test_check_timeout():
    """A request that times out is treated as 'down'.

    Go parallel: TestCheck_Timeout
    In Go, they temporarily override defaultTimeout to 100ms and spin up
    a server that never responds. We simulate the same by raising a Timeout.
    """
    import requests as req_lib

    with patch("checker.checker.requests.get") as mock_get:
        mock_get.side_effect = req_lib.exceptions.Timeout("Request timed out")

        target = Target(name="Hanging", url="http://example.com")
        result = check(target)

    assert result.up is False
    assert result.error != ""


def test_check_404_is_down():
    """A 404 response is treated as 'down' — only 2xx means up."""
    with patch("checker.checker.requests.get") as mock_get:
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_get.return_value = mock_response

        target = Target(name="NotFound", url="http://example.com/missing")
        result = check(target)

    assert result.up is False
    assert result.status_code == 404


# --- check_all() tests ---

def test_check_all_returns_one_result_per_target():
    """check_all() returns exactly one Result per Target.

    Go parallel: TestCheckAll_Concurrent
    """
    with patch("checker.checker.requests.get") as mock_get:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_get.return_value = mock_response

        targets = [
            Target(name="Site1", url="http://example.com"),
            Target(name="Site2", url="http://example.org"),
            Target(name="Site3", url="http://example.net"),
        ]

        results = check_all(targets)

    # Must get one result back per target — no more, no less.
    assert len(results) == 3


def test_check_all_mixed_results():
    """check_all() correctly handles a mix of up and down targets.

    Go parallel: TestCheckAll_Concurrent (two servers, one 200 one 404)
    """
    import requests as req_lib

    def fake_get(url, timeout):
        # Return different responses depending on which URL was requested.
        # This simulates one server up and one server down.
        if "good" in url:
            mock = MagicMock()
            mock.status_code = 200
            return mock
        else:
            raise req_lib.exceptions.ConnectionError("refused")

    with patch("checker.checker.requests.get", side_effect=fake_get):
        targets = [
            Target(name="Good", url="http://good.example.com"),
            Target(name="Bad",  url="http://bad.example.com"),
        ]
        results = check_all(targets)

    # Build a lookup dict by name — results may arrive in any order
    # because threads run concurrently (same reason Go's TestCheckAll does this).
    # PHP parallel: collect($results)->keyBy('name')
    by_name = {r.target.name: r for r in results}

    assert by_name["Good"].up is True
    assert by_name["Bad"].up is False


# --- Result.__str__() tests ---

def test_result_str_up():
    """__str__() formats an 'up' result correctly."""
    with patch("checker.checker.requests.get") as mock_get:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_get.return_value = mock_response

        target = Target(name="Google", url="https://www.google.com")
        result = check(target)

    output = str(result)  # calls __str__() — like (string)$result in PHP

    assert "[OK]" in output
    assert "Google" in output
    assert "200" in output


def test_result_str_down():
    """__str__() formats a 'down' result correctly."""
    import requests as req_lib

    with patch("checker.checker.requests.get") as mock_get:
        mock_get.side_effect = req_lib.exceptions.ConnectionError("refused")

        target = Target(name="Dead", url="http://dead.example.com")
        result = check(target)

    output = str(result)

    assert "[DOWN]" in output
    assert "Dead" in output
    assert "ERROR" in output
