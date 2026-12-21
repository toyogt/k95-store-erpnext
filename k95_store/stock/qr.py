"""Generate printable QR images for Store Location, Lot (Batch), and documents."""

from base64 import b64encode
from io import BytesIO

import frappe
from frappe import _
from frappe.utils import formatdate, get_url
from frappe.utils.file_manager import save_file


def make_qr_png_bytes(payload, scale=8):
	"""Sharp print-ready QR with quiet zone for scanners."""
	from pyqrcode import create as qrcreate

	stream = BytesIO()
	# error='M' balances density and damage tolerance for warehouse stickers
	qrcreate(frappe.as_unicode(payload or "").strip(), error="M").png(
		stream,
		scale=scale,
		module_color=[17, 17, 17, 255],
		background=[255, 255, 255, 255],
		quiet_zone=3,
	)
	return stream.getvalue()


def qr_data_uri(payload, scale=6):
	"""Inline PNG for print formats (no File attach needed)."""
	png = make_qr_png_bytes(payload, scale=scale)
	return "data:image/png;base64," + b64encode(png).decode()


def document_url(doctype, name):
	"""Desk URL a phone/scanner can open after login."""
	route = frappe.scrub(doctype).replace("_", "-")
	return get_url(f"/app/{route}/{name}")


def document_qr_data_uri(doctype, name, scale=5):
	return qr_data_uri(document_url(doctype, name), scale=scale)


def attach_qr_png(doctype, name, fieldname, payload, file_name=None):
	"""Create/replace a private File attached to the document field."""
	payload = frappe.as_unicode(payload or "").strip()
	if not payload or not name:
		return None
	file_name = file_name or f"{doctype}-{name}-qr.png".replace(" ", "-")
	for old in frappe.get_all(
		"File",
		filters={
			"attached_to_doctype": doctype,
			"attached_to_name": name,
			"attached_to_field": fieldname,
		},
		pluck="name",
	):
		frappe.delete_doc("File", old, ignore_permissions=True, force=1)

	file_doc = save_file(
		file_name,
		make_qr_png_bytes(payload),
		doctype,
		name,
		decode=False,
		is_private=1,
		df=fieldname,
	)
	frappe.db.set_value(doctype, name, fieldname, file_doc.file_url, update_modified=False)
	return file_doc.file_url


def ensure_store_location_qr(doc):
	payload = frappe.as_unicode(doc.get("qr_code") or doc.get("location_code") or doc.name).strip()
	doc.qr_code = payload
	if doc.meta.has_field("qr_image") and not doc.is_new():
		attach_qr_png("Store Location", doc.name, "qr_image", payload, f"LOC-{payload}-qr.png")


def ensure_lot_qr(doc):
	payload = frappe.as_unicode(doc.get("batch_id") or doc.name).strip()
	if doc.meta.has_field("custom_qr_code"):
		doc.custom_qr_code = payload
		if not doc.is_new():
			doc.db_set("custom_qr_code", payload, update_modified=False)
	if doc.meta.has_field("custom_qr_image") and not doc.is_new():
		attach_qr_png("Batch", doc.name, "custom_qr_image", payload, f"LOT-{payload}-qr.png")


@frappe.whitelist()
def regenerate_store_location_qr(name):
	doc = frappe.get_doc("Store Location", name)
	doc.qr_code = doc.location_code or doc.name
	doc.db_set("qr_code", doc.qr_code, update_modified=False)
	url = attach_qr_png(
		"Store Location",
		doc.name,
		"qr_image",
		doc.qr_code,
		f"LOC-{doc.qr_code}-qr.png",
	)
	return {"qr_code": doc.qr_code, "qr_image": url}


BULK_QR_LIMIT = 80
BULK_QR_FORMATS = {
	"Batch": "Lot Label",
	"Store Location": "Store Location Label",
}


