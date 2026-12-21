import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from k95_store.constants import ITEM_CATEGORIES, LOCATION_TYPES, LOT_STATUSES, MODULE, ROLES


def run():
	ensure_roles()
	ensure_custom_fields()
	ensure_property_setters()
	sync_print_formats()
	hide_item_clutter_fields()
	ensure_warehouse_tree()
	ensure_workspace()
	from k95_store.store.workflow import (
		ensure_gate_entry_workflow,
		ensure_opening_stock_workflow,
		ensure_production_issue_workflow,
		ensure_production_issue_return_workflow,
		ensure_purchase_receipt_workflow,
		ensure_purchase_return_request_workflow,
		ensure_store_settings_workflow,
	)

	ensure_gate_entry_workflow()
	ensure_opening_stock_workflow()
	ensure_production_issue_workflow()
	ensure_production_issue_return_workflow()
	ensure_purchase_receipt_workflow()
	ensure_purchase_return_request_workflow()
	ensure_store_settings_workflow()
	frappe.clear_cache()


def sync_print_formats():
	"""Copy print HTML and CSS into the Print Format rows.

	Module JSON keeps html empty so a migrate does not wipe the layout.
	"""
	_sync_print_format("Gate Entry", "gate_entry", "gate_entry.html")
	_sync_print_format("K95 Purchase Receipt", "purchase_receipt", "purchase_receipt.html")
	if frappe.db.exists("Print Format", "K95 Purchase Receipt"):
		current = frappe.db.get_value("DocType", "Purchase Receipt", "default_print_format")
		if current != "K95 Purchase Receipt":
			frappe.make_property_setter(
				{
					"doctype": "Purchase Receipt",
					"doctype_or_field": "DocType",
					"property": "default_print_format",
					"property_type": "Data",
					"value": "K95 Purchase Receipt",
				}
			)


def _sync_print_format(name, folder, html_name):
	import os

	base = frappe.get_app_path("k95_store", "store", "print_format", folder)
	html_path = os.path.join(base, html_name)
	css_path = frappe.get_app_path("k95_store", "store", "print_format", "k95_print.css")
	if not os.path.exists(html_path) or not frappe.db.exists("Print Format", name):
		return
	with open(html_path, encoding="utf-8") as handle:
		html = handle.read()
	css = ""
	if os.path.exists(css_path):
		with open(css_path, encoding="utf-8") as handle:
			css = handle.read()
	current = frappe.db.get_value("Print Format", name, ["html", "css"], as_dict=True)
	if current and current.html == html and (current.css or "") == css:
		return
	frappe.db.set_value("Print Format", name, {"html": html, "css": css}, update_modified=False)


def ensure_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(ignore_permissions=True)


def _field(fieldname, label, fieldtype, **kwargs):
	value = {"fieldname": fieldname, "label": label, "fieldtype": fieldtype}
	value.update(kwargs)
	return value


