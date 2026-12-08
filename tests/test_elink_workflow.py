"""
Mocked replay of the workflow in the former live-API script ``elinkapi_test.py``
(since removed from the repository).

That script exercised the real service end to end; these tests keep its assumptions
(argument styles, IDs passed as strings, positional ``state``, the sample media
filenames, newest-first revision history) while mocking all HTTP.

Two of its call styles predate the current API and are intentionally not replayed:
``query_records({...})`` with a positional dict (now keyword arguments only) and
``post_media(osti_id, path, {"title": ...})`` (now ``title=``, since 0.3.2).

The script uploaded files from ``test_media_files/``; here small stand-ins with the
same names and inline content are written to a temporary directory instead.
"""
from unittest import mock
from urllib.parse import parse_qs, urlsplit

import pytest

from elinkapi import Record

from .conftest import TARGET, TOKEN, make_response
from .sample_records import valid_save_json, valid_save_update_json, valid_submit_json

AUTH = {"Authorization": f"Bearer {TOKEN}"}
MEDIA_FILES = {
    "media_file.txt": b"This is a media file.",
    "another_media_file.txt": b"Another media file.",
    "best_media_file.txt": b"A replacement media file.",
}

# identifiers as elinkapi_test.py writes them: strings, not ints
OSTI_ID = "2300069"
MEDIA_ID = "1900082"
REVISION_NUMBER = "3"
DATE = "2022-03-03"
REASON = "I wanted to"


def record_body(data, osti_id=int(OSTI_ID), **extra):
    """Echo a submitted record back the way the API would, with server-assigned fields."""
    return [{**data, "osti_id": osti_id, "revision": 1, **extra}]


def media_body(media_id=int(MEDIA_ID), title="Title of the Media media_file.txt"):
    return [{"media_id": media_id, "osti_id": int(OSTI_ID), "media_title": title, "status": "P"}]


class TestRecordWorkflow:
    def test_post_full_submission_with_positional_state(self, api, session):
        session.post.return_value = make_response(201, record_body(valid_submit_json))

        submitted = api.post_new_record(Record(**valid_submit_json), "save")

        call = session.post.call_args
        assert call.args[0] == f"{TARGET}/records/save"
        body = call.kwargs["json"]
        # every part of the sample submission reaches the wire intact
        assert body == Record(**valid_submit_json).model_dump(mode="json", exclude_none=True)
        assert body["persons"][2]["contributor_type"] == "Producer"
        assert [i["type"] for i in body["organizations"][2]["identifiers"]] == ["CN_NONDOE", "CN_DOE", "AWARD_DOI"]
        assert body["publication_date"] == "2018-02-21"
        assert submitted.osti_id == int(OSTI_ID)

    def test_get_single_record_with_string_id(self, api, session):
        session.get.return_value = make_response(200, record_body(valid_submit_json))
        record = api.get_single_record(OSTI_ID)
        assert session.get.call_args.args[0].endswith(f"/records/{OSTI_ID}")
        assert record.title == valid_submit_json["title"]

    def test_query_with_no_matches(self, api, session):
        session.get.return_value = make_response(200, [], {"X-Total-Count": "0"})
        query = api.query_records(title="Allo-ballo holla olah")
        assert parse_qs(urlsplit(session.get.call_args.args[0]).query) == {"title": ["Allo-ballo holla olah"]}
        assert query.total_rows == 0
        assert list(query) == []

    def test_reserve_doi_with_positional_record(self, api, session):
        session.post.return_value = make_response(201, record_body(valid_save_json, osti_id=2300070,
                                                                   doi="10.11578/2300070"))
        saved = api.reserve_doi(Record(**valid_save_json))

        assert session.post.call_args.args[0] == f"{TARGET}/records/save"
        assert session.post.call_args.kwargs["json"]["site_ownership_code"] == "LLNL"
        assert (saved.osti_id, saved.doi) == (2300070, "10.11578/2300070")

    def test_update_record_with_positional_state(self, api, session):
        session.put.return_value = make_response(200, record_body(valid_save_update_json))

        updated = api.update_record(OSTI_ID, Record(**valid_save_update_json), "submit")

        assert session.put.call_args.args[0] == f"{TARGET}/records/{OSTI_ID}/submit"
        assert session.put.call_args.kwargs["json"]["description"] == valid_save_update_json["description"]
        assert updated.description == valid_save_update_json["description"]

    def test_revision_by_number_with_string_args(self, api, session):
        session.get.return_value = make_response(200, record_body(valid_save_update_json, revision=3))
        record = api.get_revision_by_number(OSTI_ID, REVISION_NUMBER)
        assert session.get.call_args.args[0] == f"{TARGET}/records/revision/{OSTI_ID}/at/{REVISION_NUMBER}"
        assert record.revision == 3

    def test_revision_by_date_string(self, api, session):
        session.get.return_value = make_response(200, record_body(valid_save_json))
        api.get_revision_by_date(OSTI_ID, DATE)
        assert session.get.call_args.args[0] == f"{TARGET}/records/revision/{OSTI_ID}/dated/{DATE}"

    def test_revision_history_order_is_preserved(self, api, session):
        # elinkapi_test.py treats history[0] as the most recent and history[-1] as the oldest
        history = [
            {"osti_id": int(OSTI_ID), "revision": n, "workflow_status": status,
             "date_valid_start": f"2022-0{n}-01T00:00:00"}
            for n, status in [(3, "SO"), (2, "SA"), (1, "SA")]
        ]
        session.get.return_value = make_response(200, history)

        revisions = api.get_all_revisions(OSTI_ID)

        most_recent, oldest = revisions[0], revisions[-1]
        assert (most_recent.revision, oldest.revision) == (3, 1)
        assert most_recent.date_valid_start > oldest.date_valid_start


