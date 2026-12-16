import base64
import json
import re

import frappe
import requests
from frappe import _
from frappe.utils import flt, getdate
from frappe.utils.password import get_decrypted_password


class _Quota(Exception):
	pass


class _Temporary(Exception):
	pass


class _BadModel(Exception):
	pass


PROMPT = """Read every page of this supplier invoice or bill. The images are consecutive pages of one document, in order. Merge the lines from all pages into one items list. Do not stop after the first page. Header fields may appear only on the first page. Return only JSON with this shape:
{
  "supplier_name": "",
  "gstin": "",
  "gst_registered": true,
  "invoice_number": "",
  "invoice_date": "YYYY-MM-DD",
  "po_number": "",
  "invoice_total": 0,
  "items": [
    {
      "item_name": "",
      "item_code": "",
      "hsn": "",
      "qty": 0,
      "rate": 0,
      "gst_percent": 0,
      "discount_percent": 0,
      "discount_amount": 0
    }
  ]
}
Rules:
- GST registered and unregistered suppliers both appear. If the bill has no GSTIN, leave gstin blank and set gst_registered to false.
- Rate is the unit price before GST. Use 0 when a number is not printed.
- Put the printed item description in item_name. Put item_code only when the bill prints a clear item or SKU code.
- Do not invent lines. Do not invent a GSTIN.
"""


@frappe.whitelist()
def read_invoice(gate_entry=None, file_urls=None, current_supplier=None):
	"""Read invoice images and return field values to fill on a draft GRN.

	Never submits or saves a Purchase Receipt. Matching failures are returned
	as clear errors so the desk can show a popup with Retry.
	"""
	if not (
		frappe.has_permission("Purchase Receipt", "create")
		or frappe.has_permission("Purchase Receipt", "write")
	):
		frappe.throw(_("Not permitted to update a GRN."), frappe.PermissionError)
	urls = _urls(gate_entry, file_urls)
	if not urls:
		frappe.throw(
			_("Add an invoice image on the gate entry or on this GRN first."),
			title=_("No invoice image"),
		)
	parsed = _generate(urls)
	return _match(parsed, current_supplier=current_supplier)


def _urls(gate_entry, file_urls):
	urls = []
	if isinstance(file_urls, str) and file_urls:
		try:
			file_urls = json.loads(file_urls)
		except json.JSONDecodeError:
			file_urls = [file_urls]
	for url in file_urls or []:
		if url and url not in urls:
			urls.append(url)
	if gate_entry:
		frappe.has_permission("Gate Entry", "read", doc=gate_entry, throw=True)
		for row in frappe.get_all(
			"Gate Entry Photo",
			filters={"parent": gate_entry, "parentfield": "invoice_photo"},
			fields=["image"],
			order_by="idx asc",
		):
			if row.image and row.image not in urls:
				urls.append(row.image)
	return urls


