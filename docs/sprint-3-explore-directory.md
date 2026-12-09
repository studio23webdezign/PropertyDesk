# Sprint 3 — Explore directory usability

## Implemented

- Added category filter chips generated from the local Room-backed catalogue. The filter list follows the categories actually present in the catalogue rather than a separately maintained list.
- Kept text search backed by the Sprint 2 Room query, so category filtering and keyword search work together against the offline catalogue.
- Added a visible result count.
- Added a clear-filters empty state when a search and category selection return no records.
- Removed the static “More directories / Planned” rows from Explore. They were not functional destinations and appeared even during searches, which could imply capabilities that were not implemented.

## Data and trust boundaries

- This increment does not change source records or upgrade any PREVIEW status.
- No new data source, paid API, account, or network requirement is introduced.
- Existing source links, document links, access classifications and caveats remain unchanged.

## Device acceptance checks

1. Open Explore with airplane mode enabled and confirm the bundled catalogue appears.
2. Select each category chip and confirm only records in that category remain.
3. Enter a keyword and confirm the result count and cards update.
4. Combine a keyword with a category filter.
5. Search for a term that has no match, confirm the empty state, then clear filters.
6. Bookmark a resource, navigate to Saved, and confirm the bookmark remains.

## Known limitation

The directory still contains PREVIEW records. A resource should only be promoted to LIVE after its official source, access behaviour and link destinations have been checked individually.
