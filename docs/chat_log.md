# Chat log

Record of the store and purchase discussion. If the chat is lost, this file is the memory. Add the next discussion at the bottom. Do not delete older entries.

Code remains the source of truth for what the system does today. Decisions marked "not built" are agreed direction, not current behavior.

## 12 Dec 2026, morning — what the documents do

Asked for the use, impact, and when to use:

1. Mark Closed and Cancel on Gate Entry
2. Landed cost
3. Stock Entry on the purchase side
4. Retention Stock Entry
5. Store Debit Note and Purchase Return
6. Asset
7. Asset Movement

Written up in [purchase_gate_workflows.md](purchase_gate_workflows.md). Short form:

- Gate Entry records arrival and does not receive stock. Mark Closed finishes the arrival with a reason and keeps the document submitted. Cancel voids the document. A submitted GRN also sets the gate CLOSED, and that close reopens on GRN cancel only when Close Reason is empty.
- Landed cost adds freight or unloading onto stock already received. Quantity does not change. Extra Now posts a Landed Cost Voucher on GRN submit. Extra Later waits. NONE leaves the invoice rate as the stock rate. The account is Landed Cost Account in Store Settings.
- Make Stock Entry on a GRN drafts a Material Transfer out of the receipt warehouse. Store Putaway is the factory path, and it posts the stock ledger without a Stock Entry. A transfer out of Receiving is blocked except for putaway to storage or a move to Rejected or Quarantine.
- Retention Stock Entry drafts a transfer of a sample quantity into the Sample Retention Warehouse. The item needs Retain Sample, a batch, and a max sample quantity.
- Store Debit Note claims `(short + rejected) × rate`. It does not move stock or post accounts. Purchase Return is a second Purchase Receipt with negative quantity that does reduce stock. Store Vendor Return is the store approval that creates that return from a storage or rejected location.
- Asset is a capital item, created from a fixed-asset purchase, and it depreciates. Asset Movement only changes the asset's location and custodian. Receipt is created when the asset is submitted.

## 12 Dec 2026, afternoon — follow-up

### 1. Close a gate that already has a submitted GRN. Delete a wrong GRN.

Mark Closed is not offered once the GRN is submitted, because Status is already CLOSED.

Cancel is still offered. It cancels the gate only. The GRN, the stock, and any putaway remain. A gate with a submitted GRN should not be cancelled.

A wrong receipt is fixed on the GRN:

- Draft: edit or delete the draft.
- Submitted, and nothing has been put away: Cancel the GRN. Stock in Receiving and Rejected reverses. The gate reopens when Close Reason is empty. Correct the lines and submit again.
- Submitted, and putaway has moved the lot: cancel the putaway first, then the GRN. Cancel of the GRN fails while the quantity has left Receiving.
- One wrong item on a bill of four, before putaway: cancel the whole GRN. A submitted receipt cannot drop one line.
- One wrong item after the other lines are put away: cancel that lot's putaway, or return that lot from the warehouse that holds it.

Agreed direction, not built: a store action that cancels the GRN only when no submitted putaway exists. Do not delete a submitted GRN. Cancel keeps the audit.

### 2. Freight already on the bill, and unloading paid to labour

Example given: rate 100, quantity 10, freight 50 on the bill, unloading 50 for labour.

Final stock rate is 110. Stock value is 1,100.

- Line rate stays 100. Material amount is 1,000.
- Freight 50 is already the supplier's charge. Put it on the GRN taxes as Valuation and Total so the bill and the stock value both include it. Leave the freight option at NONE. Extra Now would post a Landed Cost Voucher for the same 50 and count it twice, which would make the rate 115 once unloading is added.
- Unloading 50 is not on the supplier bill. Use Extra Now or Extra Later. The Landed Cost Voucher adds 50 to stock value only. Pay the labour against that charge.
- GST stays out of the stock rate. It is still on the supplier bill.

If the rate of 100 already includes freight, do not add the 50 again. Only the unloading 50 is extra, and the rate becomes 105.

### 3. Stock Entry for finished goods, Store Putaway for purchases

Agreed. Finished-goods movement between warehouses stays a Stock Entry. Incoming material is allocated by Store Putaway. Putaway transfers Receiving to the store warehouse and records the bin, and the voucher on the stock ledger is Store Putaway.

Using Make Stock Entry on the GRN as well would mix purchase movements into the finished-goods audit and could move the same quantity twice. That button is not the purchase path.

### 4. How to use retention here

Use Retention Stock Entry for a QC sample that must leave usable stock.

- Set Sample Retention Warehouse in Stock Settings. Give that warehouse location type storage, so a transfer out of Receiving is allowed while the lot is pending putaway.
- On the raw-material item, tick Retain Sample and set the max sample quantity.
- Run the retention from the submitted GRN while the quantity is still in Receiving. Putaway then moves only what remains.

A sample that should sit in a QC bin with the rest of the lot is a putaway location, not a retention entry. Do not use retention for a rejected lot or for the full receipt.

### 5. Return after putaway, one return document, debit note then accounts

A return reduces quantity in the warehouse written on the return line.

- After putaway, the lot is in the store warehouse. A Purchase Return created from the GRN still points at Receiving, so it fails until that warehouse is changed to the store or the rejected warehouse.
- Store Vendor Return already takes from storage or rejected, for good or rejected material, and only up to the quantity on hand. Posting it creates a Purchase Receipt with Is Return and negative quantity. That is the stock reduction. The GRN rules (gate, photos, QC, purchase order, landed cost, debit note) are skipped on a return.
- The stock document should stay that one Purchase Receipt. Store Vendor Return is the approval in front of it. Creating a return from the GRN button and posting a Store Vendor Return for the same goods reduces the quantity twice.

Store Debit Note does not reduce quantity. Its amount is `(short + rejected) × rate`.

Short quantity was never received, so it cannot be a purchase return. It is a claim for accounts to take up on the purchase invoice. Rejected quantity, and good quantity being sent back, are the lines that reduce stock, at the same rate.

Agreed direction, not built:

- Store writes the Store Debit Note.
- Accounts creates the purchase return from that note, and not from the GRN button.
- The return uses the debit-note rate and only the physical quantities (rejected, and good material being sent back).
- Short quantity stays on the note as a money claim.

Cancel of the GRN reverses its stock and reopens the gate when there is no close reason. It does not cancel a putaway. A landed cost voucher or a purchase invoice linked to the GRN has to be cleared before the GRN can be cancelled.

### 6. Which items are assets

Assets in this factory are the capital machines and installations: filling machine, labelling machine, boiler, air compressor, RO plant, cold room, generator, forklift, SS tank, conveyor.

A machine part or a maintenance part is stock: bearing, seal, belt, nozzle, filter, oil, grease. Issue it when the machine is repaired. It becomes a repair expense.

A major part that extends the life of a machine (a replacement motor, a new compressor unit) is added to the cost of that existing asset. It is not a separate asset, and it is not left as loose stock forever.

### 7. Asset Movement

Understood. No further change. It tracks location and custodian only.

## 12 Dec 2026, later — rate name, QC sample, purchase return from the debit note

### 1 and 3, 6, 7

Accepted as already described. No change.

### 2. What the rate of 110 is called, and the field

The line rate stays 100. That field is `rate` on Purchase Receipt Item.

The 110 is the **Valuation Rate**. It is stored on the same GRN line in `valuation_rate`.

The extra money sits beside it:

- Freight that is a tax row considered for valuation goes into `item_tax_amount` on the line.
- Unloading (and any freight posted through a Landed Cost Voucher) goes into `landed_cost_voucher_amount` on the line.

For one item, quantity 10, rate 100, freight 50 in the valuation tax, unloading 50 on the landed cost voucher:

`valuation_rate = (1,000 + 50 + 50) / 10 = 110`

After submit, the stock ledger row for that receipt stores the same rate as `incoming_rate` and `valuation_rate`. Later issues use that ledger rate. The batch does not hold this rate.

### 4. QC sample of 3 cans of invert sugar