def _generate(urls):
	keys = frappe.get_all(
		"AI Model Key",
		filters={"enabled": 1},
		fields=["name", "provider", "model", "priority"],
		order_by="priority asc, modified asc",
	)
	if not keys:
		frappe.throw(
			_("Add an enabled AI Model Key before reading an invoice."),
			title=_("No AI model"),
		)
	saw_quota = False
	saw_other = False
	last_reason = _("The model did not return a reading.")
	for row in keys:
		if (row.provider or "Gemini") != "Gemini":
			saw_other = True
			last_reason = _("Only Gemini models can read an invoice right now.")
			_remember(row.name, "skipped", last_reason)
			continue
		secret = get_decrypted_password("AI Model Key", row.name, "api_key", raise_exception=False)
		if not secret:
			saw_other = True
			last_reason = _("This model has no API key.")
			_remember(row.name, "failed", last_reason)
			continue
		model = (row.model or "gemini-2.5-flash").strip()
		for attempt in range(2):
			try:
				text = _call_gemini(model, secret, urls)
				parsed = _parse_json(text)
				_remember(row.name, "ok", "")
				return parsed
			except _Quota as exc:
				saw_quota = True
				last_reason = str(exc)
				_remember(row.name, "limit", last_reason)
				break
			except _Temporary as exc:
				last_reason = str(exc)
				if attempt == 0:
					continue
				saw_other = True
				_remember(row.name, "retry", last_reason)
			except _BadModel as exc:
				saw_other = True
				last_reason = str(exc)
				_remember(row.name, "failed", last_reason)
				break
	if saw_quota and not saw_other:
		frappe.throw(
			_(
				"Every configured AI model has reached its limit. Fill the GRN by hand, or add another model key and try again."
			),
			title=_("AI limit reached"),
		)
	if saw_quota:
		frappe.throw(
			_(
				"Some AI models have reached their limit, and the others could not read this invoice. Fill the GRN by hand, or try again later."
			),
			title=_("Invoice was not read"),
		)
	frappe.throw(
		_("The invoice could not be read. {0}").format(last_reason),
		title=_("Invoice was not read"),
	)


def _call_gemini(model, api_key, urls):
	parts = [{"text": PROMPT}]
	for url in urls:
		content, mime = _file_bytes(url)
		parts.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(content).decode()}})
	endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
	try:
		response = requests.post(
			endpoint,
			params={"key": api_key},
			json={
				"contents": [{"parts": parts}],
				"generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
			},
			timeout=min(240, 40 + 20 * max(len(urls), 1)),
		)
	except requests.Timeout:
		raise _Temporary(_("The model took too long to answer."))
	except requests.RequestException:
		raise _Temporary(_("The model could not be reached."))
	try:
		body = response.json()
	except ValueError:
		body = {}
	status, message = _error_text(body)
	if response.status_code == 429 or status == "RESOURCE_EXHAUSTED" or _looks_like_quota(message):
		raise _Quota(_("This model has reached its limit."))
	if response.status_code in (500, 502, 503, 504):
		raise _Temporary(_("The model did not respond."))
	if response.status_code in (401, 403):
		raise _BadModel(_("This model key was rejected."))
	if response.status_code >= 400:
		raise _BadModel(message or _("This model could not read the invoice."))
	candidates = body.get("candidates") or []
	parts_out = []
	if candidates:
		parts_out = ((candidates[0].get("content") or {}).get("parts") or [])
	text = "\n".join(part.get("text") or "" for part in parts_out)
	if not text:
		raise _BadModel(_("The model returned an empty reading."))
	return text


def _looks_like_quota(message):
	text = (message or "").lower()
	return "quota" in text or "rate limit" in text or ("exceeded" in text and "limit" in text)


def _error_text(body):
	error = body.get("error") if isinstance(body, dict) else None
	if not isinstance(error, dict):
		return "", ""
	return error.get("status") or "", (error.get("message") or "")[:180]


def _parse_json(text):
	raw = (text or "").strip()
	if raw.startswith("```"):
		raw = raw.split("\n", 1)[-1]
		if raw.endswith("```"):
			raw = raw[:-3]
	start = raw.find("{")
	end = raw.rfind("}")
	if start < 0 or end < start:
		raise _BadModel(_("The model did not return invoice data."))
	try:
		data = json.loads(raw[start : end + 1])
	except json.JSONDecodeError:
		raise _BadModel(_("The model did not return invoice data."))
	if not isinstance(data, dict):
		raise _BadModel(_("The model did not return invoice data."))
	return data


