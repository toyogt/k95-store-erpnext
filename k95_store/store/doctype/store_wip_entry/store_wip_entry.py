import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class StoreWIPEntry(Document):
	def validate(self):
		from k95_store.store.doctype.store_settings.store_settings import get_rules

		rules = get_rules()
		if self.material_type == "Packaging":
			self.warehouse = rules.get("labelling_wip_warehouse")
		else:
			self.warehouse = rules.get("production_wip_warehouse")
		if not self.warehouse:
			frappe.throw(_("Set the WIP warehouse on Store Settings and activate it."))
		if flt(self.quantity) <= 0:
			frappe.throw(_("Quantity has to be more than zero."))
		item = frappe.db.get_value("Batch", self.lot_id, "item")
		if item and item != self.item_code:
			frappe.throw(_("{0} belongs to {1}.").format(self.lot_id, item))
		location = frappe.db.get_value(
			"Store Location",
			{"location_code": (self.location_code or "").strip(), "warehouse": self.warehouse, "disabled": 0},
			"name",
		)
		if not location:
			frappe.throw(
				_("{0} is not a bin in {1}.").format(self.location_code, self.warehouse)
			)

	def on_submit(self):
		from k95_store.stock.posting import post_lines

		rate = frappe.db.get_value(
			"Bin",
			{"item_code": self.item_code, "warehouse": self.warehouse},
			"valuation_rate",
		) or frappe.db.get_value("Item", self.item_code, "valuation_rate")
		post_lines(
			self,
			[
				{
					"item_code": self.item_code,
					"qty": self.quantity,
					"batch_no": self.lot_id,
					"warehouse": self.warehouse,
					"incoming_rate": flt(rate),
					"detail_name": self.name,
				}
			],
		)

	def on_cancel(self):
		from k95_store.stock.posting import cancel_lines

		cancel_lines(self)
