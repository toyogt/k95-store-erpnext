# Labelling Material Request

Asks the store for labelling material for one production serial.

## Rules

- Only one active labelling request is allowed per production serial.
- Saving checks an optimistic lock. A stale form must be reloaded.
- Reverse is not allowed. Do not cancel it to undo the issue. Use a stock return if material comes back.

## Scenario

**Two people save the same request.**  
The second save is refused as a stale operation. Reload and enter the change again.
