"""Data helpers for Production Picklist / Issue Receipt print formats."""

import frappe
from frappe.utils import flt, format_datetime, formatdate, now_datetime

from k95_store.stock.picker import suggest_issue_allocations
from k95_store.stock.qr import document_qr_data_uri, document_url


def _fmt_qty(value, places=3):
	if value in (None, ""):
		return ""
	n = flt(value)
	text = f"{n:.{places}f}".rstrip("0").rstrip(".")
	return text or "0"


def _item_name(item_code):
	return frappe.db.get_value("Item", item_code, "item_name") or item_code


def _location_code(warehouse):
	if not warehouse:
		return ""
	code = frappe.db.get_value("Warehouse", warehouse, "custom_location_code")
	if code:
		return code
	return (
		frappe.db.get_value(
			"Store Location",
			{"warehouse": warehouse, "disabled": 0},
			"location_code",
			order_by="modified desc",
		)
		or warehouse
	)


def _lot_meta(lot_id):
	if not lot_id:
		return {}
	fields = ["expiry_date", "manufacturing_date", "custom_supplier_batch"]
	if frappe.get_meta("Batch").has_field("supplier"):
		fields.append("supplier")
	batch = frappe.db.get_value("Batch", lot_id, fields, as_dict=True) or {}
	supplier = batch.get("supplier") or ""
	if not supplier:
		supplier = frappe.db.get_value("Store Opening Stock", {"lot_id": lot_id, "docstatus": 1}, "supplier") or ""
	supplier_name = frappe.db.get_value("Supplier", supplier, "supplier_name") if supplier else ""
	return {
		"expiry": formatdate(batch.expiry_date) if batch.get("expiry_date") else "",
		"mfg": formatdate(batch.manufacturing_date) if batch.get("manufacturing_date") else "",
		"supplier_batch": batch.get("custom_supplier_batch") or "",
		"supplier": supplier_name or supplier or "",
		"method": "FEFO" if batch.get("expiry_date") else "FIFO",
	}


def _available_qty(lot_id, warehouse):
	if not lot_id or not warehouse:
		return 0
	qty = frappe.db.sql(
		"""
		select sum(actual_qty)
		from `tabStock Ledger Entry`
		where batch_no=%s and warehouse=%s and is_cancelled=0
		""",
		(lot_id, warehouse),
	)
	return flt(qty[0][0]) if qty else 0


def _alloc_row(item_code, uom, lot_id, warehouse, qty, location_code=None):
	meta = _lot_meta(lot_id)
	qty = flt(qty)
	uom = uom or ""
	return {
		"item_code": item_code,
		"item_name": _item_name(item_code),
		"lot_id": lot_id,
		"warehouse": warehouse,
		"location_code": location_code or _location_code(warehouse),
		"qty": qty,
		"uom": uom,
		"qty_label": f"{_fmt_qty(qty, 3)} {uom}".strip(),
		"expiry": meta.get("expiry") or "",
		"mfg": meta.get("mfg") or "",
		"supplier_batch": meta.get("supplier_batch") or "",
		"supplier": meta.get("supplier") or "",
		"available": _available_qty(lot_id, warehouse),
		"available_label": f"{_fmt_qty(_available_qty(lot_id, warehouse), 3)} {uom}".strip(),
		"method": meta.get("method") or "FIFO",
	}


