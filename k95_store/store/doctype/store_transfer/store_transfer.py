import frappe
from frappe.model.document import Document
from frappe.utils import flt

from k95_store.ops.ops import post_transfer
from k95_store.stock.utils import epsilon, get_receiving_warehouse


class StoreTransfer(Document):
	def validate(self):
		if self.lot_id and not self.item_code:
			self.item_code = frappe.db.get_value("Batch", self.lot_id, "item")
		if self.item_code and not self.item_name:
			self.item_name = frappe.db.get_value("Item", self.item_code, "item_name")

	def on_submit(self):
		post_transfer(self)
		self.db_set(
			{
				"status": "completed",
				"transferred_by": self.transferred_by,
				"transferred_at": self.transferred_at,
			}
		)

	def on_cancel(self):
		from k95_store.stock.posting import cancel_lines

		cancel_lines(self)
		self.db_set("status", "cancelled")


@frappe.whitelist()
def lot_stock(lot_id):
	"""Where this lot sits now: item, on-hand qty, warehouse, and bin."""
	if not lot_id or not frappe.db.exists("Batch", lot_id):
		return {"places": []}
	item_code = frappe.db.get_value("Batch", lot_id, "item")
	item_name = frappe.db.get_value("Item", item_code, "item_name") if item_code else ""
	receiving = get_receiving_warehouse()
	from erpnext.stock.doctype.batch.batch import get_batch_qty

	rows = get_batch_qty(lot_id) or []
	if isinstance(rows, (int, float)):
		rows = []
	places = []
	for row in rows:
		warehouse = row.get("warehouse")
		qty = flt(row.get("qty"))
		if not warehouse or warehouse == receiving or qty <= epsilon():
			continue
		bin_name = _bin_for_lot(lot_id, warehouse)
		places.append(
			{
				"warehouse": warehouse,
				"qty": qty,
				"store_location": bin_name,
			}
		)
	places.sort(key=lambda place: place["qty"], reverse=True)
	return {"item_code": item_code, "item_name": item_name, "places": places}


def _bin_for_lot(lot_id, warehouse):
	moved = frappe.db.sql(
		"""
		select to_store_location
		from `tabStore Transfer`
		where lot_id = %s and to_location = %s and docstatus = 1
			and ifnull(to_store_location, '') != ''
		order by transferred_at desc
		limit 1
		""",
		(lot_id, warehouse),
	)
	if moved:
		return moved[0][0]
	put = frappe.db.sql(
		"""
		select child.store_location
		from `tabStore Putaway Item` child
		inner join `tabStore Putaway` parent on parent.name = child.parent
		where child.lot_id = %s and child.location = %s and parent.docstatus = 1
			and ifnull(child.store_location, '') != ''
		order by parent.putaway_at desc
		limit 1
		""",
		(lot_id, warehouse),
	)
	return put[0][0] if put else None


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def lot_query(doctype, txt, searchfield, start, page_len, filters):
	txt = (txt or "").strip()
	receiving = get_receiving_warehouse()
	rows = frappe.db.sql(
		"""
		select bundle.batch_no as name, item.item_name as item_name
		from `tabSerial and Batch Entry` bundle
		inner join `tabStock Ledger Entry` sle
			on sle.serial_and_batch_bundle = bundle.parent and sle.is_cancelled = 0
		inner join `tabBatch` batch on batch.name = bundle.batch_no and batch.disabled = 0
		left join `tabItem` item on item.name = batch.item
		where ifnull(bundle.warehouse, sle.warehouse) != %s
			and (
				%s = ''
				or bundle.batch_no like %s
				or item.item_name like %s
				or batch.item like %s
			)
		group by bundle.batch_no, item.item_name
		having sum(bundle.qty) > 0.0001
		order by bundle.batch_no desc
		limit %s offset %s
		""",
		(
			receiving,
			txt,
			f"%{txt}%",
			f"%{txt}%",
			f"%{txt}%",
			int(page_len),
			int(start),
		),
		as_dict=True,
	)
	return [[row.name, row.item_name or ""] for row in rows]
