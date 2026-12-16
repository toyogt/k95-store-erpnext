import frappe
from frappe.utils import date_diff, flt, getdate, nowdate

from k95_store.constants import FROZEN_LOT_STATUSES
from k95_store.stock.utils import epsilon, get_receiving_warehouse, is_issuable_warehouse, qty_zero


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": "Item", "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 140},
		{"label": "Lot", "fieldname": "lot_id", "fieldtype": "Link", "options": "Batch", "width": 180},
		{"label": "Status", "fieldname": "status", "fieldtype": "Data", "width": 120},
		{"label": "Supplier", "fieldname": "supplier", "fieldtype": "Link", "options": "Supplier", "width": 140},
		{"label": "Supplier Batch", "fieldname": "supplier_batch", "fieldtype": "Data", "width": 120},
		{"label": "Warehouse", "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 160},
		{"label": "Location", "fieldname": "store_location", "fieldtype": "Link", "options": "Store Location", "width": 140},
		{"label": "On Hand", "fieldname": "quantity", "fieldtype": "Float", "width": 100},
		{"label": "Available", "fieldname": "available_quantity", "fieldtype": "Float", "width": 100},
		{"label": "Inwarded", "fieldname": "inward_qty", "fieldtype": "Float", "width": 100},
		{"label": "Issued", "fieldname": "issued_qty", "fieldtype": "Float", "width": 90},
		{"label": "Unit Cost", "fieldname": "unit_cost", "fieldtype": "Currency", "width": 110},
		{"label": "Value", "fieldname": "stock_value", "fieldtype": "Currency", "width": 120},
		{"label": "Manufacture Date", "fieldname": "manufacturing_date", "fieldtype": "Date", "width": 120},
		{"label": "Expiry", "fieldname": "expiry_date", "fieldtype": "Date", "width": 110},
		{"label": "Days Remaining", "fieldname": "days_remaining", "fieldtype": "Int", "width": 120},
		{"label": "Stock Age (Days)", "fieldname": "stock_age", "fieldtype": "Int", "width": 120},
		{"label": "GRN", "fieldname": "grn", "fieldtype": "Link", "options": "Purchase Receipt", "width": 140},
		{"label": "Opening Stock", "fieldname": "opening_stock", "fieldtype": "Link", "options": "Store Opening Stock", "width": 150},
	]
	return columns, _rows(filters)


def _rows(filters):
	from erpnext.stock.doctype.batch.batch import get_batch_qty

	receiving = get_receiving_warehouse()
	kwargs = {}
	if filters.get("item_code"):
		kwargs["item_code"] = filters["item_code"]
	if filters.get("lot_id"):
		kwargs["batch_no"] = filters["lot_id"]
	raw = get_batch_qty(**kwargs) or []
	if isinstance(raw, (int, float)):
		raw = []

	places = []
	lots = []
	seen = set()
	for row in raw:
		lot = row.get("batch_no")
		warehouse = row.get("warehouse")
		qty = flt(row.get("qty"))
		if not lot or not warehouse or qty_zero(qty):
			continue
		if warehouse == receiving and not filters.get("include_receiving"):
			continue
		places.append((lot, warehouse, qty))
		if lot not in seen:
			seen.add(lot)
			lots.append(lot)
	if not places:
		return []

	batches = _batches(lots)
	movement = _movement(lots)
	bins = _bins(lots)
	openings = _openings(lots)
	today = getdate(nowdate())
	rows = []
	for lot, warehouse, qty in places:
		batch = batches.get(lot) or {}
		move = movement.get((lot, warehouse)) or {}
		rate = flt(move.get("rate"))
		if not rate:
			rate = flt(openings.get((lot, warehouse), {}).get("unit_cost"))
		expiry = batch.get("expiry_date")
		arrived = move.get("arrived")
		status = batch.get("custom_lot_status")
		reserved = _reserved(lot, warehouse)
		available = qty - reserved
		if (
			available < 0
			or status in FROZEN_LOT_STATUSES
			or not is_issuable_warehouse(warehouse)
		):
			available = 0
		opening = openings.get((lot, warehouse)) or openings.get(lot) or {}
		rows.append(
			{
				"item_code": batch.get("item") or filters.get("item_code"),
				"lot_id": lot,
				"status": status,
				"supplier": batch.get("supplier"),
				"supplier_batch": batch.get("custom_supplier_batch"),
				"warehouse": warehouse,
				"store_location": bins.get((lot, warehouse)),
				"quantity": qty,
				"available_quantity": available if available > epsilon() else 0,
				"inward_qty": flt(move.get("inward")),
				"issued_qty": flt(move.get("issued")),
				"unit_cost": rate,
				"stock_value": flt(qty) * rate,
				"manufacturing_date": batch.get("manufacturing_date"),
				"expiry_date": expiry,
				"days_remaining": date_diff(expiry, today) if expiry else None,
				"stock_age": date_diff(today, arrived) if arrived else None,
				"grn": batch.get("custom_grn"),
				"opening_stock": opening.get("name"),
			}
		)
	rows.sort(key=lambda row: (row.get("item_code") or "", row.get("lot_id") or "", row.get("warehouse") or ""))
	return rows


