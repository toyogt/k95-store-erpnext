import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from k95_store.outbound.issue import create_reservations
from k95_store.outbound.uom_qty import scale_and_convert
from k95_store.stock.picker import suggest_issue_allocations

_LITRE_UOMS = {"litre", "liter", "litres", "liters", "ltr", "l"}


def _recipe_template(bom):
	litres = flt(bom.get("custom_litres_per_batch"))
	if not litres and (bom.uom or "").strip().lower() in _LITRE_UOMS:
		litres = flt(bom.quantity)
	if not litres:
		frappe.throw(
			_("Set Litres per Batch on recipe {0}. One batch is the template, for example 1000 litres and 3700 bottles.").format(
				bom.name
			)
		)
	return litres, flt(bom.get("custom_bottles_per_batch"))


class ProductionIssueRequest(Document):
	def validate(self):
		self._validate_unique_serial()
		if self.status in ("draft", "open", None, ""):
			self.fill_from_bom()
		elif self._request_changed():
			frappe.throw(_("The batch or litres cannot change after the request has reached the store."))

	def _validate_unique_serial(self):
		serial = (self.production_serial or "").strip()
		self.production_serial = serial
		if not serial:
			frappe.throw(_("Production Serial is required. Each serial can only be used once."))
		duplicate = frappe.db.exists(
			"Production Issue Request",
			{
				"production_serial": serial,
				"name": ["!=", self.name],
			},
		)
		if duplicate:
			frappe.throw(
				_("Serial {0} is already used on {1}. The same serial cannot be entered twice.").format(
					serial, duplicate
				)
			)

	def _request_changed(self):
		return (
			self.has_value_changed("request_qty")
			or self.has_value_changed("request_by")
			or self.has_value_changed("bom")
		)

	def fill_from_bom(self):
		if not self.bom or not self.request_qty:
			return
		bom = frappe.get_doc("BOM", self.bom)
		if not bom.is_active:
			frappe.throw(_("Recipe {0} is not active.").format(bom.name))
		litres_per_batch, bottles_per_batch = _recipe_template(bom)
		entered = flt(self.request_qty)
		if entered <= 0:
			frappe.throw(_("Enter the batches or the litres to request."))
		if (self.request_by or "Batch") == "Litre":
			batches = entered / litres_per_batch
			litres = entered
		else:
			batches = entered
			litres = entered * litres_per_batch
		precision = frappe.get_precision("Stock Ledger Entry", "actual_qty") or 6
		self.finished_item = bom.item
		self.litres_per_batch = litres_per_batch
		self.bottles_per_batch = bottles_per_batch
		self.calculated_batches = flt(batches, precision)
		self.calculated_litres = flt(litres, precision)
		# Expected finished bottles (net yield), not the wastage-inflated bottle/cap issue qty
		self.calculated_bottles = flt(batches * bottles_per_batch, precision) if bottles_per_batch else 0
		self.batch_size = self.calculated_batches
		if self.items and not self.is_new() and not self._request_changed():
			return
		rows = []
		for line in bom.items:
			if flt(line.qty) <= 0:
				continue
			converted = scale_and_convert(
				line.item_code,
				line.qty,
				line.uom,
				batches,
				precision=precision,
			)
			if converted["requested_quantity"] <= 0 and converted["recipe_quantity"] <= 0:
				continue
			rows.append(
				{
					"item_code": line.item_code,
					"recipe_uom": converted["recipe_uom"],
					"recipe_quantity": converted["recipe_quantity"],
					"uom": converted["uom"],
					"requested_quantity": converted["requested_quantity"],
					"display_quantity": converted["display_quantity"],
					"display_uom": converted["display_uom"],
					"issue_quantity": converted["requested_quantity"],
				}
			)
		self.set("items", rows)

	def send_to_store(self):
		self.status = "sent_to_store"
		self.save()

	def start_picking(self):
		if self.status not in ("sent_to_store", "accepted", "picking", "partially_issued"):
			frappe.throw(_("Send the request to the store before picking starts."))
		any_stock = False
		for row in self.items:
			remaining = flt(row.requested_quantity) - flt(row.issued_quantity)
			already = _active_reserved(self.name, row.name)
			gap = remaining - already
			if gap <= 0.0001:
				if already > 0.0001:
					any_stock = True
				continue
			allocations = suggest_issue_allocations(row.item_code, gap, allow_short=True)
			if not allocations:
				continue
			any_stock = True
			row.lot_allocations = frappe.as_json(allocations)
			create_reservations("Production Issue Request", self.name, allocations, request_line=row.name)
		if not any_stock:
			frappe.throw(_("Picking starts only when at least one material has free stock."))
		self.status = "picking"
		self.save()

	def issue_to_production(self):
		if self.status in ("issued", "closed", "cancelled"):
			frappe.throw(_("This request is {0}.").format(self.status))
		if self.status in ("draft", "open", None, ""):
			self.send_to_store()
		if self.status in ("sent_to_store", "accepted", "partially_issued", "picking"):
			self.start_picking()
		reservations = frappe.get_all(
			"Store Stock Reservation",
			filters={
				"reference_doctype": "Production Issue Request",
				"reference_number": self.name,
				"status": "ACTIVE",
			},
			fields=["name", "item_code", "lot_id", "location", "quantity", "request_line_id"],
		)
		issue = frappe.new_doc("Store Issue")
		issue.issue_type = "production"
		issue.reference_doctype = "Production Issue Request"
		issue.reference_number = self.name
		issue.status = "draft"
		for reservation in reservations:
			if _reservation_on_open_issue(reservation.name):
				continue
			uom = None
			if reservation.request_line_id:
				uom = frappe.db.get_value("Production Issue Request Item", reservation.request_line_id, "uom")
			issue.append(
				"items",
				{
					"item_code": reservation.item_code,
					"uom": uom,
					"lot_id": reservation.lot_id,
					"location": reservation.location,
					"requested_quantity": reservation.quantity,
					"issued_quantity": reservation.quantity,
					"reservation": reservation.name,
				},
			)
		if not issue.items:
			frappe.throw(_("A draft pick is already open, or nothing is left to pick."))
		issue.insert(ignore_permissions=True)
		self.store_issue = issue.name
		self.quality_status = "NOT_ASSIGNED"
		self.status = "picking"
		self.save()
		_notify_leftovers(issue)
		return issue