That is not what the QC check does.

Quality Inspection for a QC item happens while the GRN is still a draft. The sample size on the inspection is only a record of how many cans were looked at. It does not remove 3 from the GRN, and it does not remove 3 from putaway.

If the inspection is Accepted, the full accepted quantity is received into Receiving when the GRN is submitted. Putaway then moves that full quantity. Releasing or accepting QC does not add quantity back, because nothing was taken out.

If the inspection is Rejected, the GRN stays a draft. No stock was received, so there is nothing to add back.

Holding 3 cans out of usable stock is Retention Stock Entry, done after the GRN is submitted and before putaway of the full lot. Those 3 move to the sample warehouse and stay there. Accepting QC does not bring them back. Bringing them back is a separate transfer from the sample warehouse to the store.

### 5. Purchase return from the Store Debit Note

Built. The Store Debit Note still only records. Amount remains (short + rejected) × rate. It does not change stock.

**Create Purchase Return** is on the note for Accounts User, Accounts Manager, and System Manager. It drafts a Purchase Receipt with Is Return and copies the rejected lines: item, rejected quantity as a negative quantity, the note's rate, and the rejected warehouse and lot from the GRN. Submitting that receipt reduces the stock. Opening the button again opens the same draft. Short quantity is not copied, because it was never received.

Accounts User and Accounts Manager can read the note. The note stores the draft on Purchase Return. The remark "From Store Debit Note …" is the fallback if that link is empty.

---

## Session: Gate Entry + GRN modifications (Dec 12)

User asked for a set of Gate Entry and GRN edits, with two guardrails: do not hard-code roles (permission-based instead), and the QC flow changes — QC now creates the Quality Inspection from the Gate Entry directly, so store and QC work independently (no draft GRN needed first).

### Gate Entry
1. Clean print format redone in the Store Issue Receipt style (banner, stat cards, sections, GRN and QI lists, photos, signature row). File: `k95_store/store/print_format/gate_entry/gate_entry.html` + `.css` in `gate_entry.json`.
2. **Create GRN** button kept — imports all gate data onto the Purchase Receipt.
3. **Create QC Inspection** button added (visible on submitted, non-closed entries to anyone with Quality Inspection create permission). Pops an item picker limited to QC-required items, creates an Incoming QI carrying the gate entry, supplier, invoice number and date.
4. New native fields on Gate Entry: `invoice_number`, `invoice_date` (allow_on_submit). They flow onto the GRN and the QI.

### QC-first flow
- `create_quality_inspection_from_gate_entry(gate_entry, item_code)` in `inbound/qc.py` — creates the QI before any GRN exists (reference_name left empty).
- `attach_gate_quality_inspections` runs on Purchase Receipt validate — when the store creates/saves the GRN from the same gate entry, the open QI is linked to the GRN line (reference_type/name + child_row_reference set, sample size updated). The existing GRN-submit guard (`_validate_quality_inspections`) still requires an Accepted QI.

### GRN (Purchase Receipt)
1. Removed **Load Gate Entry Data** and **Copy Invoice Images** buttons (data comes via Create GRN from the gate).
2. QC-required lines without an approved test now flag an orange dashboard comment naming the items.
3. **Create Quality Inspection** button shows only when a QC-required line exists, and pops a dialog listing the item names that need inspection.
4. Item picker restricted to existing items: disabled 0, purchase item, stock item.
5. GST fix: `_purchase_tax_template` now auto-derives In-State/Out-State from supplier vs company GSTIN state codes (falls back to Supplier gst_state vs Company gst_state), sets `custom_gst_type`, and `_seed_line_item_tax_rate` writes each line's `item_tax_rate` map so the header tax rows pick up the GST and it lands in total taxes and grand total.
6. Landed Cost Voucher: new custom fields `custom_gate_entry`, `custom_grn_total_amount`, `custom_total_amount` on LCV; `_set_lcv_links` fills them when the voucher is created. LCV is already linked to the GRN natively through `purchase_receipts.receipt_document`.
7. Bill-vs-GRN value difference flag already existed (`custom_value_difference` / `custom_value_flag`, > ₹2) and now includes freight/unloading in the GRN value via the charge rows.
8. Freight/Unloading options gained **IN_BILL**: supplier put freight on his own bill as a service line with GST. Treatment — GST on that line is claimed with the purchase invoice; the basic freight value still loads into stock cost via a Landed Cost Voucher created on GRN submit. Unloading borne by us (EXTRA_NOW) posts as an Actual charge row added to the bill and into stock valuation.
9. Invoice No + Invoice Date moved to the Details tab: `_place_grn_invoice_fields` in `schema.py` reorders them right after `supplier_address`. The Store tab receipt section no longer holds them.

Files touched: `schema.py`, `inbound/grn.py`, `inbound/qc.py`, `inbound/charges.py`, `inbound/grn_bridge.py`, `hooks.py`, `public/js/purchase_receipt.js`, `store/doctype/gate_entry/gate_entry.{js,json}`, `store/print_format/gate_entry/gate_entry.{html,json}`.

---

## Session: Audit + live test of the Gate/GRN changes (Dec 12)

Full lifecycle tested on thanos.local with real documents, then cleaned up. Result: **43/43 checks passed**. The audit found 4 real bugs, all fixed and re-tested:

1. **QI from gate could not be created** — `reference_type`/`reference_name` are mandatory on Quality Inspection. Fix: property setters make them optional; `K95QualityInspection.before_submit` requires the GRN reference again at submit time.
2. **Out-State supplier got In-State template** — a stored `custom_gst_type` short-circuited GSTIN derivation. Fix: GSTIN state codes are now the source of truth; `custom_gst_type` is only a fallback when GSTINs are missing.
3. **Print format CSS missing in render** — the JSON `modified` stamp was older than the DB row so migrate skipped it. Fix: bumped stamp, re-migrated; CSS (4326 chars) now in DB and in the render.
4. **Dead code** — `_apply_gate_payload` removed from `purchase_receipt.js` after its only caller (Load Gate Entry Data) was removed.

Test evidence (created, verified, cancelled, deleted — nothing left on the site):
- Gate Entry GE-2026-00005 (invoice INV-AUDIT-001) → QI MAT-QA-2026-00003 created from gate with no GRN → GRN PR-26-00004 auto-imported invoice details and auto-linked the QI (sample = qty 10).
- GST: same-state GSTIN → Input GST Intra-state (CGST 90 + SGST 90, grand 1180); other-state GSTIN → Input GST Inter-state (IGST 180, grand 1180).
- Submit with IN_BILL freight ₹50 → LCV MAT-LCV-2026-00001 submitted, linked to GRN + gate, GRN total 1180, total with charges 1230; valuation_rate 100 → 105; Store GRN Charge CHG-00001 written.
- Print format renders new layout with linked GRN/QI and invoice details.

Static checks: JS/Python syntax clean; "Load Gate Entry Data" and "Copy Invoice Images" fully removed; new buttons permission-based, no role checks in changed server files.

---

## 2026-12-12 — Invoice fields to Details tab, QC submit relaxation, simple Purchase Return

### Asks
1. Shift Invoice No / Invoice Date from Store tab to Details tab.
2. No restriction on GRN submit when material does not need QC inspection.
3. Purchase Return: nothing mandatory, simple flow (no photos/QC/invoice rules).

### Changes
1. **Invoice fields** — verified already placed in Details tab after `supplier_address` (DB idx 98/99, `reqd=0`); user's screenshot was a stale cached page, hard refresh needed.
2. **QC relaxation** — new `K95PurchaseReceipt(PurchaseReceipt)` in `inbound/grn.py` with no-op `validate_inspection` (native check blocked submit for items with `inspection_required_before_purchase`); registered in `hooks.py` `override_doctype_class`. K95's own `_validate_quality_inspections` still gates `custom_qc_required` items in `before_submit`.
3. **Purchase Return simple** — all k95 server hooks already early-return for `is_return`; added matching early `if (frm.doc.is_return) return;` in `public/js/purchase_receipt.js` refresh() (skips lot comment, QC button/comment, Read Invoice, debit note, arrival rules).