def ensure_custom_fields():
	category_options = "\n".join(ITEM_CATEGORIES)
	location_options = "\n".join(LOCATION_TYPES)
	lot_status_options = "\n".join(LOT_STATUSES)

	custom_fields = {
		"Item": [
			# After Quality so Details / Inventory stay native; Store owns lot + QC flags only.
			_field(
				"custom_k95_store_tab",
				"Store",
				"Tab Break",
				insert_after="inspection_required_before_delivery",
			),
			_field(
				"custom_lot_required",
				"Require Lot on GRN",
				"Check",
				default="0",
				description="Every GRN line creates one lot (Batch) in Receiving. Manufacture/expiry are required only when Has Expiry Date is on. Split qty across warehouses on Store Putaway, not by creating extra lots.",
				insert_after="custom_k95_store_tab",
			),
			_field(
				"custom_qc_required",
				"QC Required",
				"Check",
				default="0",
				description="GRN stays draft until an Accepted Quality Inspection linked to the gate entry. Lot stays pending_qc until passed.",
				insert_after="custom_lot_required",
			),
			_field(
				"custom_min_shelf_life_days",
				"Min Shelf Life Days",
				"Int",
				insert_after="custom_qc_required",
			),
			_field(
				"custom_allow_auto_generate",
				"Allow Auto Batch",
				"Check",
				default="0",
				insert_after="custom_min_shelf_life_days",
			),
			_field(
				"custom_batch_format_rule",
				"Batch Format Rule",
				"Link",
				options="Batch Format Rule",
				insert_after="custom_allow_auto_generate",
			),
			# Driven by Require Lot on GRN; kept for existing validation, not shown on the form.
			_field(
				"custom_mfg_date_required",
				"Manufacture Date Required",
				"Check",
				default="0",
				hidden=1,
				insert_after="custom_batch_format_rule",
			),
			_field(
				"custom_expiry_required",
				"Expiry Date Required",
				"Check",
				default="0",
				hidden=1,
				insert_after="custom_mfg_date_required",
			),
			_field(
				"custom_store_item",
				"Store Item",
				"Check",
				default="0",
				hidden=1,
				insert_after="custom_expiry_required",
			),
			_field(
				"custom_item_category",
				"Store Category",
				"Select",
				options=category_options,
				hidden=1,
				insert_after="custom_store_item",
			),
		],
		"Warehouse": [
			# Bin details live on DocType Store Location. Warehouse keeps only type for stock rules.
			_field(
				"custom_k95_store_section",
				"Store",
				"Section Break",
				description="Physical bins (floor/rack/place + QR) are Store Location records linked to this warehouse.",
			),
			_field(
				"custom_location_type",
				"Location Type",
				"Select",
				options=location_options,
				default="storage",
				description="receiving / storage / rejected / quarantine for stock rules.",
			),
			_field("custom_location_code", "Location Code", "Data", unique=1, in_standard_filter=1, hidden=1),
			_field("custom_warehouse_code", "Warehouse Code", "Data", hidden=1),
			_field("custom_section_remarks", "Section Remarks", "Small Text", hidden=1),
			_field("custom_floor", "Floor", "Data", hidden=1),
			_field("custom_section", "Section", "Data", hidden=1),
			_field("custom_place", "Place", "Data", hidden=1),
			_field("custom_slab", "Slab", "Data", hidden=1),
			_field("custom_rack", "Rack", "Data", hidden=1),
			_field("custom_capacity_limit", "Capacity Limit", "Float", hidden=1),
			_field("custom_current_utilization", "Current Utilization", "Float", hidden=1),
			_field("custom_qr_code", "QR Code", "Data", read_only=1, hidden=1),
		],
		"BOM": [
			_field(
				"custom_k95_store_section",
				"Product BOM",
				"Section Break",
				insert_after="quantity",
			),
			_field(
				"custom_litres_per_batch",
				"Litres per Batch",
				"Float",
				description="One batch of this product BOM, for example 1000. Materials on the BOM are for this one batch.",
				insert_after="custom_k95_store_section",
			),
			_field(
				"custom_bom_col",
				"",
				"Column Break",
				insert_after="custom_litres_per_batch",
			),
			_field(
				"custom_bottles_per_batch",
				"Bottles per Batch",
				"Float",
				description="Expected finished bottles from one batch, for example 3700. Bottle and cap lines can be higher for wastage.",
				insert_after="custom_bom_col",
			),
		],
		"BOM Item": [
			_field(
				"custom_material_role",
				"Material",
				"Select",
				options="Ingredient\nPackaging",
				in_list_view=1,
				description="Ingredient or packaging on this recipe line. The production request copies it.",
			),
		],
		"Batch": [
			_field(
				"custom_k95_store_section",
				"Store Lot",
				"Section Break",
				description="Identity of this lot. Quantity stays in the stock levels above.",
			),
			_field("custom_col_lot", "", "Column Break", insert_after="custom_is_opening_lot"),
			_field(
				"custom_source_section",
				"Receipt",
				"Section Break",
				collapsible=1,
				insert_after="custom_use_until_date",
			),
			_field("custom_col_source", "", "Column Break", insert_after="custom_grn"),
			_field(
				"custom_quality_section",
				"Quality",
				"Section Break",
				collapsible=1,
				insert_after="custom_invoice_date",
			),
			_field("custom_col_quality", "", "Column Break", insert_after="custom_quality_score"),
			_field(
				"custom_qr_section",
				"QR",
				"Section Break",
				insert_after="custom_hold_reason",
			),
			_field("custom_col_qr", "", "Column Break", insert_after="custom_qr_code"),
			_field(
				"custom_lot_status",
				"Lot Status",
				"Select",
				options=lot_status_options,
				default="pending_putaway",
				in_standard_filter=1,
				read_only=1,
				insert_after="custom_k95_store_section",
			),
			_field(
				"custom_is_opening_lot",
				"Opening Lot",
				"Check",
				default="0",
				read_only=1,
				insert_after="custom_lot_status",
			),
			_field(
				"custom_supplier_batch",
				"Supplier Batch",
				"Data",
				in_list_view=1,
				in_standard_filter=1,
				insert_after="custom_col_lot",
			),
			_field(
				"custom_use_until_date",
				"Use Until",
				"Date",
				insert_after="custom_supplier_batch",
			),
			_field(
				"custom_gate_entry",
				"Gate Entry",
				"Link",
				options="Gate Entry",
				insert_after="custom_source_section",
			),
			_field(
				"custom_grn",
				"GRN",
				"Link",
				options="Purchase Receipt",
				insert_after="custom_gate_entry",
			),
			_field(
				"custom_invoice_number",
				"Invoice Number",
				"Data",
				insert_after="custom_col_source",
			),
			_field(
				"custom_invoice_date",
				"Invoice Date",
				"Date",
				insert_after="custom_invoice_number",
			),
			_field(
				"custom_quality_score",
				"Quality Score",
				"Float",
				insert_after="custom_quality_section",
			),
			_field(
				"custom_hold_reason",
				"Hold Reason",
				"Small Text",
				insert_after="custom_col_quality",
			),
			_field(
				"custom_qr_code",
				"QR Code",
				"Data",
				read_only=1,
				description="Scan payload is the lot id.",
				insert_after="custom_qr_section",
			),
			_field(
				"custom_qr_image",
				"QR Image",
				"Attach Image",
				read_only=1,
				insert_after="custom_col_qr",
			),
		],
		"Purchase Receipt": [
			# Placed just before Address & Contact so Details keeps supplier + items.
			_field(
				"custom_k95_store_tab",
				"Store",
				"Tab Break",
				insert_after="pricing_rule_details",
			),
			_field("custom_receipt_section", "Receipt", "Section Break", insert_after="custom_k95_store_tab"),
			_field(
				"custom_gate_entry",
				"Gate Entry",
				"Link",
				options="Gate Entry",
				in_standard_filter=1,
				insert_after="custom_receipt_section",
			),
			# Invoice No and Invoice Date live on the Details tab (after Supplier Delivery Note).
			_field(
				"custom_invoice_number",
				"Invoice No",
				"Data",
				in_standard_filter=1,
				allow_on_submit=1,
				mandatory_depends_on="",
				description="Not required when Arrival is Local.",
				insert_after="supplier_delivery_note",
			),
			_field(
				"custom_purchase_order",
				"Purchase Order",
				"Link",
				options="Purchase Order",
				allow_on_submit=1,
				in_standard_filter=1,
				insert_after="custom_invoice_number",
			),
			_field(
				"custom_invoice_date",
				"Invoice Date",
				"Date",
				allow_on_submit=1,
				insert_after="custom_purchase_order",
			),
			_field(
				"custom_arrival_type",
				"Arrival",
				"Select",
				options="PO\nInvoice\nLOCAL\nRETURN\nCOURIER",
				fetch_from="custom_gate_entry.arrival_type",
				in_standard_filter=1,
				insert_after="custom_gate_entry",
			),
			_field(
				"custom_material_request",
				"Material Request",
				"Link",
				options="Material Request",
				read_only=1,
				allow_on_submit=1,
				insert_after="custom_arrival_type",
			),
			_field(
				"custom_grn_note",
				"Notes",
				"Small Text",
				allow_on_submit=1,
				hidden=0,
				insert_after="custom_material_request",
			),
			_field("custom_col_receipt", "", "Column Break", insert_after="custom_grn_note"),
			_field(
				"custom_typed_po_number",
				"PO Number",
				"Data",
				hidden=1,
				mandatory_depends_on="",
				print_hide=1,
				insert_after="custom_col_receipt",
			),
			_field(
				"custom_po_date",
				"PO Date",
				"Date",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				print_hide=1,
				insert_after="custom_typed_po_number",
			),
			_field(
				"custom_supplier_bill_is_final",
				"Bill is final",
				"Check",
				default="1",
				hidden=1,
				insert_after="custom_po_date",
			),
			_field(
				"custom_show_all_items",
				"Show all items",
				"Check",
				default="0",
				hidden=1,
				insert_after="custom_supplier_bill_is_final",
			),
			_field(
				"custom_qc_approval_required",
				"Quality approval required",
				"Check",
				default="0",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				insert_after="custom_show_all_items",
			),
			_field(
				"custom_po_delay_days",
				"PO delay (days)",
				"Int",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				insert_after="custom_qc_approval_required",
			),
			_field(
				"custom_invoice_delay_days",
				"Invoice delay (days)",
				"Int",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				insert_after="custom_po_delay_days",
			),
			_field("custom_col_receipt_2", "", "Column Break", hidden=1, insert_after="custom_invoice_delay_days"),
			_field(
				"custom_gst_type",
				"GST Type",
				"Select",
				options="\nIGST\nCGST/SGST",
				allow_on_submit=1,
				hidden=1,
				insert_after="custom_col_receipt_2",
			),
			_field(
				"custom_fill_rate",
				"Fill Rate %",
				"Percent",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				insert_after="custom_gst_type",
			),
			_field(
				"custom_final_bill_pending",
				"Final bill pending",
				"Check",
				default="0",
				hidden=1,
				insert_after="custom_fill_rate",
			),
			# Kept hidden. Details already shows native tax and grand total.
			_field(
				"custom_amounts_section",
				"Amounts",
				"Section Break",
				hidden=1,
				insert_after="custom_final_bill_pending",
			),
			_field(
				"custom_bill_grand_total",
				"Invoice total",
				"Currency",
				allow_on_submit=1,
				hidden=1,
				insert_after="custom_amounts_section",
			),
			_field(
				"custom_taxable_total",
				"Taxable (Rate × Qty)",
				"Currency",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				insert_after="custom_bill_grand_total",
			),
			_field("custom_col_amounts", "", "Column Break", hidden=1, insert_after="custom_taxable_total"),
			_field(
				"custom_gst_total",
				"Total GST",
				"Currency",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				insert_after="custom_col_amounts",
			),
			_field("custom_col_amounts_2", "", "Column Break", hidden=1, insert_after="custom_gst_total"),
			_field(
				"custom_grn_value",
				"Grand Total",
				"Currency",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				insert_after="custom_col_amounts_2",
			),
			_field(
				"custom_value_difference",
				"Difference",
				"Currency",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				insert_after="custom_grn_value",
			),
			_field(
				"custom_value_flag",
				"Above ₹2",
				"Check",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				insert_after="custom_value_difference",
			),
			_field(
				"custom_gate_section",
				"From the gate",
				"Section Break",
				collapsible=1,
				hidden=1,
				insert_after="custom_value_flag",
			),
			_field(
				"custom_vehicle_number",
				"Vehicle",
				"Data",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				print_hide=1,
				fetch_from="",
				insert_after="custom_gate_section",
			),
			_field(
				"custom_driver_name",
				"Driver",
				"Data",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				print_hide=1,
				fetch_from="",
				insert_after="custom_vehicle_number",
			),
			_field(
				"custom_driver_number",
				"Phone",
				"Data",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				print_hide=1,
				fetch_from="",
				insert_after="custom_driver_name",
			),
			_field("custom_col_gate", "", "Column Break", hidden=1, insert_after="custom_driver_number"),
			_field(
				"custom_transport_type",
				"Transport",
				"Data",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				print_hide=1,
				fetch_from="",
				insert_after="custom_col_gate",
			),
			_field(
				"custom_arrived_at",
				"Arrived",
				"Datetime",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				print_hide=1,
				fetch_from="",
				insert_after="custom_transport_type",
			),
			_field(
				"custom_received_by",
				"Received by",
				"Data",
				read_only=1,
				allow_on_submit=1,
				hidden=1,
				print_hide=1,
				insert_after="custom_arrived_at",
			),
			_field("custom_col_gate_2", "", "Column Break", hidden=1, insert_after="custom_received_by"),
			# Freight and unloading are entered on a Landed Cost Voucher, not on the GRN.
			_field(
				"custom_charges_section",
				"Freight and unloading",
				"Section Break",
				collapsible=1,
				hidden=1,
				insert_after="custom_col_gate_2",
			),
			_field(
				"custom_freight_option",
				"Freight",
				"Select",
				options="NONE\nEXTRA_NOW\nEXTRA_LATER\nIN_BILL",
				default="NONE",
				hidden=1,
				insert_after="custom_charges_section",
			),
			_field(
				"custom_freight_amount",
				"Freight amount",
				"Currency",
				depends_on="eval:doc.custom_freight_option=='EXTRA_NOW' || doc.custom_freight_option=='EXTRA_LATER'",
				hidden=1,
				insert_after="custom_freight_option",
			),
			_field("custom_col_charges", "", "Column Break", hidden=1, insert_after="custom_freight_amount"),
			_field(
				"custom_unloading_option",
				"Unloading",
				"Select",
				options="NONE\nEXTRA_NOW\nEXTRA_LATER\nIN_BILL",
				default="NONE",
				hidden=1,
				insert_after="custom_col_charges",
			),
			_field(
				"custom_unloading_amount",
				"Unloading amount",
				"Currency",
				depends_on="eval:doc.custom_unloading_option=='EXTRA_NOW' || doc.custom_unloading_option=='EXTRA_LATER'",
				hidden=1,
				insert_after="custom_unloading_option",
			),
			_field(
				"custom_allocation_basis",
				"Allocate by",
				"Select",
				options="VALUE\nQTY",
				default="VALUE",
				hidden=1,
				insert_after="custom_unloading_amount",
			),
			_field("custom_col_charges_2", "", "Column Break", hidden=1, insert_after="custom_allocation_basis"),
			_field(
				"custom_notes_section",
				"Notes",
				"Section Break",
				collapsible=1,
				hidden=1,
				insert_after="custom_col_charges_2",
			),
			_field("custom_col_notes", "", "Column Break", hidden=1, insert_after="custom_notes_section"),
			_field(
				"custom_linked_pr_number",
				"Linked MR",
				"Data",
				hidden=1,
				insert_after="custom_col_notes",
			),
			_field(
				"custom_invoice_section",
				"Invoice images",
				"Section Break",
				insert_after="custom_linked_pr_number",
			),
			_field(
				"custom_invoice_images",
				"Invoice images",
				"Table",
				options="Store Invoice Image",
				allow_on_submit=1,
				insert_after="custom_invoice_section",
			),
			_field(
				"custom_checklist_run",
				"Checklist Run",
				"Link",
				options="Gate Entry Checklist Run",
				hidden=1,
				insert_after="custom_invoice_images",
			),
			_field(
				"custom_material_section",
				"Material photos from the gate",
				"Section Break",
				insert_after="custom_invoice_images",
			),
			_field(
				"custom_material_images",
				"Material photos",
				"Table",
				options="Store Receiving Image",
				read_only=1,
				description="Copied from the gate. These are not the unloading photos.",
				insert_after="custom_material_section",
			),
			_field(
				"custom_receiving_section",
				"Receiving photos",
				"Section Break",
				description="Photos taken while unloading and receiving. Submit needs at least one.",
				insert_after="custom_material_images",
			),
			_field(
				"custom_receiving_images",
				"Receiving photos",
				"Table",
				options="Store Receiving Image",
				allow_on_submit=1,
				description="Photos taken while checking the material. Submit needs at least one.",
				insert_after="custom_receiving_section",
			),
			# Former Receiving Photos tab. Kept as a hidden section so the tab disappears.
			_field(
				"custom_receiving_tab",
				"",
				"Section Break",
				hidden=1,
				insert_after="custom_receiving_images",
			),
			_field(
				"workflow_state",
				"Workflow State",
				"Link",
				options="Workflow State",
				hidden=1,
				read_only=1,
				allow_on_submit=1,
				no_copy=1,
				insert_after="custom_receiving_tab",
			),
		],
		"Purchase Receipt Item": [
			_field(
				"custom_mismatch_type",
				"Mismatch Type",
				"Select",
				options="none\ndamaged\ndecreased\nincreased\nshort_and_damaged",
				default="none",
			),
			_field("custom_mismatch_reason", "Mismatch Reason", "Small Text"),
			_field(
				"custom_damaged_qty",
				"Rejected Qty",
				"Float",
				depends_on="",
				in_list_view=0,
				description="",
			),
			_field(
				"custom_ordered_qty",
				"Bill Qty",
				"Float",
				in_list_view=1,
				columns=1,
				description="",
			),
			_field("custom_lot_id", "Lot ID", "Data"),
			_field("custom_is_reject_line", "Reject Line", "Check", default="0"),
			_field("custom_qc_required", "QC Required", "Check", default="0"),
			_field("custom_dates_required", "Dates Required", "Check", default="0", hidden=1, read_only=1),
			_field("custom_supplier_batch", "Supplier Batch", "Data"),
			_field(
				"custom_mfg_date",
				"Manufacture Date",
				"Date",
				in_list_view=1,
				columns=1,
				mandatory_depends_on="eval:doc.custom_dates_required",
			),
			_field(
				"custom_expiry_date",
				"Expiry Date",
				"Date",
				in_list_view=1,
				columns=1,
				mandatory_depends_on="eval:doc.custom_dates_required",
			),
			_field("custom_short_qty", "Short Qty", "Float", read_only=1, in_list_view=0, allow_on_submit=1),
			_field("custom_excess_qty", "Excess Qty", "Float", read_only=1, in_list_view=0, allow_on_submit=1),
			_field(
				"custom_po_qty",
				"PO Qty",
				"Float",
				read_only=1,
				in_list_view=1,
				columns=1,
				allow_on_submit=1,
			),
			_field(
				"custom_po_received_qty",
				"Already Received Qty",
				"Float",
				read_only=1,
				allow_on_submit=1,
				description="",
			),
			_field("custom_fill_rate", "Fill Rate %", "Percent", read_only=1, in_list_view=0, allow_on_submit=1),
			_field("custom_gst_rate", "GST %", "Percent", in_list_view=1, columns=1),
			_field(
				"custom_gst_amount",
				"GST",
				"Currency",
				read_only=1,
				allow_on_submit=1,
				in_list_view=1,
				columns=1,
			),
			_field(
				"custom_line_total",
				"Total",
				"Currency",
				read_only=1,
				allow_on_submit=1,
				in_list_view=0,
				columns=2,
			),
			_field(
				"custom_discount_basis",
				"Discount Basis",
				"Select",
				options="Percent\nAmount",
				default="Percent",
				in_list_view=0,
				description="",
			),
			_field("custom_line_note", "Line note", "Data", allow_on_submit=1),
		],
		"Supplier": [
			_field(
				"custom_approval_status",
				"Store Approval Status",
				"Select",
				options="APPROVED\nHOLD\nBLOCKED",
				default="APPROVED",
				in_standard_filter=1,
			),
		],
		"Item Supplier": [
			_field("custom_is_preferred", "Preferred", "Check", default="0"),
			_field("custom_is_active", "Active Mapping", "Check", default="1"),
			_field("custom_last_rate", "Last Rate", "Currency"),
		],
		"Quality Inspection": [
			_field(
				"custom_gate_entry",
				"Gate Entry",
				"Link",
				options="Gate Entry",
				insert_after="reference_name",
				in_standard_filter=1,
				allow_on_submit=1,
			),
			_field(
				"custom_supplier",
				"Supplier",
				"Link",
				options="Supplier",
				allow_on_submit=1,
				in_standard_filter=1,
				insert_after="custom_gate_entry",
			),
			_field(
				"custom_invoice_number",
				"Invoice No",
				"Data",
				allow_on_submit=1,
				insert_after="custom_supplier",
			),
			_field(
				"custom_invoice_date",
				"Invoice Date",
				"Date",
				allow_on_submit=1,
				insert_after="custom_invoice_number",
			),
			_field(
				"custom_lot",
				"Lot",
				"Link",
				options="Batch",
				allow_on_submit=1,
				in_standard_filter=1,
				insert_after="custom_invoice_date",
				description="Existing batch. An inspection can be for stock already on hand.",
			),
		],
		"Landed Cost Voucher": [
			_field(
				"custom_gate_entry",
				"Gate Entry",
				"Link",
				options="Gate Entry",
				allow_on_submit=1,
				insert_after="purchase_receipts",
			),
			_field(
				"custom_grn_total_amount",
				"GRN Total",
				"Currency",
				read_only=1,
				allow_on_submit=1,
				insert_after="custom_gate_entry",
			),
			_field(
				"custom_total_amount",
				"Total with Charges",
				"Currency",
				read_only=1,
				allow_on_submit=1,
				insert_after="custom_grn_total_amount",
			),
		],
	}

	create_custom_fields(custom_fields, ignore_validate=True, update=True)
	_drop_purchase_receipt_bypass_fields()
	_demote_receiving_photos_tab()
	_order_purchase_receipt_fields(
		[
			df["fieldname"]
			for df in custom_fields["Purchase Receipt"]
			if df["fieldname"]
			not in ("custom_invoice_number", "custom_purchase_order", "custom_invoice_date")
		]
	)
	_place_grn_invoice_fields()
	_place_item_grid()


