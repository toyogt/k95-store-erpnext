"""Create a sample Product BOM + draft Production Issue Request for testing.

Template batch: 1000 LTR
Expected output: 3700 bottles
Store issue with wastage: 4000 bottles + 4000 caps
Demo ingredient: 900 Gram per 1000 LTR (stock UOM Kg → shows 1.26 Kg for 1400 LTR)
"""

from __future__ import annotations

import frappe
from frappe.utils import flt


FINISHED = "SAMPLE-GULAABO-200ML-12"
BOTTLE = "SAMPLE-BOTTLE-200T-GUL"
CAP = "SAMPLE-CAP-SILVER"
POWDER = "SAMPLE-ING-900G"
WATER = "SAMPLE-WATER"

LITRES_PER_BATCH = 1000.0
BOTTLES_OUTPUT = 3700.0
BOTTLES_ISSUE = 4000.0  # includes wastage
CAPS_ISSUE = 4000.0
POWDER_GRAMS = 900.0
WATER_LITRES = 835.0

# India Compliance requires HSN on Item
HSN = {
	FINISHED: "22029990",
	BOTTLE: "70109000",
	CAP: "83099090",
	POWDER: "29152100",
	WATER: "22011010",
}


def _ensure_uom(name, must_be_whole=0):
	if frappe.db.exists("UOM", name):
		return name
	doc = frappe.get_doc({"doctype": "UOM", "uom_name": name, "must_be_whole_number": must_be_whole})
	doc.insert(ignore_permissions=True)
	return doc.name


