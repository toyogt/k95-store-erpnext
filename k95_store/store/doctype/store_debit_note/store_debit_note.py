import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, nowdate

from k95_store.constants import DEFAULT_EPSILON


class StoreDebitNote(Document):
	def validate(self):
		total = 0
		for row in self.items:
			row.amount = (flt(row.short_qty) + flt(row.rejected_qty)) * flt(row.rate)
			total += flt(row.amount)
		self.total = total
		if not self.items:
			frappe.throw(_("Add at least one line."))


@frappe.whitelist()
def make_purchase_return(name):
	"""Draft a Purchase Receipt return from the rejected lines. The note itself does not move stock.

	Any user who can read this note and can create a Purchase Receipt can draft the return.
	"""
	note = frappe.get_doc("Store Debit Note", name)
	note.check_permission("read")
	frappe.has_permission("Purchase Receipt", "create", throw=True)

	existing = _existing_return(note)
	if existing:
		return {"name": existing, "created": 0, "short_qty_left_on_note": _has_short(note)}

	grn = frappe.get_doc("Purchase Receipt", note.grn)
	if grn.docstatus != 1:
		frappe.throw(_("Submit GRN {0} before returning stock against this note.").format(grn.name))
	if grn.is_return:
		frappe.throw(_("{0} is already a purchase return.").format(grn.name))

	lines = _return_lines(note, grn)
	if not lines:
		if _has_short(note):
			frappe.throw(
				_(
					"This note only has short quantity. That quantity was never received, so it stays on the note and cannot become a purchase return."
				),
				title=_("Nothing in stock to return"),
			)
		frappe.throw(_("This note has no rejected quantity to return."), title=_("Nothing to return"))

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
	pr.remarks = _("From Store Debit Note {0}. Short quantity stays on the note and is not returned.").format(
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
	linked = note.get("purchase_return") if note.meta.has_field("purchase_return") else None
	if not linked and frappe.db.has_column("Store Debit Note", "purchase_return"):
		linked = frappe.db.get_value("Store Debit Note", note.name, "purchase_return")
	if linked and frappe.db.get_value("Purchase Receipt", linked, "docstatus") != 2:
		return linked
	marker = f"From Store Debit Note {note.name}."
	found = frappe.get_all(
		"Purchase Receipt",
		filters={
			"return_against": note.grn,
			"is_return": 1,
			"docstatus": ["<", 2],
			"remarks": ["like", f"%{marker}%"],
		},
		pluck="name",
		limit=1,
	)
	return found[0] if found else None


def _remember_return(note_name, purchase_return):
	if frappe.db.has_column("Store Debit Note", "purchase_return"):
		frappe.db.set_value(
			"Store Debit Note",
			note_name,
			"purchase_return",
			purchase_return,
			update_modified=False,
		)


def _return_lines(note, grn):
	used = set()
	lines = []
	for row in note.items:
		qty = flt(row.rejected_qty)
		if qty <= DEFAULT_EPSILON:
			continue
		source = _reject_source(grn, row.item_code, qty, used)
		if not source:
			frappe.throw(
				_(
					"{0} has rejected quantity {1} on the note, but GRN {2} has no matching rejected line left to return."
				).format(row.item_code, qty, grn.name)
			)
		used.add(source.name)
		already = _already_returning(source.name)
		remaining = flt(source.qty) - already
		if qty - remaining > DEFAULT_EPSILON:
			frappe.throw(
				_("Only {0} of {1} is still available to return from {2}.").format(
					remaining, row.item_code, grn.name
				)
			)
		_assert_stock(row.item_code, source.batch_no, source.warehouse, qty)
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
				"warehouse": source.warehouse,
				"batch_no": source.batch_no,
				"use_serial_batch_fields": 1 if source.batch_no else 0,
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
			_(
				"Only {0} of {1} is in {2}. The purchase return needs the rejected quantity in that warehouse."
			).format(on_hand, item_code, warehouse)
		)