@frappe.whitelist()
def download_bulk_qr(doctype, names):
	"""One 4x6 PDF with a sticker page for each selected lot or location."""
	from io import BytesIO

	from pypdf import PdfReader, PdfWriter

	doctype = (doctype or "").strip()
	if doctype not in BULK_QR_FORMATS:
		frappe.throw(_("Bulk QR stickers are for lots and store locations."))
	if isinstance(names, str):
		names = frappe.parse_json(names)
	clean = []
	for name in names or []:
		name = (name or "").strip()
		if name and name not in clean:
			clean.append(name)
	if not clean:
		frappe.throw(_("Select at least one row."))
	if len(clean) > BULK_QR_LIMIT:
		frappe.throw(_("Download at most {0} stickers at a time.").format(BULK_QR_LIMIT))

	writer = PdfWriter()
	for name in clean:
		if not frappe.db.exists(doctype, name):
			frappe.throw(_("{0} {1} was not found.").format(doctype, name))
		if not frappe.has_permission(doctype, "read", doc=name):
			frappe.throw(_("You cannot read {0}.").format(name))
		if doctype == "Batch":
			regenerate_lot_qr(name)
		else:
			regenerate_store_location_qr(name)
		html = frappe.get_print(
			doctype,
			name,
			BULK_QR_FORMATS[doctype],
			no_letterhead=1,
		)
		pdf = frappe.utils.pdf.get_pdf(
			_label_html_for_pdf(html),
			options={
				"page-width": "4in",
				"page-height": "6in",
				"margin-top": "0",
				"margin-bottom": "0",
				"margin-left": "0",
				"margin-right": "0",
			},
		)
		reader = PdfReader(BytesIO(pdf))
		for page in reader.pages:
			writer.add_page(page)

	out = BytesIO()
	writer.write(out)
	label = "lot" if doctype == "Batch" else "location"
	frappe.local.response.filename = f"{label}-qr-stickers.pdf"
	frappe.local.response.filecontent = out.getvalue()
	frappe.local.response.type = "download"


@frappe.whitelist()
def regenerate_lot_qr(name):
	doc = frappe.get_doc("Batch", name)
	ensure_lot_qr(doc)
	return {
		"qr_code": doc.get("custom_qr_code"),
		"qr_image": frappe.db.get_value("Batch", name, "custom_qr_image")
		if doc.meta.has_field("custom_qr_image")
		else None,
	}


@frappe.whitelist()
def ensure_lot_qrs(names):
	"""Create the lot QR for each Batch already on a putaway. Does not create a new lot."""
	if isinstance(names, str):
		names = frappe.parse_json(names)
	clean = []
	for name in names or []:
		name = (name or "").strip()
		if name and name not in clean:
			clean.append(name)
	if not clean:
		frappe.throw(_("This putaway has no lot yet."))
	if len(clean) > BULK_QR_LIMIT:
		frappe.throw(_("Create at most {0} lot QR codes at a time.").format(BULK_QR_LIMIT))
	created = []
	for name in clean:
		if not frappe.db.exists("Batch", name):
			frappe.throw(_("Lot {0} was not found.").format(name))
		if not frappe.has_permission("Batch", "read", doc=name):
			frappe.throw(_("You cannot read {0}.").format(name))
		created.append(regenerate_lot_qr(name))
	return {"lots": clean, "count": len(created)}


def _label_html_for_pdf(html):
	"""Keep the sticker PDF independent of the site host and private file links."""
	import os
	import re
	from base64 import b64encode

	from frappe.utils.file_manager import get_file

	def image(match):
		url = match.group(1)
		if url.startswith("data:"):
			return match.group(0)
		try:
			filename, content = get_file(url)
		except Exception:
			return match.group(0)
		if isinstance(content, str):
			content = content.encode()
		kind = "image/jpeg" if filename.lower().endswith((".jpg", ".jpeg")) else "image/png"
		return 'src="data:{0};base64,{1}"'.format(kind, b64encode(content).decode())

	def stylesheet(match):
		href = match.group(1)
		if not href.startswith("/assets/"):
			return match.group(0)
		path = os.path.join(frappe.local.sites_path, href.lstrip("/"))
		if not os.path.isfile(path):
			return match.group(0)
		with open(path, encoding="utf-8") as handle:
			return "<style>{0}</style>".format(handle.read())

	html = re.sub(r'src="([^"]+)"', image, html)
	html = re.sub(r'<link[^>]+href="([^"]+)"[^>]*>', stylesheet, html)
	return html


