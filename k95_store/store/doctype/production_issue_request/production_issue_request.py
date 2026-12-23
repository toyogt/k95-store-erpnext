from io import BytesIO

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from k95_store.outbound.issue import create_reservations
from k95_store.outbound.uom_qty import scale_and_convert
from k95_store.stock.picker import suggest_issue_allocations

def _scan_token(value):
	"""A scan may be the code itself, or a desk URL whose last part is the code."""
	text = (value or "").strip()
	if "/" in text:
		text = text.rstrip("/").split("/")[-1]
	return text.lower()


def _master_qr_code():
	"""Today's master QR. Scanning it confirms the lot and the location."""
	try:
		from k95_store.store.doctype.store_settings.store_settings import current_master_qr

		return (current_master_qr() or "").strip().lower()
	except Exception:
		return ""


def _is_master_scan(value):
	code = _master_qr_code()
	return bool(code) and _scan_token(value) == code


def _scan_bypass():
	"""Which scans Store Settings lets the floor skip."""
	try:
		from k95_store.store.doctype.store_settings.store_settings import get_rules

		rules = get_rules()
	except Exception:
		rules = {}
	if not rules.get("store_qr_scan_bypass"):
		return {"location": False, "item": False, "lot": False}
	location = bool(rules.get("bypass_location_scan"))
	item = bool(rules.get("bypass_item_scan"))
	lot = bool(rules.get("bypass_lot_scan"))
	if not (location or item or lot):
		return {"location": True, "item": True, "lot": True}
	return {"location": location, "item": item, "lot": lot}


_LITRE_UOMS = {"litre", "liter", "litres", "liters", "ltr", "l"}
_PACKAGING_CATEGORIES = {"packaging", "box_type", "cap_type", "container", "label_artwork"}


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


def _serial_parts():
	try:
		from k95_store.store.doctype.store_settings.store_settings import get_rules

		rules = get_rules()
	except Exception:
		rules = {}
	prefix = (rules.get("serial_prefix") or "K95-PIR").strip() or "K95-PIR"
	digits = int(rules.get("serial_digits") or 4)
	return prefix, max(1, min(digits, 8))


def next_production_serial():
	"""Next serial from Store Settings, for example K95-PIR-0001."""
	stem, digits = _serial_parts()
	prefix = f"{stem}-"
	rows = frappe.db.sql(
		"""
		select production_serial
		from `tabProduction Issue Request`
		where production_serial like %s
		""",
		prefix + "%",
	)
	seq = 1
	for (serial,) in rows:
		tail = str(serial or "")[len(prefix) :]
		if tail.isdigit():
			seq = max(seq, int(tail) + 1)
	return f"{prefix}{seq:0{digits}d}"


def _pick_dict(row):
	return {
		"item_code": row.item_code,
		"item_name": row.item_name,
		"material_type": row.material_type,
		"lot_id": row.lot_id,
		"location": row.location,
		"location_code": row.location_code,
		"quantity": row.quantity,
		"unit_cost": row.unit_cost,
		"amount": row.amount,
		"reservation": row.reservation,
		"confirm_item": row.confirm_item,
		"confirm_lot": row.confirm_lot,
		"confirm_location": row.confirm_location,
		"verified": row.verified,
	}


def _line_name_for(doc, item_code):
	for row in doc.material_lines():
		if row.item_code == item_code and row.name:
			return row.name
	return None


def _line_dict(row):
	return {
		"item_code": row.item_code,
		"material_type": row.material_type or "Ingredient",
		"recipe_uom": row.recipe_uom,
		"recipe_quantity": row.recipe_quantity,
		"uom": row.uom,
		"requested_quantity": row.requested_quantity,
		"display_quantity": row.display_quantity,
		"display_uom": row.display_uom,
		"issue_quantity": row.issue_quantity,
		"issued_quantity": row.issued_quantity,
		"line_cost": getattr(row, "line_cost", None),
		"line_status": getattr(row, "line_status", None),
		"partial_remark": getattr(row, "partial_remark", None),
		"lot_allocations": row.lot_allocations,
		"lot_id": getattr(row, "lot_id", None),
		"lot_location": getattr(row, "lot_location", None),
		"supplier": getattr(row, "supplier", None),
		"manufacturing_date": getattr(row, "manufacturing_date", None),
		"expiry_date": getattr(row, "expiry_date", None),
		"scan_status": getattr(row, "scan_status", None),
		"pick_method": getattr(row, "pick_method", None),
	}