class TestMediaWorkflow:
    @pytest.fixture
    def media_dir(self, tmp_path):
        for name, content in MEDIA_FILES.items():
            (tmp_path / name).write_bytes(content)
        return tmp_path

    @pytest.mark.parametrize("filename", ["media_file.txt", "another_media_file.txt"])
    def test_post_sample_file(self, api, session, media_dir, filename):
        path = media_dir / filename
        session.post.return_value = make_response(201, media_body())

        posted = api.post_media(OSTI_ID, str(path), title="Title of the Media media_file.txt")

        call = session.post.call_args
        uploaded = call.kwargs["files"]["file"]
        try:
            assert uploaded.read() == MEDIA_FILES[filename]
        finally:
            uploaded.close()
        url = urlsplit(call.args[0])
        assert url.path.endswith(f"/media/{OSTI_ID}")
        assert parse_qs(url.query) == {"title": ["Title of the Media media_file.txt"]}
        assert posted[0].media_id == int(MEDIA_ID)

    def test_stream_sample_file_detects_text_mime_type(self, api, session, media_dir):
        session.post.return_value = make_response(201, media_body())
        api.post_media(OSTI_ID, str(media_dir / "media_file.txt"), stream=True)

        filename, _, mime_type = session.post.call_args.kwargs["data"].fields["file"]
        assert (filename, mime_type) == ("media_file.txt", "text/plain")

    @pytest.mark.parametrize("stream", [False, True])
    def test_put_replaces_with_sample_file(self, api, session, media_dir, stream):
        session.put.return_value = make_response(200, media_body(title="Changed this title now"))

        replaced = api.put_media(OSTI_ID, MEDIA_ID, str(media_dir / "best_media_file.txt"),
                                 title="Changed this title now", stream=stream)

        call = session.put.call_args
        if not stream:
            call.kwargs["files"]["file"].close()
        url = urlsplit(call.args[0])
        assert url.path.endswith(f"/media/{OSTI_ID}/{MEDIA_ID}")
        assert parse_qs(url.query) == {"title": ["Changed this title now"]}
        assert replaced[0].media_title == "Changed this title now"

    def test_get_media_and_content(self, api, session):
        content = MEDIA_FILES["media_file.txt"]
        session.get.side_effect = [make_response(200, media_body()), make_response(200, content)]

        media = api.get_media(OSTI_ID)
        media_content = api.get_media_content(MEDIA_ID)

        assert [c.args[0] for c in session.get.call_args_list] == [
            f"{TARGET}/media/{OSTI_ID}", f"{TARGET}/media/file/{MEDIA_ID}"]
        assert media[0].media_id == int(MEDIA_ID)
        assert media_content == content

    def test_delete_single_then_all_then_none_remain(self, api, session, monkeypatch):
        fake_delete = mock.MagicMock(return_value=make_response(204, headers={"X-Total-Count": "1"}))
        monkeypatch.setattr("elinkapi.elinkapi.requests.delete", fake_delete)
        session.delete.return_value = make_response(204, headers={"X-Total-Count": "1"})
        session.get.return_value = make_response(200, [])

        assert api.delete_single_media(OSTI_ID, MEDIA_ID, REASON) == 1
        assert api.delete_all_media(OSTI_ID, REASON) == 1
        assert api.get_media(OSTI_ID) == []

        assert fake_delete.call_args.args[0] == f"{TARGET}/media/{OSTI_ID}/{MEDIA_ID}?reason={REASON}"
        assert fake_delete.call_args.kwargs["headers"] == AUTH
        assert session.delete.call_args.args[0] == f"{TARGET}/media/{OSTI_ID}?reason={REASON}"
