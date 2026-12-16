import frappe
from frappe import _
from frappe.utils import flt, now_datetime

from k95_store.stock.lots import create_lot_batch, next_opening_lot_id
from k95_store.stock.utils import epsilon, is_active_location


def post_opening(doc):
	if flt(doc.quantity) <= epsilon():
		frappe.throw(_("Opening quantity must be greater than 0."))
	if not is_active_location(doc.location):
		frappe.throw(_("Warehouse {0} is inactive.").format(doc.location))
	if flt(doc.unit_cost) <= 0:
		frappe.throw(_("Unit cost is required for opening stock."))
	apply_store_location(doc)
	if not doc.lot_id:
		if not doc.auto_create_lot:
			frappe.throw(_("Enter a lot, or turn on Auto Create Lot."))
		doc.lot_id = next_opening_lot_id(doc.item_code, doc.lot_source or "Item Name")
	lot_id = doc.lot_id
	create_lot_batch(
		doc.item_code,
		lot_id=lot_id,
		opening=True,
		values={
			"manufacturing_date": doc.mfg_date,
			"expiry_date": doc.expiry_date,
			"custom_supplier_batch": doc.batch_number,
			"custom_is_opening_lot": 1,
			"custom_lot_status": "putaway",
			"supplier": doc.supplier,
		},
	)
	from k95_store.stock.posting import post_lines

	post_lines(
		doc,
		[
			{
				"item_code": doc.item_code,
				"qty": doc.quantity,
				"batch_no": lot_id,
				"t_warehouse": doc.location,
				"incoming_rate": doc.unit_cost,
				"detail_name": doc.name,
			}
		],
	)
	doc.status = "posted"
	doc.posted_at = now_datetime()
	doc.entered_by = frappe.session.user
	return doc


def apply_store_location(doc):
	"""Warehouse posts the stock. Location is the bin under that warehouse."""
	if not doc.store_location:
		frappe.throw(_("Select the location under {0}.").format(doc.location or _("the warehouse")))
	bin_row = frappe.db.get_value(
		"Store Location",
		doc.store_location,
		["warehouse", "location_code", "disabled"],
		as_dict=True,
	)
	if not bin_row:
		frappe.throw(_("Location {0} was not found.").format(doc.store_location))
	if bin_row.disabled:
		frappe.throw(_("Location {0} is disabled.").format(doc.store_location))
	if bin_row.warehouse and doc.location and bin_row.warehouse != doc.location:
		frappe.throw(
			_("Location {0} belongs to {1}, not {2}.").format(
				doc.store_location, bin_row.warehouse, doc.location
			)
		)
	if bin_row.warehouse and not doc.location:
		doc.location = bin_row.warehouse
	doc.location_code = bin_row.location_code
