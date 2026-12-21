# Purchase Receipt (GRN)

The GRN is a normal Purchase Receipt. The Store app adds the gate link, invoice fields, quantity differences, GST percent, and the value check. Submit receives stock into the Receiving warehouse.

The Store tab is three short columns: the receipt, the gate (vehicle, driver, phone, transport, arrived, who received it), and the amounts. From the gate, freight, and the note start closed. The note box is two lines; the full text is still in the field.

## What the GRN screen shows

These are stored on the receipt: gate entry, arrival, invoice number and date, PO number, GST type, fill rate, invoice total, GRN value, GST amount, the ₹2 difference, freight and unloading, the note, and the invoice photos. Each line stores the item, billed qty, accepted qty, rate, discount, GST percent, GST amount, supplier batch, manufacture date, expiry, and a one-line note.

These stay on the other document, and Connections opens them:

- On hand, pending putaway, and lot status stay on the Batch.
- The bin and who put the lot away stay on Store Putaway.
- A reason typed while editing a submitted GRN is not stored. Frappe keeps the version timeline.

A linked Purchase Order is the line's Purchase Order. A number that is not a real PO stays in PO Number.

## Link to the gate

`custom_gate_entry` points at the Gate Entry.

- Submit of a non-return GRN sets that gate to CLOSED.
- Cancel sets it back to OPEN when this was the only submitted GRN and the gate has no Close Reason.
- Create GRN from the gate reuses a draft or submitted GRN. It does not create a second active GRN.
- A cancelled GRN does not block a new one.

A GRN can be saved as a draft with no items. Submit still requires at least one line with quantity above zero, and a rate above zero excluding GST.

Submit also requires the store person’s receiving photos: at least one picture taken while checking the material after the gate entry. Invoice photos do not count as that check. Without a receiving photo the GRN stays a draft.

When the item has Has Expiry Date, or manufacture or expiry required, Manufacture Date and Expiry Date are mandatory before submit. This was already enforced on submit. The line now shows the two dates and marks them required. Those dates are copied onto the Batch and, later, onto Store Putaway. This is the locked path: the GRN creates the lot, and Store Putaway only places it.

A line whose item is QC Required stays a draft until a Quality Inspection for that item, on this GRN, is submitted with status Accepted. Accepted is what allows the item to be used. A Rejected inspection does not. The lot is then received as pending putaway. Receipts already submitted, including PR-26-00001, are not sent back through this check.

Require Lot on GRN and QC Required are set on the production materials that are in the lots and the recipes: ingredients, flavours, concentrates, acids, labels, caps, containers, boxes, and other packaging. Variant templates, maintenance spares, stationery, electrical items, and items that are not in both the lots and the item list do not carry those flags.

## Where stock lands

Accepted quantity goes to Receiving. Rejected quantity is `custom_damaged_qty` on the good line. On submit, that quantity is copied onto a reject line and received into the Rejected warehouse. Do not also type ERPNext Rejected Quantity, or the stock is doubled.

The line field `qty` is the accepted quantity.

## Quantity on a line

| Field | Meaning |
|---|---|
| Billed Qty (`custom_ordered_qty`) | Quantity on the supplier invoice |
| Accepted Qty (`qty`) | Quantity received as good |
| Rejected Qty (`custom_damaged_qty`) | Quantity received into Rejected |
| Short | Billed minus accepted minus rejected, when that is positive and a billed qty exists |
| Excess | Accepted plus rejected minus billed, when that is positive and a billed qty exists |

Fill rate is accepted divided by PO qty, or by billed qty when there is no PO qty.

Receiving more than the PO still has pending needs a Store Manager. Mismatch type Increased is the same exception.

## Source of the goods

Purchase Order is on the GRN, next to Invoice No. ERPNext also keeps a Purchase Order link on each item row. That row field is read-only and is not a column in the item grid, so the header field is the one to set.

When Arrival is PO, that field is required. Saving copies it onto each item line, and onto the matching purchase order line when the item appears once on that order. LOCAL, Invoice, Courier, and Return do not need it.

Supplier approval HOLD or BLOCKED refuses the GRN.

Invoice number and invoice date stay optional. A local arrival requires Supplier Name on submit. The supplier link is optional. When the bill has an invoice number, type it. A blank invoice number stays blank.

PO delay and invoice delay are still calculated and stored. They are hidden on the form.

## Money

The item grid shows the item name, PO qty, bill qty, accepted qty, UOM, rate, discount percent, discount amount, GST percent, and GST amount.

An empty rate is filled from the supplier's Item Price on the buying price list. If that supplier has no price, the price list row with no supplier is used. A rate already typed is left as it is.

GST type chooses the purchase tax template: IGST uses the company's Out-State input template, and CGST/SGST uses the In-State template. Each line takes the Item Tax Template from the item for this company, preferring the one whose GST rate matches the line. That is what makes the tax rows use the item's tax category. Freight and unloading set to Extra Now are added as charges on the same taxes table. Below that, ERPNext shows the item total, total taxes and charges, grand total, and rounded total.