def _material_type(bom_line):
	role = (bom_line.get("custom_material_role") or "").strip()
	if role in ("Ingredient", "Packaging"):
		return role
	category = frappe.db.get_value("Item", bom_line.item_code, "custom_item_category") or ""
	if category in _PACKAGING_CATEGORIES:
		return "Packaging"
	return "Ingredient"


def _bin_code(lot_id, warehouse):
	"""Live bin for this lot in this warehouse: transfer, then putaway, then opening stock."""
	if not lot_id or not warehouse:
		return ""
	transfer = frappe.db.sql(
		"""
		select to_store_location
		from `tabStore Transfer`
		where docstatus = 1 and lot_id = %s and to_location = %s
			and ifnull(to_store_location, '') != ''
		order by modified desc
		limit 1
		""",
		(lot_id, warehouse),
	)
	putaway = frappe.db.sql(
		"""
		select child.store_location
		from `tabStore Putaway Item` child
		inner join `tabStore Putaway` parent on parent.name = child.parent
		where parent.docstatus = 1 and child.lot_id = %s and child.location = %s
			and ifnull(child.store_location, '') != ''
		order by parent.modified desc
		limit 1
		""",
		(lot_id, warehouse),
	)
	opening = frappe.db.sql(
		"""
		select store_location
		from `tabStore Opening Stock`
		where docstatus = 1 and lot_id = %s and location = %s
			and ifnull(store_location, '') != ''
		order by modified desc
		limit 1
		""",
		(lot_id, warehouse),
	)
	link = ""
	for found in (transfer, putaway, opening):
		if found and found[0][0]:
			link = found[0][0]
			break
	if link:
		return frappe.db.get_value("Store Location", link, "location_code") or link
	return (
		frappe.db.get_value("Warehouse", warehouse, "custom_location_code")
		or warehouse
	)


def _lot_rate(lot_id, warehouse):
	"""Unit cost from inward stock of this lot in this warehouse."""
	if not lot_id or not warehouse:
		return 0
	row = frappe.db.sql(
		"""
		select
			sum(case when bundle.qty > 0 then bundle.qty * ifnull(sle.incoming_rate, 0) else 0 end) as val,
			sum(case when bundle.qty > 0 then bundle.qty else 0 end) as qty
		from `tabSerial and Batch Entry` bundle
		inner join `tabStock Ledger Entry` sle
			on sle.serial_and_batch_bundle = bundle.parent and sle.is_cancelled = 0
		where bundle.batch_no = %s
			and ifnull(bundle.warehouse, sle.warehouse) = %s
		""",
		(lot_id, warehouse),
		as_dict=True,
	)
	if row and flt(row[0].qty):
		return flt(row[0].val) / flt(row[0].qty)
	opening = frappe.db.get_value(
		"Store Opening Stock",
		{"lot_id": lot_id, "location": warehouse, "docstatus": 1},
		"unit_cost",
	)
	return flt(opening)


def _partial_issue_allowed():
	"""Store Settings decides whether a short line can leave Picking."""
	try:
		from k95_store.store.doctype.store_settings.store_settings import get_rules

		return bool(get_rules().get("allow_partial_issue"))
	except Exception:
		return False


def _join_values(values):
	seen = []
	for value in values:
		text = str(value or "").strip()
		if text and text not in seen:
			seen.append(text)
	return ", ".join(seen)


def _scan_label(total, scanned):
	if not total:
		return ""
	if scanned >= total:
		return "Scanned"
	if scanned:
		return "Partial"
	return "Not scanned"


