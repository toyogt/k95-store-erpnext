import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime
from erpnext.stock.doctype.quality_inspection.quality_inspection import QualityInspection

from k95_store.constants import QC_PENDING_STATUSES


def pass_lot(batch_no, notes=None):
	batch = frappe.get_doc("Batch", batch_no)
	if batch.custom_lot_status not in QC_PENDING_STATUSES:
		frappe.throw(_("Lot {0} is {1}, not pending QC.").format(batch_no, batch.custom_lot_status))
	batch.db_set(
		{
			"custom_lot_status": "pending_putaway",
			"custom_hold_reason": notes or "",
		}
	)
	return {"lot_id": batch_no, "status": "pending_putaway"}


def fail_lot(batch_no, reason=None):
	if not (reason or "").strip():
		frappe.throw(_("QC fail reason is required."))
	batch = frappe.get_doc("Batch", batch_no)
	if batch.custom_lot_status not in QC_PENDING_STATUSES and batch.custom_lot_status != "pending_putaway":
		frappe.throw(_("Lot {0} cannot be failed from status {1}.").format(batch_no, batch.custom_lot_status))

	from erpnext.stock.doctype.batch.batch import get_batch_qty

	qty_rows = get_batch_qty(batch_no) or []
	if isinstance(qty_rows, (int, float)):
		qty = flt(qty_rows)
	else:
		qty = sum(flt(row.get("qty")) for row in qty_rows)

	batch.db_set({"custom_lot_status": "rejected", "custom_hold_reason": reason})
	report = create_damage_report(
		source="qc_fail",
		lot_id=batch_no,
		item_code=batch.item,
		quantity=qty,
		grn=batch.custom_grn,
		gate_entry=batch.get("custom_gate_entry"),
		description=reason,
	)
	return {
		"lot_id": batch_no,
		"status": "rejected",
		"damage_report": report.name if report else None,
	}


def link_quality_inspection(doc, method=None):
	if not doc.meta.has_field("custom_gate_entry") or doc.get("custom_gate_entry"):
		return
	gate = None
	if doc.reference_type == "Purchase Receipt" and doc.reference_name:
		gate = frappe.db.get_value("Purchase Receipt", doc.reference_name, "custom_gate_entry")
	if not gate and doc.get("batch_no"):
		gate = frappe.db.get_value("Batch", doc.batch_no, "custom_gate_entry")
	if gate:
		doc.custom_gate_entry = gate


def on_submit_quality_inspection(doc, method=None):
	"""Keep the GRN line linked, and tell the store when QC has accepted the item."""
	if doc.reference_type != "Purchase Receipt" or not doc.reference_name:
		return
	_link_qi_to_receipt_row(doc)
	if doc.status == "Accepted":
		frappe.msgprint(
			_("Quality Inspection accepted for {0}. The GRN can be submitted after receiving photos are added.").format(
				doc.item_code
			),
			indicator="green",
			alert=True,
		)


@frappe.whitelist()
def create_quality_inspections_for_grn(purchase_receipt):
	"""Create one Incoming QI per QC item that still needs one, and link it on the GRN line."""
	frappe.has_permission("Purchase Receipt", "write", doc=purchase_receipt, throw=True)
	frappe.has_permission("Quality Inspection", "create", throw=True)
	pr = frappe.get_doc("Purchase Receipt", purchase_receipt)
	if pr.docstatus != 0:
		frappe.throw(_("Quality Inspection can be created only on a draft GRN."))
	if pr.is_return:
		frappe.throw(_("Return receipts do not use incoming Quality Inspection here."))

	created = []
	opened = []
	for row in pr.items:
		if row.get("custom_is_reject_line") or not row.item_code:
			continue
		if not _item_needs_qc(row.item_code):
			continue
		existing = _active_qi_for_row(pr.name, row)
		if existing:
			if not row.quality_inspection:
				frappe.db.set_value("Purchase Receipt Item", row.name, "quality_inspection", existing)
				row.quality_inspection = existing
			opened.append(existing)
			continue
		qi = _new_incoming_qi(pr, row)
		qi.insert(ignore_permissions=True)
		frappe.db.set_value("Purchase Receipt Item", row.name, "quality_inspection", qi.name)
		row.quality_inspection = qi.name
		created.append(qi.name)
		opened.append(qi.name)

	if not opened:
		frappe.throw(_("No QC-required item on this GRN needs a Quality Inspection."))

	frappe.db.commit()
	return {
		"created": created,
		"opened": opened,
		"message": (
			_("Created {0} Quality Inspection(s). Accept and submit each one before submitting the GRN.").format(
				len(created)
			)
			if created
			else _("Opening the existing Quality Inspection(s) for this GRN.")
		),
	}


