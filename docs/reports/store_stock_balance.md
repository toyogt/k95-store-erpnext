# Store Stock Balance

One row is one lot in one warehouse. A GRN lot and an opening lot for the same item are both rows. Filter by Item to see that item only. Tick Include Pending Putaway to include quantity still in Receiving.

Locked columns:

| Column | Meaning |
|---|---|
| Status | Lot status |
| Supplier | Supplier on the lot |
| Warehouse | Warehouse that holds the quantity |
| Location | Bin, when a putaway, transfer, or opening stock recorded one |
| On Hand | Quantity in that warehouse now |
| Inwarded | Quantity that entered that warehouse |
| Issued | Quantity consumed by a Store Issue |
| Unit Cost | Average rate of what came in |
| Value | On Hand times Unit Cost |
| Manufacture Date, Expiry | Dates on the lot |
| Days Remaining | Days until expiry. Blank when the lot has no expiry |
| Stock Age (Days) | Days since the quantity entered that warehouse |
| GRN | Purchase Receipt, when the lot came from a GRN |
| Opening Stock | Store Opening Stock, when the lot came from opening stock |