def _match(data, current_supplier=None):
	supplier_name = (data.get("supplier_name") or "").strip()
	gstin = _clean_gstin(data.get("gstin"))
	gst_registered = _as_bool(data.get("gst_registered"), default=bool(gstin))
	po_number = (data.get("po_number") or "").strip()
	errors = []
	supplier, supplier_how = _match_supplier(supplier_name, gstin)
	if current_supplier and supplier and current_supplier != supplier:
		errors.append(
			{
				"type": "supplier",
				"value": supplier_name or gstin,
				"message": _(
					"The invoice supplier does not match the supplier already on this GRN. GRN has {0}. Invoice matched {1} ({2})."
				).format(current_supplier, supplier, supplier_name or gstin),
			}
		)
		supplier = None
	elif not supplier:
		detail = supplier_name or gstin or _("(blank)")
		if gstin:
			message = _(
				"No supplier matched GSTIN {0} or name {1}. Check the Supplier master, or fill the supplier by hand."
			).format(gstin, supplier_name or _("(blank)"))
		else:
			message = _(
				"No supplier matched name {0}. For an unregistered supplier, the name must match the Supplier master. Fill it by hand if needed."
			).format(detail)
		errors.append({"type": "supplier", "value": detail, "message": message})

	items = []
	for row in data.get("items") or []:
		if not isinstance(row, dict):
			continue
		label = (row.get("item_name") or "").strip()
		printed_code = (row.get("item_code") or "").strip()
		qty = flt(row.get("qty"))
		if (not label and not printed_code) or qty <= 0:
			continue
		item_code, how = _match_item(label, printed_code, supplier=supplier or current_supplier)
		if not item_code:
			shown = label or printed_code
			errors.append(
				{
					"type": "item",
					"value": shown,
					"message": _(
						"No item matched {0}. Check the Item master or item code, or pick the item by hand."
					).format(shown),
				}
			)
			continue
		items.append(
			{
				"item_code": item_code,
				"item_name": frappe.db.get_value("Item", item_code, "item_name") or label,
				"qty": qty,
				"rate": flt(row.get("rate")),
				"gst_percent": flt(row.get("gst_percent")),
				"discount_percent": flt(row.get("discount_percent")),
				"discount_amount": flt(row.get("discount_amount")),
				"matched_from": how,
				"invoice_item_name": label,
				"invoice_item_code": printed_code,
			}
		)

	ok = not errors
	return {
		"ok": ok,
		"errors": errors,
		"supplier": supplier,
		"supplier_name": supplier_name,
		"supplier_gstin": gstin,
		"gst_registered": 1 if gst_registered else 0,
		"supplier_match": supplier_how,
		"invoice_number": (data.get("invoice_number") or "").strip(),
		"invoice_date": _clean_date(data.get("invoice_date")),
		"po_number": po_number,
		"purchase_order": po_number if po_number and frappe.db.exists("Purchase Order", po_number) else None,
		"invoice_total": flt(data.get("invoice_total")),
		"items": items,
		"unmatched": [err["value"] for err in errors if err["type"] == "item"],
	}


def _match_supplier(name, gstin=None):
	if gstin:
		found = frappe.db.get_value("Supplier", {"gstin": gstin, "disabled": 0}, "name")
		if found:
			return found, "gstin"
		found = frappe.db.get_value(
			"Purchase Receipt",
			{"supplier_gstin": gstin, "docstatus": ["<", 2]},
			"supplier",
			order_by="creation desc",
		)
		if found and frappe.db.get_value("Supplier", found, "disabled") != 1:
			return found, "historic_gstin"

	if not name:
		return None, None

	exact = frappe.db.get_value("Supplier", {"supplier_name": name, "disabled": 0}, "name")
	if exact:
		return exact, "exact_name"
	if frappe.db.exists("Supplier", name) and frappe.db.get_value("Supplier", name, "disabled") != 1:
		return name, "exact_code"

	normalized = _normalize(name)
	if not normalized:
		return None, None

	rows = frappe.get_all(
		"Supplier",
		filters={"disabled": 0},
		fields=["name", "supplier_name", "gstin"],
		limit_page_length=5000,
	)
	best = None
	best_score = 0
	for row in rows:
		score = _name_score(normalized, _normalize(row.supplier_name), _normalize(row.name))
		if score > best_score:
			best = row.name
			best_score = score
	if best and best_score >= 0.82:
		return best, "regex_name"

	historic = _historic_supplier(normalized)
	if historic:
		return historic, "historic_name"
	return None, None


