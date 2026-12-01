import frappe
from frappe import _
from frappe.utils import cint


def validate_item(doc, method=None):
	"""Lock Item setup for the Store inbound process."""
	if not cint(doc.get("custom_lot_required")) and not cint(doc.get("has_batch_no")):
		return

	if cint(doc.get("custom_lot_required")):
		doc.has_batch_no = 1
		doc.is_stock_item = 1
		# Store creates the lot on GRN submit. ERPNext must not invent a second batch id.
		doc.create_new_batch = 0

	# Shelf-life flags drive MFG/expiry on the GRN. Lot alone does not force dates.
	need_dates = cint(doc.get("has_expiry_date"))
	doc.custom_mfg_date_required = need_dates
	doc.custom_expiry_required = need_dates

	if cint(doc.get("custom_qc_required")):
		doc.inspection_required_before_purchase = 1