def _ensure_item_group(name, parent="All Item Groups"):
	if frappe.db.exists("Item Group", name):
		return name
	doc = frappe.get_doc(
		{
			"doctype": "Item Group",
			"item_group_name": name,
			"parent_item_group": parent,
			"is_group": 0,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def _ensure_item(code, item_name, stock_uom, item_group, extra_uoms=None, has_batch=1):
	_ensure_uom(stock_uom)
	_ensure_item_group(item_group)
	hsn = HSN.get(code)
	if frappe.db.exists("Item", code):
		doc = frappe.get_doc("Item", code)
		changed = False
		if doc.disabled:
			doc.disabled = 0
			changed = True
		if hsn and not doc.get("gst_hsn_code"):
			doc.gst_hsn_code = hsn
			changed = True
		if doc.stock_uom != stock_uom:
			# keep existing stock uom if item already used
			stock_uom = doc.stock_uom
		existing = {row.uom for row in doc.get("uoms") or []}
		for uom, factor in extra_uoms or []:
			if uom not in existing and uom != doc.stock_uom:
				doc.append("uoms", {"uom": uom, "conversion_factor": factor})
				changed = True
		if changed:
			doc.save(ignore_permissions=True)
		return doc.name

	doc = frappe.get_doc(
		{
			"doctype": "Item",
			"naming_series": "ITEM-.",
			"item_code": code,
			"item_name": item_name,
			"item_group": item_group,
			"stock_uom": stock_uom,
			"gst_hsn_code": hsn,
			"is_stock_item": 1,
			"include_item_in_manufacturing": 1,
			"has_batch_no": has_batch,
			"create_new_batch": 1 if has_batch else 0,
			"is_purchase_item": 1,
			"is_sales_item": 1 if code == FINISHED else 0,
		}
	)
	for uom, factor in extra_uoms or []:
		if uom != stock_uom:
			_ensure_uom(uom)
			doc.append("uoms", {"uom": uom, "conversion_factor": factor})
	doc.insert(ignore_permissions=True)
	# Site names Items by series; rename so BOM links use our stable codes.
	if doc.name != code:
		frappe.rename_doc("Item", doc.name, code, force=True, merge=False)
		# Keep item_code aligned with name
		frappe.db.set_value("Item", code, "item_code", code, update_modified=False)
	return code


def _ensure_items():
	_ensure_uom("Nos")
	_ensure_uom("Pcs")
	_ensure_uom("Kg")
	_ensure_uom("Gram")
	_ensure_uom("Litre")

	_ensure_item(
		FINISHED,
		"Sample Gulaabo Soda Pink Lemonade 200ml - Pack of 12",
		"Nos",
		"Products",
		has_batch=1,
	)
	_ensure_item(BOTTLE, "Sample 200ml Tonic Bottle (Gulaabo)", "Nos", "Packaging", has_batch=1)
	_ensure_item(CAP, "Sample Silver Crown Cap", "Nos", "Packaging", has_batch=1)
	# Stock in Kg; recipe entered in Gram (1 Gram = 0.001 Kg)
	_ensure_item(
		POWDER,
		"Sample Demo Powder 900g / 1000 LTR",
		"Kg",
		"Raw Material",
		extra_uoms=[("Gram", 0.001)],
		has_batch=1,
	)
	_ensure_item(WATER, "Sample Process Water", "Litre", "Raw Material", has_batch=0)


def _bom_lines():
	return [
		{"item_code": BOTTLE, "qty": BOTTLES_ISSUE, "uom": "Nos"},
		{"item_code": CAP, "qty": CAPS_ISSUE, "uom": "Nos"},
		{"item_code": POWDER, "qty": POWDER_GRAMS, "uom": "Gram"},
		{"item_code": WATER, "qty": WATER_LITRES, "uom": "Litre"},
	]


def create_or_update_bom():
	_ensure_items()
	company = (
		frappe.defaults.get_global_default("company")
		or frappe.db.get_single_value("Global Defaults", "default_company")
		or frappe.db.get_value("Company", {}, "name")
	)
	existing = frappe.db.get_value(
		"BOM",
		{"item": FINISHED, "is_active": 1, "docstatus": 1},
		"name",
		order_by="creation desc",
	)
	if existing:
		bom = frappe.get_doc("BOM", existing)
		# Keep submitted BOM; only refresh custom fields if needed
		frappe.db.set_value(
			"BOM",
			existing,
			{
				"custom_litres_per_batch": LITRES_PER_BATCH,
				"custom_bottles_per_batch": BOTTLES_OUTPUT,
			},
			update_modified=False,
		)
		return existing

	# Cancel draft sample BOMs if any
	for name in frappe.get_all(
		"BOM",
		filters={"item": FINISHED, "docstatus": 0},
		pluck="name",
	):
		frappe.delete_doc("BOM", name, force=1, ignore_permissions=True)

	bom = frappe.get_doc(
		{
			"doctype": "BOM",
			"item": FINISHED,
			"company": company,
			"quantity": 1,
			"uom": "Nos",
			"is_active": 1,
			"is_default": 1,
			"with_operations": 0,
			"custom_litres_per_batch": LITRES_PER_BATCH,
			"custom_bottles_per_batch": BOTTLES_OUTPUT,
			"items": [
				{
					"item_code": line["item_code"],
					"qty": line["qty"],
					"uom": line["uom"],
					"rate": 0,
					"amount": 0,
				}
				for line in _bom_lines()
			],
		}
	)
	bom.insert(ignore_permissions=True)
	bom.submit()
	return bom.name


@frappe.whitelist()
def create_sample(litres=1400, serial=None):
	"""Create sample BOM (if needed) and a draft PIR for the given litres."""
	frappe.only_for(("System Manager", "Store Manager", "Production Requester"))
	litres = flt(litres) or 1400.0
	serial = (serial or f"SAMPLE-{int(litres)}L").strip()

	bom_name = create_or_update_bom()

	if frappe.db.exists("Production Issue Request", {"production_serial": serial}):
		frappe.throw(
			frappe._("Serial {0} already exists. Pick another serial — each serial can only be used once.").format(
				serial
			)
		)

	doc = frappe.get_doc(
		{
			"doctype": "Production Issue Request",
			"production_serial": serial,
			"bom": bom_name,
			"request_by": "Litre",
			"request_qty": litres,
			"status": "draft",
			"remarks": (
				"Sample recipe test: 1000 LTR template, 3700 bottle output, "
				"issue 4000 bottles/caps (wastage). Powder 900 Gram → stock Kg."
			),
		}
	)
	doc.insert(ignore_permissions=True)

	lines = []
	for row in doc.items:
		lines.append(
			{
				"item_code": row.item_code,
				"recipe_quantity": row.recipe_quantity,
				"recipe_uom": row.recipe_uom,
				"requested_quantity": row.requested_quantity,
				"uom": row.uom,
				"display_quantity": row.display_quantity,
				"display_uom": row.display_uom,
			}
		)

	return {
		"bom": bom_name,
		"pir": doc.name,
		"serial": doc.production_serial,
		"litres": doc.calculated_litres,
		"batches": doc.calculated_batches,
		"expected_bottles": doc.calculated_bottles,
		"items": lines,
		"notes": {
			"template": "1000 LTR → 3700 bottles output; issue 4000 bottles + 4000 caps",
			"scale": f"{litres} LTR = {flt(litres/1000.0, 3)} × template",
			"powder_example": "900 Gram / 1000 LTR → for 1400 LTR = 1260 Gram = 1.26 Kg",
		},
	}
