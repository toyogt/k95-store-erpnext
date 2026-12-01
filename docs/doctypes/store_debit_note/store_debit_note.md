# Store Debit Note

A claim against the supplier for quantity that was billed but not accepted, or that was rejected. It is not a Purchase Invoice debit note. It does not post accounts by itself.

Naming: `SDN-.YYYY.-.#####`. Status is Draft or Issued. The document is not submittable.

## Rules

- Created from a GRN when short quantity plus rejected quantity is greater than zero.
- One draft note is kept per GRN. Creating again opens that draft.
- Each line amount is (short + rejected) times the rate.
- At least one line is required.
- The note keeps the supplier, the GRN, and the gate entry.

## Scenario

**Accepted quantity equals billed quantity and nothing was rejected.**  
Create Debit Note is refused. There is nothing to claim.

**The GRN has a short or a rejected quantity.**  
The note is created in Draft. Issuing it is a record of the claim. It does not change stock.
