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
| Production WIP / Labelling WIP | Warehouses of their own. Ingredient lines are taken from Production WIP first. Packaging lines are taken from Labelling WIP first. |
| Store Priority | Extra warehouses, priority 1 first. |
| Near Expiry Warning Days | Default 3. The lot can still be picked. Expired lots are left out. |
| Allow Partial Issue | Off by default. Off: Start Picking and Confirm Packing stop unless every open line has its full quantity and every lot is scanned. On: a short line can be packed and issued after a remark. The floor follows this only after Activate. |
| Production Serial Prefix and Digits | Default K95-PIR and 4, so a serial looks like K95-PIR-0001. |
| Lot Prefix / Opening Lot Prefix | Defaults LOT and LOT-OPEN. |
| Store QR Scan Bypass | Off by default. On, the floor may skip the scans ticked below. If none are ticked, location, item, and lot can all be skipped. The floor follows this only after Activate. |
| Bypass Location Scan / Bypass Item Scan / Bypass Lot Scan | Shown when Store QR Scan Bypass is on. Each tick skips that scan. |
| Master QR | Changes every day. Scanning it confirms the lot and the location of one pick line. Print Master QR prints today's code. |
| QR label size and Location Code Pattern | Putaway label size, and the bin pattern warehouse-floor-section-rack-slab-place. |

Status is the Workflow. Draft is an edit. Active is the copy packing, putaway, serials, and lot names follow. Revise returns to Draft and the floor keeps the last activated copy until Activate.

## Scenario

**Receiving warehouse is blank.**  
Putaway and GRN cannot place stock. Set Receiving, Rejected, and Quarantine before the first receipt.
