# Store Transfer

Moves one lot after putaway. Choosing the lot fills the item, the item name, the warehouse, the bin, and the quantity on hand. In Move to, you choose the warehouse, the bin, and how much of that quantity to transfer.

## Rules

- From Warehouse and From Location come from the lot. From Warehouse lists only warehouses that still hold that lot.
- To Warehouse and To Location are required. To Location lists bins in the chosen warehouse.
- The same warehouse is allowed when the bin changes. A different warehouse posts the stock move. The lot id stays the same.
- From cannot be the Receiving warehouse. Use Store Putaway to leave Receiving.
- On Hand is the quantity in From Warehouse. Quantity to Transfer is in Move to. It starts as the full on-hand quantity and can be lowered. It cannot exceed on hand.

## Scenario

**Stock is in Stores - KFPL and should move to another storage warehouse.**  
Transfer is allowed when the lot is not held for QC or rejection.

**Stock is still on the dock.**  
Transfer is refused. Create a Store Putaway.
