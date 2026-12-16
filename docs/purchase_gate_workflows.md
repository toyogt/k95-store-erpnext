# Purchase, gate, and asset workflows

Living notes for the purchase-side documents used with Gate Entry. Code is the source of truth. When a rule changes, update this file in the same change.

Last updated: 12 Dec 2026.

How stock normally moves in this factory:

1. Gate Entry records the arrival. It does not create stock.
2. Purchase Receipt (GRN) receives accepted quantity into Receiving and rejected quantity into Rejected.
3. Store Putaway moves the lot from Receiving onto a storage warehouse. Putaway posts the stock ledger itself. It does not create a Stock Entry.
4. Issue, transfer, and vendor return use stock only after it has left Receiving.

The buttons on a submitted Purchase Receipt (Create → Purchase Return, Make Stock Entry, Retention Stock Entry, and View → Asset / Asset Movement) are ERPNext buttons. The Store app does not replace them. The rules below say what each one does, and where the store process already covers the same job.

## 1. Mark Closed and Cancel on Gate Entry

Gate Entry has two different ideas: **Status** (OPEN or CLOSED) and **workflow state** (Draft, Pending Verification, Submitted, Closed, Cancelled).

| Action | Who | What it does | Stock |
|---|---|---|---|
| Mark Closed | Store Manager or System Manager, only while Status is OPEN | Asks for a reason, saves it in Close Reason, sets Status to CLOSED and workflow state to Closed. The document stays submitted. | None |
| Cancel | Gate Entry Editor, Store Manager, or System Manager, from workflow state Submitted | Sets workflow state to Cancelled and cancels the document. | None |

**Mark Closed** means this arrival will not be received. Use it when the vehicle came and left without a GRN: wrong material, turned away at the gate, a duplicate arrival, or receiving is finished by hand. Create GRN is hidden once Status is CLOSED.

A submitted non-return GRN also sets Status to CLOSED. That automatic close does not fill Close Reason and does not change the workflow state to Closed. If that GRN is later cancelled, and it was the only submitted GRN, Status goes back to OPEN **only when Close Reason is empty**. A Store Manager close is not undone by cancelling a GRN.

**Cancel** voids the arrival record. Use it when the gate entry itself should not stand: entered by mistake, or the visit is cancelled before or instead of receiving. A cancelled gate cannot be used to create a GRN. Cancel does not reverse stock, because the gate never received any.

A closed gate cannot be deleted. A gate that still has a submitted GRN cannot be deleted.

## 2. Landed cost

Landed cost is the extra cost of getting the goods in, after the item price: freight, unloading, customs, insurance, and similar charges. It is not a new quantity. It raises the value of stock that is already received.

ERPNext stores it on a **Landed Cost Voucher**. Submit of that voucher:

- Splits the charge across the GRN lines by quantity, by amount, or by amounts typed by hand.
- Adds that share to each line's valuation rate.
- Reposts the stock ledger so the lot is worth more. Later issues and consumption carry that higher rate.
- Posts the accounting entry: stock (or the fixed-asset / CWIP account) is debited, and the expense account on the voucher is credited.
- Does not change quantity, the supplier bill quantity, or the gate.

On this site the charge is entered on the GRN, not typed as a separate voucher first.

| Freight or unloading option | What happens |
|---|---|
| NONE, or amount 0 | No landed cost. The item rate stays the invoice rate. GST is still excluded from stock value. |
| Extra Now | On GRN submit, a Landed Cost Voucher is created and submitted at once. The same amount is also added as an Actual charge on the GRN tax table, so the grand total includes it. |
| Extra Later | A Store GRN Charge row is saved as pending. The voucher is posted later, when the real freight or unloading amount is known (`post_later_charge`). |

Allocation uses the GRN basis. The default is VALUE (by amount). The expense account is Landed Cost Account in Store Settings. If that account is empty, the first expense account of the company is used, and if none exists the submit stops.

Use landed cost when the supplier invoice rate is only the material price and the company paid (or will pay) freight or unloading that should sit in inventory value. Leave it NONE when the invoice rate already includes those costs, or when the charge should stay an expense and not enter the item value.

A purchase return does not create a landed cost voucher. The store hook skips charges when the receipt is a return.

## 3. Stock Entry from the Purchase Receipt

**Make Stock Entry** on a submitted GRN opens a draft **Stock Entry** of purpose Material Transfer.

