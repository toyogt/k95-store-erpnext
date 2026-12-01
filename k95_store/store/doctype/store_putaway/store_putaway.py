import frappe
from frappe.model.document import Document
from frappe.utils import getdate, now_datetime

from k95_store.inbound.putaway import get_pending, post_putaway


class StorePutaway(Document):
	def validate(self):
		if not self.grn:
			frappe.throw(frappe._("Select the GRN (Purchase Receipt)."))
		if not self.putaway_by:
			self.putaway_by = frappe.session.user
		if not self.putaway_at:
			self.putaway_at = now_datetime()
		_fill_lines(self)
		_apply_lot_dates(self)
		_link_gate_and_grn(self)

	def on_submit(self):
		post_putaway(self)
		self.db_set("status", "posted")

	def on_cancel(self):
		from k95_store.stock.lots import recompute_lot_status
		from k95_store.stock.posting import cancel_lines

		cancel_lines(self)
		for row in self.items:
			if row.lot_id:
				recompute_lot_status(row.lot_id)
		self.db_set("status", "draft")


def _fill_lines(doc):
	stores = set()
	for row in doc.items or []:
		if not row.location and doc.store:
			row.location = doc.store
		if row.store_location:
			loc = frappe.db.get_value(
				"Store Location",
				row.store_location,
				["warehouse", "location_code", "disabled"],
				as_dict=True,
			)
			if not loc:
				frappe.throw(frappe._("Store Location {0} not found.").format(row.store_location))
			if loc.disabled:
				frappe.throw(frappe._("Store Location {0} is disabled.").format(row.store_location))
			row.location_code = loc.location_code
			if loc.warehouse:
				row.location = loc.warehouse
		if row.location:
			stores.add(row.location)
		if row.lot_id and not row.item_code:
			row.item_code = frappe.db.get_value("Batch", row.lot_id, "item")
		if row.item_code and not row.item_name:
			row.item_name = frappe.db.get_value("Item", row.item_code, "item_name")
	if not doc.store and len(stores) == 1:
		doc.store = next(iter(stores))


def _apply_lot_dates(doc):
	"""MFG/Expiry on putaway lines are editable and write back to the Batch."""
	for row in doc.items or []:
		if not row.lot_id:
			continue
		if row.manufacturing_date and row.expiry_date:
			if getdate(row.expiry_date) < getdate(row.manufacturing_date):
				frappe.throw(
					frappe._("Expiry cannot be before manufacture date for lot {0}.").format(row.lot_id)
				)
		updates = {}
		current = frappe.db.get_value(
			"Batch",
			row.lot_id,
			["manufacturing_date", "expiry_date"],
			as_dict=True,
		) or {}
		if row.manufacturing_date and getdate(row.manufacturing_date) != (
			getdate(current.manufacturing_date) if current.manufacturing_date else None
		):
			updates["manufacturing_date"] = row.manufacturing_date
		if row.expiry_date and getdate(row.expiry_date) != (
			getdate(current.expiry_date) if current.expiry_date else None
		):
			updates["expiry_date"] = row.expiry_date
		if updates:
			frappe.db.set_value("Batch", row.lot_id, updates, update_modified=False)


def _link_gate_and_grn(doc):
	gates = set()
	grns = set()
	for row in doc.items or []:
		if not row.lot_id:
			continue
		gate, grn = frappe.db.get_value("Batch", row.lot_id, ["custom_gate_entry", "custom_grn"]) or (None, None)
		if gate:
			gates.add(gate)
		if grn:
			grns.add(grn)
	if not doc.gate_entry and len(gates) == 1:
		doc.gate_entry = next(iter(gates))
	if not doc.grn and len(grns) == 1:
		doc.grn = next(iter(grns))


@frappe.whitelist()
def pending_queue():
	return get_pending()