def _historic_supplier(normalized_name):
	rows = frappe.db.sql(
		"""
		select pr.supplier, s.supplier_name, count(*) as hits
		from `tabPurchase Receipt` pr
		inner join `tabSupplier` s on s.name = pr.supplier
		where pr.docstatus < 2
			and ifnull(pr.is_return, 0) = 0
			and ifnull(s.disabled, 0) = 0
			and pr.creation >= date_sub(now(), interval 365 day)
		group by pr.supplier, s.supplier_name
		order by hits desc
		limit 200
		"""
	)
	best = None
	best_score = 0
	for supplier, supplier_name, _hits in rows:
		score = _name_score(normalized_name, _normalize(supplier_name), _normalize(supplier))
		if score > best_score:
			best = supplier
			best_score = score
	if best and best_score >= 0.82:
		return best
	return None


def _match_item(label, printed_code=None, supplier=None):
	if printed_code and frappe.db.exists("Item", printed_code):
		if frappe.db.get_value("Item", printed_code, "disabled") != 1:
			return printed_code, "item_code"

	if label and frappe.db.exists("Item", label):
		if frappe.db.get_value("Item", label, "disabled") != 1:
			return label, "item_code"

	if label:
		exact = frappe.db.get_value("Item", {"item_name": label, "disabled": 0}, "name")
		if exact:
			return exact, "exact_name"

	normalized = _normalize(label or printed_code or "")
	if not normalized:
		return None, None

	if supplier:
		historic = _historic_item(normalized, supplier, printed_code)
		if historic:
			return historic

	best_name = None
	best_score = 0
	best_how = "regex_name"
	for row in frappe.get_all("Item", filters={"disabled": 0}, fields=["name", "item_name"], limit_page_length=8000):
		score = _name_score(normalized, _normalize(row.item_name), _normalize(row.name))
		if score > best_score:
			best_name = row.name
			best_score = score
	if best_name and best_score >= 0.82:
		return best_name, best_how

	token_hit = _match_item_tokens(label or "")
	if token_hit:
		return token_hit, "token_name"
	return None, None


def _historic_item(normalized_name, supplier, printed_code=None):
	if printed_code:
		mapped = frappe.db.sql(
			"""
			select parent from `tabItem Supplier`
			where supplier = %s and ifnull(custom_is_active, 1) = 1
				and (parent = %s or ifnull(supplier_part_no, '') = %s)
			limit 1
			""",
			(supplier, printed_code, printed_code),
		)
		if mapped:
			return mapped[0][0], "supplier_part"

	rows = frappe.db.sql(
		"""
		select pri.item_code, pri.item_name, count(*) as hits
		from `tabPurchase Receipt Item` pri
		inner join `tabPurchase Receipt` pr on pr.name = pri.parent
		where pr.supplier = %s
			and pr.docstatus < 2
			and ifnull(pr.is_return, 0) = 0
			and pr.creation >= date_sub(now(), interval 365 day)
			and ifnull(pri.item_code, '') != ''
		group by pri.item_code, pri.item_name
		order by hits desc
		limit 300
		""",
		supplier,
	)
	best = None
	best_score = 0
	for item_code, item_name, _hits in rows:
		score = _name_score(normalized_name, _normalize(item_name), _normalize(item_code))
		if score > best_score:
			best = item_code
			best_score = score
	if best and best_score >= 0.82:
		return best, "historic_name"

	mapped_names = frappe.db.sql(
		"""
		select parent, supplier_part_no
		from `tabItem Supplier`
		where supplier = %s and ifnull(custom_is_active, 1) = 1
		""",
		supplier,
	)
	for item_code, part in mapped_names:
		item_name = frappe.db.get_value("Item", item_code, "item_name")
		score = _name_score(normalized_name, _normalize(item_name), _normalize(item_code), _normalize(part))
		if score > best_score:
			best = item_code
			best_score = score
	if best and best_score >= 0.82:
		return best, "supplier_map"
	return None


