import frappe
from frappe import _
from frappe.utils import cint, date_diff, flt, getdate, rounded

from k95_store.constants import DEFAULT_EPSILON
from k95_store.inbound.qc import create_damage_report
from k95_store.stock.lots import create_lot_batch, next_lot_id, recompute_lot_status
from k95_store.stock.utils import (
	assert_store_item,
	get_rejected_warehouse,
	get_settings,
	is_store_manager,
)


from erpnext.stock.doctype.purchase_receipt.purchase_receipt import PurchaseReceipt


class K95PurchaseReceipt(PurchaseReceipt):
	"""QC gating is driven by Item.custom_qc_required, enforced by
	_validate_quality_inspections at submit. The native
	"Inspection Required before Purchase" flag never blocks a GRN here,
	and purchase returns stay free of every inspection check."""

	def validate_inspection(self):
		return


def before_validate_purchase_receipt(doc, method=None):
	if doc.is_return:
		return
	# An empty draft has no tax calculation, so the rounded total stays empty
	# and ERPNext crashes while writing the amount in words.
	if not doc.get("items"):
		for fieldname in (
			"total",
			"base_total",
			"net_total",
			"base_net_total",
			"grand_total",
			"base_grand_total",
			"rounded_total",
			"base_rounded_total",
			"rounding_adjustment",
			"base_rounding_adjustment",
		):
			if doc.meta.has_field(fieldname) and doc.get(fieldname) is None:
				doc.set(fieldname, 0)
	_fill_screen_fields(doc)
	_ensure_supplier_name(doc)
	_apply_supplier_price(doc)
	for row in doc.items or []:
		if row.get("custom_is_reject_line"):
			continue
		basis = row.get("custom_discount_basis") or "Percent"
		if not flt(row.price_list_rate) and flt(row.rate):
			row.price_list_rate = row.rate
		base = flt(row.price_list_rate)
		if not base:
			continue
		if basis == "Amount":
			row.discount_percentage = flt(row.discount_amount) / base * 100
		else:
			row.discount_amount = base * flt(row.discount_percentage) / 100
	_apply_purchase_tax(doc)


def _validate_unique_gate_entry(doc):
	gate = doc.get("custom_gate_entry")
	if not gate:
		return
	other = frappe.db.get_value(
		"Purchase Receipt",
		{
			"custom_gate_entry": gate,
			"docstatus": ["<", 2],
			"is_return": 0,
			"name": ["!=", doc.name or ""],
		},
		"name",
	)
	if other:
		frappe.throw(
			_("Gate Entry {0} already has Purchase Receipt {1}. One gate entry can have only one GRN.").format(
				gate, other
			),
			title=_("Gate Entry already used"),
		)


def _fill_screen_fields(doc):
	"""Copy the short header facts the GRN screen shows. Do not overwrite a value already set."""
	if doc.meta.has_field("custom_received_by") and not doc.get("custom_received_by"):
		owner = doc.owner or frappe.session.user
		doc.custom_received_by = frappe.db.get_value("User", owner, "email") or owner
	if doc.meta.has_field("custom_gst_type") and not doc.get("custom_gst_type"):
		template = doc.get("taxes_and_charges") or ""
		if "Inter-state" in template or "Inter State" in template:
			doc.custom_gst_type = "IGST"
		elif "Intra" in template:
			doc.custom_gst_type = "CGST/SGST"
	_copy_gate_header(doc)
	_apply_purchase_order(doc)


def backfill_screen_fields():
	"""Fill the short header fields on receipts saved before those fields existed."""
	names = frappe.get_all(
		"Purchase Receipt",
		filters={"is_return": 0},
		pluck="name",
	)
	fields = (
		"custom_received_by",
		"custom_gst_type",
		"custom_vehicle_number",
		"custom_driver_name",
		"custom_driver_number",
		"custom_arrived_at",
		"custom_transport_type",
	)
	for name in names:
		doc = frappe.get_doc("Purchase Receipt", name)
		before = {field: doc.get(field) for field in fields if doc.meta.has_field(field)}
		_fill_screen_fields(doc)
		for field, old in before.items():
			if doc.get(field) != old:
				doc.db_set(field, doc.get(field), update_modified=False)
	frappe.db.commit()


def backfill_line_totals():
	"""Round GST and the line total on receipts saved before that rule."""
	names = frappe.get_all("Purchase Receipt", filters={"is_return": 0}, pluck="name")
	for name in names:
		doc = frappe.get_doc("Purchase Receipt", name)
		for row in doc.items or []:
			if row.get("custom_is_reject_line"):
				continue
			before_gst = flt(row.custom_gst_amount)
			before_total = flt(row.get("custom_line_total"))
			_set_line_gst(row)
			if flt(row.custom_gst_amount) != before_gst:
				frappe.db.set_value(
					"Purchase Receipt Item",
					row.name,
					"custom_gst_amount",
					row.custom_gst_amount,
					update_modified=False,
				)
			if flt(row.custom_line_total) != before_total:
				frappe.db.set_value(
					"Purchase Receipt Item",
					row.name,
					"custom_line_total",
					row.custom_line_total,
					update_modified=False,
				)
		before = {
			field: doc.get(field)
			for field in (
				"custom_taxable_total",
				"custom_gst_total",
				"custom_grn_value",
				"custom_value_difference",
				"custom_value_flag",
			)
		}
		_apply_grn_summary(doc)
		for field, old in before.items():
			if doc.get(field) != old:
				doc.db_set(field, doc.get(field), update_modified=False)
	frappe.db.commit()


def validate_purchase_receipt(doc, method=None):
	if doc.is_return:
		return

	_validate_unique_gate_entry(doc)
	_copy_gate_material_photos(doc)
	_copy_gate_invoice_photos(doc)
	_set_line_warehouses(doc)
	_validate_supplier(doc)
	_validate_source_document(doc)
	_validate_bill(doc)
	_validate_items(doc)
	_set_qc_approval_required(doc)
	_validate_receiving_proof_transition(doc)
	_apply_mismatch(doc)
	_apply_grn_summary(doc)
	_validate_po_qty(doc)
	_filter_supplier_items(doc)
	_set_line_warehouses(doc)
	_show_gst_rate_on_tax_row(doc)


