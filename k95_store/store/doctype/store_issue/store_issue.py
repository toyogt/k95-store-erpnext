import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from k95_store.outbound.issue import post_issue, restore_reservation
from k95_store.stock.picker import suggest_issue_allocations

MAX_ISSUE_PHOTOS = 40


class StoreIssue(Document):
	def validate(self):
		if len(self.get("photos") or []) > MAX_ISSUE_PHOTOS:
			frappe.throw(_("A pick can have up to {0} photos of the material issued.").format(MAX_ISSUE_PHOTOS))

	def before_submit(self):
		if self.reference_doctype == "Labelling Material Request":
			return
		if self.quality_status != "approved":
			frappe.throw(_("Quality has to approve this issue before stock is posted."))
		if not self.get("photos"):
			frappe.throw(_("Add a photo of the material issued before posting stock."))

	def on_submit(self):
		post_issue(self)
		self._consume_leftovers()
		self._sync_request(1)
		self.db_set(
			{
				"issued_at": self.issued_at,
				"issued_by": self.issued_by,
				"status": "confirmed",
			}
		)

	def on_cancel(self):
		from k95_store.stock.lots import recompute_lot_status
		from k95_store.stock.posting import cancel_lines

		self.ignore_linked_doctypes = (
			"Stock Ledger Entry",
			"Serial and Batch Bundle",
			"GL Entry",
		)
		cancel_lines(self)
		for row in self.items:
			if row.lot_id:
				recompute_lot_status(row.lot_id)
			restore_reservation(row)
		self._restore_leftovers()
		self._sync_request(-1)
		self.db_set("status", "cancelled")

	def send_to_quality(self):
		if self.docstatus != 0:
			frappe.throw(_("This issue is already submitted."))
		photos = self.get("photos") or []
		if not photos:
			frappe.throw(_("Add a photo of the material issued."))
		if len(photos) > MAX_ISSUE_PHOTOS:
			frappe.throw(_("A pick can have up to {0} photos.").format(MAX_ISSUE_PHOTOS))
		self.quality_status = "pending"
		self.status = "pending_quality"
		self.save()
		_set_request_quality(self, "PENDING")

	def approve_quality(self):
		frappe.only_for(("Quality Officer", "System Manager"))
		if self.docstatus != 0:
			frappe.throw(_("This issue is already submitted."))
		if self.quality_status != "pending":
			frappe.throw(_("Send the pick to quality first."))
		self.quality_status = "approved"
		self.status = "quality_approved"
		self.quality_by = frappe.session.user
		self.quality_at = now_datetime()
		self.save()
		_set_request_quality(self, "APPROVED")

	def reject_quality(self, reason):
		frappe.only_for(("Quality Officer", "System Manager"))
		if self.docstatus != 0:
			frappe.throw(_("This issue is already submitted."))
		if not (reason or "").strip():
			frappe.throw(_("A quality rejection needs a reason."))
		self.quality_status = "rejected"
		self.status = "quality_rejected"
		self.quality_remarks = reason.strip()
		self.quality_by = frappe.session.user
		self.quality_at = now_datetime()
		self.save()
		_set_request_quality(self, "Sent Back")

	def apply_leftovers(self):
		if self.docstatus != 0:
			frappe.throw(_("Leftover can be applied only before the issue is submitted."))
		from k95_store.store.doctype.plant_leftover_wip_stock.plant_leftover_wip_stock import open_leftover

		applied = 0
		for row in self.items:
			if row.leftover or flt(row.leftover_quantity):
				continue
			opens = open_leftover(row.item_code)
			if not opens:
				continue
			leftover = opens[0]
			take = min(flt(leftover.quantity), flt(row.issued_quantity))
			if take <= 0.0001:
				continue
			row.leftover = leftover.name
			row.leftover_quantity = take
			row.issued_quantity = flt(row.issued_quantity) - take
			applied += 1
		if not applied:
			frappe.msgprint(_("No open plant leftover matches this pick."))
		self.save()
		return applied

	def _consume_leftovers(self):
		for row in self.items:
			take = flt(row.leftover_quantity)
			if not row.leftover or take <= 0.0001:
				continue
			current = frappe.db.get_value(
				"Plant Leftover WIP Stock",
				row.leftover,
				["quantity", "status"],
				as_dict=True,
			)
			if not current or current.status != "open" or flt(current.quantity) + 0.0001 < take:
				frappe.throw(_("Plant leftover {0} is no longer available.").format(row.leftover))
			remaining = flt(current.quantity) - take
			frappe.db.set_value(
				"Plant Leftover WIP Stock",
				row.leftover,
				{
					"quantity": remaining,
					"status": "consumed" if remaining <= 0.0001 else "open",
					"store_issue": self.name,
				},
			)

	def _restore_leftovers(self):
		for row in self.items:
			take = flt(row.leftover_quantity)
			if not row.leftover or take <= 0.0001:
				continue
			current = flt(frappe.db.get_value("Plant Leftover WIP Stock", row.leftover, "quantity"))
			frappe.db.set_value(
				"Plant Leftover WIP Stock",
				row.leftover,
				{"quantity": current + take, "status": "open"},
			)

	def _sync_request(self, sign):
		if self.reference_doctype != "Production Issue Request" or not self.reference_number:
			return
		for row in self.items:
			line_name = None
			if row.reservation:
				line_name = frappe.db.get_value("Store Stock Reservation", row.reservation, "request_line_id")
			if not line_name:
				continue
			current = flt(frappe.db.get_value("Production Issue Request Item", line_name, "issued_quantity"))
			taken = flt(row.issued_quantity) + flt(row.leftover_quantity)
			frappe.db.set_value(
				"Production Issue Request Item",
				line_name,
				"issued_quantity",
				max(0, current + (sign * taken)),
			)
		request = frappe.get_doc("Production Issue Request", self.reference_number)
		full = True
		any_issued = False
		for row in request.items:
			issued = flt(row.issued_quantity)
			if issued > 0.0001:
				any_issued = True
			if issued + 0.0001 < flt(row.requested_quantity):
				full = False
		if sign < 0 and not any_issued:
			status = "picking"
		elif full and any_issued:
			status = "issued"
		elif any_issued:
			status = "partially_issued"
		else:
			status = request.status
		request.db_set("status", status)


