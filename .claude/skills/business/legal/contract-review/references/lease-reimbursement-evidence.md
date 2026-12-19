# Lease reimbursement evidence pattern

Use this reference when a user asks whether a lease supports billing/reimbursement of taxes, HOA/POA, CAM, insurance, maintenance, or other pass-through charges.

## Workflow

1. Establish the primary lease document and metadata: document title, lease date, parties, property, and section number/title.
2. Extract/search the full lease text, preferably preserving page/line references. For PDFs, use `pdftotext -layout` first; OCR only if extraction is incomplete.
3. When the user needs to send or visually verify the clause, export only the cover page and operative clause page from the PDF. Example: `pdftoppm -f 12 -l 12 -png -singlefile lease.pdf /tmp/lease_page_12`; this avoids wrestling with browser PDF viewers and gives a clean image for confirmation.
4. Search for exact and umbrella terms:
   - exact: HOA, POA, homeowners, association, assessment, CAM, insurance, reimbursement
   - umbrella: taxes, assessments, charges, Real Estate Taxes, common area, evidence of payment, invoice, caps, partial year, due date, penalty, interest
4. Quote only operative language needed for the counterparty, plus conditions/deadlines. Do not over-explain legal conclusions.
5. Distinguish recurring charges from one-time fees:
   - Annual/recurring assessment language normally supports annual assessment reimbursement.
   - One-time transfer/admin/setup fees require separate lease support; flag as uncertain if not expressly included.
6. Draft a send-ready note with:
   - document name and date
   - section number/title
   - quoted controlling language
   - invoice/payment evidence to attach
   - reimbursement amount requested and any excluded/held-back amounts

## Example: HOA reimbursement under a tax clause

A tax clause that defines real estate taxes to include the annual homeowners' association
fee makes that fee reimbursable on the same terms as the taxes: look for the invoice and
proof-of-payment conditions, a first-year cap, and a deadline for the written request.

Conclusion pattern: annual HOA/POA assessment is reimbursable if documentation and timing conditions are met. A one-time transfer fee should be excluded or separately flagged unless the lease contains broader language clearly covering it.