def _item_needs_qc(item_code):
	flags = frappe.db.get_value(
		"Item",
		item_code,
		["custom_qc_required", "inspection_required_before_purchase"],
		as_dict=True,
	)
	if not flags:
		return False
	return bool(cint(flags.custom_qc_required) or cint(flags.inspection_required_before_purchase))


def _active_qi_for_row(purchase_receipt, row):
	if row.quality_inspection and frappe.db.get_value("Quality Inspection", row.quality_inspection, "docstatus") != 2:
		return row.quality_inspection
	filters = {
		"reference_type": "Purchase Receipt",
		"reference_name": purchase_receipt,
		"item_code": row.item_code,
		"docstatus": ["<", 2],
	}
	if row.name:
		by_row = frappe.get_all(
			"Quality Inspection",
			filters={**filters, "child_row_reference": row.name},
			pluck="name",
			order_by="modified desc",
			limit=1,
		)
		if by_row:
			return by_row[0]
	found = frappe.get_all(
		"Quality Inspection",
		filters=filters,
		pluck="name",
		order_by="modified desc",
		limit=1,
	)
	return found[0] if found else None


def _new_incoming_qi(pr, row):
	sample = flt(row.qty) or 1
	qi = frappe.get_doc(
		{
			"doctype": "Quality Inspection",
			"inspection_type": "Incoming",
			"status": "Accepted",
			# Manual so the officer can Accept/Reject without the template forcing Rejected
			# when Reading 1 is empty or a non-numeric value was typed in Value.
			"manual_inspection": 1,
			"inspected_by": frappe.session.user,
			"reference_type": "Purchase Receipt",
			"reference_name": pr.name,
			"child_row_reference": row.name,
			"item_code": row.item_code,
			"description": row.description or row.item_name,
			"sample_size": sample,
			"company": pr.company,
		}
	)
	if qi.meta.has_field("custom_gate_entry") and pr.get("custom_gate_entry"):
		qi.custom_gate_entry = pr.custom_gate_entry
	template = frappe.db.get_value("Item", row.item_code, "quality_inspection_template")
	if template:
		qi.quality_inspection_template = template
		qi.get_item_specification_details()
	return qi


def _link_qi_to_receipt_row(doc):
	if not doc.reference_name or not doc.item_code:
		return
	filters = {
		"parent": doc.reference_name,
		"item_code": doc.item_code,
		"docstatus": ["<", 2],
	}
	if doc.child_row_reference:
		filters["name"] = doc.child_row_reference
	row_name = frappe.db.get_value("Purchase Receipt Item", filters, "name")
	if row_name:
		frappe.db.set_value("Purchase Receipt Item", row_name, "quality_inspection", doc.name)


def create_damage_report(
	source, lot_id, item_code, quantity, description, grn=None, issue=None, photo=None, gate_entry=None
):
	if not gate_entry and lot_id:
		gate_entry = frappe.db.get_value("Batch", lot_id, "custom_gate_entry")
	if not gate_entry and grn:
		gate_entry = frappe.db.get_value("Purchase Receipt", grn, "custom_gate_entry")
	doc = frappe.get_doc(
		{
			"doctype": "Store Damage Report",
			"source": source,
			"lot_id": lot_id,
			"item_code": item_code,
			"quantity": quantity,
			"grn": grn,
			"gate_entry": gate_entry,
			"issue": issue,
			"description": description,
			"photo": photo,
			"reported_at": now_datetime(),
		}
	)
	doc.insert(ignore_permissions=True)
	return doc


