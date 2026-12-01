# Store Opening Stock

Loads a starting balance that did not come through a GRN. The lot is an opening lot and does not appear on the GRN putaway queue.

## Rules

- Quantity must be greater than zero.
- The location must be active.
- Unit cost is required.
- The lot id uses an opening prefix, `LOT-OPEN-` or `LOT-OS-`.

## Scenario

**Opening stock is posted into Receiving.**  
It is not a gate receipt. Do not expect it on the putaway queue that follows a GRN. Put the opening balance directly in the storage location when that is where it sits.
