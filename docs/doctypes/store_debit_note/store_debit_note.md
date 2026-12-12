# Store Debit Note

A claim against the supplier for quantity that was billed but not accepted, or that was rejected. It is not a Purchase Invoice debit note. It does not post accounts by itself.

Naming: `SDN-.YYYY.-.#####`. Status is Draft or Issued. The document is not submittable.

## Rules

- Created from a GRN when short quantity plus rejected quantity is greater than zero.
- One draft note is kept per GRN. Creating again opens that draft.
- Each line amount is (short + rejected) times the rate.
- At least one line is required.
- The note keeps the supplier, the GRN, and the gate entry.
- It never reduces stock. Short quantity was not received, so it stays a claim on the note.
- Accounts User, Accounts Manager, or System Manager can use **Create Purchase Return**. That opens a draft Purchase Receipt with Is Return, copied from the rejected lines: item, rejected quantity as a negative quantity, rate, and the rejected warehouse and lot from the GRN. Submitting that receipt is what reduces the stock. Creating it again opens the same draft. A cancelled return can be created again.
- Short quantity is not copied onto the purchase return.

## Scenario

**Accepted quantity equals billed quantity and nothing was rejected.**  
Create Debit Note is refused. There is nothing to claim.

**The GRN has a short or a rejected quantity.**  
The note is created in Draft. Issuing it is a record of the claim. It does not change stock.

**Accounts creates the purchase return from the note.**  
The rejected quantity is imported onto a draft purchase return. Stock in the rejected warehouse drops only when that return is submitted. The short quantity remains on the note.
