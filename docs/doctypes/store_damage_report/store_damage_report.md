# Store Damage Report

Records damaged quantity found while receiving, during QC, or just after an issue.

## Rules

- Inbound and QC reports need a lot.
- An issue report needs the Store Issue. It is allowed only within 2 hours of the issue time.
- A GRN line with rejected quantity can create an inbound report on submit. The description is the mismatch reason, or "Inbound damaged quantity".

## Scenarios

**Rejected quantity on the GRN.**  
Submit creates the report and receives that quantity into the Rejected warehouse.

**Damage is noticed three hours after the issue.**  
The issue report is refused. The two-hour window has passed.

**QC fails a lot.**  
The fail needs a reason. The lot moves to a failed status and a damage report can record it. See [Batch](../batch/batch.md).