def _drop_purchase_receipt_bypass_fields():
	"""The No Purchase Order checkbox is replaced by Arrival = LOCAL."""
	for fieldname in ("custom_po_bypass", "custom_po_bypass_reason"):
		name = frappe.db.get_value("Custom Field", {"dt": "Purchase Receipt", "fieldname": fieldname})
		if name:
			frappe.delete_doc("Custom Field", name, force=1, ignore_permissions=True)


def _demote_receiving_photos_tab():
	"""Receiving photos belong on the Store tab, not a separate tab."""
	name = frappe.db.get_value(
		"Custom Field",
		{"dt": "Purchase Receipt", "fieldname": "custom_receiving_tab"},
		"name",
	)
	if not name:
		return
	frappe.db.set_value(
		"Custom Field",
		name,
		{"fieldtype": "Section Break", "label": "", "hidden": 1},
		update_modified=False,
	)


def _order_purchase_receipt_fields(fieldnames):
	"""Keep Store + Receiving Photos immediately before Address & Contact.

	The Store tab must not sit at idx 1, or every standard field falls under it.
	"""
	customs = {
		row.fieldname: row.name
		for row in frappe.get_all(
			"Custom Field",
			filters={"dt": "Purchase Receipt"},
			fields=["name", "fieldname"],
		)
	}
	native = frappe.get_all(
		"DocField",
		filters={"parent": "Purchase Receipt"},
		fields=["name", "fieldname"],
		order_by="idx asc",
	)
	sequence = []
	for row in native:
		if row.fieldname == "address_and_contact_tab":
			for fieldname in fieldnames:
				custom_name = customs.get(fieldname)
				if custom_name:
					sequence.append(("Custom Field", custom_name))
		sequence.append(("DocField", row.name))
	for fieldname, custom_name in customs.items():
		if fieldname not in fieldnames:
			sequence.append(("Custom Field", custom_name))
	for idx, (doctype, name) in enumerate(sequence, start=1):
		frappe.db.set_value(doctype, name, "idx", idx, update_modified=False)
	frappe.clear_cache(doctype="Purchase Receipt")


