# Store Opening Stock

Loads a starting balance that did not come through a GRN. One document is one item, one quantity, one warehouse, and one bin. The lot is an opening lot and does not appear on the GRN putaway queue.

## Fields

- Item. Item Name fills from it. Supplier is optional and is copied onto the lot.
- Auto Create Lot. Leave Lot blank and submit creates the lot. Create Lot From chooses Item Name or Item Code.
- Lot to create shows the id that submit will use. It is not reserved. Another submit before this one can take that number, and this document then gets the next one.
- Status in System is the Workflow state: Draft, then Posted on submit, then Cancelled. It is read only. Entered By, Posted At, and Stock Entry show only after they have a value.
- Item Name produces `LOT-OPEN-{date}-{first four letters}-01`, for example `LOT-OPEN-20261215-INVE-01`.
- Item Code produces `LOT-OPEN-{date}-{item code}-01`, for example `LOT-OPEN-20261215-INVERT-SUGAR-01`.
- Type a Lot to keep the number from the old system. The same lot number on two rows puts that lot in two warehouses.
- Warehouse is where the quantity is posted. Each row can use a different warehouse.
- Location is the bin under that warehouse. Location Code fills from the bin, for example `WH1-F1-S1-R1`.
- Quantity must be greater than zero. Unit cost is required.

## Import

Allow Import is on. System Manager, Store Manager, and Store User can import. Import the file as drafts. Submit posts the stock. A blank Lot with Auto Create Lot on names the lot at submit.

## Rules

- The location must belong to the warehouse and must be active.
- The warehouse must be active.
- Opening lots stay off the putaway queue.
