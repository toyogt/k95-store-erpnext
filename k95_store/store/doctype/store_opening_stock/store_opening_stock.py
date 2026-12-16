import frappe
from frappe.model.document import Document

from k95_store.ops.opening import apply_store_location, post_opening


class StoreOpeningStock(Document):
	def validate(self):
		if self.item_code and not self.item_name:
			self.item_name = frappe.db.get_value("Item", self.item_code, "item_name")
		if self.store_location:
			apply_store_location(self)

	def on_submit(self):
		post_opening(self)
		self.db_set(
			{
				"lot_id": self.lot_id,
				"status": "posted",
				"posted_at": self.posted_at,
				"entered_by": self.entered_by,
			}
		)

	def on_cancel(self):
		from k95_store.stock.posting import cancel_lines

		cancel_lines(self)
		self.db_set("status", "pending")


@frappe.whitelist()
def preview_lot_id(item_code, lot_source="Item Name"):
	"""Show the lot id submit would create. Does not insert a Batch."""
	if not item_code:
		return ""
	from k95_store.stock.lots import next_opening_lot_id

	return next_opening_lot_id(item_code, lot_source or "Item Name")
