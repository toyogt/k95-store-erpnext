# Production Issue Request

Asks the store to issue material for one production serial.

## Rules

- Only one active request is allowed for a production serial.
- Lines say what item and quantity are needed.
- Allocation suggests lots that are already put away. It then creates Store Stock Reservations.
- The store issues against those reservations with a Store Issue.

## Scenario

**A second request is raised for the same serial while the first is still active.**  
It is refused. Finish or cancel the active request first.
