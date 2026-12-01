"""Rebuild beautified Production / Store print formats and sync to DB."""

from __future__ import annotations

import json
import os

import frappe
from frappe.modules.import_file import import_file_by_path

APP_PRINT = frappe.get_app_path("k95_store", "store", "print_format")


def _css():
	path = os.path.join(APP_PRINT, "_sheet_css.txt")
	with open(path, encoding="utf-8") as f:
		return " ".join(line.strip() for line in f if line.strip())


def _write(folder, filename, payload):
	path = os.path.join(APP_PRINT, folder, filename)
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "w", encoding="utf-8") as f:
		json.dump(payload, f, indent=1, ensure_ascii=False)
		f.write("\n")
	return path


def _base(name, doctype, html, css):
	return {
		"doctype": "Print Format",
		"name": name,
		"module": "Store",
		"standard": "Yes",
		"doc_type": doctype,
		"print_format_type": "Jinja",
		"custom_format": 1,
		"default_print_language": "en",
		"disabled": 0,
		"docstatus": 0,
		"font": "Default",
		"line_breaks": 0,
		"print_format_builder": 0,
		"raw_printing": 0,
		"show_section_headings": 0,
		"css": css,
		"html": html,
		"owner": "Administrator",
		"modified_by": "Administrator",
	}


def _pir_html():
	return """{% set h = request_header(doc) %}{% set rows = request_material_rows(doc) %}
<div class="doc-sheet">
  <div class="banner">
    <div class="left">
      <div class="eyebrow">K95 Store · Production</div>
      <div class="title">Material Request</div>
      <div class="sub">{{ h.name }}{% if h.serial %} · Serial {{ h.serial }}{% endif %}</div>
      <div class="badge">{{ h.status or "Draft" }}</div>
    </div>
    <div class="qr-box">
      {% if h.qr %}<div class="qr-frame"><img src="{{ h.qr }}" alt="Document QR"></div>{% endif %}
      <div class="cap">Scan to open</div>
    </div>
  </div>

  <div class="hero">
    <div class="product">{{ h.finished_name or h.finished or "—" }}</div>
    <div class="code">{% if h.finished %}{{ h.finished }} · {% endif %}Recipe {{ h.bom or "—" }}</div>
  </div>

  <div class="stats">
    <div class="stat"><div class="k">Litres</div><div class="v accent">{{ h.litres_label or "—" }}</div></div>
    <div class="stat"><div class="k">Batches</div><div class="v">{{ h.batches_label or "—" }}</div></div>
    <div class="stat"><div class="k">Expected bottles</div><div class="v">{{ h.bottles_label or "—" }}</div></div>
    <div class="stat"><div class="k">Template</div><div class="v">{{ h.template_label or "—" }}</div></div>
  </div>

  <div class="section"><span class="label">Materials</span><span class="rule"></span><span class="count">{{ rows|length }} line(s)</span></div>
  <table class="lines">
    <thead>
      <tr>
        <th style="width:28px">#</th>
        <th>Material</th>
        <th class="num">Recipe qty</th>
        <th class="num">Store to issue</th>
      </tr>
    </thead>
    <tbody>
      {% if rows %}
        {% for row in rows %}
        <tr>
          <td>{{ loop.index }}</td>
          <td>
            <div class="iname">{{ row.item_name }}</div>
            <div class="icode">{{ row.item_code }}</div>
          </td>
          <td class="num"><div class="qty">{{ row.recipe_label }}</div></td>
          <td class="num">
            <div class="qty">{{ row.display_label }}</div>
            {% if row.stock_label and row.display_label != row.stock_label %}
            <div class="qty-sub">stock {{ row.stock_label }}</div>
            {% endif %}
          </td>
        </tr>
        {% endfor %}
      {% else %}
        <tr><td colspan="4" class="empty">No materials on this request.</td></tr>
      {% endif %}
    </tbody>
  </table>

  <div class="note">Quantities scale from the recipe template (e.g. 1000 LTR). Weight lines convert to stock UOM (Gram → Kg). Scan the QR to reopen this document.</div>
  <div class="foot">
    <div class="scan"><b>Document URL</b>{{ h.url }}</div>
    <div><div class="brand">K95 Store</div><div>{{ h.printed_at }}</div></div>
  </div>
</div>""".replace("\n", "")