- Source warehouse is the warehouse on the GRN line (Receiving for accepted goods, Rejected for a reject line).
- Target warehouse is blank. The user chooses it and submits.
- Batch and serial details are copied from the receipt.
- Nothing is posted until that Stock Entry is submitted.

Impact of submitting it: quantity leaves the source warehouse and enters the target warehouse. Value moves with the quantity. No new stock is received, and the supplier balance does not change.

In this factory that button is not the normal next step after a GRN. Store Putaway is. Create → Store Putaway on the submitted GRN opens it with the lots, item names, and the full quantity still in Receiving. Putaway posts the ledger directly and records the bin. A Stock Entry that tries to move stock out of Receiving is refused unless one of these is true:

- The lot is pending putaway and the target location type is storage.
- The lot is pending QC or pending putaway and the target is rejected or quarantine.
- The lot is held and the target is rejected.

A Material Issue from Receiving is always refused. Put the lot away first.

Use Make Stock Entry only for a transfer ERPNext must own as a Stock Entry, and only when the lot is already allowed to leave its warehouse. Day-to-day movement from the gate to a rack is Store Putaway. Movement between racks after that is Store Transfer.

## 4. Retention Stock Entry

**Retention Stock Entry** keeps a sample of a batch aside for QC or the lab. It is a Material Transfer from the warehouse where the GRN received the goods into the **Sample Retention Warehouse** set in Stock Settings.

It runs only when all of these are true:

- The item has **Retain Sample**, **Has Batch No**, and a **Max Sample Quantity**.
- The GRN line has a sample quantity, and that quantity is not above the received quantity or the remaining sample allowance for that batch.
- The receipt is submitted and not closed.

The button opens a draft Stock Entry. It does not submit it. If no line qualifies, the message says the receipt has no item with Retain Sample enabled. If the sample warehouse is not set in Stock Settings, there is nowhere to put the sample.

Impact: the sample quantity leaves usable stock and sits in the retention warehouse under the same batch. It is still company stock. It is not issued, not returned to the supplier, and not a debit. The retained quantity counts toward the item's max sample for that batch, so a second retention for the same batch is reduced or blocked once the max is reached.

Use it when a quality sample must be stored separately from the quantity that can be put away and issued. Do not use it to quarantine a full lot, to reject damaged goods, or to move the receipt from Receiving to a rack. Those are Quality Inspection, the rejected warehouse, and Store Putaway.

The store app does not add its own retention document. This button is standard ERPNext.

## 5. Purchase Return Request and Purchase Return

These answer different questions. The request is the store asking for a return. A purchase return is stock leaving back to the supplier.

### Purchase Return Request

A Purchase Return Request (`SDN-.YYYY.-.#####`, formerly Store Debit Note) is the store's request for quantity that was billed but not accepted, or that was rejected. It is not an ERPNext Purchase Invoice debit note. It does not post accounts and it does not move stock.

Workflow is Draft, then Pending Verification, then Submitted. Submit needs remarks and at least one photo.

It is created in two ways:

- Automatically when a non-return GRN is submitted and short quantity plus rejected quantity is greater than zero. One open request is kept per GRN.
- From the GRN button **Purchase Return Request**, which opens that draft, or creates it if the quantities are still there.

Each line amount is (short + rejected) × rate. Short is billed minus accepted minus rejected, when that result is positive. Rejected quantity is already in the Rejected warehouse. Short quantity was never received. A line can also carry return quantity, warehouse, and lot.

Use it when the store wants material sent back or the difference claimed. Submitting the request does not reduce stock and it does not reduce the supplier ledger. After it is submitted, Accounts uses **Create Purchase Return**. A GRN with no short and no rejected quantity cannot create one.

### Purchase Return

**Create → Purchase Return** on a submitted GRN makes another Purchase Receipt with **Is Return** ticked, negative quantities, and **Return Against** set to the original GRN. Submitting it removes that quantity from stock and reduces what the original receipt still counts as received.

If the original line has ERPNext rejected quantity, the button asks whether to return from the rejected warehouse or from the accepted warehouse.

Impact:

- Stock goes down in the warehouse on the return line.
- The original GRN's returned quantity goes up. You cannot return more than was received, minus what was already returned.
- The supplier on the return must match the original receipt.
- The posting time cannot be before the original receipt.
- Submitted assets linked to the receipt must be cancelled before a purchase return can be made.
- The store hooks skip gate close, landed cost, damage reports, and the debit note when the receipt is a return. Cancelling the return does not reopen the gate.

