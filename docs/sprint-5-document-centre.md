# Sprint 5 — Property Documents and Legislation Library

## Scope delivered

- Add a searchable Document Centre reachable from More.
- Add a dedicated Legislation & Compliance library.
- Add eight official South African property-related Act references.
- Add category and access-type filters, a result count, and a clear-filters empty state.
- Reuse the existing resource detail sheet so each entry exposes its source, access classification, coverage, verification state, caveats, and separate document/information links.
- Preserve bookmarks locally through the existing DataStore implementation.
- Increment the catalogue seed version to 4 so existing installs receive the new document records.
- Add Sprint 5 to the Android debug APK workflow branch triggers.

## Official document records added

1. Deeds Registries Act 47 of 1937
2. Sectional Titles Act 95 of 1986
3. Sectional Titles Schemes Management Act 8 of 2011
4. Spatial Planning and Land Use Management Act 16 of 2013
5. National Building Regulations and Building Standards Act 103 of 1977
6. Local Government: Municipal Systems Act 32 of 2000
7. Rental Housing Act 50 of 1999
8. Property Practitioners Act 22 of 2019

The records link to official South African Government document pages and direct published PDFs where available. PDFs are opened from their original publishers; the app does not mirror or bundle the documents.

## Access and legal accuracy safeguards

- All new records remain PREVIEW and have no lastVerifiedAt date until individually checked.
- All new records are classified as FREE ONLINE ACCESS, not as permission for redistribution or commercial reuse.
- Download-permitted remains false. The app opens the official PDF in the external handler; it does not claim that PropertyDesk can redistribute the document.
- The linked PDFs are original published Acts, not necessarily consolidated or current amended texts.
- Each record includes a caveat identifying known amendments or the need to check later amendments, regulations, provincial legislation and municipal instruments.
- The library is a reference aid, not legal advice. Users must confirm the current law and obtain professional advice where needed.
- No paid API, login, paid subscription, cloud dependency or new Android permission is introduced.

## Implementation notes

- Uses the existing Room resource catalogue and DataStore bookmarks.
- Uses the existing ResourceCard details and separate Open document / Open official information actions.
- No Room schema migration is required; only the catalogue seed version changes from 3 to 4.
- Document Centre lists records with a direct document URL. Legislation screen filters the legislation category.
- Other unimplemented More areas remain labelled Planned and are not clickable.

## Device acceptance checks

1. Install/upgrade the APK and confirm seed version 4 inserts all eight Acts.
2. Open More → Document Centre and confirm the document list is populated.
3. Search by Act title, organisation and keywords.
4. Test category and access filters and Clear filters.
5. Open each document and confirm the external handler reaches the official PDF.
6. Open official information and confirm it reaches the matching government page.
7. Confirm all new entries display PREVIEW and Not yet verified.
8. Confirm no Download document action is offered for these records.
9. Bookmark and unbookmark records; restart the app and confirm saved state persists.
10. Confirm Legislation & compliance opens the eight legislation records.
11. Confirm unimplemented More areas remain visibly Planned and inert.
