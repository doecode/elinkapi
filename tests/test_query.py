"""Tests for elinkapi.query.Query pagination, with HTTP mocked out."""
from unittest import mock

import pytest

from elinkapi import NotFoundException, Query
from elinkapi.record import RecordResponse

from .conftest import TARGET, TOKEN, make_response


def page(osti_ids, total=None, links=None):
    """
    Build a records page response. ``links`` maps rel -> path, rendered the way
    the API returns them: relative to the server, including the /elink2api/ servlet path.
    """
    body = [{"osti_id": i, "title": f"Record {i}", "product_type": "TR"} for i in osti_ids]
    headers = {}
    if total is not None:
        headers["X-Total-Count"] = str(total)
    if links:
        headers["Link"] = ", ".join(f'</elink2api/{path}>; rel="{rel}"' for rel, path in links.items())
    return make_response(200, body, headers)


@pytest.fixture
def http_get(monkeypatch):
    fake = mock.MagicMock()
    monkeypatch.setattr("elinkapi.query.requests.get", fake)
    return fake


def test_loads_first_page():
    q = Query(page([1, 2], total=5, links={"next": "records?page=2", "first": "records?page=1"}),
              target=TARGET, token=TOKEN)
    assert q.total_count() == q.total_rows == 5
    assert all(isinstance(r, RecordResponse) for r in q.data)
    assert [r.osti_id for r in q.data] == [1, 2]
    assert q.next_url == "/records?page=2"
    assert q.first_url == "/records?page=1"
    assert q.has_next()
    assert not q.has_previous()


def test_missing_headers_default():
    q = Query(page([1]))
    assert q.total_rows == 0
    assert q.next_url == q.previous_url == q.first_url == ""
    assert not q.has_next()


def test_single_object_body_wrapped_in_list():
    response = make_response(200, {"osti_id": 9, "title": "Solo", "product_type": "TR"})
    assert [r.osti_id for r in Query(response).data] == [9]


def test_iterates_single_page_without_requests(http_get):
    q = Query(page([1, 2, 3], total=3))
    assert [r.osti_id for r in q] == [1, 2, 3]
    http_get.assert_not_called()


def test_iterates_across_pages(http_get):
    http_get.side_effect = [
        page([3, 4], total=5, links={"prev": "records?page=1", "next": "records?page=3"}),
        page([5], total=5, links={"prev": "records?page=2"}),
    ]
    q = Query(page([1, 2], total=5, links={"next": "records?page=2"}), target=TARGET, token=TOKEN)

    assert [r.osti_id for r in q] == [1, 2, 3, 4, 5]
    assert [c.args[0] for c in http_get.call_args_list] == [
        f"{TARGET}/records?page=2",
        f"{TARGET}/records?page=3",
    ]
    for c in http_get.call_args_list:
        assert c.kwargs["headers"] == {"Authorization": f"Bearer {TOKEN}"}


def test_skips_empty_intermediate_page(http_get):
    http_get.side_effect = [
        page([], links={"next": "records?page=3"}),
        page([7]),
    ]
    q = Query(page([], links={"next": "records?page=2"}), target=TARGET, token=TOKEN)
    assert [r.osti_id for r in q] == [7]


def test_next_method_and_stop_iteration():
    q = Query(page([1]))
    assert q.next().osti_id == 1
    with pytest.raises(StopIteration):
        q.next()


def test_previous(http_get):
    http_get.return_value = page([1, 2], links={"next": "records?page=2"})
    q = Query(page([3], links={"prev": "records?page=1"}), target=TARGET, token=TOKEN)

    assert q.previous() is q
    http_get.assert_called_once_with(f"{TARGET}/records?page=1",
                                     headers={"Authorization": f"Bearer {TOKEN}"})
    assert [r.osti_id for r in q.data] == [1, 2]
    assert not q.has_previous()


def test_previous_without_prev_page_stops(http_get):
    with pytest.raises(StopIteration):
        Query(page([1])).previous()
    http_get.assert_not_called()


def test_reset(http_get):
    http_get.return_value = page([1, 2], links={"first": "records?page=1", "next": "records?page=2"})
    q = Query(page([5], links={"first": "records?page=1", "prev": "records?page=2"}),
              target=TARGET, token=TOKEN)

    q.reset()
    http_get.assert_called_once_with(f"{TARGET}/records?page=1",
                                     headers={"Authorization": f"Bearer {TOKEN}"})
    assert [r.osti_id for r in q.data] == [1, 2]


def test_reset_without_first_page_stops(http_get):
    with pytest.raises(StopIteration):
        Query(page([1])).reset()


def test_error_while_paginating_raises(http_get):
    http_get.return_value = make_response(404, "gone")
    q = Query(page([], links={"next": "records?page=2"}), target=TARGET, token=TOKEN)
    with pytest.raises(NotFoundException):
        next(q)