class ProductionIssueRequest(Document):
	def onload(self):
		self._refresh_line_display()

	def validate(self):
		self._assign_serial()
		self._validate_unique_serial()
		previous = ""
		if getattr(self, "_doc_before_save", None):
			previous = self._doc_before_save.get("workflow_state") or ""
		state = self.workflow_state or ""
		self._split_legacy_items()
		if state in ("", "Draft"):
			self.fill_from_bom()
		elif self._request_changed() and previous not in ("", "Draft"):
			frappe.throw(_("The batch, litres, or recipe cannot change after the request has left the requester."))
		self._block_lot_edits()
		if state and state != previous:
			self._on_state(previous, state)
		self._check_confirms()
		self._compress_proofs()
		self._price_picks()
		self._price_lines()
		self._refresh_line_status()
		self._mark_partial_flag()
		self._refresh_line_display()

	def before_insert(self):
		self._assign_serial()

	def _assign_serial(self):
		if (self.production_serial or "").strip():
			return
		for _ in range(8):
			serial = next_production_serial()
			if not frappe.db.exists("Production Issue Request", {"production_serial": serial}):
				self.production_serial = serial
				return
		frappe.throw(_("Could not assign a production serial. Save again."))

	def _validate_unique_serial(self):
		serial = (self.production_serial or "").strip()
		self.production_serial = serial
		if not serial:
			frappe.throw(_("Production Serial is required."))
		duplicate = frappe.db.exists(
			"Production Issue Request",
			{"production_serial": serial, "name": ["!=", self.name]},
		)
		if not duplicate:
			return
		if self.is_new():
			self.production_serial = ""
			self._assign_serial()
			return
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
			or self.has_value_changed("finished_item")
		)

	def material_lines(self):
		rows = list(self.get("ingredients") or []) + list(self.get("packaging") or [])
		if rows:
			return rows
		return list(self.get("items") or [])

	def _split_legacy_items(self):
		if self.get("ingredients") or self.get("packaging") or not self.get("items"):
			return
		ingredients = []
		packaging = []
		for row in self.items:
			target = packaging if row.material_type == "Packaging" else ingredients
			target.append(_line_dict(row))
		self.set("ingredients", ingredients)
		self.set("packaging", packaging)
		self.set("items", [])

	def fill_from_bom(self):
		if not self.bom or not self.request_qty:
			if not self.bom:
				self.set("ingredients", [])
				self.set("packaging", [])
				self.set("items", [])
			return
		bom = frappe.get_doc("BOM", self.bom)
		if not bom.is_active or bom.docstatus != 1:
			frappe.throw(_("Recipe {0} is not an active submitted recipe.").format(bom.name))
		if self.finished_item and bom.item != self.finished_item:
			frappe.throw(
				_("Recipe {0} is for {1}, not {2}.").format(bom.name, bom.item, self.finished_item)
			)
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
		self.calculated_bottles = flt(batches * bottles_per_batch, precision) if bottles_per_batch else 0
		self.batch_size = self.calculated_batches
		if self.material_lines() and not self.is_new() and not self._request_changed():
			self._backfill_material_types(bom)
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
					"material_type": _material_type(line),
					"recipe_uom": converted["recipe_uom"],
					"recipe_quantity": converted["recipe_quantity"],
					"uom": converted["uom"],
					"requested_quantity": converted["requested_quantity"],
					"display_quantity": converted["display_quantity"],
					"display_uom": converted["display_uom"],
					"issue_quantity": converted["requested_quantity"],
				}
			)
		ingredients = []
		packaging = []
		for row in rows:
			if row["material_type"] == "Packaging":
				packaging.append(row)
			else:
				ingredients.append(row)
		self.set("ingredients", ingredients)
		self.set("packaging", packaging)
		self.set("items", [])

	def _backfill_material_types(self, bom):
		by_item = {}
		for line in bom.items:
			by_item.setdefault(line.item_code, _material_type(line))
		for row in self.material_lines():
			if not row.material_type:
				row.material_type = by_item.get(row.item_code) or "Ingredient"

	def _on_state(self, previous, state):
		if state == "Submitted":
			if not self.material_lines():
				frappe.throw(_("Add a recipe and a quantity before submitting the request."))
			self.status = "sent_to_store"
		elif state == "Accepted":
			self.status = "accepted"
		elif state == "Picking":
			if previous == "Quality Review":
				for row in self.picks:
					row.confirm_item = ""
					row.confirm_lot = ""
					row.confirm_location = ""
					row.verified = 0
				self.quality_status = "Sent Back"
			else:
				self._suggest_lots()
			self.status = "picking"
		elif state == "Packed":
			self._require_verified()
			self._reserve_suggested()
			self._require_complete_pick()
			self.status = "picking_done"
		elif state == "Pick Confirmed":
			self._require_verified()
			self._reserve_suggested()
			self._require_complete_pick()
			self.status = "picking_done"
		elif state == "Quality Review":
			self._require_verified()
			self.quality_status = "Pending"
			self.status = "picking_done"
		elif state == "Approved":
			if not self.proofs:
				frappe.throw(_("Add a photo of the picked material, save, then approve."))
			self._require_assigned_quality()
			self.quality_status = "Approved"
			self.status = "picking_done"
		elif state in ("Issued", "Partially Issued"):
			if state == "Partially Issued" and not _partial_issue_allowed():
				frappe.throw(
					_("Partial issue is off in Store Settings. Pack the full quantity, or turn Allow Partial Issue on.")
				)
			self._require_partial_remarks()
			self._require_manager_for_partial()
			self._post_issue()
			self.status = "partially_issued" if state == "Partially Issued" else "issued"
		elif state == "Closed":
			if not (self.close_remarks or "").strip():
				frappe.throw(_("A remark is required to close the request."))
			self._release_reservations()
			self.status = "closed"
		elif state == "Draft":
			self.status = "draft"
		elif state == "Cancelled":
			self._release_reservations()
			self.status = "cancelled"

	def _open_lines(self):
		lines = []
		for row in self.material_lines():
			if (row.line_status or "") == "Issued":
				continue
			if flt(row.issued_quantity) + 0.0001 >= flt(row.requested_quantity) > 0:
				continue
			lines.append(row)
		return lines

	def _suggest_lots(self):
		"""Show lots. Do not reserve them yet."""
		from k95_store.store.doctype.store_settings.store_settings import get_rules, warehouses_for

		lines = self._open_lines()
		if not lines:
			frappe.throw(_("Every line is already issued."))
		rules = get_rules()
		warn_days = int(rules.get("near_expiry_days") or 3)
		warnings = []
		short = []
		any_stock = False
		from frappe.utils import date_diff, getdate, nowdate

		for row in lines:
			gap = flt(row.requested_quantity) - flt(row.issued_quantity) - _active_reserved(self.name, row.name)
			if gap <= 0.0001:
				continue
			allocations = suggest_issue_allocations(
				row.item_code,
				gap,
				allow_short=True,
				warehouse_order=warehouses_for(row.material_type or "Ingredient"),
			)
			if not allocations:
				short.append(row.item_code)
				row.lot_allocations = None
				continue
			any_stock = True
			covered = sum(flt(alloc.quantity) for alloc in allocations)
			if covered + 0.0001 < gap:
				short.append(row.item_code)
			for alloc in allocations:
				if alloc.expiry_date and 0 <= date_diff(getdate(alloc.expiry_date), getdate(nowdate())) <= warn_days:
					warnings.append(f"{alloc.lot_id} ({alloc.expiry_date})")
			row.lot_allocations = frappe.as_json(allocations)
		if not any_stock:
			frappe.throw(_("Packing starts only when at least one open line has free stock."))
		if short and not _partial_issue_allowed():
			frappe.throw(
				_(
					"Picking stops until every open line has its full quantity. Short: {0}. Turn on Allow Partial Issue in Store Settings to pack a short line."
				).format(", ".join(short))
			)
		self._set_picks_from_lines()
		if warnings:
			frappe.msgprint(
				_("Near expiry: {0}").format(", ".join(warnings)),
				indicator="orange",
				title=_("Near expiry"),
			)
		if short:
			frappe.msgprint(
				_("These lines are short. The rest can be packed when stock is added: {0}").format(", ".join(short)),
				indicator="orange",
			)

	def _set_picks_from_lines(self):
		previous = {}
		for row in self.picks:
			if not row.reservation:
				previous[(row.item_code, row.lot_id, row.location)] = row
		rows = []
		for line in self._open_lines():
			raw = line.lot_allocations
			if not raw:
				continue
			allocations = frappe.parse_json(raw) or []
			for alloc in allocations:
				old = previous.get((line.item_code, alloc.get("lot_id"), alloc.get("warehouse")))
				rows.append(
					{
						"item_code": line.item_code,
						"item_name": frappe.db.get_value("Item", line.item_code, "item_name"),
						"material_type": line.material_type or "Ingredient",
						"lot_id": alloc.get("lot_id"),
						"location": alloc.get("warehouse"),
						"location_code": _bin_code(alloc.get("lot_id"), alloc.get("warehouse")) or alloc.get("location_code"),
						"quantity": alloc.get("quantity"),
						"unit_cost": _lot_rate(alloc.get("lot_id"), alloc.get("warehouse")),
						"confirm_item": old.confirm_item if old else "",
						"confirm_lot": old.confirm_lot if old else "",
						"confirm_location": old.confirm_location if old else "",
					}
				)
		kept = []
		for row in self.picks:
			if row.reservation:
				kept.append(_pick_dict(row))
		self.set("picks", kept + rows)

	def _reserve_suggested(self):
		"""Reserve the suggested lots from live stock. A short lot takes the rest from the next lot."""
		from k95_store.stock.picker import get_reserved_qty
		from erpnext.stock.doctype.batch.batch import get_batch_qty
		from k95_store.store.doctype.store_settings.store_settings import warehouses_for

		rebuilt = []
		for pick in list(self.picks):
			if pick.reservation:
				rebuilt.append(_pick_dict(pick))
				continue
			on_hand = flt(get_batch_qty(pick.lot_id, pick.location) or 0)
			available = max(0, on_hand - get_reserved_qty(pick.lot_id, pick.location))
			take = min(flt(pick.quantity), available)
			remainder = flt(pick.quantity) - take
			line_name = _line_name_for(self, pick.item_code)
			if take > 0.0001:
				created = create_reservations(
					"Production Issue Request",
					self.name,
					[frappe._dict(item_code=pick.item_code, lot_id=pick.lot_id, warehouse=pick.location, quantity=take)],
					request_line=line_name,
				)
				data = _pick_dict(pick)
				data["quantity"] = take
				data["reservation"] = created[0].name if created else None
				rebuilt.append(data)
			if remainder > 0.0001:
				more = suggest_issue_allocations(
					pick.item_code,
					remainder,
					allow_short=True,
					warehouse_order=warehouses_for(pick.material_type or "Ingredient"),
					exclude_lots=[pick.lot_id],
				)
				for alloc in more:
					created = create_reservations(
						"Production Issue Request",
						self.name,
						[frappe._dict(item_code=pick.item_code, lot_id=alloc.lot_id, warehouse=alloc.warehouse, quantity=alloc.quantity)],
						request_line=line_name,
					)
					rebuilt.append(
						{
							"item_code": pick.item_code,
							"item_name": pick.item_name,
							"material_type": pick.material_type,
							"lot_id": alloc.lot_id,
							"location": alloc.warehouse,
							"location_code": _bin_code(alloc.lot_id, alloc.warehouse) or alloc.location_code,
							"quantity": alloc.quantity,
							"unit_cost": _lot_rate(alloc.lot_id, alloc.warehouse),
							"reservation": created[0].name if created else None,
						}
					)
		if not any(row.get("reservation") for row in rebuilt):
			frappe.throw(_("Nothing could be reserved. Add stock and mark packed again."))
		self.set("picks", rebuilt)

	def _require_complete_pick(self):
		"""With partial issue off, every open line must be covered before packing."""
		if _partial_issue_allowed():
			return
		short = []
		for row in self.material_lines():
			need = flt(row.requested_quantity) - flt(row.issued_quantity)
			if need <= 0.0001:
				continue
			held = sum(flt(pick.quantity) for pick in self.picks if pick.item_code == row.item_code)
			if held + 0.0001 < need:
				short.append(row.item_code)
		if short:
			frappe.throw(
				_(
					"Confirm Packing stops until every line is fully picked. Short: {0}. Turn on Allow Partial Issue in Store Settings to pack a short line."
				).format(", ".join(short))
			)

	def _refresh_line_display(self):
		"""Show the chosen lots on the recipe line. Does not change stock."""
		from k95_store.outbound.print_helpers import _lot_meta

		picks_by_item = {}
		for pick in self.picks or []:
			picks_by_item.setdefault(pick.item_code, []).append(pick)
		for line in self.material_lines():
			picks = picks_by_item.get(line.item_code) or []
			raw = frappe.parse_json(line.lot_allocations) if line.lot_allocations else []
			allocs = {row.get("lot_id"): row for row in (raw or []) if row.get("lot_id")}
			sources = picks or list(allocs.values())
			lots, places, suppliers, mfgs, expiries, methods = [], [], [], [], [], []
			scanned = 0
			for source in sources:
				if isinstance(source, dict):
					lot = source.get("lot_id")
					place = source.get("location_code") or source.get("warehouse")
					method = source.get("method")
					verified = 0
				else:
					lot = source.lot_id
					place = source.location_code or source.location
					method = (allocs.get(lot) or {}).get("method")
					verified = source.verified
				meta = _lot_meta(lot)
				lots.append(lot)
				places.append(place)
				suppliers.append(meta.get("supplier"))
				mfgs.append(meta.get("mfg"))
				expiries.append(meta.get("expiry") or (source.get("expiry_date") if isinstance(source, dict) else ""))
				methods.append(method or meta.get("method"))
				if verified:
					scanned += 1
			line.lot_id = _join_values(lots)
			line.lot_location = _join_values(places)
			line.supplier = _join_values(suppliers)
			line.manufacturing_date = _join_values(mfgs)
			line.expiry_date = _join_values(expiries)
			line.pick_method = _join_values(methods)
			line.scan_status = _scan_label(len(sources), scanned)

	def _sync_picks(self):
		reservations = frappe.get_all(
			"Store Stock Reservation",
			filters={
				"reference_doctype": "Production Issue Request",
				"reference_number": self.name,
				"status": "ACTIVE",
			},
			fields=["name", "item_code", "lot_id", "location", "location_code", "quantity", "request_line_id"],
		)
		previous = {row.reservation: row for row in self.picks if row.reservation}
		rows = []
		for res in reservations:
			old = previous.get(res.name)
			code = _bin_code(res.lot_id, res.location) or res.location_code or res.location
			rate = _lot_rate(res.lot_id, res.location)
			material = ""
			if res.request_line_id:
				material = frappe.db.get_value(
					"Production Issue Request Item", res.request_line_id, "material_type"
				)
			rows.append(
				{
					"item_code": res.item_code,
					"item_name": frappe.db.get_value("Item", res.item_code, "item_name"),
					"material_type": material or "Ingredient",
					"lot_id": res.lot_id,
					"location": res.location,
					"location_code": code,
					"quantity": res.quantity,
					"unit_cost": rate,
					"amount": flt(res.quantity) * flt(rate),
					"reservation": res.name,
					"confirm_item": old.confirm_item if old else "",
					"confirm_lot": old.confirm_lot if old else "",
					"confirm_location": old.confirm_location if old else "",
				}
			)
		self.set("picks", rows)

	def _check_confirms(self):
		skip = bool(getattr(frappe.flags, "k95_skip_pick_scans", False))
		bypass = _scan_bypass()
		for row in self.picks:
			master = _is_master_scan(row.confirm_lot) or _is_master_scan(row.confirm_location)
			if skip or bypass["location"] or master:
				row.confirm_location = row.confirm_location or row.location_code or row.location
			if skip or bypass["lot"] or master:
				row.confirm_lot = row.confirm_lot or row.lot_id
			lot_ok = (
				skip
				or bypass["lot"]
				or master
				or _scan_token(row.confirm_lot) == (row.lot_id or "").strip().lower()
			)
			place = _scan_token(row.confirm_location)
			expected = {
				(row.location_code or "").strip().lower(),
				(row.location or "").strip().lower(),
			}
			expected.discard("")
			place_ok = skip or bypass["location"] or master or (place and place in expected)
			row.verified = 1 if lot_ok and place_ok else 0

	def _require_verified(self):
		if getattr(frappe.flags, "k95_skip_pick_scans", False):
			self._check_confirms()
			return
		self._check_confirms()
		missing = [
			row.lot_id or row.item_code
			for row in self.picks
			if not row.verified
		]
		if not self.picks:
			frappe.throw(_("Start picking so the lots and places are chosen before they are confirmed."))
		if missing:
			frappe.throw(
				_("Scan the lot and the location for {0} before this pick can go to quality. Save those scans, then continue.").format(
					", ".join(missing)
				)
			)

	def _require_assigned_quality(self):
		user = frappe.session.user
		roles = set(frappe.get_roles(user))
		if user in ("Administrator", self.qc_user):
			return
		if roles.intersection({"System Manager", "Recipe Quality Approver", "Quality Officer"}):
			return
		frappe.throw(_("Only a Recipe Quality Approver can approve this request."))

	def _compress_proofs(self):
		for row in self.proofs or []:
			url = (row.image or "").strip()
			if not url or "-qc.jpg" in url:
				continue
			compressed = _compress_proof_file(url, self)
			if compressed and compressed != url:
				row.image = compressed
				_drop_unused_proof_file(url, row.name)

	def _price_picks(self):
		for row in self.picks:
			if not flt(row.unit_cost) and row.lot_id and row.location:
				row.unit_cost = _lot_rate(row.lot_id, row.location)
			row.amount = flt(row.quantity) * flt(row.unit_cost)

	def _price_lines(self):
		totals = {}
		for pick in self.picks:
			totals[pick.item_code] = totals.get(pick.item_code, 0) + flt(pick.amount)
		seen = set()
		for row in self.material_lines():
			if row.item_code in seen:
				row.line_cost = 0
				continue
			seen.add(row.item_code)
			row.line_cost = flt(totals.get(row.item_code))
		self.material_cost = sum(flt(row.line_cost) for row in self.material_lines())

	def _post_issue(self):
		self._require_verified()
		if not self.proofs:
			frappe.throw(_("Add a photo of the picked material before issuing."))
		for name in frappe.get_all(
			"Store Issue",
			filters={
				"reference_doctype": "Production Issue Request",
				"reference_number": self.name,
				"docstatus": 0,
			},
			pluck="name",
		):
			frappe.delete_doc("Store Issue", name, force=1, ignore_permissions=True)
		issue = frappe.new_doc("Store Issue")
		issue.issue_type = "production"
		issue.reference_doctype = "Production Issue Request"
		issue.reference_number = self.name
		issue.quality_status = "approved"
		issue.quality_by = self.qc_user or frappe.session.user
		issue.quality_at = now_datetime()
		issue.status = "quality_approved"
		for row in self.picks:
			if row.reservation and frappe.db.get_value("Store Stock Reservation", row.reservation, "status") != "ACTIVE":
				continue
			uom = None
			if row.reservation:
				line = frappe.db.get_value("Store Stock Reservation", row.reservation, "request_line_id")
				if line:
					uom = frappe.db.get_value("Production Issue Request Item", line, "uom")
			issue.append(
				"items",
				{
					"item_code": row.item_code,
					"uom": uom,
					"lot_id": row.lot_id,
					"location": row.location,
					"requested_quantity": row.quantity,
					"issued_quantity": row.quantity,
					"reservation": row.reservation,
				},
			)
		for proof in self.proofs:
			if proof.image:
				issue.append("photos", {"image": proof.image})
		if not issue.items:
			frappe.throw(_("Nothing is left to issue."))
		issue.insert(ignore_permissions=True)
		issue.flags.ignore_permissions = True
		issue.submit()
		self.store_issue = issue.name
		self.quality_status = "Approved"
		self.status = "issued"
		for row in self.material_lines():
			if row.name:
				row.issued_quantity = flt(
					frappe.db.get_value("Production Issue Request Item", row.name, "issued_quantity")
				)
		_notify_leftovers(issue)

	def _short_lines(self):
		short = []
		for row in self.material_lines():
			if flt(row.issued_quantity) + 0.0001 >= flt(row.requested_quantity):
				continue
			held = flt(row.issued_quantity) + _active_reserved(self.name, row.name)
			if held + 0.0001 < flt(row.requested_quantity):
				short.append(row.item_code)
		return short

	def _require_partial_remarks(self):
		if self._short_lines() and not (self.remarks or "").strip():
			frappe.throw(_("Write one remark for the short lines before issuing."))

	def _require_manager_for_partial(self):
		if not self._short_lines():
			return
		roles = set(frappe.get_roles())
		if frappe.session.user == "Administrator" or roles.intersection({"Store Manager", "System Manager"}):
			return
		frappe.throw(_("Only the Store Manager can issue a short request."))

	def _refresh_line_status(self):
		requested = 0
		issued_lines = 0
		for row in self.material_lines():
			requested += 1
			done = flt(row.issued_quantity)
			need = flt(row.requested_quantity)
			if need > 0 and done + 0.0001 >= need:
				row.line_status = "Issued"
				issued_lines += 1
			elif done > 0.0001:
				row.line_status = "Partially Issued"
			else:
				row.line_status = "Open"
		self.lines_requested = requested
		self.lines_issued = issued_lines
		self.fill_rate = (issued_lines / requested * 100) if requested else 0

	def _mark_partial_flag(self):
		partial = False
		for row in self.material_lines():
			if flt(row.issued_quantity) + 0.0001 >= flt(row.requested_quantity):
				continue
			if flt(row.issued_quantity) + _active_reserved(self.name, row.name) + 0.0001 < flt(row.requested_quantity):
				partial = True
		self.will_partial = 1 if partial else 0

	def _block_lot_edits(self):
		previous = getattr(self, "_doc_before_save", None)
		if not previous:
			return
		before = {row.name: row.lot_id for row in (previous.get("picks") or []) if row.name}
		changed = False
		for row in self.picks:
			if row.name and before.get(row.name) and before.get(row.name) != row.lot_id:
				changed = True
		if not changed:
			return
		if (self.workflow_state or "") in ("Quality Review", "Approved", "Issued", "Partially Issued", "Closed"):
			frappe.throw(_("Lots cannot change after quality approval."))
		roles = set(frappe.get_roles())
		if not roles.intersection({"Store Manager", "System Manager"}) and frappe.session.user != "Administrator":
			frappe.throw(_("Only the Store Manager can change the selected lot."))

	def _return_latest_issue(self):
		name = frappe.db.get_value(
			"Store Issue",
			{"reference_doctype": "Production Issue Request", "reference_number": self.name, "docstatus": 1},
			"name",
			order_by="creation desc",
		)
		if not name:
			frappe.throw(_("There is no issued material to return."))
		issue = frappe.get_doc("Store Issue", name)
		issue.flags.ignore_permissions = True
		issue.cancel()
		for row in self.material_lines():
			if row.name:
				row.issued_quantity = flt(
					frappe.db.get_value("Production Issue Request Item", row.name, "issued_quantity")
				)
		self.store_issue = None

	def _release_reservations(self):
		if not self.name:
			return
		for name in frappe.get_all(
			"Store Stock Reservation",
			filters={
				"reference_doctype": "Production Issue Request",
				"reference_number": self.name,
				"status": "ACTIVE",
			},
			pluck="name",
		):
			frappe.db.set_value(
				"Store Stock Reservation",
				name,
				{"status": "RELEASED", "quantity": 0},
				update_modified=False,
			)

	def send_to_store(self):
		self.workflow_state = "Submitted"
		self.save()

	def start_picking(self):
		self.workflow_state = "Picking"
		self.save()

	def issue_to_production(self):
		frappe.throw(
			_("Use the workflow actions: Submit, Accept, Start Picking, Confirm Packing, Send for Quality Check, Approve, then Issue.")
		)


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