def location_label_html(name):
	doc = frappe.get_doc("Store Location", name)
	if not doc.get("qr_image"):
		regenerate_store_location_qr(name)
		doc.reload()
	warehouse_name = frappe.db.get_value("Warehouse", doc.warehouse, "warehouse_name") or doc.warehouse
	parts = [
		("Store", warehouse_name),
		("Code", doc.location_code),
		("WH", doc.warehouse_code),
		("Floor", doc.floor),
		("Section", doc.section),
		("Rack", doc.rack),
		("Slab", doc.slab),
		("Place", doc.place),
	]
	rows = "".join(
		f"<tr><th style='text-align:left;padding:2px 8px 2px 0'>{frappe.utils.escape_html(k)}</th>"
		f"<td style='padding:2px 0'>{frappe.utils.escape_html(v or '-')}</td></tr>"
		for k, v in parts
		if v
	)
	img = f'<img src="{frappe.utils.escape_html(doc.qr_image)}" style="width:140px;height:140px" />' if doc.qr_image else ""
	return f"""
	<div style="font-family:sans-serif;max-width:320px;border:1px solid #333;padding:12px">
		<div style="font-size:16px;font-weight:700;margin-bottom:8px">Store Location</div>
		<div style="display:flex;gap:12px;align-items:flex-start">
			{img}
			<table style="font-size:12px;border-collapse:collapse">{rows}</table>
		</div>
		<div style="margin-top:8px;font-size:11px;word-break:break-all">QR: {frappe.utils.escape_html(doc.qr_code or doc.location_code)}</div>
	</div>
	"""


def lot_label_html(name):
	doc = frappe.get_doc("Batch", name)
	if doc.meta.has_field("custom_qr_image") and not doc.get("custom_qr_image"):
		regenerate_lot_qr(name)
		doc.reload()
	item_name = frappe.db.get_value("Item", doc.item, "item_name") or doc.item
	lot_id = doc.batch_id or doc.name
	parts = [
		("Lot", lot_id),
		("Item", item_name),
		("Item Code", doc.item),
		("MFG", formatdate(doc.manufacturing_date) if doc.manufacturing_date else ""),
		("Expiry", formatdate(doc.expiry_date) if doc.expiry_date else ""),
		("Supplier Batch", doc.get("custom_supplier_batch") or ""),
	]
	rows = "".join(
		f"<tr><th style='text-align:left;padding:2px 8px 2px 0'>{frappe.utils.escape_html(k)}</th>"
		f"<td style='padding:2px 0'>{frappe.utils.escape_html(v or '-')}</td></tr>"
		for k, v in parts
		if v
	)
	img_url = doc.get("custom_qr_image")
	img = f'<img src="{frappe.utils.escape_html(img_url)}" style="width:140px;height:140px" />' if img_url else ""
	return f"""
	<div style="font-family:sans-serif;max-width:320px;border:1px solid #333;padding:12px">
		<div style="font-size:16px;font-weight:700;margin-bottom:8px">Lot</div>
		<div style="display:flex;gap:12px;align-items:flex-start">
			{img}
			<table style="font-size:12px;border-collapse:collapse">{rows}</table>
		</div>
		<div style="margin-top:8px;font-size:11px;word-break:break-all">QR: {frappe.utils.escape_html(lot_id)}</div>
	</div>
	"""
