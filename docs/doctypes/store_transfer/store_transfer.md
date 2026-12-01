# Store Transfer

Moves one lot from one location to another with a Material Transfer. This is not putaway.

## Rules

- From and To must be different warehouses.
- From cannot be the Receiving warehouse. Use Store Putaway to leave Receiving.
- To must be active.
- A pending-QC lot can move only to quarantine. A rejected or damaged lot can move only to a rejected location.
- Quantity is at least 0.01 and cannot exceed on-hand at the source.

## Scenario

**Stock is in Stores - KFPL and should move to another storage warehouse.**  
Transfer is allowed when the lot is not held for QC or rejection.

**Stock is still on the dock.**  
Transfer is refused. Create a Store Putaway.
