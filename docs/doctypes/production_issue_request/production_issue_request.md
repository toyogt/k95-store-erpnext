# Production Issue Request

Production asks the store for the materials of one product BOM. Ingredients and packaging are two tables. The status on the form is the Workflow.

A new request shows the finished item, the product BOM, and the batch size. Status, materials, and the later sections appear after the first save. A blank field stays hidden until it has a value. Batch size can be edited only while the request is Draft.

Start Picking suggests lots and does not reserve them. Each recipe line is a grid row, the same kind of grid as Picking. The gear on that grid chooses the columns. The picker scans the lot, then the location shown for that lot. Any line can be scanned. After every line is confirmed, the recipe is verified. Confirm Packing reads live stock and reserves. Allow Partial Issue in Store Settings is off by default. While it is off, the flow stops unless every open line has its full quantity. While it is on, a short issue needs one remark, and only the Store Manager can issue it.

After quality approves, the lots stay as they are. Cancel releases a reservation that has not been issued. Return opens a Production Issue Return. The issued quantity comes back only after the Store Manager approves that return. Close needs a Store Manager remark and releases anything still reserved.

Connections on the request show the Store Issue documents and the Production Issue Return documents for that request.

## Who does what

| Status | Who | What happens |
|---|---|---|
| Draft | Requester | The serial is assigned. The requester picks the finished item and one product BOM, then the litres or batches, then Submit. |
| Submitted | Store | The store Accepts the request or Sends Back. |
| Accepted | Store | Start Picking suggests lots. Nothing is reserved yet. |
| Picking | Store picker | Scan the lot, then the location shown for that lot. Any line can be scanned. Confirm Packing reserves the live quantity. |
| Packed | Store | The recipe is verified. Send for Quality Check. |
| Quality Review | Recipe Quality Approver | Quality adds photos, saves, and Approves. Any user with Recipe Quality Approver can approve. Send Back returns the pick. |
| Approved | Store | Issue posts a Store Issue and the stock of those lots is reduced. |
| Partially Issued | Store | Some lines are still short. Issue Again starts the next pick for the quantity still open. |
| Issued | Store | The stock has left. Return asks the Store Manager. |
| Closed | Store Manager | A remark is required. Anything still reserved is released. |
| Cancelled | Store Manager | Active reservations are released. Stock already issued is not reversed here. |

## Rules

- The production serial is `K95-PIR-0001`. It is assigned on the new form and again on save if that number was taken. A serial is used once. Older serials stay as they were given.
- The product BOM list is the active submitted BOMs of the finished item. One finished item can have several versions. The requester chooses one.
- A BOM line is an Ingredient or Packaging. The BOM line can say which. Otherwise the item's store category decides, and anything else is an Ingredient.
- Line Cost is the cost of the lots chosen for that line. Material Cost is the total. The rate is the inward rate of that lot in that warehouse.
- A pick line is confirmed when the scanned lot and location match that line. The picker scans the lot first, then the location id shown for that lot. Any unfinished line can be scanned. The item scan is not required. A wrong scan is not accepted. After every line is confirmed, the recipe is verified.
- The master QR in Store Settings confirms the lot and the location of one line. It changes every day. Print Master QR is on Store Settings.
- The location scan is the bin sticker. Print it from Store Location with QR Label, Print QR (4×6). The code inside the sticker is the location code, for example WH1-F1-S2-R1.
- The lot scan is the lot sticker. Print it from the Batch with QR Label, Print QR (4×6). The lot is created when the GRN is submitted, and the sticker is made when the lot is saved. The code inside the sticker is the lot id, for example LOT-20261219-0001.
- The picklist, the request sheet, and the Store Issue receipt also carry a QR labelled Scan to open. That QR opens the document. It is not one of the pick scans.
- Before Send for Quality Check, the lot and the location on each line must be scanned. Confirm Packing uses the same check. Save the quality photos before Approve.
- Upload Photos takes several pictures at once. Each picture is shrunk to 1600 pixels on the long side. The stored file is a JPEG named with -qc.jpg.
- A short issue uses one Remarks field. Only the Store Manager can issue that request.
- A workflow action can be renamed, for example Accept to Accept Request. Saving the workflow creates the new action name before the link check, the flow follows the next status, and a later setup keeps the renamed action.
- Store QR Scan Bypass is off unless Store Settings turns it on and Activate has stored that copy. When it is on, the ticked scans can be skipped. If bypass is on and no scan is ticked, location, item, and lot can all be skipped.
- The printer icon prints Production Material Issue Request. That is the default print of this doctype. Print also offers Picklist. The picklist is always one A4 landscape page. It shows the material, requested quantity, supplier, lot, expiry, location, and pick quantity, and it leaves a signature line at the bottom. The print page also has Get PDF. Both sheets carry a QR labelled Scan to open. The QR opens this request. Lot stickers and location labels carry their own QR. A test can skip the scan check; the floor still requires the lot scan and the location scan unless the activated bypass allows a skip.
- Issue Again is available only when the request is Partially Issued.
- Submit, Accept, Start Picking, Confirm Packing, Send for Quality Check, Approve, Issue, and Issue Again are Workflow actions.

## Scenario

**The picker scans a lot from a different bin.**  
Confirm Packing stops. The line stays unverified until the lot and the location match the chosen row.
