"""Tests for Elink media methods, with HTTP mocked out."""
from urllib.parse import parse_qs, urlsplit

import pytest

from elinkapi import ConflictException, MediaInfo, NotFoundException

from .conftest import TARGET, TOKEN, make_response

AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def upload(tmp_path):
    path = tmp_path / "report.pdf"
    path.write_bytes(b"%PDF-1.4 fake content")
    return path


def close_uploaded_file(call):
    """The non-streaming upload leaves its file handle open; close it in tests."""
    call.kwargs["files"]["file"].close()


class TestGetMedia:
    def test_list(self, api, session, media_json):
        session.get.return_value = make_response(200, [media_json, {**media_json, "media_id": 72}])
        media = api.get_media(2000001)
        assert session.get.call_args.args[0] == f"{TARGET}/media/2000001"
        assert session.get.call_args.kwargs["headers"] == AUTH
        assert all(isinstance(m, MediaInfo) for m in media)
        assert [m.media_id for m in media] == [71, 72]

    def test_single_object(self, api, session, media_json):
        session.get.return_value = make_response(200, media_json)
        assert [m.media_id for m in api.get_media(1)] == [71]

    def test_empty(self, api, session):
        session.get.return_value = make_response(200, [])
        assert api.get_media(1) == []

    def test_content(self, api, session):
        session.get.return_value = make_response(200, b"\x00\x01binary")
        assert api.get_media_content(901) == b"\x00\x01binary"
        assert session.get.call_args.args[0] == f"{TARGET}/media/file/901"

    def test_content_not_found(self, api, session):
        session.get.return_value = make_response(404, "")
        with pytest.raises(NotFoundException):
            api.get_media_content(901)


class TestPostMedia:
    def test_upload(self, api, session, upload, media_json):
        session.post.return_value = make_response(201, media_json)
        result = api.post_media(2000001, str(upload))

        call = session.post.call_args
        close_uploaded_file(call)
        assert call.args[0] == f"{TARGET}/media/2000001"
        assert call.kwargs["headers"] == AUTH
        assert call.kwargs["files"]["file"].name == str(upload)
        assert [m.media_id for m in result] == [71]

    def test_title_query_param(self, api, session, upload, media_json):
        session.post.return_value = make_response(201, media_json)
        api.post_media(1, str(upload), title="Final report & data")

        call = session.post.call_args
        close_uploaded_file(call)
        url = urlsplit(call.args[0])
        assert url.path.endswith("/media/1")
        assert parse_qs(url.query) == {"title": ["Final report & data"]}

    def test_stream_upload(self, api, session, upload, media_json):
        session.post.return_value = make_response(201, media_json)
        api.post_media(1, str(upload), title="T", stream=True)

        call = session.post.call_args
        encoder = call.kwargs["data"]
        assert call.args[0] == f"{TARGET}/media/1?title=T"
        assert call.kwargs["headers"]["Authorization"] == AUTH["Authorization"]
        assert call.kwargs["headers"]["Content-Type"] == encoder.content_type
        assert encoder.content_type.startswith("multipart/form-data; boundary=")
        filename, _, mime_type = encoder.fields["file"]
        assert (filename, mime_type) == ("report.pdf", "application/pdf")

    @pytest.mark.parametrize("stream", [False, True])
    def test_missing_file(self, api, session, tmp_path, stream):
        with pytest.raises(FileNotFoundError):
            api.post_media(1, str(tmp_path / "missing.pdf"), stream=stream)
        session.post.assert_not_called()

    def test_no_path_without_stream(self, api, session):
        with pytest.raises(ValueError, match="File path is missing"):
            api.post_media(1)
        session.post.assert_not_called()

    def test_no_path_with_stream(self, api):
        with pytest.raises(ValueError, match="File path is missing"):
            api.post_media(1, stream=True)

    def test_conflict(self, api, session, upload):
        session.post.return_value = make_response(409, "")
        with pytest.raises(ConflictException):
            api.post_media(1, str(upload))
        close_uploaded_file(session.post.call_args)


class TestPutMedia:
    def test_replace(self, api, session, upload, media_json):
        session.put.return_value = make_response(200, media_json)
        result = api.put_media(2000001, 71, str(upload), title="New")

        call = session.put.call_args
        close_uploaded_file(call)
        assert call.args[0] == f"{TARGET}/media/2000001/71?title=New"
        assert call.kwargs["headers"] == AUTH
        assert result[0].media_id == 71

    def test_stream_replace(self, api, session, upload, media_json):
        session.put.return_value = make_response(200, media_json)
        api.put_media(1, 71, str(upload), stream=True)

        call = session.put.call_args
        assert call.args[0] == f"{TARGET}/media/1/71"
        assert call.kwargs["headers"]["Content-Type"] == call.kwargs["data"].content_type

    def test_no_path_without_stream(self, api, session):
        with pytest.raises(ValueError, match="File path is missing"):
            api.put_media(1, 71)
        session.put.assert_not_called()

    def test_no_path_with_stream(self, api):
        with pytest.raises(ValueError, match="File path is missing"):
            api.put_media(1, 71, stream=True)


class TestDeleteMedia:
    def test_delete_all(self, api, session):
        session.delete.return_value = make_response(204, headers={"X-Total-Count": "3"})
        assert api.delete_all_media(2000001, "superseded") == 3
        assert session.delete.call_args.args[0] == f"{TARGET}/media/2000001?reason=superseded"
        assert session.delete.call_args.kwargs["headers"] == AUTH

    def test_delete_single(self, api, session):
        session.delete.return_value = make_response(204, headers={"X-Total-Count": "1"})
        assert api.delete_single_media(2000001, 71, "wrong file") == 1
        session.delete.assert_called_once_with(f"{TARGET}/media/2000001/71?reason=wrong+file", headers=AUTH)

    @pytest.mark.parametrize("method, args", [
        ("delete_single_media", (2000001, 71)),
        ("delete_all_media", (2000001,)),
    ])
    def test_reason_is_url_encoded(self, api, session, method, args):
        session.delete.return_value = make_response(204, headers={"X-Total-Count": "1"})
        getattr(api, method)(*args, "a/b & c?d=e")
        query = parse_qs(urlsplit(session.delete.call_args.args[0]).query)
        assert query == {"reason": ["a/b & c?d=e"]}

    @pytest.mark.parametrize("method, args, path", [
        ("delete_single_media", (2000001, 71), "/media/2000001/71"),
        ("delete_all_media", (2000001,), "/media/2000001"),
    ])
    def test_none_reason_is_omitted(self, api, session, method, args, path):
        session.delete.return_value = make_response(204, headers={"X-Total-Count": "1"})
        getattr(api, method)(*args, None)
        assert session.delete.call_args.args[0] == f"{TARGET}{path}"

    def test_delete_all_not_found(self, api, session):
        session.delete.return_value = make_response(404, "")
        with pytest.raises(NotFoundException):
            api.delete_all_media(1, "x")

    def test_delete_all_returns_none_on_200(self, api, session):
        session.delete.return_value = make_response(200)
        assert api.delete_all_media(1, "x") is None
