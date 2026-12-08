"""Tests for Elink record and revision methods, with the HTTP session mocked out."""
import json
from urllib.parse import parse_qs, urlsplit

import pytest
from requests import Session
from urllib3.util import Retry

from elinkapi import (
    BadRequestException,
    Elink,
    ForbiddenException,
    NotFoundException,
    Query,
    Record,
    Revision,
    RevisionComparison,
    ServerException,
    UnauthorizedException,
)
from elinkapi.record import RecordResponse

from .conftest import TARGET, TOKEN, make_response

AUTH = {"Authorization": f"Bearer {TOKEN}"}


class TestConfiguration:
    def test_default_target_is_production(self):
        assert Elink().target == "https://www.osti.gov/elink2api"
        assert Elink().token is None

    def test_constructor_args(self):
        api = Elink(token="abc", target="https://example.org/api")
        assert (api.token, api.target) == ("abc", "https://example.org/api")

    @pytest.mark.parametrize("target", ["https://example.org/api/", "https://example.org/api//"])
    def test_constructor_strips_trailing_slash(self, target):
        assert Elink(target=target).target == "https://example.org/api"

    def test_setters(self):
        api = Elink()
        api.set_api_token("abc")
        api.set_target_url("https://review.osti.gov/elink2api/")
        assert api.token == "abc"
        assert api.target == "https://review.osti.gov/elink2api"
        api.set_target_url()
        assert api.target == "https://www.osti.gov/elink2api"

    def test_session_has_retry_adapter(self):
        session = Elink()._get_session()
        assert isinstance(session, Session)
        for prefix in ("https://", "http://"):
            retries = session.get_adapter(prefix + "www.osti.gov").max_retries
            assert isinstance(retries, Retry)
            assert retries.total == 5
            assert set(retries.status_forcelist) == {408, 500, 502, 503, 504}

    def test_record_to_dict_and_json_exclude_none(self, api):
        r = Record(title="t", product_type="TR")
        d = api.record_to_dict(r)
        assert d["title"] == "t"
        assert None not in d.values()
        assert json.loads(api.record_to_json(r)) == d


class TestConvertRecord:
    def test_from_dict(self, api):
        r = api._convert_record({"title": "t", "product_type": "TR"})
        assert isinstance(r, Record) and r.title == "t"

    def test_record_passed_through(self, api):
        r = Record(title="t", product_type="TR")
        assert api._convert_record(r) is r

    def test_from_kwargs(self, api):
        assert api._convert_record(title="t", product_type="DA").product_type == "DA"

    def test_invalid_input_raises(self, api):
        with pytest.raises(ValueError):
            api._convert_record({"title": "no product type"})


class TestGetSingleRecord:
    def test_returns_record(self, api, session, record_json):
        session.get.return_value = make_response(200, [record_json])
        record = api.get_single_record(2000001)
        assert isinstance(record, RecordResponse)
        assert record.osti_id == 2000001
        assert session.get.call_args.kwargs["headers"] == AUTH

    def test_accepts_single_object_body(self, api, session, record_json):
        session.get.return_value = make_response(200, record_json)
        assert api.get_single_record(2000001).title == record_json["title"]

    @pytest.mark.parametrize("status, exc_type", [
        (401, UnauthorizedException),
        (403, ForbiddenException),
        (404, NotFoundException),
        (500, ServerException),
    ])
    def test_errors(self, api, session, status, exc_type):
        session.get.return_value = make_response(status, "")
        with pytest.raises(exc_type):
            api.get_single_record(1)


class TestQueryRecords:
    def test_builds_query_string(self, api, session, record_json):
        session.get.return_value = make_response(200, [record_json], {"X-Total-Count": "1"})
        q = api.query_records(title="Science report", product_type="TR")

        url = session.get.call_args.args[0]
        assert url.startswith(f"{TARGET}/records?")
        assert parse_qs(urlsplit(url).query) == {"title": ["Science report"], "product_type": ["TR"]}
        assert session.get.call_args.kwargs["headers"] == AUTH

        assert isinstance(q, Query)
        assert q.total_rows == 1
        assert (q._target, q._token) == (TARGET, TOKEN)

    def test_no_params(self, api, session):
        session.get.return_value = make_response(200, [])
        api.query_records()
        assert session.get.call_args.args[0] == f"{TARGET}/records"

    def test_error(self, api, session):
        session.get.return_value = make_response(400, "bad query")
        with pytest.raises(BadRequestException):
            api.query_records(bogus="x")


