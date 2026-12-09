"""Tests for the pydantic data models: validation, defaults, and helper methods."""
from datetime import date, datetime

import pytest
from pydantic import ValidationError

from elinkapi import (
    AccessLimitation,
    Affiliation,
    AuditLog,
    Geolocation,
    Identifier,
    MediaFile,
    MediaInfo,
    Organization,
    Person,
    ProductType,
    Record,
    RelatedIdentifier,
    Revision,
    RevisionComparison,
    WorkflowStatus,
)
from elinkapi.contribution import Contribution
from elinkapi.record import RecordResponse


def minimal_record(**kwargs):
    return Record(title="A title", product_type="TR", **kwargs)


class TestRecord:
    @pytest.mark.parametrize("kwargs", [
        {},
        {"title": "Only a title"},
        {"product_type": "TR"},
    ])
    def test_title_and_product_type_required(self, kwargs):
        with pytest.raises(ValidationError):
            Record(**kwargs)

    @pytest.mark.parametrize("product_type", [t.value for t in ProductType])
    def test_all_product_types_accepted(self, product_type):
        assert Record(title="t", product_type=product_type).product_type == product_type

    @pytest.mark.parametrize("member", list(ProductType), ids=lambda m: m.name)
    def test_enum_member_accepted_and_stored_as_value(self, member):
        # test.py constructs Records with ProductType.Conference rather than "CO"
        assert Record(title="Good record", product_type=member).product_type == member.value

    @pytest.mark.parametrize("product_type", ["X", "NO", "BOGUS", "tr"])
    def test_invalid_product_type_rejected(self, product_type):
        with pytest.raises(ValidationError):
            Record(title="t", product_type=product_type)

    def test_invalid_product_type_rejected_on_assignment(self):
        r = minimal_record()
        with pytest.raises(ValidationError):
            r.product_type = "BOGUS"
        assert r.product_type == "TR"

    def test_defaults(self):
        r = minimal_record()
        assert r.osti_id is None
        assert r.country_publication_code == "US"
        assert r.languages == ["English"]

    def test_default_lists_are_not_shared(self):
        a, b = minimal_record(), minimal_record()
        a.languages.append("French")
        assert b.languages == ["English"]

    @pytest.mark.parametrize("value, expected", [
        ("2011-08-12", date(2011, 8, 12)),
        ("08/12/2011", date(2011, 8, 12)),
        ("08/12/11", date(2011, 8, 12)),
        (date(1999, 4, 14), date(1999, 4, 14)),
    ])
    def test_publication_date_formats(self, value, expected):
        assert minimal_record(publication_date=value).publication_date == expected
        r = minimal_record()
        r.publication_date = value
        assert r.publication_date == expected

    @pytest.mark.parametrize("value", ["9", "199", "monday, Feb 7, 1920", "Spring", "2011-13-01"])
    def test_publication_date_unparseable(self, value):
        r = minimal_record()
        with pytest.raises(ValidationError):
            r.publication_date = value

    def test_access_limitations_by_name(self):
        names = [a.name for a in AccessLimitation]
        assert minimal_record(access_limitations=names).access_limitations == names

    def test_access_limitations_invalid_lists_bad_values(self):
        with pytest.raises(ValidationError, match="NOPE,WRONG"):
            minimal_record(access_limitations=["UNL", "NOPE", "WRONG"])

    def test_access_limitations_reject_descriptions(self):
        # values are enum *names* (UNL), not descriptions ("Unlimited")
        with pytest.raises(ValidationError):
            minimal_record(access_limitations=["Unlimited"])

    def test_access_limitations_explicit_none(self):
        assert minimal_record(access_limitations=None).access_limitations is None

    def test_publication_date_explicit_none(self):
        assert minimal_record(publication_date=None).publication_date is None

    def test_add_children(self):
        r = minimal_record()
        ident = Identifier(type="RN", value="R-1")
        person = Person(type="AUTHOR", last_name="Curie")
        org = Organization(type="RESEARCHING", name="Lab")
        rel = RelatedIdentifier(type="DOI", relation="IsCitedBy", value="10.1/x")
        geo = Geolocation(type="Point", points=[Geolocation.Point(latitude=1, longitude=2)])

        for item in (ident, person, org, rel, geo, Identifier(type="RN", value="R-2")):
            r.add(item)

        assert [i.value for i in r.identifiers] == ["R-1", "R-2"]
        assert r.persons == [person]
        assert r.organizations == [org]
        assert r.related_identifiers == [rel]
        assert r.geolocations == [geo]

    @pytest.mark.parametrize("item", ["a string", 42, None, Affiliation(name="x")])
    def test_add_unknown_type_rejected(self, item):
        with pytest.raises(ValueError, match="Unable to determine type"):
            minimal_record().add(item)

    def test_nested_dicts_become_models(self):
        r = Record(
            title="t", product_type="TR",
            persons=[{"type": "AUTHOR", "last_name": "Curie"}],
            organizations=[{"type": "SPONSOR", "name": "USDOE"}],
        )
        assert isinstance(r.persons[0], Person)
        assert isinstance(r.organizations[0], Organization)

    def test_nested_validation_errors_propagate(self):
        with pytest.raises(ValidationError):
            Record(title="t", product_type="TR", persons=[{"type": "NOPE", "last_name": "x"}])

    def test_json_round_trip(self):
        r = minimal_record(publication_date="2020-01-02", keywords=["a", "b"])
        r.add(Person(type="AUTHOR", last_name="Curie"))
        dumped = r.model_dump_json(exclude_none=True)
        assert '"publication_date":"2020-01-02"' in dumped
        assert Record.model_validate_json(dumped) == r