def before_submit_purchase_receipt(doc, method=None):
	if doc.is_return:
		return
	_validate_source_document(doc, strict=True)
	_validate_bill(doc, strict=True)
	_validate_arrival_papers(doc)
	_validate_workflow_submit(doc)
	_validate_po_qty(doc, strict=True)
	_validate_receiving_images(doc)
	_validate_quality_inspections(doc)
	_split_damage_lines(doc)
	_set_line_warehouses(doc)
	for row in doc.items:
		assert_store_item(row.item_code)
		_validate_item_flags(row)
		if not _row_needs_lot(row):
			continue
		if not row.custom_lot_id:
			row.custom_lot_id = next_lot_id(item_code=row.item_code)
		_ensure_lot_for_row(doc, row)
		row.use_serial_batch_fields = 1
		row.batch_no = row.custom_lot_id


def on_submit_purchase_receipt(doc, method=None):
	if doc.is_return:
		return
	_close_gate(doc)
	_link_gate_quality_inspections(doc)
	_apply_charges(doc)
	_create_inbound_damage_reports(doc)
	_ensure_debit_note(doc)
	for row in doc.items:
		if row.custom_lot_id and not row.get("custom_is_reject_line"):
			recompute_lot_status(row.custom_lot_id)


def on_cancel_purchase_receipt(doc, method=None):
	if doc.is_return:
		return
	_reopen_gate(doc)
	for row in doc.items:
		if row.custom_lot_id:
			recompute_lot_status(row.custom_lot_id)


def _arrival_type(doc):
	if doc.get("custom_arrival_type"):
		return doc.custom_arrival_type
	gate = doc.get("custom_gate_entry")
	if not gate:
		return "PO"
	return frappe.db.get_value("Gate Entry", gate, "arrival_type") or "PO"


def _set_line_warehouses(doc):
	settings = get_settings()
	receiving = settings.receiving_warehouse
	rejected = settings.rejected_warehouse
	if receiving and not doc.set_warehouse:
		doc.set_warehouse = receiving
	for row in doc.items:
		if row.get("custom_is_reject_line"):
			if not rejected:
				frappe.throw(_("Set Rejected Warehouse in Store Settings before receiving damaged qty."))
			row.warehouse = rejected
		elif receiving:
			row.warehouse = receiving


def _validate_supplier(doc):
	if not doc.supplier:
		frappe.throw(_("Supplier is required."))
	status = frappe.db.get_value("Supplier", doc.supplier, "custom_approval_status")
	if status in ("HOLD", "BLOCKED"):
		frappe.throw(_("Supplier {0} is {1}.").format(doc.supplier, status))


def _validate_source_document(doc, strict=False):
	arrival = _arrival_type(doc)
	has_po = any(row.purchase_order for row in doc.items if not row.get("custom_is_reject_line"))

	# Local arrivals have no purchase order. Invoice, courier, and return receipts may also have none.
	if arrival in ("LOCAL", "RETURN", "COURIER", "Invoice"):
		return

	if strict and not has_po:
		frappe.throw(_("Set Purchase Order. Set Arrival to LOCAL when there is no PO."))


def _validate_arrival_papers(doc):
	"""Invoice number and invoice date stay optional for a local arrival."""
	if _arrival_type(doc) == "LOCAL":
		return
	missing = []
	if not (doc.get("custom_invoice_number") or "").strip():
		missing.append(_("Invoice No"))
	if not doc.get("custom_invoice_date"):
		missing.append(_("Invoice Date"))
	if missing:
		frappe.throw(
			_("{0} {1} required unless Arrival is LOCAL.").format(
				", ".join(missing),
				"are" if len(missing) > 1 else "is",
			)
		)


def _set_qc_approval_required(doc):
	if not doc.meta.has_field("custom_qc_approval_required"):
		return
	doc.custom_qc_approval_required = (
		1
		if any(
			_line_needs_qc(row)
			for row in (doc.items or [])
			if row.item_code and not row.get("custom_is_reject_line")
		)
		else 0
	)


def _validate_receiving_proof_transition(doc):
	if not doc.meta.has_field("workflow_state"):
		return
	previous = doc.get_doc_before_save()
	if not previous:
		return
	if doc.get("workflow_state") == "Receiving Proof" and previous.get("workflow_state") != "Receiving Proof":
		_validate_receiving_images(doc)


def _validate_workflow_submit(doc):
	if not doc.meta.has_field("workflow_state"):
		return
	previous = doc.get_doc_before_save()
	previous_state = previous.get("workflow_state") if previous else None
	if previous_state not in ("Receiving Proof", "Pending Quality"):
		frappe.throw(_("Add the receiving photos and use Add Receiving Proof before submitting this GRN."))


def _validate_bill(doc, strict=False):
	# A kacha bill has no invoice number. The number is stored only when the bill has one.
	# A local arrival still requires the supplier name.
	_sync_invoice_identity(doc)
	_ensure_supplier_name(doc)
	if doc.meta.has_field("custom_supplier_bill_is_final"):
		doc.custom_final_bill_pending = 0 if doc.custom_supplier_bill_is_final else 1
	if strict and _arrival_type(doc) == "LOCAL" and not (doc.get("supplier_name") or "").strip():
		frappe.throw(_("Supplier name is required for a local arrival."))


def _invoice_number(doc):
	return doc.get("custom_invoice_number") or doc.get("bill_no") or doc.get("supplier_delivery_note")


def _invoice_date(doc):
	return doc.get("custom_invoice_date") or doc.get("bill_date")


def _sync_invoice_identity(doc):
	number = (doc.get("custom_invoice_number") or "").strip()
	if number and not doc.get("supplier_delivery_note"):
		doc.supplier_delivery_note = number
	if number and doc.meta.has_field("bill_no") and not doc.get("bill_no"):
		doc.bill_no = number
	invoice_date = doc.get("custom_invoice_date")
	if invoice_date and doc.meta.has_field("bill_date") and not doc.get("bill_date"):
		doc.bill_date = invoice_date
	elif doc.meta.has_field("bill_date") and doc.get("bill_date") and not invoice_date:
		doc.custom_invoice_date = doc.bill_date


