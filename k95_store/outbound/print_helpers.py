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
	batch = frappe.db.get_value(
		"Batch",
		lot_id,
		["expiry_date", "manufacturing_date", "custom_supplier_batch"],
		as_dict=True,
	) or {}
	return {
		"expiry": formatdate(batch.expiry_date) if batch.get("expiry_date") else "",
		"mfg": formatdate(batch.manufacturing_date) if batch.get("manufacturing_date") else "",
		"supplier_batch": batch.get("custom_supplier_batch") or "",
		"method": "FEFO" if batch.get("expiry_date") else "FIFO",
	}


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
		if row.request_line_id:
			uom = frappe.db.get_value("Production Issue Request Item", row.request_line_id, "uom") or ""
		out.append(
			_alloc_row(
				row.item_code,
				uom,
				row.lot_id,
				row.location,
				row.quantity,
				location_code=row.location_code,
			)
		)
	if out:
		return out

	doc = frappe.get_doc("Production Issue Request", name)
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
	for row in doc.get("items") or []:
		recipe_qty = flt(row.recipe_quantity)
		req_qty = flt(row.requested_quantity)
		disp_qty = flt(row.get("display_quantity") or row.requested_quantity)
		recipe_uom = row.get("recipe_uom") or ""
		uom = row.uom or ""
		disp_uom = row.get("display_uom") or uom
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
			}
		)
	return out


def request_header(doc):
	litres = doc.get("calculated_litres")
	batches = doc.get("calculated_batches")
	bottles = doc.get("calculated_bottles")
	lpb = doc.get("litres_per_batch")
	bpb = doc.get("bottles_per_batch")
	return {
		"name": doc.name,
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
		"status": (doc.get("status") or "").replace("_", " ").title(),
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
	return {
		"name": doc.name,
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