### Store Vendor Return

This is the store's own path for sending goods back. A manager must approve it. Post then creates the purchase return above.

- Quantity must be on hand at a storage or rejected location. Receiving is not allowed. Put the lot away, or into Rejected, first.
- The created return is linked to the original GRN when the vendor return names one, and it keeps that GRN's gate entry.
- It does not create a Purchase Return Request.

### When to use which

| Situation | Use |
|---|---|
| Invoice qty is higher than accepted qty, or some qty was rejected, and the store should ask for a return | Purchase Return Request. Stock of the short qty was never received. Rejected qty stays in Rejected until Accounts creates the purchase return and that receipt is submitted. |
| Received goods must physically go back to the supplier | Store Vendor Return after the lot is in storage or Rejected. That posts the Purchase Return. |
| The whole GRN was a mistake and nothing has been put away | Cancel the GRN. That reverses Receiving. Do not also make a purchase return for the same quantity. |
| The gate arrival should never have been received | Mark Closed or Cancel on the gate. Neither one returns stock. |

A debit note and a purchase return can both exist. The note claims the billed difference. The return is the later physical dispatch of the rejected or unwanted quantity.

## 6. Asset

An **Asset** is a fixed asset: a machine, vehicle, or other item the company capitalises and depreciates. It is not a store lot.

The item must be **Is Fixed Asset**, and it is not a stock item. Asset Category on the item supplies the accounts and the depreciation defaults. Naming series is `ACC-ASS-.YYYY.-`.

Where it comes from:

- Submit of a Purchase Receipt or a Purchase Invoice that updates stock. If the item has **Auto Create Assets** and an asset naming series, ERPNext creates one draft Asset per quantity, or one grouped asset when the item is a grouped asset. The line needs an asset location.
- If auto-create is off, the receipt says assets were not created and someone creates the Asset by hand, linked to that Purchase Receipt and line.
- An existing asset can be entered with **Is Existing Asset**, without a purchase receipt, to bring in cost and depreciation already booked outside this system.

What submit of the Asset does:

- Books the asset. With perpetual inventory, the receipt already debited the fixed-asset account, or capital work in progress when the category uses CWIP. The purchase invoice later clears asset-received-but-not-billed.
- If **Calculate Depreciation** is on, the draft depreciation schedules become active. Depreciation itself is a later journal entry, not a stock move.
- Creates and submits an Asset Movement of purpose Receipt, which sets the asset location and custodian.
- Gross purchase amount is the value of that one asset. Total asset cost is gross purchase amount plus additional asset cost. Landed cost on a fixed-asset receipt is included in that value, and every asset for the line must already exist before the landed cost voucher can be submitted.

Status moves through Draft, Submitted, Partially Depreciated, Fully Depreciated, and can become Sold, Scrapped, In Maintenance, or Out of Order.

Use an Asset when the purchase is a capital item, not raw material or packing for the store. Do not receive a fixed asset through the gate → GRN → putaway lot flow as if it were inventory. A normal store item stays an Item, Batch, and warehouse balance. Cancelling the purchase receipt deletes auto-created assets only when they are still drafts; submitted assets must be cancelled first, and a purchase return is blocked while submitted assets remain.

The store app does not override Asset.

## 7. Asset Movement

**Asset Movement** records where a fixed asset is and who holds it. It does not change warehouse quantity, batch stock, or the stock ledger.

| Purpose | What it records | Required |
|---|---|---|
| Receipt | Asset arrived at a location, optionally to an employee | Target location |
| Issue | Asset handed to an employee | To employee. From employee must be the current custodian when set. |
| Transfer | Asset moved from one location to another | Target location. Source and target must differ. Draft, scrapped, and sold assets cannot be transferred. |
| Transfer and Issue | Moved and handed to an employee in one step | Target location and both employees |

Submit writes the latest location and custodian back onto the Asset and adds an Asset Activity line. Cancel restores the previous location and custodian from the last submitted movement. The movement date cannot be earlier than the previous movement for that asset. The asset's company must match the movement.

When to use it:

