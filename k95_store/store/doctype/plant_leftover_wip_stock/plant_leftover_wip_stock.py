import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class PlantLeftoverWIPStock(Document):
	def validate(self):
		if flt(self.quantity) <= 0:
			frappe.throw(_("Leftover quantity must be greater than zero."))
		if self.lot_id and not self.item_code:
			self.item_code = frappe.db.get_value("Batch", self.lot_id, "item")


def open_leftover(item_code, production_serial=None):
	filters = {"item_code": item_code, "status": "open"}
	if production_serial:
		filters["production_serial"] = production_serial
	return frappe.get_all(
		"Plant Leftover WIP Stock",
		filters=filters,
		fields=["name", "quantity", "uom", "lot_id", "production_serial"],
	)