def _validate_items(doc):
	if not doc.items:
		if doc.docstatus == 1:
			frappe.throw(_("At least one item is required."))
		return
	seen = False
	for row in doc.items:
		if flt(row.qty) > DEFAULT_EPSILON:
			seen = True
		if flt(row.rate) <= 0 and not doc.is_return:
			frappe.throw(_("Unit rate must be greater than 0 and exclusive of GST for {0}.").format(row.item_code))
		assert_store_item(row.item_code)
		if row.item_name:
			master_name = frappe.db.get_value("Item", row.item_code, "item_name")
			if master_name and master_name.strip().lower() != str(row.item_name).strip().lower():
				row.item_name = master_name
		row.custom_qc_required = cint_qc(row.item_code) if not row.get("custom_is_reject_line") else 0
	if not seen:
		frappe.throw(_("At least one line must have receive qty greater than 0."))


def cint_qc(item_code):
	return 1 if frappe.db.get_value("Item", item_code, "custom_qc_required") else 0


def _apply_mismatch(doc):
	for row in doc.items:
		if row.get("custom_is_reject_line"):
			continue
		billed = flt(row.get("custom_ordered_qty"))
		accepted = flt(row.qty)
		rejected = flt(row.get("custom_damaged_qty"))
		row.custom_short_qty = max(billed - accepted - rejected, 0) if billed else 0
		row.custom_excess_qty = max(accepted + rejected - billed, 0) if billed else 0
		_set_po_comparison(row, accepted)
		_set_line_gst(row)
		_set_mismatch_type(row, accepted, rejected)
		row.received_qty = accepted


def _set_po_comparison(row, accepted):
	po_qty = 0
	already = 0
	if row.get("purchase_order_item"):
		values = frappe.db.get_value(
			"Purchase Order Item",
			row.purchase_order_item,
			["qty", "received_qty"],
			as_dict=True,
		)
		if values:
			po_qty = flt(values.qty)
			already = flt(values.received_qty)
	row.custom_po_qty = po_qty
	row.custom_po_received_qty = already
	base = po_qty or flt(row.get("custom_ordered_qty"))
	row.custom_fill_rate = (accepted / base * 100) if base else 0


def _ensure_supplier_name(doc):
	if doc.get("supplier") and not (doc.get("supplier_name") or "").strip():
		doc.supplier_name = frappe.db.get_value("Supplier", doc.supplier, "supplier_name") or doc.supplier


def _apply_supplier_price(doc):
	"""Fill an empty rate from the supplier's item price, then from the buying price list."""
	if doc.docstatus == 1 or not doc.get("buying_price_list"):
		return
	for row in doc.items or []:
		if row.get("custom_is_reject_line") or not row.item_code or flt(row.rate):
			continue
		rate = _matching_item_price(doc, row)
		if not rate:
			continue
		row.price_list_rate = rate
		row.rate = rate


def _matching_item_price(doc, row):
	from erpnext.stock.get_item_details import get_item_price

	args = frappe._dict(
		{
			"price_list": doc.buying_price_list,
			"uom": row.uom,
			"supplier": doc.supplier,
			"transaction_date": doc.posting_date,
		}
	)
	prices = get_item_price(args, row.item_code) if doc.supplier else []
	if not prices:
		args.supplier = None
		prices = get_item_price(args, row.item_code)
	if not prices:
		return 0
	return flt(prices[0][1] if not isinstance(prices[0], dict) else prices[0].get("price_list_rate"))


@frappe.whitelist()
def supplier_item_rate(item_code, supplier=None, price_list=None, uom=None, posting_date=None):
	doc = frappe._dict(
		supplier=supplier,
		buying_price_list=price_list,
		posting_date=posting_date,
		docstatus=0,
	)
	row = frappe._dict(item_code=item_code, uom=uom, rate=0)
	return _matching_item_price(doc, row) or None


def _apply_purchase_tax(doc):
	"""Set the purchase tax template from GST type, and each line's item tax category."""
	if doc.docstatus == 1 or doc.is_return or not doc.get("items"):
		return
	template = _purchase_tax_template(doc)
	if template and (doc.taxes_and_charges != template or not doc.taxes):
		from erpnext.controllers.accounts_controller import get_taxes_and_charges

		doc.taxes_and_charges = template
		doc.set("taxes", [])
		for tax in get_taxes_and_charges("Purchase Taxes and Charges Template", template) or []:
			doc.append("taxes", tax)
	for row in doc.items:
		if row.get("custom_is_reject_line") or not row.item_code:
			continue
		template_name = _line_item_tax_template(doc, row)
		if template_name:
			row.item_tax_template = template_name
			gst_rate = flt(frappe.db.get_value("Item Tax Template", template_name, "gst_rate"))
			if not flt(row.custom_gst_rate):
				row.custom_gst_rate = gst_rate
			# A single line GST rate cannot sit on the header tax row, or ERPNext
			# skips the item tax map and the GST never reaches the totals.
			_seed_line_item_tax_rate(doc, row, gst_rate)
	_apply_freight_on_taxes(doc)


def _seed_line_item_tax_rate(doc, row, gst_rate):
	"""Map each tax account on this line so the header GST rows pick the amount up."""
	if not gst_rate:
		return
	rates = frappe.parse_json(row.get("item_tax_rate") or "{}") or {}
	for tax in doc.taxes or []:
		if not tax.account_head or tax.charge_type == "Actual":
			continue
		if tax.account_head not in rates:
			head = tax.account_head.upper()
			if "IGST" in head:
				rates[tax.account_head] = gst_rate
			elif "CGST" in head or "SGST" in head:
				rates[tax.account_head] = gst_rate / 2
			else:
				rates[tax.account_head] = gst_rate
	if rates:
		row.item_tax_rate = frappe.as_json(rates)


def _purchase_tax_template(doc):
	if not doc.company:
		return None
	# GSTINs are the source of truth. custom_gst_type is only a fallback hint.
	category = _gst_state_category(doc)
	if not category:
		gst_type = doc.get("custom_gst_type") or ""
		if gst_type == "IGST":
			category = "Out-State"
		elif gst_type == "CGST/SGST":
			category = "In-State"
		else:
			category = "In-State" if "Intra" in (doc.get("taxes_and_charges") or "") else "Out-State"
	doc.custom_gst_type = "IGST" if category == "Out-State" else "CGST/SGST"
	return frappe.db.get_value(
		"Purchase Taxes and Charges Template",
		{"company": doc.company, "tax_category": category, "disabled": 0},
		"name",
	)


