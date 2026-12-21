# Store rules

This folder is the record of how the Store app behaves. Code is the source of truth. When a rule, scenario, or fix changes, update the matching file in the same change.

Each document has its own folder:

`docs/doctypes/<doctype_name>/<doctype_name>.md`

Child tables are documented with the parent and also have a short file so the folder list matches the DocTypes.

Last updated: 12 Dec 2026, evening.

The purchase-side buttons and the gate actions are written up in [Purchase, gate, and asset workflows](purchase_gate_workflows.md).

The discussion that produced those notes is kept in [Chat log](chat_log.md), so the decisions survive if the chat is lost.

Read [Do's](dos.md) before changing a posted document or a rule another document already uses.

## How stock moves

1. Gate Entry records the arrival. It does not create stock.
2. Purchase Receipt is the GRN. Submit receives stock into Receiving.
3. Store Putaway moves that stock from Receiving to a store, and records the bin.
4. Store Issue and the other outward documents can use stock only after putaway.

## Documents

| Folder | What it is |
|---|---|
| [gate_entry](doctypes/gate_entry/gate_entry.md) | Arrival at the gate |
| [gate_entry_photo](doctypes/gate_entry_photo/gate_entry_photo.md) | Photos on the gate entry |
| [gate_entry_material_request](doctypes/gate_entry_material_request/gate_entry_material_request.md) | Old list. The gate uses one Material Request link |
| [gate_entry_checklist_run](doctypes/gate_entry_checklist_run/gate_entry_checklist_run.md) | Old checklist. Not used on the form |
| [purchase_receipt](doctypes/purchase_receipt/purchase_receipt.md) | GRN |
| [store_invoice_image](doctypes/store_invoice_image/store_invoice_image.md) | Invoice photos on the GRN |
| [store_receiving_image](doctypes/store_receiving_image/store_receiving_image.md) | Photos of the material check on the GRN |
| [ai_model_key](doctypes/ai_model_key/ai_model_key.md) | Gemini key used to read an invoice |
| [store_putaway](doctypes/store_putaway/store_putaway.md) | Move received stock onto a bin |
| [store_putaway_item](doctypes/store_putaway_item/store_putaway_item.md) | One putaway line |
| [store_debit_note](doctypes/store_debit_note/store_debit_note.md) | Purchase Return Request. Does not move stock |
| [store_debit_note_item](doctypes/store_debit_note_item/store_debit_note_item.md) | One line on that request |
| [store_grn_charge](doctypes/store_grn_charge/store_grn_charge.md) | Freight or unloading on a GRN |
| [store_damage_report](doctypes/store_damage_report/store_damage_report.md) | Damage found at receipt, QC, or issue |
| [batch](doctypes/batch/batch.md) | Lot |
| [warehouse](doctypes/warehouse/warehouse.md) | Store and bin |
| [store_issue](doctypes/store_issue/store_issue.md) | Issue stock out |
| [store_issue_item](doctypes/store_issue_item/store_issue_item.md) | One issue line |
| [store_stock_reservation](doctypes/store_stock_reservation/store_stock_reservation.md) | Hold qty for a request |
| [bom](doctypes/bom/bom.md) | Product BOM, with litres, bottles, and ingredient or packaging lines |
| [production_issue_request](doctypes/production_issue_request/production_issue_request.md) | Request stock for a production serial |
| [production_issue_request_item](doctypes/production_issue_request_item/production_issue_request_item.md) | One production request line |
| [production_issue_pick](doctypes/production_issue_pick/production_issue_pick.md) | One chosen lot the picker confirms |
| [production_issue_proof](doctypes/production_issue_proof/production_issue_proof.md) | Quality photo on a production request |
| [production_issue_return](doctypes/production_issue_return/production_issue_return.md) | Ask to put issued production material back |
| [production_issue_return_item](doctypes/production_issue_return_item/production_issue_return_item.md) | One return line |
| [labelling_material_request](doctypes/labelling_material_request/labelling_material_request.md) | Request labelling material |
| [labelling_material_request_item](doctypes/labelling_material_request_item/labelling_material_request_item.md) | One labelling line |
| [store_stock_return](doctypes/store_stock_return/store_stock_return.md) | Return unused stock to a rack |
| [store_stock_return_item](doctypes/store_stock_return_item/store_stock_return_item.md) | One return line |
| [store_vendor_return](doctypes/store_vendor_return/store_vendor_return.md) | Send stock back to a supplier |
| [store_vendor_return_item](doctypes/store_vendor_return_item/store_vendor_return_item.md) | One vendor-return line |
| [store_transfer](doctypes/store_transfer/store_transfer.md) | Move a lot between locations |
| [store_adjustment](doctypes/store_adjustment/store_adjustment.md) | Correct on-hand qty |
| [store_opening_stock](doctypes/store_opening_stock/store_opening_stock.md) | Opening balance |
| [store_cycle_count](doctypes/store_cycle_count/store_cycle_count.md) | Count a location |
| [store_cycle_count_item](doctypes/store_cycle_count_item/store_cycle_count_item.md) | One count line |
| [store_stock_reconciliation_log](doctypes/store_stock_reconciliation_log/store_stock_reconciliation_log.md) | Log of a posted reconciliation |
| [store_settings](doctypes/store_settings/store_settings.md) | Company, warehouses, priorities, serials, QR scan bypass, and the active copy |
| [store_priority](doctypes/store_priority/store_priority.md) | Warehouse order used when packing a line |
| [store_wip_entry](doctypes/store_wip_entry/store_wip_entry.md) | Usable leftover put back on the same lot in a WIP warehouse |
| [batch_format_rule](doctypes/batch_format_rule/batch_format_rule.md) | How a lot id is shaped |
| [store_lot_history](reports/store_lot_history.md) | Every movement of a lot |
