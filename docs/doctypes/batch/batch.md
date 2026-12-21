# Batch (Lot)

A lot is an ERPNext Batch. The Store app adds the gate, the GRN, the supplier batch, and the lot status. Stock quantity still lives in the Stock Ledger, by batch and warehouse.

The lot form shows status and the opening-lot flag beside the supplier batch and use-until date. Receipt and Quality stay collapsed until they have a value. The QR code and image sit together at the bottom. Lot History opens Store Lot History for that lot.

QR Label on the lot prints the 4×6 sticker. The code inside that sticker is the lot id. The sticker also prints the item code as text. A picker scans this sticker as the lot on a Production Issue Request. Store Putaway can also create that lot QR and print the stickers for the lots on the putaway.

On the Batch list, select the lots and use Actions, Download QR Stickers. The download is one PDF, one 4×6 sticker on each page.

Lot ids from a GRN look like `LOT-20261122-0001`. Opening lots use the prefixes `LOT-OPEN-` and `LOT-OS-`.

## Lot status

| Status | What it means for movement |
|---|---|
| pending_putaway | Still in Receiving. Put away only to a storage warehouse. Cannot be issued. |
| pending_qc | Put away only to quarantine. Cannot be issued. |
| putaway | On a storage location. Can be issued or reserved. |
| partial | Some quantity has been issued. The remainder can be issued. |
| consumed | Nothing left to issue. |
| rejected or damaged | Held. Put away only to a rejected warehouse. Cannot be issued. |

Expiry cannot be before the manufacture date.

Items that require a manufacture date or an expiry date must have those dates on the GRN line before submit. A new GRN does not create a pending_qc lot. The quality inspection is submitted before the GRN, and only an Accepted inspection lets that line be submitted.

## Scenarios

**GRN submit for an item that does not use batches.**  
The item is switched to batch tracking, then the lot is created. Do this only when the item has no older stock that was received without a batch.

**QC pass.**  
The lot must be pending_qc. Pass lets it leave quarantine through the normal putaway and issue rules.

**QC fail.**  
A reason is required. The lot is no longer pending putaway to storage.

**Opening stock.**  
The lot is marked as an opening lot and is not offered on the GRN putaway queue.