def _picklist_html():
	return """{% set h = request_header(doc) %}{% set rows = pick_rows_for_request(doc.name) %}
<div class="doc-sheet">
  <div class="banner">
    <div class="left">
      <div class="eyebrow">K95 Store · Production Pick</div>
      <div class="title">Picklist</div>
      <div class="sub">{{ h.name }}{% if h.serial %} · Serial {{ h.serial }}{% endif %}</div>
      <div class="badge">{{ h.status or "Draft" }} · FEFO / FIFO</div>
    </div>
    <div class="qr-box">
      {% if h.qr %}<div class="qr-frame"><img src="{{ h.qr }}" alt="Document QR"></div>{% endif %}
      <div class="cap">Scan to open</div>
    </div>
  </div>

  <div class="hero">
    <div class="product">{{ h.finished_name or h.finished or "—" }}</div>
    <div class="code">{% if h.finished %}{{ h.finished }} · {% endif %}{{ h.litres_label }}{% if h.bottles_label %} · {{ h.bottles_label }} bottles{% endif %}</div>
  </div>

  <div class="stats">
    <div class="stat"><div class="k">Litres</div><div class="v accent">{{ h.litres_label or "—" }}</div></div>
    <div class="stat"><div class="k">Batches</div><div class="v">{{ h.batches_label or "—" }}</div></div>
    <div class="stat"><div class="k">Recipe</div><div class="v">{{ h.bom or "—" }}</div></div>
    <div class="stat"><div class="k">Pick lines</div><div class="v">{{ rows|length }}</div></div>
  </div>

  <div class="section"><span class="label">Pick lines</span><span class="rule"></span><span class="count">Tick when picked</span></div>
  <table class="lines">
    <thead>
      <tr>
        <th class="center" style="width:36px">✓</th>
        <th style="width:28px">#</th>
        <th>Material</th>
        <th>Lot</th>
        <th>Location</th>
        <th class="num">Qty</th>
      </tr>
    </thead>
    <tbody>
      {% if rows %}
        {% for row in rows %}
        <tr>
          <td class="center"><span class="check"></span></td>
          <td>{{ loop.index }}</td>
          <td>
            <div class="iname">{{ row.item_name }}</div>
            <div class="icode">{{ row.item_code }}</div>
          </td>
          <td>
            <span class="lot">{{ row.lot_id or "—" }}</span>
            {% if row.method %}<span class="tag{% if row.method == 'FIFO' %} fifo{% endif %}">{{ row.method }}</span>{% endif %}
            {% if row.expiry %}<div class="meta">Exp {{ row.expiry }}</div>{% endif %}
            {% if row.supplier_batch %}<div class="meta">Supp {{ row.supplier_batch }}</div>{% endif %}
          </td>
          <td><div class="iname">{{ row.location_code or row.warehouse or "—" }}</div></td>
          <td class="num"><div class="qty">{{ row.qty_label }}</div></td>
        </tr>
        {% endfor %}
      {% else %}
        <tr><td colspan="6" class="empty">No lots reserved yet. Use Auto fill lots (FEFO), then reprint.</td></tr>
      {% endif %}
    </tbody>
  </table>

  <div class="note">Pick by lot QR — it must match the suggested lot. FEFO = earliest expiry first; FIFO = earliest putaway. Scan the document QR to reopen this request.</div>
  <div class="sign">
    <div class="box"><b>Picked by</b></div>
    <div class="box"><b>Checked by</b></div>
    <div class="box"><b>Issued to production</b></div>
  </div>
  <div class="foot">
    <div class="scan"><b>Document URL</b>{{ h.url }}</div>
    <div><div class="brand">K95 Store</div><div>{{ h.printed_at }}</div></div>
  </div>
</div>""".replace("\n", "")