def _gst_state_category(doc):
	"""In-State when supplier and company GSTIN state codes match, else Out-State."""
	supplier_state = _gstin_state_code(doc.get("supplier_gstin"))
	company_state = None
	if doc.get("company_gstin"):
		company_state = _gstin_state_code(doc.company_gstin)
	elif doc.meta.has_field("company"):
		company_state = _gstin_state_code(
			frappe.db.get_value("Company", doc.company, "gstin") if doc.company else None
		)
	if supplier_state and company_state:
		return "In-State" if supplier_state == company_state else "Out-State"
	# Fall back to the supplier's registered state against the company's GST state.
	if doc.supplier and frappe.db.has_column("Supplier", "gst_state"):
		supplier_state_name = frappe.db.get_value("Supplier", doc.supplier, "gst_state") or None
		if supplier_state_name and frappe.db.has_column("Company", "gst_state"):
			company_state_name = frappe.db.get_value("Company", doc.company, "gst_state")
			if company_state_name:
				return "In-State" if supplier_state_name == company_state_name else "Out-State"
	return None


def _gstin_state_code(gstin):
	gstin = (gstin or "").strip()
	if len(gstin) >= 2 and gstin[:2].isdigit():
		return gstin[:2]
	return None


def _line_item_tax_template(doc, row):
	posting = getdate(doc.posting_date) if doc.posting_date else None
	wanted = flt(row.get("custom_gst_rate"))
	rows = frappe.get_all(
		"Item Tax",
		filters={"parent": row.item_code, "parenttype": "Item"},
		fields=["item_tax_template", "valid_from"],
		order_by="valid_from desc",
	)
	fallback = None
	for tax in rows:
		if tax.valid_from and posting and getdate(tax.valid_from) > posting:
			continue
		details = frappe.db.get_value(
			"Item Tax Template",
			tax.item_tax_template,
			["company", "disabled", "gst_rate"],
			as_dict=True,
		)
		if not details or details.disabled or (details.company and details.company != doc.company):
			continue
		if wanted and flt(details.gst_rate) == wanted:
			return tax.item_tax_template
		fallback = fallback or tax.item_tax_template
	return fallback


def _apply_freight_on_taxes(doc):
	doc.taxes = [
		tax
		for tax in (doc.taxes or [])
		if not (tax.charge_type == "Actual" and (tax.description or "") in ("Freight", "Unloading"))
	]
	charges = []
	if (doc.get("custom_freight_option") or "NONE") == "EXTRA_NOW" and flt(doc.get("custom_freight_amount")):
		charges.append(("Freight", flt(doc.custom_freight_amount)))
	if (doc.get("custom_unloading_option") or "NONE") == "EXTRA_NOW" and flt(doc.get("custom_unloading_amount")):
		charges.append(("Unloading", flt(doc.custom_unloading_amount)))
	if not charges:
		return
	from k95_store.inbound.charges import _charge_account

	try:
		account = _charge_account(doc.company)
	except frappe.ValidationError:
		return
	for description, amount in charges:
		doc.append(
			"taxes",
			{
				"charge_type": "Actual",
				"account_head": account,
				"description": description,
				"tax_amount": amount,
				# Unloading we bear is a cost of the goods: it loads into stock value.
				# Freight on a supplier bill also carries into stock via the Landed
				# Cost Voucher; an on-bill charge here only settles the supplier bill.
				"add_deduct_tax": "Add",
			},
		)


def _rupee(value):
	return rounded(flt(value), 0)


def _set_line_gst(row):
	net = flt(row.amount) or (flt(row.qty) * flt(row.rate))
	row.custom_gst_amount = _rupee(net * flt(row.get("custom_gst_rate")) / 100)
	if row.meta.has_field("custom_line_total"):
		row.custom_line_total = _rupee(net) + flt(row.custom_gst_amount)


def _set_mismatch_type(row, accepted, rejected):
	short = flt(row.custom_short_qty)
	excess = flt(row.custom_excess_qty)
	if row.custom_po_qty:
		pending = flt(row.custom_po_qty) - flt(row.custom_po_received_qty)
		if accepted - pending > DEFAULT_EPSILON:
			row.custom_mismatch_type = "increased"
			return
	# Excess is accepted plus rejected minus the ordered qty. A local receipt has no PO,
	# so the excess number itself is what marks the line increased.
	if rejected and short:
		row.custom_mismatch_type = "short_and_damaged"
	elif rejected:
		row.custom_mismatch_type = "damaged"
	elif excess:
		row.custom_mismatch_type = "increased"
	elif short:
		row.custom_mismatch_type = "decreased"
	else:
		row.custom_mismatch_type = "none"


def _apply_grn_summary(doc):
	goods = [row for row in doc.items if not row.get("custom_is_reject_line")]
	accepted = sum(flt(row.qty) for row in goods)
	po_qty = sum(flt(row.get("custom_po_qty")) for row in goods)
	billed = sum(flt(row.get("custom_ordered_qty")) for row in goods)
	base = po_qty or billed
	doc.custom_fill_rate = (accepted / base * 100) if base else 0
	taxable = sum(flt(row.amount) or (flt(row.qty) * flt(row.rate)) for row in goods)
	gst = sum(flt(row.get("custom_gst_amount")) for row in goods)
	if doc.meta.has_field("custom_taxable_total"):
		doc.custom_taxable_total = taxable
	doc.custom_gst_total = gst
	if flt(doc.get("total_taxes_and_charges")):
		grn_value = flt(doc.grand_total)
	else:
		grn_value = sum(flt(row.get("custom_line_total")) for row in goods) or (taxable + gst)
	doc.custom_grn_value = grn_value
	invoice_total = flt(doc.get("custom_bill_grand_total"))
	difference = (invoice_total - grn_value) if invoice_total else 0
	doc.custom_value_difference = difference
	doc.custom_value_flag = 1 if invoice_total and abs(difference) > 2 else 0
	_set_delays(doc)


def _set_delays(doc):
	po_date = _po_date(doc)
	doc.custom_po_date = po_date
	posting = getdate(doc.posting_date) if doc.posting_date else None
	doc.custom_po_delay_days = date_diff(posting, po_date) if posting and po_date else 0
	invoice_date = _invoice_date(doc)
	doc.custom_invoice_delay_days = date_diff(posting, invoice_date) if posting and invoice_date else 0


