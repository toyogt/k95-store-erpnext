# Do's

## Tell me before a change rewrites something that is already posted

The app already has documents and rules. A change can break a rule, or it can modify a document that other documents depend on.

Before that kind of change, check what is already posted. If the change would cancel, amend, repost stock, repost accounts, or rewrite a rule those documents use, stop and say so. Name the document and what would change. Do not do that quietly.

A posted Goods Received Note is one of those documents. Cancelling it reverses the stock in Receiving. That can reopen the gate and leave a submitted putaway pointing at stock that is no longer there.

## What was done on PR-26-00001

The receipt was submitted with the tax template name filled and the tax rows empty, so the grand total was only the taxable amount. GST was written onto that same submitted receipt.

Left as posted:

- Stock ledger: 99,946 pieces at ₹7.47 in Receiving - KFPL, value ₹7,46,596.62
- Lot LOT-20261122-0001 and its batch bundle
- Store Putaway PUT-20261122-0001
- Gate Entry GE-2026-00004, still closed
- No accounts ledger was created, and none was added. Input GST is claimed on the purchase invoice.

Written on the receipt only:

- Item tax category GST 18% - KFPL, treatment Taxable, IGST 18%, GST ₹1,34,387
- Tax row Input IGST - KFPL at 18% for ₹1,34,387, category Total, so it does not enter the stock value
- Grand total ₹8,80,983.62, rounded total ₹8,80,984

## Submit of a new GRN

A new GRN stays a draft until the store person’s receiving photos are attached. A QC item also stays a draft until an Accepted Quality Inspection on that GRN allows the item to be used. This check runs at submit. It does not reopen a GRN that is already submitted.
