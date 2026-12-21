import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class ProductionIssueReturn(Document):
	def validate(self):
		previous = ""
		if getattr(self, "_doc_before_save", None):
			previous = self._doc_before_save.get("workflow_state") or ""
		state = self.workflow_state or "Draft"
		if not self.workflow_state:
			self.workflow_state = "Draft"
		self._validate_lines()
		if state == "Returned" and previous != "Returned":
			self._post_return()

	def _validate_lines(self):
		if not self.items:
			frappe.throw(_("Add at least one issued line to return."))
		allowed = {row["issue_line"]: row for row in returnable_lines(self.production_issue_request)}
		seen = set()
		for row in self.items:
			if not row.issue_line or row.issue_line not in allowed:
				frappe.throw(_("Return lines must come from material already issued on this request."))
			if row.issue_line in seen:
				frappe.throw(_("Lot {0} is on this return twice.").format(row.lot_id))
			seen.add(row.issue_line)
			source = allowed[row.issue_line]
			qty = flt(row.return_quantity)
			if qty <= 0:
				frappe.throw(_("Return quantity must be greater than zero."))
			if qty - flt(source["return_quantity"]) > 0.0001:
				frappe.throw(
					_("Return qty for {0} lot {1} cannot exceed {2}.").format(
						source["item_code"], source["lot_id"], source["return_quantity"]
					)
				)
			row.store_issue = source["store_issue"]
			row.request_line = source["request_line"]
			row.item_code = source["item_code"]
			row.item_name = source["item_name"]
			row.lot_id = source["lot_id"]
			row.location = source["location"]
			row.location_code = source["location_code"]
			row.issued_quantity = source["issued_quantity"]
			row.already_returned = source["already_returned"]
			row.uom = source["uom"]

	def _post_return(self):
		from k95_store.stock.lots import recompute_lot_status
		from k95_store.stock.posting import post_lines

		entries = []
		for row in self.items:
			entries.append(
				{
					"item_code": row.item_code,
					"qty": row.return_quantity,
					"uom": row.uom,
					"batch_no": row.lot_id,
					"warehouse": row.location,
					"incoming_rate": _lot_rate(row.item_code, row.lot_id, row.location),
					"detail_name": row.name,
				}
			)
			current = flt(frappe.db.get_value("Store Issue Item", row.issue_line, "returned_quantity"))
			frappe.db.set_value(
				"Store Issue Item",
				row.issue_line,
				"returned_quantity",
				current + flt(row.return_quantity),
			)
			if row.request_line:
				issued = flt(frappe.db.get_value("Production Issue Request Item", row.request_line, "issued_quantity"))
				frappe.db.set_value(
					"Production Issue Request Item",
					row.request_line,
					"issued_quantity",
					max(0, issued - flt(row.return_quantity)),
				)
		post_lines(self, entries)
		for row in self.items:
			if row.lot_id:
				recompute_lot_status(row.lot_id)
		_refresh_request(self.production_issue_request)


def _bin_code(lot_id, warehouse):
	from k95_store.store.doctype.production_issue_request.production_issue_request import _bin_code as live_bin

	return live_bin(lot_id, warehouse)


def _lot_rate(item_code, lot_id, warehouse):
	rate = frappe.db.sql(
		"""
		select sle.incoming_rate
		from `tabStock Ledger Entry` sle
		left join `tabSerial and Batch Entry` bundle
			on bundle.parent = sle.serial_and_batch_bundle
		where sle.item_code = %s
			and sle.warehouse = %s
			and sle.is_cancelled = 0
			and sle.actual_qty > 0
			and sle.incoming_rate > 0
			and (sle.batch_no = %s or bundle.batch_no = %s)
		order by sle.posting_date desc, sle.posting_time desc, sle.creation desc
		limit 1
		""",
		(item_code, warehouse, lot_id, lot_id),
	)
	return flt(rate[0][0]) if rate else 0


def _refresh_request(name):
	if not name or not frappe.db.exists("Production Issue Request", name):
		return
	doc = frappe.get_doc("Production Issue Request", name)
	requested = 0
	issued_lines = 0
	any_issued = False
	full = True
	for row in doc.material_lines():
		requested += 1
		done = flt(row.issued_quantity)
		need = flt(row.requested_quantity)
		if done > 0.0001:
			any_issued = True
		if need > 0 and done + 0.0001 >= need:
			status = "Issued"
			issued_lines += 1
		elif done > 0.0001:
			status = "Partially Issued"
			full = False
		else:
			status = "Open"
			full = False
		frappe.db.set_value("Production Issue Request Item", row.name, "line_status", status, update_modified=False)
	fill = (issued_lines / requested * 100) if requested else 0
	if not any_issued:
		state = "Accepted"
		status = "accepted"
	elif full:
		state = "Issued"
		status = "issued"
	else:
		state = "Partially Issued"
		status = "partially_issued"
	frappe.db.set_value(
		"Production Issue Request",
		name,
		{
			"workflow_state": state,
			"status": status,
			"lines_requested": requested,
			"lines_issued": issued_lines,
			"fill_rate": fill,
		},
		update_modified=False,
	)


@frappe.whitelist()
def returnable_lines(request):
	if not request:
		return []
	issues = frappe.get_all(
		"Store Issue",
		filters={
			"reference_doctype": "Production Issue Request",
			"reference_number": request,
			"docstatus": 1,
		},
		pluck="name",
		order_by="creation asc",
	)
	out = []
	for issue_name in issues:
		for row in frappe.get_all(
			"Store Issue Item",
			filters={"parent": issue_name},
			fields=[
				"name",
				"item_code",
				"lot_id",
				"location",
				"location_code",
				"issued_quantity",
				"returned_quantity",
				"uom",
				"reservation",
			],
			order_by="idx asc",
		):
			left = flt(row.issued_quantity) - flt(row.returned_quantity)
			if left <= 0.0001:
				continue
			request_line = ""
			if row.reservation:
				request_line = frappe.db.get_value("Store Stock Reservation", row.reservation, "request_line_id") or ""
			out.append(
				{
					"store_issue": issue_name,
					"issue_line": row.name,
					"request_line": request_line,
					"item_code": row.item_code,
					"item_name": frappe.db.get_value("Item", row.item_code, "item_name") or row.item_code,
					"lot_id": row.lot_id,
					"location": row.location,
					"location_code": _bin_code(row.lot_id, row.location) or row.location_code or row.location,
					"issued_quantity": flt(row.issued_quantity),
					"already_returned": flt(row.returned_quantity),
					"return_quantity": left,
					"uom": row.uom,
				}
			)
	return out


@frappe.whitelist()
def open_return(request):
	doc = frappe.get_doc("Production Issue Request", request)
	if (doc.workflow_state or "") not in ("Issued", "Partially Issued"):
		frappe.throw(_("Return is available after material has been issued."))
	existing = frappe.db.get_value(
		"Production Issue Return",
		{
			"production_issue_request": request,
			"workflow_state": ["in", ["Draft", "Waiting for Manager Approval"]],
		},
		"name",
	)
	if existing:
		return existing
	lines = returnable_lines(request)
	if not lines:
		frappe.throw(_("There is no issued quantity left to return."))
	ret = frappe.new_doc("Production Issue Return")
	ret.production_issue_request = request
	ret.workflow_state = "Draft"
	for line in lines:
		ret.append("items", line)
	ret.insert()
	return ret.name
