# Changelog

## 0.3.1
- updated package name to elinkapi (from ostiapi)
- numerous README updates
- fix bad request vs. validation exception errors

## 0.3.2
- fix issues with media API return issues
- allow optional URL and TITLE parameters for POST and PUT on media
- update usage license to BSD-3
- add public github URL locations

## 0.3.3
- fix reserve DOI to properly return a single record response
- dependency updates

## 0.3.4
- changed other_information default typing to list
- update number of dependencies for CVEs
- fix issues with license classifier references

## 0.3.5 - 05/22/2024
- added support for ROR ID to affiliations and organizations, with regular-expression-based validation rules
- added new Person Affiliation class to support ROR ID
- deprecated ValidationException in favor of more general support for BadRequestException consolidation
- cleaned up various error messages and conditions
- removed URL from media upload API, migrating to site_url submission via Record endpoints
- fix bug in POST media uploads for files not opening properly
- added Query support for pagination in response to API query_records endpoint
- add documentation README for new Query pagination
- fix various test cases

## 0.3.6 - 09/27/2024
- change date field names: date_metadata_added, date_metadata_updated for consistency
- update requirements to include requests-toolbelt properly, and indicate python >=3.9 versioning
- remove deprecated/legacy product types from Record definition
- modified Person requirements to reflect only type and last_name requirements

## 0.3.7 - 11/7/2024
- maintenance/bugfixes publishing release

## 0.3.8 - 1/8/2025
- change hidden_flag to boolean
- adding new relation types for RelatedIdentifier:
  - BasedOnData
  - Finances
  - HasComment
  - HasDerivation
  - HasReply
  - IsBasedOn
  - IsBasisFor
  - IsCommentOn
  - IsDataBasisFor
  - IsFinancedBy
  - IsRelatedMaterial
  - IsReplyTo
  - IsReviewOf
- adding new contributor types for Person:
  - Chair
  - Reader
  - Reviewer
  - ReviewAssistant
  - ReviewerExternal
  - StatsReviewer
  - Translator

## 0.3.9 - 1/17/2025
- fix issue with Organization identifiers and allowed types

## 0.4.0 - 4/3/2025
- consolidate changes up through E-Link 2 API 2.5.5:
- adding new relationship types for RelatedIdentifier:
  - Collects
  - Compiles
  - HasExpression
  - HasFormat
  - HasManifestation
  - HasManuscript
  - HasPreprint
  - HasRelatedMaterial
  - IsCollectedBy
  - IsDerivedFrom
  - IsDescribedBy (fixed typo)
  - IsExpressionOf
  - IsManifestationOf
  - IsManuscriptOf
  - IsPreprintOf
  - IsPublishedIn
  - IsTranslationOf
- adding new types of RelatedIdentifier:
  - CSTR
  - RRID
- adding attributes to Record for released/completed records:
  - date_released
  - sensitivity_flag

## 0.4.1 - 4/3/2025
- bug fix version

## 0.4.2 - 4/3/2025
- remove obsolete Identifier references
- fix issues with allowable types

## 0.4.3 - 4/21/2025
- support additional media types for media API functions

## 0.4.4 - 5/2/2025
- adding support for individual record DELETE via delete_record()

## 0.4.5 - 5/8/2025
- simplified Query interactions to iterate entire recordset

## 0.4.6 - 5/31/2025
- production URL default (https://www.osti.gov/elink2api/ target)
- update documentation to new production URLs for E-Link release

## 0.4.7 - 6/4/2025
- Adding support for AuditLog information for workflow status transitions
- improve documentation examples, add notes for two environments

## 0.4.8 - 6/5/2025
- **bug** Fix issue with access limitation validation on new records
- **bug** Fix typing of pams_publication_status field

## 0.4.9 - 6/24/2025
- Add legacy access limitation values for validation
- Modify PAMS publication status constants to reflect proper values (int to str)
- Add "process_exceptions" to MediaFile data
- Update to requests dependency (>=2.32.4) to address potential vulnerability
- Support patch methods to update metadata through new endpoints
- Added documentation and explanations to a number of library functions
- Accept dict or keyword arguments for Record argument methods

## 0.5.0 - 7/9/2025
- **Possible breaking change** Moved WorkflowStatus enumeration from Revision subclass to standalone class
- Added documentation for enumerations in README

## 0.5.1 - 7/30/2025
- Made non-required pydantic class attributes "fully Optional" allowing null or None
- Add MM/DD/YYYY as an acceptable "publication_date" format for dict/JSON Record creation
- Fix issue in query results iterating incorrectly
- Adding "examples" to repository containing several sample code examples
- **[Breaking change]** Removed field date_released; replaced by date_first_released and date_last_released
- Fix issue with unexpected list values

## 0.5.2 - 8/8/2025
- Fix issue with revision history WorkflowStatus (github #3)

## 0.5.3 - 9/2/2025
- Fix issue with ROR ID validation regular expression (github #7)
- Add support for datetime.date on publication_date (github #6)
- Consistently support JSON on various PATCH requests
- fix log output issue on examples/details.py

## 0.5.4 - 7/20/2026
- Adding support for automatic retries on API interactions

## 0.5.5 - 11/4/2026
- Adding SCL for Identifiers enumeration

## 0.5.6 - 11/20/2026
- Mitigate potential vulnerability in media POST/PUT endpoints

## Unreleased
- **[Possible breaking change]** `Elink.target` is now stored without a trailing `/` (any trailing `/` passed to the constructor or `set_target_url` is stripped); every endpoint supplies its own leading `/`. Fixes `//` in some request URLs and broken URLs when a target without a trailing `/` was supplied
- **[Possible breaking change]** Moved development tooling from the `development` optional dependency (extra) to a `dev` dependency group; `pip install elinkapi[development]` no longer works (use `uv sync --group dev` or `pip install --group dev`)
- Removed undefined legacy method names from `__all__`, which caused `from elinkapi import *` to fail
- Fix `Validation.find_ror_value` returning the URL scheme (or `None` for a bare ID) instead of the ROR ID; ROR ID pattern no longer accepts `|`
- Fix `APIException` raising `NameError` when no response text is given, leaving `message` unset for non-JSON responses, and sharing one `errors` list across all instances
- Fix `post_media`/`put_media` with `stream=True` failing when called without a `file_path`
- Delete endpoints (`delete_record`, `delete_single_media`, `delete_all_media`) now URL-encode `reason`; a `None` reason is omitted so the API reports it as a `BadRequestException`
- `delete_single_media` now uses the retrying session like other API calls
- `Query` pagination links strip only the leading `/elink2api` servlet path, matching the new target format
- Passing `None` explicitly for `access_limitations`, `publication_date`, or Organization `contributor_type` no longer raises a validation error
- Added mocked pytest unit test suite and a GitHub Actions workflow running it on Python 3.11–3.15
- Added `uv.lock`
- Removed legacy test scripts and test media files
