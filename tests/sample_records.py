"""
Sample record payloads  so the unit tests keep its assumptions
about what constitutes valid and invalid submissions.
"""


valid_save_json = {
  "title": "Electron microscope data for photons",
  "site_ownership_code": "LLNL",
  "product_type": "TR",
  "description": "Hello, from teh other side"
}
valid_save_update_json = {
  "title": "Electron microscope data for photons",
  "site_ownership_code": "LLNL",
  "product_type": "TR",
  "description": "A NEW custom description. Search on 'Allo-ballo holla olah'."
}
invalid_save_json = {
    "product_type": "TD",
    "site_ownership_code": "LLNL"
}
valid_submit_json = {
 "persons": [
  {
   "type": "AUTHOR",
   "first_name": "Required",
   "middle_name": "Optional",
   "last_name": "Required",
   "email": [
    "optional@optional.org"
   ],
   "orcid": "0000000155554447",
   "phone": "Optional",
   "affiliations": [
    { "name": "Optional" }
   ]
  },
  {
   "type": "RELEASE",
   "first_name": "Required",
   "middle_name": "Optional",
   "last_name": "Required",
   "email": [
    "required@required.org"
   ],
   "phone": "Optional"
  },
  {
   "type": "CONTRIBUTING",
   "first_name": "Required",
   "middle_name": "Optional",
   "last_name": "Required",
   "email": [
    "optional@optional.org"
   ],
   "phone": "Optional",
   "contributor_type": "Producer",
   "affiliations": [
    { "name": "Optional" }
   ]
  }
 ],
 "organizations": [
  {
   "type": "AUTHOR",
   "name": "Required"
  },
  {
   "type": "CONTRIBUTING",
   "name": "Required",
   "contributor_type": "Producer"
  },
  {
   "type": "SPONSOR",
   "name": "Required",
   "identifiers": [
    {
     "type": "CN_NONDOE",
     "value": "Required"
    },
    {
     "type": "CN_DOE",
     "value": "SC0001234"
    },
    {
     "type": "AWARD_DOI",
     "value": "Optional"
    }
   ]
  },
  {
   "type": "RESEARCHING",
   "name": "Required"
  }
 ],
 "identifiers": [
  {
   "type": "CN_DOE",
   "value": "SC0001234"
  },
  {
   "type": "CN_NONDOE",
   "value": "Required"
  }
 ],
 "related_identifiers": [],
 "access_limitations": [
  "UNL"
 ],
 "country_publication_code": "US",
 "description": "Information about a particular record, report, or other document, or executive summary or abstract of same.",
 "languages": [
  "English"
 ],
 "product_type": "TR",
 "publication_date": "2018-02-21",
 "publication_date_text": "Winter 2012",
 "released_to_osti_date": "2023-03-03",
 "site_ownership_code": "LLNL",
 "title": "Sample document title"
}
