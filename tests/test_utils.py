"""Tests for elinkapi.utils.Validation."""
import pytest

from elinkapi.exceptions import (
    BadRequestException,
    ConflictException,
    ForbiddenException,
    NotFoundException,
    ServerException,
    UnauthorizedException,
)
from elinkapi.utils import Validation


VALID_RORS = [
    "https://ror.org/024mw5h28",
    "http://ror.org/05h992307",
    "ror.org/02jbv0t02",
    "015w2mp89",
]


class TestFindRorValue:
    @pytest.mark.parametrize("value", VALID_RORS)
    def test_accepts_valid(self, value):
        Validation.find_ror_value(value)  # does not raise

    @pytest.mark.parametrize("value", VALID_RORS)
    def test_extracts_bare_id(self, value):
        assert Validation.find_ror_value(value) == value[-9:]

    def test_rejects_pipe_character(self):
        with pytest.raises(ValueError):
            Validation.find_ror_value("024|w5h28")

    @pytest.mark.parametrize("value", [
        "nope",
        "0bAdone!",
        "https://rororg/024mw5h28",
        "124mw5h28",            # must start with 0
        "024mw5h2",             # too short
        "024mw5h288",           # too long
        "024iw5h28",            # 'i' is excluded from the Crockford alphabet
        "https://ror.org/024mw5h28/extra",
        "",
    ])
    def test_rejects_invalid(self, value):
        with pytest.raises(ValueError):
            Validation.find_ror_value(value)


class TestHandleResponse:
    @pytest.mark.parametrize("status", [200, 201, 204])
    def test_success_returns_response(self, response, status):
        r = response(status, "ok")
        assert Validation.handle_response(r) is r

    @pytest.mark.parametrize("status, exc_type", [
        (400, BadRequestException),
        (401, UnauthorizedException),
        (403, ForbiddenException),
        (404, NotFoundException),
        (409, ConflictException),
        (500, ServerException),
        (502, ServerException),
        (503, ServerException),
        (418, ServerException),  # anything unrecognized maps to ServerException
    ])
    def test_error_status_maps_to_exception(self, response, status, exc_type):
        with pytest.raises(exc_type):
            Validation.handle_response(response(status, "problem"))

    @pytest.mark.parametrize("status, exc_type", [
        (400, BadRequestException),
        (403, ForbiddenException),
        (404, NotFoundException),
    ])
    def test_response_text_is_passed_through(self, response, status, exc_type):
        with pytest.raises(exc_type) as info:
            Validation.handle_response(response(status, "specific detail"))
        assert str(info.value) == "specific detail"

    @pytest.mark.parametrize("status, exc_type, default", [
        (400, BadRequestException, "Bad request or validation error."),
        (403, ForbiddenException, "Access denied."),
        (404, NotFoundException, "Resource not on file."),
    ])
    def test_default_message_when_body_empty(self, response, status, exc_type, default):
        with pytest.raises(exc_type) as info:
            Validation.handle_response(response(status))
        assert str(info.value) == default

    def test_bad_request_json_errors_are_parsed(self, response):
        body = {"errors": [{"status": 400, "detail": "title is required", "source": "title"}]}

        with pytest.raises(BadRequestException) as info:
            Validation.handle_response(response(400, body))

        assert info.value.message == "title is required"
        assert info.value.get_errors()[0].get_source() == "title"
