# config/test_config.py
#
# Tests for the config module — specifically the _parse_targets() helper.
#
# Laravel parallel: a PHPUnit test class, e.g. tests/Unit/ConfigTest.php
# Go parallel:      config/config_test.go
#
# pytest conventions (no need to extend a base class like PHPUnit):
#   - test files must be named test_*.py or *_test.py
#   - test functions must start with test_
#   - no class needed — plain functions work fine
#   - pytest finds and runs them automatically
#
# Run all tests:         pytest
# Run just this file:    pytest config/test_config.py
# Run with details:      pytest -v

import pytest

# Import the private helper directly — Python doesn't enforce "private" at runtime,
# so _parse_targets is callable from outside the module despite the underscore.
# The underscore is just a convention ("don't call this from outside"),
# but tests are a valid exception — we test internals directly.
#
# Go parallel: test files in the same package can call unexported functions.
# PHP parallel: testing private methods via reflection or making them protected.
from config.config import _parse_targets


# --- Valid input tests ---

def test_parse_targets_valid():
    """Two well-formed targets are parsed into a list of Target objects.

    Go parallel: TestParseTargets_Valid in config/config_test.go
    """
    raw = "Google=https://www.google.com,GitHub=https://github.com"

    targets = _parse_targets(raw)

    # assert is Python's way to check expectations in tests.
    # If the condition is False, pytest marks the test as failed and shows a diff.
    # PHP parallel: $this->assertEquals(...) in PHPUnit
    assert len(targets) == 2

    assert targets[0].name == "Google"
    assert targets[0].url == "https://www.google.com"

    assert targets[1].name == "GitHub"
    assert targets[1].url == "https://github.com"


def test_parse_targets_with_query_string():
    """URLs containing '=' characters (query strings) are handled correctly.

    This tests the reason we use split("=", 1) — the maxsplit=1 argument
    ensures we only split on the FIRST "=", leaving the URL intact.

    Go parallel: TestParseTargets_WithQueryString
    """
    raw = "Search=https://example.com?q=hello"

    targets = _parse_targets(raw)

    # The full URL including the query string must be preserved.
    assert targets[0].url == "https://example.com?q=hello"


def test_parse_targets_trims_whitespace():
    """Extra spaces around commas and equals signs are stripped gracefully.

    Go parallel: TestParseTargets_TrimsWhitespace
    """
    raw = "  Google  =  https://www.google.com  ,  GitHub  =  https://github.com  "

    targets = _parse_targets(raw)

    # After stripping, we should get clean values — no leading/trailing spaces.
    assert targets[0].name == "Google"
    assert targets[0].url == "https://www.google.com"
    assert targets[1].name == "GitHub"
    assert targets[1].url == "https://github.com"


# --- Invalid input tests ---
#
# pytest.raises() is how you test that code raises an exception.
# It's like PHPUnit's $this->expectException(InvalidArgumentException::class).
#
# Usage:
#   with pytest.raises(SomeException):
#       call_that_should_raise()
#
# If the exception IS raised — test passes.
# If the exception is NOT raised — test fails.

def test_parse_targets_empty_string():
    """An empty string raises a ValueError.

    Go parallel: TestParseTargets_Empty
    """
    # pytest.raises() is a context manager — the "with" block is like try/finally.
    # It catches the exception and asserts it was raised.
    with pytest.raises(ValueError):
        _parse_targets("")


def test_parse_targets_missing_url():
    """A target with no '=' separator raises a ValueError.

    Go parallel: TestParseTargets_MissingURL
    """
    with pytest.raises(ValueError):
        _parse_targets("GoogleWithNoURL")


def test_parse_targets_empty_name():
    """A target with an empty name raises a ValueError."""
    with pytest.raises(ValueError):
        _parse_targets("=https://www.google.com")


def test_parse_targets_empty_url():
    """A target with an empty URL raises a ValueError."""
    with pytest.raises(ValueError):
        _parse_targets("Google=")