def _po_date(doc):
	po_names = []
	for row in doc.items:
		if row.get("purchase_order") and row.purchase_order not in po_names:
			po_names.append(row.purchase_order)
	if not po_names and doc.get("custom_gate_entry") and frappe.db.has_column("Gate Entry", "purchase_order"):
		gate_po = frappe.db.get_value("Gate Entry", doc.custom_gate_entry, "purchase_order")
		if gate_po:
			po_names.append(gate_po)
	if not po_names and doc.get("custom_typed_po_number"):
		if frappe.db.exists("Purchase Order", doc.custom_typed_po_number):
			po_names.append(doc.custom_typed_po_number)
	if not po_names:
		return None
	return frappe.db.get_value("Purchase Order", po_names[0], "transaction_date")


def _validate_po_qty(doc, strict=False):
	for row in doc.items:
		if row.get("custom_is_reject_line") or not row.get("purchase_order_item"):
			continue
		po_qty, already = frappe.db.get_value(
			"Purchase Order Item",
			row.purchase_order_item,
			["qty", "received_qty"],
		) or (0, 0)
		pending = flt(po_qty) - flt(already)
		if flt(row.qty) - pending > DEFAULT_EPSILON:
			if row.get("custom_mismatch_type") != "increased" and not is_store_manager():
				frappe.throw(
					_("Cannot receive more than pending qty {0} for {1}. Over-receipt needs Store Manager.").format(
						pending, row.item_code
					)
				)
			if strict and not is_store_manager():
				frappe.throw(_("Over-receipt of {0} needs a Store Manager.").format(row.item_code))
		if (row.get("custom_mismatch_type") == "increased") and strict and not is_store_manager():
			frappe.throw(_("Mismatch type Increased is a Store Manager exception."))


def _split_damage_lines(doc):
	additions = []
	for row in doc.items:
		if row.get("custom_is_reject_line"):
			continue
		damaged = flt(row.get("custom_damaged_qty"))
		if damaged <= DEFAULT_EPSILON:
			continue
		additions.append((row, damaged))

	if not additions:
		return
	get_rejected_warehouse()
	for source, damaged in additions:
		already = any(
			r.get("custom_is_reject_line")
			and r.item_code == source.item_code
			and abs(flt(r.qty) - damaged) <= DEFAULT_EPSILON
			for r in doc.items
		)
		if already:
			continue
		rate = flt(source.rate)
		base_rate = flt(source.base_rate) or rate
		factor = flt(source.conversion_factor) or 1
		data = {}
		for df in frappe.get_meta("Purchase Receipt Item").fields:
			if df.fieldtype in ("Section Break", "Column Break", "Tab Break"):
				continue
			value = source.get(df.fieldname)
			if value is not None:
				data[df.fieldname] = value
		data.update(
			{
				"qty": damaged,
				"stock_qty": damaged * factor,
				"received_qty": damaged,
				"rejected_qty": 0,
				"billed_amt": 0,
				"rate": rate,
				"base_rate": base_rate,
				"amount": damaged * rate,
				"base_amount": damaged * base_rate,
				"net_rate": flt(source.net_rate) or rate,
				"base_net_rate": flt(source.base_net_rate) or base_rate,
				"net_amount": damaged * (flt(source.net_rate) or rate),
				"base_net_amount": damaged * (flt(source.base_net_rate) or base_rate),
				"purchase_order": None,
				"purchase_order_item": None,
				"batch_no": None,
				"serial_and_batch_bundle": None,
				"rejected_serial_and_batch_bundle": None,
				"quality_inspection": None,
				"custom_lot_id": None,
				"custom_ordered_qty": 0,
				"custom_short_qty": 0,
				"custom_excess_qty": 0,
				"custom_damaged_qty": damaged,
				"custom_mismatch_type": "damaged",
				"custom_mismatch_reason": source.get("custom_mismatch_reason") or "Inbound damage",
				"custom_is_reject_line": 1,
				"custom_qc_required": 0,
			}
		)
		doc.append("items", data)


def _filter_supplier_items(doc):
	settings = get_settings()
	if not settings.enable_strict_supplier_item_mapping or not doc.supplier:
		return
	if doc.get("custom_show_all_items"):
		return
	mappings = frappe.get_all(
		"Item Supplier",
		filters={"supplier": doc.supplier, "custom_is_active": 1},
		pluck="parent",
	)
	if not mappings:
		return
	for row in doc.items:
		if row.item_code not in mappings:
			frappe.throw(
				_("Item {0} is not mapped to supplier {1}. Tick Show all items to override.").format(
					row.item_code, doc.supplier
				)
			)


def _item_needs_dates(item):
	return bool(
		cint(item.get("has_expiry_date"))
		or cint(item.get("custom_mfg_date_required"))
		or cint(item.get("custom_expiry_required"))
	)


def _validate_item_flags(row):
	"""Lot identity is captured on the GRN line. Dates only when the item has shelf life."""
	item = frappe.get_cached_doc("Item", row.item_code)
	need_dates = _item_needs_dates(item)
	if row.meta.get_field("custom_dates_required"):
		row.custom_dates_required = 1 if need_dates else 0
	if need_dates and not row.get("custom_mfg_date"):
		frappe.throw(_("Manufacture date is required for {0}.").format(row.item_code))
	if need_dates and not row.get("custom_expiry_date"):
		frappe.throw(_("Expiry date is required for {0}.").format(row.item_code))
	if row.get("custom_mfg_date") and row.get("custom_expiry_date"):
		if getdate(row.custom_expiry_date) < getdate(row.custom_mfg_date):
			frappe.throw(
				_("Expiry date cannot be before manufacture date for {0}.").format(row.item_code)
			)
	min_life = item.get("custom_min_shelf_life_days") or item.get("shelf_life_in_days")
	if min_life and row.get("custom_mfg_date"):
		frappe.msgprint(
			_("Check remaining shelf life for {0} (minimum {1} days).").format(row.item_code, min_life),
			alert=True,
		)