def _store_pick_html():
	return """{% set h = issue_header(doc) %}{% set rows = issue_rows(doc) %}
<div class="doc-sheet">
  <div class="banner">
    <div class="left">
      <div class="eyebrow">K95 Store · Issue Pick</div>
      <div class="title">Picklist</div>
      <div class="sub">{{ h.name }}{% if h.reference %} · {{ h.reference }}{% endif %}{% if h.serial %} · Serial {{ h.serial }}{% endif %}</div>
      <div class="badge">{{ h.status or "Draft" }}</div>
    </div>
    <div class="qr-box">
      {% if h.qr %}<div class="qr-frame"><img src="{{ h.qr }}" alt="Document QR"></div>{% endif %}
      <div class="cap">Scan to open</div>
    </div>
  </div>

  <div class="hero">
    <div class="product">{{ h.finished_name or h.finished or h.issue_type or "Store Issue" }}</div>
    <div class="code">{% if h.bom %}Recipe {{ h.bom }} · {% endif %}{{ h.litres_label }}</div>
  </div>

  <div class="stats">
    <div class="stat"><div class="k">Issue type</div><div class="v">{{ h.issue_type or "—" }}</div></div>
    <div class="stat"><div class="k">Reference</div><div class="v">{{ h.reference or "—" }}</div></div>
    <div class="stat"><div class="k">Litres</div><div class="v accent">{{ h.litres_label or "—" }}</div></div>
    <div class="stat"><div class="k">Lines</div><div class="v">{{ rows|length }}</div></div>
  </div>

  <div class="section"><span class="label">Suggested lots</span><span class="rule"></span><span class="count">Tick when picked</span></div>
  <table class="lines">
    <thead>
      <tr>
        <th class="center" style="width:36px">✓</th>
        <th style="width:28px">#</th>
        <th>Material</th>
        <th>Suggested lot</th>
        <th>Location</th>
        <th class="num">Qty</th>
      </tr>
    </thead>
    <tbody>
      {% if rows %}
        {% for row in rows %}
        <tr>
          <td class="center"><span class="check"></span></td>
          <td>{{ loop.index }}</td>
          <td>
            <div class="iname">{{ row.item_name }}</div>
            <div class="icode">{{ row.item_code }}</div>
          </td>
          <td>
            <span class="lot">{{ row.lot_id or "—" }}</span>
            {% if row.method %}<span class="tag{% if row.method == 'FIFO' %} fifo{% endif %}">{{ row.method }}</span>{% endif %}
            {% if row.expiry %}<div class="meta">Exp {{ row.expiry }}</div>{% endif %}
          </td>
          <td>{{ row.location_code or row.warehouse or "—" }}</td>
          <td class="num"><div class="qty">{{ row.qty_label }}</div></td>
        </tr>
        {% endfor %}
      {% else %}
        <tr><td colspan="6" class="empty">No pick lines. Run Auto fill lots (FEFO) first.</td></tr>
      {% endif %}
    </tbody>
  </table>

  <div class="note">Scan each lot QR — it must match the suggested lot. Document QR reopens this Store Issue.</div>
  <div class="foot">
    <div class="scan"><b>Document URL</b>{{ h.url }}</div>
    <div><div class="brand">K95 Store</div><div>{{ h.printed_at }}</div></div>
  </div>
</div>""".replace("\n", "")