class TestRecordResponse:
    def test_parses_api_payload(self, record_json):
        r = RecordResponse(**record_json)
        assert r.osti_id == 2000001
        assert r.revision == 3
        assert r.publication_date == date(2023, 4, 1)
        assert r.date_metadata_added == datetime(2023, 4, 1, 10, 15)
        assert r.persons[0].affiliations[0].name == "Analytical Engines"
        assert r.organizations[0].identifiers[0].type == "CN_DOE"
        assert isinstance(r.audit_logs[0], AuditLog)
        assert r.hidden_flag is False

    def test_is_a_record(self, record_json):
        assert isinstance(RecordResponse(**record_json), Record)

    def test_parses_media(self, record_json, media_json):
        r = RecordResponse(**record_json, media=[media_json])
        assert isinstance(r.media[0], MediaInfo)
        assert r.media[0].files[0].media_file_id == 901


class TestPerson:
    @pytest.mark.parametrize("person_type", [t.value for t in Person.Type])
    def test_valid_types(self, person_type):
        assert Person(type=person_type, last_name="Example").type == person_type

    @pytest.mark.parametrize("member", list(Person.Type), ids=lambda m: m.name)
    def test_enum_member_accepted_and_stored_as_value(self, member):
        # test.py constructs Person(type=Person.Type.CONTRIBUTING, ...)
        assert Person(type=member, last_name="Mann").type == member.value

    @pytest.mark.parametrize("person_type", ["NOPE", "WRONG", "not-this-either", "author", "PROTECTED_EMAIL"])
    def test_invalid_types(self, person_type):
        with pytest.raises(ValidationError):
            Person(type=person_type, last_name="Wrong")

    def test_last_name_required(self):
        with pytest.raises(ValidationError):
            Person(type="AUTHOR")

    @pytest.mark.parametrize("contribution", [c.value for c in Contribution])
    def test_valid_contributor_types(self, contribution):
        p = Person(type="CONTRIBUTING", last_name="Mann", contributor_type=contribution)
        assert p.contributor_type == contribution

    def test_contributor_types_assignable(self):
        # test.py builds one CONTRIBUTING person and reassigns every Contribution value
        p = Person(type=Person.Type.CONTRIBUTING, last_name="Mann")
        for contribution in Contribution:
            p.contributor_type = contribution.value
            assert p.contributor_type == contribution.value

    def test_contributor_type_optional(self):
        assert Person(type="CONTRIBUTING", last_name="Mann", contributor_type=None).contributor_type is None

    def test_invalid_contributor_type(self):
        p = Person(type="CONTRIBUTING", last_name="Mann")
        with pytest.raises(ValidationError):
            p.contributor_type = "Bystander"

    def test_add_email_and_affiliation(self):
        p = Person(type="AUTHOR", last_name="Curie")
        p.add_email("a@example.org")
        p.add_email("b@example.org")
        p.add_affiliation(Affiliation(name="Sorbonne"))
        assert p.email == ["a@example.org", "b@example.org"]
        assert p.affiliations[0].name == "Sorbonne"


