# Sprint 2 — Offline catalogue foundation

## Implemented in this increment

- Catalogue seed data is versioned in DataStore. The app imports bundled records when the seed version changes instead of rewriting the Room catalogue on every launch.
- The seed import is idempotent: a failed launch before the version marker is stored can safely retry the same upsert.
- Explore search is executed by Room against the local catalogue, so it remains available without a network connection.
- Search covers title, organisation, category, description, geographic coverage and access classification.
- Existing resource metadata remains intact: source URL, direct document URL, permitted download URL, access type, coverage, preview/verification state, verification date and caveats.

## Deliberate MVP boundaries

- This is local/offline catalogue persistence, not remote catalogue synchronisation.
- No Supabase endpoint, API key, account or paid service is required.
- Bundled records remain labelled `PREVIEW` until their source and access behaviour are individually checked.
- A source URL is not treated as a downloadable document. Download controls must only be enabled when a permitted direct download URL is explicitly supplied.
- Official paid services and registration requirements remain disclosed at the resource level.

## Seed update procedure

When bundled catalogue content changes, increment `CATALOGUE_SEED_VERSION` in `MainActivity.kt`. On the next launch, the app upserts the new bundled records into Room and stores the new seed version. Do not use this mechanism for future user-created or remotely-managed records; remote sync will need explicit conflict and freshness rules.

## Sprint 2 acceptance checks

1. Install over an existing Sprint 1 build and confirm the catalogue is populated.
2. Relaunch without changing the seed version and confirm saved resources and local catalogue state are not reset.
3. Increment the seed version in a test build and confirm newly bundled resources appear after launch.
4. Search by a word in a resource description, organisation, category or coverage while online and offline.
5. Confirm every record still displays its preview/verification status and access caveats.
6. Confirm no account, API secret or paid subscription is needed for these flows.