def _set_request_quality(doc, quality_status):
	if doc.reference_doctype == "Production Issue Request" and doc.reference_number:
		frappe.db.set_value("Production Issue Request", doc.reference_number, "quality_status", quality_status)


@frappe.whitelist()
def suggest_allocations(item_code, qty, warehouse=None):
	return suggest_issue_allocations(item_code, qty, warehouse=warehouse)


@frappe.whitelist()
def suggest_all_fefo(name):
	"""Replace draft issue lines with FEFO then FIFO lot splits for every item."""
	doc = frappe.get_doc("Store Issue", name)
	if doc.docstatus != 0:
		frappe.throw(_("FEFO fill is only for draft issues."))

	# Preserve requested qty per item (merge duplicate item rows)
	needed = {}
	uoms = {}
	for row in doc.get("items") or []:
		if not row.item_code:
			continue
		qty = flt(row.requested_quantity or row.issued_quantity)
		needed[row.item_code] = needed.get(row.item_code, 0) + qty
		uoms[row.item_code] = row.uom or uoms.get(row.item_code)

	# If linked to a Production Issue Request with empty items, pull from request
	if not needed and doc.reference_doctype == "Production Issue Request" and doc.reference_number:
		for row in frappe.get_all(
			"Production Issue Request Item",
			filters={"parent": doc.reference_number},
			fields=["item_code", "uom", "requested_quantity", "issued_quantity"],
		):
			gap = flt(row.requested_quantity) - flt(row.issued_quantity)
			if gap <= 0.0001:
				continue
			needed[row.item_code] = needed.get(row.item_code, 0) + gap
			uoms[row.item_code] = row.uom or uoms.get(row.item_code)

	if not needed:
		frappe.throw(_("Add materials (or link a production request) before FEFO fill."))

	doc.set("items", [])
	filled = 0
	for item_code, qty in needed.items():
		for alloc in suggest_issue_allocations(item_code, qty, allow_short=True):
			doc.append(
				"items",
				{
					"item_code": alloc.item_code,
					"uom": uoms.get(item_code),
					"lot_id": alloc.lot_id,
					"location": alloc.warehouse,
					"location_code": alloc.get("location_code"),
					"requested_quantity": alloc.quantity,
					"issued_quantity": alloc.quantity,
				},
			)
			filled += 1
	if not filled:
		frappe.throw(_("No issuable stock found for FEFO/FIFO allocation."))
	doc.save()
	return doc


@frappe.whitelist()
def send_to_quality(name):
	frappe.only_for(("Store Manager", "Store User", "System Manager"))
	doc = frappe.get_doc("Store Issue", name)
	doc.send_to_quality()
	return doc


@frappe.whitelist()
def approve_quality(name):
	doc = frappe.get_doc("Store Issue", name)
	doc.approve_quality()
	return doc


@frappe.whitelist()
def reject_quality(name, reason):
	doc = frappe.get_doc("Store Issue", name)
	doc.reject_quality(reason)
	return doc


@frappe.whitelist()
def apply_leftovers(name):
	frappe.only_for(("Store Manager", "Store User", "System Manager"))
	doc = frappe.get_doc("Store Issue", name)
	doc.apply_leftovers()
	return doc


@frappe.whitelist()
def leftover_prompt(name):
	from k95_store.store.doctype.plant_leftover_wip_stock.plant_leftover_wip_stock import open_leftover

	doc = frappe.get_doc("Store Issue", name)
	rows = []
	seen = set()
	for item in doc.items:
		if not item.item_code or item.item_code in seen:
			continue
		seen.add(item.item_code)
		rows.extend(open_leftover(item.item_code))
	return rows