def _match_item_tokens(label):
	wanted = _tokens(label)
	if len(wanted) < 3:
		return None
	best_name = None
	best_score = 0
	for row in frappe.get_all("Item", filters={"disabled": 0}, fields=["name", "item_name"]):
		have = _tokens(row.item_name)
		if len(have) < 3 or not have.issubset(wanted):
			continue
		if len(have) > best_score:
			best_name = row.name
			best_score = len(have)
	return best_name


def _name_score(wanted, *candidates):
	if not wanted:
		return 0
	best = 0
	for candidate in candidates:
		if not candidate:
			continue
		if wanted == candidate:
			return 1
		if wanted in candidate or candidate in wanted:
			best = max(best, 0.9)
			continue
		if _regex_close(wanted, candidate):
			best = max(best, 0.88)
			continue
		ratio = _token_ratio(wanted, candidate)
		best = max(best, ratio)
	return best


def _regex_close(a, b):
	pattern = re.escape(a).replace(r"\ ", r"[\s\W]*")
	try:
		if re.search(pattern, b, flags=re.IGNORECASE):
			return True
		pattern_b = re.escape(b).replace(r"\ ", r"[\s\W]*")
		return bool(re.search(pattern_b, a, flags=re.IGNORECASE))
	except re.error:
		return False


def _token_ratio(a, b):
	left = _tokens(a)
	right = _tokens(b)
	if not left or not right:
		return 0
	overlap = len(left & right)
	return overlap / float(max(len(left), len(right)))


def _normalize(value):
	text = (value or "").upper()
	text = re.sub(r"[^A-Z0-9]+", " ", text)
	return re.sub(r"\s+", " ", text).strip()


def _tokens(value):
	return {part for part in _normalize(value).split() if len(part) > 1}


def _clean_gstin(value):
	text = re.sub(r"[^A-Za-z0-9]", "", (value or "")).upper()
	if len(text) == 15 and re.match(r"^[0-9]{2}[A-Z0-9]{10}[0-9A-Z]{3}$", text):
		return text
	if len(text) >= 14:
		return text
	return ""


def _as_bool(value, default=False):
	if isinstance(value, bool):
		return value
	if value is None:
		return default
	text = str(value).strip().lower()
	if text in ("1", "true", "yes", "y"):
		return True
	if text in ("0", "false", "no", "n"):
		return False
	return default


def _clean_date(value):
	if not value:
		return None
	try:
		return str(getdate(value))
	except Exception:
		return None


def _file_bytes(file_url):
	file_name = frappe.db.get_value("File", {"file_url": file_url}, "name")
	if not file_name:
		raise _BadModel(_("An invoice image could not be opened."))
	content = frappe.get_doc("File", file_name).get_content()
	lower = file_url.lower().split("?")[0]
	if lower.endswith(".pdf"):
		return content, "application/pdf"
	return _shrink_for_model(content)


def _shrink_for_model(content):
	"""Shrink each page so a long invoice still fits in one Gemini request."""
	try:
		from io import BytesIO

		from PIL import Image

		image = Image.open(BytesIO(content))
		image = image.convert("RGB")
		image.thumbnail((1600, 1600))
		out = BytesIO()
		image.save(out, format="JPEG", quality=70, optimize=True)
		return out.getvalue(), "image/jpeg"
	except Exception:
		return content, "image/jpeg"


def _remember(name, status, message):
	frappe.db.set_value(
		"AI Model Key",
		name,
		{"last_status": status, "last_error": (message or "")[:240]},
		update_modified=False,
	)
	frappe.db.commit()
