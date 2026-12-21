# Store Location

Physical bin under a Warehouse. Warehouse holds stock in ERPNext; Store Location holds floor/rack/place identity and QR for picking.

## Fields

| Field | Meaning |
|---|---|
| Warehouse | Parent ERPNext warehouse (stock ledger) |
| Warehouse Code | e.g. WH1 |
| Floor / Section / Rack / Slab / Place | Bin path |
| Location Type | usually `storage` |
| Location Code | auto `WH1-F1-S2-R4-…` (document name + QR) |
| QR Code | same as Location Code |

## Putaway

1. Pick GRN  
2. Pick Store (Warehouse)  
3. Pick Location (Store Location filtered by that warehouse)  
4. Stock posts to the Warehouse; the Store Location is recorded for QR pick  

## Scan

QR Label on the bin prints the 4×6 sticker. The code inside that sticker is the location code. A picker scans this sticker as the location on a Production Issue Request.

On the Store Location list, select the bins and use Actions, Download QR Stickers. The download is one PDF, one 4×6 sticker on each page.

`open_from_scan` resolves Location Code / QR to Store Location, or lot id to Batch.
