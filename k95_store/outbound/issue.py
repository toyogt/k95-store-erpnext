import frappe
from frappe import _
from frappe.utils import flt, now_datetime

from k95_store.constants import FROZEN_LOT_STATUSES
from k95_store.stock.picker import get_reserved_qty, suggest_issue_allocations
from k95_store.stock.utils import epsilon, is_issuable_warehouse, qty_zero


def post_issue(doc):
	if not doc.items:
		frappe.throw(_("Add at least one issue line."))

	entries = []
	for row in doc.items:
		qty = flt(row.issued_quantity)
		if qty <= epsilon():
			if flt(row.get("leftover_quantity")) > epsilon():
				_consume_reservation(row)
				continue
			frappe.throw(_("Issued quantity must be greater than 0."))
		status = frappe.db.get_value("Batch", row.lot_id, "custom_lot_status")
		if status in FROZEN_LOT_STATUSES:
			frappe.throw(_("Lot {0} is {1} and cannot be issued.").format(row.lot_id, status))
		if not is_issuable_warehouse(row.location):
			frappe.throw(_("Location {0} is not issuable. Stock must be put away first.").format(row.location))
		reserved = get_reserved_qty(row.lot_id, row.location, ignore_reservation=row.get("reservation"))
		from erpnext.stock.doctype.batch.batch import get_batch_qty

		on_hand = flt(get_batch_qty(row.lot_id, row.location) or 0)
		available = on_hand - reserved
		if qty - available > epsilon():
			frappe.throw(
				_("Only {0} available for lot {1} at {2} after reservations.").format(
					available, row.lot_id, row.location
				)
			)
		row.item_code = row.item_code or frappe.db.get_value("Batch", row.lot_id, "item")
		row.location_code = frappe.db.get_value("Warehouse", row.location, "custom_location_code") or row.location
		entries.append(
			{
				"item_code": row.item_code,
				"qty": qty,
				"uom": row.get("uom"),
				"batch_no": row.lot_id,
				"s_warehouse": row.location,
				"detail_name": row.name,
			}
		)
		_consume_reservation(row)

	from k95_store.stock.lots import recompute_lot_status
	from k95_store.stock.posting import post_lines

	if entries:
		post_lines(doc, entries)
	elif not any(flt(row.get("leftover_quantity")) > epsilon() for row in doc.items):
		frappe.throw(_("Nothing to post for {0}.").format(doc.name))
	for row in doc.items:
		if row.lot_id:
			recompute_lot_status(row.lot_id)
	doc.issued_at = now_datetime()
	doc.issued_by = frappe.session.user
	doc.status = "confirmed"
	return doc


def _consume_reservation(row):
	if not row.get("reservation"):
		return
	taken = flt(row.issued_quantity) + flt(row.get("leftover_quantity"))
	if taken <= epsilon():
		return
	current = flt(frappe.db.get_value("Store Stock Reservation", row.reservation, "quantity"))
	left = current - taken
	if left <= epsilon():
		frappe.db.set_value(
			"Store Stock Reservation",
			row.reservation,
			{"status": "CONSUMED", "quantity": 0},
		)
	else:
		frappe.db.set_value("Store Stock Reservation", row.reservation, "quantity", left)


def restore_reservation(row):
	if not row.get("reservation"):
		return
	taken = flt(row.issued_quantity) + flt(row.get("leftover_quantity"))
	if taken <= epsilon():
		return
	current = flt(frappe.db.get_value("Store Stock Reservation", row.reservation, "quantity"))
	frappe.db.set_value(
		"Store Stock Reservation",
		row.reservation,
		{"status": "ACTIVE", "quantity": current + taken},
	)


def allocate_for_request(item_code, qty, warehouse=None):
	return suggest_issue_allocations(item_code, qty, warehouse=warehouse)


def create_reservations(reference_doctype, reference_name, allocations, request_line=None):
	docs = []
	for row in allocations:
		doc = frappe.get_doc(
			{
				"doctype": "Store Stock Reservation",
				"reference_doctype": reference_doctype,
				"reference_number": reference_name,
				"request_line_id": request_line,
				"item_code": row.item_code,
				"lot_id": row.lot_id,
				"location": row.warehouse,
				"location_code": frappe.db.get_value("Warehouse", row.warehouse, "custom_location_code"),
				"quantity": row.quantity,
				"status": "ACTIVE",
			}
		)
		doc.insert(ignore_permissions=True)
		docs.append(doc)
	return docs
