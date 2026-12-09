import frappe
from frappe import _
from frappe.model.document import Document


def build_location_code(doc):
	parts = [
		(doc.get("warehouse_code") or "").strip(),
		(doc.get("floor") or "").strip(),
		(doc.get("section") or "").strip(),
		(doc.get("rack") or "").strip(),
		(doc.get("slab") or "").strip(),
		(doc.get("place") or "").strip(),
	]
	return "-".join(part.upper() for part in parts if part)


class StoreLocation(Document):
	def before_naming(self):
		code = build_location_code(self)
		if code:
			self.location_code = code
			self.qr_code = code

	def autoname(self):
		if self.location_code:
			self.name = self.location_code

	def validate(self):
		if not (self.warehouse_code or "").strip():
			frappe.throw(_("Warehouse Code is required, for example WH1."))
		if not (self.rack or "").strip():
			frappe.throw(_("Rack is required, for example R4."))
		code = build_location_code(self)
		if not code:
			frappe.throw(_("Enter warehouse code and rack at minimum."))
		self.location_code = code
		self.qr_code = code
		existing = frappe.db.get_value(
			"Store Location",
			{"location_code": code, "name": ["!=", self.name or ""]},
			"name",
		)
		if existing:
			frappe.throw(_("Location code {0} is already used by {1}.").format(code, existing))
		if self.warehouse and frappe.db.get_value("Warehouse", self.warehouse, "disabled"):
			frappe.throw(_("Warehouse {0} is disabled.").format(self.warehouse))

	def after_insert(self):
		self._make_qr_image()

	def on_update(self):
		self._make_qr_image()

	def _make_qr_image(self):
		from k95_store.stock.qr import attach_qr_png

		url = attach_qr_png(
			"Store Location",
			self.name,
			"qr_image",
			self.qr_code or self.location_code or self.name,
			f"LOC-{self.location_code}-qr.png",
		)
		if url and self.qr_image != url:
			self.db_set("qr_image", url, update_modified=False)


@frappe.whitelist()
def make_store_location(
	warehouse,
	warehouse_code=None,
	floor=None,
	section=None,
	rack=None,
	slab=None,
	place=None,
	location_type="storage",
):
	"""Quick-create from Putaway."""
	if not warehouse:
		frappe.throw(_("Warehouse is required."))
	doc = frappe.get_doc(
		{
			"doctype": "Store Location",
			"warehouse": warehouse,
			"warehouse_code": warehouse_code or "",
			"floor": floor or "",
			"section": section or "",
			"rack": rack or "",
			"slab": slab or "",
			"place": place or "",
			"location_type": location_type or "storage",
		}
	)
	code = build_location_code(doc)
	if not code:
		frappe.throw(_("Enter warehouse code and rack at minimum."))
	doc.location_code = code
	doc.qr_code = code
	doc.insert(ignore_permissions=True)
	return doc.as_dict()
