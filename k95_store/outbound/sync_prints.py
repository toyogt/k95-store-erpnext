"""One-shot sync for Production Picklist / Receipt print formats."""

import os

import frappe
from frappe.modules.import_file import import_file_by_path


def run():
	base = frappe.get_app_path("k95_store", "store", "print_format")
	files = [
		os.path.join(base, "production_picklist", "production_picklist.json"),
		os.path.join(base, "store_issue_receipt", "store_issue_receipt.json"),
		os.path.join(base, "store_pick_list", "store_pick_list.json"),
		os.path.join(base, "production_issue_request", "production_issue_request.json"),
	]
	for path in files:
		import_file_by_path(path, force=True)
		print("synced", path)
	frappe.clear_cache()
	return "ok"