def _compress_proof_file(file_url, doc):
	"""Shrink a quality photo so the phone upload and the stored file stay small."""
	try:
		from PIL import Image, ImageOps
	except ImportError:
		return file_url

	file_name = frappe.db.get_value("File", {"file_url": file_url}, "name")
	if not file_name:
		return file_url
	file_doc = frappe.get_doc("File", file_name)
	try:
		raw = file_doc.get_content()
		image = Image.open(BytesIO(raw))
		image = ImageOps.exif_transpose(image)
		if image.mode != "RGB":
			image = image.convert("RGB")
		longest = max(image.width, image.height)
		if longest > 1600:
			resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS")
			image.thumbnail((1600, 1600), resample)
		buffer = BytesIO()
		image.save(buffer, format="JPEG", quality=72, optimize=True)
		content = buffer.getvalue()
		name = (file_doc.file_name or "").lower()
		if len(content) >= len(raw) and longest <= 1600 and name.endswith((".jpg", ".jpeg")):
			return file_url
		base = (file_doc.file_name or "quality").rsplit(".", 1)[0]
		saved = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"{base}-qc.jpg",
				"is_private": 1,
				"content": content,
				"attached_to_doctype": doc.doctype,
				"attached_to_name": None if doc.is_new() else doc.name,
			}
		)
		saved.save(ignore_permissions=True)
		return saved.file_url
	except Exception:
		frappe.log_error(title="Quality photo compress")
		return file_url