### Bug found & fixed
- `_gst_state_category` in `inbound/grn.py` read `gst_state` from Supplier without `has_column` guard → OperationalError on GRN save for suppliers without GSTIN. Now guarded (same pattern as Company).

### Tests (6/6 passed)
- Non-QC GRN submits with zero Quality Inspections.
- Item with native `inspection_required_before_purchase=1` not blocked.
- Return PR submits with no photos/QI/invoice fields and posts correct negative stock.
- Class override verified live (`K95PurchaseReceipt`); JS/Python syntax clean; cache cleared.
- Test records fully cleaned up (leaked submitted PR cancelled/deleted, SLE/bin rows removed).

---

## 2026-12-12 (contd) — FIX: invoice fields were still in Store tab + full test suite

### Root cause
User still saw Invoice No/Date (mandatory) in the Store tab. Investigation showed:
- `_place_grn_invoice_fields()` anchored to `supplier_address`, which lives in the **Address & Contact** tab (idx 155) — wrong target — and had never actually run on this DB, so the custom fields kept their original `insert_after` chain inside the Store tab Receipt section (idx 97/98).
- Red asterisks in the user's screenshot were stale browser cache — `reqd=0` in DB since the previous session (only Property Setter is supplier reqd=0; JS also toggles reqd off).

### Fix (`schema.py`)
- `custom_invoice_number.insert_after` → `supplier_delivery_note` (Details tab, left column, where native bill fields sit).
- `custom_arrival_type.insert_after` re-anchored to `custom_gate_entry` (was chained to `custom_invoice_date`, would have been dragged into Details).
- `_place_grn_invoice_fields()` anchor: `supplier_address` → `supplier_delivery_note`; docstring/comment corrected.
- Ran `schema.ensure_custom_fields()` live; verified meta: Supplier Delivery Note(8) → Invoice No(9) → Invoice Date(10), Store tab now starts at Gate Entry → Arrival. Cache cleared.

### Full test suite — 29/29 passed
- **Layout (A1-A6):** invoice fields render on Details tab right after Supplier Delivery Note, before Store tab; Store tab clean; nothing mandatory (incl. PO Number).
- **Invoice optional (B1-B4):** GRN saves + submits with no invoice no/date; with values it persists and Invoice No auto-syncs to Supplier Delivery Note.
- **Gate flow (C1-C3):** Gate Entry (Invoice arrival) → Create GRN carries invoice no/date + arrival type.
- **QC matrix (D1-D7):** non-QC item submits with zero QI; native-flag item not blocked; QC-required item blocked without QI (stays draft); Rejected QI blocks; Accepted QI submits and stamps `quality_inspection` on the row.
- **GST (E1-E3):** same-state GSTIN (06…) → Intra-state CGST+SGST; other-state (29…) → Inter-state IGST; no GSTIN saves without crash (regression for the `gst_state` fix).
- **Purchase Return (F1-F4):** submits with no photos/QI/invoice/PO; posts -2 stock; QC-required item returns without QI; return against a submitted GRN works.
- **Source gate (G1-G2):** PO arrival without PO/bypass blocked; No-PO bypass + reason submits.
- Test data fully cleaned (3 cancelled PR leftovers force-deleted with their SLE rows).

---

## 2026-12-12 (contd) — Pushed to GitHub + merged with remote Dec 9 work

### Push
- Committed all session work as `e1a3267 "Store - GE-GRN"` and pushed to https://github.com/toyogt/k95-store-erpnext (main).
- Remote had `4833b3d "Store Gate-GRN-PUT-BATch"` (Dec 9, other machine). Rebased onto it; only `schema.py` conflicted — remote still had the OLD duplicate invoice-field block (Store tab + mandatory_depends_on). Kept ours (Details tab, optional).

### Merged-design notes (from the remote commit, kept)
- `_validate_arrival_papers` at submit: non-LOCAL arrivals need typed PO Number + Invoice No + Invoice Date (LOCAL stays fully optional).
- PO arrival needs linked PO lines (typed PO alone rejected); `custom_po_bypass` deprecated (no longer referenced server-side).
- `_attach_gate_files` in grn_bridge copies gate photos to the GRN — raises FileNotFoundError if a photo file is missing on disk (edge case to harden later).

### Re-tested on merged code — 30/30 passed
Same 29 checks + G2 updated (real linked PO + papers) and G3 added (typed PO alone blocked). All test data cleaned up.

---

## 2026-12-12 (contd) — Q&A: "Title" field on GRN Details tab

User saw an empty editable **Title** field at the top of the GRN Details tab (screenshot of PR-26-00020, since deleted by user at 17:02). Findings:
- `title` is a standard ERPNext DocField: the doctype's `title_field` (display title in header + link cards), default `{supplier_name}`, `no_copy`, `print_hide`, and **`hidden: 1`** — never meant to be seen or edited.
- Desk-served meta confirmed hidden=1; no property setters/client scripts touch it. The visible input was stale browser cache from a long-open tab. Hard refresh removes it.
- Live PRs verified: title auto-fills with supplier name (PR-26-00001..3).

---

## Server details (kept for reference — updated 2026-12-12)

VPS from the 24 Aug 2026 snapshot. Old docs listing `187.127.165.253` refer to the PREVIOUS server.

