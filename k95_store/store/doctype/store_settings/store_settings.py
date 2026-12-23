import frappe
from frappe.model.document import Document


SNAPSHOT_FIELDS = (
	"company",
	"stores_group_warehouse",
	"receiving_warehouse",
	"rejected_warehouse",
	"quarantine_warehouse",
	"enable_strict_supplier_item_mapping",
	"auto_approve_return_percent",
	"auto_approve_return_qty",
	"float_epsilon",
	"landed_cost_account",
	"near_expiry_days",
	"allow_partial_issue",
	"production_wip_warehouse",
	"labelling_wip_warehouse",
	"serial_prefix",
	"serial_digits",
	"lot_prefix",
	"opening_lot_prefix",
	"qr_label_width_mm",
	"qr_label_height_mm",
	"location_code_pattern",
	"store_qr_scan_bypass",
	"bypass_location_scan",
	"bypass_item_scan",
	"bypass_lot_scan",
)


class StoreSettings(Document):
	def validate(self):
		if self.workflow_state == "Active":
			self.active_snapshot = _snapshot_json(self)

	def on_update(self):
		from k95_store.schema import ensure_warehouse_tree

		ensure_warehouse_tree()


def _snapshot_json(doc):
	data = {field: doc.get(field) for field in SNAPSHOT_FIELDS}
	data["store_priorities"] = [
		{
			"material_type": row.material_type,
			"warehouse": row.warehouse,
			"priority": row.priority,
		}
		for row in doc.get("store_priorities") or []
	]
	return frappe.as_json(data)


def get_rules():
	"""Rules the floor follows. A draft edit keeps the last activated copy."""
	if not frappe.db.exists("DocType", "Store Settings"):
		return frappe._dict()
	if not frappe.db.exists("Store Settings", "Store Settings"):
		return frappe._dict()
	doc = frappe.get_single("Store Settings")
	state = doc.get("workflow_state")
	raw = doc.get("active_snapshot")
	if state == "Draft" and raw:
		return frappe._dict(frappe.parse_json(raw))
	rules = frappe._dict({field: doc.get(field) for field in SNAPSHOT_FIELDS})
	rules.store_priorities = [
		frappe._dict(material_type=row.material_type, warehouse=row.warehouse, priority=row.priority)
		for row in doc.get("store_priorities") or []
	]
	return rules


def warehouses_for(material_type):
	"""Warehouses to try first for this material. Later warehouses still remain available."""
	rules = get_rules()
	ordered = []
	if material_type == "Packaging" and rules.get("labelling_wip_warehouse"):
		ordered.append(rules.labelling_wip_warehouse)
	elif rules.get("production_wip_warehouse"):
		ordered.append(rules.production_wip_warehouse)
	rows = list(rules.get("store_priorities") or [])
	rows.sort(key=lambda row: row.get("priority") or 99)
	for row in rows:
		kind = row.get("material_type") or "All"
		if kind not in (material_type, "All"):
			continue
		if row.get("warehouse") and row.warehouse not in ordered:
			ordered.append(row.warehouse)
	return ordered
