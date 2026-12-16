import frappe
from frappe import _
from frappe.utils import flt


def get_purchase_receipt_dashboard(data=None):
	data = frappe._dict(data or {})
	fieldnames = data.setdefault("non_standard_fieldnames", {})
	fieldnames["Purchase Return Request"] = "grn"
	fieldnames["Store Putaway"] = "grn"
	internal = data.setdefault("internal_links", {})
	internal["Gate Entry"] = "custom_gate_entry"
	transactions = data.setdefault("transactions", [])
	for row in transactions:
		if row.get("label") in ("Reference", _("Reference")):
			if "Gate Entry" not in row["items"]:
				row["items"].append("Gate Entry")
			break
	else:
		transactions.append({"label": _("Reference"), "items": ["Gate Entry"]})
	transactions.append({"label": _("Store"), "items": ["Purchase Return Request", "Store Putaway"]})
	return data


@frappe.whitelist()
def open_gate_entries_without_grn():
	frappe.has_permission("Gate Entry", "read", throw=True)
	rows = frappe.db.sql(
		"""
		select ge.name
		from `tabGate Entry` ge
		where ge.status = 'OPEN'
			and ge.docstatus < 2
			and not exists (
				select 1
				from `tabPurchase Receipt` pr
				where pr.custom_gate_entry = ge.name
					and pr.docstatus < 2
					and ifnull(pr.is_return, 0) = 0
			)
		order by ge.arrived_at desc
		"""
	)
	return [row[0] for row in rows]


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def gate_entry_link_query(doctype, txt, searchfield, start, page_len, filters):
	"""OPEN gate entries that do not already have a draft or submitted GRN.

	The current Purchase Receipt keeps its own Gate Entry visible so the link
	does not disappear while editing.
	"""
	filters = filters or {}
	current = filters.get("exclude_receipt") or ""
	return frappe.db.sql(
		"""
		select ge.name, ge.vehicle_number, ge.supplier_name, ge.status, ge.arrival_type
		from `tabGate Entry` ge
		where ge.status = 'OPEN'
			and ge.docstatus < 2
			and ge.{key} like %(txt)s
			and (
				not exists (
					select 1
					from `tabPurchase Receipt` pr
					where pr.custom_gate_entry = ge.name
						and pr.docstatus < 2
						and ifnull(pr.is_return, 0) = 0
						and (%(current)s = '' or pr.name != %(current)s)
				)
			)
		order by ge.arrived_at desc
		limit %(start)s, %(page_len)s
		""".format(
			key=searchfield
		),
		{
			"txt": f"%{txt}%",
			"current": current,
			"start": start,
			"page_len": page_len,
		},
	)


@frappe.whitelist()
def make_purchase_receipt_from_gate_entry(gate_entry):
	frappe.has_permission("Gate Entry", "read", doc=gate_entry, throw=True)
	frappe.has_permission("Purchase Receipt", "create", throw=True)
	gate = frappe.get_doc("Gate Entry", gate_entry)
	existing = _existing_receipt(gate.name)
	if existing:
		pr = frappe.get_doc("Purchase Receipt", existing)
		_import_gate_attachments(pr, gate)
		return {"name": existing, "created": 0}
	if gate.status == "CLOSED":
		frappe.throw(_("This gate entry is closed. Receiving is finished."))
	if not gate.supplier:
		frappe.throw(_("Select a Supplier on the gate entry before creating the GRN."))
	pr = _new_receipt(gate)
	_copy_invoice_images(pr, gate)
	_copy_material_photos(pr, gate)
	for row in pr.items:
		if not row.custom_ordered_qty:
			row.custom_ordered_qty = row.qty
	if pr.items:
		pr.insert()
	else:
		pr.insert(ignore_mandatory=True)
	_attach_gate_files(pr, gate)
	return {"name": pr.name, "created": 1}