def _place_grn_invoice_fields():
	"""Invoice No, Purchase Order, and Invoice Date sit on the Details tab, after Supplier Delivery Note."""
	customs = {
		row.fieldname: row.name
		for row in frappe.get_all(
			"Custom Field",
			filters={"dt": "Purchase Receipt"},
			fields=["name", "fieldname"],
		)
	}
	invoice_number = customs.get("custom_invoice_number")
	purchase_order = customs.get("custom_purchase_order")
	invoice_date = customs.get("custom_invoice_date")
	if not invoice_number or not invoice_date:
		return
	anchor = frappe.db.get_value(
		"DocField", {"parent": "Purchase Receipt", "fieldname": "supplier_delivery_note"}, "name"
	)
	if not anchor:
		return

	sequence = []
	for row in frappe.get_all(
		"DocField",
		filters={"parent": "Purchase Receipt"},
		fields=["name", "fieldname"],
		order_by="idx asc",
	):
		if row.name == anchor:
			placed = [
				("DocField", anchor),
				("Custom Field", invoice_number),
			]
			if purchase_order:
				placed.append(("Custom Field", purchase_order))
			placed.append(("Custom Field", invoice_date))
			sequence.extend(placed)
			continue
		sequence.append(("DocField", row.name))
	for fieldname, custom_name in customs.items():
		if fieldname not in ("custom_invoice_number", "custom_purchase_order", "custom_invoice_date"):
			sequence.append(("Custom Field", custom_name))
	final = []
	for pair in sequence:
		if pair in final:
			continue
		final.append(pair)
	for idx, (doctype, name) in enumerate(final, start=1):
		frappe.db.set_value(doctype, name, "idx", idx, update_modified=False)
	frappe.clear_cache(doctype="Purchase Receipt")