def pick_rows_for_request(name):
	"""Reserved FEFO lines; if none yet, preview FEFO/FIFO suggestions."""
	rows = frappe.get_all(
		"Store Stock Reservation",
		filters={
			"reference_doctype": "Production Issue Request",
			"reference_number": name,
			"status": "ACTIVE",
		},
		fields=["item_code", "lot_id", "location", "location_code", "quantity", "request_line_id"],
		order_by="item_code, lot_id",
	)
	out = []
	for row in rows:
		uom = ""
		requested = row.quantity
		line = {}
		if row.request_line_id:
			line = frappe.db.get_value(
				"Production Issue Request Item",
				row.request_line_id,
				["uom", "requested_quantity", "display_quantity", "display_uom"],
				as_dict=True,
			) or {}
			uom = line.get("display_uom") or line.get("uom") or ""
			requested = line.get("display_quantity") or line.get("requested_quantity") or row.quantity
		alloc = _alloc_row(
			row.item_code,
			uom,
			row.lot_id,
			row.location,
			row.quantity,
			location_code=row.location_code,
		)
		alloc["requested_label"] = f"{_fmt_qty(requested, 3)} {uom}".strip()
		pick_qty = row.quantity
		if line and flt(line.requested_quantity):
			pick_qty = flt(row.quantity) * flt(line.display_quantity or line.requested_quantity) / flt(line.requested_quantity)
			shown = flt(alloc["available"]) * flt(line.display_quantity or line.requested_quantity) / flt(line.requested_quantity)
			alloc["available_label"] = f"{_fmt_qty(shown, 3)} {uom}".strip()
		alloc["pick_label"] = f"{_fmt_qty(pick_qty, 3)} {uom}".strip()
		out.append(alloc)
	if out:
		return out

	doc = frappe.get_doc("Production Issue Request", name)
	for row in doc.get("picks") or []:
		line = next((item for item in (doc.get("ingredients") or []) + (doc.get("packaging") or []) if item.item_code == row.item_code), None)
		uom = (line.display_uom if line else "") or (line.uom if line else "") or ""
		requested = line.display_quantity if line else row.quantity
		alloc = _alloc_row(
			row.item_code,
			uom,
			row.lot_id,
			row.location,
			row.quantity,
			location_code=row.location_code,
		)
		alloc["requested_label"] = f"{_fmt_qty(requested, 3)} {uom}".strip()
		pick_qty = row.quantity
		if line and flt(line.requested_quantity):
			pick_qty = flt(row.quantity) * flt(line.display_quantity or line.requested_quantity) / flt(line.requested_quantity)
		alloc["pick_label"] = f"{_fmt_qty(pick_qty, 3)} {uom}".strip()
		out.append(alloc)
	if out:
		return out
	for line in doc.get("items") or []:
		gap = flt(line.requested_quantity) - flt(line.issued_quantity)
		if gap <= 0.0001:
			continue
		for alloc in suggest_issue_allocations(line.item_code, gap, allow_short=True):
			out.append(
				_alloc_row(
					line.item_code,
					line.uom,
					alloc.lot_id,
					alloc.warehouse,
					alloc.quantity,
					location_code=alloc.get("location_code"),
				)
			)
	return out


def issue_rows(doc):
	out = []
	for row in doc.get("items") or []:
		out.append(
			_alloc_row(
				row.item_code,
				row.uom,
				row.lot_id,
				row.location,
				flt(row.issued_quantity or row.requested_quantity),
				location_code=row.get("location_code"),
			)
		)
	return out


def request_material_rows(doc):
	"""Material lines for Production Issue Request print (recipe + stock + display)."""
	out = []
	lines = list(doc.get("ingredients") or []) + list(doc.get("packaging") or [])
	if not lines:
		lines = list(doc.get("items") or [])
	for row in lines:
		recipe_qty = flt(row.recipe_quantity)
		req_qty = flt(row.requested_quantity)
		disp_qty = flt(row.get("display_quantity") or row.requested_quantity)
		recipe_uom = row.get("recipe_uom") or ""
		uom = row.uom or ""
		disp_uom = row.get("display_uom") or uom
		issued = flt(row.get("issued_quantity"))
		if disp_qty and flt(row.requested_quantity):
			issued_display = issued * disp_qty / flt(row.requested_quantity)
		else:
			issued_display = issued
		out.append(
			{
				"item_code": row.item_code,
				"item_name": _item_name(row.item_code),
				"recipe_quantity": recipe_qty,
				"recipe_uom": recipe_uom,
				"recipe_label": f"{_fmt_qty(recipe_qty, 3)} {recipe_uom}".strip(),
				"requested_quantity": req_qty,
				"uom": uom,
				"stock_label": f"{_fmt_qty(req_qty, 3)} {uom}".strip(),
				"display_quantity": disp_qty,
				"display_uom": disp_uom,
				"display_label": f"{_fmt_qty(disp_qty, 3)} {disp_uom}".strip(),
				"issued_quantity": issued_display,
				"issued_label": _fmt_qty(issued_display, 3),
				"requested_label": _fmt_qty(disp_qty, 3),
				"picked": "✓" if flt(row.get("issued_quantity")) + 0.0001 >= flt(row.requested_quantity) > 0 else "",
			}
		)
	return out


