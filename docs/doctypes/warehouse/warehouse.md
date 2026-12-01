# Warehouse (store and bin)

A store or a bin is an ERPNext Warehouse. The Store app adds a location code and a location type.

## Location type

| Type | Use |
|---|---|
| receiving | Dock. GRN accepted quantity lands here. Stock here cannot be issued. Putaway is the way out to storage. |
| storage | Racks and the store itself, such as Stores - KFPL. Issuable after putaway. |
| quarantine | Pending QC. |
| rejected | Rejected and damaged quantity. |
| dispatch | Dispatch area. |

Location code is unique. The bin typed on a putaway, such as WH1-F1-R1-S1, is stored on the putaway line. It becomes a warehouse only when a warehouse with that code exists.

## Rules

- A disabled or group warehouse is not a putaway target.
- Putaway to storage requires location type storage.
- Issue refuses Receiving, and refuses quarantine and rejected stock.
- Transfer refuses a move that starts in Receiving. Use Store Putaway for that.
- Return of unused stock must land on an active storage or rejected location.

## Scenario

**The store is Stores - KFPL and the shelf is WH1-F1-R1-S1.**  
Putaway Store is Stores - KFPL. Putaway Location is WH1-F1-R1-S1. The stock ledger shows the quantity in Stores - KFPL.