- SSH: `ssh -i ~/.ssh/id_ed25519_k95_vps root@187.127.166.101` (hostname `srv1746666`, port 22; bench owned by `frappe`, SSH as root)
- Bench: `/home/frappe/frappe-bench`
- Sites on that bench: **dev** `dev.erpnext.k95foods.com` (https://dev.erpnext.k95foods.com), **prod** `erpnext.k95foods.com` (https://erpnext.k95foods.com)
- Deploy rule: always back up the site before migrate; never touch prod unless explicitly asked.

---

## 2026-12-12 (contd) — Deployed to dev site

Deployed `e1a3267 "Store - GE-GRN"` (merged main, incl. Dec 9 Gate-GRN-PUT-BATch) to the VPS dev site:

1. Backup first: `20261212_175055-dev-erpnext_k95foods_com-database.sql.gz` (215.6 MB) in dev site private/backups.
2. Server's apps/k95_store was already at e1a3267 (clean tree) — no pull needed.
3. `bench --site dev-erpnext.k95foods.com migrate` — OK (schema sync incl. invoice-fields placement ran).
4. `bench build --app k95_store` — OK. `supervisorctl restart frappe-bench-web: frappe-bench-workers:` — all RUNNING.
5. Verified live on dev: `K95PurchaseReceipt` override active; Invoice No right after Supplier Delivery Note, before Store tab, reqd=0; https://dev-erpnext.k95foods.com responding.

Prod site (`erpnext.k95foods.com`) NOT migrated/touched except sharing the bench-wide restart.

---

## 12 Dec 2026, evening — Gate form, print, and GRN store

Asked from the live Gate Entry GE-2026-00003 and its print, and from the GRN store tab.

### Gate Entry

- PO Number and Purchase Order were both on the form. PO Number is hidden. Purchase Order stays. Material Requests is the list in its place: submitted Purchase material requests, no duplicates.
- Create QC Inspection was missing because the form asked Quality Inspection permissions before that doctype was loaded, so create always looked false. It now uses the user's create right. The button shows on a submitted, open gate.
- Create GRN is placed in front of Actions (Mark Closed, Cancel).
- The extra Print button is removed. The standard print icon remains and uses the Gate Entry format.
- The print was clipping the photo counts and the company name because the PDF renderer does not honour flex layout. The format is tables now. Supplier is printed once. Material requests are on the arrival block.

### GRN

- Store actions are Read Invoice only. Load Gate Entry Data and Copy Invoice Images are dropped if an old script still adds them.
- Bill is final, Show all items, Quality approval required, and Freight and unloading are hidden. Freight and unloading go on a Landed Cost Voucher.
- Read Invoice sends every invoice page. Pages are shrunk before the Gemini call and read as one bill.
- A GRN still cannot submit without a receiving photo. Material photos from the gate are copied onto the GRN. Add Receiving Proof with no saved photo unfreezes the page after the message.
- A QC item must have an Accepted Quality Inspection linked to the gate entry before the GRN submits. Submitting the GRN writes the GRN reference onto that inspection.
- Get Items From → Purchase Order still adds lines. Create GRN from a gate that has a Purchase Order already brings those lines.
- PO Qty is the quantity on the linked Purchase Order Item. A hand-typed line has no purchase order item, so PO Qty stays 0.

---

## 12 Dec 2026, night — confirmed next work

The live New Gate Entry form showed the Material Requests child table as a large empty grid between the header and the photos. That layout is worse than the previous one. Confirmed, not built yet. This corrects the evening note that put Material Requests on the form as a list.

### Gate Entry

- Restore the previous three-column header. Photos sit directly under it again.
- Purchase Order stays. The typed PO Number stays hidden.
- Material Request is one small link, the same size as Purchase Order, in that header. It is not a child table.
- Create QC Inspection does not ask for an item. It opens a new Quality Inspection with the Gate Entry already filled (example GE-2026-00002). The item is chosen on that page.
- The inspection can be for an item already in stock, not only for a line on this arrival.

### Quality Inspection

It can point at a Gate Entry and at a GRN (example PR-26-00003). Add two fields:

- Lot, for an existing batch.
- Invoice No.

An existing batch can be inspected without a new receipt line.

### GRN

- Invoice No is not required when Arrival is Local.
- Create GRN from the gate copies every invoice image and the material images onto the GRN.
- Receiving photos are a separate set. The store user adds them while unloading and receiving. Gate photos do not stand in for them. Submit still needs at least one receiving photo.

### Purchase Return Request

Store Debit Note, including SDN-2026-00001, is renamed to Purchase Return Request. The store team uses it to ask for a return. It does not reduce stock.

It keeps what a return needs: supplier, date, gate entry, GRN, item lines with quantity, rate, warehouse, and lot, plus the return amount. It must also have photo proof and remarks. Submit needs both.

Workflow is a Workflow document: Draft → Pending Verification → Submitted.

After it is submitted, Accounts uses Create Purchase Return. That opens a Purchase Receipt with Is Return, already filled from the request. That receipt is what reduces stock.

---

## 12 Dec 2026, night — built

The confirmed list above is in the app on thanos.local.

- Gate Entry header is Purchase Order, one Material Request link, then the invoice fields. The Material Requests grid is hidden. Photos sit under the header. Typed PO Number stays hidden.
- Create QC Inspection opens a new Quality Inspection with the gate entry filled. It does not ask for an item first.
- Quality Inspection has Lot (Batch) and Invoice No. Submit is allowed when a gate entry, a GRN, or a lot is set.
- GRN Invoice No is not required when Arrival is Local.
- Create GRN copies every invoice image and the gate material photos into Material photos. Receiving photos stay empty until the store adds the unloading pictures. Submit still needs one receiving photo.
- Store Debit Note is Purchase Return Request. Names such as SDN-2026-00001 stay. It has return quantity, warehouse, lot, remarks, and photo proof. Workflow is Draft, Pending Verification, Submitted. The request does not move stock. After submit, Accounts sees Create Purchase Return. Old Issued rows are not submitted.

---

## 12 Dec 2026, later — gate invoice fields

Invoice Number and Invoice Date are not used on Gate Entry. They stay off the form and off the print. The invoice number and date are entered on the GRN. Gate photos still include the invoice or challan picture.

---

## 12 Dec 2026, later — scenario test on thanos.local

Invoice Number and Invoice Date are hidden on Gate Entry and left off the print.

Create GRN copies the gate invoice photos into Invoice images and the gate material photos into Material photos. Those material photos are not copied into Receiving photos. Receiving photos are added on the GRN. Submit without one is refused.

Tried on the local site:

- GE-2026-00007 → PR-26-00088. Ordered 12, received 8, rejected 2, so short is 2. Invoice photo and material photo came from the gate. The receiving photo was added on the GRN. SDN-2026-00002 amount is 40. Submit from Draft was refused. Submit without remarks was refused. Submit without a photo was refused. Create Purchase Return before submit was refused. A Store User was refused. Accounts drafted PR-26-00089 for the rejected 2 only. The short 2 stayed on the request. Stock did not move until PR-26-00089 was submitted, and then rejected stock dropped by 2.
- GE-2026-00008 → PR-26-00090 → SDN-2026-00003. Short quantity only. Create Purchase Return was refused because that quantity was never received.
- GE-2026-00009 → PR-26-00091. Received quantity matched the order. No Purchase Return Request was created.

---

## 12 Dec 2026, later — what comes across from the gate

Create Purchase Return can be used only after the Purchase Return Request is submitted, and only by Accounts. It drafts a purchase return for rejected quantity, or for a return quantity, that is actually in stock. Short quantity was never received, so that quantity stays on the request and cannot become a purchase return.

Create GRN no longer copies the whole gate. It copies invoice images, material photos, the purchase order when one is filled, the material request when one is filled, the supplier name, the arrival type, and notes. Vehicle, driver, phone, and a typed PO number are not on the GRN.

Gate Entry and Purchase Receipt prints use the bordered invoice layout. A purchase return prints with the title Purchase Return on the same format.

The goods receipt and gate entry prints follow the tax invoice grid: company block, bordered boxes, item lines, amount in words, and the authorised signatory at the end of the page. The logo and photos keep their own shape.

A purchase return of rejected quantity can be made after the GRN is submitted, from the Rejected warehouse. Accepted quantity can be returned after putaway or a stock entry, and the return line has to name the warehouse that still holds that quantity.

---

## 12 Dec 2026, later — doctype flow from gate to bill

The store path is Material Request and Purchase Order, then Gate Entry, Quality Inspection for a QC item, Purchase Receipt, Store Putaway, then Store Issue. The supplier's paper invoice is photos plus Invoice No and Invoice Date on the GRN. The accounts bill is Purchase Invoice, then Payment Entry. Purchase Return Request does not move stock. The return Purchase Receipt does. Short quantity never becomes a return. Landed Cost Voucher, Stock Entry, Asset, and Asset Movement stay the ERPNext documents beside this path. Request for Quotation and Supplier Quotation are ERPNext buying documents and are not part of the gate.

---

## 12 Dec 2026, later — Store Putaway from the GRN

Create → Store Putaway on a submitted Purchase Receipt opens a new Store Putaway for that GRN. The lines carry the lot, the item name, and the full quantity still in Receiving. The store and the bin are still chosen on the putaway. A purchase return does not show the button. If nothing is left in Receiving, the button stops and says so.

---

## 12 Dec 2026, later — Purchase Order on the GRN

PR-26-00002 arrived as PO and submit asked for a Purchase Order, but the receipt had no Purchase Order field on the form. The only Purchase Order link was the read-only one inside each item row, and that row is not a grid column. Purchase Order now sits on the GRN next to Invoice No. When Arrival is PO it is required. Save writes it onto the item lines. A gate that already has a Purchase Order fills this field when the GRN field is empty.

---

## 14 Dec 2026 — dates on the GRN and on putaway

When the item requires manufacture and expiry, the GRN line asks for both dates before submit. Submit still creates the Batch. Store Putaway imports those dates with the lot and the quantity. Warehouse and location are required on each putaway line. The same lot can be split across lines. The Lot field on putaway can also open a new Batch after the warehouse and location are filled.

Locked. Manufacture Date and Expiry Date were already mandatory on GRN submit when the item needs them. The form now shows those columns as required. The GRN creates the lot. Store Putaway places that lot and imports the dates.

---

## 14 Dec 2026 — Store Transfer fills from the lot

Choosing a lot on Store Transfer fills the item, the item name, the on-hand quantity, the warehouse, and the bin. From Warehouse only lists warehouses that hold that lot. The user chooses To Warehouse and To Location. To Location is limited to bins in that warehouse. The lot id stays the same. A different warehouse moves the stock. The same warehouse is allowed when the bin changes.

---

## 14 Dec 2026 — Quantity to Transfer sits in Move to

On Hand stays with the source warehouse. Quantity to Transfer is in the Move to section. It starts as the full on-hand quantity and can be lowered. It still cannot exceed what is on hand at the source.

---

## 15 Dec 2026 — Store Opening Stock, as designed

One Store Opening Stock document is one item, one quantity, one warehouse, and one unit cost. Submit creates an opening lot (`LOT-OPEN-…`) with status putaway and posts the stock ledger with voucher type Store Opening Stock. It does not create a Stock Entry, a GRN, or a bin. Opening lots stay off the putaway queue. Cycle count cannot create this stock from zero.

---

## 15 Dec 2026 — Store Opening Stock fields, path, and stock effect

Fields the user fills: Item, Quantity, Location (a Warehouse), Unit Cost, and optionally Supplier Batch, Manufacture Date, and Expiry Date. Lot is left blank and submit names it `LOT-OPEN-{date}-{sequence}`. Status moves pending to posted on submit. Cancel reverses the stock ledger and sets status back to pending. The lot stays. Warehouse quantity and stock value rise by quantity times unit cost. The lot is available for transfer and issue and is excluded from the putaway queue. No bin is stored.

---

## 15 Dec 2026 — Opening stock warehouse, bin, lot name, and import

Store Opening Stock now has Warehouse, then Location, then Location Code, matching Store Putaway. The location code comes from the bin, for example WH1-F1-S1-R1. Auto Create Lot names a blank lot from the item name or the item code. A typed lot is kept. Allow Import is on for System Manager, Store Manager, and Store User.

---

## 15 Dec 2026 — Opening stock workflow, lot preview, and supplier

Status on Store Opening Stock is the Workflow state Draft, Posted, or Cancelled. The System section is read only and each field shows only after it has a value. Lot to create shows the id submit will build and does not create the Batch until submit. Supplier can be chosen and is stored on the new lot.

---

## 16 Dec 2026 — Batch lot form layout

The Store Lot section on Batch is two columns: status and opening lot on the left, supplier batch and use-until on the right. Receipt and Quality start collapsed when they are empty. QR code and QR image sit side by side. Lot status is read only.

---

## 16 Dec 2026 — Store Stock Balance columns

Store Stock Balance now shows supplier, unit cost, inwarded qty, on hand, value, issued qty, warehouse, bin, manufacture date, expiry, days remaining, stock age, GRN, and opening stock. GRN lots and opening lots for the same item are rows in this one report. Inwarded is the quantity that entered that warehouse, including a transfer in. Issued is quantity consumed by a Store Issue.

Locked. One row is one lot in one warehouse. On Hand is the quantity there now. Inwarded is what entered that warehouse. Issued is what a Store Issue consumed. Value is On Hand times Unit Cost. GRN lots show the Purchase Receipt. Opening lots show the Store Opening Stock. The bin shows when a putaway, a transfer, or an opening stock recorded one.

---

## 16 Dec 2026 — Dev site

k95_store `9907e27` is on https://dev-erpnext.k95foods.com. The dev database was backed up first as `20261216_132142-dev-erpnext_k95foods_com-database.sql.gz`. The production site was left as it was.

Migrate dropped the Purchase Return Request form record because a leftover Store Debit Note folder was loaded in place of its Python file. Draft SDN-2026-00001 stayed in the database. That folder was removed, the form was loaded again, and the Purchase Return Request workflow is active. The draft is in Draft.

---

## 16 Dec 2026 — Production Issue Request workflow

Production Issue Request status is the Workflow. The serial is assigned as PS-YYYYMMDD-####. The requester chooses the finished item and one active recipe version. Recipe lines are Ingredient or Packaging. After the store starts picking, each line shows the cost of the lots that were chosen. The picker confirms the location code, the item, and the lot. Quality attaches a photo and approves. Issue then posts the Store Issue and reduces those lots. The old Store buttons are the workflow actions Ask Store, Accept, Start Picking, Confirm Pick, Send to Quality, Approve, and Issue.

---

## 17 Dec 2026 — Packing, partial lines, and Store Settings

Start Packing suggests lots and does not reserve them. Mark Packed reserves from live stock. A short lot takes the remainder from the next eligible lot. Issued lines are skipped on the next round. A partial line is Partially Issue until the quantity is complete, and it needs a remark on that line before issue. Fill rate is issued lines against requested lines. Ingredients and packaging are two tables. Quality sees the recipe. After approval the lots stay as they are. Cancel releases an unissued reservation. Return puts issued quantity back on those lots. Close needs a Store Manager remark.

Store Settings holds lot priority, store priority, the WIP warehouses, the serial and lot patterns, the label size, and the location-code pattern. Its workflow is Draft and Active. The floor keeps the last activated copy while a revision is in Draft. Store WIP Entry adds usable leftover quantity onto the same lot in Production WIP or Labelling WIP.

---

## 17 Dec 2026, night — what was built, and the GitHub push

The production-issue design above is built on the local site and pushed to GitHub. Commit `4727190`, message "Production Issue Request", on https://github.com/toyogt/k95-store-erpnext (`023097c..4727190`, branch main). Dev and production were not updated.

The request moves like this:

1. Draft. The requester chooses the finished item and one active recipe. The recipe is copied into two tables, Ingredients and Packaging, and that copy stays frozen.
2. Ask Store, then Accept.
3. Start Packing suggests lots and does not reserve them. An ingredient line looks in Production WIP first. A packaging line looks in Labelling WIP first. Then the warehouses in Store Priority.
4. The picker confirms the location code, the item, and the lot. Mark Packed reads live stock and reserves it. A short lot keeps what it has, and the rest is taken from the next eligible lot.
5. Quality sees the finished item, the recipe version, both tables, and the lots. Approval needs a photo. After approval the lots stay as they are.
6. Issue posts one Store Issue for the reserved quantity. A short line needs a remark on that line and becomes Partially Issue. Fill rate is issued lines divided by requested lines. The next packing round skips lines that are already Issued and only suggests the quantity still open.
7. Return, Store Manager only, cancels the latest Store Issue and puts that quantity back on those same lots. Cancel only releases quantity that was never issued. Close needs a Store Manager remark and releases anything still reserved. The production serial stays used.

Expired, rejected, and damaged lots are never suggested. A lot inside the near-expiry days, default 3, can still be picked, and the pick shows a warning.

Store Settings is Active. A Draft revision does not change packing, serials, lot names, or labels until Activate. Store WIP Entry adds usable leftover quantity onto the same lot in Production WIP or Labelling WIP, and the next issue finds that warehouse first. Each post is its own Store Issue. That document is the history. Telegram, the Google Sheet, and physical bay controls were left out.

---

## 17 Dec 2026, night — keep this file current

After each discussion, append the decisions and what was built to this file. Leave older entries in place. The night summary above is the memory for the production-issue build and the GitHub push `4727190`. That append is local only and has not been committed.

---

## 19 Dec 2026 — local test of Production Issue Request

The site date on thanos.local is 19 Dec 2026. The only recipe is BOM-SAMPLE-GULAABO-200ML-12-001. Of its four lines, only SAMPLE-CAP-SILVER had stock: 4 Nos of LOT-20261216-SAMP-01 in Stores - KFPL, bin 2-2. That lot was already reserved by PIR-20261216-0001. The test released that hold, ran the new request, and put the hold back.

PIR-20261219-0001, serial PS-20261219-0001, asked for 0.001 batch, so the cap line was 4. The bottle line was marked Packaging for the test and landed on the packaging table. The other lines stayed ingredients. Start Packing suggested the cap lot and did not reserve it. Mark Packed reserved 4 and left the stock on hand. Quality approved with a photo. Changing the lot after approval was refused. Issue posted ISS-20261219-0001, cap stock went to 0, the cap line became Issued, and the request became Partially Issue. Fill rate was 25 percent, 1 issued line out of 4. The next Start Packing did not pick the issued cap again, and it stopped because the other lines had no free stock. Return cancelled the Store Issue and put the 4 back on the same lot. Cancel then closed the test request. Cap stock ended at 4, and RSV-00001 is ACTIVE again for PIR-20261216-0001.

Two things on the site blocked the post and the return. Fiscal Year 2026-2027 listed only the test companies, so K95 Foods Private Limited was added to that year. Return failed because Store Issue Item had no serial and batch bundle column, and cancel was blocked by the stock ledger link. The item line now has that hidden column, and Store Issue cancel ignores the ledger and bundle links. Those fixes are on the local site only. They are not committed.

Checked again on 19 Dec 2026, evening. PIR-20261219-0001 is Cancelled. ISS-20261219-0001 is cancelled. Cap lot LOT-20261216-SAMP-01 is back to 4 in Stores - KFPL. RSV-00001 is ACTIVE again for PIR-20261216-0001. The cancel fixes are still uncommitted on main.

---

## 19 Dec 2026, night — items, recipes, and opening lots on the local site

Loaded item-departments.xlsx, mrp-recipes-all.xlsx, and lots_2026-12-19.xls onto thanos.local only.

Stationery, maintenance, accessories, electrical, mechanical, utilities, assets, medical, and pantry rows were skipped, and so were names that are not required for production. 291 purchase items and 50 finished items are in Item Group Purchase Group. Names are in title case, spelling is corrected, and each name ends with the source code. Labels end with Label. Low Sugar, Zero Sugar, size, and Brix are kept when the source name has them. The files had no pH values, so pH was not added.

This site names items by series, so the ERPNext code is ITEM-xxxxx. The source code stays in the item name. Purchase items have UOM, HSN, and a quality inspection template: Purchase Ingredient or Purchase Packaging.

50 recipes were submitted as BOMs, with litres per batch, bottles per batch, and each line marked Ingredient or Packaging.

281 opening-stock lots were posted into Stores - KFPL, using the bin from the lot file. 199 of those lots have a supplier whose name matches ERPNext. A supplier that does not match was left blank. Lots with no remaining quantity, no unit cost, or an item that was not imported were skipped. One lot of 0.004 was skipped because the quantity rounds to zero.

---

## 19 Dec 2026, night — item codes, batch, tax, and groups on the local site

The imported Purchase Group items on thanos.local were corrected. This is local data only. Nothing was committed.

Item codes that were ITEM- series are now taken from the item name, for example Acetic Acid is ACETIC-ACID and Pop Edition Orange Ginger Zero Sugar Label is POP-EDITION-ORANGE-GINGER-ZERO-SUGAR-LABEL. Source codes such as ING, ART, GB, and GEN are no longer in the item name. Where an older unused item already held that code, the older item was renamed LEGACY-… so the purchase item could take the name code. LEGACY-INVERT-SUGAR still holds the earlier 12 kg.

Purchase Group is now a parent. Items sit in Ingredient, Flavour, Concentrate, Acid, Label, Cap, Container, Box, Other Packaging, Finished Goods, or Purchase Other. Store category is set to match: ingredient, flavour, label artwork, cap, container, packaging, or other.

Items that can take batch tracking now have Has Batch and Require Lot on GRN. The store still creates the lot on GRN submit, so Create New Batch stays off. Labels and raw materials stay QC Required, with inspection before purchase. Packaging is QC Required on GRN as well. Finished goods require inspection before delivery. Quality templates are Raw Material, Label, Packaging, and Finished Goods.

Purchase tax follows the item: 5% for juices, concentrates, sugar, salt, tea, spices, water, and cartons; 18% for acids, flavours, colours, bottles, caps, and labels; 40% for the finished bottled drinks.

24 older finished items already hold stock with no batch, including GS-PLMN-GLS-200 which was left untouched. Batch was not turned on for those 24, because that would convert unbatched stock. Some of those older SKU codes also have a second item whose code now comes from the name.

---

## 19 Dec 2026, night — older items, Product BOM, and the request workflow

Older items on thanos.local now have the same purchase details as the items loaded this week: item tax template, quality inspection template, QC on GRN for labels, raw materials, and packaging, and inspection before delivery for finished drinks. Require Lot on GRN is on where the item has no submitted stock transaction without a batch. Items that already have unbatched stock, or a submitted delivery or receipt without a batch, keep batch off. GS-PLMN-GLS-200 is one of those. Good Trip iced tea with HSN 22029920 is on GST 5%. Other finished bottled drinks are on 40%.

The Production Issue Request form is in sections. The recipe field is Product BOM. The BOM form shows litres, bottles, and the Ingredient or Packaging column.

The workflow uses standard actions: Submit, Accept, Start Picking, Confirm Packing, Send for Quality Check, Approve, Issue, Send Back, Return, Close, and Cancel. The states are Draft, Submitted, Accepted, Picking, Packed, Quality Review, Approved, Partially Issued, Issued, Closed, and Cancelled. Start Picking still only suggests lots. Confirm Packing reserves them.

This is on the local site and in the app. It has not been committed.

---

## 19 Dec 2026, night — lot, tax, and QC stay on production items

The earlier pass had put Has Batch, Require Lot on GRN, QC, and a tax template on items that are not production materials. Those flags are now only on the production items that are in the lots and the recipes: ingredients, flavours, concentrates, acids, labels, caps, containers, boxes, and other packaging. Labels stay on GST 18%.

ITEM-00036 Flavour is a variant template. Has Batch, Require Lot on GRN, QC Required, the Packaging inspection template, and the GST 18% tax row were taken off it. ITEM-00034 Bottle and ITEM-00035 Label were put back the same way.

Maintenance spares, including crowner parts, toilet cleaner, and welding items, no longer have Require Lot, QC Required, or the tax row added tonight. Stationery, electrical, heaters, pumps, pipes, and older purchase items that are not in the lots were left without the new flags. Where an item already had a tax template before tonight, that template was put back. GS-PLMN-GLS-200 keeps batch off and its earlier GST 18% template.

Maintenance items that already have opening-stock batches keep Has Batch on, because ERPNext will not turn batch off after a submitted stock transaction. Require Lot and QC stay off on those items.

This is local data on thanos.local. It has not been committed.

---

## 19 Dec 2026, night — notes, store prints, and the issue test

Notes, Remarks, and Close Remarks stay off the form until they are needed. Remarks shows when a remark is written or a line is short. Close Remarks shows when the request is Issued, Partially Issued, or Closed, and stays visible if a close remark is already written.

The picklist print is the store picklist: request, serial, product, operator, batch size, status, and the lot table with supplier, expiry, location, available, and pick quantity. The request print is the store copy: requested quantity, issued quantity, unit, and a picked mark. Both prints have a QR labelled Scan to open. The QR opens the request. On Picking, Scan QR reads the location, the item, and the lot. A test can skip that check. The floor still requires the three scans.

The flow was run on thanos.local. PIR-20261219-0004, serial PS-20261219-0004, went Draft, Submitted, Accepted, Picking, Packed, Quality Review, Approved, and Issued. All 21 lines issued. Store Issue is ISS-20261219-0003. The scans were filled from the chosen lots for the test. Water and the raspberry lime label, plus a few short ingredients, were given opening lots so the recipe could be issued. Hard-refresh the desk so the form and the print buttons load.

This is local. It has not been committed.

---

## 21 Dec 2026 — portrait prints and the request as the default sheet

The Production Material Picklist no longer has an Available column. Both the picklist and the Production Material Issue Request sheet print on one A4 portrait page. The company name, K95 Foods Private Limited, is centred and bold above the title. The titles are bold.

Production Issue Request uses the request sheet as its default print. The printer icon opens that sheet. The Print menu keeps Picklist and Download Picklist PDF. Request and Issue Receipt are no longer on that menu.

Checked on thanos.local with PIR-20261219-0004. The picklist shows 23 lot lines and the request sheet shows 21 recipe lines. Both fit one portrait page. Hard-refresh the desk so the Print menu updates.

This is local. It has not been committed.

---

## 21 Dec 2026 — landscape picklist, approved return, and lot history

The Production Material Picklist prints on one A4 landscape page. Material, supplier, lot, expiry, location, and pick quantity stay fully visible, and the bottom of the sheet has a signature line. Print has one Picklist button. The print page has Get PDF. The Store Issue receipt uses the same readable Verdana sheet.

The Quantity field on Production Issue Request is labelled Batch Size.

Return opens a Production Issue Return filled from the Store Issues of that request. The store can add or remove a line and change the return quantity. Submit Return waits for the Store Manager. Approve Return puts the quantity back on the same lot and reduces the issued quantity. Connections on the request and the return show the Store Issue history. Issue Again appears only when the request is Partially Issued.

Store Issue is the list of issues the store has posted. Store Lot History shows a lot's opening, issue, return, and reservation rows, with the warehouse and the bin. In is green, Out is red, and Reserve is yellow. The report can be filtered by lot, item, warehouse, From Date, and To Date.

Checked on thanos.local. PIR-20261219-0004 picklist fits one landscape page with 23 lines. PIR-20261219-0003 shows Batch Size and Connections for Store Issue and Production Issue Return. PRET-20261221-0001 is still Draft on that request, and its lines now show the bin. Store Lot History for ERYTHRITOL shows the opening rows, the issue of 0.04, the reservation of 5.85, and the bin. Hard-refresh the desk so the form, the print, and the report load.

This is local. It has not been committed.

---

## 21 Dec 2026 — short serial, scan before quality, and QR scan bypass

The production serial is now K95-PIR-0001. The date is no longer part of the number. Older serials such as PS-20261219-0004 stay as they were given.

Before Send for Quality Check, the item and the lot on each pick line must be scanned. Confirm Packing uses the same check, and the location scan stays part of that check.

Store Settings has Store QR Scan Bypass. It is off by default. When it is on, Bypass Location Scan, Bypass Item Scan, and Bypass Lot Scan choose which scans can be skipped. If bypass is on and none of those are ticked, all three can be skipped. A Draft change stays off the floor until Activate.

Checked on thanos.local. Store Settings is Active, the serial prefix is K95-PIR, and Store QR Scan Bypass is off. A new request shows K95-PIR-0002. PIR-20261221-0001 already holds K95-PIR-0001. Older serials such as PS-20261219-0002 stay as they were. With the scans empty, Confirm Packing stops. Turning the bypass on lets that check pass, and turning it off again restores the scan. The bypass ticks appear only when the switch is on. Hard-refresh the desk so Store Settings and the new request serial load.

This is local. It has not been committed.

---

## 21 Dec 2026 — pick scans and a smaller quality photo

On Picking, Scan QR fills one unfinished line in this order: location, item, then lot. The location scan is the bin sticker printed from Store Location. The lot scan is the lot sticker printed from the Batch. The item scan is the item code. The lot sticker prints that code as text. The store does not print a separate item sticker. The QR on the picklist, the request sheet, and the Store Issue receipt opens the document. It is not one of the three pick scans.

Quality can use Upload Photo. The picture is shrunk to 1600 pixels on the long side before it is sent. Save also compresses a photo that was attached another way.

Hard-refresh the desk so Upload Photo appears on Quality Review.

This is local. It has not been committed.

---

## 21 Dec 2026 — bulk QR stickers and putaway lot buttons

The Batch list and the Store Location list can download QR stickers for the selected rows. The file is one PDF, with one 4×6 sticker on each page.

Store Putaway uses the same lot as the Batch. Lot History, View Ledger, QR Label, and Store are on the putaway. Lot History and View Ledger open that lot. QR Label downloads the lot stickers and the location stickers on the putaway. Store opens the lot or the location. These buttons do not change the putaway or the stock.

Hard-refresh the desk so the list Actions and the putaway buttons load.

Checked on thanos.local. Store Location list downloaded two selected bins as one PDF. Batch list downloaded two selected lots as one PDF, and the Active / Empty / Expired indicators stayed. On submitted PUT-20261216-0001, Lot History opened Store Lot History for LOT-20261216-SAMP-01, View Ledger opened Stock Ledger for that lot, Store opened the lot and location 2-2, and QR Label downloaded the lot sticker and the location sticker. The putaway stayed submitted and its modified time did not change. A new unsaved putaway still shows New Store Location and does not show the lot buttons.

This is local. It has not been committed.

---

## 21 Dec 2026 — putaway lot QR and the scan prompt

The GRN still creates the lot. Store Putaway does not create a second lot. On a saved putaway, QR Label, Create Lot QR writes the QR on the lots already on the lines. Print Lot Stickers and Download Lot Stickers print those lot stickers. The same print and download are there for the locations. These actions do not change the putaway quantity or the stock.

On Picking, the form names the location to scan, then the item, then the lot. Scan QR asks for that same code. A matching scan says the location matched and names the next code. A wrong scan says it was not accepted and does not fill the line. After the lot matches, the line is saved and Verified is set.

Checked on thanos.local. PUT-20261216-0001 created the QR for LOT-20261216-SAMP-01 and opened that lot sticker. The putaway stayed submitted. PIR-20261221-0001 showed Scan location WH1-F1-S2-R4 for Invert Sugar. A wrong bin was rejected. The matching location changed the prompt to Scan item INVERT-SUGAR. That test scan was not saved. The request stayed in Picking with the scan boxes empty.

Hard-refresh the desk so the putaway QR actions and the picking prompt load.

This is local. It has not been committed.

---

## 21 Dec 2026 — GitHub push and dev deploy

Pushed to https://github.com/toyogt/k95-store-erpnext on main. Commit `e20c84e`, message "Add production return, lot QR stickers, and pick scan guidance."

Deployed that commit to https://dev-erpnext.k95foods.com. The dev database was backed up first as `20261221_173735-dev-erpnext_k95foods_com-database.sql.gz`. The server moved from `9907e27` to `e20c84e`, which also brought in `023097c` and `4727190`. Dev migrate, build, cache clear, and the bench restart finished. Production Issue Request, Production Issue Return, and Store Lot History are on the dev site. The login page responds. Production was not migrated. The bench restart is shared, so production web processes restarted with it.

Hard-refresh the desk on the dev site so the new forms load.

---

## 22 Dec 2026 — end-to-end store process on the dev site

The store process was run on https://dev-erpnext.k95foods.com. Production was not touched. The earlier receipts PR-26-00001, PR-26-00002, and PR-26-00003 were left as they were. GS-PLMN-GLS-200 still has batch off.

The dev site had no store bins, no recipes, and no lot-required items, so the test used its own records: supplier K95 E2E TEST SUPPLIER, items ITEM-00382, ITEM-00383, and ITEM-00384, recipe BOM-ITEM-00384-001, and bin E2E-F1-S1-R1 in Stores - KFPL. An earlier setup pass also left unused items ITEM-00379, ITEM-00380, and ITEM-00381, and recipe BOM-ITEM-00381-001.

Gate Entry GE-2026-00004 was submitted and stayed OPEN. Quality Inspection MAT-QA-2026-00001 was accepted on that gate. Saving GRN PR-26-00004 then stopped, because the gate inspection was linked on the line while that inspection was not yet pointed at the GRN. After the inspection was pointed at PR-26-00004, the GRN submitted. It created LOT-20261222-K95E-01 and LOT-20261222-K95E-02, received 2 Kg and 20 Nos into Receiving - KFPL, and closed the gate.

Store Putaway PUT-20261222-0001 moved those same lots into Stores - KFPL, bin E2E-F1-S1-R1. It did not create a second lot. Receiving was left at zero. Lot QR stickers were written on the existing lots.

Production Issue Request PIR-20261222-0001 took serial K95-PIR-0001. Start Picking suggested the lots and reserved nothing. A wrong scan left the line unverified, and Confirm Packing stopped. Matching location, item, and lot scans let Confirm Packing reserve both lines. Quality approved with a photo, and Issue posted Store Issue ISS-20261222-0001. Stores then held 1 Kg and 10 Nos.

Production Issue Return PRET-20261222-0001 returned 0.25 Kg of LOT-20261222-K95E-01 after manager approval. That lot went from 1 Kg to 1.25 Kg. The request is Partially Issued, fill rate 50. The ingredient line is Partially Issued and the pack line is Issued.

A valid quality photo was compressed to a private JPEG named with -qc.jpg. The photo left on the request is the small test picture, which the compressor could not read.

The desk at https://dev-erpnext.k95foods.com/login answered from the server. It did not open from this machine, so the forms were checked from the documents rather than by clicking through the desk.

---

## 22 Dec 2026 — why the dev process test stopped

The GRN save failed because two checks disagree. A gate inspection is created with the gate entry and with no GRN yet. On the first GRN save, ERPNext checks the line before the store hook runs, so an empty Quality Inspection passes. The store hook then writes the gate inspection onto the line. The next save runs the ERPNext check first. That check requires the inspection to already name this Purchase Receipt. The store writes that GRN onto the inspection only when the GRN is submitted, so the save stops before submit can do it.

The photo left on PIR-20261222-0001 stayed a PNG because the test picture was a broken 1×1 PNG. The compressor could not read it and kept the original file. A valid photo was compressed to a private JPEG named with -qc.jpg.

The desk did not open from this machine because the browser and the local request to https://dev-erpnext.k95foods.com timed out. The same login page answered from the server.

---

## 22 Dec 2026 — how to fix the gate inspection save

The GRN already has its name before the first save. When the store links a gate inspection onto a GRN line, that same save can write the GRN onto the inspection: Reference Type Purchase Receipt, and Reference Name set to this GRN. The next save then passes the ERPNext check, because the inspection already names this receipt. Submit can keep the same write for an inspection that was linked another way.

If that draft GRN is deleted, or a submitted GRN is cancelled, the inspection should keep the gate entry and lose the GRN reference, so a later GRN from the same gate can pick it up again. The Accepted check on submit stays as it is.

---

## 23 Dec 2026 — lemongrass zero sugar recipe on the dev site

Created the recipe on https://dev-erpnext.k95foods.com from the local recipe. The finished item TK-LGRS-ZS-GLS-330 was already on the dev site. BOM-TK-LGRS-ZS-GLS-330-001 is submitted, active, and default. One batch is 1000 litres and 2800 bottles.

The recipe lines are 330-ML-AMBER-GLASS-BOTTLE-AIBA 3100, WHATSAPP-CAPS-TOYO-RED-AND-WHITE 3100, HOT-WATER-FOR-TEA 200, BLACK-TEA-CTC 2.2, GREEN-TEA 0.625, ERYTHRITOL 45, VITAMIN-E 0.006, PSB-1250 0.085, NSF-12 0.017, ACETIC-ACID 0.5, LACTIC-ACID 0.5, WATER 800, LEMON-GREEN-IFF 0.922, KOMBUCHA-DELHI-BOX 260, KOMBUCHA-DELHI-PARTITION 260, and TOYO-KOMBUCHA-LEMONGRASS-ZERO-SUGAR-LABEL 3600.

ACETIC-ACID was already on the dev site and was left as it was. The other 15 recipe items were created with lot and QC required. Older dev items such as BLACK TEA CTC BOP and Labels Lemon Grass Zero were left as they were. No stock was received. Production was not touched.

---

## 23 Dec 2026 — lot details on the issue request, and partial issue

On Production Issue Request, each Ingredients and Packaging line now shows the lot, the location, the supplier, the manufacture date, the expiry date, the scan status, and the method, FEFO or FIFO. The old Lot Allocations column was the stored lot list and is hidden. Opening PIR-20261219-0003 fills those columns without saving the request. DATE-SYRUP shows LOT-20261004-42ON, WH1-F1-S2-R1, SARIKA VENTURE PVT LTD, 01-06-2026, 06-11-2028, Scanned, FEFO. WATER has no supplier or expiry on the lot, so those two stay blank and the method is FIFO.

Store Settings has Allow Partial Issue. It is off. While it is off, Start Picking stops if any open line cannot get its full quantity, and Confirm Packing stops if any open line is still short. A short line cannot be issued. While it is on, the earlier short-line remark still applies. Local Store Settings is Active, so the floor already follows the off setting. The three local requests still in Picking are short, and Confirm Packing on them now stops. Those requests were not saved. Production was not touched.

---

## 23 Dec 2026 — materials table formatting

The Ingredients and Packaging grids wrapped the lot columns onto a second line, repeated the Lot headers, and cut the lot, location, supplier, and dates. Those two tables now use one row per item. The columns are No., Item, Requested, UOM, Lot, Location, Supplier, MFG, Expiry, Scan, and Method. A narrow window scrolls sideways. PIR-20261219-0003 was not saved. Production was not touched.

---

## 23 Dec 2026 — materials lines use the Picking grid

The separate materials table is gone. Ingredients and Packaging are line grids like Picking. The default columns are Item, Requested Qty, Lot, and Location. The gear on the grid chooses the other columns, including Supplier, MFG, Expiry, Scan, and Method. PIR-20261219-0003 was not saved. Production was not touched.

---

## 23 Dec 2026 — dev deploy of the issue line columns

Pushed to https://github.com/toyogt/k95-store-erpnext on main. Commit `7b25437`, message "Show lot details on issue lines and block partial issue by default."

Deployed that commit to https://dev-erpnext.k95foods.com. The dev database was backed up first as `20261223_160433-dev-erpnext_k95foods_com-database.sql.gz`. The server moved from `e20c84e` to `7b25437`. Dev migrate, build, cache clear, and the bench restart finished. The login page responds. Production Issue Request Item on dev has Lot and Location on the line, and Supplier, MFG, Expiry, Scan, and Method are available from the grid gear. Allow Partial Issue is on Store Settings. Production was not migrated. The bench restart is shared, so production web processes restarted with it.

---

## 23 Dec 2026 — Production Issue Request form, scan, and approval

A new Production Issue Request shows the finished item, the product BOM, and the batch size. Status, materials, and blank fields appear after save, and only when they have a value. Batch size can be edited only in Draft.

Allow Partial Issue stays off unless Store Settings turns it on. While it is off, a short line cannot move the request forward. While it is on, one remark covers the short lines, and only the Store Manager can issue that request.

Picking scans the lot first, then the location shown for that lot. Any line can be scanned. The item scan is no longer required. After every line is confirmed, the recipe is verified. Store Settings has a master QR that confirms one line's lot and location. The code changes every day. Today's local code date is 2026-12-23.

Recipe Quality Approver can approve a Production Issue Request. Upload Photos takes several quality pictures at once. A renamed workflow action, such as Accept to Accept Request, is kept and the flow still follows the next status. On a local picking request, a matching lot and location verified the line, and today's master QR verified it as well. The request was not saved. Production was not touched.

Saving that rename first failed with Could not find Action: Accept Request, because the new action name was not in Workflow Action Master. This Frappe checks those links before the workflow validate step, so the save now creates a missing action name and a missing state name before that check. The local Accept action was left as Accept. Production was not touched.

---

## 23 Dec 2026 — dev deploy of the Production Issue Request completion

Pushed to https://github.com/toyogt/k95-store-erpnext on main. Commit `5f03359`, message "Complete Production Issue Request form, scan, and approval."

Deployed that commit to https://dev-erpnext.k95foods.com. The dev database was backed up first as `20261223_181614-dev-erpnext_k95foods_com-database.sql.gz`. The server moved from `1cbddcc` to `5f03359`. Dev migrate, build, cache clear, and the bench restart finished. The login page responds. Dev has Recipe Quality Approver, the hidden new-request sections, Scan on the materials line, and Master QR on Store Settings. Today's dev master QR date is 2026-12-23. Allow Partial Issue on dev is off. Production was not migrated. The bench restart is shared, so production web processes restarted with it.