def request_header(doc):
	litres = doc.get("calculated_litres")
	batches = doc.get("calculated_batches")
	bottles = doc.get("calculated_bottles")
	lpb = doc.get("litres_per_batch")
	bpb = doc.get("bottles_per_batch")
	company = ""
	try:
		from k95_store.store.doctype.store_settings.store_settings import get_rules

		company = get_rules().get("company") or ""
	except Exception:
		company = ""
	if not company:
		company = frappe.defaults.get_global_default("company") or ""
	return {
		"name": doc.name,
		"company": company,
		"serial": doc.get("production_serial") or "",
		"finished": doc.get("finished_item") or "",
		"finished_name": _item_name(doc.finished_item) if doc.get("finished_item") else "",
		"bom": doc.get("bom") or "",
		"batches": batches,
		"litres": litres,
		"bottles": bottles,
		"litres_per_batch": lpb,
		"bottles_per_batch": bpb,
		"litres_label": f"{_fmt_qty(litres, 2)} LTR" if litres not in (None, "") else "",
		"batches_label": _fmt_qty(batches, 3) if batches not in (None, "") else "",
		"bottles_label": _fmt_qty(bottles, 0) if bottles not in (None, "") else "",
		"template_label": (
			f"{_fmt_qty(lpb, 0)} L → {_fmt_qty(bpb, 0)} btls"
			if lpb not in (None, "") or bpb not in (None, "")
			else ""
		),
		"status": (doc.get("workflow_state") or doc.get("status") or "Draft"),
		"requester": frappe.db.get_value("User", doc.get("requested_by"), "full_name") or doc.get("requested_by") or "",
		"requester_email": doc.get("requested_by") or "",
		"quality_person": frappe.db.get_value("User", doc.get("qc_user"), "full_name") or doc.get("qc_user") or "",
		"remarks": doc.get("remarks") or "",
		"created": format_datetime(doc.get("creation")) if doc.get("creation") else "",
		"line_count": len(doc.get("items") or []),
		"printed_at": format_datetime(now_datetime()),
		"qr": document_qr_data_uri(doc.doctype, doc.name),
		"url": document_url(doc.doctype, doc.name),
	}


def issue_header(doc):
	req = {}
	if doc.get("reference_doctype") == "Production Issue Request" and doc.get("reference_number"):
		req = frappe.db.get_value(
			"Production Issue Request",
			doc.reference_number,
			["production_serial", "finished_item", "bom", "calculated_litres", "calculated_batches"],
			as_dict=True,
		) or {}
	finished = req.get("finished_item") or ""
	litres = req.get("calculated_litres")
	batches = req.get("calculated_batches")
	company = ""
	try:
		from k95_store.store.doctype.store_settings.store_settings import get_rules

		company = get_rules().get("company") or ""
	except Exception:
		company = ""
	if not company:
		company = frappe.defaults.get_global_default("company") or ""
	return {
		"name": doc.name,
		"company": company,
		"issue_type": (doc.get("issue_type") or "").replace("_", " ").title(),
		"reference": doc.get("reference_number") or "",
		"serial": req.get("production_serial") or "",
		"finished": finished,
		"finished_name": _item_name(finished) if finished else "",
		"bom": req.get("bom") or "",
		"batches": batches,
		"litres": litres,
		"litres_label": f"{_fmt_qty(litres, 2)} LTR" if litres not in (None, "") else "",
		"batches_label": _fmt_qty(batches, 3) if batches not in (None, "") else "",
		"status": (doc.get("status") or "").replace("_", " ").title(),
		"printed_at": format_datetime(now_datetime()),
		"qr": document_qr_data_uri(doc.doctype, doc.name),
		"url": document_url(doc.doctype, doc.name),
	}
