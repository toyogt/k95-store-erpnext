"""Post stock from a Store document. No Stock Entry is created.

The stock ledger voucher is the store document itself. Version-specific batch
bundle details stay in this file so the screens work on ERPNext 15 and 16.
"""

import frappe
from frappe import _
from frappe.utils import flt, get_datetime, nowdate, nowtime

from k95_store.stock.utils import get_company


def erpnext_major():
	from erpnext import __version__

	return int(str(__version__).split(".", 1)[0])


def qty_precision():
	return frappe.get_precision("Stock Ledger Entry", "actual_qty") or 3


def stock_qty(item_code, qty, uom=None):
	"""Convert a recipe or document quantity into the item stock UOM."""
	precision = qty_precision()
	qty = flt(qty, precision)
	if not item_code or not qty:
		return qty
	stock_uom = frappe.get_cached_value("Item", item_code, "stock_uom")
	if not uom or uom == stock_uom:
		return qty
	from erpnext.stock.get_item_details import get_conversion_factor

	factor = flt(get_conversion_factor(item_code, uom).get("conversion_factor"))
	if not factor:
		frappe.throw(_("Set a UOM conversion from {0} to {1} on item {2}.").format(uom, stock_uom, item_code))
	return flt(qty * factor, precision)


def post_lines(doc, lines):
	"""Post inward, outward, or transfer lines for a submitted store document.

	Each line is a dict: item_code, qty, batch_no, warehouse or s_warehouse and
	t_warehouse, optional incoming_rate, optional uom, optional detail_name.
	"""
	if doc.meta.is_submittable and doc.docstatus != 1:
		frappe.throw(_("Submit {0} before posting stock.").format(doc.name))
	entries = []
	for line in lines:
		line = frappe._dict(line)
		qty = stock_qty(line.item_code, line.qty, line.uom)
		if not qty:
			continue
		detail = line.detail_name or frappe.generate_hash(length=10)
		if line.s_warehouse and line.t_warehouse:
			rate = flt(line.incoming_rate) or _outgoing_rate(doc, line, qty)
			inward_detail = _stamp_valuation_rate(doc, line.detail_name, rate) or (detail + "-in")
			entries.append(_sle(doc, line, line.s_warehouse, -qty, 0, detail + "-out"))
			entries.append(_sle(doc, line, line.t_warehouse, qty, rate, inward_detail))
		elif line.s_warehouse:
			entries.append(_sle(doc, line, line.s_warehouse, -qty, 0, detail))
		elif line.warehouse or line.t_warehouse:
			warehouse = line.warehouse or line.t_warehouse
			rate = flt(line.incoming_rate)
			entries.append(_sle(doc, line, warehouse, qty, rate, detail))
		else:
			frappe.throw(_("A warehouse is required to post {0}.").format(line.item_code))
	if not entries:
		frappe.throw(_("Nothing to post for {0}.").format(doc.name))
	# Create draft Serial and Batch Bundles first. Submitting them before the SLE
	# exists fails ERPNext validate_voucher_detail_no ("bundle not linked to …").
	draft_bundles = []
	for entry in entries:
		bundle_name = _bundle(doc, entry, submit=False)
		entry["serial_and_batch_bundle"] = bundle_name
		if bundle_name:
			# The bundle owns the batch. Leaving batch_no on the ledger row as well
			# makes batch qty count the same move twice.
			entry["batch_no"] = None
			draft_bundles.append(bundle_name)
	from erpnext.stock.stock_ledger import make_sl_entries

	make_sl_entries(entries)
	for bundle_name in draft_bundles:
		bundle = frappe.get_doc("Serial and Batch Bundle", bundle_name)
		if bundle.docstatus == 0:
			bundle.flags.ignore_voucher_validation = True
			bundle.submit()
	_update_batch_qty(doc)
	return entries


