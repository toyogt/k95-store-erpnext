import frappe
from frappe import _
from frappe.utils import flt

from k95_store.constants import PUTAWAY_LOCATION_TYPES
from k95_store.stock.lots import get_pending_putaway, is_opening_lot
from k95_store.stock.picker import pending_putaway_queue
from k95_store.stock.utils import (
	epsilon,
	get_location_type,
	get_receiving_warehouse,
	is_active_location,
)


def get_pending():
	return pending_putaway_queue()


def _enrich_lot_row(row):
	"""MFG and expiry come from the Batch, then from the GRN line that created it."""
	lot = row.get("lot_id")
	if not lot:
		return row
	dates = frappe.db.get_value(
		"Batch",
		lot,
		["manufacturing_date", "expiry_date", "custom_supplier_batch", "item"],
		as_dict=True,
	) or {}
	line = _grn_line_dates(row.get("grn"), lot, dates.get("item"))
	row["manufacturing_date"] = (
		dates.get("manufacturing_date") or line.get("custom_mfg_date") or row.get("manufacturing_date")
	)
	row["expiry_date"] = dates.get("expiry_date") or line.get("custom_expiry_date") or row.get("expiry_date")
	row["supplier_batch"] = dates.get("custom_supplier_batch") or row.get("supplier_batch")
	row["dates_required"] = _item_needs_dates(dates.get("item"))
	return row


def _grn_line_dates(grn, lot, item_code):
	if not grn:
		return {}
	line = frappe.db.get_value(
		"Purchase Receipt Item",
		{"parent": grn, "custom_lot_id": lot},
		["custom_mfg_date", "custom_expiry_date"],
		as_dict=True,
	)
	if line:
		return line
	line = frappe.db.get_value(
		"Purchase Receipt Item",
		{"parent": grn, "batch_no": lot},
		["custom_mfg_date", "custom_expiry_date"],
		as_dict=True,
	)
	if line:
		return line
	if not item_code:
		return {}
	return (
		frappe.db.get_value(
			"Purchase Receipt Item",
			{"parent": grn, "item_code": item_code, "custom_is_reject_line": 0},
			["custom_mfg_date", "custom_expiry_date"],
			as_dict=True,
		)
		or {}
	)


def _item_needs_dates(item_code):
	if not item_code:
		return 0
	item = frappe.db.get_value(
		"Item",
		item_code,
		["has_expiry_date", "custom_mfg_date_required", "custom_expiry_required"],
		as_dict=True,
	) or {}
	if item.get("has_expiry_date") or item.get("custom_mfg_date_required") or item.get("custom_expiry_required"):
		return 1
	return 0


@frappe.whitelist()
def lots_for_grn(grn):
	"""Pending putaway lots for one submitted Purchase Receipt."""
	if not grn:
		return []
	if not frappe.db.exists("Purchase Receipt", grn):
		frappe.throw(_("Purchase Receipt {0} not found.").format(grn))
	if frappe.db.get_value("Purchase Receipt", grn, "docstatus") != 1:
		frappe.throw(_("GRN {0} must be submitted before putaway.").format(grn))
	return [_enrich_lot_row(row) for row in pending_putaway_queue() if row.get("grn") == grn]


def pending_grns():
	"""Submitted GRNs that still have qty in Receiving waiting for putaway."""
	by_grn = {}
	for row in pending_putaway_queue():
		grn = row.get("grn")
		qty = flt(row.get("pending_putaway_qty"))
		if not grn or qty <= epsilon():
			continue
		entry = by_grn.setdefault(grn, {"grn": grn, "pending_qty": 0, "lots": 0})
		entry["pending_qty"] += qty
		entry["lots"] += 1
	return sorted(by_grn.values(), key=lambda r: r["grn"], reverse=True)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def grn_query(doctype, txt, searchfield, start, page_len, filters):
	"""Link search: only Purchase Receipts with unallocated putaway qty."""
	txt = (txt or "").lower()
	out = []
	for row in pending_grns():
		grn = row["grn"]
		supplier = frappe.db.get_value("Purchase Receipt", grn, "supplier_name") or ""
		if txt and txt not in grn.lower() and txt not in supplier.lower():
			continue
		out.append(
			[
				grn,
				supplier,
				_("{0} lot(s), {1} pending").format(row["lots"], flt(row["pending_qty"])),
			]
		)
	return out[int(start) : int(start) + int(page_len)]


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def lot_query_for_grn(doctype, txt, searchfield, start, page_len, filters):
	grn = (filters or {}).get("grn")
	lots = lots_for_grn(grn) if grn else []
	txt = (txt or "").lower()
	out = []
	for row in lots:
		lot = row.get("lot_id") or ""
		item = row.get("item_code") or ""
		if txt and txt not in lot.lower() and txt not in item.lower():
			continue
		out.append([lot, item, row.get("item_name") or ""])
	return out[start : start + page_len]