class TestAffiliation:
    def test_name_or_ror_required(self):
        with pytest.raises(ValidationError):
            Affiliation()

    @pytest.mark.parametrize("kwargs", [
        {"name": "Lab"},
        {"ror_id": "https://ror.org/024mw5h28"},
        {"name": "Lab", "ror_id": "024mw5h28"},
    ])
    def test_valid(self, kwargs):
        Affiliation(**kwargs)

    def test_invalid_ror(self):
        with pytest.raises(ValidationError):
            Affiliation(ror_id="not-a-ror")


class TestOrganization:
    @pytest.mark.parametrize("ror", ["https://ror.org/024mw5h28", "015w2mp89", "http://ror.org/05h992307"])
    def test_valid_ror_kept_verbatim(self, ror):
        assert Organization(type="SPONSOR", ror_id=ror).ror_id == ror

    @pytest.mark.parametrize("ror", ["nope", "0bAdone!", "https://rororg/024mw5h28"])
    def test_invalid_ror(self, ror):
        with pytest.raises(ValidationError):
            Organization(type="SPONSOR", ror_id=ror)

    def test_name_or_ror_required(self):
        with pytest.raises(ValidationError):
            Organization(type="SPONSOR")

    @pytest.mark.parametrize("org_type", [t.value for t in Organization.Type])
    def test_valid_types(self, org_type):
        assert Organization(type=org_type, name="Org").type == org_type

    def test_invalid_type(self):
        with pytest.raises(ValidationError):
            Organization(type="FRIENDLY", name="Org")

    def test_contributor_type(self):
        o = Organization(type="CONTRIBUTING", name="Org", contributor_type="HostingInstitution")
        assert o.contributor_type == "HostingInstitution"
        with pytest.raises(ValidationError):
            o.contributor_type = "Bystander"

    def test_contributor_type_explicit_none(self):
        Organization(type="AUTHOR", name="Org", contributor_type=None)

    @pytest.mark.parametrize("ident_type", ["AWARD_DOI", "CN_NONDOE", "CN_DOE"])
    def test_sponsor_accepts_award_identifiers(self, ident_type):
        o = Organization(type="SPONSOR", name="USDOE")
        o.add(Identifier(type=ident_type, value="X"))
        o.add(Identifier(type=ident_type, value="Y"))
        assert [i.value for i in o.identifiers] == ["X", "Y"]

    def test_sponsor_rejects_other_identifiers(self):
        o = Organization(type="SPONSOR", name="USDOE")
        with pytest.raises(ValueError, match="not allowed"):
            o.add(Identifier(type="RN", value="X"))

    def test_non_sponsor_rejects_identifiers(self):
        o = Organization(type="RESEARCHING", name="Lab")
        with pytest.raises(ValueError, match="Only sponsoring"):
            o.add(Identifier(type="CN_DOE", value="X"))


class TestIdentifier:
    @pytest.mark.parametrize("ident_type", [t.value for t in Identifier.Type])
    def test_valid_types(self, ident_type):
        assert Identifier(type=ident_type, value="v").type == ident_type

    def test_invalid_type(self):
        with pytest.raises(ValidationError):
            Identifier(type="REPORT_NUMBER", value="v")  # enum name, not value

    def test_value_required(self):
        with pytest.raises(ValidationError):
            Identifier(type="RN")

    def test_type_str(self):
        assert str(Identifier.Type.DOE_CONTRACT_NUMBER) == "CN_DOE"


class TestRelatedIdentifier:
    @pytest.mark.parametrize("rel_type", [t.value for t in RelatedIdentifier.Type])
    def test_valid_types(self, rel_type):
        RelatedIdentifier(type=rel_type, relation="Cites", value="v")

    @pytest.mark.parametrize("relation", [r.value for r in RelatedIdentifier.Relation])
    def test_valid_relations(self, relation):
        RelatedIdentifier(type="DOI", relation=relation, value="v")

    @pytest.mark.parametrize("kwargs", [
        {"type": "NOPE", "relation": "Cites", "value": "v"},
        {"type": "DOI", "relation": "Likes", "value": "v"},
        {"type": "DOI", "relation": "Cites"},
    ])
    def test_invalid(self, kwargs):
        with pytest.raises(ValidationError):
            RelatedIdentifier(**kwargs)