@frappe.whitelist()
def gate_entry_for_receipt(gate_entry):
	frappe.has_permission("Gate Entry", "read", doc=gate_entry, throw=True)
	if not (
		frappe.has_permission("Purchase Receipt", "create")
		or frappe.has_permission("Purchase Receipt", "write")
	):
		frappe.throw(_("Not permitted to update a GRN."), frappe.PermissionError)
	gate = frappe.get_doc("Gate Entry", gate_entry)
	items = _po_items(gate.purchase_order) if gate.purchase_order else []
	return {
		"gate_entry": gate.name,
		"supplier": gate.supplier,
		"supplier_name": gate.supplier_name,
		"arrival_type": gate.arrival_type,
		"po_number": gate.po_number or gate.purchase_order,
		"purchase_order": gate.purchase_order,
		"notes": gate.notes,
		"items": items,
		"images": [row.image for row in (gate.invoice_photo or []) if row.image],
	}


@frappe.whitelist()
def make_debit_note(purchase_receipt):
	frappe.has_permission("Purchase Receipt", "read", doc=purchase_receipt, throw=True)
	pr = frappe.get_doc("Purchase Receipt", purchase_receipt)
	existing = frappe.db.get_value("Purchase Return Request", {"grn": pr.name, "docstatus": 0}, "name")
	if existing:
		return {"name": existing, "created": 0}
	lines = []
	for row in pr.items:
		if row.get("custom_is_reject_line"):
			continue
		short = flt(row.get("custom_short_qty"))
		rejected = flt(row.get("custom_damaged_qty"))
		if short <= 0 and rejected <= 0:
			continue
		rate = flt(row.rate)
		lines.append(
			{
				"item_code": row.item_code,
				"item_name": row.item_name,
				"qty": rejected,
				"short_qty": short,
				"rejected_qty": rejected,
				"rate": rate,
				"amount": (short + rejected) * rate,
			}
		)
	if not lines:
		frappe.throw(
			_("There is no short or rejected quantity on this GRN."),
			title=_("Nothing to claim"),
		)
	note = frappe.get_doc(
		{
			"doctype": "Purchase Return Request",
			"supplier": pr.supplier,
			"grn": pr.name,
			"gate_entry": pr.get("custom_gate_entry"),
			"posting_date": pr.posting_date,
			"note": pr.get("custom_grn_note"),
			"items": lines,
		}
	)
	note.insert()
	return {"name": note.name, "created": 1}


def _existing_receipt(gate_name):
	draft = frappe.get_all(
		"Purchase Receipt",
		filters={"custom_gate_entry": gate_name, "docstatus": 0, "is_return": 0},
		pluck="name",
		limit=1,
	)
	if draft:
		return draft[0]
	submitted = frappe.get_all(
		"Purchase Receipt",
		filters={"custom_gate_entry": gate_name, "docstatus": 1, "is_return": 0},
		pluck="name",
		order_by="modified desc",
		limit=1,
	)
	return submitted[0] if submitted else None


def _new_receipt(gate):
	if gate.purchase_order:
		po_supplier = frappe.db.get_value("Purchase Order", gate.purchase_order, "supplier")
		if gate.supplier and po_supplier and gate.supplier != po_supplier:
			frappe.throw(
				_("Purchase Order {0} belongs to {1}, not the supplier on this gate entry.").format(
					gate.purchase_order, po_supplier
				)
			)
		from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt

		pr = make_purchase_receipt(gate.purchase_order)
	else:
		pr = frappe.new_doc("Purchase Receipt")
		pr.supplier = gate.supplier
		pr.company = _company()
	pr.custom_gate_entry = gate.name
	pr.custom_arrival_type = gate.arrival_type or "PO"
	if gate.supplier:
		pr.supplier = gate.supplier
	party = gate.supplier_name or (
		frappe.db.get_value("Supplier", gate.supplier, "supplier_name") if gate.supplier else ""
	)
	if party:
		pr.supplier_name = party
	if gate.material_request and pr.meta.has_field("custom_material_request"):
		pr.custom_material_request = gate.material_request
	if gate.purchase_order and pr.meta.has_field("custom_purchase_order"):
		pr.custom_purchase_order = gate.purchase_order
	if gate.notes and pr.meta.has_field("custom_grn_note"):
		pr.custom_grn_note = gate.notes
	_apply_receiving_warehouse(pr)
	if not pr.company:
		pr.company = _company()
	return pr


