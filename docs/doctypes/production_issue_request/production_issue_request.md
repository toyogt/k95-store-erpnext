# Production Issue Request

Production asks the store for the materials of one recipe. Ingredients and packaging are two tables. The status on the form is the Workflow.

Start Packing suggests lots and does not reserve them. Mark Packed reads live stock and reserves. A short lot takes the rest from the next eligible lot. Issued lines are skipped the next time. A partial line is packed only for the quantity still open, and that line needs a remark before it is issued. Line status is Partially Issue or Issued. Fill rate is issued lines against requested lines.

After quality approves, the lots stay as they are. Cancel releases a reservation that has not been issued. Return sends issued quantity back to those lots. Close needs a Store Manager remark and releases anything still reserved.

## Who does what

| Status | Who | What happens |
|---|---|---|
| Draft | Requester | The serial is assigned. The requester picks the finished item and one recipe version, then the litres or batches. |
| With Store | Store | The requester has asked. The store accepts or sends it back. |
| Accepted | Store | The store starts picking. Lots are chosen FEFO and reserved. |
| Picking | Store picker | Each chosen line shows the lot, the bin, and the cost. The picker types the location code, the item code, and the lot id from the rack and the sticker. |
| Pick Confirmed | Store | Every line matched. The store assigns a quality person and sends it on. |
| With Quality | Quality | Quality adds a photo of the picked material, saves, and approves. A mismatch sends the pick back. |
| Approved | Store | Issue posts a Store Issue and the stock of those lots is reduced. |
| Issued | Store | The stock has left. |
| Cancelled | Store | Active reservations are released. Stock already issued is not reversed here. |

## Rules

- The production serial is `PS-YYYYMMDD-####`. It is assigned on the new form and again on save if that number was taken. A serial is used once.
- The recipe list is the active submitted BOMs of the finished item. One finished item can have several recipe versions. The requester chooses one.
- A recipe line is an Ingredient or Packaging. The recipe line can say which. Otherwise the item's store category decides, and anything else is an Ingredient.
- Line Cost is the cost of the lots chosen for that line. Material Cost is the total. The rate is the inward rate of that lot in that warehouse.
- Confirm Pick accepts a line only when the scanned location, item, and lot match the line the system chose. The location match is the bin code, or the warehouse when no bin was recorded.
- Save the scans before Confirm Pick. Save the quality photo before Approve.
- Asking the store, accepting, picking, confirming, sending to quality, approving, and issuing are Workflow actions. The old Store buttons are not on the form.

## Scenario

**The picker scans a lot from a different bin.**  
Confirm Pick stops. The line stays unverified until the location, the item, and the lot all match the chosen row.
