# Store Vendor Return

Sends stock back to a supplier from a storage or rejected location.

## Rules

- Never auto-approved. A manager must approve before post.
- At least one line. Each quantity is at least 0.01.
- Quantity cannot exceed on-hand for that lot at that location.
- The location must be one the store can return from: storage or rejected.

## Scenario

**A lot in Receiving should go back to the supplier.**  
Put it away, or reject it, first. Vendor return does not take stock out of Receiving.