class TestPostNewRecord:
    def test_posts_record_json(self, api, session, record_json):
        session.post.return_value = make_response(201, [record_json])
        result = api.post_new_record(Record(title="t", product_type="TR", publication_date="2023-04-01"))

        call = session.post.call_args
        assert call.args[0] == f"{TARGET}/records/save"
        assert call.kwargs["headers"] == {**AUTH, "Content-Type": "application/json"}
        body = call.kwargs["json"]
        assert body["title"] == "t"
        assert body["product_type"] == "TR"
        assert body["publication_date"] == "2023-04-01"  # serialized for the wire
        assert "osti_id" not in body                     # None fields excluded
        assert result.osti_id == 2000001

    @pytest.mark.parametrize("args, kwargs", [
        (({"title": "t", "product_type": "DA"},), {}),
        ((), {"title": "t", "product_type": "DA"}),
    ])
    def test_accepts_dict_or_kwargs(self, api, session, record_json, args, kwargs):
        session.post.return_value = make_response(201, [record_json])
        api.post_new_record(*args, **kwargs)
        assert session.post.call_args.kwargs["json"]["product_type"] == "DA"

    def test_submit_state(self, api, session, record_json):
        session.post.return_value = make_response(201, [record_json])
        api.post_new_record(title="t", product_type="TR", state="submit")
        assert session.post.call_args.args[0] == f"{TARGET}/records/submit"

    def test_invalid_record_never_sent(self, api, session):
        with pytest.raises(ValueError):
            api.post_new_record(title="t", product_type="BOGUS")
        session.post.assert_not_called()

    def test_validation_error_from_server(self, api, session):
        body = {"errors": [{"status": 400, "detail": "Site code invalid.", "source": "site_ownership_code"}]}
        session.post.return_value = make_response(400, body)
        with pytest.raises(BadRequestException) as info:
            api.post_new_record(title="t", product_type="TR")
        assert info.value.message == "Site code invalid."

    def test_reserve_doi_saves(self, api, session, record_json):
        session.post.return_value = make_response(201, [record_json])
        result = api.reserve_doi(title="t", product_type="DA", site_ownership_code="LBNL")
        assert session.post.call_args.args[0] == f"{TARGET}/records/save"
        assert session.post.call_args.kwargs["json"]["site_ownership_code"] == "LBNL"
        assert result.doi == record_json["doi"]


class TestUpdateRecord:
    def test_puts_record(self, api, session, record_json):
        session.put.return_value = make_response(200, [record_json])
        result = api.update_record(2000001, {"title": "new", "product_type": "TR"}, state="submit")

        call = session.put.call_args
        assert call.args[0] == f"{TARGET}/records/2000001/submit"
        assert call.kwargs["headers"] == AUTH
        assert call.kwargs["json"]["title"] == "new"
        assert isinstance(result, RecordResponse)

    def test_default_state_is_save(self, api, session, record_json):
        session.put.return_value = make_response(200, [record_json])
        api.update_record(1, title="t", product_type="TR")
        assert session.put.call_args.args[0] == f"{TARGET}/records/1/save"


class TestPatch:
    def test_patch_record(self, api, session, record_json):
        session.patch.return_value = make_response(200, [record_json])
        patch = {"title": "This title is new"}
        api.patch_record(2000001, patch)

        call = session.patch.call_args
        assert call.args[0] == f"{TARGET}/records/2000001/save"
        assert call.kwargs["headers"] == {**AUTH, "Content-Type": "application/json"}
        assert json.loads(call.kwargs["data"]) == patch

    def test_patch_json(self, api, session, record_json):
        session.patch.return_value = make_response(200, [record_json])
        ops = [{"op": "add", "path": "/description", "value": "A new description."}]
        api.patch_json(2000001, ops, state="submit")

        call = session.patch.call_args
        assert call.args[0] == f"{TARGET}/records/2000001/submit"
        assert call.kwargs["headers"] == {**AUTH, "Content-Type": "application/json-patch+json"}
        assert json.loads(call.kwargs["data"]) == ops


