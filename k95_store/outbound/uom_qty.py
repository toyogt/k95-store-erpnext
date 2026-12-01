"""Scale recipe quantities and convert to the item stock UOM cleanly."""

from __future__ import annotations

import frappe
from frappe.utils import flt


_WEIGHT = {
	"gram": ("Gram", 1.0),
	"grams": ("Gram", 1.0),
	"gm": ("Gram", 1.0),
	"g": ("Gram", 1.0),
	"kg": ("Kg", 1000.0),
	"kilogram": ("Kg", 1000.0),
	"kilograms": ("Kg", 1000.0),
}


def get_uom_to_stock_factor(item_code, uom):
	"""How many stock_uom units equal 1 `uom`."""
	from erpnext.stock.get_item_details import get_conversion_factor

	stock_uom = frappe.db.get_value("Item", item_code, "stock_uom")
	if not uom or not stock_uom:
		return 1.0, stock_uom or uom
	if (uom or "").strip().lower() == (stock_uom or "").strip().lower():
		return 1.0, stock_uom
	factor = flt(get_conversion_factor(item_code, uom).get("conversion_factor"))
	if not factor:
		frappe.throw(
			frappe._("Set UOM conversion for {0}: {1} → {2}.").format(item_code, uom, stock_uom)
		)
	return factor, stock_uom


def scale_and_convert(item_code, qty_per_batch, uom, batches, precision=6):
	"""
	Scale a BOM line by batch factor, then convert to stock UOM.

	Example: 900 Gram / 1000 L, user asks 1400 L → batches=1.4
	→ 1260 Gram → 1.26 Kg (if stock UOM is Kg and 1 Gram = 0.001 Kg).
	"""
	scaled_recipe = flt(flt(qty_per_batch) * flt(batches), precision)
	factor, stock_uom = get_uom_to_stock_factor(item_code, uom)
	stock_qty = flt(scaled_recipe * factor, precision)
	display_qty, display_uom = prefer_display_qty(stock_qty, stock_uom, scaled_recipe, uom)
	return {
		"recipe_quantity": scaled_recipe,
		"recipe_uom": uom,
		"requested_quantity": stock_qty,
		"uom": stock_uom,
		"display_quantity": display_qty,
		"display_uom": display_uom,
	}


def prefer_display_qty(stock_qty, stock_uom, recipe_qty, recipe_uom):
	"""
	Prefer a readable weight display:
	- stock Kg under 1 → show grams
	- stock Gram ≥ 1000 → show kg
	Otherwise keep stock UOM.
	"""
	stock_key = (stock_uom or "").strip().lower()
	recipe_key = (recipe_uom or "").strip().lower()

	if stock_key in _WEIGHT or recipe_key in _WEIGHT:
		# Work in grams
		if stock_key in _WEIGHT:
			grams = flt(stock_qty) * _WEIGHT[stock_key][1]
		elif recipe_key in _WEIGHT:
			grams = flt(recipe_qty) * _WEIGHT[recipe_key][1]
		else:
			return stock_qty, stock_uom

		if grams >= 1000:
			return flt(grams / 1000.0, 3), "Kg"
		return flt(grams, 3), "Gram"

	return flt(stock_qty, 3), stock_uom