def _po_items(purchase_order):
	from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt

	mapped = make_purchase_receipt(purchase_order)
	items = []
	for row in mapped.items:
		items.append(
			{
				"item_code": row.item_code,
				"item_name": row.item_name,
				"qty": row.qty,
				"rate": row.rate,
				"uom": row.uom,
				"stock_uom": row.stock_uom,
				"conversion_factor": row.conversion_factor or 1,
				"warehouse": row.warehouse,
				"purchase_order": row.purchase_order,
				"purchase_order_item": row.purchase_order_item,
				"custom_ordered_qty": row.qty,
			}
		)
	return items


def _import_gate_attachments(pr, gate):
	"""Copy invoice and material photos only. Vehicle photos stay on the gate."""
	if pr.docstatus == 0:
		before_invoice = len(pr.get("custom_invoice_images") or [])
		before_material = len(pr.get("custom_material_images") or [])
		_copy_invoice_images(pr, gate)
		_copy_material_photos(pr, gate)
		changed = len(pr.get("custom_invoice_images") or []) != before_invoice or len(
			pr.get("custom_material_images") or []
		) != before_material
		if changed:
			pr.save(ignore_permissions=True)
	_attach_gate_files(pr, gate)


def _copy_invoice_images(pr, gate):
	existing = {row.image for row in (pr.get("custom_invoice_images") or []) if row.image}
	for row in gate.invoice_photo or []:
		if row.image and row.image not in existing:
			pr.append("custom_invoice_images", {"image": row.image, "source": "Gate Entry"})
			existing.add(row.image)


def _copy_material_photos(pr, gate):
	"""Gate material photos stay separate from the unloading photos the store adds."""
	if not pr.meta.has_field("custom_material_images"):
		return
	existing = {row.image for row in (pr.get("custom_material_images") or []) if row.image}
	for row in gate.material_photo or []:
		if row.image and row.image not in existing:
			pr.append("custom_material_images", {"image": row.image})
			existing.add(row.image)


def _attach_gate_files(pr, gate):
	urls = []
	for table in ("invoice_photo", "material_photo"):
		for row in gate.get(table) or []:
			if row.image:
				urls.append(row.image)
	seen = set()
	for file_url in urls:
		if not file_url or file_url in seen:
			continue
		seen.add(file_url)
		if frappe.db.exists(
			"File",
			{
				"file_url": file_url,
				"attached_to_doctype": "Purchase Receipt",
				"attached_to_name": pr.name,
			},
		):
			continue
		source = frappe.db.get_value(
			"File",
			{"file_url": file_url},
			["file_name", "is_private"],
			as_dict=True,
		) or {}
		frappe.get_doc(
			{
				"doctype": "File",
				"file_url": file_url,
				"file_name": source.get("file_name") or file_url.rsplit("/", 1)[-1],
				"is_private": source.get("is_private", 1),
				"attached_to_doctype": "Purchase Receipt",
				"attached_to_name": pr.name,
				"folder": "Home",
			}
		).insert(ignore_permissions=True)


def _apply_receiving_warehouse(pr):
	from k95_store.stock.utils import get_settings

	warehouse = get_settings().receiving_warehouse
	if not warehouse:
		return
	if not pr.set_warehouse:
		pr.set_warehouse = warehouse
	for row in pr.items:
		if not row.warehouse:
			row.warehouse = warehouse


def _company():
	company = frappe.db.get_single_value("Store Settings", "company") or frappe.defaults.get_global_default(
		"company"
	)
	if not company:
		frappe.throw(_("Set the company in Store Settings before creating a GRN."))
	return company
