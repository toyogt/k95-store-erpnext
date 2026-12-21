# Store Issue

Issues a lot out of a storage location. Submit creates a Material Issue stock entry. Stock in Receiving cannot be issued. Put it away first.

Every issue the store has posted is on the Store Issue list. A production request writes one Store Issue each time it issues. The receipt print shows the material, the lot, the expiry, the location, and the quantity.

## Rules

- At least one line, and each issued quantity greater than zero.
- The lot cannot be pending putaway, pending QC, rejected, or damaged.
- The location must be issuable (storage).
- Available quantity is on-hand minus active reservations, ignoring a reservation named on the line.
- Issuing against a reservation marks that reservation CONSUMED.
- Confirmed issues record who issued and when.

## Scenarios

**The lot is still in Receiving.**  
Issue is refused. Put the lot away, then issue from the store.

**Part of the lot is reserved for a production request.**  
The issue can use only the unreserved quantity, unless the line names that reservation.

**Damage is found just after the issue.**  
A Store Damage Report against this issue is allowed for 2 hours after the issue time.
