# Purchase Return Request

The store's request to send material back. The old name was Store Debit Note. Existing names stay `SDN-.YYYY.-.#####`, including SDN-2026-00001.

It does not post accounts and it does not move stock. The Purchase Receipt created from it, with Is Return, is what reduces stock.

Workflow: Draft → Pending Verification → Submitted. Store sends it for verification. A Store Manager submits it from Pending Verification. Submit needs remarks and at least one photo. Saving it as submitted straight from Draft is refused.

## Rules

- Created from a GRN when short quantity plus rejected quantity is greater than zero.
- One open request is kept per GRN. Creating again opens that draft.
- Each line amount is (short + rejected) times the rate when those quantities are set. Otherwise the amount uses the return quantity times the rate.
- A line can carry return quantity, warehouse, and lot.
- At least one line is required.
- The request keeps the supplier, the date, the GRN, and the gate entry.
- It never reduces stock. Short quantity was not received, so it stays a claim on the request.
- After the request is submitted, Accounts User, Accounts Manager, or System Manager see **Create Purchase Return**. That opens a draft Purchase Receipt with Is Return, filled from the request: item, return quantity (or rejected quantity) as a negative quantity, rate, warehouse, and lot. Submitting that receipt is what reduces the stock. Creating it again opens the same draft. A cancelled return can be created again.
- Short quantity is not copied onto the purchase return.
- Issued is a leftover status from before this workflow. Old Issued rows are not submitted automatically.

## Scenario

**Accepted quantity equals billed quantity and nothing was rejected.**  
Purchase Return Request is refused. There is nothing to claim.

**The GRN has a short or a rejected quantity.**  
The request is created in Draft. Submitting it records the claim. It does not change stock.

**Accounts creates the purchase return from the submitted request.**  
The return quantity is imported onto a draft purchase return. Stock drops only when that return is submitted. The short quantity remains on the request.
