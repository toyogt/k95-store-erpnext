import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, nowdate

from k95_store.constants import DEFAULT_EPSILON


class PurchaseReturnRequest(Document):
	def validate(self):
		# Issued is the old status. A default Draft workflow state must not wipe it.
		if self.workflow_state and not (self.status == "Issued" and self.workflow_state == "Draft"):
			self.status = self.workflow_state
		elif not self.status:
			self.status = "Draft"
		total = 0
		for row in self.items:
			physical = flt(row.qty) or flt(row.rejected_qty)
			claim = flt(row.short_qty) + flt(row.rejected_qty)
			basis = claim if claim else physical
			row.amount = basis * flt(row.rate)
			total += flt(row.amount)
		self.total = total
		if not self.items:
			frappe.throw(_("Add at least one line."))

	def before_submit(self):
		if self.workflow_state != "Submitted":
			frappe.throw(_("Send this request for verification before submitting it."))
		if not (self.remarks or "").strip() and not (self.note or "").strip():
			frappe.throw(_("Remarks are required before this request can be submitted."))
		photos = [row for row in (self.photos or []) if row.image]
		if not photos:
			frappe.throw(_("Add a photo of the material being returned before submitting."))


@frappe.whitelist()
def make_purchase_return(name):
	"""Draft a Purchase Receipt return. This request does not move stock."""
	note = frappe.get_doc("Purchase Return Request", name)
	note.check_permission("read")
	if note.docstatus != 1:
		frappe.throw(_("Submit the Purchase Return Request before creating the purchase return."))
	roles = {"Accounts User", "Accounts Manager", "System Manager", "Administrator"}
	if not roles.intersection(set(frappe.get_roles())):
		frappe.throw(_("Only Accounts can create the purchase return."), frappe.PermissionError)
	frappe.has_permission("Purchase Receipt", "create", throw=True)

	existing = _existing_return(note)
	if existing:
		return {"name": existing, "created": 0, "short_qty_left_on_note": _has_short(note)}

	grn = frappe.get_doc("Purchase Receipt", note.grn)
	if grn.docstatus != 1:
		frappe.throw(_("Submit GRN {0} before returning stock against this request.").format(grn.name))
	if grn.is_return:
		frappe.throw(_("{0} is already a purchase return.").format(grn.name))

	lines = _return_lines(note, grn)
	if not lines:
		if _has_short(note):
			frappe.throw(
				_(
					"This request only has short quantity. That quantity was never received, so it stays on the request and cannot become a purchase return."
				),
				title=_("Nothing in stock to return"),
			)
		frappe.throw(_("This request has no quantity to return."), title=_("Nothing to return"))

	pr = frappe.new_doc("Purchase Receipt")
	pr.is_return = 1
	pr.company = grn.company
	pr.supplier = note.supplier or grn.supplier
	pr.return_against = grn.name
	pr.posting_date = nowdate()
	pr.set_warehouse = ""
	pr.ignore_pricing_rule = 1
	if pr.meta.has_field("custom_gate_entry"):
		pr.custom_gate_entry = note.gate_entry or grn.get("custom_gate_entry")
	pr.remarks = _("From Purchase Return Request {0}. Short quantity stays on the request and is not returned.").format(
		note.name
	)
	for line in lines:
		pr.append("items", line)
	pr.insert()
	_remember_return(note.name, pr.name)
	return {
		"name": pr.name,
		"created": 1,
		"short_qty_left_on_note": _has_short(note),
	}


def _has_short(note):
	return any(flt(row.short_qty) > DEFAULT_EPSILON for row in note.items)


def _existing_return(note):
	linked = note.get("purchase_return")
	if linked and frappe.db.get_value("Purchase Receipt", linked, "docstatus") != 2:
		return linked
	marker = f"From Purchase Return Request {note.name}."
	old_marker = f"From Store Debit Note {note.name}."
	found = frappe.get_all(
		"Purchase Receipt",
		filters={
			"return_against": note.grn,
			"is_return": 1,
			"docstatus": ["<", 2],
		},
		fields=["name", "remarks"],
	)
	for row in found:
		text = row.remarks or ""
		if marker in text or old_marker in text:
			return row.name
	return None


def _remember_return(note_name, purchase_return):
	frappe.db.set_value(
		"Purchase Return Request",
		note_name,
		"purchase_return",
		purchase_return,
		update_modified=False,
	)


def _return_qty(row):
	return flt(row.qty) or flt(row.rejected_qty)


def _return_lines(note, grn):
	used = set()
	lines = []
	for row in note.items:
		qty = _return_qty(row)
		if qty <= DEFAULT_EPSILON:
			continue
		source = _reject_source(grn, row.item_code, qty, used)
		if not source:
			source = _any_source(grn, row.item_code, used)
		if not source:
			frappe.throw(
				_("{0} has quantity {1} on the request, but GRN {2} has no matching line left to return.").format(
					row.item_code, qty, grn.name
				)
			)
		used.add(source.name)
		already = _already_returning(source.name)
		remaining = flt(source.qty) - already
		if qty - remaining > DEFAULT_EPSILON:
			frappe.throw(
				_("Only {0} of {1} is still available to return from {2}.").format(remaining, row.item_code, grn.name)
			)
		warehouse = row.warehouse or source.warehouse
		batch_no = row.batch_no or source.batch_no
		_assert_stock(row.item_code, batch_no, warehouse, qty)
		lines.append(
			{
				"item_code": row.item_code,
				"item_name": row.item_name or source.item_name,
				"qty": -abs(qty),
				"received_qty": -abs(qty),
				"rejected_qty": 0,
				"rate": flt(row.rate) or flt(source.rate),
				"uom": source.uom,
				"stock_uom": source.stock_uom,
				"conversion_factor": source.conversion_factor or 1,
				"warehouse": warehouse,
				"batch_no": batch_no,
				"use_serial_batch_fields": 1 if batch_no else 0,
				"purchase_receipt_item": source.name,
			}
		)
	return lines


def _reject_source(grn, item_code, qty, used):
	rows = [
		row
		for row in grn.items
		if row.get("custom_is_reject_line") and row.item_code == item_code and row.name not in used
	]
	if not rows:
		return None
	for row in rows:
		if flt(row.qty) + DEFAULT_EPSILON >= qty:
			return row
	return rows[0]


def _any_source(grn, item_code, used):
	for row in grn.items:
		if row.item_code == item_code and row.name not in used and not row.get("custom_is_reject_line"):
			return row
	return None


def _already_returning(purchase_receipt_item):
	row = frappe.db.sql(
		"""
		select sum(abs(pri.qty))
		from `tabPurchase Receipt Item` pri
		inner join `tabPurchase Receipt` pr on pr.name = pri.parent
		where pri.purchase_receipt_item = %s
			and pr.is_return = 1
			and pr.docstatus < 2
		""",
		purchase_receipt_item,
	)
	return flt(row[0][0] if row and row[0] else 0)


def _assert_stock(item_code, batch_no, warehouse, qty):
	if batch_no:
		from erpnext.stock.doctype.batch.batch import get_batch_qty

		on_hand = flt(get_batch_qty(batch_no, warehouse, item_code) or 0)
	else:
		on_hand = flt(
			frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "actual_qty") or 0
		)
	if on_hand + DEFAULT_EPSILON < qty:
		frappe.throw(
			_("Only {0} of {1} is in {2}. The purchase return needs that quantity in the warehouse.").format(
				on_hand, item_code, warehouse
			)
		)
