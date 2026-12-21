import frappe
from frappe.utils import flt, get_datetime, getdate


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": "Date", "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
		{"label": "Time", "fieldname": "posting_time", "fieldtype": "Time", "width": 90},
		{"label": "Lot", "fieldname": "lot_id", "fieldtype": "Link", "options": "Batch", "width": 160},
		{"label": "Item", "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 140},
		{"label": "Move", "fieldname": "voucher_type", "fieldtype": "Data", "width": 170},
		{"label": "Document", "fieldname": "voucher_no", "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 160},
		{"label": "Warehouse", "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 160},
		{"label": "Location", "fieldname": "location_code", "fieldtype": "Data", "width": 140},
		{"label": "In", "fieldname": "in_qty", "fieldtype": "Float", "width": 90},
		{"label": "Out", "fieldname": "out_qty", "fieldtype": "Float", "width": 90},
		{"label": "Reserve", "fieldname": "reserve_qty", "fieldtype": "Float", "width": 90},
		{"label": "Balance", "fieldname": "balance", "fieldtype": "Float", "width": 90},
	]
	if not filters.get("lot_id") and not filters.get("item_code") and not filters.get("warehouse"):
		return columns, []

	rows = _ledger_rows(filters) + _reservation_rows(filters)
	rows.sort(key=lambda row: (str(row.posting_date), str(row.posting_time), row.voucher_no or ""))
	balance = 0
	for row in rows:
		if row.voucher_type != "Store Stock Reservation":
			balance += flt(row.in_qty) - flt(row.out_qty)
		row.balance = balance
	return columns, rows


def _ledger_rows(filters):
	conditions = ["sle.is_cancelled = 0"]
	values = {}
	if filters.get("lot_id"):
		conditions.append("(sle.batch_no = %(lot_id)s or bundle.batch_no = %(lot_id)s)")
		values["lot_id"] = filters.get("lot_id")
	if filters.get("item_code"):
		conditions.append("sle.item_code = %(item_code)s")
		values["item_code"] = filters.get("item_code")
	if filters.get("warehouse"):
		conditions.append("ifnull(bundle.warehouse, sle.warehouse) = %(warehouse)s")
		values["warehouse"] = filters.get("warehouse")
	if filters.get("from_date"):
		conditions.append("sle.posting_date >= %(from_date)s")
		values["from_date"] = filters.get("from_date")
	if filters.get("to_date"):
		conditions.append("sle.posting_date <= %(to_date)s")
		values["to_date"] = filters.get("to_date")

	rows = frappe.db.sql(
		f"""
		select
			sle.posting_date,
			sle.posting_time,
			coalesce(bundle.batch_no, sle.batch_no) as lot_id,
			sle.item_code,
			sle.voucher_type,
			sle.voucher_no,
			ifnull(bundle.warehouse, sle.warehouse) as warehouse,
			case when ifnull(bundle.qty, sle.actual_qty) > 0 then ifnull(bundle.qty, sle.actual_qty) else 0 end as in_qty,
			case when ifnull(bundle.qty, sle.actual_qty) < 0 then -ifnull(bundle.qty, sle.actual_qty) else 0 end as out_qty
		from `tabStock Ledger Entry` sle
		left join `tabSerial and Batch Entry` bundle
			on bundle.parent = sle.serial_and_batch_bundle
		where {" and ".join(conditions)}
		order by sle.posting_date, sle.posting_time, sle.creation
		""",
		values,
		as_dict=True,
	)
	for row in rows:
		row.reserve_qty = 0
		row.location_code = _location_code(row.lot_id, row.warehouse)
	return rows


def _reservation_rows(filters):
	if not frappe.db.exists("DocType", "Store Stock Reservation"):
		return []
	conditions = ["1=1"]
	values = {}
	if filters.get("lot_id"):
		conditions.append("lot_id = %(lot_id)s")
		values["lot_id"] = filters.get("lot_id")
	if filters.get("item_code"):
		conditions.append("item_code = %(item_code)s")
		values["item_code"] = filters.get("item_code")
	if filters.get("warehouse"):
		conditions.append("location = %(warehouse)s")
		values["warehouse"] = filters.get("warehouse")
	if filters.get("from_date"):
		conditions.append("date(ifnull(reserved_at, creation)) >= %(from_date)s")
		values["from_date"] = filters.get("from_date")
	if filters.get("to_date"):
		conditions.append("date(ifnull(reserved_at, creation)) <= %(to_date)s")
		values["to_date"] = filters.get("to_date")

	found = frappe.db.sql(
		f"""
		select
			name,
			item_code,
			lot_id,
			location,
			location_code,
			quantity,
			status,
			ifnull(reserved_at, creation) as reserved_at
		from `tabStore Stock Reservation`
		where {" and ".join(conditions)}
		order by reserved_at, creation
		""",
		values,
		as_dict=True,
	)
	rows = []
	for row in found:
		if flt(row.quantity) <= 0:
			continue
		when = get_datetime(row.reserved_at)
		rows.append(
			frappe._dict(
				posting_date=getdate(when),
				posting_time=when.strftime("%H:%M:%S"),
				lot_id=row.lot_id,
				item_code=row.item_code,
				voucher_type="Store Stock Reservation",
				voucher_no=row.name,
				warehouse=row.location,
				location_code=row.location_code or _location_code(row.lot_id, row.location),
				in_qty=0,
				out_qty=0,
				reserve_qty=flt(row.quantity),
				status=row.status,
			)
		)
	return rows


def _location_code(lot_id, warehouse):
	from k95_store.store.doctype.production_issue_request.production_issue_request import _bin_code

	return _bin_code(lot_id, warehouse) or ""