def _row_needs_lot(row):
	"""One GRN line = one lot. A damaged line gets its own lot, flagged rejected, in the Rejected warehouse."""
	if not row.item_code:
		return False
	item = frappe.get_cached_doc("Item", row.item_code)
	return bool(
		cint(item.get("custom_lot_required"))
		or cint(item.get("has_batch_no"))
		or cint(item.get("has_expiry_date"))
		or cint(item.get("custom_mfg_date_required"))
		or cint(item.get("custom_expiry_required"))
	)


def _lot_status_for_row(row):
	if row.get("custom_is_reject_line"):
		return "rejected"
	return "pending_putaway"


def _copy_gate_header(doc):
	"""Bring only the gate facts the GRN keeps. Vehicle, driver, and invoice number stay off it."""
	if not doc.get("custom_gate_entry"):
		return
	gate = frappe.db.get_value(
		"Gate Entry",
		doc.custom_gate_entry,
		["arrival_type", "supplier", "supplier_name", "material_request", "purchase_order", "notes"],
		as_dict=True,
	)
	if not gate:
		return
	if gate.arrival_type and not doc.get("custom_arrival_type"):
		doc.custom_arrival_type = gate.arrival_type
	if gate.supplier and not doc.supplier:
		doc.supplier = gate.supplier
	if gate.supplier_name and not doc.supplier_name:
		doc.supplier_name = gate.supplier_name
	if gate.material_request and doc.meta.has_field("custom_material_request") and not doc.get("custom_material_request"):
		doc.custom_material_request = gate.material_request
	if (
		gate.purchase_order
		and doc.meta.has_field("custom_purchase_order")
		and not doc.get("custom_purchase_order")
	):
		doc.custom_purchase_order = gate.purchase_order
	if gate.notes and doc.meta.has_field("custom_grn_note") and not doc.get("custom_grn_note"):
		doc.custom_grn_note = gate.notes


def _apply_purchase_order(doc):
	"""The header Purchase Order is the one the store sees. Item rows keep ERPNext's own link."""
	if not doc.meta.has_field("custom_purchase_order"):
		return
	line_orders = {
		row.purchase_order
		for row in doc.items or []
		if row.get("purchase_order") and not row.get("custom_is_reject_line")
	}
	if not doc.get("custom_purchase_order") and len(line_orders) == 1:
		doc.custom_purchase_order = next(iter(line_orders))
	po_name = doc.get("custom_purchase_order")
	if not po_name:
		return
	po = frappe.db.get_value(
		"Purchase Order",
		po_name,
		["supplier", "docstatus"],
		as_dict=True,
	)
	if not po:
		frappe.throw(_("Purchase Order {0} was not found.").format(po_name))
	if po.docstatus != 1:
		frappe.throw(_("Purchase Order {0} has to be submitted.").format(po_name))
	if doc.supplier and po.supplier and doc.supplier != po.supplier:
		frappe.throw(
			_("Purchase Order {0} belongs to {1}, not {2}.").format(
				po_name, po.supplier, doc.supplier
			)
		)
	po_rows = frappe.get_all(
		"Purchase Order Item",
		filters={"parent": po_name},
		fields=["name", "item_code", "qty"],
	)
	by_item = {}
	for po_row in po_rows:
		by_item.setdefault(po_row.item_code, []).append(po_row)
	used = {row.purchase_order_item for row in doc.items or [] if row.get("purchase_order_item")}
	for row in doc.items or []:
		if row.get("custom_is_reject_line") or not row.item_code:
			continue
		if row.purchase_order and row.purchase_order != po_name:
			continue
		row.purchase_order = po_name
		if row.purchase_order_item:
			continue
		candidates = [po_row for po_row in by_item.get(row.item_code, []) if po_row.name not in used]
		if len(candidates) != 1:
			continue
		row.purchase_order_item = candidates[0].name
		used.add(candidates[0].name)
		if doc.meta.has_field("custom_po_qty") or row.meta.get_field("custom_po_qty"):
			if not flt(row.custom_po_qty):
				row.custom_po_qty = candidates[0].qty


def _copy_gate_invoice_photos(doc):
	if doc.docstatus != 0 or not doc.get("custom_gate_entry"):
		return
	if not doc.meta.has_field("custom_invoice_images"):
		return
	existing = {row.image for row in (doc.get("custom_invoice_images") or []) if row.image}
	for row in frappe.get_all(
		"Gate Entry Photo",
		filters={"parent": doc.custom_gate_entry, "parentfield": "invoice_photo"},
		fields=["image"],
		order_by="idx asc",
	):
		if row.image and row.image not in existing:
			doc.append("custom_invoice_images", {"image": row.image, "source": "Gate Entry"})
			existing.add(row.image)


def _copy_gate_material_photos(doc):
	"""Copy every gate material photo onto the GRN. Receiving photos stay empty for unloading."""
	if doc.docstatus != 0 or not doc.get("custom_gate_entry"):
		return
	if not doc.meta.has_field("custom_material_images"):
		return
	existing = {row.image for row in (doc.get("custom_material_images") or []) if row.image}
	for row in frappe.get_all(
		"Gate Entry Photo",
		filters={"parent": doc.custom_gate_entry, "parentfield": "material_photo"},
		fields=["image"],
		order_by="idx asc",
	):
		if row.image and row.image not in existing:
			doc.append("custom_material_images", {"image": row.image})
			existing.add(row.image)


def _link_gate_quality_inspections(doc):
	"""After the GRN is submitted, point each accepted gate inspection at this receipt."""
	for row in doc.items or []:
		name = row.get("quality_inspection")
		if not name or row.get("custom_is_reject_line"):
			continue
		current = frappe.db.get_value(
			"Quality Inspection",
			name,
			["reference_type", "reference_name", "docstatus"],
			as_dict=True,
		)
		if not current or current.docstatus == 2:
			continue
		if current.reference_type == "Purchase Receipt" and current.reference_name == doc.name:
			continue
		frappe.db.set_value(
			"Quality Inspection",
			name,
			{
				"reference_type": "Purchase Receipt",
				"reference_name": doc.name,
				"child_row_reference": row.name,
			},
			update_modified=False,
		)


def _validate_receiving_images(doc):
	photos = [row for row in (doc.get("custom_receiving_images") or []) if row.get("image")]
	if photos:
		return
	frappe.throw(
		_(
			"Add the photos taken when the store checked the material after the gate entry. The GRN stays a draft without them."
		)
	)


