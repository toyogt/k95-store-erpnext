# Store Putaway

Moves received lots from Receiving into a **Warehouse** and records the physical **Store Location** (bin + QR).

## Flow

1. Pick **GRN** (only those with pending Receiving qty).
2. Lines load with lot, MFG, Expiry (editable → updates Batch).
3. Choose **Store** (Warehouse — stock ledger).
4. Choose **Location** (Store Location dropdown filtered by that warehouse).
5. Submit — stock posts to the Warehouse; bin identity is the Store Location.

Split to other places later with Store Transfer.

## MFG / Expiry

Recorded on the lot (Batch). Shown and editable on putaway; changes write back to Batch.
