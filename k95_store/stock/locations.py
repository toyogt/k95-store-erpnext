import frappe
from frappe import _


def location_code(doc):
	"""Legacy helper for Warehouse custom fields (bins now use Store Location)."""
	parts = [
		(doc.get("custom_warehouse_code") or "").strip(),
		(doc.get("custom_floor") or "").strip(),
		(doc.get("custom_section") or "").strip(),
		(doc.get("custom_rack") or "").strip(),
		(doc.get("custom_slab") or "").strip(),
		(doc.get("custom_place") or "").strip(),
	]
	return "-".join(part.upper() for part in parts if part)


def validate_warehouse(doc, method=None):
	"""Warehouse holds stock + location_type only. Detailed bins are Store Location."""
	if doc.is_group:
		return
	# Keep type for receiving / storage / rejected rules.
	if not doc.get("custom_location_type"):
		doc.custom_location_type = "storage"