def _batches(lots):
	rows = frappe.get_all(
		"Batch",
		filters={"name": ["in", lots]},
		fields=[
			"name",
			"item",
			"supplier",
			"custom_supplier_batch",
			"manufacturing_date",
			"expiry_date",
			"custom_grn",
			"custom_lot_status",
		],
	)
	return {row.name: row for row in rows}


def _movement(lots):
	rows = frappe.db.sql(
		"""
		select
			bundle.batch_no as lot_id,
			ifnull(bundle.warehouse, sle.warehouse) as warehouse,
			sum(case
				when bundle.qty > 0 and sle.voucher_type in (
					'Purchase Receipt', 'Store Opening Stock', 'Store Putaway', 'Store Transfer', 'Stock Entry'
				) then bundle.qty else 0
			end) as inward_qty,
			sum(case
				when bundle.qty < 0 and sle.voucher_type = 'Store Issue' then -bundle.qty else 0
			end) as issued_qty,
			sum(case when bundle.qty > 0 then bundle.qty * ifnull(sle.incoming_rate, 0) else 0 end) as inward_value,
			sum(case when bundle.qty > 0 then bundle.qty else 0 end) as inward_for_rate,
			min(case when bundle.qty > 0 then sle.posting_date end) as arrived
		from `tabSerial and Batch Entry` bundle
		inner join `tabStock Ledger Entry` sle
			on sle.serial_and_batch_bundle = bundle.parent and sle.is_cancelled = 0
		where bundle.batch_no in %(lots)s
		group by bundle.batch_no, ifnull(bundle.warehouse, sle.warehouse)
		""",
		{"lots": lots},
		as_dict=True,
	)
	out = {}
	for row in rows:
		base = flt(row.inward_for_rate)
		out[(row.lot_id, row.warehouse)] = {
			"inward": flt(row.inward_qty),
			"issued": flt(row.issued_qty),
			"rate": (flt(row.inward_value) / base) if base else 0,
			"arrived": row.arrived,
		}
	return out


def _bins(lots):
	found = {}
	transfers = frappe.db.sql(
		"""
		select lot_id, to_location as warehouse, to_store_location as store_location
		from `tabStore Transfer`
		where docstatus = 1 and lot_id in %(lots)s and ifnull(to_store_location, '') != ''
		order by transferred_at desc
		""",
		{"lots": lots},
		as_dict=True,
	)
	for row in transfers:
		found.setdefault((row.lot_id, row.warehouse), row.store_location)
	putaways = frappe.db.sql(
		"""
		select child.lot_id, child.location as warehouse, child.store_location
		from `tabStore Putaway Item` child
		inner join `tabStore Putaway` parent on parent.name = child.parent
		where parent.docstatus = 1 and child.lot_id in %(lots)s
			and ifnull(child.store_location, '') != ''
		order by parent.putaway_at desc
		""",
		{"lots": lots},
		as_dict=True,
	)
	for row in putaways:
		found.setdefault((row.lot_id, row.warehouse), row.store_location)
	for row in _opening_rows(lots):
		if row.store_location:
			found.setdefault((row.lot_id, row.warehouse), row.store_location)
	return found


def _openings(lots):
	found = {}
	for row in _opening_rows(lots):
		found.setdefault((row.lot_id, row.warehouse), row)
		found.setdefault(row.lot_id, row)
	return found


def _opening_rows(lots):
	return frappe.db.sql(
		"""
		select name, lot_id, location as warehouse, store_location, unit_cost
		from `tabStore Opening Stock`
		where docstatus = 1 and lot_id in %(lots)s
		order by posted_at desc
		""",
		{"lots": lots},
		as_dict=True,
	)


def _reserved(lot, warehouse):
	rows = frappe.get_all(
		"Store Stock Reservation",
		filters={"lot_id": lot, "location": warehouse, "status": "ACTIVE"},
		fields=["quantity"],
	)
	return sum(flt(row.quantity) for row in rows)