def _validate_quality_inspections(doc):
	"""A QC item needs an Accepted inspection on the gate entry, or already on this GRN."""
	gate = doc.get("custom_gate_entry")
	for row in doc.items or []:
		if row.get("custom_is_reject_line") or not row.item_code or not _line_needs_qc(row):
			continue
		inspections = _quality_inspection_candidates(doc, row, gate)
		accepted = next((qi for qi in inspections if qi.docstatus == 1 and qi.status == "Accepted"), None)
		if accepted:
			row.quality_inspection = accepted.name
			continue

		rejected = next((qi for qi in inspections if qi.docstatus == 1 and qi.status == "Rejected"), None)
		if rejected:
			frappe.throw(
				_(
					"Quality Inspection {0} for {1} is Rejected. The item is not accepted for use, so this GRN stays a draft."
				).format(rejected.name, row.item_code),
				title=_("Quality Inspection rejected"),
			)

		draft = next((qi for qi in inspections if qi.docstatus == 0), None)
		if draft:
			where = _("gate entry {0}").format(gate) if gate else _("this GRN")
			frappe.throw(
				_(
					"{0} has Quality Inspection {1} on {2}, but it is not submitted as Accepted yet."
				).format(row.item_code, draft.name, where),
				title=_("Quality Inspection not accepted"),
			)

		if gate:
			frappe.throw(
				_(
					"{0} needs an Accepted Quality Inspection linked to gate entry {1} before this GRN can be submitted."
				).format(row.item_code, gate),
				title=_("Quality Inspection required"),
			)
		frappe.throw(
			_("{0} needs an Accepted Quality Inspection before this GRN can be submitted.").format(row.item_code),
			title=_("Quality Inspection required"),
		)


def _quality_inspection_candidates(doc, row, gate):
	rows = []
	if row.get("quality_inspection"):
		current = frappe.db.get_value(
			"Quality Inspection",
			row.quality_inspection,
			["name", "docstatus", "status", "modified"],
			as_dict=True,
		)
		if current:
			rows.append(current)
	rows.extend(
		frappe.get_all(
			"Quality Inspection",
			filters={
				"item_code": row.item_code,
				"reference_type": "Purchase Receipt",
				"reference_name": doc.name,
				"docstatus": ["<", 2],
			},
			fields=["name", "docstatus", "status", "modified"],
		)
	)
	if gate and frappe.get_meta("Quality Inspection").has_field("custom_gate_entry"):
		rows.extend(
			frappe.get_all(
				"Quality Inspection",
				filters={
					"item_code": row.item_code,
					"custom_gate_entry": gate,
					"docstatus": ["<", 2],
				},
				fields=["name", "docstatus", "status", "modified"],
			)
		)
	seen = set()
	unique = []
	for qi in rows:
		if not qi or qi.name in seen or qi.docstatus == 2:
			continue
		seen.add(qi.name)
		unique.append(qi)
	unique.sort(key=lambda qi: str(qi.modified or ""), reverse=True)
	return unique


def _line_needs_qc(row):
	if row.get("custom_qc_required"):
		return True
	return bool(frappe.db.get_value("Item", row.item_code, "custom_qc_required"))


def _ensure_lot_for_row(doc, row):
	create_lot_batch(
		row.item_code,
		lot_id=row.custom_lot_id,
		values={
			"manufacturing_date": row.get("custom_mfg_date"),
			"expiry_date": row.get("custom_expiry_date"),
			"supplier": doc.supplier,
			"custom_supplier_batch": row.get("custom_supplier_batch"),
			"custom_gate_entry": doc.get("custom_gate_entry"),
			"custom_grn": doc.name,
			"custom_invoice_number": _invoice_number(doc),
			"custom_invoice_date": _invoice_date(doc),
			"custom_lot_status": _lot_status_for_row(row),
			"custom_hold_reason": row.get("custom_mismatch_reason") if row.get("custom_is_reject_line") else None,
			"reference_doctype": "Purchase Receipt",
			"reference_name": doc.name,
		},
	)


def _create_inbound_damage_reports(doc):
	used = set()
	for row in doc.items:
		if row.get("custom_is_reject_line"):
			continue
		damaged = flt(row.get("custom_damaged_qty"))
		if damaged <= DEFAULT_EPSILON:
			continue
		lot_id = _rejected_lot_for(doc, row, damaged, used) or row.custom_lot_id
		if not lot_id:
			continue
		create_damage_report(
			source="inbound",
			lot_id=lot_id,
			item_code=row.item_code,
			quantity=damaged,
			grn=doc.name,
			gate_entry=doc.get("custom_gate_entry"),
			description=row.get("custom_mismatch_reason") or "Inbound damaged quantity",
		)


def _rejected_lot_for(doc, source, damaged, used):
	for row in doc.items:
		if not row.get("custom_is_reject_line") or row.name in used:
			continue
		if row.item_code != source.item_code or abs(flt(row.qty) - damaged) > DEFAULT_EPSILON:
			continue
		used.add(row.name)
		return row.custom_lot_id
	return None


def _ensure_debit_note(doc):
	lines = []
	for row in doc.items:
		if row.get("custom_is_reject_line"):
			continue
		short = flt(row.get("custom_short_qty"))
		rejected = flt(row.get("custom_damaged_qty"))
		if short <= DEFAULT_EPSILON and rejected <= DEFAULT_EPSILON:
			continue
		lines.append(
			{
				"item_code": row.item_code,
				"item_name": row.item_name,
				"qty": rejected,
				"short_qty": short,
				"rejected_qty": rejected,
				"rate": flt(row.rate),
				"amount": (short + rejected) * flt(row.rate),
			}
		)
	if not lines:
		return
	if frappe.db.exists("Purchase Return Request", {"grn": doc.name, "docstatus": 0}):
		return
	frappe.get_doc(
		{
			"doctype": "Purchase Return Request",
			"supplier": doc.supplier,
			"grn": doc.name,
			"gate_entry": doc.get("custom_gate_entry"),
			"posting_date": doc.posting_date,
			"note": doc.get("custom_grn_note"),
			"items": lines,
		}
	).insert(ignore_permissions=True)