GST percent is also stored on the line (`custom_gst_rate`). GST amount is the taxable amount times that percent, rounded to the nearest rupee. The line Total is the taxable amount rounded to the nearest rupee, plus that GST. The item Amount stays the taxable value, so stock is valued without GST.

On the Ajanta bottle line, 99,946 × 7.47 is ₹7,46,596.62. GST at 18% rounds to ₹1,34,387. Item total plus that GST is ₹8,80,983.62, and the rounded total is ₹8,80,984.

PR-26-00001 was already submitted with an empty tax table, so the grand total was only the taxable amount. The tax was written onto that submitted receipt afterwards. The receipt was not cancelled. Stock quantity, the ₹7.47 rate, the warehouse, the lot, the stock ledger, Store Putaway PUT-20261122-0001, and Gate Entry GE-2026-00004 were left as posted. GST is a Total charge, so it is not added to the stock value. This receipt has no accounts ledger rows. Input GST is claimed when the purchase invoice is made.

GRN value is the grand total when the tax table has an amount. Otherwise it is the sum of the line totals. On this receipt that is ₹8,80,983.62. The invoice total is ₹8,80,984.01, so the difference is ₹0.39 and the ₹2 flag stays off.

If Invoice Total is filled and it differs from the GRN value by more than ₹2, Value Difference Above ₹2 is ticked. The document still submits.

Discount can be entered as a percent or as an amount. The line rate is the price after discount.

An empty draft used to crash because the rounded total was blank. Blank totals are set to 0 before validate when there are no items.

## Invoice reading

The Store menu on a draft GRN has Read Invoice only. Load Gate Entry Data and Copy Invoice Images are not offered. Create GRN copies only the invoice images, the material photos, the purchase order when the gate has one, the material request when the gate has one, the supplier name, the arrival type, and notes. Vehicle, driver, and the gate invoice number are not copied. Receiving photos are the pictures taken while unloading, and those are added on the GRN.

Print format is K95 Purchase Receipt. A purchase return uses the same format with the title Purchase Return.

Read Invoice sends every invoice photo to Gemini, including a bill of more than two or three pages. Each page is reduced before it is sent so a long bill still fits in one reading. The pages are one invoice: lines from every page are merged. AI Model Key rows are tried in priority order. A quota failure tries the next key. If every key is exhausted, the message says so and the GRN stays for hand entry. The key is never shown or written into the error log.

The printed item name is matched to Item master. Extra words on the invoice, such as "200 ML FANCY GMR GME BOTTLE" against item "200 ML FANCY BOTTLE", still match when the item name words are all present.

## Scenarios

**Gate has a supplier and no lines.**  
Create GRN opens an empty draft. The user adds lines, or reads the invoice, then submits.

**Invoice order number is not a Purchase Order.**  
Submit needs PO Bypass, a Store Manager, and a reason. The typed number is kept on the GRN.

**Invoice total and GRN value differ by a few paise.**  
No flag. The flag starts above ₹2.

**Rejected quantity is entered.**  
Submit splits it into the rejected warehouse and can create a Store Damage Report.

**Short or rejected quantity should be claimed.**  
Create Debit Note from the GRN. Amount is short plus rejected, times the rate.

**Submit with no receiving photo.**  
Submit is refused. The draft remains. Gate material photos do not count as receiving photos. Add Receiving Proof with no saved photo shows the message and leaves the page usable. Invoice No is not required when Arrival is Local.

**A QC item has no Accepted Quality Inspection on the gate.**  
Submit is refused. The inspection is created from the gate entry and must be Accepted there. Submitting the GRN then links that inspection to the GRN.

**Put the accepted quantity into a store.**  
On a submitted GRN, Create → Store Putaway opens a new Store Putaway. The lines are the lots still in Receiving, with the item name and the full quantity left there. The store and the bin are chosen on that page. A purchase return has no Store Putaway button. If Receiving is already empty, the button says so and does not open a blank putaway.

**Items should come from the purchase order.**  
Get Items From → Purchase Order still adds lines, and the user can pick which PO lines to bring. Create GRN from a gate that has a Purchase Order already brings those lines. A line linked to a purchase order item stores that order quantity in PO Qty. A line typed by hand has no PO Qty, because there is no purchase order item behind it.

Bill is final, Show all items, Quality approval required, and Freight and unloading are not on the form. Extra freight or unloading is a Landed Cost Voucher.

**That Quality Inspection is Rejected.**  
Submit is refused. The item is not accepted for use.

**Strict supplier-item mapping is on.**  
An item with no Item Supplier row for this supplier is refused unless Show All Items is ticked on the GRN.

**Stock was put away and someone cancels the GRN.**  
The gate would reopen, but the cancel fails while the batch quantity is no longer in Receiving.
