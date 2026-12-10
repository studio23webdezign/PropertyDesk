# Sprint 9 — National Treasury Municipal Finance Connector

## Objective

Add the first real South African government API connector to PropertyDesk and establish the pattern for useful, repeatable provider integrations.

## Provider

- Provider: National Treasury, Municipal Finance Data / Municipal Money.
- API: https://municipaldata.treasury.gov.za/api
- API documentation: https://municipaldata.treasury.gov.za/docs
- Terms: https://municipalmoney.gov.za/terms
- Access: public JSON GET API over HTTPS.
- Update cadence: quarterly snapshots, with current and historical municipal finance data.
- Coverage: metro, district and local municipalities.
- Initial catalogue: dataset/cube metadata, including municipalities, income and expenditure, capital acquisition, repairs and maintenance, audit opinions, financial position, grants and cash flow.

## Implemented in this branch

- Add `NationalTreasuryConnector` implementing the shared source connector contract.
- Discover the provider's cube catalogue through the allow-listed SafeHttpClient.
- Validate catalogue shape, cube identifiers and duplicate entries.
- Persist each cube as a catalogue resource with stable provider ID and links to its model, facts and aggregate endpoints.
- Record provider, API documentation, terms, update-cycle and discovery metadata.
- Mark reuse as attribution-required and include source/date attribution guidance.
- Keep discovery bounded; it does not bulk-download facts or trigger ingestion of the full historical dataset.

## Product use

Municipal finance data enriches a property profile with municipal context: infrastructure investment, maintenance expenditure, audit outcomes, grants and financial position. It is contextual information, not a valuation, title record, property-rate account or guarantee of service quality.

The National Treasury API documentation states that snapshots are updated quarterly and that the data's completeness depends on municipal submissions. It also recommends validating interpretations against Treasury's published reports.

## Next implementation steps

1. Register this connector in the API's controlled registry and add an admin-triggered preview run.
2. Add scoped fact/aggregate query services for a selected municipality, dataset and financial year.
3. Add response caching and request throttling for provider protection.
4. Add a municipality context response model that preserves source publication/update dates and audit/amount-type distinctions.
5. Test a small end-to-end preview against the live API before any scheduled refresh is enabled.

## Operational boundary

This connector is not registered as active and does not start automatically. The source catalogue and connector implementation can be reviewed independently; production ingestion, scheduler activation and deployment remain separate approvals.
