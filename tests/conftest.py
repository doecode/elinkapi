"""
Shared fixtures for the elinkapi unit tests.

These tests never talk to a real E-Link server. HTTP traffic is replaced with
mocks, and an autouse fixture makes any accidental real request fail loudly.
"""
import json
from unittest import mock

import pytest
import requests

from elinkapi import Elink

TARGET = "https://review.osti.gov/elink2api"
TOKEN = "test-token"


@pytest.fixture(autouse=True)
def _block_network(monkeypatch):
    """Fail any test that would send a real HTTP request through requests."""
    def blocked(*args, **kwargs):
        raise RuntimeError("Unit tests must not perform real HTTP requests.")

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", blocked)


def make_response(status=200, body=None, headers=None):
    """
    Build a real ``requests.Response`` without any network I/O.

    ``body`` may be bytes, a str, or any JSON-serializable object.
    """
    response = requests.Response()
    response.status_code = status
    if body is None:
        content = b""
    elif isinstance(body, bytes):
        content = body
    elif isinstance(body, str):
        content = body.encode("utf-8")
    else:
        content = json.dumps(body).encode("utf-8")
    response._content = content
    response.encoding = "utf-8"
    response.headers.update(headers or {})
    return response


@pytest.fixture
def response():
    """Expose the ``make_response`` factory to tests."""
    return make_response


@pytest.fixture
def api():
    return Elink(token=TOKEN, target=TARGET)


@pytest.fixture
def session(monkeypatch):
    """
    Replace ``Elink._get_session`` with a mock Session.

    Configure return values with e.g. ``session.get.return_value = make_response(...)``
    and inspect calls with ``session.get.call_args``.
    """
    fake = mock.MagicMock(spec=requests.Session)
    monkeypatch.setattr(Elink, "_get_session", lambda self: fake)
    return fake


@pytest.fixture
def record_json():
    """A representative record payload, as the API would return it."""
    return {
        "osti_id": 2000001,
        "revision": 3,
        "workflow_status": "R",
        "title": "Electron microscope data for photons",
        "product_type": "TR",
        "site_ownership_code": "LBNL",
        "publication_date": "2023-04-01",
        "doi": "10.11578/2000001",
        "access_limitations": ["UNL"],
        "date_metadata_added": "2023-04-01T10:15:00",
        "hidden_flag": False,
        "persons": [
            {
                "type": "AUTHOR",
                "first_name": "Ada",
                "last_name": "Lovelace",
                "email": ["ada@example.org"],
                "affiliations": [{"name": "Analytical Engines"}],
            }
        ],
        "organizations": [
            {
                "type": "SPONSOR",
                "name": "USDOE",
                "identifiers": [{"type": "CN_DOE", "value": "AC02-05CH11231"}],
            }
        ],
        "identifiers": [{"type": "RN", "value": "LBNL-12345"}],
        "audit_logs": [
            {
                "messages": ["DOI registered"],
                "status": "SUCCESS",
                "type": "DOI",
                "audit_date": "2023-04-01T10:20:00",
            }
        ],
    }


@pytest.fixture
def media_json():
    return {
        "media_id": 71,
        "revision": 1,
        "osti_id": 2000001,
        "status": "C",
        "media_title": "Full text",
        "date_added": "2023-04-02T08:00:00",
        "files": [
            {
                "media_file_id": 901,
                "media_id": 71,
                "status": "DONE",
                "url_type": "L",
                "url": "report.pdf",
                "mime_type": "application/pdf",
                "file_size_bytes": 1024,
            }
        ],
    }