def _active_reserved(request_name, line_name):
	rows = frappe.get_all(
		"Store Stock Reservation",
		filters={
			"reference_doctype": "Production Issue Request",
			"reference_number": request_name,
			"request_line_id": line_name,
			"status": "ACTIVE",
		},
		fields=["quantity"],
	)
	return sum(flt(row.quantity) for row in rows)


def _reservation_on_open_issue(reservation):
	return frappe.db.sql(
		"""
		select si.name
		from `tabStore Issue Item` sii
		inner join `tabStore Issue` si on si.name = sii.parent
		where sii.reservation = %s and si.docstatus = 0
		limit 1
		""",
		reservation,
	)


def _notify_leftovers(issue):
	from k95_store.store.doctype.plant_leftover_wip_stock.plant_leftover_wip_stock import open_leftover

	lines = []
	seen = set()
	for row in issue.items:
		if row.item_code in seen:
			continue
		seen.add(row.item_code)
		for leftover in open_leftover(row.item_code):
			lines.append(
				_("{0}: {1} {2} is still open at the plant ({3}).").format(
					row.item_code,
					leftover.quantity,
					leftover.uom or "",
					leftover.name,
				)
			)
	if lines:
		frappe.msgprint(
			"<br>".join(lines)
			+ "<br>"
			+ _("On the issue, use Plant Leftover if the store should issue less from the rack."),
			title=_("Plant leftover"),
			indicator="orange",
		)


@frappe.whitelist()
def send_to_store(name):
	doc = frappe.get_doc("Production Issue Request", name)
	doc.send_to_store()
	return doc


@frappe.whitelist()
def start_picking(name):
	doc = frappe.get_doc("Production Issue Request", name)
	doc.start_picking()
	return doc


@frappe.whitelist()
def issue_to_production(name):
	doc = frappe.get_doc("Production Issue Request", name)
	doc.issue_to_production()
	return doc