def cancel_lines(doc):
	rows = frappe.get_all(
		"Stock Ledger Entry",
		filters={"voucher_type": doc.doctype, "voucher_no": doc.name, "is_cancelled": 0},
		fields=["*"],
	)
	if not rows:
		return 0
	entries = []
	for row in rows:
		entry = frappe._dict(row)
		entry["is_cancelled"] = 1
		entry["name"] = None
		entries.append(entry)
	from erpnext.stock.stock_ledger import make_sl_entries

	make_sl_entries(entries)
	_update_batch_qty(doc, cancelled=True)
	return len(entries)


def _sle(doc, line, warehouse, actual_qty, incoming_rate, detail):
	posting_date = doc.get("posting_date") or nowdate()
	posting_time = doc.get("posting_time") or nowtime()
	company = get_company()
	from erpnext.accounts.utils import get_fiscal_year

	entry = frappe._dict(
		{
			"item_code": line.item_code,
			"warehouse": warehouse,
			"batch_no": line.batch_no,
			"posting_date": posting_date,
			"posting_time": posting_time,
			"fiscal_year": get_fiscal_year(posting_date, company=company)[0],
			"voucher_type": doc.doctype,
			"voucher_no": doc.name,
			"voucher_detail_no": detail,
			"actual_qty": actual_qty,
			"incoming_rate": incoming_rate if actual_qty > 0 else 0,
			"company": company,
			"stock_uom": frappe.get_cached_value("Item", line.item_code, "stock_uom"),
			"is_cancelled": 0,
		}
	)
	if erpnext_major() >= 16:
		entry["posting_datetime"] = get_datetime(f"{posting_date} {posting_time}")
	return entry


def _stamp_valuation_rate(doc, detail_name, rate):
	"""Store the move cost on the voucher line so ERPNext can value the inward batch.

	ERPNext reads valuation_rate from the child row named by voucher_detail_no.
	The putaway line is that row. A synthetic detail id has no column to read.
	"""
	child = "{0} Item".format(doc.doctype)
	if not detail_name or not frappe.db.exists("DocType", child):
		return None
	if not frappe.get_meta(child).has_field("valuation_rate"):
		return None
	if not frappe.db.exists(child, detail_name):
		return None
	frappe.db.set_value(child, detail_name, "valuation_rate", rate, update_modified=False)
	return detail_name


def _outgoing_rate(doc, line, qty):
	from erpnext.stock.utils import get_incoming_rate

	args = frappe._dict(
		{
			"item_code": line.item_code,
			"warehouse": line.s_warehouse,
			"posting_date": doc.get("posting_date") or nowdate(),
			"posting_time": doc.get("posting_time") or nowtime(),
			"qty": -qty,
			"voucher_type": doc.doctype,
			"voucher_no": doc.name,
			"company": get_company(),
			"batch_no": line.batch_no,
		}
	)
	return flt(get_incoming_rate(args))


def _bundle(doc, entry, submit=True):
	if not entry.batch_no:
		return None
	qty = abs(flt(entry.actual_qty))
	direction = "Outward" if flt(entry.actual_qty) < 0 else "Inward"
	from erpnext.stock.serial_batch_bundle import SerialBatchCreation

	bundle = SerialBatchCreation(
		{
			"item_code": entry.item_code,
			"warehouse": entry.warehouse,
			"voucher_type": doc.doctype,
			"voucher_no": doc.name,
			"voucher_detail_no": entry.voucher_detail_no,
			"posting_date": entry.posting_date,
			"posting_time": entry.posting_time,
			"qty": qty,
			"actual_qty": qty,
			"type_of_transaction": direction,
			"company": entry.company,
			"batches": {entry.batch_no: qty},
			"do_not_submit": not submit,
		}
	).make_serial_and_batch_bundle(batch_nos={entry.batch_no: qty})
	return bundle.get("name") if bundle else None


def _update_batch_qty(doc, cancelled=False):
	from erpnext.stock.serial_batch_bundle import update_batch_qty

	update_batch_qty(doc.doctype, doc.name, 2 if cancelled else 1)
