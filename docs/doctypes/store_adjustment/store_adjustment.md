# Store Adjustment

Corrects the on-hand quantity of a lot. A reason is required.

## Rules

- The adjustment cannot drive the quantity negative.
- A new expiry, when the adjustment changes expiry, is required.
- An adjustment that comes from a cycle count posts only after that count is approved.

## Scenario

**The count is still a draft.**  
The adjustment is refused. Approve the cycle count first.

**The correction would remove more than is on hand.**  
It is refused. Issue or transfer the real quantity instead of forcing a negative.
