# Sprint 7 — Connector Framework

## Objective

Build the reusable ingestion boundary that lets PropertyDesk add independent official-data providers without exposing credentials, accepting arbitrary URLs, or silently copying material whose reuse rights are unclear.

## Research decision

The Municipal Demarcation Board (MDB) boundary dataset is the first candidate, not yet an enabled connector. The official download endpoint, current dataset identity, terms and commercial reuse permissions must be verified directly before implementation or seeding. A public download does not by itself grant redistribution rights. If reuse remains unclear, PropertyDesk will publish the official source link and metadata only.

## Current implementation

- Canonical `ConnectorResource` data model with required stable provider ID, title, category, URL, access class and reuse class.
- Shared `SafeHttpClient` that requires exact host allow-list membership.
- HTTPS-only URLs, no embedded credentials, no IP-literal hosts and no non-standard ports.
- Automatic redirects disabled; 3xx responses are rejected (304 is supported for conditional requests).
- Environment proxies are disabled for connector requests.
- Bounded response size and explicit connect/read timeouts.
- Descriptive PropertyDesk User-Agent.
- Unit tests use HTTPX MockTransport; tests do not call real provider websites.

## Security notes

The HTTP client is a first security boundary, not a complete defence against DNS rebinding. Before enabling production ingestion, enforce DNS/IP policy at connection time (or through a controlled egress proxy), revalidate every redirect if a future source explicitly requires redirects, and apply host policy to retries. Never pass user-supplied URLs to the connector client.

## Next tasks

1. Extend the connector protocol with a discovery method returning canonical resources.
2. Add a runner that records `pd_retrieval_runs`, upserts resources idempotently and stores changed versions only.
3. Add conditional request metadata (ETag and Last-Modified) and version-to-run linkage.
4. Verify MDB official endpoint, dataset freshness, access terms and reuse permissions.
5. Implement the MDB connector only if its access and reuse rules permit the intended use.
6. Add integration tests and verify the deployed API after the migration is applied.

## Acceptance criteria

- [x] Canonical connector resource model validates required identity and access/reuse classifications.
- [x] Shared HTTP client rejects unapproved hosts and unsafe URL forms.
- [x] Redirects are not followed; 304 responses are represented without downloading a body.
- [x] Response-size limits and explicit timeouts are applied.
- [x] Security tests run without live network calls.
- [ ] Connector discovery protocol and runner are implemented.
- [ ] Retrieval runs and version history are persisted idempotently.
- [ ] MDB endpoint and reuse terms are verified from primary sources.
- [ ] First provider connector passes tests and appears in the API only after verification.

No production connector is considered live until the source is independently verified and a successful retrieval is recorded in the active database.