@frappe.whitelist()
def create_quality_inspection_from_gate_entry(gate_entry, item_code):
	"""QC team starts the inspection at the gate, before any GRN draft exists.

	The QI carries the gate entry, supplier and invoice details; when the store
	creates the GRN from the same gate entry, the receipt picks this QI up.
	"""
	frappe.has_permission("Quality Inspection", "create", throw=True)
	gate = frappe.get_doc("Gate Entry", gate_entry)
	gate.check_permission("read")
	if gate.docstatus != 1:
		frappe.throw(_("Submit the gate entry before creating a Quality Inspection."))
	if gate.status == "CLOSED":
		frappe.throw(_("This gate entry is closed."))
	if not _item_needs_qc(item_code):
		frappe.throw(_("Item {0} is not marked QC Required.").format(item_code))

	existing = frappe.get_all(
		"Quality Inspection",
		filters={
			"custom_gate_entry": gate.name,
			"item_code": item_code,
			"docstatus": ["<", 2],
		},
		pluck="name",
		order_by="modified desc",
		limit=1,
	)
	if existing:
		return {"name": existing[0], "created": False}

	qi = frappe.get_doc(
		{
			"doctype": "Quality Inspection",
			"inspection_type": "Incoming",
			"manual_inspection": 1,
			"inspected_by": frappe.session.user,
			"item_code": item_code,
			"description": frappe.db.get_value("Item", item_code, "item_name") or item_code,
			"sample_size": 1,
			"company": frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company"),
		}
	)
	if qi.meta.has_field("custom_gate_entry"):
		qi.custom_gate_entry = gate.name
	if qi.meta.has_field("custom_supplier") and gate.supplier:
		qi.custom_supplier = gate.supplier
	if qi.meta.has_field("custom_invoice_number") and gate.get("invoice_number"):
		qi.custom_invoice_number = gate.invoice_number
	if qi.meta.has_field("custom_invoice_date") and gate.get("invoice_date"):
		qi.custom_invoice_date = gate.invoice_date
	qi.insert(ignore_permissions=True)
	frappe.db.commit()
	return {"name": qi.name, "created": True}


@frappe.whitelist()
def attach_gate_quality_inspections(doc, method=None):
	"""Pick up QIs the QC team started from the gate entry for items on this GRN."""
	if doc.doctype != "Purchase Receipt" or doc.is_return or not doc.get("custom_gate_entry"):
		return
	qis = frappe.get_all(
		"Quality Inspection",
		filters={
			"custom_gate_entry": doc.custom_gate_entry,
			"docstatus": ["<", 2],
			"reference_name": ["is", "not set"],
		},
		fields=["name", "item_code"],
	)
	if not qis:
		return
	by_item = {}
	for qi in qis:
		by_item.setdefault(qi.item_code, []).append(qi.name)
	changed = False
	for row in doc.items:
		if row.quality_inspection or not row.item_code:
			continue
		match = (by_item.get(row.item_code) or []).pop(0) if by_item.get(row.item_code) else None
		if not match:
			continue
		row.quality_inspection = match
		frappe.db.set_value(
			"Quality Inspection",
			match,
			{
				"reference_type": "Purchase Receipt",
				"reference_name": doc.name,
				"child_row_reference": row.name,
				"sample_size": flt(row.qty) or 1,
			},
		)
		changed = True
	if changed:
		frappe.msgprint(
			_("Linked Quality Inspection(s) started from gate entry {0}.").format(doc.custom_gate_entry),
			indicator="blue",
			alert=True,
		)


class K95QualityInspection(QualityInspection):
	"""A store QC item can have a Quality Inspection before the GRN is submitted."""

	def before_submit(self):
		super().before_submit()
		if not (self.reference_type and self.reference_name):
			frappe.throw(
				_(
					"Link this Quality Inspection to the GRN (Reference Type and Reference Name) before submitting. It stays linked to the gate entry for trace."
				),
				title=_("GRN reference required"),
			)

	def validate_inspection_required(self):
		if (
			self.item_code
			and self.reference_type in ("Purchase Receipt", "Purchase Invoice")
			and (
				frappe.db.get_value("Item", self.item_code, "custom_qc_required")
				or frappe.db.get_value("Item", self.item_code, "inspection_required_before_purchase")
			)
		):
			return
		super().validate_inspection_required()