def _close_gate(doc):
	gate = doc.get("custom_gate_entry")
	if not gate:
		return
	frappe.db.set_value("Gate Entry", gate, "status", "CLOSED")


def _reopen_gate(doc):
	gate = doc.get("custom_gate_entry")
	if not gate:
		return
	other = frappe.db.exists(
		"Purchase Receipt",
		{"custom_gate_entry": gate, "docstatus": 1, "name": ["!=", doc.name], "is_return": 0},
	)
	if not other and not frappe.db.get_value("Gate Entry", gate, "close_reason"):
		frappe.db.set_value("Gate Entry", gate, "status", "OPEN")


def _show_gst_rate_on_tax_row(doc):
	"""Show the item's GST percent on the tax row. The amount still comes from the item tax category."""
	maps = []
	for row in doc.items or []:
		if row.get("custom_is_reject_line"):
			continue
		raw = row.get("item_tax_rate") or {}
		if isinstance(raw, str):
			raw = frappe.parse_json(raw) or {}
		if raw:
			maps.append(raw)
	if not maps:
		return
	for tax in doc.taxes or []:
		if not tax.account_head or tax.charge_type == "Actual" or flt(tax.rate):
			continue
		rates = {
			flt(item_tax.get(tax.account_head))
			for item_tax in maps
			if tax.account_head in item_tax
		}
		if len(rates) != 1:
			continue
		rate = next(iter(rates))
		if rate:
			tax.rate = rate


def _apply_charges(doc):
	from k95_store.inbound.charges import create_landed_cost_if_needed

	create_landed_cost_if_needed(doc)


def correct_submitted_grn_tax(name):
	"""Write the missing GST onto a submitted GRN without reposting stock.

	Cancel is not used. Quantity, rate, warehouse, batch, stock ledger, putaway,
	and the gate stay as they are. GST is a Total charge, so it is not added to
	the stock value.
	"""
	doc = frappe.get_doc("Purchase Receipt", name)
	if doc.docstatus != 1:
		frappe.throw(_("Tax on a draft GRN is applied when the draft is saved."))
	if frappe.db.exists("Purchase Invoice Item", {"purchase_receipt": name, "docstatus": ("!=", 2)}):
		frappe.throw(_("This GRN is already on a purchase invoice. Leave its tax as posted."))

	frozen = {
		row.name: (
			flt(row.qty),
			flt(row.rate),
			flt(row.valuation_rate),
			row.warehouse,
			row.batch_no,
			row.serial_and_batch_bundle,
		)
		for row in doc.items
	}
	doc.docstatus = 0
	_apply_purchase_tax(doc)
	from erpnext.controllers.taxes_and_totals import calculate_taxes_and_totals
	from india_compliance.gst_india.overrides.transaction import (
		ItemGSTDetails,
		ItemGSTTreatment,
		set_gst_breakup,
		set_gst_tax_type,
	)

	calculate_taxes_and_totals(doc)
	set_gst_tax_type(doc)
	ItemGSTDetails().update(doc)
	ItemGSTTreatment().set(doc)
	set_gst_breakup(doc)
	doc.update_valuation_rate()
	doc.set_total_in_words()
	_show_gst_rate_on_tax_row(doc)
	doc.docstatus = 1
	_apply_grn_summary(doc)

	for row in doc.items:
		qty, rate, valuation, warehouse, batch_no, bundle = frozen[row.name]
		if (
			flt(row.qty) != qty
			or flt(row.rate) != rate
			or flt(row.valuation_rate) != valuation
			or row.warehouse != warehouse
			or row.batch_no != batch_no
			or row.serial_and_batch_bundle != bundle
		):
			frappe.throw(_("Tax correction would change stock on {0}. It was not saved.").format(row.item_code))

	_write_submitted_tax(doc)
	return {
		"name": doc.name,
		"total": doc.net_total,
		"tax": doc.total_taxes_and_charges,
		"grand_total": doc.grand_total,
		"rounded_total": doc.rounded_total,
		"gst_treatment": doc.items[0].gst_treatment if doc.items else None,
	}


def _write_submitted_tax(doc):
	frappe.db.delete(
		"Purchase Taxes and Charges",
		{"parent": doc.name, "parenttype": "Purchase Receipt", "parentfield": "taxes"},
	)
	meta = frappe.get_meta("Purchase Taxes and Charges")
	fieldnames = {df.fieldname for df in meta.fields}
	for tax in doc.taxes:
		child = frappe.new_doc("Purchase Taxes and Charges")
		values = {key: value for key, value in tax.as_dict().items() if key in fieldnames and value is not None}
		child.update(values)
		child.parent = doc.name
		child.parenttype = "Purchase Receipt"
		child.parentfield = "taxes"
		child.docstatus = 1
		child.idx = tax.idx
		child.db_insert()

	item_fields = (
		"item_tax_template",
		"item_tax_rate",
		"gst_treatment",
		"igst_rate",
		"igst_amount",
		"cgst_rate",
		"cgst_amount",
		"sgst_rate",
		"sgst_amount",
		"cess_rate",
		"cess_amount",
		"cess_non_advol_rate",
		"cess_non_advol_amount",
		"taxable_value",
	)
	for row in doc.items:
		frappe.db.set_value(
			"Purchase Receipt Item",
			row.name,
			{field: row.get(field) for field in item_fields},
			update_modified=False,
		)

	header_fields = (
		"taxes_and_charges",
		"base_taxes_and_charges_added",
		"base_taxes_and_charges_deducted",
		"base_total_taxes_and_charges",
		"taxes_and_charges_added",
		"taxes_and_charges_deducted",
		"total_taxes_and_charges",
		"base_grand_total",
		"base_rounding_adjustment",
		"base_rounded_total",
		"base_in_words",
		"grand_total",
		"rounding_adjustment",
		"rounded_total",
		"in_words",
		"gst_breakup_table",
		"custom_taxable_total",
		"custom_gst_total",
		"custom_grn_value",
		"custom_value_difference",
		"custom_value_flag",
	)
	header = {
		field: doc.get(field)
		for field in header_fields
		if frappe.db.has_column("Purchase Receipt", field)
	}
	frappe.db.set_value("Purchase Receipt", doc.name, header, update_modified=True)
	frappe.clear_document_cache("Purchase Receipt", doc.name)