def _place_item_grid():
	"""Put the grid fields on free indexes so they do not share a slot with a standard field."""

	def set_custom(fieldname, idx, insert_after):
		name = frappe.db.get_value(
			"Custom Field",
			{"dt": "Purchase Receipt Item", "fieldname": fieldname},
			"name",
		)
		if name:
			frappe.db.set_value(
				"Custom Field",
				name,
				{"idx": idx, "insert_after": insert_after},
				update_modified=False,
			)

	def set_docfield(fieldname, idx):
		name = frappe.db.get_value(
			"DocField",
			{"parent": "Purchase Receipt Item", "fieldname": fieldname},
			"name",
		)
		if name:
			frappe.db.set_value("DocField", name, "idx", idx, update_modified=False)

	# Qty sits at 18. Slots 9-17 are full, so open two places in front of it once.
	qty_idx = frappe.db.get_value(
		"DocField",
		{"parent": "Purchase Receipt Item", "fieldname": "qty"},
		"idx",
	)
	if frappe.utils.cint(qty_idx) == 18:
		frappe.db.sql(
			"""
			update `tabDocField`
			set idx = idx + 2
			where parent = 'Purchase Receipt Item' and idx >= 17 and idx < 200
			"""
		)
	set_custom("custom_po_qty", 17, "received_and_accepted")
	set_custom("custom_ordered_qty", 18, "custom_po_qty")
	set_docfield("discount_percentage", 200)
	set_docfield("discount_amount", 201)
	set_custom("custom_gst_rate", 202, "discount_amount")
	set_custom("custom_gst_amount", 203, "custom_gst_rate")
	set_custom("custom_line_total", 204, "custom_gst_amount")
	frappe.clear_cache(doctype="Purchase Receipt Item")