class TestDeleteRecord:
    def test_delete(self, api, session):
        session.delete.return_value = make_response(204)
        assert api.delete_record(2000001, "duplicate") is None
        assert session.delete.call_args.args[0] == f"{TARGET}/records/2000001?reason=duplicate"
        assert session.delete.call_args.kwargs["headers"] == AUTH

    def test_forbidden(self, api, session):
        session.delete.return_value = make_response(403, "")
        with pytest.raises(ForbiddenException):
            api.delete_record(1, "x")

    def test_reason_is_url_encoded(self, api, session):
        session.delete.return_value = make_response(204)
        api.delete_record(1, "duplicate & obsolete")
        query = parse_qs(urlsplit(session.delete.call_args.args[0]).query)
        assert query == {"reason": ["duplicate & obsolete"]}

    def test_reason_slash_is_encoded(self, api, session):
        session.delete.return_value = make_response(204)
        api.delete_record(1, "see 1/2")
        url = session.delete.call_args.args[0]
        assert url == f"{TARGET}/records/1?reason=see+1%2F2"

    def test_none_reason_is_omitted(self, api, session):
        # leave the missing reason for the API to reject as a BadRequest
        session.delete.return_value = make_response(400, "")
        with pytest.raises(BadRequestException):
            api.delete_record(1, None)
        assert session.delete.call_args.args[0] == f"{TARGET}/records/1"


class TestRevisions:
    def test_by_number(self, api, session, record_json):
        session.get.return_value = make_response(200, [record_json])
        assert api.get_revision_by_number(2000001, 3).revision == 3
        assert session.get.call_args.args[0] == f"{TARGET}/records/revision/2000001/at/3"

    def test_by_date(self, api, session, record_json):
        session.get.return_value = make_response(200, [record_json])
        api.get_revision_by_date(2000001, "2023-05-01")
        assert session.get.call_args.args[0] == f"{TARGET}/records/revision/2000001/dated/2023-05-01"

    @pytest.mark.parametrize("method, args, message", [
        ("get_revision_by_number", (1, 99), "Requested record version is not on file."),
        ("get_revision_by_date", (1, "1900-01-01"), "Record version for specified date is not on file."),
    ])
    def test_not_found_messages(self, api, session, method, args, message):
        session.get.return_value = make_response(404, "server text")
        with pytest.raises(NotFoundException) as info:
            getattr(api, method)(*args)
        assert str(info.value) == message

    def test_all_revisions(self, api, session):
        history = [
            {"osti_id": 1, "revision": 1, "date_valid_start": "2023-01-01T00:00:00",
             "date_valid_end": "2023-02-01T00:00:00", "workflow_status": "SA"},
            {"osti_id": 1, "revision": 2, "date_valid_start": "2023-02-01T00:00:00",
             "workflow_status": "R"},
        ]
        session.get.return_value = make_response(200, history)
        revisions = api.get_all_revisions(1)
        assert session.get.call_args.args[0] == f"{TARGET}/records/revision/1"
        assert all(isinstance(r, Revision) for r in revisions)
        assert [r.workflow_status for r in revisions] == ["SA", "R"]

    def test_all_revisions_single_object(self, api, session):
        session.get.return_value = make_response(200, {
            "osti_id": 1, "revision": 1, "date_valid_start": "2023-01-01T00:00:00", "workflow_status": "SA"})
        assert len(api.get_all_revisions(1)) == 1

    def test_compare(self, api, session):
        diff = [{"pointer": "/title", "left": "Old", "right": "New"}]
        session.get.return_value = make_response(200, diff)
        result = api.compare_two_revisions(1, 2, 3)
        assert session.get.call_args.args[0] == f"{TARGET}/records/revision/1/compare/2/3"
        assert result == [RevisionComparison(pointer="/title", left="Old", right="New")]


def test_urls_have_no_double_slash(api, session, record_json):
    session.get.return_value = make_response(200, [record_json])
    session.patch.return_value = make_response(200, [record_json])
    api.get_single_record(1)
    api.query_records(title="x")
    api.patch_record(1, {})
    api.patch_json(1, [])
    urls = [c.args[0] for c in session.get.call_args_list + session.patch.call_args_list]
    assert not any("//records" in u for u in urls), urls