- It is created automatically when an Asset is submitted, as a Receipt, linked to the Purchase Receipt or Purchase Invoice.
- Use Issue when an employee takes the asset.
- Use Transfer when the asset moves to another location and stays with the company, not with a new custodian.
- Use Transfer and Issue when it both moves and is issued.
- From the GRN, **View → Asset Movement** lists movements whose reference is that receipt. **View → Asset** lists assets linked to that receipt.

Do not use Asset Movement to put away store material, to return goods to a supplier, or to retain a QC sample. Those are Store Putaway, Purchase Return, and Retention Stock Entry.

## Decisions from 12 Dec 2026, afternoon

These are the working answers from the follow-up. They are not all built yet. The chat that produced them is in [Chat log](chat_log.md).

### Gate already has a submitted GRN

Mark Closed is not available. Submit of the GRN already set Status to CLOSED, and the action only shows while Status is OPEN.

Cancel is still available, because that action does not look at the GRN. Cancelling the gate voids the arrival only. The submitted GRN, its stock, and its putaway stay. Do not cancel a gate that already has a submitted GRN.

A wrong GRN is corrected on the GRN, not by closing the gate.

### Cancel a GRN that has not been put away

A submitted GRN is cancelled, not deleted. Cancel reverses the quantity in Receiving and in Rejected, and reopens the gate when Close Reason is empty.

Cancel fails after putaway, because the quantity has left Receiving. Cancel the putaway first. That moves the lot back to Receiving. Then cancel the GRN.

One wrong item on a four-item bill, before putaway: cancel the whole GRN, correct that line, and submit again. A submitted GRN cannot drop a single line. After the other lines are put away, cancel only the putaway of the wrong lot, or return that lot from the warehouse where it sits.

Requested, not built: a store action that cancels the GRN only when no submitted putaway exists.

### Freight on the bill and unloading paid to labour

Stock rate is:

`(material amount + charges marked for valuation + landed cost) / quantity`

GST stays out of the stock rate.

Example: rate 100, quantity 10, freight 50 already on the supplier bill, unloading 50 paid to labour.

- Material amount: 1,000. Rate on the line stays 100.
- Freight 50 is a charge on the GRN for the supplier bill, category Valuation and Total. It raises the bill and the stock value. Freight option stays NONE. Extra Now would add the same 50 again through a Landed Cost Voucher.
- Unloading 50 is Extra Now or Extra Later. It is not on the supplier bill. The Landed Cost Voucher adds it to stock value only.

Final stock value: 1,100. Final rate: 110. Supplier bill includes the 1,000 and the 50 freight, plus GST. The 50 unloading is a separate labour payment.

### Putaway instead of Stock Entry for purchases

Agreed. Finished-goods warehouse movement stays on Stock Entry. Incoming store material moves by Store Putaway, which posts the stock ledger as Store Putaway. Do not also use Make Stock Entry on the GRN. The audit stays separable by voucher type.

### Retention in this factory

Use it only for a QC sample that must leave usable stock, and only while that quantity is still in Receiving, before putaway of the full lot. The sample warehouse needs location type storage so the Receiving transfer rule allows it. Putaway then moves only what is still in Receiving.

A sample that should stay with the lot in a QC bin is a putaway location, not a Retention Stock Entry.

### Returns

A return reduces quantity only in the warehouse named on the return line.

After putaway, the lot is not in Receiving. The GRN Purchase Return button still proposes Receiving, so that return fails until the warehouse is changed to the storage or rejected location. Store Vendor Return already uses the storage or rejected location, and it creates a Purchase Receipt with Is Return. That receipt skips the GRN-only rules.

The stock document for every physical return is that Purchase Receipt. Store Vendor Return is only the store approval in front of it. Posting both for the same goods reduces the quantity twice.

Purchase Return Request amount is `(short + rejected) × rate`. It does not reduce stock. Short quantity was never received, so it cannot be a purchase return. Rejected quantity, and good quantity being sent back, can.

The store writes the request. After it is submitted, Accounts uses Create Purchase Return. The draft copies the return quantity, the rate, the warehouse, and the lot. Stock drops when that purchase return is submitted. Short quantity stays on the request.

### What is an asset here

Capital machines and installations: filler, labelling machine, boiler, compressor, RO plant, cold room, generator, forklift, SS tank, conveyor.

Machine parts and maintenance parts (bearings, seals, belts, nozzles, filters, oil) stay stock items. They are issued to the repair and expensed. A major part that extends the life of a machine is added to that asset, not kept as a second asset.
