# Sprint 4 — Calculator quality and transfer duty

## Scope

- Add a South African transfer duty estimate to the offline Tools screen.
- Use the SARS progressive rates applicable to acquisitions on or after 1 April 2025, as confirmed against the SARS transfer duty rates page and the Rates and Monetary Amounts and Amendment of Revenue Laws Act, 2026.
- Add a VAT-subject transaction switch that displays a zero transfer duty estimate with a warning to confirm the exemption applies to the actual transaction.
- Improve bond calculator input bounds: interest rate 0–100%, loan term 1–50 years.
- Keep calculations local and available offline.
- Trigger the Android debug APK workflow for Sprint 4 branches.

## Transfer duty bands implemented

- Up to R1,210,000: 0%
- R1,210,000–R1,663,800: 3% of the excess over R1,210,000
- R1,663,800–R2,329,300: R13,614 + 6% of the excess over R1,663,800
- R2,329,300–R2,994,800: R53,544 + 8% of the excess over R2,329,300
- R2,994,800–R13,310,000: R106,784 + 11% of the excess over R2,994,800
- Above R13,310,000: R1,241,456 + 13% of the excess over R13,310,000

Official reference: https://www.sars.gov.za/tax-rates/transfer-duty/

## Important limitations

- The estimate is labelled for acquisitions on or after 1 April 2025. Older acquisition dates may use a different schedule.
- VAT exemption is transaction-specific. The switch is not a legal determination; users must confirm that VAT is actually payable and that the transaction qualifies for transfer duty exemption.
- No conveyancing fees, bond registration costs, rates clearance, cancellation fees, penalties or tax advice are included.
- Calculations remain estimates, not financial, tax or legal advice.
- Existing commission VAT option remains a user-controlled 15% assumption and should be confirmed against the relevant tax treatment.
- No paid API, account, remote service or network dependency is introduced.

## Acceptance checks

1. Confirm the transfer duty result at each band boundary and immediately above it.
2. Confirm R1,210,000 produces R0 duty.
3. Confirm R1,663,800 produces R13,614.
4. Confirm R2,329,300 produces R53,544.
5. Confirm R2,994,800 produces R106,784.
6. Confirm R13,310,000 produces R1,241,456.
7. Confirm the VAT switch sets the estimate to R0 and displays the qualification warning.
8. Confirm invalid bond rate/term values show guidance and do not crash.
9. Test all four existing calculators after the new option is added.


## Catalogue metadata correction

- Preview resources do not carry a `lastVerifiedAt` date. A catalogue seed version increment ensures existing installations refresh the corrected bundled metadata on upgrade.