def _drop_unused_proof_file(file_url, keep_row=None):
	filters = {"image": file_url}
	if keep_row:
		filters["name"] = ["!=", keep_row]
	if frappe.db.exists("Production Issue Proof", filters):
		return
	if frappe.db.exists("Store Issue Photo", {"image": file_url}):
		return
	name = frappe.db.get_value("File", {"file_url": file_url}, "name")
	if name:
		frappe.delete_doc("File", name, ignore_permissions=True, force=1)


@frappe.whitelist()
def next_production_serial_preview():
	return next_production_serial()


@frappe.whitelist()
def current_master_qr():
	from k95_store.store.doctype.store_settings.store_settings import current_master_qr as master_qr

	return master_qr()


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def quality_user_query(doctype, txt, searchfield, start, page_len, filters):
	return frappe.db.sql(
		"""
		select user.name, user.full_name
		from `tabUser` user
		inner join `tabHas Role` role on role.parent = user.name and role.parenttype = 'User'
		where role.role in ('Quality Officer', 'Recipe Quality Approver')
			and user.enabled = 1
			and user.name not in ('Guest', 'Administrator')
			and (user.name like %(txt)s or user.full_name like %(txt)s)
		order by user.full_name
		limit %(page_len)s offset %(start)s
		""",
		{"txt": f"%{txt}%", "start": start, "page_len": page_len},
	)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def finished_item_query(doctype, txt, searchfield, start, page_len, filters):
	return frappe.db.sql(
		"""
		select distinct bom.item, item.item_name
		from `tabBOM` bom
		inner join `tabItem` item on item.name = bom.item
		where bom.docstatus = 1 and bom.is_active = 1
			and (bom.item like %(txt)s or item.item_name like %(txt)s)
		order by item.item_name
		limit %(page_len)s offset %(start)s
		""",
		{"txt": f"%{txt}%", "start": start, "page_len": page_len},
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
