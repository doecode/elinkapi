"""Tests for elinkapi.exceptions."""
import json

import pytest

from elinkapi.exceptions import (
    APIException,
    BadRequestException,
    ConflictException,
    Error,
    ForbiddenException,
    NotFoundException,
    ServerException,
    UnauthorizedException,
)


def errors_body(*details):
    return json.dumps({
        "errors": [
            {"status": 400, "detail": d, "source": f"field{i}"} for i, d in enumerate(details)
        ]
    })


@pytest.mark.parametrize("exc_type, status", [
    (BadRequestException, 400),
    (UnauthorizedException, 401),
    (ForbiddenException, 403),
    (NotFoundException, 404),
    (ConflictException, 409),
    (ServerException, 500),
])
def test_status_codes(exc_type, status):
    assert exc_type.status_code == status
    assert issubclass(exc_type, APIException)
    assert issubclass(exc_type, Exception)


class TestErrorParsing:
    def test_single_error(self):
        exc = BadRequestException(errors_body("Title is required."))
        assert exc.message == "Title is required."
        [error] = exc.get_errors()
        assert error.get_status() == 400
        assert error.get_detail() == "Title is required."
        assert error.get_source() == "field0"
        assert error.get_meta() is None

    def test_multiple_errors_joined(self):
        exc = BadRequestException(errors_body("Title is required.", "Bad site code."))
        assert exc.message == "Title is required., Bad site code."
        assert [e.get_detail() for e in exc.get_errors()] == ["Title is required.", "Bad site code."]

    def test_json_without_errors_key_uses_text(self):
        text = json.dumps({"message": "nope"})
        exc = BadRequestException(text)
        assert exc.message == text
        assert exc.get_errors() == []

    def test_json_list_uses_text(self):
        exc = BadRequestException("[1, 2]")
        assert exc.message == "[1, 2]"

    def test_str_is_original_text(self):
        assert str(ForbiddenException("Access denied.")) == "Access denied."

    def test_can_be_raised_and_caught_as_api_exception(self):
        with pytest.raises(APIException):
            raise NotFoundException("gone")


def test_error_repr():
    e = Error(status=400, detail="bad", source="title")
    assert str(e) == repr(e) == "message: bad source: title"


def test_errors_are_per_instance():
    BadRequestException(errors_body("first"))
    second = BadRequestException(errors_body("second"))
    assert [e.get_detail() for e in second.get_errors()] == ["second"]


def test_plain_text_sets_message():
    assert NotFoundException("Resource not on file.").message == "Resource not on file."


def test_none_text_defaults_from_status():
    assert NotFoundException(None).message == "Not Found"