def ensure_property_setters():
	setters = [
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt",
			"field_name": "set_warehouse",
			"property": "description",
			"property_type": "Small Text",
			"value": "",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt",
			"field_name": "apply_putaway_rule",
			"property": "hidden",
			"property_type": "Check",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt",
			"field_name": "is_subcontracted",
			"property": "hidden",
			"property_type": "Check",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt",
			"field_name": "supplier_warehouse",
			"property": "hidden",
			"property_type": "Check",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt",
			"field_name": "set_from_warehouse",
			"property": "hidden",
			"property_type": "Check",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "discount_percentage",
			"property": "depends_on",
			"property_type": "Data",
			"value": "eval:1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "discount_amount",
			"property": "depends_on",
			"property_type": "Data",
			"value": "eval:1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "discount_percentage",
			"property": "in_list_view",
			"property_type": "Check",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "discount_percentage",
			"property": "columns",
			"property_type": "Int",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "discount_amount",
			"property": "in_list_view",
			"property_type": "Check",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "discount_amount",
			"property": "columns",
			"property_type": "Int",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "item_code",
			"property": "columns",
			"property_type": "Int",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "item_code",
			"property": "in_list_view",
			"property_type": "Check",
			"value": "0",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "item_name",
			"property": "in_list_view",
			"property_type": "Check",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "item_name",
			"property": "columns",
			"property_type": "Int",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "qty",
			"property": "columns",
			"property_type": "Int",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "qty",
			"property": "label",
			"property_type": "Data",
			"value": "Accepted",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "rejected_qty",
			"property": "in_list_view",
			"property_type": "Check",
			"value": "0",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "rate",
			"property": "columns",
			"property_type": "Int",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "uom",
			"property": "in_list_view",
			"property_type": "Check",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "uom",
			"property": "columns",
			"property_type": "Int",
			"value": "1",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "net_amount",
			"property": "in_list_view",
			"property_type": "Check",
			"value": "0",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "warehouse",
			"property": "in_list_view",
			"property_type": "Check",
			"value": "0",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "amount",
			"property": "columns",
			"property_type": "Int",
			"value": "2",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "amount",
			"property": "in_list_view",
			"property_type": "Check",
			"value": "0",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "amount",
			"property": "label",
			"property_type": "Data",
			"value": "Taxable",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt",
			"field_name": "supplier",
			"property": "reqd",
			"property_type": "Check",
			"value": "0",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt",
			"field_name": "supplier_name",
			"property": "read_only",
			"property_type": "Check",
			"value": "0",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "discount_percentage",
			"property": "label",
			"property_type": "Data",
			"value": "Disc %",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Purchase Receipt Item",
			"field_name": "discount_amount",
			"property": "label",
			"property_type": "Data",
			"value": "Disc Amt",
		},
		# QC-first flow: a Quality Inspection can be accepted on the gate entry
		# before any GRN exists, so the reference cannot be mandatory. The GRN
		# submit links the accepted inspection afterwards.
		{
			"doctype_or_field": "DocField",
			"doc_type": "Quality Inspection",
			"field_name": "reference_type",
			"property": "reqd",
			"property_type": "Check",
			"value": "0",
		},
		{
			"doctype_or_field": "DocField",
			"doc_type": "Quality Inspection",
			"field_name": "reference_name",
			"property": "reqd",
			"property_type": "Check",
			"value": "0",
		},
	]
	for data in setters:
		name = f"{data['doc_type']}-{data['field_name']}-{data['property']}"
		if frappe.db.exists("Property Setter", name):
			frappe.db.set_value("Property Setter", name, "value", data["value"])
			continue
		doc = frappe.get_doc({"doctype": "Property Setter", "name": name, "is_system_generated": 1, **data})
		doc.insert(ignore_permissions=True)