class TestGeolocation:
    @pytest.mark.parametrize("lat, lon", [(0, 0), (90, 180), (-90, -180), (37.87, -122.25)])
    def test_valid_points(self, lat, lon):
        p = Geolocation.Point(latitude=lat, longitude=lon)
        assert (p.latitude, p.longitude) == (lat, lon)

    @pytest.mark.parametrize("lat, lon", [(90.1, 0), (-91, 0), (0, 180.5), (0, -181)])
    def test_out_of_range_points(self, lat, lon):
        with pytest.raises(ValidationError):
            Geolocation.Point(latitude=lat, longitude=lon)

    def test_non_numeric_point(self):
        with pytest.raises(ValidationError):
            Geolocation.Point(latitude="north", longitude=0)

    def test_points_required(self):
        with pytest.raises(ValidationError):
            Geolocation(type="Point")

    def test_add_point(self):
        g = Geolocation(type="BOX", points=[Geolocation.Point(latitude=1, longitude=1)])
        g.add(Geolocation.Point(latitude=0, longitude=2))
        assert len(g.points) == 2

    def test_add_rejects_non_point(self):
        g = Geolocation(type="Point", points=[])
        with pytest.raises(ValueError, match="not a Geolocation.Point"):
            g.add((1, 2))


class TestMediaFile:
    @pytest.mark.parametrize("url_type", ["L", "O"])
    def test_valid_url_types(self, url_type):
        assert MediaFile(url_type=url_type).url_type == url_type

    def test_invalid_url_type(self):
        with pytest.raises(ValidationError):
            MediaFile(url_type="X")

    def test_all_optional(self):
        assert MediaFile().media_file_id is None


class TestMediaInfo:
    def test_parses_files(self, media_json):
        m = MediaInfo(**media_json)
        assert m.date_added == datetime(2023, 4, 2, 8, 0)
        assert isinstance(m.files[0], MediaFile)
        assert m.files[0].url_type == "L"


class TestRevision:
    @pytest.mark.parametrize("status", [s.value for s in WorkflowStatus])
    def test_valid_workflow_status(self, status):
        r = Revision(osti_id=1, revision=2, date_valid_start="2023-01-01T00:00:00", workflow_status=status)
        assert r.date_valid_start == datetime(2023, 1, 1)
        assert r.date_valid_end is None

    def test_invalid_workflow_status(self):
        with pytest.raises(ValidationError):
            Revision(osti_id=1, revision=2, date_valid_start="2023-01-01T00:00:00", workflow_status="Released")


def test_revision_comparison_requires_all_fields():
    RevisionComparison(pointer="/title", left="a", right="b")
    with pytest.raises(ValidationError):
        RevisionComparison(pointer="/title", left="a")


def test_audit_log_requires_fields():
    with pytest.raises(ValidationError):
        AuditLog(messages=["x"], status="SUCCESS", type="DOI")


class TestLegacySamplePayloads:
    """Assumptions carried over from the sample payloads in elinkapi_test.py."""

    def test_full_submission_builds(self):
        from .sample_records import valid_submit_json
        r = Record(**valid_submit_json)

        assert [p.type for p in r.persons] == ["AUTHOR", "RELEASE", "CONTRIBUTING"]
        assert r.persons[0].orcid == "0000000155554447"
        assert r.persons[0].affiliations[0].name == "Optional"
        assert r.persons[1].email == ["required@required.org"]
        assert r.persons[2].contributor_type == "Producer"

        assert [o.type for o in r.organizations] == ["AUTHOR", "CONTRIBUTING", "SPONSOR", "RESEARCHING"]
        assert r.organizations[1].contributor_type == "Producer"
        assert [i.type for i in r.organizations[2].identifiers] == ["CN_NONDOE", "CN_DOE", "AWARD_DOI"]

        assert [i.type for i in r.identifiers] == ["CN_DOE", "CN_NONDOE"]
        assert r.related_identifiers == []
        assert r.access_limitations == ["UNL"]
        assert r.publication_date == date(2018, 2, 21)
        assert r.publication_date_text == "Winter 2012"
        assert r.released_to_osti_date == date(2023, 3, 3)

    def test_full_submission_round_trips(self):
        from .sample_records import valid_submit_json
        r = Record(**valid_submit_json)
        assert Record.model_validate_json(r.model_dump_json(exclude_none=True)) == r

    @pytest.mark.parametrize("name", ["valid_save_json", "valid_save_update_json"])
    def test_minimal_saves_build(self, name):
        from . import sample_records
        data = getattr(sample_records, name)
        r = Record(**data)
        assert (r.title, r.site_ownership_code, r.product_type) == (
            data["title"], "LLNL", "TR")
        assert r.description == data["description"]

    def test_invalid_save_fails_only_for_missing_title(self):
        from .sample_records import invalid_save_json
        with pytest.raises(ValidationError) as info:
            Record(**invalid_save_json)
        assert [e["loc"] for e in info.value.errors()] == [("title",)]
