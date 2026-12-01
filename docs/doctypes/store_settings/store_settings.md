# Store Settings

One setup record for the site. GRN, putaway, issue, and returns read it. If company or the receiving warehouse is missing, those documents stop.

## Fields that gate the process

| Field | Rule |
|---|---|
| Company | Required. GRN and print use it. |
| Receiving Warehouse | Accepted GRN quantity lands here. Issue and transfer cannot start here. |
| Rejected Warehouse | Required before a GRN can receive rejected quantity. |
| Quarantine Warehouse | Destination for pending-QC putaway. |
| Strict Supplier Item Mapping | On by default. A GRN item must be mapped to the supplier unless the GRN ticks Show All Items. |
| Auto Approve Return Percent | Default 5. A stock return above this share of the issued quantity needs a manager. |
| Auto Approve Return Qty | Default 2. A stock return above this quantity needs a manager. |
| Landed Cost Account | Required before a freight or unloading charge becomes a landed cost voucher. |

## Scenario

**Receiving warehouse is blank.**  
Putaway and GRN cannot place stock. Set Receiving, Rejected, and Quarantine before the first receipt.