def hide_item_clutter_fields():
	"""Hide Item fields we do not use on the Store form (keep data, hide UI)."""
	for fieldname in (
		"custom_store_item",
		"custom_item_category",
		"custom_mfg_date_required",
		"custom_expiry_required",
		"custom_tally_synced",
		"custom_tally_ledger_name",
		"custom_tally_item_name",
		"custom_erpk95_tab",
		"custom_erpk95_identity_section",
		"custom_erpk95_sync_section",
		"custom_k95_item_id",
		"custom_k95_item_code",
		"custom_publish_to_k95",
		"custom_purchase_erp",
		"custom_k95_external_pr_id",
		"custom_k95_external_line_id",
		"custom_k95_sync_status",
		"custom_k95_last_synced_at",
		"custom_k95_last_sync_error",
	):
		name = frappe.db.get_value("Custom Field", {"dt": "Item", "fieldname": fieldname}, "name")
		if name:
			frappe.db.set_value("Custom Field", name, "hidden", 1)


def ensure_warehouse_tree():
	if not frappe.db.exists("DocType", "Store Settings"):
		return
	settings = frappe.get_single("Store Settings")
	company = settings.company or frappe.defaults.get_global_default("company")
	if not company:
		return

	abbr = frappe.db.get_value("Company", company, "abbr")
	if not abbr:
		return

	settings.company = company

	def ensure_wh(name, parent=None, is_group=0, location_type="storage", extra=None):
		wh_name = f"{name} - {abbr}"
		if frappe.db.exists("Warehouse", wh_name):
			return wh_name
		doc = frappe.get_doc(
			{
				"doctype": "Warehouse",
				"warehouse_name": name,
				"company": company,
				"parent_warehouse": parent,
				"is_group": is_group,
				"custom_location_type": location_type,
				"custom_location_code": name.replace(" ", "-").upper() if not is_group else "",
			}
		)
		if extra:
			doc.update(extra)
		if location_type == "rejected":
			doc.is_rejected_warehouse = 1
		doc.insert(ignore_permissions=True)
		return doc.name

	stores = ensure_wh("Stores", is_group=1)
	main = ensure_wh("Main Store", parent=stores, is_group=1)
	receiving = ensure_wh("Receiving", parent=main, location_type="receiving")
	rejected = ensure_wh("Rejected", parent=main, location_type="rejected")
	quarantine = ensure_wh("Quarantine", parent=main, location_type="quarantine")

	updates = {}
	if not settings.stores_group_warehouse:
		updates["stores_group_warehouse"] = main
	if not settings.receiving_warehouse:
		updates["receiving_warehouse"] = receiving
	if not settings.rejected_warehouse:
		updates["rejected_warehouse"] = rejected
	if not settings.quarantine_warehouse:
		updates["quarantine_warehouse"] = quarantine
	if updates:
		frappe.db.set_value("Store Settings", "Store Settings", updates, update_modified=False)


