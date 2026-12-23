# Production Issue Request

Production asks the store for the materials of one product BOM. Ingredients and packaging are two tables. The status on the form is the Workflow.

The form is in sections: Request, Batch Size, Status, Materials, Picking, and Quality. The recipe field is Product BOM. The quantity the requester enters is labelled Batch Size. Notes, Remarks, and Close Remarks stay hidden until a remark is written, a line is short, or the request can be closed. Close Remarks appears once the request is Issued, Partially Issued, or Closed.

Start Picking suggests lots and does not reserve them. Each recipe line is a grid row, the same kind of grid as Picking. The gear on that grid chooses the columns. Lot, Location, Supplier, MFG, Expiry, Scan, and Method are on the line and can be turned on there. Confirm Packing reads live stock and reserves. A short lot takes the rest from the next eligible lot. Allow Partial Issue in Store Settings is off by default. While it is off, Start Picking and Confirm Packing stop unless every open line has its full quantity and every lot is scanned. While it is on, a short line can be packed, and that line needs a remark before it is issued. Issued lines are skipped the next time. Line status is Partially Issued or Issued. Fill rate is issued lines against requested lines.

After quality approves, the lots stay as they are. Cancel releases a reservation that has not been issued. Return opens a Production Issue Return. The issued quantity comes back only after the Store Manager approves that return. Close needs a Store Manager remark and releases anything still reserved.

Connections on the request show the Store Issue documents and the Production Issue Return documents for that request.

## Who does what

| Status | Who | What happens |
|---|---|---|
| Draft | Requester | The serial is assigned. The requester picks the finished item and one product BOM, then the litres or batches, then Submit. |
| Submitted | Store | The store Accepts the request or Sends Back. |
| Accepted | Store | Start Picking suggests lots. Nothing is reserved yet. |
| Picking | Store picker | The form names the location to scan, then the item, then the lot. A matching scan says it succeeded. A wrong scan is not accepted and the form repeats what to scan. Confirm Packing reserves the live quantity. |
| Packed | Store | The item and the lot must already be scanned. The store assigns a quality person and uses Send for Quality Check. |
| Quality Review | Quality | Quality adds a photo of the picked material, saves, and Approves. Send Back returns the pick. |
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
- A pick line is confirmed only when the scanned location, item, and lot match the line the system chose. The location match is the bin code, or the warehouse when no bin was recorded. On Picking, the headline names the location to scan for the current line. Scan QR asks for that same code. A matching scan shows Scan successful and names the next code. A wrong scan shows Scan not accepted and does not fill the line. The order stays location, item, lot. A scan may also be a desk link whose last part is that code. After the lot matches, the line is saved and Verified is set.
- The location scan is the bin sticker. Print it from Store Location with QR Label, Print QR (4×6). The code inside the sticker is the location code, for example WH1-F1-S2-R1.
- The item scan is the item code. The store does not print an item sticker. The lot sticker shows the item code as text. The picker can type that code, or scan a code that is exactly the item code.
- The lot scan is the lot sticker. Print it from the Batch with QR Label, Print QR (4×6). The lot is created when the GRN is submitted, and the sticker is made when the lot is saved. The code inside the sticker is the lot id, for example LOT-20261219-0001.
- The picklist, the request sheet, and the Store Issue receipt also carry a QR labelled Scan to open. That QR opens the document. It is not one of the three pick scans.
- Before Send for Quality Check, the item and the lot on each line must be scanned. Confirm Packing uses the same check. Save the scans before Confirm Packing. Save the quality photo before Approve.
- Upload Photo on Quality Proof shrinks the picture to 1600 pixels on the long side before it is sent. Save compresses a photo that was attached another way. The stored file is a JPEG named with -qc.jpg.
- Store QR Scan Bypass is off unless Store Settings turns it on and Activate has stored that copy. When it is on, the ticked scans can be skipped. If bypass is on and no scan is ticked, location, item, and lot can all be skipped.
- The printer icon prints Production Material Issue Request. That is the default print of this doctype. Print also offers Picklist. The picklist is always one A4 landscape page. It shows the material, requested quantity, supplier, lot, expiry, location, and pick quantity, and it leaves a signature line at the bottom. The print page also has Get PDF. Both sheets carry a QR labelled Scan to open. The QR opens this request. Lot stickers and location labels carry their own QR. A test can skip the scan check; the floor still requires the three scans unless the activated bypass allows a skip.
- Issue Again is available only when the request is Partially Issued.
- Submit, Accept, Start Picking, Confirm Packing, Send for Quality Check, Approve, Issue, and Issue Again are Workflow actions.

## Scenario

**The picker scans a lot from a different bin.**  
Confirm Packing stops. The line stays unverified until the location, the item, and the lot all match the chosen row.