def _receipt_html():
	return """{% set h = issue_header(doc) %}{% set rows = issue_rows(doc) %}
<div class="doc-sheet">
  <div class="banner">
    <div class="left">
      <div class="eyebrow">K95 Store · Issue</div>
      <div class="title">Issue Receipt</div>
      <div class="sub">{{ h.name }}{% if h.reference %} · {{ h.reference }}{% endif %}{% if h.serial %} · Serial {{ h.serial }}{% endif %}</div>
      <div class="badge">{{ h.status or "Draft" }}</div>
    </div>
    <div class="qr-box">
      {% if h.qr %}<div class="qr-frame"><img src="{{ h.qr }}" alt="Document QR"></div>{% endif %}
      <div class="cap">Scan to open</div>
    </div>
  </div>

  <div class="hero">
    <div class="product">{{ h.finished_name or h.finished or h.issue_type or "Materials issued" }}</div>
    <div class="code">{% if h.bom %}Recipe {{ h.bom }} · {% endif %}{{ h.litres_label }}</div>
  </div>

  <div class="stats">
    <div class="stat"><div class="k">Issue type</div><div class="v">{{ h.issue_type or "—" }}</div></div>
    <div class="stat"><div class="k">Production request</div><div class="v">{{ h.reference or "—" }}</div></div>
    <div class="stat"><div class="k">Batch / litres</div><div class="v accent">{% if h.litres_label %}{{ h.litres_label }}{% endif %}{% if h.batches_label %} · {{ h.batches_label }} batch{% endif %}{% if not h.litres_label and not h.batches_label %}—{% endif %}</div></div>
    <div class="stat"><div class="k">Lines</div><div class="v">{{ rows|length }}</div></div>
  </div>

  <div class="section"><span class="label">Materials issued</span><span class="rule"></span><span class="count">{{ rows|length }} line(s)</span></div>
  <table class="lines">
    <thead>
      <tr>
        <th style="width:28px">#</th>
        <th>Material</th>
        <th>Lot issued</th>
        <th>Location</th>
        <th class="num">Qty</th>
      </tr>
    </thead>
    <tbody>
      {% if rows %}
        {% for row in rows %}
        <tr>
          <td>{{ loop.index }}</td>
          <td>
            <div class="iname">{{ row.item_name }}</div>
            <div class="icode">{{ row.item_code }}</div>
          </td>
          <td>
            <span class="lot">{{ row.lot_id or "—" }}</span>
            {% if row.method %}<span class="tag{% if row.method == 'FIFO' %} fifo{% endif %}">{{ row.method }}</span>{% endif %}
            {% if row.expiry %}<div class="meta">Exp {{ row.expiry }}</div>{% endif %}
          </td>
          <td>{{ row.location_code or row.warehouse or "—" }}</td>
          <td class="num"><div class="qty">{{ row.qty_label }}</div></td>
        </tr>
        {% endfor %}
      {% else %}
        <tr><td colspan="5" class="empty">No issue lines.</td></tr>
      {% endif %}
    </tbody>
  </table>

  <div class="note">Receipt of materials issued from Store. Scan the document QR to reopen this Store Issue.</div>
  <div class="sign">
    <div class="box"><b>Store issued by</b></div>
    <div class="box"><b>Production received by</b></div>
    <div class="box"><b>Quality / witness</b></div>
  </div>
  <div class="foot">
    <div class="scan"><b>Document URL</b>{{ h.url }}</div>
    <div><div class="brand">K95 Store</div><div>{{ h.printed_at }}</div></div>
  </div>
</div>""".replace("\n", "")


def run():
	css = _css()
	files = [
		_write(
			"production_issue_request",
			"production_issue_request.json",
			_base("Production Issue Request", "Production Issue Request", _pir_html(), css),
		),
		_write(
			"production_picklist",
			"production_picklist.json",
			_base("Production Picklist", "Production Issue Request", _picklist_html(), css),
		),
		_write(
			"store_pick_list",
			"store_pick_list.json",
			_base("Store Pick List", "Store Issue", _store_pick_html(), css),
		),
		_write(
			"store_issue_receipt",
			"store_issue_receipt.json",
			_base("Store Issue Receipt", "Store Issue", _receipt_html(), css),
		),
	]
	for path in files:
		import_file_by_path(path, force=True)
		print("synced", os.path.basename(path))
	frappe.clear_cache()
	return {"ok": 1, "files": [os.path.basename(p) for p in files]}