def ensure_workspace():
	if frappe.db.exists("Workspace", "K95 Store") and not frappe.db.exists("Workspace", "Store"):
		frappe.rename_doc("Workspace", "K95 Store", "Store", force=True)
	name = "Store"
	if frappe.db.exists("Workspace", name):
		_ensure_workspace_links(name)
		return
	if not frappe.db.exists("DocType", "Workspace"):
		return

	links = [
		("DocType", "Store Settings", "Store Settings"),
		("DocType", "Gate Entry", "Gate Entry"),
		("DocType", "Purchase Receipt", "Purchase Receipt"),
		("DocType", "Store Putaway", "Store Putaway"),
		("DocType", "Store Location", "Store Location"),
		("DocType", "Store Issue", "Store Issue"),
		("DocType", "Production Issue Request", "Production Issue Request"),
		("DocType", "Production Issue Return", "Production Issue Return"),
		("Report", "Store Lot History", "Store Lot History"),
		("DocType", "Labelling Material Request", "Labelling Material Request"),
		("DocType", "Store Stock Return", "Store Stock Return"),
		("DocType", "Store Vendor Return", "Store Vendor Return"),
		("DocType", "Store Damage Report", "Store Damage Report"),
		("DocType", "Store Opening Stock", "Store Opening Stock"),
		("DocType", "Store Transfer", "Store Transfer"),
		("DocType", "Store Adjustment", "Store Adjustment"),
		("DocType", "Store Cycle Count", "Store Cycle Count"),
		("DocType", "Store Stock Reservation", "Store Stock Reservation"),
		("DocType", "Batch Format Rule", "Batch Format Rule"),
		("Report", "Store Stock Balance", "Store Stock Balance"),
		("Report", "Store Near Expiry", "Store Near Expiry"),
		("DocType", "Item", "Item"),
		("DocType", "Warehouse", "Warehouse"),
		("DocType", "Batch", "Batch"),
	]
	try:
		doc = frappe.get_doc(
			{
				"doctype": "Workspace",
				"name": name,
				"label": name,
				"title": name,
				"module": MODULE,
				"public": 1,
				"is_hidden": 0,
				"content": '[{"type":"header","data":{"text":"Store"}}]',
				"links": [
					{
						"type": "Link",
						"label": label,
						"link_type": link_type,
						"link_to": link_to,
					}
					for link_type, link_to, label in links
				],
			}
		)
		doc.insert(ignore_permissions=True)
	except Exception:
		frappe.log_error(title="Store workspace setup")


def _ensure_workspace_links(name):
	needed = [
		("DocType", "Store Issue", "Store Issue"),
		("DocType", "Production Issue Return", "Production Issue Return"),
		("Report", "Store Lot History", "Store Lot History"),
		("Report", "Store Stock Balance", "Store Stock Balance"),
	]
	doc = frappe.get_doc("Workspace", name)
	have = {(row.link_type, row.link_to) for row in doc.links}
	changed = False
	for link_type, link_to, label in needed:
		if link_type == "DocType" and not frappe.db.exists("DocType", link_to):
			continue
		if link_type == "Report" and not frappe.db.exists("Report", link_to):
			continue
		if (link_type, link_to) in have:
			continue
		doc.append("links", {"type": "Link", "label": label, "link_type": link_type, "link_to": link_to})
		changed = True
	if changed:
		doc.save(ignore_permissions=True)
