# Store Putaway

Moves received lots from Receiving into a **Warehouse** and records the physical **Store Location** (bin + QR).

## Flow

1. On a submitted GRN, Create → **Store Putaway**. That opens a new Store Putaway for this GRN. Each lot is filled with the item name, the full quantity still in Receiving, and the manufacture and expiry dates from the GRN. The same form can also be started by picking the GRN here.
2. Each line must have the store warehouse and the location. Manufacture and expiry are required on the line when the item requires those dates. A change here is written back to the Batch.
3. The same lot can be split across lines when it is stored in more than one place. The Lot field can also create a new Batch after the warehouse and location are filled. The GRN remains the path that creates the lot for the received quantity.
4. Submit — stock posts to the Warehouse; bin identity is the Store Location.

Split to other places later with Store Transfer.

## MFG / Expiry

Recorded on the lot (Batch). Shown and editable on putaway; changes write back to Batch.