def post_putaway(doc):
	if not doc.get("grn"):
		frappe.throw(_("Select the GRN (Purchase Receipt) for this putaway."))
	receiving = get_receiving_warehouse()
	totals = {}
	entries = []
	for row in doc.items:
		qty = flt(row.quantity)
		if qty <= epsilon():
			frappe.throw(_("Putaway quantity must be greater than 0."))
		if not row.location and doc.get("store"):
			row.location = doc.store
		if not row.location:
			frappe.throw(_("Select the Store warehouse for {0}.").format(row.item_code or row.lot_id))
		if not row.get("store_location"):
			frappe.throw(
				_("Select the Store Location (bin) for {0}.").format(row.item_code or row.lot_id)
			)
		store_loc = frappe.db.get_value(
			"Store Location",
			row.store_location,
			["warehouse", "location_code", "location_type", "disabled"],
			as_dict=True,
		)
		if not store_loc:
			frappe.throw(_("Store Location {0} not found.").format(row.store_location))
		if store_loc.disabled:
			frappe.throw(_("Store Location {0} is disabled.").format(row.store_location))
		if store_loc.warehouse and store_loc.warehouse != row.location:
			frappe.throw(
				_("Store Location {0} belongs to warehouse {1}, not {2}.").format(
					row.store_location, store_loc.warehouse, row.location
				)
			)
		row.location_code = store_loc.location_code
		if not is_active_location(row.location):
			frappe.throw(_("Store {0} is inactive.").format(row.location))
		if is_opening_lot(row.lot_id):
			frappe.throw(_("Opening lot {0} is not on the GRN putaway queue.").format(row.lot_id))

		lot_grn = frappe.db.get_value("Batch", row.lot_id, "custom_grn")
		if lot_grn and lot_grn != doc.grn:
			frappe.throw(
				_("Lot {0} belongs to GRN {1}, not {2}.").format(row.lot_id, lot_grn, doc.grn)
			)

		item_code = frappe.db.get_value("Batch", row.lot_id, "item")
		if _item_needs_dates(item_code) and (not row.manufacturing_date or not row.expiry_date):
			frappe.throw(
				_(
					"Manufacture date and expiry are required for {0}. Enter them on the GRN. Putaway brings them onto this page."
				).format(item_code or row.lot_id)
			)

		status = frappe.db.get_value("Batch", row.lot_id, "custom_lot_status")
		allowed = PUTAWAY_LOCATION_TYPES.get(status)
		if not allowed:
			frappe.throw(_("Lot {0} is {1} and cannot be put away.").format(row.lot_id, status))
		# Prefer Store Location type; fall back to warehouse type for special WH.
		location_type = store_loc.location_type or get_location_type(row.location)
		if location_type not in allowed:
			frappe.throw(
				_(
					"Lot {0} is {1}. Put away only to a {2} location, not {3}."
				).format(row.lot_id, status, ", ".join(allowed), row.store_location)
			)

		pending = get_pending_putaway(row.lot_id)
		totals[row.lot_id] = totals.get(row.lot_id, 0) + qty
		if totals[row.lot_id] - pending > epsilon():
			frappe.throw(
				_(
					"Putaway qty {0} for lot {1} exceeds pending {2} in Receiving. "
					"Put the full qty into one store here; move to other places later with Store Transfer."
				).format(totals[row.lot_id], row.lot_id, pending)
			)
		row.item_code = item_code
		row.item_name = frappe.db.get_value("Item", item_code, "item_name")
		row.location_code = (row.location_code or "").strip()
		entries.append(
			{
				"item_code": item_code,
				"qty": qty,
				"batch_no": row.lot_id,
				"t_warehouse": row.location,
				"detail_name": row.name,
			}
		)

	if not entries:
		frappe.throw(_("Add at least one putaway line."))

	from k95_store.stock.posting import post_lines

	post_lines(
		doc,
		[
			{
				"item_code": row["item_code"],
				"qty": row["qty"],
				"batch_no": row["batch_no"],
				"s_warehouse": receiving,
				"t_warehouse": row["t_warehouse"],
				"detail_name": row.get("detail_name"),
			}
			for row in entries
		],
	)
	from k95_store.stock.lots import recompute_lot_status

	for row in doc.items:
		if row.lot_id:
			recompute_lot_status(row.lot_id)
	return doc
