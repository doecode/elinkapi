"""Tests for the public surface of the elinkapi package."""
import importlib

import pytest

import elinkapi


def test_version_is_exposed():
    assert isinstance(elinkapi.__version__, str)
    assert elinkapi.__version__


@pytest.mark.parametrize("name", [
    "Elink", "Record", "Person", "Affiliation", "Geolocation", "Identifier",
    "Organization", "RelatedIdentifier", "MediaFile", "MediaInfo", "Revision",
    "RevisionComparison", "Query", "AuditLog",
    "AccessLimitation", "JournalType", "ProductType", "PAMSPatentStatus",
    "PAMSProductSubType", "PAMSPublicationStatus", "WorkflowStatus",
    "BadRequestException", "NotFoundException", "UnauthorizedException",
    "ForbiddenException", "ServerException", "ConflictException",
])
def test_public_names_importable(name):
    assert hasattr(elinkapi, name)


def test_exceptions_module_importable():
    # README documents `from elinkapi import exceptions`
    exceptions = importlib.import_module("elinkapi.exceptions")
    assert issubclass(exceptions.BadRequestException, exceptions.APIException)


def test_star_import_works():
    exec("from elinkapi import *", {})
